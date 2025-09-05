#!/bin/bash
# Harvard Economics Event Scraper - Click to Run

cd "$(dirname "$0")"

echo "======================================"
echo "Harvard Economics Weekly Event Scraper"
echo "======================================"
echo ""

# Check if uv is installed
if ! command -v uv &> /dev/null; then
    echo "Installing uv (package manager)..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.local/bin:$PATH"
fi

# Install dependencies and run
echo "Setting up and running scraper..."
echo ""
uv sync --quiet
uv run python harvard_scraper_selenium.py

echo ""
echo "✅ Done! Created 3 files:"
echo "   • harvard_econ_weekly_digest.html (open in browser)"
echo "   • harvard_econ_weekly_digest.txt (for email)"
echo "   • harvard_econ_weekly_digest.json (data file)"
echo ""

# Try to open HTML file in browser
if [[ "$OSTYPE" == "darwin"* ]]; then
    open harvard_econ_weekly_digest.html 2>/dev/null
elif command -v xdg-open &> /dev/null; then
    xdg-open harvard_econ_weekly_digest.html 2>/dev/null
fi

echo "Press Enter to close..."
read