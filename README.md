# Harvard Economics Event Scraper

Automatically gets upcoming economics events from Harvard and creates a weekly digest.

## How to Use

### Quick Run (Next Monday-Friday)
**Mac:** Double-click `run.command`  
**Windows/Linux:** Run `bash run.command`

### Custom Date Range
```bash
# Specific date range
uv run python harvard_scraper_selenium.py 2025-09-08 2025-09-12

# Just one day
uv run python harvard_scraper_selenium.py 2025-09-08 2025-09-08
```

## What It Does

Creates three files:
- **harvard_econ_weekly_digest.html** - Opens automatically in browser (nicely formatted)
- **harvard_econ_weekly_digest.txt** - Text version for emails  
- **harvard_econ_weekly_digest.json** - Data file

## Weekly Email Setup (untested, courtesy of AI)

Add to your calendar as a weekly reminder to run the scraper, or set up automatic email:

### Mac (using cron)
1. Open Terminal
2. Type: `crontab -e`
3. Add: `0 9 * * MON cd /path/to/this/folder && ./run.command`

### Send Email Automatically

After running, email the digest:
```
mail -s "Weekly Econ Events" your@email.com < harvard_econ_weekly_digest.txt
```
