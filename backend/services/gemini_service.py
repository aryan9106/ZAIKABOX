"""Secure Gemini AI integration for structured recipe generation."""

from __future__ import annotations

from typing import Literal

from google import genai
from google.genai import types
from pydantic import BaseModel

from backend.config import DEFAULT_GEMINI_MODEL, get_gemini_api_key, get_gemini_model
from backend.services.image_service import (
    build_ingredient_image_url,
    resolve_dish_image,
    resolve_youtube_video_url,
)
from backend.validators.recipe_validator import (
    GeminiRecipeOutput,
    RecipeValidationError,
    ValidatedRecipe,
    validate_recipe_payload,
)


class _WireIngredient(BaseModel):
    name: str
    quantity: float | None = None
    unit: str
    category: str
    notes: str = ""


class _WireNutrition(BaseModel):
    calories: str
    protein: str
    carbohydrates: str
    fat: str
    fiber: str = "N/A"


class _WireRecipeSchema(BaseModel):
    """Unconstrained schema for Gemini JSON grammar compilation; strict bounds are enforced by GeminiRecipeOutput."""

    dish_name: str
    description: str
    cuisine: str
    dietary_type: Literal["Vegetarian", "Non-Vegetarian"]
    prep_time: str
    cook_time: str
    difficulty: Literal["Easy", "Medium", "Hard"]
    servings: int
    ingredients: list[_WireIngredient]
    instructions: list[str]
    cooking_tips: list[str]
    nutrition: _WireNutrition


class GeminiConfigError(RuntimeError):
    """Raised when GEMINI_API_KEY is missing or invalid."""


class GeminiGenerationError(RuntimeError):
    """Raised when the Gemini API request fails."""


def _build_prompt(
    dish_name: str,
    servings: int,
    dietary_preference: Literal["all", "veg", "non-veg"],
) -> str:
    dietary_instruction = {
        "veg": (
            "The user specifically requested a STRICTLY VEGETARIAN version "
            "(no meat, poultry, fish, seafood, or eggs unless plant-based substitutes are used)."
        ),
        "non-veg": (
            "The user requested a NON-VEGETARIAN version if applicable to the dish, "
            "using authentic protein ingredients."
        ),
        "all": (
            "Use the most authentic traditional preparation for the dish and accurately "
            "label dietary_type as 'Vegetarian' or 'Non-Vegetarian'."
        ),
    }[dietary_preference]

    return f"""
Generate a complete, authentic, restaurant-quality home recipe for "{dish_name}" scaled accurately for {servings} servings.

Requirements:
1. {dietary_instruction}
2. Provide exact numeric quantities for every ingredient (e.g., 250, 1.5, 2) and standard units (g, kg, ml, cup, tbsp, tsp, piece, medium, pinch, to taste). For unmeasured items like salt to taste, set quantity to null and unit to "to taste".
3. Group ingredients cleanly using categories such as Vegetables, Dairy, Spices, Meat, Seafood, Grains, Oils & Sauces, or Pantry.
4. Keep ingredient names clean and grocery-searchable (e.g., "Paneer", "Tomatoes", "Heavy Cream", "Garam Masala") and put prep details like "finely chopped" or "cubed" in the `notes` field.
5. Provide clear, numbered-ready step-by-step cooking instructions (each item should be one concise actionable step without leading numbers).
6. Include 3-5 genuinely helpful cooking tips.
7. Include realistic estimated nutrition per serving (calories, protein, carbohydrates, fat, fiber with units like "380 kcal", "14g").
8. Ensure servings equals {servings}.
""".strip()


def generate_recipe_with_gemini(
    dish_name: str,
    servings: int = 2,
    dietary_preference: Literal["all", "veg", "non-veg"] = "all",
    client: genai.Client | None = None,
) -> ValidatedRecipe:
    """Call Gemini API on the backend, validate JSON output, and enrich image URLs."""
    api_key = get_gemini_api_key()
    if client is None and not api_key:
        raise GeminiConfigError(
            "GEMINI_API_KEY is not configured. Add GEMINI_API_KEY to a .env file in the project root "
            "or set it as an environment variable, then restart the backend."
        )

    active_client = client or genai.Client(api_key=api_key)
    prompt = _build_prompt(dish_name=dish_name, servings=servings, dietary_preference=dietary_preference)
    generation_config = types.GenerateContentConfig(
        system_instruction=(
            "You are ZaikaBox's expert culinary AI chef. "
            "Always return accurate, structured JSON matching the requested schema."
        ),
        temperature=0.4,
        response_mime_type="application/json",
        response_schema=_WireRecipeSchema,
    )

    candidate_models: list[str] = []
    for model_name in (get_gemini_model(), DEFAULT_GEMINI_MODEL, "gemini-2.5-flash-lite"):
        if model_name and model_name not in candidate_models:
            candidate_models.append(model_name)

    response = None
    last_exc: Exception | None = None
    for index, model_name in enumerate(candidate_models):
        try:
            response = active_client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=generation_config,
            )
            last_exc = None
            break
        except Exception as exc:
            last_exc = exc
            err_text = str(exc).lower()
            is_model_not_found = (
                "404" in err_text
                or "not_found" in err_text
                or "no longer available" in err_text
            )
            if is_model_not_found and index < len(candidate_models) - 1:
                continue
            raise GeminiGenerationError(f"Gemini API request failed: {exc}") from exc

    if response is None and last_exc is not None:
        raise GeminiGenerationError(f"Gemini API request failed: {last_exc}") from last_exc

    parsed_payload: GeminiRecipeOutput | None = None
    if getattr(response, "parsed", None) is not None:
        parsed_obj = response.parsed
        if isinstance(parsed_obj, GeminiRecipeOutput):
            parsed_payload = parsed_obj
        elif isinstance(parsed_obj, BaseModel):
            parsed_payload = validate_recipe_payload(parsed_obj.model_dump())
        elif isinstance(parsed_obj, dict):
            parsed_payload = validate_recipe_payload(parsed_obj)

    if parsed_payload is None:
        raw_text = getattr(response, "text", "") or ""
        parsed_payload = validate_recipe_payload(raw_text)

    # Ensure servings matches requested servings and attach ingredient/dish image URLs
    enriched_ingredients = []
    for item in parsed_payload.ingredients:
        enriched_ingredients.append(
            item.model_copy(
                update={
                    "image_url": item.image_url or build_ingredient_image_url(item.name),
                }
            )
        )

    dish_title = parsed_payload.dish_name or dish_name
    dish_image = resolve_dish_image(dish_title)
    youtube_url = resolve_youtube_video_url(dish_title)

    return ValidatedRecipe(
        **parsed_payload.model_dump(exclude={"ingredients"}),
        ingredients=enriched_ingredients,
        dish_image_url=dish_image,
        youtube_url=youtube_url,
        base_servings=parsed_payload.servings,
    )
