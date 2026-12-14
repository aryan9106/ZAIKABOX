"""Ingredient quantity calculation and formatting utilities."""

from __future__ import annotations

from typing import Any

from backend.services.image_service import build_ingredient_image_url
from backend.validators.recipe_validator import IngredientItem


def format_quantity(value: float | None) -> str:
    """Format a scaled numeric quantity cleanly without ugly floating-point artifacts."""
    if value is None:
        return ""
    rounded = round(float(value), 2)
    if abs(rounded - round(rounded)) < 1e-6:
        return str(int(round(rounded)))
    # Trim trailing zeros (e.g. 1.50 -> "1.5", 0.25 -> "0.25")
    text = f"{rounded:.2f}".rstrip("0").rstrip(".")
    return text


def scale_ingredients(
    ingredients: list[IngredientItem],
    base_servings: int,
    target_servings: int,
) -> list[dict[str, Any]]:
    """Scale ingredient quantities proportionally from base_servings to target_servings."""
    if base_servings <= 0:
        raise ValueError("base_servings must be at least 1.")
    if target_servings <= 0:
        raise ValueError("target_servings must be at least 1.")

    factor = target_servings / base_servings
    scaled: list[dict[str, Any]] = []

    for item in ingredients:
        if item.quantity is not None:
            new_qty = round(item.quantity * factor, 2)
            display_qty = format_quantity(new_qty)
        else:
            new_qty = None
            display_qty = "To taste"

        scaled.append(
            {
                "name": item.name,
                "quantity": new_qty,
                "display_quantity": display_qty,
                "unit": item.unit,
                "category": item.category,
                "notes": item.notes,
                "image_url": item.image_url or build_ingredient_image_url(item.name),
            }
        )

    return scaled
