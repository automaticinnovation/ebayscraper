"""eBay Scraper - A configurable tool to scrape eBay listings."""

__version__ = "1.0.0"
__author__ = "eBay Scraper Bot"

from .models import EbayListing, SearchConfig
from .scraper import EbayScraper
from .output import OutputHandler

__all__ = ["EbayListing", "SearchConfig", "EbayScraper", "OutputHandler"]
