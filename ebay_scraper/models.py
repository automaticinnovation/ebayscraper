"""Data models for eBay scraper."""

from dataclasses import dataclass, field, asdict
from typing import Optional
from datetime import datetime
from enum import Enum


class ItemCondition(Enum):
    """eBay item condition values."""
    NEW = "1000"
    OPEN_BOX = "1500"
    CERTIFIED_REFURBISHED = "2000"
    EXCELLENT_REFURBISHED = "2010"
    VERY_GOOD_REFURBISHED = "2020"
    GOOD_REFURBISHED = "2030"
    SELLER_REFURBISHED = "2500"
    USED = "3000"
    FOR_PARTS = "7000"

    @classmethod
    def from_string(cls, value: str) -> Optional["ItemCondition"]:
        """Convert string to ItemCondition enum."""
        mapping = {
            "new": cls.NEW,
            "open box": cls.OPEN_BOX,
            "certified refurbished": cls.CERTIFIED_REFURBISHED,
            "excellent - refurbished": cls.EXCELLENT_REFURBISHED,
            "very good - refurbished": cls.VERY_GOOD_REFURBISHED,
            "good - refurbished": cls.GOOD_REFURBISHED,
            "seller refurbished": cls.SELLER_REFURBISHED,
            "used": cls.USED,
            "for parts or not working": cls.FOR_PARTS,
        }
        return mapping.get(value.lower().strip())


class ListingType(Enum):
    """eBay listing type values."""
    ALL = "All"
    AUCTION = "Auction"
    BUY_IT_NOW = "BuyItNow"
    ACCEPTS_OFFERS = "AcceptsOffers"


class SortOrder(Enum):
    """eBay sort order values."""
    BEST_MATCH = "BestMatch"
    ENDING_SOONEST = "EndTimeSoonest"
    NEWLY_LISTED = "StartTimeNewest"
    PRICE_LOW_HIGH = "PricePlusShippingLowest"
    PRICE_HIGH_LOW = "PricePlusShippingHighest"
    DISTANCE_NEAREST = "DistanceNearest"


@dataclass
class SearchConfig:
    """Configuration for an eBay search."""
    keywords: str
    category_id: Optional[str] = None
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    condition: Optional[list[str]] = None
    listing_type: ListingType = ListingType.ALL
    sort_order: SortOrder = SortOrder.BEST_MATCH
    sold_items: bool = False
    free_shipping: bool = False
    location: Optional[str] = None
    max_pages: int = 5
    items_per_page: int = 60

    def to_url_params(self) -> dict:
        """Convert config to eBay URL parameters."""
        params = {
            "_nkw": self.keywords,
            "_ipg": str(self.items_per_page),
        }

        if self.category_id:
            params["_sacat"] = self.category_id

        if self.min_price:
            params["_udlo"] = str(self.min_price)

        if self.max_price:
            params["_udhi"] = str(self.max_price)

        if self.condition:
            condition_values = []
            for cond in self.condition:
                cond_enum = ItemCondition.from_string(cond)
                if cond_enum:
                    condition_values.append(cond_enum.value)
            if condition_values:
                params["LH_ItemCondition"] = "|".join(condition_values)

        if self.listing_type == ListingType.AUCTION:
            params["LH_Auction"] = "1"
        elif self.listing_type == ListingType.BUY_IT_NOW:
            params["LH_BIN"] = "1"
        elif self.listing_type == ListingType.ACCEPTS_OFFERS:
            params["LH_BO"] = "1"

        sort_mapping = {
            SortOrder.BEST_MATCH: "12",
            SortOrder.ENDING_SOONEST: "1",
            SortOrder.NEWLY_LISTED: "10",
            SortOrder.PRICE_LOW_HIGH: "15",
            SortOrder.PRICE_HIGH_LOW: "16",
            SortOrder.DISTANCE_NEAREST: "7",
        }
        params["_sop"] = sort_mapping.get(self.sort_order, "12")

        if self.sold_items:
            params["LH_Complete"] = "1"
            params["LH_Sold"] = "1"

        if self.free_shipping:
            params["LH_FS"] = "1"

        return params


@dataclass
class EbayListing:
    """Represents a single eBay listing."""
    item_id: str
    title: str
    price: float
    currency: str = "USD"
    shipping_cost: Optional[float] = None
    free_shipping: bool = False
    item_location: Optional[str] = None
    seller_username: Optional[str] = None
    seller_feedback_score: Optional[int] = None
    seller_feedback_percent: Optional[float] = None
    num_bids: Optional[int] = None
    time_left: Optional[str] = None
    end_date: Optional[str] = None
    condition: Optional[str] = None
    listing_type: Optional[str] = None
    buy_it_now_price: Optional[float] = None
    url: str = ""
    image_url: Optional[str] = None
    image_urls: list[str] = field(default_factory=list)
    item_specifics: dict = field(default_factory=dict)
    is_sold: bool = False
    sold_price: Optional[float] = None
    sold_date: Optional[str] = None
    watchers: Optional[int] = None
    scraped_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def matches_seller_rating(self, min_rating: float) -> bool:
        """Check if seller meets minimum rating threshold.

        Args:
            min_rating: Minimum acceptable seller rating percentage

        Returns:
            True if seller rating meets or exceeds threshold
        """
        if self.seller_feedback_percent is None:
            return True  # Unknown rating, include by default
        return self.seller_feedback_percent >= min_rating

    def to_dict(self) -> dict:
        """Convert listing to dictionary."""
        data = asdict(self)
        # Convert list fields to string for CSV compatibility
        data["image_urls"] = "|".join(self.image_urls) if self.image_urls else ""
        data["item_specifics"] = str(self.item_specifics) if self.item_specifics else ""
        return data

    def total_price(self) -> float:
        """Calculate total price including shipping."""
        shipping = self.shipping_cost if self.shipping_cost else 0
        return self.price + shipping
