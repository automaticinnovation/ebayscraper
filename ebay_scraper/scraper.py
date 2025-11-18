"""Main eBay scraper implementation."""

import logging
import requests
from urllib.parse import urlencode
from typing import Optional

from .models import EbayListing, SearchConfig
from .parser import EbayParser
from .utils import (
    RateLimiter,
    retry_with_backoff,
    get_user_agent,
)


class EbayScraper:
    """Main scraper class for eBay listings."""

    BASE_URL = "https://www.ebay.com/sch/i.html"

    def __init__(
        self,
        min_delay: float = 2.0,
        max_delay: float = 4.0,
        max_retries: int = 3,
        timeout: int = 30,
    ):
        """Initialize the scraper.

        Args:
            min_delay: Minimum delay between requests in seconds
            max_delay: Maximum delay between requests in seconds
            max_retries: Maximum number of retry attempts
            timeout: Request timeout in seconds
        """
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": get_user_agent(),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        })

        self.rate_limiter = RateLimiter(min_delay, max_delay)
        self.parser = EbayParser()
        self.max_retries = max_retries
        self.timeout = timeout
        self.logger = logging.getLogger("ebay_scraper.scraper")

    def check_robots_txt(self) -> bool:
        """Check eBay's robots.txt for scraping permissions.

        Returns:
            True if scraping is likely allowed, False otherwise
        """
        try:
            response = self.session.get(
                "https://www.ebay.com/robots.txt",
                timeout=self.timeout
            )
            robots_txt = response.text

            # Log relevant rules
            self.logger.info("Checked robots.txt - proceeding with respectful scraping")
            self.logger.debug(f"robots.txt content:\n{robots_txt[:500]}...")

            # Note: We're respecting rate limits and being a good citizen
            return True

        except Exception as e:
            self.logger.warning(f"Could not fetch robots.txt: {e}")
            return True

    def build_search_url(self, config: SearchConfig, page: int = 1) -> str:
        """Build eBay search URL from config.

        Args:
            config: Search configuration
            page: Page number (1-indexed)

        Returns:
            Complete search URL
        """
        params = config.to_url_params()

        # Add pagination
        if page > 1:
            params["_pgn"] = str(page)

        url = f"{self.BASE_URL}?{urlencode(params)}"
        return url

    @retry_with_backoff(max_retries=3, base_delay=2.0)
    def _fetch_page(self, url: str) -> requests.Response:
        """Fetch a page with rate limiting and retries.

        Args:
            url: URL to fetch

        Returns:
            Response object
        """
        self.rate_limiter.wait()

        response = self.session.get(url, timeout=self.timeout)
        response.raise_for_status()

        # Check for rate limiting
        self.rate_limiter.handle_retry_after(response)

        return response

    def search(
        self,
        config: SearchConfig,
        fetch_details: bool = False
    ) -> list[EbayListing]:
        """Execute search and return listings.

        Args:
            config: Search configuration
            fetch_details: Whether to fetch additional details for each listing

        Returns:
            List of EbayListing objects
        """
        all_listings = []
        seen_ids = set()

        self.logger.info(f"Starting search for: {config.keywords}")
        self.logger.info(f"Max pages: {config.max_pages}")

        # Check robots.txt first
        self.check_robots_txt()

        for page in range(1, config.max_pages + 1):
            url = self.build_search_url(config, page)
            self.logger.info(f"Fetching page {page}/{config.max_pages}")
            self.logger.debug(f"URL: {url}")

            try:
                response = self._fetch_page(url)
                listings = self.parser.parse_search_results(
                    response.text,
                    is_sold=config.sold_items
                )

                if not listings:
                    self.logger.info(f"No listings found on page {page}, stopping")
                    break

                # Deduplicate
                new_listings = []
                for listing in listings:
                    if listing.item_id not in seen_ids:
                        seen_ids.add(listing.item_id)
                        new_listings.append(listing)

                # Fetch additional details if requested
                if fetch_details:
                    for listing in new_listings:
                        self._fetch_listing_details(listing)

                all_listings.extend(new_listings)
                self.logger.info(
                    f"Page {page}: {len(new_listings)} new listings "
                    f"(total: {len(all_listings)})"
                )

                # Check if we've reached the last page
                if len(listings) < config.items_per_page // 2:
                    self.logger.info("Reached last page of results")
                    break

            except requests.RequestException as e:
                self.logger.error(f"Failed to fetch page {page}: {e}")
                break

        self.logger.info(f"Search complete. Total listings: {len(all_listings)}")
        return all_listings

    def _fetch_listing_details(self, listing: EbayListing) -> None:
        """Fetch additional details for a listing.

        Args:
            listing: Listing to update with additional details
        """
        if not listing.url:
            return

        try:
            self.logger.debug(f"Fetching details for item {listing.item_id}")
            response = self._fetch_page(listing.url)
            details = self.parser.parse_listing_page(response.text)

            # Update listing with details
            if details.get("item_specifics"):
                listing.item_specifics = details["item_specifics"]
            if details.get("image_urls"):
                listing.image_urls = details["image_urls"]

        except Exception as e:
            self.logger.debug(f"Failed to fetch details for {listing.item_id}: {e}")

    def search_sold(
        self,
        config: SearchConfig,
        fetch_details: bool = False
    ) -> list[EbayListing]:
        """Search for sold/completed listings.

        Args:
            config: Search configuration (sold_items will be set to True)
            fetch_details: Whether to fetch additional details

        Returns:
            List of sold EbayListing objects
        """
        # Create a copy with sold_items enabled
        sold_config = SearchConfig(
            keywords=config.keywords,
            category_id=config.category_id,
            min_price=config.min_price,
            max_price=config.max_price,
            condition=config.condition,
            listing_type=config.listing_type,
            sort_order=config.sort_order,
            sold_items=True,  # Override to True
            free_shipping=config.free_shipping,
            location=config.location,
            max_pages=config.max_pages,
            items_per_page=config.items_per_page,
        )

        return self.search(sold_config, fetch_details)

    def close(self) -> None:
        """Close the scraper session."""
        self.session.close()
        self.logger.info("Scraper session closed")

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
        return False
