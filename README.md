# eBay Scraper

A configurable Python tool for scraping eBay listings with support for various search filters, multiple output formats, and data analysis.

## Features

- **Configurable search parameters**: Keywords, price range, condition, listing type, sort order
- **Multiple output formats**: CSV and JSON export
- **Data extraction**: Title, price, shipping, seller info, bids, condition, images, item specifics
- **Pagination support**: Scrape multiple pages of results
- **Rate limiting**: Configurable delays between requests
- **Error handling**: Retry logic with exponential backoff
- **Deduplication**: Avoid duplicate listings across multiple scrapes
- **Sold listings**: Search completed/sold items for price research
- **Data analysis**: Summary statistics including price ranges, seller breakdown

## Installation

### Requirements

- Python 3.10+
- pip

### Setup

1. Clone the repository:
```bash
git clone <repository-url>
cd ebayscraper
```

2. Create a virtual environment (recommended):
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

## Usage

### Basic Usage

```bash
# Search with keywords
python main.py -k "vintage camera"

# Set price range
python main.py -k "iphone 13" --min-price 200 --max-price 500

# Filter by condition
python main.py -k "laptop" --condition Used

# Multiple conditions
python main.py -k "graphics card" --condition New "Open Box"

# Scrape multiple pages
python main.py -k "sneakers" --pages 10
```

### Advanced Usage

```bash
# Buy It Now only, sorted by price
python main.py -k "macbook pro" --listing-type BuyItNow --sort PriceLowHigh

# Search sold listings for price research
python main.py -k "ps5" --sold --analyze

# Free shipping only
python main.py -k "headphones" --free-shipping

# Custom output directory and format
python main.py -k "watches" -o results -f json

# With deduplication from previous scrape
python main.py -k "vinyl records" --dedupe output/previous_results.json

# Filter results by total price (including shipping)
python main.py -k "speakers" --filter-max-price 100

# Fetch additional details (slower but more data)
python main.py -k "vintage poster" --fetch-details

# Verbose logging
python main.py -k "rare coins" -v --log-file scrape.log
```

### Using Configuration File

```bash
# Use custom config file
python main.py -c config.yaml

# Override config with CLI args
python main.py -c config.yaml -k "different search" --pages 3
```

## Configuration

### Command Line Options

#### Search Parameters
| Option | Description |
|--------|-------------|
| `-k, --keywords` | Search keywords (required) |
| `--min-price` | Minimum price filter |
| `--max-price` | Maximum price filter |
| `--condition` | Item condition (New, Used, etc.) |
| `--listing-type` | All, Auction, BuyItNow, AcceptsOffers |
| `--sort` | BestMatch, EndingSoonest, NewlyListed, PriceLowHigh, PriceHighLow |
| `--pages` | Maximum pages to scrape |
| `--sold` | Search completed/sold listings |
| `--free-shipping` | Only free shipping items |
| `--category` | eBay category ID |

#### Scraper Settings
| Option | Description |
|--------|-------------|
| `--min-delay` | Minimum delay between requests (seconds) |
| `--max-delay` | Maximum delay between requests (seconds) |
| `--fetch-details` | Fetch additional details for each listing |

#### Output Settings
| Option | Description |
|--------|-------------|
| `-o, --output-dir` | Output directory |
| `-f, --format` | Output format (csv, json, both) |
| `--analyze` | Show analysis summary |
| `--no-analyze` | Skip analysis summary |
| `--filter-max-price` | Filter results by max total price |
| `--filter-min-price` | Filter results by min total price |
| `--dedupe` | Path to JSON file for deduplication |

#### Logging
| Option | Description |
|--------|-------------|
| `-v, --verbose` | Enable DEBUG logging |
| `-q, --quiet` | WARNING level only |
| `--log-file` | Write logs to file |

### Configuration File (YAML)

Edit `config.yaml` to set default options:

```yaml
search:
  keywords: "vintage camera"
  min_price: 50
  max_price: 500
  condition: ["Used"]
  listing_type: "All"
  sort_order: "PriceLowHigh"
  sold_items: false
  free_shipping: false
  max_pages: 5

scraper:
  min_delay: 2.0
  max_delay: 4.0
  max_retries: 3
  timeout: 30
  fetch_details: false

output:
  directory: "output"
  format: "both"
  analyze: true

logging:
  level: "INFO"
  file: null
```

## Output Data

### CSV Fields

