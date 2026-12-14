"""Centralized grocery shopping platform definitions and URL generators.

All URLs point to genuine public search or store pages for each platform.
No fake prices, discounts, stock availability, or simulated cart additions are generated.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from urllib.parse import quote_plus


@dataclass(frozen=True)
class ShoppingPlatform:
    """Metadata and URL pattern for a supported quick-commerce/grocery platform."""

    id: str
    name: str
    tagline: str
    homepage_url: str
    search_url_template: str
    supports_direct_search: bool
    brand_color: str
    badge_text: str

    def build_search_url(self, query: str) -> str:
        """Build a genuine search URL with URL-encoded ingredient query."""
        cleaned = clean_search_query(query)
        if not cleaned or not self.supports_direct_search:
            return self.homepage_url
        return self.search_url_template.format(query=quote_plus(cleaned))

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def clean_search_query(raw_query: str) -> str:
    """Normalize an ingredient name into a clean grocery search term."""
    text = re.sub(r"\([^)]*\)", "", raw_query or "")
    text = re.sub(r"\s+", " ", text).strip()
    return text


SHOPPING_PLATFORMS: tuple[ShoppingPlatform, ...] = (
    ShoppingPlatform(
        id="blinkit",
        name="Blinkit",
        tagline="10-minute grocery search",
        homepage_url="https://blinkit.com/",
        search_url_template="https://blinkit.com/s/?q={query}",
        supports_direct_search=True,
        brand_color="#F8CB46",
        badge_text="Blinkit",
    ),
    ShoppingPlatform(
        id="flipkart_minutes",
        name="Flipkart Minutes",
        tagline="Hyperlocal quick grocery search",
        homepage_url="https://www.flipkart.com/flipkart-minutes-store?marketplace=HYPERLOCAL",
        search_url_template="https://www.flipkart.com/search?q={query}&marketplace=HYPERLOCAL",
        supports_direct_search=True,
        brand_color="#2874F0",
        badge_text="Flipkart Minutes",
    ),
    ShoppingPlatform(
        id="bigbasket",
        name="BigBasket",
        tagline="Fresh produce & staples search",
        homepage_url="https://www.bigbasket.com/",
        search_url_template="https://www.bigbasket.com/ps/?q={query}",
        supports_direct_search=True,
        brand_color="#84C225",
        badge_text="BigBasket",
    ),
    ShoppingPlatform(
        id="jiomart",
        name="JioMart",
        tagline="Supermarket & pantry search",
        homepage_url="https://www.jiomart.com/",
        search_url_template="https://www.jiomart.com/search?q={query}",
        supports_direct_search=True,
        brand_color="#0078AD",
        badge_text="JioMart",
    ),
    ShoppingPlatform(
        id="zepto",
        name="Zepto",
        tagline="Express doorstep grocery search",
        homepage_url="https://www.zepto.com/",
        search_url_template="https://www.zepto.com/search?query={query}",
        supports_direct_search=True,
        brand_color="#3C006B",
        badge_text="Zepto",
    ),
    ShoppingPlatform(
        id="swiggy_instamart",
        name="Swiggy Instamart",
        tagline="Instant kitchen essentials search",
        homepage_url="https://www.swiggy.com/instamart",
        search_url_template="https://www.swiggy.com/instamart/search?custom_back=true&query={query}",
        supports_direct_search=True,
        brand_color="#FC8019",
        badge_text="Swiggy Instamart",
    ),
)

PLATFORM_BY_ID: dict[str, ShoppingPlatform] = {p.id: p for p in SHOPPING_PLATFORMS}


def get_all_platforms() -> list[dict[str, object]]:
    """Return metadata for all six supported shopping platforms."""
    return [platform.to_dict() for platform in SHOPPING_PLATFORMS]


def get_platform(platform_id: str) -> ShoppingPlatform:
    """Resolve a platform by ID, defaulting cleanly to Blinkit if unrecognized."""
    normalized = (platform_id or "").strip().lower()
    return PLATFORM_BY_ID.get(normalized, PLATFORM_BY_ID["blinkit"])


def build_platform_links_for_item(ingredient_name: str) -> dict[str, dict[str, object]]:
    """Generate genuine search URLs across all 6 platforms for a single ingredient."""
    links: dict[str, dict[str, object]] = {}
    for platform in SHOPPING_PLATFORMS:
        links[platform.id] = {
            "platform_id": platform.id,
            "platform_name": platform.name,
            "url": platform.build_search_url(ingredient_name),
            "homepage_url": platform.homepage_url,
            "supports_direct_search": platform.supports_direct_search,
            "brand_color": platform.brand_color,
        }
    return links
