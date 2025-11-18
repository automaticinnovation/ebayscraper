#!/usr/bin/env python3
"""eBay Finding API Search Tool - Command line interface."""

import argparse
import logging
import sys
import os
from pathlib import Path

from ebay_scraper.api_client import (
    EbayFindingAPI,
    EbayAPIError,
    RateLimitExceeded,
    InvalidCredentials,
)
from ebay_scraper.output import OutputHandler, DataAnalyzer
from ebay_scraper.config import (
    load_config,
    create_search_config,
    merge_cli_args,
    get_default_config,
    get_api_credentials,
)
from ebay_scraper.utils import setup_logging


def parse_arguments() -> argparse.Namespace:
    """Parse command line arguments.

    Returns:
        Parsed arguments namespace
    """
    parser = argparse.ArgumentParser(
        description="Search eBay listings using the official Finding API",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s -k "vintage camera" --pages 3
  %(prog)s -k "iphone 13" --min-price 200 --max-price 500 --condition Used
  %(prog)s -k "graphics card" --listing-type BuyItNow --sort PriceLowHigh
  %(prog)s -k "sneakers" --sold --analyze
  %(prog)s -k "laptop" --min-seller-rating 95 --filter-max-price 500
  %(prog)s -k "watches" --compare  # Compare current vs sold prices
  %(prog)s -c config.yaml

Environment Variables:
  EBAY_APP_ID    Your eBay Application ID (required)
  EBAY_SANDBOX   Set to 'true' to use sandbox environment
        """
    )

    # Config file
    parser.add_argument(
        "-c", "--config",
        help="Path to YAML configuration file"
    )

    # API settings
    api_group = parser.add_argument_group("API Settings")
    api_group.add_argument(
        "--app-id",
        dest="app_id",
        help="eBay App ID (overrides EBAY_APP_ID env var)"
    )
    api_group.add_argument(
        "--sandbox",
        action="store_true",
        help="Use eBay sandbox environment"
    )
    api_group.add_argument(
        "--no-cache",
        action="store_true",
        dest="no_cache",
        help="Disable API response caching"
    )
    api_group.add_argument(
        "--clear-cache",
        action="store_true",
        dest="clear_cache",
        help="Clear API cache before running"
    )

    # Search parameters
    search_group = parser.add_argument_group("Search Parameters")
    search_group.add_argument(
        "-k", "--keywords",
        help="Search keywords (required if not using config file)"
    )
    search_group.add_argument(
        "--min-price",
        type=float,
        dest="min_price",
        help="Minimum price filter"
    )
    search_group.add_argument(
        "--max-price",
        type=float,
        dest="max_price",
        help="Maximum price filter"
    )
    search_group.add_argument(
        "--condition",
        nargs="+",
        help="Item condition filter (e.g., New Used)"
    )
    search_group.add_argument(
        "--listing-type",
        dest="listing_type",
        choices=["All", "Auction", "BuyItNow", "AcceptsOffers"],
        help="Listing type filter"
    )
    search_group.add_argument(
        "--sort",
        dest="sort_order",
        choices=["BestMatch", "EndingSoonest", "NewlyListed", "PriceLowHigh", "PriceHighLow"],
        help="Sort order for results"
    )
    search_group.add_argument(
        "--pages",
        type=int,
        help="Maximum number of pages to retrieve"
    )
    search_group.add_argument(
        "--sold",
        action="store_true",
        help="Search completed/sold listings"
    )
    search_group.add_argument(
        "--free-shipping",
        action="store_true",
        dest="free_shipping",
        help="Only show items with free shipping"
    )
    search_group.add_argument(
        "--category",
        dest="category_id",
        help="eBay category ID"
    )
    search_group.add_argument(
        "--location",
        help="Filter by seller location (country code, e.g., US, UK)"
    )

    # Output settings
    output_group = parser.add_argument_group("Output Settings")
    output_group.add_argument(
        "-o", "--output-dir",
        dest="output_dir",
        help="Output directory for saved files"
    )
    output_group.add_argument(
        "-f", "--format",
        choices=["csv", "json", "both"],
        help="Output format"
    )
    output_group.add_argument(
        "--analyze",
        action="store_true",
        help="Show analysis summary after search"
    )
    output_group.add_argument(
        "--no-analyze",
        action="store_true",
        dest="no_analyze",
        help="Skip analysis summary"
    )
    output_group.add_argument(
        "--compare",
        action="store_true",
        help="Compare current listings with sold listings (runs two searches)"
    )

    # Post-retrieval filters
    filter_group = parser.add_argument_group("Post-Retrieval Filters")
    filter_group.add_argument(
        "--filter-max-price",
        type=float,
        dest="filter_max_price",
        help="Filter results to only include items under this total price"
    )
    filter_group.add_argument(
        "--filter-min-price",
        type=float,
        dest="filter_min_price",
        help="Filter results to only include items over this total price"
    )
    filter_group.add_argument(
        "--min-seller-rating",
        type=float,
        dest="min_seller_rating",
        help="Filter by minimum seller positive feedback percentage (e.g., 95)"
    )

    # Deduplication
    parser.add_argument(
        "--dedupe",
        dest="dedupe_file",
        help="Path to existing JSON file for deduplication"
    )

    # Logging
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose logging (DEBUG level)"
    )
    parser.add_argument(
        "-q", "--quiet",
        action="store_true",
        help="Quiet mode (WARNING level only)"
    )
    parser.add_argument(
        "--log-file",
        dest="log_file",
        help="Write logs to file"
    )

    # Utility
    parser.add_argument(
        "--usage",
        action="store_true",
        help="Show API usage statistics and exit"
    )

    return parser.parse_args()


def main():
    """Main entry point for eBay Finding API search tool."""
    args = parse_arguments()

    # Load configuration
    if args.config and Path(args.config).exists():
        config = load_config(args.config)
    else:
        config = get_default_config()

    # Merge CLI arguments into config
    config = merge_cli_args(config, args)

    # Add location to config if provided
    if hasattr(args, "location") and args.location:
        config["search"]["location"] = args.location

    # Setup logging
    log_level = logging.INFO
    if args.verbose:
        log_level = logging.DEBUG
    elif args.quiet:
        log_level = logging.WARNING

    log_file = args.log_file or config.get("logging", {}).get("file")
    logger = setup_logging(level=log_level, log_file=log_file)

    # Get API credentials
    api_config = config.get("api", {})
    app_id = args.app_id or api_config.get("app_id") or os.getenv("EBAY_APP_ID")
    sandbox = args.sandbox or api_config.get("sandbox", False)
    cache_enabled = not args.no_cache and api_config.get("cache_enabled", True)

    if not app_id:
        print("Error: eBay App ID is required.")
        print("\nSet the EBAY_APP_ID environment variable:")
        print("  export EBAY_APP_ID=your-app-id")
        print("\nOr use the --app-id option:")
        print("  python main.py --app-id your-app-id -k \"search terms\"")
        print("\nGet your App ID at: https://developer.ebay.com/")
        sys.exit(1)

    # Validate keywords (unless just showing usage)
    if not args.usage and not config["search"].get("keywords"):
        print("Error: Search keywords are required. Use -k or --keywords")
        sys.exit(1)

    logger.info("Starting eBay Finding API Search Tool")

    try:
        # Initialize API client
        api = EbayFindingAPI(
            app_id=app_id,
            sandbox=sandbox,
            timeout=api_config.get("timeout", 30),
            max_retries=api_config.get("max_retries", 3),
            cache_enabled=cache_enabled,
            cache_ttl_minutes=api_config.get("cache_ttl_minutes", 30),
        )

        # Clear cache if requested
        if args.clear_cache:
            cleared = api.clear_cache()
            print(f"Cleared {cleared} cache entries")

        # Show usage and exit
        if args.usage:
            usage = api.get_api_usage()
            print("\nAPI Usage Statistics:")
            print(f"  Calls today: {usage['calls_today']}")
            print(f"  Daily limit: {usage['daily_limit']}")
            print(f"  Remaining: {usage['remaining']}")
            print(f"  Cache enabled: {usage['cache_enabled']}")
            sys.exit(0)

        # Create search config
        search_config = create_search_config(config)

        # Initialize output handler
        output_settings = config.get("output", {})
        output_dir = output_settings.get("directory", "output")
        output_handler = OutputHandler(output_dir)

        # Initialize analyzer
        analyzer = DataAnalyzer()

        # Execute search
        with api:
            if args.compare:
                # Run both current and sold searches for comparison
                logger.info("Running comparison search (current and sold listings)")

                # Search current listings
                search_config.sold_items = False
                current_listings = api.search(search_config)

                # Search sold listings
                search_config.sold_items = True
                sold_listings = api.search(search_config)

                if not current_listings and not sold_listings:
                    logger.warning("No listings found")
                    print("\nNo listings found for your search criteria.")
                    sys.exit(0)

                # Apply filters to both
                filter_config = config.get("filter", {})
                if args.filter_max_price or args.filter_min_price or args.min_seller_rating:
                    current_listings = output_handler.filter_listings(
                        current_listings,
                        max_price=args.filter_max_price or filter_config.get("max_total_price"),
                        min_price=args.filter_min_price or filter_config.get("min_total_price"),
                        min_seller_rating=args.min_seller_rating or filter_config.get("min_seller_rating"),
                    )
                    sold_listings = output_handler.filter_listings(
                        sold_listings,
                        max_price=args.filter_max_price or filter_config.get("max_total_price"),
                        min_price=args.filter_min_price or filter_config.get("min_total_price"),
                        min_seller_rating=args.min_seller_rating or filter_config.get("min_seller_rating"),
                    )

                # Save results
                output_format = args.format or output_settings.get("format", "both")

                # Save current listings
                if current_listings:
                    if output_format in ["csv", "both"]:
                        csv_path = output_handler.save_to_csv(current_listings, "current_listings.csv")
                        print(f"\nCurrent listings saved to: {csv_path}")
                    if output_format in ["json", "both"]:
                        json_path = output_handler.save_to_json(current_listings, "current_listings.json")
                        print(f"Current listings saved to: {json_path}")

                # Save sold listings
                if sold_listings:
                    if output_format in ["csv", "both"]:
                        csv_path = output_handler.save_to_csv(sold_listings, "sold_listings.csv")
                        print(f"\nSold listings saved to: {csv_path}")
                    if output_format in ["json", "both"]:
                        json_path = output_handler.save_to_json(sold_listings, "sold_listings.json")
                        print(f"Sold listings saved to: {json_path}")

                # Show comparison
                comparison = analyzer.compare_with_sold(current_listings, sold_listings)
                analyzer.print_comparison(comparison)

                # Show individual analyses if requested
                show_analyze = (
                    args.analyze or
                    (output_settings.get("analyze", True) and not args.no_analyze)
                )
                if show_analyze:
                    if current_listings:
                        print("\n--- Current Listings ---")
                        analysis = analyzer.analyze(current_listings)
                        analyzer.print_summary(analysis)
                    if sold_listings:
                        print("\n--- Sold Listings ---")
                        analysis = analyzer.analyze(sold_listings)
                        analyzer.print_summary(analysis)

            else:
                # Standard single search
                listings = api.search(search_config)

                if not listings:
                    logger.warning("No listings found")
                    print("\nNo listings found for your search criteria.")
                    sys.exit(0)

                # Deduplication
                if args.dedupe_file and Path(args.dedupe_file).exists():
                    listings = output_handler.deduplicate(listings, args.dedupe_file)

                # Apply post-retrieval filters
                filter_config = config.get("filter", {})
                if args.filter_max_price or args.filter_min_price or args.min_seller_rating:
                    listings = output_handler.filter_listings(
                        listings,
                        max_price=args.filter_max_price or filter_config.get("max_total_price"),
                        min_price=args.filter_min_price or filter_config.get("min_total_price"),
                        min_seller_rating=args.min_seller_rating or filter_config.get("min_seller_rating"),
                    )

                if not listings:
                    print("\nNo listings remaining after applying filters.")
                    sys.exit(0)

                # Save results
                output_format = args.format or output_settings.get("format", "both")

                if output_format == "csv":
                    filepath = output_handler.save_to_csv(listings)
                    print(f"\nResults saved to: {filepath}")
                elif output_format == "json":
                    filepath = output_handler.save_to_json(listings)
                    print(f"\nResults saved to: {filepath}")
                else:  # both
                    csv_path, json_path = output_handler.save_both(listings)
                    print(f"\nResults saved to:")
                    print(f"  CSV:  {csv_path}")
                    print(f"  JSON: {json_path}")

                # Show analysis
                show_analyze = (
                    args.analyze or
                    (output_settings.get("analyze", True) and not args.no_analyze)
                )

                if show_analyze:
                    analysis = analyzer.analyze(listings)
                    analyzer.print_summary(analysis)

            # Show API usage
            usage = api.get_api_usage()
            logger.info(f"API calls used: {usage['calls_today']}/{usage['daily_limit']}")

        logger.info("Search completed successfully")

    except InvalidCredentials as e:
        logger.error(f"Invalid credentials: {e}")
        print(f"\nError: Invalid eBay App ID")
        print("Please check your App ID and try again.")
        print("Get your App ID at: https://developer.ebay.com/")
        sys.exit(1)

    except RateLimitExceeded as e:
        logger.error(f"Rate limit exceeded: {e}")
        print(f"\nError: API rate limit exceeded")
        print("The free tier allows 5000 calls per day.")
        print("Please wait until tomorrow or upgrade your eBay developer account.")
        sys.exit(1)

    except EbayAPIError as e:
        logger.error(f"API error: {e}")
        print(f"\nAPI Error: {e}")
        sys.exit(1)

    except KeyboardInterrupt:
        logger.info("Search interrupted by user")
        print("\nSearch interrupted.")
        sys.exit(1)

    except Exception as e:
        logger.error(f"Search failed: {e}", exc_info=True)
        print(f"\nError: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
