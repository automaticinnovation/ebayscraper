"""Output handlers for saving scraped data."""

import csv
import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional

import pandas as pd

from .models import EbayListing


class OutputHandler:
    """Handler for saving listings to various formats."""

    def __init__(self, output_dir: str = "output"):
        """Initialize output handler.

        Args:
            output_dir: Directory for output files
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger("ebay_scraper.output")

    def _generate_filename(self, prefix: str, extension: str) -> Path:
        """Generate timestamped filename.

        Args:
            prefix: Filename prefix
            extension: File extension

        Returns:
            Path object for the file
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{prefix}_{timestamp}.{extension}"
        return self.output_dir / filename

    def save_to_csv(
        self,
        listings: list[EbayListing],
        filename: Optional[str] = None
    ) -> Path:
        """Save listings to CSV file.

        Args:
            listings: List of listings to save
            filename: Optional custom filename

        Returns:
            Path to saved file
        """
        if not listings:
            self.logger.warning("No listings to save to CSV")
            return None

        if filename:
            filepath = self.output_dir / filename
        else:
            filepath = self._generate_filename("ebay_listings", "csv")

        # Convert listings to dictionaries
        data = [listing.to_dict() for listing in listings]

        # Write CSV
        fieldnames = data[0].keys()
        with open(filepath, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(data)

        self.logger.info(f"Saved {len(listings)} listings to {filepath}")
        return filepath

    def save_to_json(
        self,
        listings: list[EbayListing],
        filename: Optional[str] = None,
        indent: int = 2
    ) -> Path:
        """Save listings to JSON file.

        Args:
            listings: List of listings to save
            filename: Optional custom filename
            indent: JSON indentation level

        Returns:
            Path to saved file
        """
        if not listings:
            self.logger.warning("No listings to save to JSON")
            return None

        if filename:
            filepath = self.output_dir / filename
        else:
            filepath = self._generate_filename("ebay_listings", "json")

        # Convert listings to dictionaries (keep nested structures)
        data = []
        for listing in listings:
            d = {
                "item_id": listing.item_id,
                "title": listing.title,
                "price": listing.price,
                "currency": listing.currency,
                "shipping_cost": listing.shipping_cost,
                "free_shipping": listing.free_shipping,
                "total_price": listing.total_price(),
                "item_location": listing.item_location,
                "seller_username": listing.seller_username,
                "seller_feedback_score": listing.seller_feedback_score,
                "seller_feedback_percent": listing.seller_feedback_percent,
                "num_bids": listing.num_bids,
                "time_left": listing.time_left,
                "condition": listing.condition,
                "listing_type": listing.listing_type,
                "url": listing.url,
                "image_url": listing.image_url,
                "image_urls": listing.image_urls,
                "item_specifics": listing.item_specifics,
                "is_sold": listing.is_sold,
                "watchers": listing.watchers,
                "scraped_at": listing.scraped_at,
            }
            data.append(d)

        # Write JSON
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=indent, ensure_ascii=False)

        self.logger.info(f"Saved {len(listings)} listings to {filepath}")
        return filepath

    def save_both(
        self,
        listings: list[EbayListing],
        prefix: str = "ebay_listings"
    ) -> tuple[Path, Path]:
        """Save listings to both CSV and JSON.

        Args:
            listings: List of listings to save
            prefix: Filename prefix

        Returns:
            Tuple of (CSV path, JSON path)
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        csv_path = self.save_to_csv(
            listings,
            f"{prefix}_{timestamp}.csv"
        )
        json_path = self.save_to_json(
            listings,
            f"{prefix}_{timestamp}.json"
        )

        return csv_path, json_path

    def load_from_json(self, filepath: str) -> list[dict]:
        """Load listings from JSON file.

        Args:
            filepath: Path to JSON file

        Returns:
            List of listing dictionaries
        """
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f)

    def deduplicate(
        self,
        new_listings: list[EbayListing],
        existing_file: str
    ) -> list[EbayListing]:
        """Remove duplicates based on existing data.

        Args:
            new_listings: New listings to deduplicate
            existing_file: Path to existing JSON file

        Returns:
            Deduplicated list of listings
        """
        existing_data = self.load_from_json(existing_file)
        existing_ids = {item["item_id"] for item in existing_data}

        unique_listings = [
            listing for listing in new_listings
            if listing.item_id not in existing_ids
        ]

        self.logger.info(
            f"Deduplication: {len(new_listings)} -> {len(unique_listings)} listings"
        )
        return unique_listings

    def filter_by_price(
        self,
        listings: list[EbayListing],
        max_price: Optional[float] = None,
        min_price: Optional[float] = None,
        include_shipping: bool = True
    ) -> list[EbayListing]:
        """Filter listings by price range.

        Args:
            listings: List of listings to filter
            max_price: Maximum price filter
            min_price: Minimum price filter
            include_shipping: Whether to include shipping in price comparison

        Returns:
            Filtered list of listings
        """
        filtered = []

        for listing in listings:
            if include_shipping:
                price = listing.total_price()
            else:
                price = listing.price

            if min_price and price < min_price:
                continue
            if max_price and price > max_price:
                continue

            filtered.append(listing)

        self.logger.info(
            f"Price filter: {len(listings)} -> {len(filtered)} listings"
        )
        return filtered

    def filter_by_seller_rating(
        self,
        listings: list[EbayListing],
        min_rating: float
    ) -> list[EbayListing]:
        """Filter listings by minimum seller rating.

        Args:
            listings: List of listings to filter
            min_rating: Minimum seller rating percentage (e.g., 95.0)

        Returns:
            Filtered list of listings
        """
        filtered = [
            listing for listing in listings
            if listing.matches_seller_rating(min_rating)
        ]

        self.logger.info(
            f"Seller rating filter (>={min_rating}%): {len(listings)} -> {len(filtered)} listings"
        )
        return filtered

    def filter_listings(
        self,
        listings: list[EbayListing],
        max_price: Optional[float] = None,
        min_price: Optional[float] = None,
        min_seller_rating: Optional[float] = None,
        include_shipping: bool = True
    ) -> list[EbayListing]:
        """Apply multiple filters to listings.

        Args:
            listings: List of listings to filter
            max_price: Maximum price filter
            min_price: Minimum price filter
            min_seller_rating: Minimum seller rating percentage
            include_shipping: Whether to include shipping in price comparison

        Returns:
            Filtered list of listings
        """
        filtered = listings

        if max_price is not None or min_price is not None:
            filtered = self.filter_by_price(
                filtered,
                max_price=max_price,
                min_price=min_price,
                include_shipping=include_shipping
            )

        if min_seller_rating is not None:
            filtered = self.filter_by_seller_rating(filtered, min_seller_rating)

        return filtered


class DataAnalyzer:
    """Analyzer for listing data statistics."""

    def __init__(self):
        """Initialize the analyzer."""
        self.logger = logging.getLogger("ebay_scraper.analyzer")

    def analyze(self, listings: list[EbayListing]) -> dict:
        """Generate analysis summary of listings.

        Args:
            listings: List of listings to analyze

        Returns:
            Dictionary with analysis results
        """
        if not listings:
            return {"error": "No listings to analyze"}

        # Convert to pandas DataFrame for easier analysis
        prices = [listing.price for listing in listings]
        total_prices = [listing.total_price() for listing in listings]

        analysis = {
            "total_listings": len(listings),
            "price_stats": {
                "min": min(prices),
                "max": max(prices),
                "mean": sum(prices) / len(prices),
                "median": sorted(prices)[len(prices) // 2],
            },
            "total_price_stats": {
                "min": min(total_prices),
                "max": max(total_prices),
                "mean": sum(total_prices) / len(total_prices),
                "median": sorted(total_prices)[len(total_prices) // 2],
            },
        }

        # Condition breakdown
        conditions = {}
        for listing in listings:
            cond = listing.condition or "Unknown"
            conditions[cond] = conditions.get(cond, 0) + 1
        analysis["condition_breakdown"] = conditions

        # Listing type breakdown
        types = {}
        for listing in listings:
            lt = listing.listing_type or "Unknown"
            types[lt] = types.get(lt, 0) + 1
        analysis["listing_type_breakdown"] = types

        # Shipping stats
        free_shipping_count = sum(1 for l in listings if l.free_shipping)
        analysis["free_shipping_percentage"] = (
            free_shipping_count / len(listings) * 100
        )

        # Top sellers
        sellers = {}
        for listing in listings:
            if listing.seller_username:
                sellers[listing.seller_username] = sellers.get(
                    listing.seller_username, 0
                ) + 1

        top_sellers = sorted(
            sellers.items(),
            key=lambda x: x[1],
            reverse=True
        )[:10]
        analysis["top_sellers"] = dict(top_sellers)

        return analysis

    def print_summary(self, analysis: dict) -> None:
        """Print formatted analysis summary.

        Args:
            analysis: Analysis dictionary from analyze()
        """
        print("\n" + "=" * 50)
        print("           SEARCH RESULTS SUMMARY")
        print("=" * 50)

        print(f"\nTotal Listings: {analysis['total_listings']}")

        print("\nPrice Statistics (item only):")
        stats = analysis["price_stats"]
        print(f"  Min:    ${stats['min']:.2f}")
        print(f"  Max:    ${stats['max']:.2f}")
        print(f"  Mean:   ${stats['mean']:.2f}")
        print(f"  Median: ${stats['median']:.2f}")

        print("\nTotal Price Statistics (with shipping):")
        stats = analysis["total_price_stats"]
        print(f"  Min:    ${stats['min']:.2f}")
        print(f"  Max:    ${stats['max']:.2f}")
        print(f"  Mean:   ${stats['mean']:.2f}")
        print(f"  Median: ${stats['median']:.2f}")

        print(f"\nFree Shipping: {analysis['free_shipping_percentage']:.1f}%")

        print("\nCondition Breakdown:")
        for condition, count in analysis["condition_breakdown"].items():
            print(f"  {condition}: {count}")

        print("\nListing Type Breakdown:")
        for ltype, count in analysis["listing_type_breakdown"].items():
            print(f"  {ltype}: {count}")

        if analysis["top_sellers"]:
            print("\nTop Sellers:")
            for seller, count in analysis["top_sellers"].items():
                print(f"  {seller}: {count} listings")

        print("\n" + "=" * 50)

    def compare_with_sold(
        self,
        current_listings: list[EbayListing],
        sold_listings: list[EbayListing]
    ) -> dict:
        """Compare current listings with sold listings for pricing insights.

        Args:
            current_listings: List of currently active listings
            sold_listings: List of sold/completed listings

        Returns:
            Dictionary with comparison results
        """
        if not current_listings or not sold_listings:
            return {"error": "Need both current and sold listings for comparison"}

        current_prices = [l.total_price() for l in current_listings]
        sold_prices = [l.total_price() for l in sold_listings]

        current_avg = sum(current_prices) / len(current_prices)
        sold_avg = sum(sold_prices) / len(sold_prices)

        price_diff = current_avg - sold_avg
        price_diff_percent = (price_diff / sold_avg * 100) if sold_avg > 0 else 0

        return {
            "current_listings": len(current_listings),
            "sold_listings": len(sold_listings),
            "current_avg_price": current_avg,
            "sold_avg_price": sold_avg,
            "price_difference": price_diff,
            "price_difference_percent": price_diff_percent,
            "current_median": sorted(current_prices)[len(current_prices) // 2],
            "sold_median": sorted(sold_prices)[len(sold_prices) // 2],
            "market_trend": "Higher" if price_diff > 0 else "Lower" if price_diff < 0 else "Same",
        }

    def print_comparison(self, comparison: dict) -> None:
        """Print formatted comparison summary.

        Args:
            comparison: Comparison dictionary from compare_with_sold()
        """
        if "error" in comparison:
            print(f"\nComparison Error: {comparison['error']}")
            return

        print("\n" + "=" * 50)
        print("      CURRENT vs SOLD LISTINGS COMPARISON")
        print("=" * 50)

        print(f"\nCurrent Listings: {comparison['current_listings']}")
        print(f"Sold Listings: {comparison['sold_listings']}")

        print(f"\nCurrent Average Price: ${comparison['current_avg_price']:.2f}")
        print(f"Sold Average Price: ${comparison['sold_avg_price']:.2f}")

        print(f"\nCurrent Median: ${comparison['current_median']:.2f}")
        print(f"Sold Median: ${comparison['sold_median']:.2f}")

        diff = comparison['price_difference']
        diff_pct = comparison['price_difference_percent']
        trend = comparison['market_trend']

        if diff > 0:
            print(f"\nPrice Difference: +${diff:.2f} (+{diff_pct:.1f}%)")
        else:
            print(f"\nPrice Difference: ${diff:.2f} ({diff_pct:.1f}%)")

        print(f"Market Trend: Current prices are {trend} than sold prices")

        print("\n" + "=" * 50)
