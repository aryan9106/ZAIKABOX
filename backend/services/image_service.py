"""Dish and ingredient image URL resolution with safe fallbacks."""

from __future__ import annotations

import re
from functools import lru_cache
from urllib.parse import quote

import requests

# Common prep/descriptor adjectives to strip when resolving base ingredient thumbnails
_PREP_WORDS = {
    "fresh",
    "chopped",
    "finely",
    "roughly",
    "minced",
    "grated",
    "sliced",
    "diced",
    "crushed",
    "powdered",
    "ground",
    "melted",
    "warm",
    "cold",
    "hot",
    "boiled",
    "roasted",
    "toasted",
    "large",
    "medium",
    "small",
    "whole",
    "boneless",
    "skinless",
    "unsalted",
    "salted",
    "raw",
    "ripe",
    "dried",
    "dry",
    "optional",
    "cubed",
    "shredded",
    "peeled",
    "deseeded",
    "slit",
}

# Map common Indian/global ingredient aliases to TheMealDB ingredient thumbnail names
_INGREDIENT_ALIASES = {
    "paneer": "Paneer",
    "cottage cheese": "Paneer",
    "curd": "Yogurt",
    "dahi": "Yogurt",
    "yogurt": "Yogurt",
    "coriander": "Coriander",
    "cilantro": "Coriander",
    "coriander leaves": "Coriander",
    "dhania": "Coriander",
    "tomato": "Tomatoes",
    "tomatoes": "Tomatoes",
    "tomato puree": "Tomato Puree",
    "onion": "Onion",
    "onions": "Onion",
    "garlic": "Garlic",
    "ginger": "Ginger",
    "ginger garlic paste": "Ginger",
    "butter": "Butter",
    "ghee": "Ghee",
    "oil": "Vegetable Oil",
    "cooking oil": "Vegetable Oil",
    "olive oil": "Olive Oil",
    "cream": "Heavy Cream",
    "fresh cream": "Heavy Cream",
    "heavy cream": "Heavy Cream",
    "milk": "Milk",
    "cheese": "Cheese",
    "mozzarella": "Mozzarella",
    "mozzarella cheese": "Mozzarella",
    "chicken": "Chicken",
    "chicken breast": "Chicken Breasts",
    "potato": "Potatoes",
    "potatoes": "Potatoes",
    "rice": "Basmati Rice",
    "basmati rice": "Basmati Rice",
    "flour": "Plain Flour",
    "all purpose flour": "Plain Flour",
    "maida": "Plain Flour",
    "turmeric": "Turmeric",
    "turmeric powder": "Turmeric",
    "cumin": "Cumin",
    "cumin seeds": "Cumin Seeds",
    "jeera": "Cumin Seeds",
    "garam masala": "Garam Masala",
    "red chili powder": "Chilli Powder",
    "chilli powder": "Chilli Powder",
    "chili powder": "Chilli Powder",
    "green chili": "Green Chilli",
    "green chillies": "Green Chilli",
    "capsicum": "Green Pepper",
    "bell pepper": "Red Pepper",
    "carrot": "Carrots",
    "peas": "Peas",
    "green peas": "Peas",
    "lemon": "Lemon",
    "lemon juice": "Lemon Juice",
    "salt": "Salt",
    "sugar": "Sugar",
    "cashews": "Cashew Nuts",
    "cashew nuts": "Cashew Nuts",
    "soy sauce": "Soy Sauce",
    "vinegar": "Vinegar",
    "cabbage": "Cabbage",
    "cauliflower": "Cauliflower",
    "bread": "Bread",
    "pav": "Bun",
    "yeast": "Yeast",
    "egg": "Eggs",
    "eggs": "Eggs",
    "mustard seeds": "Mustard Seeds",
    "curry leaves": "Curry Leaves",
    "cardamom": "Cardamom",
    "cinnamon": "Cinnamon",
    "cloves": "Cloves",
    "bay leaf": "Bay Leaf",
    "fenugreek": "Fenugreek",
    "kasuri methi": "Fenugreek",
}

