"""Utility functions for eBay scraper."""

import logging
import time
import random
from functools import wraps
from typing import Callable, Any
import requests


def setup_logging(
    level: int = logging.INFO,
    log_file: str | None = None,
    format_string: str | None = None
) -> logging.Logger:
    """Set up logging configuration.

    Args:
        level: Logging level
        log_file: Optional file path to write logs
        format_string: Custom format string for log messages

    Returns:
        Configured logger instance
    """
    logger = logging.getLogger("ebay_scraper")
    logger.setLevel(level)

    # Clear existing handlers
    logger.handlers.clear()

    if format_string is None:
        format_string = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

    formatter = logging.Formatter(format_string)

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # File handler (optional)
    if log_file:
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger


class RateLimiter:
    """Rate limiter with configurable delays."""

    def __init__(
        self,
        min_delay: float = 2.0,
        max_delay: float = 4.0,
        respect_retry_after: bool = True
    ):
        """Initialize rate limiter.

        Args:
            min_delay: Minimum delay between requests in seconds
            max_delay: Maximum delay between requests in seconds
            respect_retry_after: Whether to respect Retry-After headers
        """
        self.min_delay = min_delay
        self.max_delay = max_delay
        self.respect_retry_after = respect_retry_after
        self.last_request_time = 0
        self.logger = logging.getLogger("ebay_scraper.rate_limiter")

    def wait(self) -> None:
        """Wait before making the next request."""
        current_time = time.time()
        elapsed = current_time - self.last_request_time

        # Calculate random delay
        delay = random.uniform(self.min_delay, self.max_delay)

        # Only wait if not enough time has passed
        if elapsed < delay:
            wait_time = delay - elapsed
            self.logger.debug(f"Rate limiting: waiting {wait_time:.2f}s")
            time.sleep(wait_time)

        self.last_request_time = time.time()

    def handle_retry_after(self, response: requests.Response) -> None:
        """Handle Retry-After header from response."""
        if not self.respect_retry_after:
            return

        retry_after = response.headers.get("Retry-After")
        if retry_after:
            try:
                wait_time = int(retry_after)
                self.logger.warning(f"Retry-After header received, waiting {wait_time}s")
                time.sleep(wait_time)
            except ValueError:
                pass


def retry_with_backoff(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exponential_base: float = 2.0,
    retryable_exceptions: tuple = (requests.RequestException,),
    retryable_status_codes: tuple = (429, 500, 502, 503, 504)
) -> Callable:
    """Decorator for retrying functions with exponential backoff.

    Args:
        max_retries: Maximum number of retry attempts
        base_delay: Initial delay in seconds
        max_delay: Maximum delay cap in seconds
        exponential_base: Base for exponential backoff calculation
        retryable_exceptions: Tuple of exceptions to retry on
        retryable_status_codes: HTTP status codes to retry on

    Returns:
        Decorated function
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            logger = logging.getLogger("ebay_scraper.retry")
            last_exception = None

            for attempt in range(max_retries + 1):
                try:
                    result = func(*args, **kwargs)

                    # Check if result is a Response object with retryable status
                    if isinstance(result, requests.Response):
                        if result.status_code in retryable_status_codes:
                            if attempt < max_retries:
                                delay = min(
                                    base_delay * (exponential_base ** attempt),
                                    max_delay
                                )
                                logger.warning(
                                    f"Retryable status {result.status_code}, "
                                    f"attempt {attempt + 1}/{max_retries + 1}, "
                                    f"waiting {delay:.2f}s"
                                )
                                time.sleep(delay)
                                continue

                    return result

                except retryable_exceptions as e:
                    last_exception = e
                    if attempt < max_retries:
                        delay = min(
                            base_delay * (exponential_base ** attempt),
                            max_delay
                        )
                        logger.warning(
                            f"Request failed: {e}, "
                            f"attempt {attempt + 1}/{max_retries + 1}, "
                            f"waiting {delay:.2f}s"
                        )
                        time.sleep(delay)
                    else:
                        logger.error(f"Max retries exceeded: {e}")
                        raise

            if last_exception:
                raise last_exception
            return result

        return wrapper
    return decorator


def clean_price(price_str: str) -> float | None:
    """Clean and parse price string to float.

    Args:
        price_str: Price string (e.g., "$19.99", "GBP 15.00")

    Returns:
        Parsed price as float or None if parsing fails
    """
    if not price_str:
        return None

    # Remove currency symbols and text
    cleaned = price_str.replace("$", "").replace(",", "")
    cleaned = cleaned.replace("USD", "").replace("GBP", "").replace("EUR", "")
    cleaned = cleaned.strip()

    # Handle price ranges (take the first price)
    if " to " in cleaned:
        cleaned = cleaned.split(" to ")[0]

    try:
        return float(cleaned)
    except ValueError:
        return None


def clean_text(text: str | None) -> str:
    """Clean text by removing extra whitespace.

    Args:
        text: Text to clean

    Returns:
        Cleaned text
    """
    if not text:
        return ""
    return " ".join(text.split()).strip()


def extract_item_id(url: str) -> str | None:
    """Extract eBay item ID from URL.

    Args:
        url: eBay item URL

    Returns:
        Item ID or None if not found
    """
    import re

    # Pattern for eBay item URLs
    patterns = [
        r"/itm/(\d+)",
        r"/itm/[^/]+/(\d+)",
        r"item=(\d+)",
    ]

    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)

    return None


def get_user_agent() -> str:
    """Get a realistic user agent string.

    Returns:
        User agent string
    """
    user_agents = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
    ]
    return random.choice(user_agents)
