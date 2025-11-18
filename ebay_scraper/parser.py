"""HTML parsing and data extraction for eBay listings."""

import re
import logging
from typing import Optional
from bs4 import BeautifulSoup, Tag

from .models import EbayListing
from .utils import clean_price, clean_text, extract_item_id


class EbayParser:
    """Parser for eBay search results and listing pages."""

    def __init__(self):
        """Initialize the parser."""
        self.logger = logging.getLogger("ebay_scraper.parser")

    def parse_search_results(
        self,
        html: str,
        is_sold: bool = False
    ) -> list[EbayListing]:
        """Parse eBay search results page.

        Args:
            html: HTML content of search results page
            is_sold: Whether these are sold listings

        Returns:
            List of parsed EbayListing objects
        """
        soup = BeautifulSoup(html, "lxml")
        listings = []

        # Find all listing items - eBay uses various container classes
        items = soup.select("li.s-item")

        for item in items:
            try:
                listing = self._parse_listing_item(item, is_sold)
                if listing and listing.item_id:
                    listings.append(listing)
            except Exception as e:
                self.logger.debug(f"Failed to parse listing item: {e}")
                continue

        self.logger.info(f"Parsed {len(listings)} listings from search results")
        return listings

    def _parse_listing_item(
        self,
        item: Tag,
        is_sold: bool = False
    ) -> Optional[EbayListing]:
        """Parse a single listing item from search results.

        Args:
            item: BeautifulSoup Tag for the listing item
            is_sold: Whether this is a sold listing

        Returns:
            EbayListing object or None if parsing fails
        """
        # Extract URL and item ID
        link = item.select_one("a.s-item__link")
        if not link:
            return None

        url = link.get("href", "")
        item_id = extract_item_id(url)

        if not item_id:
            return None

        # Extract title
        title_elem = item.select_one(".s-item__title")
        title = clean_text(title_elem.get_text()) if title_elem else ""

        # Skip placeholder items
        if not title or title.lower() == "shop on ebay":
            return None

        # Extract price
        price_elem = item.select_one(".s-item__price")
        price_text = price_elem.get_text() if price_elem else ""
        price = clean_price(price_text) or 0.0

        # Detect currency
        currency = "USD"
        if "GBP" in price_text or "£" in price_text:
            currency = "GBP"
        elif "EUR" in price_text or "€" in price_text:
            currency = "EUR"

        # Extract shipping cost
        shipping_elem = item.select_one(".s-item__shipping, .s-item__freeXDays")
        shipping_text = shipping_elem.get_text() if shipping_elem else ""
        free_shipping = "free" in shipping_text.lower()
        shipping_cost = None

        if not free_shipping and shipping_elem:
            shipping_cost = clean_price(shipping_text)

        # Extract item location
        location_elem = item.select_one(".s-item__location, .s-item__itemLocation")
        item_location = clean_text(location_elem.get_text()) if location_elem else None
        if item_location:
            item_location = item_location.replace("from ", "")

        # Extract seller info
        seller_elem = item.select_one(".s-item__seller-info-text")
        seller_username = None
        seller_feedback_score = None
        seller_feedback_percent = None

        if seller_elem:
            seller_text = seller_elem.get_text()
            # Parse seller info like "seller_name (1234) 99.5%"
            seller_match = re.search(r"([^\(]+)\((\d+)\)\s*([\d.]+)%?", seller_text)
            if seller_match:
                seller_username = seller_match.group(1).strip()
                seller_feedback_score = int(seller_match.group(2))
                seller_feedback_percent = float(seller_match.group(3))

        # Extract bids
        bids_elem = item.select_one(".s-item__bids")
        num_bids = None
        if bids_elem:
            bids_text = bids_elem.get_text()
            bids_match = re.search(r"(\d+)\s*bid", bids_text)
            if bids_match:
                num_bids = int(bids_match.group(1))

        # Extract time left
        time_elem = item.select_one(".s-item__time-left, .s-item__time-end")
        time_left = clean_text(time_elem.get_text()) if time_elem else None

        # Extract condition
        condition_elem = item.select_one(".SECONDARY_INFO")
        condition = clean_text(condition_elem.get_text()) if condition_elem else None

        # Determine listing type
        listing_type = None
        if num_bids is not None or time_left:
            listing_type = "Auction"
        elif item.select_one(".s-item__buyItNowOption"):
            listing_type = "Buy It Now"

        # Extract image URL
        image_elem = item.select_one(".s-item__image-img, img.s-item__image-img")
        image_url = None
        if image_elem:
            image_url = image_elem.get("src") or image_elem.get("data-src")

        # Extract watchers
        watchers_elem = item.select_one(".s-item__watchCount, .NEGATIVE")
        watchers = None
        if watchers_elem:
            watchers_text = watchers_elem.get_text()
            watchers_match = re.search(r"(\d+)\s*watch", watchers_text.lower())
            if watchers_match:
                watchers = int(watchers_match.group(1))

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
            num_bids=num_bids,
            time_left=time_left,
            condition=condition,
            listing_type=listing_type,
            url=url,
            image_url=image_url,
            image_urls=[image_url] if image_url else [],
            is_sold=is_sold,
            watchers=watchers,
        )

        if is_sold:
            listing.sold_price = price

        return listing

    def get_total_results(self, html: str) -> int:
        """Extract total number of results from search page.

        Args:
            html: HTML content of search results page

        Returns:
            Total number of results
        """
        soup = BeautifulSoup(html, "lxml")

        # Try different selectors for result count
        count_elem = soup.select_one(".srp-controls__count-heading")
        if count_elem:
            count_text = count_elem.get_text()
            match = re.search(r"([\d,]+)", count_text)
            if match:
                return int(match.group(1).replace(",", ""))

        return 0

    def get_next_page_url(self, html: str) -> Optional[str]:
        """Extract URL for next page of results.

        Args:
            html: HTML content of search results page

        Returns:
            URL for next page or None if not found
        """
        soup = BeautifulSoup(html, "lxml")

        # Find next page link
        next_link = soup.select_one("a.pagination__next")
        if next_link:
            return next_link.get("href")

        return None

    def parse_listing_page(self, html: str) -> dict:
        """Parse individual listing page for additional details.

        Args:
            html: HTML content of listing page

        Returns:
            Dictionary with additional listing details
        """
        soup = BeautifulSoup(html, "lxml")
        details = {}

        # Extract item specifics
        specifics_section = soup.select_one(".ux-layout-section-evo__item-specifics")
        if specifics_section:
            specifics = {}
            rows = specifics_section.select(".ux-labels-values__labels-content")
            for row in rows:
                label = row.select_one(".ux-labels-values__labels")
                value = row.select_one(".ux-labels-values__values")
                if label and value:
                    key = clean_text(label.get_text()).rstrip(":")
                    val = clean_text(value.get_text())
                    specifics[key] = val
            details["item_specifics"] = specifics

        # Extract all image URLs
        image_elems = soup.select("img.ux-image-carousel-item__image")
        if image_elems:
            details["image_urls"] = [
                img.get("src") or img.get("data-src")
                for img in image_elems
                if img.get("src") or img.get("data-src")
            ]

        # Extract description
        desc_elem = soup.select_one("#desc_div, .d-item-description")
        if desc_elem:
            details["description"] = clean_text(desc_elem.get_text())[:500]

        return details