DEFAULT_FOOD_SVG = (
    "data:image/svg+xml;utf8,"
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 800 500'>"
    "<defs><linearGradient id='g' x1='0' y1='0' x2='1' y2='1'>"
    "<stop offset='0%25' stop-color='%23f59e0b'/><stop offset='100%25' stop-color='%23ef4444'/>"
    "</linearGradient></defs>"
    "<rect width='800' height='500' fill='url(%23g)'/>"
    "<circle cx='400' cy='250' r='135' fill='rgba(255,255,255,0.18)'/>"
    "<circle cx='400' cy='250' r='100' fill='rgba(255,255,255,0.92)'/>"
    "<text x='400' y='272' text-anchor='middle' font-size='84'>🍽️</text>"
    "</svg>"
)


def build_ingredient_image_url(ingredient_name: str) -> str:
    """Return a clean TheMealDB ingredient thumbnail URL for an ingredient name."""
    raw = re.sub(r"\([^)]*\)", "", ingredient_name or "").strip().lower()
    if raw in _INGREDIENT_ALIASES:
        canonical = _INGREDIENT_ALIASES[raw]
        return f"https://www.themealdb.com/images/ingredients/{quote(canonical)}-Small.png"

    words = [w for w in re.split(r"[\s,/]+", raw) if w and w not in _PREP_WORDS]
    cleaned = " ".join(words).strip()
    if cleaned in _INGREDIENT_ALIASES:
        canonical = _INGREDIENT_ALIASES[cleaned]
        return f"https://www.themealdb.com/images/ingredients/{quote(canonical)}-Small.png"

    title_name = cleaned.title() if cleaned else ingredient_name.strip().title()
    return f"https://www.themealdb.com/images/ingredients/{quote(title_name)}-Small.png"


@lru_cache(maxsize=128)
def resolve_dish_image(dish_name: str) -> str:
    """Look up a real food photograph URL via TheMealDB or Wikipedia summary API."""
    query = re.sub(r"\s+", " ", (dish_name or "")).strip()
    if not query:
        return DEFAULT_FOOD_SVG

    # 1. Try TheMealDB dish search (fast, real culinary photos)
    try:
        resp = requests.get(
            "https://www.themealdb.com/api/json/v1/1/search.php",
            params={"s": query},
            timeout=3.5,
        )
        if resp.ok:
            meals = resp.json().get("meals") or []
            if meals and meals[0].get("strMealThumb"):
                return str(meals[0]["strMealThumb"])
    except requests.RequestException:
        pass

    # 2. Try Wikipedia REST API page summary thumbnail (works great for Indian/global dishes)
    candidates = [query.title(), f"{query.title()} (food)", query.replace(" ", "_")]
    headers = {"User-Agent": "ZaikaBoxRecipeApp/1.0 (https://github.com/Pranay-Suthar/ZAIKABOX)"}
    for candidate in candidates:
        try:
            wiki_url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{quote(candidate)}"
            resp = requests.get(wiki_url, headers=headers, timeout=3.5)
            if resp.ok:
                data = resp.json()
                thumb = (data.get("originalimage") or {}).get("source") or (
                    data.get("thumbnail") or {}
                ).get("source")
                if thumb:
                    return str(thumb)
        except requests.RequestException:
            continue

    return DEFAULT_FOOD_SVG


@lru_cache(maxsize=128)
def resolve_youtube_video_url(dish_name: str) -> str:
    """Resolve a direct playable YouTube recipe video URL with search fallback."""
    query = re.sub(r"\s+", " ", (dish_name or "")).strip()
    search_term = f"{query} recipe" if query else "cooking recipe"
    fallback_url = f"https://www.youtube.com/results?search_query={quote(search_term)}"
    if not query:
        return fallback_url

    # 1. Check TheMealDB for a curated recipe YouTube link
    try:
        resp = requests.get(
            "https://www.themealdb.com/api/json/v1/1/search.php",
            params={"s": query},
            timeout=3.5,
        )
        if resp.ok:
            meals = resp.json().get("meals") or []
            if meals and meals[0].get("strYoutube"):
                yt = str(meals[0]["strYoutube"]).strip()
                if "youtube.com/watch" in yt or "youtu.be/" in yt:
                    return yt
    except requests.RequestException:
        pass

    # 2. Extract top recipe videoId from YouTube search results so clicking plays directly
    try:
        resp = requests.get(
            "https://www.youtube.com/results",
            params={"search_query": search_term},
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=3.5,
        )
        if resp.ok:
            match = re.search(r'"videoId":"([A-Za-z0-9_-]{11})"', resp.text)
            if match:
                return f"https://www.youtube.com/watch?v={match.group(1)}"
    except requests.RequestException:
        pass

    return fallback_url
