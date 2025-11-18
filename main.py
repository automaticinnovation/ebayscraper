#!/usr/bin/env python3
"""eBay Scraper - Command line interface."""

import argparse
import logging
import sys
from pathlib import Path

from ebay_scraper.scraper import EbayScraper
from ebay_scraper.output import OutputHandler, DataAnalyzer
from ebay_scraper.config import (
    load_config,
    create_search_config,
    merge_cli_args,
    get_default_config,
)
from ebay_scraper.utils import setup_logging


def parse_arguments() -> argparse.Namespace:
    """Parse command line arguments.

    Returns:
        Parsed arguments namespace
    """
    parser = argparse.ArgumentParser(
        description="Scrape eBay listings based on search criteria",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s -k "vintage camera" --pages 3
  %(prog)s -k "iphone 13" --min-price 200 --max-price 500 --condition Used
  %(prog)s -k "graphics card" --listing-type BuyItNow --sort PriceLowHigh
  %(prog)s -k "sneakers" --sold --analyze
  %(prog)s -c config.yaml
        """
    )

    # Config file
    parser.add_argument(
        "-c", "--config",
        help="Path to YAML configuration file"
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
        help="Maximum number of pages to scrape"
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

    # Scraper settings
    scraper_group = parser.add_argument_group("Scraper Settings")
    scraper_group.add_argument(
        "--min-delay",
        type=float,
        dest="min_delay",
        help="Minimum delay between requests (seconds)"
    )
    scraper_group.add_argument(
        "--max-delay",
        type=float,
        dest="max_delay",
        help="Maximum delay between requests (seconds)"
    )
    scraper_group.add_argument(
        "--fetch-details",
        action="store_true",
        dest="fetch_details",
        help="Fetch additional details for each listing (slower)"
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
        help="Show analysis summary after scraping"
    )
    output_group.add_argument(
        "--no-analyze",
        action="store_true",
        dest="no_analyze",
        help="Skip analysis summary"
    )

    # Filter output
    filter_group = parser.add_argument_group("Output Filtering")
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

    return parser.parse_args()


def main():
    """Main entry point for eBay scraper."""
    args = parse_arguments()

    # Load configuration
    if args.config and Path(args.config).exists():
        config = load_config(args.config)
    else:
        config = get_default_config()

    # Merge CLI arguments into config
    config = merge_cli_args(config, args)

    # Validate keywords
    if not config["search"].get("keywords"):
        print("Error: Search keywords are required. Use -k or --keywords")
        sys.exit(1)

    # Setup logging
    log_level = logging.INFO
    if args.verbose:
        log_level = logging.DEBUG
    elif args.quiet:
        log_level = logging.WARNING

    log_file = args.log_file or config["logging"].get("file")
    logger = setup_logging(level=log_level, log_file=log_file)

    logger.info("Starting eBay Scraper")
    logger.debug(f"Configuration: {config}")

    # Create search config
    search_config = create_search_config(config)

    # Initialize scraper
    scraper_settings = config.get("scraper", {})
    scraper = EbayScraper(
        min_delay=scraper_settings.get("min_delay", 2.0),
        max_delay=scraper_settings.get("max_delay", 4.0),
        max_retries=scraper_settings.get("max_retries", 3),
        timeout=scraper_settings.get("timeout", 30),
    )

    # Initialize output handler
    output_settings = config.get("output", {})
    output_dir = output_settings.get("directory", "output")
    output_handler = OutputHandler(output_dir)

    try:
        # Execute search
        fetch_details = (
            args.fetch_details or
            scraper_settings.get("fetch_details", False)
        )

        with scraper:
            listings = scraper.search(search_config, fetch_details=fetch_details)

        if not listings:
            logger.warning("No listings found")
            print("\nNo listings found for your search criteria.")
            sys.exit(0)

        # Deduplication
        if args.dedupe_file and Path(args.dedupe_file).exists():
            listings = output_handler.deduplicate(listings, args.dedupe_file)

        # Filter results
        if args.filter_max_price or args.filter_min_price:
            listings = output_handler.filter_by_price(
                listings,
                max_price=args.filter_max_price,
                min_price=args.filter_min_price,
                include_shipping=True
            )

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
            analyzer = DataAnalyzer()
            analysis = analyzer.analyze(listings)
            analyzer.print_summary(analysis)

        logger.info("Scraping completed successfully")

    except KeyboardInterrupt:
        logger.info("Scraping interrupted by user")
        print("\nScraping interrupted.")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Scraping failed: {e}")
        print(f"\nError: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
