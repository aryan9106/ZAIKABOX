"""Smart grocery shopping list generation and platform link assembly."""

from __future__ import annotations

from typing import Any

from backend.services.image_service import build_ingredient_image_url
from backend.services.recipe_scaler import format_quantity
from backend.utils.shopping_links import (
    build_platform_links_for_item,
    get_all_platforms,
    get_platform,
)
from backend.validators.recipe_validator import IngredientItem


def generate_shopping_list(
    ingredients: list[IngredientItem],
    available_ingredients: list[str] | None = None,
    preferred_platform: str = "blinkit",
    price_data: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Build a structured shopping list separating available and missing ingredients."""
    available_set = {
        name.strip().lower()
        for name in (available_ingredients or [])
        if name and name.strip()
    }
    chosen_platform = get_platform(preferred_platform)
    supplied_prices = {
        k.strip().lower(): float(v)
        for k, v in (price_data or {}).items()
        if isinstance(v, (int, float)) and float(v) >= 0
    }

    all_items: list[dict[str, Any]] = []
    missing_items: list[dict[str, Any]] = []
    available_items: list[dict[str, Any]] = []

    priced_count = 0
    estimated_total = 0.0

    for item in ingredients:
        norm_name = item.name.strip().lower()
        is_available = norm_name in available_set
        display_qty = format_quantity(item.quantity) if item.quantity is not None else "To taste"
        qty_label = f"{display_qty} {item.unit}".strip() if item.unit else display_qty
        platform_links = build_platform_links_for_item(item.name)

        actual_price = supplied_prices.get(norm_name)
        if not is_available and actual_price is not None:
            priced_count += 1
            estimated_total += actual_price

        entry: dict[str, Any] = {
            "name": item.name,
            "quantity": item.quantity,
            "display_quantity": display_qty,
            "unit": item.unit,
            "quantity_label": qty_label,
            "category": item.category,
            "notes": item.notes,
            "image_url": item.image_url or build_ingredient_image_url(item.name),
            "is_available": is_available,
            "preferred_platform_url": platform_links[chosen_platform.id]["url"],
            "platform_links": platform_links,
            "actual_price": actual_price,
        }
        all_items.append(entry)
        if is_available:
            available_items.append(entry)
        else:
            missing_items.append(entry)

    checklist_lines = [
        f"[ ] {item['name']} — {item['quantity_label']}"
        for item in missing_items
    ]
    copy_text = "\n".join(checklist_lines) if checklist_lines else "All ingredients are already available!"

    has_live_pricing = priced_count > 0
    cost_summary = {
        "has_price_data": has_live_pricing,
        "priced_items_count": priced_count,
        "missing_items_count": len(missing_items),
        "estimated_total": round(estimated_total, 2) if has_live_pricing else None,
        "currency": "INR" if has_live_pricing else None,
        "note": (
            "Total reflects only verified prices provided for matched items."
            if has_live_pricing
            else "Live prices and stock are checked directly on each grocery platform."
        ),
    }

    return {
        "preferred_platform": chosen_platform.to_dict(),
        "platforms": get_all_platforms(),
        "summary": {
            "total_ingredients": len(all_items),
            "available_count": len(available_items),
            "missing_count": len(missing_items),
        },
        "all_ingredients": all_items,
        "missing_ingredients": missing_items,
        "available_ingredients": available_items,
        "copy_text": copy_text,
        "cost_summary": cost_summary,
    }
