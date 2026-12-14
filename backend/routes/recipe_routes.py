"""Recipe generation, scaling, search history, and favorites API endpoints."""

from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request
from pydantic import ValidationError

from backend.database import (
    add_favorite,
    clear_search_history,
    get_recent_searches,
    get_recipe_by_id,
    list_favorites,
    record_search_history,
    remove_favorite,
    save_recipe,
)
from backend.services.gemini_service import (
    GeminiConfigError,
    GeminiGenerationError,
    generate_recipe_with_gemini,
)
from backend.services.recipe_scaler import scale_ingredients
from backend.validators.recipe_validator import (
    DishGenerateRequest,
    RecipeScaleRequest,
    RecipeValidationError,
)

recipe_bp = Blueprint("recipes", __name__, url_prefix="/api")


def _get_db_path():
    return current_app.config.get("DB_PATH")


@recipe_bp.route("/recipes/generate", methods=["POST"])
def generate_recipe():
    """Generate a structured recipe for a dish name using Gemini AI."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"success": False, "error": "Invalid JSON request body."}), 400

    try:
        req_data = DishGenerateRequest.model_validate(payload)
    except ValidationError as exc:
        return jsonify({"success": False, "error": "Invalid dish request parameters.", "details": exc.errors()}), 400

    try:
        recipe = generate_recipe_with_gemini(
            dish_name=req_data.dish_name,
            servings=req_data.servings,
            dietary_preference=req_data.dietary_preference,
        )
    except GeminiConfigError as exc:
        return jsonify(
            {
                "success": False,
                "code": "GEMINI_API_KEY_MISSING",
                "error": str(exc),
            }
        ), 503
    except RecipeValidationError as exc:
        return jsonify(
            {
                "success": False,
                "code": "RECIPE_VALIDATION_FAILED",
                "error": str(exc),
            }
        ), 502
    except GeminiGenerationError as exc:
        return jsonify(
            {
                "success": False,
                "code": "GEMINI_GENERATION_FAILED",
                "error": str(exc),
            }
        ), 502

    recipe_dict = recipe.model_dump()
    db_path = _get_db_path()
    recipe_id = save_recipe(recipe_dict, db_path=db_path)
    recipe_dict["id"] = recipe_id

    record_search_history(
        query=req_data.dish_name,
        servings=req_data.servings,
        dietary_preference=req_data.dietary_preference,
        recipe_id=recipe_id,
        db_path=db_path,
    )

    return jsonify({"success": True, "recipe": recipe_dict}), 200


@recipe_bp.route("/recipes/scale", methods=["POST"])
def scale_recipe():
    """Dynamically scale ingredient quantities for a target serving count."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"success": False, "error": "Invalid JSON request body."}), 400

    try:
        req_data = RecipeScaleRequest.model_validate(payload)
    except ValidationError as exc:
        return jsonify({"success": False, "error": "Invalid scaling parameters.", "details": exc.errors()}), 400

    scaled_items = scale_ingredients(
        ingredients=req_data.ingredients,
        base_servings=req_data.base_servings,
        target_servings=req_data.target_servings,
    )

    return jsonify(
        {
            "success": True,
            "base_servings": req_data.base_servings,
            "target_servings": req_data.target_servings,
            "ingredients": scaled_items,
        }
    ), 200


@recipe_bp.route("/recipes/<int:recipe_id>", methods=["GET"])
def fetch_recipe(recipe_id: int):
    """Retrieve a stored recipe by ID from SQLite."""
    recipe = get_recipe_by_id(recipe_id, db_path=_get_db_path())
    if not recipe:
        return jsonify({"success": False, "error": "Recipe not found."}), 404
    return jsonify({"success": True, "recipe": recipe}), 200


@recipe_bp.route("/history", methods=["GET"])
def fetch_history():
    """Return recent dish searches."""
    limit = request.args.get("limit", default=10, type=int)
    history = get_recent_searches(limit=limit, db_path=_get_db_path())
    return jsonify({"success": True, "history": history}), 200


@recipe_bp.route("/history", methods=["DELETE"])
def delete_history():
    """Clear all recorded search history."""
    clear_search_history(db_path=_get_db_path())
    return jsonify({"success": True}), 200


@recipe_bp.route("/favorites", methods=["GET"])
def get_favorites():
    """List saved favorite AI recipes."""
    limit = request.args.get("limit", default=20, type=int)
    favorites = list_favorites(limit=limit, db_path=_get_db_path())
    return jsonify({"success": True, "favorites": favorites}), 200


@recipe_bp.route("/favorites", methods=["POST"])
def save_favorite():
    """Save a recipe to SQLite favorites."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or not isinstance(payload.get("recipe"), dict):
        return jsonify({"success": False, "error": "Request must contain a 'recipe' object."}), 400

    try:
        result = add_favorite(payload["recipe"], db_path=_get_db_path())
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400

    return jsonify({"success": True, **result}), 201


@recipe_bp.route("/favorites/<int:favorite_id>", methods=["DELETE"])
def delete_favorite(favorite_id: int):
    """Remove a saved favorite recipe."""
    removed = remove_favorite(favorite_id, db_path=_get_db_path())
    if not removed:
        return jsonify({"success": False, "error": "Favorite not found."}), 404
    return jsonify({"success": True}), 200
