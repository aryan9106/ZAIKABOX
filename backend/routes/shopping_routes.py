"""Smart grocery shopping list and platform URL endpoints."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from pydantic import ValidationError

from backend.services.shopping_service import generate_shopping_list
from backend.utils.shopping_links import get_all_platforms
from backend.validators.recipe_validator import ShoppingGenerateRequest

shopping_bp = Blueprint("shopping", __name__, url_prefix="/api/shopping")


@shopping_bp.route("/platforms", methods=["GET"])
def list_platforms():
    """Return all six supported quick-commerce & grocery shopping platforms."""
    return jsonify({"success": True, "platforms": get_all_platforms()}), 200


@shopping_bp.route("/generate", methods=["POST"])
def build_shopping_list():
    """Generate a smart grocery shopping list with genuine platform search URLs."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"success": False, "error": "Invalid JSON request body."}), 400

    try:
        req_data = ShoppingGenerateRequest.model_validate(payload)
    except ValidationError as exc:
        return jsonify({"success": False, "error": "Invalid shopping list request.", "details": exc.errors()}), 400

    shopping_list = generate_shopping_list(
        ingredients=req_data.ingredients,
        available_ingredients=req_data.available_ingredients,
        preferred_platform=req_data.preferred_platform,
        price_data=req_data.price_data,
    )

    return jsonify({"success": True, **shopping_list}), 200
