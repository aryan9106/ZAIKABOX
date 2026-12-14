"""Pydantic schemas and validators for recipe generation, scaling, and shopping."""

from __future__ import annotations

import json
import re
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError, field_validator


class RecipeValidationError(ValueError):
    """Raised when AI or user-supplied recipe data fails validation."""


class IngredientItem(BaseModel):
    """Validated ingredient entry with numeric quantity for scaling."""

    name: str = Field(..., min_length=1, max_length=120)
    quantity: float | None = Field(default=None, ge=0)
    unit: str = Field(default="", max_length=40)
    category: str = Field(default="Pantry", max_length=50)
    notes: str = Field(default="", max_length=120)
    image_url: str = Field(default="")

    @field_validator("name", "unit", "category", "notes", mode="before")
    @classmethod
    def _clean_text(cls, value: Any) -> str:
        if value is None:
            return ""
        return re.sub(r"\s+", " ", str(value)).strip()

    @field_validator("quantity", mode="before")
    @classmethod
    def _parse_quantity(cls, value: Any) -> float | None:
        if value is None or value == "":
            return None
        if isinstance(value, (int, float)):
            return round(float(value), 4)
        text = str(value).strip()
        if not text:
            return None
        # Support mixed fractions like "1 1/2" or simple fractions like "1/2"
        mixed = re.match(r"^(\d+)\s+(\d+)/(\d+)$", text)
        if mixed:
            whole, num, den = map(int, mixed.groups())
            if den != 0:
                return round(whole + num / den, 4)
        frac = re.match(r"^(\d+)/(\d+)$", text)
        if frac:
            num, den = map(int, frac.groups())
            if den != 0:
                return round(num / den, 4)
        try:
            return round(float(text), 4)
        except ValueError:
            return None


class NutritionInfo(BaseModel):
    """Estimated nutritional breakdown per serving."""

    calories: str = Field(..., min_length=1, max_length=40)
    protein: str = Field(..., min_length=1, max_length=40)
    carbohydrates: str = Field(..., min_length=1, max_length=40)
    fat: str = Field(..., min_length=1, max_length=40)
    fiber: str = Field(default="N/A", max_length=40)

    @field_validator("calories", "protein", "carbohydrates", "fat", "fiber", mode="before")
    @classmethod
    def _stringify_macro(cls, value: Any) -> str:
        if value is None:
            return "N/A"
        text = str(value).strip()
        return text or "N/A"


class GeminiRecipeOutput(BaseModel):
    """Strict structured JSON schema expected from Gemini AI."""

    dish_name: str = Field(..., min_length=2, max_length=150)
    description: str = Field(..., min_length=10, max_length=800)
    cuisine: str = Field(default="International", max_length=60)
    dietary_type: Literal["Vegetarian", "Non-Vegetarian"] = Field(default="Vegetarian")
    prep_time: str = Field(..., min_length=2, max_length=50)
    cook_time: str = Field(..., min_length=2, max_length=50)
    difficulty: Literal["Easy", "Medium", "Hard"] = Field(default="Medium")
    servings: int = Field(..., ge=1, le=50)
    ingredients: list[IngredientItem] = Field(..., min_length=2, max_length=50)
    instructions: list[str] = Field(..., min_length=2, max_length=40)
    cooking_tips: list[str] = Field(default_factory=list, max_length=15)
    nutrition: NutritionInfo

    @field_validator("dish_name", "description", "cuisine", "prep_time", "cook_time", mode="before")
    @classmethod
    def _strip_strings(cls, value: Any) -> str:
        if value is None:
            return ""
        return re.sub(r"\s+", " ", str(value)).strip()

    @field_validator("dietary_type", mode="before")
    @classmethod
    def _normalize_dietary_type(cls, value: Any) -> str:
        text = str(value or "").strip().lower()
        if "non" in text:
            return "Non-Vegetarian"
        return "Vegetarian"

    @field_validator("difficulty", mode="before")
    @classmethod
    def _normalize_difficulty(cls, value: Any) -> str:
        text = str(value or "").strip().lower()
        if text in {"easy", "beginner", "simple"}:
            return "Easy"
        if text in {"hard", "expert", "advanced", "difficult"}:
            return "Hard"
        return "Medium"

    @field_validator("instructions", "cooking_tips", mode="before")
    @classmethod
    def _clean_string_list(cls, value: Any) -> list[str]:
        if not isinstance(value, list):
            return []
        cleaned: list[str] = []
        for item in value:
            text = re.sub(r"^\d+[.)]\s*", "", str(item or "")).strip()
            if text:
                cleaned.append(text)
        return cleaned


class ValidatedRecipe(GeminiRecipeOutput):
    """Full validated recipe returned to clients and persisted in SQLite."""

    id: int | None = None
    dish_image_url: str = ""
    youtube_url: str = ""
    base_servings: int = Field(default=2, ge=1, le=50)


class DishGenerateRequest(BaseModel):
    """Input validation for POST /api/recipes/generate."""

    dish_name: str = Field(..., min_length=2, max_length=120)
    servings: int = Field(default=2, ge=1, le=50)
    dietary_preference: Literal["all", "veg", "non-veg"] = Field(default="all")

    @field_validator("dish_name", mode="before")
    @classmethod
    def _clean_dish_name(cls, value: Any) -> str:
        return re.sub(r"\s+", " ", str(value or "")).strip()

    @field_validator("dietary_preference", mode="before")
    @classmethod
    def _normalize_pref(cls, value: Any) -> str:
        text = str(value or "all").strip().lower()
        if text in {"veg", "vegetarian"}:
            return "veg"
        if text in {"non-veg", "non_veg", "non-vegetarian", "nonveg"}:
            return "non-veg"
        return "all"


class RecipeScaleRequest(BaseModel):
    """Input validation for POST /api/recipes/scale."""

    ingredients: list[IngredientItem] = Field(..., min_length=1, max_length=60)
    base_servings: int = Field(..., ge=1, le=50)
    target_servings: int = Field(..., ge=1, le=50)


class ShoppingGenerateRequest(BaseModel):
    """Input validation for POST /api/shopping/generate."""

    ingredients: list[IngredientItem] = Field(..., min_length=1, max_length=60)
    available_ingredients: list[str] = Field(default_factory=list)
    preferred_platform: str = Field(default="blinkit", max_length=40)
    price_data: dict[str, float] = Field(default_factory=dict)


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Extract and parse a JSON object from model output (handles optional markdown fences)."""
    if not raw_text or not raw_text.strip():
        raise RecipeValidationError("Empty response received from AI model.")

    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if not match:
            raise RecipeValidationError("AI response did not contain valid JSON.")
        try:
            parsed = json.loads(match.group(0))
        except json.JSONDecodeError as exc:
            raise RecipeValidationError(f"Malformed JSON from AI response: {exc}") from exc

    if not isinstance(parsed, dict):
        raise RecipeValidationError("Expected a JSON object for recipe output.")
    return parsed


def validate_recipe_payload(raw_payload: str | dict[str, Any]) -> GeminiRecipeOutput:
    """Validate raw JSON string or dict against GeminiRecipeOutput schema."""
    data = extract_json_object(raw_payload) if isinstance(raw_payload, str) else raw_payload
    try:
        return GeminiRecipeOutput.model_validate(data)
    except ValidationError as exc:
        raise RecipeValidationError(f"Recipe JSON validation failed: {exc}") from exc
