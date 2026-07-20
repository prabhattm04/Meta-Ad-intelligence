# Collector Agent — Meta Ad Intelligence Platform

A standalone Python service that navigates the **Meta Ads Library**, collects all publicly available advertisements for a given brand, downloads their media, and saves normalized metadata ready for a downstream Analyzer Agent.

> **No AI logic. No login required. Completely independent.**
> Input: brand name → Output: local folder of ads + metadata.

---

## Project Structure

```
collector_agent/
├── run.py              # CLI entry point
├── agent.py            # Main orchestrator
├── browser.py          # Playwright browser factory (anti-detection)
├── parser.py           # GraphQL response interceptor + ad normalizer
├── downloader.py       # Image + video downloader
├── writer.py           # File I/O — metadata.json, ads_index.jsonl
├── config.py           # All tunable settings
├── requirements.txt
├── .env.example
└── utils/
    ├── logger.py       # Rich-colored + file logging
    └── helpers.py      # slugify, timestamps, file naming
```

---

## Output Structure

```
data/
└── <brand_slug>/
    └── <run_timestamp>/
        ├── run_summary.json        ← Stats: total ads, images, errors, duration
        ├── ads_index.jsonl         ← All ads, one JSON record per line
        └── ads/
            └── <ad_id>/
                ├── metadata.json   ← Full normalized ad record
                ├── image_0.jpg     ← Downloaded images
                ├── image_1.jpg
                └── video_0.mp4    ← Downloaded videos (if available)
```

---

## Setup

### 1. Install Python dependencies

```bash
cd collector_agent
pip install -r requirements.txt
```

### 2. Install Playwright browser

```bash
playwright install chromium
```

### 3. (Optional) Configure environment

```bash
copy .env.example .env
# Edit .env if you need proxy settings
```

---

## Usage

### Basic — collect up to 100 ads for a brand

```bash
python run.py --brand "Nike"
```

### Visible browser window (great for debugging)

```bash
python run.py --brand "Nike" --no-headless
```

### Specific country, only active ads

```bash
python run.py --brand "Zara" --country IN --status active
```

### Collect unlimited ads

```bash
python run.py --brand "Apple" --max-ads 0
```

### Full options

```
Options:
  --brand        Brand name to search (required)
  --country      Country code: US, IN, GB, ALL (default: ALL)
  --status       ad status: all | active | inactive (default: all)
  --max-ads      Max ads to collect per run, 0=unlimited (default: 100)
  --output-dir   Where to save output (default: ./data)
  --no-headless  Show browser window for debugging
```

---

## Ad Metadata Schema

Each `metadata.json` contains:

| Field | Description |
|---|---|
| `ad_id` | Unique Meta ad archive ID |
| `page_id` | Facebook page ID of the advertiser |
| `page_name` | Advertiser name |
| `ad_creative_body` | Ad copy / body text |
| `ad_creative_title` | Headline text |
| `cta_text` | Call-to-action label (e.g. "Shop Now") |
| `cta_url` | Destination URL |
| `start_date` | Ad start date (ISO-8601 UTC) |
| `end_date` | Ad end date or null if still running |
| `is_active` | Boolean |
| `image_urls` | Original image URLs |
| `video_urls` | Original video URLs |
| `local_images` | Local filenames of downloaded images |
| `local_videos` | Local filenames of downloaded videos |
| `publisher_platforms` | ["facebook", "instagram", ...] |
| `spend_lower` / `spend_upper` | Estimated spend range |
| `impressions_lower` / `impressions_upper` | Estimated impressions |
| `collected_at` | Timestamp when this record was collected |

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| 0 ads collected | Run with `--no-headless` — check for CAPTCHA or rate limiting |
| Slow collection | Normal — delays are intentional to avoid IP blocks |
| Images not downloading | Check network; some CDN URLs expire quickly |
| `playwright install` fails | Run as Administrator or use `python -m playwright install` |

---

## Notes

- This agent performs **no AI analysis** — it only collects and saves.
- The output folder is designed to be read by a separate **Analyzer Agent**.
- All media downloads use realistic browser headers to avoid 403 errors.
- The GraphQL interception approach reads Meta's internal JSON directly — more reliable than DOM scraping.
