"""Configuration handling for eBay scraper."""

import os
import yaml
import logging
from pathlib import Path
from typing import Any, Optional

from .models import SearchConfig, ListingType, SortOrder


def get_api_credentials() -> dict:
    """Get API credentials from environment or config.

    Returns:
        Dictionary with API credentials
    """
    return {
        "app_id": os.getenv("EBAY_APP_ID"),
        "sandbox": os.getenv("EBAY_SANDBOX", "false").lower() == "true",
    }


def load_config(config_path: str) -> dict:
    """Load configuration from YAML file.

    Args:
        config_path: Path to YAML config file

    Returns:
        Configuration dictionary
    """
    with open(config_path, "r") as f:
        return yaml.safe_load(f)


def save_config(config: dict, config_path: str) -> None:
    """Save configuration to YAML file.

    Args:
        config: Configuration dictionary
        config_path: Path to YAML config file
    """
    with open(config_path, "w") as f:
        yaml.dump(config, f, default_flow_style=False)


def create_search_config(config: dict) -> SearchConfig:
    """Create SearchConfig from dictionary.

    Args:
        config: Configuration dictionary

    Returns:
        SearchConfig object
    """
    search = config.get("search", {})

    # Parse listing type
    listing_type_str = search.get("listing_type", "All").lower()
    listing_type_map = {
        "all": ListingType.ALL,
        "auction": ListingType.AUCTION,
        "buy_it_now": ListingType.BUY_IT_NOW,
        "buyitnow": ListingType.BUY_IT_NOW,
        "accepts_offers": ListingType.ACCEPTS_OFFERS,
    }
    listing_type = listing_type_map.get(listing_type_str, ListingType.ALL)

    # Parse sort order
    sort_order_str = search.get("sort_order", "BestMatch")
    sort_order_map = {
        "bestmatch": SortOrder.BEST_MATCH,
        "endingsoonest": SortOrder.ENDING_SOONEST,
        "newlylisted": SortOrder.NEWLY_LISTED,
        "pricelowhigh": SortOrder.PRICE_LOW_HIGH,
        "pricehighlow": SortOrder.PRICE_HIGH_LOW,
        "distancenearest": SortOrder.DISTANCE_NEAREST,
    }
    sort_order = sort_order_map.get(
        sort_order_str.lower().replace("_", ""),
        SortOrder.BEST_MATCH
    )

    return SearchConfig(
        keywords=search.get("keywords", ""),
        category_id=search.get("category_id"),
        min_price=search.get("min_price"),
        max_price=search.get("max_price"),
        condition=search.get("condition"),
        listing_type=listing_type,
        sort_order=sort_order,
        sold_items=search.get("sold_items", False),
        free_shipping=search.get("free_shipping", False),
        location=search.get("location"),
        max_pages=search.get("max_pages", 5),
        items_per_page=search.get("items_per_page", 60),
    )


def merge_cli_args(config: dict, args) -> dict:
    """Merge CLI arguments into configuration.

    Args:
        config: Base configuration dictionary
        args: Parsed CLI arguments

    Returns:
        Merged configuration dictionary
    """
    if "search" not in config:
        config["search"] = {}

    # Override search parameters with CLI args
    if hasattr(args, "keywords") and args.keywords:
        config["search"]["keywords"] = args.keywords

    if hasattr(args, "min_price") and args.min_price is not None:
        config["search"]["min_price"] = args.min_price

    if hasattr(args, "max_price") and args.max_price is not None:
        config["search"]["max_price"] = args.max_price

    if hasattr(args, "condition") and args.condition:
        config["search"]["condition"] = args.condition

    if hasattr(args, "listing_type") and args.listing_type:
        config["search"]["listing_type"] = args.listing_type

    if hasattr(args, "sort_order") and args.sort_order:
        config["search"]["sort_order"] = args.sort_order

    if hasattr(args, "pages") and args.pages:
        config["search"]["max_pages"] = args.pages

    if hasattr(args, "sold") and args.sold:
        config["search"]["sold_items"] = args.sold

    if hasattr(args, "free_shipping") and args.free_shipping:
        config["search"]["free_shipping"] = args.free_shipping

    # Override scraper settings
    if "scraper" not in config:
        config["scraper"] = {}

    if hasattr(args, "min_delay") and args.min_delay is not None:
        config["scraper"]["min_delay"] = args.min_delay

    if hasattr(args, "max_delay") and args.max_delay is not None:
        config["scraper"]["max_delay"] = args.max_delay

    # Override output settings
    if "output" not in config:
        config["output"] = {}

    if hasattr(args, "output_dir") and args.output_dir:
        config["output"]["directory"] = args.output_dir

    if hasattr(args, "format") and args.format:
        config["output"]["format"] = args.format

    return config


def get_default_config() -> dict:
    """Get default configuration dictionary.

    Returns:
        Default configuration dictionary
    """
    return {
        "api": {
            "app_id": None,  # Set via EBAY_APP_ID env var or here
            "sandbox": False,
            "timeout": 30,
            "max_retries": 3,
            "cache_enabled": True,
            "cache_ttl_minutes": 30,
        },
        "search": {
            "keywords": "",
            "category_id": None,
            "min_price": None,
            "max_price": None,
            "condition": None,
            "listing_type": "All",
            "sort_order": "BestMatch",
            "sold_items": False,
            "free_shipping": False,
            "location": None,
            "max_pages": 5,
            "entries_per_page": 100,  # API supports up to 100
        },
        "filter": {
            "min_seller_rating": None,  # e.g., 95.0
            "max_total_price": None,
            "min_total_price": None,
        },
        "output": {
            "directory": "output",
            "format": "both",  # csv, json, or both
            "analyze": True,
        },
        "logging": {
            "level": "INFO",
            "file": None,
        },
    }