| Field | Description |
|-------|-------------|
| `item_id` | Unique eBay item identifier |
| `title` | Listing title |
| `price` | Current price or bid |
| `currency` | Currency code (USD, GBP, EUR) |
| `shipping_cost` | Shipping cost (null if free) |
| `free_shipping` | Whether shipping is free |
| `item_location` | Seller location |
| `seller_username` | Seller's username |
| `seller_feedback_score` | Seller feedback count |
| `seller_feedback_percent` | Seller positive feedback % |
| `num_bids` | Number of bids (auctions) |
| `time_left` | Time remaining (auctions) |
| `condition` | Item condition |
| `listing_type` | Auction or Buy It Now |
| `url` | Listing URL |
| `image_url` | Primary image URL |
| `image_urls` | All image URLs (pipe-separated) |
| `item_specifics` | Additional item details |
| `is_sold` | Whether item has sold |
| `watchers` | Number of watchers |
| `scraped_at` | Timestamp of scrape |

### JSON Format

JSON output preserves nested structures (image_urls as array, item_specifics as object) and includes a calculated `total_price` field.

## Analysis Summary

When `--analyze` is enabled, the scraper outputs:

- Total listings found
- Price statistics (min, max, mean, median)
- Total price with shipping
- Condition breakdown
- Listing type breakdown
- Free shipping percentage
- Top sellers by listing count

## Programmatic Usage

```python
from ebay_scraper import EbayScraper, SearchConfig, OutputHandler
from ebay_scraper.output import DataAnalyzer
from ebay_scraper.models import ListingType, SortOrder

# Configure search
config = SearchConfig(
    keywords="vintage watch",
    min_price=100,
    max_price=1000,
    condition=["Used"],
    listing_type=ListingType.BUY_IT_NOW,
    sort_order=SortOrder.PRICE_LOW_HIGH,
    max_pages=3
)

# Run scraper
with EbayScraper(min_delay=2.0, max_delay=4.0) as scraper:
    listings = scraper.search(config)

# Save results
output = OutputHandler("output")
output.save_both(listings, prefix="watches")

# Analyze
analyzer = DataAnalyzer()
analysis = analyzer.analyze(listings)
analyzer.print_summary(analysis)

# Filter by price
cheap_items = output.filter_by_price(
    listings,
    max_price=200,
    include_shipping=True
)
```

## Limitations and Considerations

### Rate Limiting
- Default delays of 2-4 seconds between requests
- Respects Retry-After headers
- Consider increasing delays for large scrapes

### Web Scraping Considerations
- eBay's HTML structure may change, requiring parser updates
- Some listings may have incomplete data
- Very high-volume scraping may result in temporary blocks

### eBay API Alternative
For production use cases, consider eBay's official APIs:

- **Browse API**: Search and view items
- **Finding API**: Advanced search capabilities
- **Shopping API**: Item details and user info

Benefits of official APIs:
- More reliable and stable
- Higher rate limits
- Better data quality
- Terms of Service compliance

Register at: https://developer.ebay.com/

### Legal Notice
This tool is for educational and personal research purposes. Users are responsible for:
- Complying with eBay's Terms of Service
- Respecting rate limits and robots.txt
- Not using data for commercial purposes without permission
- Following applicable data protection regulations

## Troubleshooting

### Common Issues

**No listings found**
- Check your search keywords
- Verify price range is reasonable
- Try removing condition filters

**Parsing errors**
- eBay may have updated their HTML structure
- Enable verbose logging (`-v`) to see details
- Open an issue with the error message

**Rate limiting / blocks**
- Increase delay settings
- Reduce pages per scrape
- Wait before retrying

**Missing data fields**
- Some fields may not be available for all listings
- Use `--fetch-details` for more complete data

### Debug Mode

```bash
python main.py -k "test" -v --log-file debug.log
```

## Project Structure

```
ebayscraper/
├── ebay_scraper/
│   ├── __init__.py      # Package exports
│   ├── config.py        # Configuration handling
│   ├── models.py        # Data models
│   ├── output.py        # CSV/JSON handlers
│   ├── parser.py        # HTML parsing
│   ├── scraper.py       # Main scraper logic
│   └── utils.py         # Utilities (rate limiting, etc.)
├── output/              # Default output directory
├── config.yaml          # Default configuration
├── main.py              # CLI entry point
├── requirements.txt     # Dependencies
└── README.md           # Documentation
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## License

MIT License - See LICENSE file for details.
