"""SQLite persistence layer for recipes, search history, and favorite dishes."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from backend.config import DB_PATH


def _ensure_parent_dir(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)


@contextmanager
def get_connection(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection configured with row factory and foreign keys."""
    target = Path(db_path or DB_PATH)
    _ensure_parent_dir(target)
    conn = sqlite3.connect(str(target))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> None:
    """Create database tables if they do not yet exist."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS recipes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                dish_name TEXT NOT NULL,
                description TEXT NOT NULL,
                cuisine TEXT NOT NULL DEFAULT 'International',
                dietary_type TEXT NOT NULL DEFAULT 'Vegetarian',
                prep_time TEXT NOT NULL,
                cook_time TEXT NOT NULL,
                difficulty TEXT NOT NULL,
                servings INTEGER NOT NULL,
                dish_image_url TEXT NOT NULL DEFAULT '',
                youtube_url TEXT NOT NULL DEFAULT '',
                ingredients_json TEXT NOT NULL,
                instructions_json TEXT NOT NULL,
                cooking_tips_json TEXT NOT NULL,
                nutrition_json TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS search_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                query TEXT NOT NULL,
                servings INTEGER NOT NULL DEFAULT 2,
                dietary_preference TEXT NOT NULL DEFAULT 'all',
                recipe_id INTEGER,
                searched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (recipe_id) REFERENCES recipes(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS favorites (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recipe_id INTEGER UNIQUE,
                dish_name TEXT NOT NULL,
                dish_image_url TEXT NOT NULL DEFAULT '',
                dietary_type TEXT NOT NULL DEFAULT 'Vegetarian',
                servings INTEGER NOT NULL DEFAULT 2,
                recipe_json TEXT NOT NULL,
                saved_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (recipe_id) REFERENCES recipes(id) ON DELETE SET NULL
            );
            """
        )
        # Ensure older existing SQLite databases receive the youtube_url column safely
        existing_cols = {
            row["name"] for row in conn.execute("PRAGMA table_info(recipes)").fetchall()
        }
        if "youtube_url" not in existing_cols:
            conn.execute("ALTER TABLE recipes ADD COLUMN youtube_url TEXT NOT NULL DEFAULT ''")


def save_recipe(recipe: dict[str, Any], db_path: Path | None = None) -> int:
    """Persist a validated recipe and return its inserted ID."""
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO recipes (
                dish_name, description, cuisine, dietary_type,
                prep_time, cook_time, difficulty, servings,
                dish_image_url, youtube_url, ingredients_json, instructions_json,
                cooking_tips_json, nutrition_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                recipe["dish_name"],
                recipe["description"],
                recipe.get("cuisine", "International"),
                recipe.get("dietary_type", "Vegetarian"),
                recipe["prep_time"],
                recipe["cook_time"],
                recipe["difficulty"],
                int(recipe["servings"]),
                recipe.get("dish_image_url", ""),
                recipe.get("youtube_url", ""),
                json.dumps(recipe["ingredients"]),
                json.dumps(recipe["instructions"]),
                json.dumps(recipe.get("cooking_tips", [])),
                json.dumps(recipe["nutrition"]),
            ),
        )
        return int(cursor.lastrowid)


def get_recipe_by_id(recipe_id: int, db_path: Path | None = None) -> dict[str, Any] | None:
    """Fetch a stored recipe by primary key."""
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
        if not row:
            return None
        return {
            "id": row["id"],
            "dish_name": row["dish_name"],
            "description": row["description"],
            "cuisine": row["cuisine"],
            "dietary_type": row["dietary_type"],
            "prep_time": row["prep_time"],
            "cook_time": row["cook_time"],
            "difficulty": row["difficulty"],
            "servings": row["servings"],
            "base_servings": row["servings"],
            "dish_image_url": row["dish_image_url"],
            "youtube_url": row["youtube_url"] if "youtube_url" in row.keys() else "",
            "ingredients": json.loads(row["ingredients_json"]),
            "instructions": json.loads(row["instructions_json"]),
            "cooking_tips": json.loads(row["cooking_tips_json"]),
            "nutrition": json.loads(row["nutrition_json"]),
            "created_at": row["created_at"],
        }


