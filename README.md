# eBay Finding API Search Tool

A powerful Python tool for searching and retrieving eBay listings using eBay's official Finding API. Features configurable search parameters, multiple output formats, data analysis, and price comparison between current and sold listings.

## Features

- **Official eBay Finding API**: Uses eBay's official API for reliable, structured data
- **Comprehensive search parameters**: Keywords, price range, condition, listing type, sort order, location
- **Multiple output formats**: CSV and JSON export
- **Rich data extraction**: Title, price, shipping, seller info (username, feedback score, rating), bids, condition, images
- **Sold listings search**: Search completed/sold items for historical pricing research
- **Price comparison**: Compare current listings with sold listings to gauge market value
- **Post-retrieval filtering**: Filter by price, seller rating after results are retrieved
- **API response caching**: Avoid redundant API calls with built-in caching
- **Pagination support**: Retrieve multiple pages of results (up to 100 items per page)
- **Data analysis**: Summary statistics including price ranges, seller breakdown, condition distribution
- **Rate limit handling**: Automatic handling of eBay's API rate limits

## Getting eBay API Credentials

To use this tool, you need an eBay Developer Account and App ID:

### Step 1: Create an eBay Developer Account

1. Go to [eBay Developers Program](https://developer.ebay.com/)
2. Click "Join" or "Sign In" if you already have an account
3. Complete the registration process

### Step 2: Create an Application

1. After signing in, go to [My Account > Application Keys](https://developer.ebay.com/my/keys)
2. Click "Create a keyset" under either:
   - **Production** (for real eBay data)
   - **Sandbox** (for testing)
3. Give your application a name
4. Select "Finding API" under available APIs (you may need to request access)

### Step 3: Get Your App ID

1. Once created, you'll see your keys:
   - **App ID (Client ID)**: This is what you need
   - Dev ID and Cert ID are not needed for Finding API
2. Copy your **App ID**

### Step 4: Configure the Tool

Set your App ID using one of these methods:

**Option A: Environment Variable (Recommended)**
```bash
export EBAY_APP_ID=YourAppId-Production-XXXXXXXX
```

Add to your `.bashrc` or `.zshrc` for persistence:
```bash
echo 'export EBAY_APP_ID=YourAppId-Production-XXXXXXXX' >> ~/.bashrc
```

**Option B: Command Line**
```bash
python main.py --app-id YourAppId-Production-XXXXXXXX -k "search terms"
```

**Option C: Config File**
Edit `config.yaml`:
```yaml
api:
  app_id: "YourAppId-Production-XXXXXXXX"
```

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

4. Set up your eBay App ID (see above)

## Usage

### Basic Usage

```bash
# Simple keyword search
python main.py -k "vintage camera"

# Set price range
python main.py -k "iphone 13" --min-price 200 --max-price 500

# Filter by condition
python main.py -k "laptop" --condition Used

# Multiple conditions
python main.py -k "graphics card" --condition New "Open box"

# Multiple pages
python main.py -k "sneakers" --pages 10
```

### Advanced Usage

```bash
# Buy It Now only, sorted by price
python main.py -k "macbook pro" --listing-type BuyItNow --sort PriceLowHigh

# Search sold listings for price research
python main.py -k "ps5" --sold --analyze

# Free shipping only from US sellers
python main.py -k "headphones" --free-shipping --location US

# Filter by minimum seller rating (95%+)
python main.py -k "camera lens" --min-seller-rating 95

# Post-retrieval price filter
python main.py -k "watches" --filter-max-price 500

# Compare current vs sold listings
python main.py -k "vintage rolex" --compare

# Custom output directory and format
python main.py -k "vinyl records" -o results -f json

# With deduplication from previous search
python main.py -k "rare coins" --dedupe output/previous_results.json

# Verbose logging
python main.py -k "antiques" -v --log-file search.log
```

### Using Configuration File

```bash
# Use custom config
python main.py -c config.yaml

# Override config with CLI args
python main.py -c config.yaml -k "different search" --pages 3
```

### API Management

```bash
# Check API usage
python main.py --usage

# Clear API cache
python main.py -k "test" --clear-cache

# Disable caching for this search
python main.py -k "test" --no-cache
```

## Configuration Options

### Command Line Options

#### API Settings
| Option | Description |
|--------|-------------|
| `--app-id` | eBay App ID (overrides EBAY_APP_ID env var) |
| `--sandbox` | Use eBay sandbox environment |
| `--no-cache` | Disable API response caching |
| `--clear-cache` | Clear cache before running |
| `--usage` | Show API usage statistics |

#### Search Parameters
| Option | Description |
|--------|-------------|
| `-k, --keywords` | Search keywords (required) |
| `--min-price` | Minimum price filter |
| `--max-price` | Maximum price filter |
| `--condition` | Item condition (New, Used, etc.) |
| `--listing-type` | All, Auction, BuyItNow, AcceptsOffers |
| `--sort` | BestMatch, EndingSoonest, NewlyListed, PriceLowHigh, PriceHighLow |
| `--pages` | Maximum pages to retrieve |
| `--sold` | Search completed/sold listings |
| `--free-shipping` | Only free shipping items |
| `--category` | eBay category ID |
| `--location` | Seller location (country code) |

#### Post-Retrieval Filters
| Option | Description |
|--------|-------------|
| `--filter-max-price` | Filter by max total price |
| `--filter-min-price` | Filter by min total price |
| `--min-seller-rating` | Filter by seller rating (e.g., 95) |

#### Output Settings
| Option | Description |
|--------|-------------|
| `-o, --output-dir` | Output directory |
| `-f, --format` | Output format (csv, json, both) |
| `--analyze` | Show analysis summary |
| `--no-analyze` | Skip analysis summary |
| `--compare` | Compare current vs sold listings |
| `--dedupe` | Path to JSON file for deduplication |

#### Logging
| Option | Description |
|--------|-------------|
| `-v, --verbose` | Enable DEBUG logging |
| `-q, --quiet` | WARNING level only |
| `--log-file` | Write logs to file |

### Configuration File (YAML)

Edit `config.yaml` to set defaults:

```yaml
api:
  app_id: null  # Or set via EBAY_APP_ID env var
  sandbox: false
  timeout: 30
  max_retries: 3
  cache_enabled: true
  cache_ttl_minutes: 30

search:
  keywords: "vintage camera"
  min_price: 50
  max_price: 500
  condition: ["Used"]
  listing_type: "All"
  sort_order: "PriceLowHigh"
  sold_items: false
  free_shipping: false
  location: "US"
  max_pages: 5
  entries_per_page: 100

filter:
  min_seller_rating: 95.0
  max_total_price: null
  min_total_price: null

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
| `total_price` | Price + shipping |
| `item_location` | Seller location |
| `seller_username` | Seller's username |
| `seller_feedback_score` | Seller feedback count |
| `seller_feedback_percent` | Seller positive feedback % |
| `num_bids` | Number of bids (auctions) |
| `time_left` | Time remaining (auctions) |
| `end_date` | Listing end time |
| `condition` | Item condition |
| `listing_type` | Auction, FixedPrice, etc. |
| `buy_it_now_price` | Buy It Now price (if available) |
| `url` | Listing URL |
| `image_url` | Primary image URL |
| `image_urls` | All image URLs |
| `is_sold` | Whether item has sold |
| `watchers` | Number of watchers |
| `scraped_at` | Timestamp of retrieval |

### JSON Format

JSON output preserves nested structures and includes calculated fields like `total_price`.

## Analysis Features

### Search Results Summary

When `--analyze` is enabled (default), the tool displays:

- Total listings found
- Price statistics (min, max, mean, median)
- Total price with shipping statistics
- Condition breakdown
- Listing type breakdown
- Free shipping percentage
- Top sellers by listing count

### Price Comparison

Use `--compare` to run both current and sold searches:

```bash
python main.py -k "vintage rolex datejust" --compare
```

Output includes:
- Current vs sold average prices
- Median prices for both
- Price difference (absolute and percentage)
- Market trend indicator (Higher/Lower/Same)

## Programmatic Usage

```python
from ebay_scraper import (
    EbayFindingAPI,
    SearchConfig,
    OutputHandler,
    DataAnalyzer,
    ListingType,
    SortOrder,
)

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

# Initialize API client
with EbayFindingAPI() as api:
    # Search current listings
    listings = api.search(config)

    # Search sold listings
    config.sold_items = True
    sold_listings = api.search(config)

# Save results
output = OutputHandler("output")
output.save_both(listings, prefix="watches")

# Filter by seller rating
filtered = output.filter_by_seller_rating(listings, min_rating=95.0)

# Analyze
analyzer = DataAnalyzer()
analysis = analyzer.analyze(listings)
analyzer.print_summary(analysis)

# Compare with sold
comparison = analyzer.compare_with_sold(listings, sold_listings)
analyzer.print_comparison(comparison)

# Check API usage
usage = api.get_api_usage()
print(f"API calls used: {usage['calls_today']}/{usage['daily_limit']}")
```

## API Limitations and Considerations

### Finding API vs Other eBay APIs

This tool uses the **Finding API**, which is best for:
- Searching large numbers of listings
- Basic listing data (title, price, seller, condition)
- Sold/completed item searches
- High-volume market research

**Limitations compared to Browse API:**
- Less detailed item specifics
- No description text
- Limited image data (gallery images only)
- No product reviews

**When to use Browse API instead:**
- Need full item descriptions
- Need detailed item specifics
- Need high-resolution images
- Building a shopping/comparison app

### Rate Limits

| Tier | Daily Limit | Notes |
|------|-------------|-------|
| **Free** | 5,000 calls/day | Sufficient for most research |
| **Basic** | 10,000 calls/day | Apply through Developer Portal |
| **Premium** | Custom | Contact eBay |

**Best practices:**
- Enable caching (default) to avoid redundant calls
- Use pagination efficiently (100 items/page max)
- Monitor usage with `--usage` flag
- The tool tracks calls and warns when approaching limits

### Caching

The tool caches API responses for 30 minutes by default:
- Reduces API calls for repeated searches
- Cache stored in `.cache/` directory
- Clear with `--clear-cache`
- Disable with `--no-cache`

### Data Accuracy

- Prices are point-in-time snapshots
- Ended listings may still appear briefly
- Seller info updates periodically
- Time-sensitive data (bids, time left) changes rapidly

## Troubleshooting

### Common Issues

**"eBay App ID is required"**
- Set `EBAY_APP_ID` environment variable
- Or use `--app-id` option
- Verify App ID is correct at developer.ebay.com

**"Invalid Application ID"**
- Check for typos in App ID
- Verify you're using Production (not Sandbox) keys
- Make sure Finding API access is enabled

**"Rate limit exceeded"**
- Wait until tomorrow (limits reset daily)
- Enable caching to reduce calls
- Consider upgrading your developer tier

**"No listings found"**
- Check spelling of keywords
- Try broader search terms
- Remove restrictive filters
- Check if category ID is valid

**Empty seller/condition data**
- Some fields may not be available for all listings
- This is normal for API responses
- JSON output will show `null` values

### Debug Mode

```bash
python main.py -k "test" -v --log-file debug.log
```

Check `debug.log` for:
- API request/response details
- Parsing information
- Cache hits/misses

## Project Structure

```
ebayscraper/
├── ebay_scraper/
│   ├── __init__.py      # Package exports
│   ├── api_client.py    # Finding API client
│   ├── config.py        # Configuration handling
│   ├── models.py        # Data models
│   ├── output.py        # CSV/JSON handlers & analysis
│   ├── parser.py        # Legacy HTML parser (unused)
│   ├── scraper.py       # Legacy web scraper (unused)
│   └── utils.py         # Utilities
├── .cache/              # API response cache
├── output/              # Default output directory
├── config.yaml          # Default configuration
├── main.py              # CLI entry point
├── requirements.txt     # Dependencies
└── README.md            # Documentation
```

## Environment Variables

| Variable | Description |
|----------|-------------|
| `EBAY_APP_ID` | Your eBay Application ID (required) |
| `EBAY_SANDBOX` | Set to "true" to use sandbox environment |

## Dependencies

- `requests` - HTTP client
- `pyyaml` - YAML configuration
- `pandas` - Data analysis (optional features)
- `beautifulsoup4` - Legacy parser (kept for compatibility)
- `lxml` - Legacy parser (kept for compatibility)

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests (if available)
5. Submit a pull request

## License

MIT License - See LICENSE file for details.

## Disclaimer

This tool is for educational and personal research purposes. Users are responsible for:
- Complying with eBay's API Terms of Service
- Staying within rate limits
- Not using data for unauthorized commercial purposes
- Following applicable data protection regulations

eBay, the eBay logo, and other eBay marks are trademarks of eBay Inc.
