"""Comprehensive tests for ZaikaBox Python backend, Gemini validation, scaling, and shopping."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app import create_app
from backend.services.gemini_service import GeminiConfigError, generate_recipe_with_gemini
from backend.services.image_service import DEFAULT_FOOD_SVG, resolve_dish_image, resolve_youtube_video_url
from backend.services.recipe_scaler import scale_ingredients
from backend.utils.shopping_links import SHOPPING_PLATFORMS, build_platform_links_for_item
from backend.validators.recipe_validator import (
    IngredientItem,
    RecipeValidationError,
    validate_recipe_payload,
)

SAMPLE_AI_RECIPE = {
    "dish_name": "Paneer Butter Masala",
    "description": "Rich and creamy North Indian tomato-cashew gravy cooked with soft paneer cubes.",
    "cuisine": "Indian",
    "dietary_type": "Vegetarian",
    "prep_time": "15 mins",
    "cook_time": "25 mins",
    "difficulty": "Medium",
    "servings": 2,
    "ingredients": [
        {"name": "Paneer", "quantity": 200, "unit": "g", "category": "Dairy", "notes": "cubed"},
        {"name": "Tomatoes", "quantity": 3, "unit": "medium", "category": "Vegetables", "notes": "pureed"},
        {"name": "Butter", "quantity": 2, "unit": "tbsp", "category": "Dairy", "notes": ""},
        {"name": "Heavy Cream", "quantity": 0.25, "unit": "cup", "category": "Dairy", "notes": ""},
        {"name": "Salt", "quantity": None, "unit": "to taste", "category": "Spices", "notes": ""},
    ],
    "instructions": [
        "Heat butter in a pan and saute aromatics until fragrant.",
        "Add tomato puree and cook until oil separates.",
        "Stir in spices, cream, and paneer cubes, then simmer for 5 minutes.",
    ],
    "cooking_tips": [
        "Soak paneer in warm water for 10 minutes for extra softness.",
        "Crush kasuri methi between palms before adding.",
    ],
    "nutrition": {
        "calories": "420 kcal",
        "protein": "16g",
        "carbohydrates": "18g",
        "fat": "32g",
        "fiber": "3g",
    },
}


class FakeModels:
    def __init__(self, response_text: str):
        self._text = response_text

    def generate_content(self, **kwargs):
        return SimpleNamespace(text=self._text, parsed=None)


class FakeGenaiClient:
    def __init__(self, response_text: str):
        self.models = FakeModels(response_text)


class ZaikaBoxBackendTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_zaikabox.db"
        self.app = create_app({"TESTING": True, "DB_PATH": self.db_path})
        self.client = self.app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_recipe_json_validation_accepts_fenced_json_and_fractions(self):
        payload = dict(SAMPLE_AI_RECIPE)
        payload["ingredients"] = [
            {"name": "Flour", "quantity": "1 1/2", "unit": "cup", "category": "Grains", "notes": ""},
            {"name": "Water", "quantity": "1/2", "unit": "cup", "category": "Pantry", "notes": ""},
        ]
        fenced = f"```json\n{json.dumps(payload)}\n```"
        validated = validate_recipe_payload(fenced)
        self.assertEqual(validated.dish_name, "Paneer Butter Masala")
        self.assertEqual(validated.ingredients[0].quantity, 1.5)
        self.assertEqual(validated.ingredients[1].quantity, 0.5)

    def test_recipe_json_validation_rejects_invalid_payload(self):
        with self.assertRaises(RecipeValidationError):
            validate_recipe_payload('{"dish_name": "Only Name"}')
        with self.assertRaises(RecipeValidationError):
            validate_recipe_payload("not json at all")

    def test_ingredient_quantity_scaling(self):
        items = [IngredientItem(**ing) for ing in SAMPLE_AI_RECIPE["ingredients"]]
        doubled = scale_ingredients(items, base_servings=2, target_servings=4)
        self.assertEqual(doubled[0]["quantity"], 400.0)
        self.assertEqual(doubled[0]["display_quantity"], "400")
        self.assertEqual(doubled[3]["quantity"], 0.5)
        self.assertEqual(doubled[3]["display_quantity"], "0.5")
        self.assertIsNone(doubled[4]["quantity"])
        self.assertEqual(doubled[4]["display_quantity"], "To taste")

    def test_all_six_shopping_platforms_and_urls(self):
        expected_ids = {
            "blinkit",
            "flipkart_minutes",
            "bigbasket",
            "jiomart",
            "zepto",
            "swiggy_instamart",
        }
        self.assertEqual({p.id for p in SHOPPING_PLATFORMS}, expected_ids)

        links = build_platform_links_for_item("Paneer")
        self.assertEqual(set(links.keys()), expected_ids)
        self.assertEqual(links["blinkit"]["url"], "https://blinkit.com/s/?q=Paneer")
        self.assertIn("flipkart.com/search", links["flipkart_minutes"]["url"])
        self.assertEqual(links["bigbasket"]["url"], "https://www.bigbasket.com/ps/?q=Paneer")
        self.assertEqual(links["jiomart"]["url"], "https://www.jiomart.com/search?q=Paneer")
        self.assertEqual(links["zepto"]["url"], "https://www.zepto.com/search?query=Paneer")
        self.assertIn("swiggy.com/instamart/search", links["swiggy_instamart"]["url"])

    def test_gemini_missing_key_raises_config_error(self):
        with patch("backend.services.gemini_service.get_gemini_api_key", return_value=""):
            with self.assertRaises(GeminiConfigError):
                generate_recipe_with_gemini("Pizza", servings=2)

    def test_gemini_service_with_mocked_client(self):
        fake_client = FakeGenaiClient(json.dumps(SAMPLE_AI_RECIPE))
        with (
            patch("backend.services.gemini_service.resolve_dish_image", return_value="https://example.com/paneer.jpg"),
            patch("backend.services.gemini_service.resolve_youtube_video_url", return_value="https://www.youtube.com/watch?v=test1234567"),
        ):
            recipe = generate_recipe_with_gemini(
                dish_name="Paneer Butter Masala",
                servings=2,
                dietary_preference="veg",
                client=fake_client,
            )
        self.assertEqual(recipe.dish_name, "Paneer Butter Masala")
        self.assertEqual(recipe.dish_image_url, "https://example.com/paneer.jpg")
        self.assertEqual(recipe.youtube_url, "https://www.youtube.com/watch?v=test1234567")
        self.assertTrue(recipe.ingredients[0].image_url.endswith("Paneer-Small.png"))

    def test_resolve_youtube_video_url_extracts_watch_link_and_fallback(self):
        resolve_youtube_video_url.cache_clear()
        mock_mealdb = SimpleNamespace(ok=True, json=lambda: {"meals": []})
        mock_yt = SimpleNamespace(ok=True, text='..."videoId":"bUounn_Bmy4"...')
        with patch("backend.services.image_service.requests.get", side_effect=[mock_mealdb, mock_yt]):
            url = resolve_youtube_video_url("Paneer Butter Masala")
        self.assertEqual(url, "https://www.youtube.com/watch?v=bUounn_Bmy4")

        resolve_youtube_video_url.cache_clear()
        with patch("backend.services.image_service.requests.get", side_effect=[mock_mealdb, SimpleNamespace(ok=False, text="")]):
            fallback = resolve_youtube_video_url("Veg Biryani")
        self.assertEqual(fallback, "https://www.youtube.com/results?search_query=Veg%20Biryani%20recipe")

    def test_resolve_dish_image_returns_valid_string_and_fallback(self):
        resolve_dish_image.cache_clear()
        mock_mealdb = SimpleNamespace(ok=True, json=lambda: {"meals": [{"strMealThumb": "https://img.example/pizza.jpg"}]})
        with patch("backend.services.image_service.requests.get", return_value=mock_mealdb):
            img = resolve_dish_image("Pizza")
        self.assertEqual(img, "https://img.example/pizza.jpg")

        resolve_dish_image.cache_clear()
        with patch("backend.services.image_service.requests.get", return_value=SimpleNamespace(ok=False)):
            fallback_img = resolve_dish_image("Unknown Dish XYZ")
        self.assertEqual(fallback_img, DEFAULT_FOOD_SVG)

    def test_gemini_404_model_falls_back_to_default_model(self):
        calls = []

        class FallbackModels:
            def generate_content(self, **kwargs):
                calls.append(kwargs["model"])
                if kwargs["model"] == "gemini-2.5-flash":
                    raise RuntimeError("404 NOT_FOUND: models/gemini-2.5-flash is no longer available")
                return SimpleNamespace(text=json.dumps(SAMPLE_AI_RECIPE), parsed=None)

        fallback_client = SimpleNamespace(models=FallbackModels())
        with (
            patch("backend.services.gemini_service.get_gemini_model", return_value="gemini-2.5-flash"),
            patch("backend.services.gemini_service.resolve_dish_image", return_value="https://example.com/paneer.jpg"),
        ):
            recipe = generate_recipe_with_gemini("Paneer Butter Masala", servings=2, client=fallback_client)
        self.assertEqual(calls, ["gemini-2.5-flash", "gemini-3.5-flash-lite"])
        self.assertEqual(recipe.dish_name, "Paneer Butter Masala")

    def test_api_generate_scale_shopping_history_and_favorites(self):
        # 1. Health & Platforms
        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.get_json()["database"], "sqlite")

        platforms = self.client.get("/api/shopping/platforms")
        self.assertEqual(platforms.status_code, 200)
        self.assertEqual(len(platforms.get_json()["platforms"]), 6)

        # 2. Generate recipe via mocked Gemini service
        fake_client = FakeGenaiClient(json.dumps(SAMPLE_AI_RECIPE))
        with (
            patch("backend.services.gemini_service.resolve_dish_image", return_value="https://example.com/paneer.jpg"),
            patch("backend.services.gemini_service.resolve_youtube_video_url", return_value="https://www.youtube.com/watch?v=test1234567"),
            patch(
                "backend.routes.recipe_routes.generate_recipe_with_gemini",
                side_effect=lambda dish_name, servings, dietary_preference: generate_recipe_with_gemini(
                    dish_name=dish_name,
                    servings=servings,
                    dietary_preference=dietary_preference,
                    client=fake_client,
                ),
            ),
        ):
            gen_resp = self.client.post(
                "/api/recipes/generate",
                json={"dish_name": "Paneer Butter Masala", "servings": 2, "dietary_preference": "veg"},
            )
        self.assertEqual(gen_resp.status_code, 200)
        gen_data = gen_resp.get_json()
        self.assertTrue(gen_data["success"])
        recipe = gen_data["recipe"]
        self.assertIsNotNone(recipe["id"])

        # 3. Verify SQLite search history & stored recipe retrieval
        hist_resp = self.client.get("/api/history")
        self.assertEqual(hist_resp.status_code, 200)
        self.assertEqual(hist_resp.get_json()["history"][0]["query"], "Paneer Butter Masala")

        fetch_resp = self.client.get(f"/api/recipes/{recipe['id']}")
        self.assertEqual(fetch_resp.status_code, 200)
        self.assertEqual(fetch_resp.get_json()["recipe"]["dish_name"], "Paneer Butter Masala")
        self.assertEqual(fetch_resp.get_json()["recipe"]["youtube_url"], "https://www.youtube.com/watch?v=test1234567")

        # 4. Scale recipe from 2 -> 4 servings
        scale_resp = self.client.post(
            "/api/recipes/scale",
            json={
                "ingredients": recipe["ingredients"],
                "base_servings": 2,
                "target_servings": 4,
            },
        )
        self.assertEqual(scale_resp.status_code, 200)
        scaled = scale_resp.get_json()["ingredients"]
        self.assertEqual(scaled[0]["display_quantity"], "400")

        # 5. Smart Shopping list (mark Butter & Salt as available, check honest pricing)
        shop_resp = self.client.post(
            "/api/shopping/generate",
            json={
                "ingredients": scaled,
                "available_ingredients": ["Butter", "Salt"],
                "preferred_platform": "zepto",
            },
        )
        self.assertEqual(shop_resp.status_code, 200)
        shop_data = shop_resp.get_json()
        self.assertEqual(shop_data["summary"]["available_count"], 2)
        self.assertEqual(shop_data["summary"]["missing_count"], 3)
        self.assertFalse(shop_data["cost_summary"]["has_price_data"])
        self.assertIsNone(shop_data["cost_summary"]["estimated_total"])

        # Verify actual pricing only when real price_data is provided
        shop_priced_resp = self.client.post(
            "/api/shopping/generate",
            json={
                "ingredients": scaled,
                "available_ingredients": ["Butter", "Salt"],
                "preferred_platform": "blinkit",
                "price_data": {"Paneer": 95.0, "Tomatoes": 30.0},
            },
        )
        priced_data = shop_priced_resp.get_json()
        self.assertTrue(priced_data["cost_summary"]["has_price_data"])
        self.assertEqual(priced_data["cost_summary"]["estimated_total"], 125.0)

        # 6. Favorites CRUD
        fav_save = self.client.post("/api/favorites", json={"recipe": recipe})
        self.assertEqual(fav_save.status_code, 201)
        fav_id = fav_save.get_json()["id"]

        fav_list = self.client.get("/api/favorites")
        self.assertEqual(len(fav_list.get_json()["favorites"]), 1)

        fav_del = self.client.delete(f"/api/favorites/{fav_id}")
        self.assertEqual(fav_del.status_code, 200)

        # 7. Clear search history
        clear_hist = self.client.delete("/api/history")
        self.assertEqual(clear_hist.status_code, 200)
        self.assertEqual(self.client.get("/api/history").get_json()["history"], [])

    def test_frontend_index_served(self):
        with self.client.get("/") as resp:
            self.assertEqual(resp.status_code, 200)
            self.assertIn(b"Find Recipe by Dish Name", resp.data)
            self.assertIn(b"What's in my Fridge", resp.data)
            self.assertIn(b"zb-animated-bg", resp.data)


if __name__ == "__main__":
    unittest.main()