def record_search_history(
    query: str,
    servings: int = 2,
    dietary_preference: str = "all",
    recipe_id: int | None = None,
    db_path: Path | None = None,
) -> int:
    """Record a dish search entry (deduplicating the latest identical search query)."""
    clean_query = query.strip()
    with get_connection(db_path) as conn:
        conn.execute(
            "DELETE FROM search_history WHERE LOWER(query) = LOWER(?)",
            (clean_query,),
        )
        cursor = conn.execute(
            """
            INSERT INTO search_history (query, servings, dietary_preference, recipe_id)
            VALUES (?, ?, ?, ?)
            """,
            (clean_query, int(servings), dietary_preference, recipe_id),
        )
        return int(cursor.lastrowid)


def get_recent_searches(limit: int = 10, db_path: Path | None = None) -> list[dict[str, Any]]:
    """Return recent dish searches ordered newest-first."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, query, servings, dietary_preference, recipe_id, searched_at
            FROM search_history
            ORDER BY id DESC
            LIMIT ?
            """,
            (max(1, min(limit, 50)),),
        ).fetchall()
        return [dict(row) for row in rows]


def clear_search_history(db_path: Path | None = None) -> None:
    """Delete all search history records."""
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM search_history")


def add_favorite(recipe: dict[str, Any], db_path: Path | None = None) -> dict[str, Any]:
    """Save a recipe to favorites (or return existing favorite if already saved)."""
    recipe_id = recipe.get("id")
    dish_name = str(recipe.get("dish_name", "")).strip()
    if not dish_name:
        raise ValueError("Recipe dish_name is required to save favorite.")

    with get_connection(db_path) as conn:
        if recipe_id is not None:
            existing = conn.execute(
                "SELECT id FROM favorites WHERE recipe_id = ?",
                (recipe_id,),
            ).fetchone()
            if existing:
                return {"id": existing["id"], "already_saved": True}

        existing_by_name = conn.execute(
            "SELECT id FROM favorites WHERE LOWER(dish_name) = LOWER(?)",
            (dish_name,),
        ).fetchone()
        if existing_by_name:
            return {"id": existing_by_name["id"], "already_saved": True}

        cursor = conn.execute(
            """
            INSERT INTO favorites (recipe_id, dish_name, dish_image_url, dietary_type, servings, recipe_json)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                recipe_id,
                dish_name,
                recipe.get("dish_image_url", ""),
                recipe.get("dietary_type", "Vegetarian"),
                int(recipe.get("servings", 2)),
                json.dumps(recipe),
            ),
        )
        return {"id": int(cursor.lastrowid), "already_saved": False}


def list_favorites(limit: int = 20, db_path: Path | None = None) -> list[dict[str, Any]]:
    """Return saved favorite AI recipes."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, recipe_id, dish_name, dish_image_url, dietary_type, servings, recipe_json, saved_at
            FROM favorites
            ORDER BY id DESC
            LIMIT ?
            """,
            (max(1, min(limit, 50)),),
        ).fetchall()
        results: list[dict[str, Any]] = []
        for row in rows:
            results.append(
                {
                    "id": row["id"],
                    "recipe_id": row["recipe_id"],
                    "dish_name": row["dish_name"],
                    "dish_image_url": row["dish_image_url"],
                    "dietary_type": row["dietary_type"],
                    "servings": row["servings"],
                    "recipe": json.loads(row["recipe_json"]),
                    "saved_at": row["saved_at"],
                }
            )
        return results


def remove_favorite(favorite_id: int, db_path: Path | None = None) -> bool:
    """Delete a favorite recipe by favorite ID or recipe ID."""
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            "DELETE FROM favorites WHERE id = ? OR recipe_id = ?",
            (favorite_id, favorite_id),
        )
        return cursor.rowcount > 0
