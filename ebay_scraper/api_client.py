"""eBay Finding API client implementation."""

import logging
import os
import json
import hashlib
import time
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Any
from urllib.parse import urlencode

import requests

from .models import EbayListing, SearchConfig, ItemCondition


class EbayAPIError(Exception):
    """Custom exception for eBay API errors."""

    def __init__(self, message: str, error_code: str = None, severity: str = None):
        super().__init__(message)
        self.error_code = error_code
        self.severity = severity


class RateLimitExceeded(EbayAPIError):
    """Exception raised when API rate limit is exceeded."""
    pass


class InvalidCredentials(EbayAPIError):
    """Exception raised when API credentials are invalid."""
    pass


class ResponseCache:
    """Simple file-based cache for API responses."""

    def __init__(self, cache_dir: str = ".cache", ttl_minutes: int = 30):
        """Initialize the cache.

        Args:
            cache_dir: Directory to store cache files
            ttl_minutes: Time-to-live for cache entries in minutes
        """
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.ttl = timedelta(minutes=ttl_minutes)
        self.logger = logging.getLogger("ebay_scraper.cache")

    def _get_cache_key(self, params: dict) -> str:
        """Generate cache key from request parameters."""
        param_str = json.dumps(params, sort_keys=True)
        return hashlib.md5(param_str.encode()).hexdigest()

    def get(self, params: dict) -> Optional[dict]:
        """Get cached response if available and not expired.

        Args:
            params: Request parameters

        Returns:
            Cached response data or None
        """
        cache_key = self._get_cache_key(params)
        cache_file = self.cache_dir / f"{cache_key}.json"

        if not cache_file.exists():
            return None

        try:
            with open(cache_file, "r") as f:
                cached = json.load(f)

            cached_time = datetime.fromisoformat(cached["timestamp"])
            if datetime.now() - cached_time > self.ttl:
                self.logger.debug(f"Cache expired for {cache_key}")
                cache_file.unlink()
                return None

            self.logger.debug(f"Cache hit for {cache_key}")
            return cached["data"]

        except (json.JSONDecodeError, KeyError) as e:
            self.logger.debug(f"Cache read error: {e}")
            return None

    def set(self, params: dict, data: dict) -> None:
        """Store response in cache.

        Args:
            params: Request parameters
            data: Response data to cache
        """
        cache_key = self._get_cache_key(params)
        cache_file = self.cache_dir / f"{cache_key}.json"

        cached = {
            "timestamp": datetime.now().isoformat(),
            "data": data
        }

        with open(cache_file, "w") as f:
            json.dump(cached, f)

        self.logger.debug(f"Cached response for {cache_key}")

    def clear(self) -> int:
        """Clear all cached responses.

        Returns:
            Number of cache entries cleared
        """
        count = 0
        for cache_file in self.cache_dir.glob("*.json"):
            cache_file.unlink()
            count += 1

        self.logger.info(f"Cleared {count} cache entries")
        return count


