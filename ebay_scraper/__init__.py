"""eBay Scraper - A tool to search eBay listings using the Finding API."""

__version__ = "2.0.0"
__author__ = "eBay Scraper Bot"

from .models import EbayListing, SearchConfig, ListingType, SortOrder
from .api_client import EbayFindingAPI, EbayAPIError, RateLimitExceeded, InvalidCredentials
from .output import OutputHandler, DataAnalyzer

# Keep scraper for backward compatibility
from .scraper import EbayScraper

__all__ = [
    "EbayListing",
    "SearchConfig",
    "ListingType",
    "SortOrder",
    "EbayFindingAPI",
    "EbayAPIError",
    "RateLimitExceeded",
    "InvalidCredentials",
    "EbayScraper",
    "OutputHandler",
    "DataAnalyzer",
]