class EbayFindingAPI:
    """Client for eBay Finding API."""

    # Finding API endpoints
    PRODUCTION_URL = "https://svcs.ebay.com/services/search/FindingService/v1"
    SANDBOX_URL = "https://svcs.sandbox.ebay.com/services/search/FindingService/v1"

    # API operations
    FIND_ITEMS_BY_KEYWORDS = "findItemsByKeywords"
    FIND_ITEMS_ADVANCED = "findItemsAdvanced"
    FIND_COMPLETED_ITEMS = "findCompletedItems"

    # Condition ID mappings for Finding API
    CONDITION_MAP = {
        "New": "1000",
        "Open box": "1500",
        "Certified refurbished": "2000",
        "Excellent - Refurbished": "2010",
        "Very Good - Refurbished": "2020",
        "Good - Refurbished": "2030",
        "Seller refurbished": "2500",
        "Used": "3000",
        "For parts or not working": "7000",
    }

    # Sort order mappings
    SORT_ORDER_MAP = {
        "BestMatch": "BestMatch",
        "EndingSoonest": "EndTimeSoonest",
        "NewlyListed": "StartTimeNewest",
        "PriceLowHigh": "PricePlusShippingLowest",
        "PriceHighLow": "PricePlusShippingHighest",
        "DistanceNearest": "DistanceNearest",
    }

    # Listing type filter mappings
    LISTING_TYPE_MAP = {
        "All": "All",
        "Auction": "Auction",
        "AuctionWithBIN": "AuctionWithBIN",
        "BuyItNow": "FixedPrice",
        "AcceptsOffers": "FixedPrice",  # Need to add BestOffer filter
    }

    def __init__(
        self,
        app_id: str = None,
        sandbox: bool = False,
        timeout: int = 30,
        max_retries: int = 3,
        cache_enabled: bool = True,
        cache_ttl_minutes: int = 30,
    ):
        """Initialize the Finding API client.

        Args:
            app_id: eBay Application ID (App ID). If not provided,
                   reads from EBAY_APP_ID environment variable.
            sandbox: Use sandbox environment instead of production
            timeout: Request timeout in seconds
            max_retries: Maximum retry attempts for failed requests
            cache_enabled: Whether to enable response caching
            cache_ttl_minutes: Cache time-to-live in minutes
        """
        self.app_id = app_id or os.getenv("EBAY_APP_ID")
        if not self.app_id:
            raise InvalidCredentials(
                "eBay App ID is required. Set EBAY_APP_ID environment variable "
                "or pass app_id parameter. Get your App ID at https://developer.ebay.com/"
            )

        self.base_url = self.SANDBOX_URL if sandbox else self.PRODUCTION_URL
        self.timeout = timeout
        self.max_retries = max_retries
        self.sandbox = sandbox

        self.session = requests.Session()
        self.logger = logging.getLogger("ebay_scraper.api")

        # Initialize cache
        self.cache_enabled = cache_enabled
        self.cache = ResponseCache(ttl_minutes=cache_ttl_minutes) if cache_enabled else None

        # Track API calls for rate limiting
        self.calls_today = 0
        self.daily_limit = 5000  # Free tier limit
        self.last_call_time = 0
        self.min_call_interval = 0.1  # Minimum seconds between calls

        self.logger.info(
            f"Initialized eBay Finding API client "
            f"({'sandbox' if sandbox else 'production'} mode)"
        )

    def _build_headers(self, operation: str) -> dict:
        """Build request headers for API call.

        Args:
            operation: API operation name

        Returns:
            Headers dictionary
        """
        return {
            "X-EBAY-SOA-SECURITY-APPNAME": self.app_id,
            "X-EBAY-SOA-OPERATION-NAME": operation,
            "X-EBAY-SOA-RESPONSE-DATA-FORMAT": "JSON",
            "X-EBAY-SOA-REQUEST-DATA-FORMAT": "JSON",
            "Content-Type": "application/json",
        }

    def _build_request_body(
        self,
        config: SearchConfig,
        page_number: int = 1,
        entries_per_page: int = 100
    ) -> dict:
        """Build request body for Finding API call.

        Args:
            config: Search configuration
            page_number: Page number to retrieve
            entries_per_page: Number of entries per page (max 100)

        Returns:
            Request body dictionary
        """
        body = {
            "keywords": config.keywords,
            "paginationInput": {
                "entriesPerPage": min(entries_per_page, 100),
                "pageNumber": page_number,
            },
            "outputSelector": [
                "SellerInfo",
                "StoreInfo",
                "GalleryInfo",
                "AspectHistogram",
            ],
        }

        # Add category filter
        if config.category_id:
            body["categoryId"] = config.category_id

        # Build item filters
        item_filters = []

        # Price range filters
        if config.min_price is not None:
            item_filters.append({
                "name": "MinPrice",
                "value": str(config.min_price),
                "paramName": "Currency",
                "paramValue": "USD",
            })

        if config.max_price is not None:
            item_filters.append({
                "name": "MaxPrice",
                "value": str(config.max_price),
                "paramName": "Currency",
                "paramValue": "USD",
            })

        # Condition filter
        if config.condition:
            condition_ids = []
            for cond in config.condition:
                cond_id = self.CONDITION_MAP.get(cond)
                if cond_id:
                    condition_ids.append(cond_id)
                else:
                    # Try case-insensitive match
                    for key, value in self.CONDITION_MAP.items():
                        if key.lower() == cond.lower():
                            condition_ids.append(value)
                            break

            if condition_ids:
                item_filters.append({
                    "name": "Condition",
                    "value": condition_ids,
                })

        # Listing type filter
        if config.listing_type and config.listing_type.value != "All":
            listing_type = self.LISTING_TYPE_MAP.get(
                config.listing_type.value, "All"
            )
            if listing_type != "All":
                item_filters.append({
                    "name": "ListingType",
                    "value": listing_type,
                })

            # Add BestOffer filter for AcceptsOffers
            if config.listing_type.value == "AcceptsOffers":
                item_filters.append({
                    "name": "BestOfferOnly",
                    "value": "true",
                })

        # Free shipping filter
        if config.free_shipping:
            item_filters.append({
                "name": "FreeShippingOnly",
                "value": "true",
            })

        # Location filter
        if config.location:
            item_filters.append({
                "name": "LocatedIn",
                "value": config.location,
            })

        # Add item filters to body
        if item_filters:
            body["itemFilter"] = item_filters

        # Sort order
        if config.sort_order:
            sort_order = self.SORT_ORDER_MAP.get(
                config.sort_order.value, "BestMatch"
            )
            body["sortOrder"] = sort_order

        return body

    def _make_request(
        self,
        operation: str,
        body: dict,
        use_cache: bool = True
    ) -> dict:
        """Make API request with retry logic.

        Args:
            operation: API operation name
            body: Request body
            use_cache: Whether to use caching for this request

        Returns:
            Response data dictionary

        Raises:
            EbayAPIError: On API errors
            RateLimitExceeded: When rate limit is hit
        """
        # Check cache first
        if use_cache and self.cache_enabled:
            cache_key = {"operation": operation, "body": body}
            cached = self.cache.get(cache_key)
            if cached:
                return cached

        # Rate limiting
        elapsed = time.time() - self.last_call_time
        if elapsed < self.min_call_interval:
            time.sleep(self.min_call_interval - elapsed)

        # Check daily limit
        if self.calls_today >= self.daily_limit:
            raise RateLimitExceeded(
                f"Daily API limit of {self.daily_limit} calls exceeded. "
                "Wait until tomorrow or upgrade your eBay developer account."
            )

        headers = self._build_headers(operation)
        last_error = None

        for attempt in range(self.max_retries):
            try:
                self.logger.debug(f"API call {operation} (attempt {attempt + 1})")

                response = self.session.post(
                    self.base_url,
                    headers=headers,
                    json=body,
                    timeout=self.timeout,
                )

                self.last_call_time = time.time()
                self.calls_today += 1

                # Parse response
                data = response.json()

                # Check for API errors
                response_key = f"{operation}Response"
                if response_key not in data:
                    raise EbayAPIError(f"Invalid response format: {data}")

                api_response = data[response_key]

                # Check ack status
                ack = api_response.get("ack", ["Failure"])[0]
                if ack == "Failure":
                    errors = api_response.get("errorMessage", [{}])[0].get("error", [])
                    if errors:
                        error = errors[0]
                        error_id = error.get("errorId", ["Unknown"])[0]
                        message = error.get("message", ["Unknown error"])[0]
                        severity = error.get("severity", ["Error"])[0]

                        # Check for specific error types
                        if "Invalid Application ID" in message:
                            raise InvalidCredentials(message, error_id, severity)
                        elif "call limit" in message.lower():
                            raise RateLimitExceeded(message, error_id, severity)
                        else:
                            raise EbayAPIError(message, error_id, severity)
                    else:
                        raise EbayAPIError("Unknown API error")

                # Cache successful response
                if use_cache and self.cache_enabled:
                    cache_key = {"operation": operation, "body": body}
                    self.cache.set(cache_key, api_response)

                return api_response

            except requests.RequestException as e:
                last_error = e
                self.logger.warning(
                    f"Request failed (attempt {attempt + 1}/{self.max_retries}): {e}"
                )
                if attempt < self.max_retries - 1:
                    delay = 2 ** attempt  # Exponential backoff
                    time.sleep(delay)

        raise EbayAPIError(f"Request failed after {self.max_retries} attempts: {last_error}")

    def find_items(
        self,
        config: SearchConfig,
        page_number: int = 1,
        entries_per_page: int = 100
    ) -> dict:
        """Find items using advanced search.

        Args:
            config: Search configuration
            page_number: Page number to retrieve
            entries_per_page: Number of entries per page

        Returns:
            API response dictionary
        """
        operation = (
            self.FIND_COMPLETED_ITEMS if config.sold_items
            else self.FIND_ITEMS_ADVANCED
        )

        body = self._build_request_body(config, page_number, entries_per_page)

        return self._make_request(operation, body)

    def _parse_listing(self, item: dict, is_sold: bool = False) -> EbayListing:
        """Parse API item response into EbayListing object.

        Args:
            item: Item data from API response
            is_sold: Whether this is a sold/completed listing

        Returns:
            EbayListing object
        """
        # Extract basic info
        item_id = item.get("itemId", [""])[0]
        title = item.get("title", [""])[0]

        # Extract pricing
        selling_status = item.get("sellingStatus", [{}])[0]
        current_price = selling_status.get("currentPrice", [{}])[0]
        price = float(current_price.get("__value__", 0))
        currency = current_price.get("@currencyId", "USD")

        # Bid count
        bid_count = int(selling_status.get("bidCount", [0])[0])

        # Extract shipping info
        shipping_info = item.get("shippingInfo", [{}])[0]
        shipping_cost = None
        free_shipping = False

        shipping_service_cost = shipping_info.get("shippingServiceCost", [{}])
        if shipping_service_cost:
            cost_data = shipping_service_cost[0]
            if isinstance(cost_data, dict):
                shipping_cost = float(cost_data.get("__value__", 0))
                if shipping_cost == 0:
                    free_shipping = True
            elif cost_data == "0.0":
                free_shipping = True

        shipping_type = shipping_info.get("shippingType", [""])[0]
        if shipping_type == "Free":
            free_shipping = True

        # Extract location
        item_location = item.get("location", [""])[0]
        country = item.get("country", [""])[0]
        if country and item_location:
            item_location = f"{item_location}, {country}"
        elif country:
            item_location = country

        # Extract seller info
        seller_info = item.get("sellerInfo", [{}])[0]
        seller_username = seller_info.get("sellerUserName", [""])[0]
        seller_feedback_score = int(seller_info.get("feedbackScore", [0])[0])
        seller_feedback_percent = float(
            seller_info.get("positiveFeedbackPercent", [0])[0]
        )

        # Extract listing info
        listing_info = item.get("listingInfo", [{}])[0]
        listing_type = listing_info.get("listingType", [""])[0]

        # Time left and end time
        time_left = listing_info.get("timeLeft", [""])[0]
        end_time = listing_info.get("endTime", [""])[0]

        # Buy it now price
        buy_it_now = listing_info.get("buyItNowPrice", [{}])
        buy_it_now_price = None
        if buy_it_now and isinstance(buy_it_now[0], dict):
            buy_it_now_price = float(buy_it_now[0].get("__value__", 0))

        # Condition
        condition_obj = item.get("condition", [{}])[0]
        condition = condition_obj.get("conditionDisplayName", [""])[0]

        # URLs
        url = item.get("viewItemURL", [""])[0]

        # Images
        image_url = item.get("galleryURL", [""])[0]
        image_urls = []

        gallery_info = item.get("galleryInfoContainer", [{}])
        if gallery_info:
            gallery_urls = gallery_info[0].get("galleryURL", [])
            for g in gallery_urls:
                if isinstance(g, dict):
                    img_url = g.get("__value__", "")
                    if img_url:
                        image_urls.append(img_url)
                elif g:
                    image_urls.append(g)

        if not image_urls and image_url:
            image_urls = [image_url]

        # Watch count
        watchers = int(item.get("listingInfo", [{}])[0].get("watchCount", [0])[0])

        # Create listing object
        listing = EbayListing(
            item_id=item_id,
            title=title,
            price=price,
            currency=currency,
            shipping_cost=shipping_cost,
            free_shipping=free_shipping,
            item_location=item_location,
            seller_username=seller_username,
            seller_feedback_score=seller_feedback_score,
            seller_feedback_percent=seller_feedback_percent,
            num_bids=bid_count if bid_count > 0 else None,
            time_left=time_left if time_left else None,
            end_date=end_time if end_time else None,
            condition=condition if condition else None,
            listing_type=listing_type if listing_type else None,
            buy_it_now_price=buy_it_now_price,
            url=url,
            image_url=image_url if image_url else None,
            image_urls=image_urls,
            is_sold=is_sold,
            watchers=watchers if watchers > 0 else None,
        )

        if is_sold:
            listing.sold_price = price

        return listing

    def search(
        self,
        config: SearchConfig,
        fetch_details: bool = False
    ) -> list[EbayListing]:
        """Execute search and return all listings.

        Args:
            config: Search configuration
            fetch_details: Whether to fetch additional details (not needed with API)

        Returns:
            List of EbayListing objects
        """
        all_listings = []
        seen_ids = set()

        self.logger.info(f"Starting API search for: {config.keywords}")
        self.logger.info(f"Max pages: {config.max_pages}")

        for page in range(1, config.max_pages + 1):
            self.logger.info(f"Fetching page {page}/{config.max_pages}")

            try:
                response = self.find_items(config, page_number=page)

                # Extract pagination info
                pagination = response.get("paginationOutput", [{}])[0]
                total_pages = int(pagination.get("totalPages", [0])[0])
                total_entries = int(pagination.get("totalEntries", [0])[0])

                if page == 1:
                    self.logger.info(f"Total results: {total_entries} across {total_pages} pages")

                # Extract items
                search_result = response.get("searchResult", [{}])[0]
                items = search_result.get("item", [])

                if not items:
                    self.logger.info(f"No items found on page {page}, stopping")
                    break

                # Parse items
                new_count = 0
                for item in items:
                    listing = self._parse_listing(item, config.sold_items)
                    if listing.item_id not in seen_ids:
                        seen_ids.add(listing.item_id)
                        all_listings.append(listing)
                        new_count += 1

                self.logger.info(
                    f"Page {page}: {new_count} new listings (total: {len(all_listings)})"
                )

                # Check if we've reached the last page
                if page >= total_pages:
                    self.logger.info("Reached last page of results")
                    break

            except EbayAPIError as e:
                self.logger.error(f"API error on page {page}: {e}")
                if isinstance(e, RateLimitExceeded):
                    raise
                break

        self.logger.info(f"Search complete. Total listings: {len(all_listings)}")
        return all_listings

    def get_api_usage(self) -> dict:
        """Get current API usage statistics.

        Returns:
            Dictionary with usage information
        """
        return {
            "calls_today": self.calls_today,
            "daily_limit": self.daily_limit,
            "remaining": self.daily_limit - self.calls_today,
            "cache_enabled": self.cache_enabled,
        }

    def clear_cache(self) -> int:
        """Clear the response cache.

        Returns:
            Number of cache entries cleared
        """
        if self.cache:
            return self.cache.clear()
        return 0

    def close(self) -> None:
        """Close the API client session."""
        self.session.close()
        self.logger.info("API client session closed")

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
        return False
