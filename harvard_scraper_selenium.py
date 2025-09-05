#!/usr/bin/env python3
"""
Harvard Economics Calendar Scraper using Selenium
"""

import time
import re
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import sys
from dataclasses import dataclass
import json

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException, TimeoutException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service


@dataclass
class Event:
    """Represents a calendar event."""
    title: str
    date: str
    time: str
    location: str
    format: str  # In Person/Hybrid/Online
    description: str
    url: str = ""
    
    def to_text(self) -> str:
        """Format event for text output."""
        lines = []
        lines.append(f"\n{'='*60}")
        lines.append(f"📅 {self.title}")
        lines.append(f"{'='*60}")
        lines.append(f"Date:        {self.date}")
        lines.append(f"Time:        {self.time}")
        lines.append(f"Location:    {self.location}")
        lines.append(f"Format:      {self.format}")
        if self.description:
            # Clean up description - no truncation
            desc = self.description.replace('\n', ' ').strip()
            lines.append(f"Details:     {desc}")
        if self.url:
            lines.append(f"Link:        {self.url}")
        return "\n".join(lines)


class HarvardEconScraper:
    """Selenium-based scraper for Harvard Economics calendar."""
    
    BASE_URL = "https://www.economics.harvard.edu/calendar"
    
    def __init__(self, start_date: Optional[datetime] = None, end_date: Optional[datetime] = None, headless: bool = True):
        """Initialize scraper with Selenium.
        
        Args:
            start_date: Start date for events (defaults to next Monday)
            end_date: End date for events (defaults to next Friday)
            headless: Run browser in headless mode
        """
        # Default to next Monday-Friday if not specified
        if start_date is None:
            today = datetime.now()
            # Find next Monday (0 = Monday in weekday())
            days_ahead = (7 - today.weekday()) % 7
            if days_ahead == 0:  # Today is Monday, use next Monday
                days_ahead = 7
            self.start_date = today + timedelta(days=days_ahead)
            self.start_date = self.start_date.replace(hour=0, minute=0, second=0, microsecond=0)
        else:
            self.start_date = start_date
            
        if end_date is None:
            # Default to Friday of the same week as start_date
            self.end_date = self.start_date + timedelta(days=4)
        else:
            self.end_date = end_date
            
        self.events: List[Event] = []
        self.headless = headless
        
    def setup_driver(self):
        """Set up Chrome driver with anti-detection measures."""
        options = Options()
        
        # Anti-detection settings
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        
        # Set user agent to common Chrome on Mac
        user_agent = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        options.add_argument(f'user-agent={user_agent}')
        
        # Additional headers
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-gpu')
        options.add_argument('--window-size=1920,1080')
        
        if self.headless:
            options.add_argument('--headless=new')  # Use new headless mode
        
        # Initialize driver
        driver = webdriver.Chrome(options=options)
        
        # Execute script to mask automation
        driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        
        return driver
    
    def scrape_events(self):
        """Scrape events from all calendar pages."""
        driver = self.setup_driver()
        
        try:
            current_page = 0
            max_pages = 10  # Safety limit
            
            while current_page < max_pages:
                # Construct URL for current page
                if current_page == 0:
                    url = self.BASE_URL
                else:
                    url = f"{self.BASE_URL}?page={current_page}"
                
                print(f"Loading page {current_page + 1}: {url}...")
                driver.get(url)
                
                # Wait for page to load
                wait = WebDriverWait(driver, 20)
                wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
                
                # Additional wait for dynamic content
                time.sleep(2)
                
                # Get page text
                page_text = driver.find_element(By.TAG_NAME, "body").text
                
                # Check if we got blocked
                if "Access Denied" in page_text:
                    print("⚠️  Access Denied")
                    break
                
                # Parse events from this page
                page_events_count = len(self.events)
                self.parse_events_from_text(page_text)
                new_events = len(self.events) - page_events_count
                
                if new_events == 0 and current_page > 2:
                    print(f"  No more events found after page {current_page}. Stopping.")
                    break
                elif new_events == 0:
                    print(f"  No events on page {current_page + 1}, checking next page...")
                else:
                    print(f"  Found {new_events} events on this page")
                
                # Try to get event URLs
                try:
                    links = driver.find_elements(By.CSS_SELECTOR, 'a[href*="/event/"]')
                    event_urls = {}
                    for link in links:
                        try:
                            href = link.get_attribute('href')
                            text = link.text.strip()
                            if text and href:
                                event_urls[text] = href
                        except:
                            pass
                    
                    # Match URLs to events
                    for event in self.events:
                        if not event.url and event.title in event_urls:
                            event.url = event_urls[event.title]
                except:
                    pass
                
                # Always try the next page up to page 5
                if current_page < 5:
                    current_page += 1
                else:
                    # After page 5, check if there's actually a next page
                    try:
                        # Look for pagination links
                        next_link = driver.find_element(By.CSS_SELECTOR, 'a[rel="next"], .pager-next a, a[title*="next"]')
                        if next_link and next_link.is_enabled():
                            current_page += 1
                        else:
                            print("No more pages available")
                            break
                    except:
                        # Try checking for page number links
                        try:
                            page_links = driver.find_elements(By.CSS_SELECTOR, '.pager a, .pagination a')
                            has_next = False
                            for link in page_links:
                                link_text = link.text.strip()
                                if link_text.isdigit() and int(link_text) == current_page + 2:
                                    has_next = True
                                    break
                            
                            if has_next:
                                current_page += 1
                            else:
                                print("Reached last page")
                                break
                        except:
                            print("No more pages found")
                            break
            
            print(f"\n✅ Scraped {current_page + 1} page(s)")
            print(f"Total events found: {len(self.events)}")
            
            # Remove duplicates based on title and date
            unique_events = []
            seen = set()
            for event in self.events:
                key = (event.title, event.date, event.time)
                if key not in seen:
                    seen.add(key)
                    unique_events.append(event)
            self.events = unique_events
            print(f"Unique events: {len(self.events)}")
            
        finally:
            driver.quit()
    
    def parse_events_from_text(self, text: str):
        """Parse events from the page text content."""
        lines = text.split('\n')
        
        # Find where events start (after "grid_view" or similar markers)
        start_idx = 0
        for i, line in enumerate(lines):
            if 'grid_view' in line or '190 results' in line:
                start_idx = i + 1
                break
        
        # Parse events using the "event" marker pattern
        i = start_idx
        while i < len(lines):
            # Look for "event" marker
            if i < len(lines) and lines[i].strip() == 'event':
                # Work backwards to get event details
                event_data = self.extract_event_before_marker(lines, i)
                if event_data:
                    self.events.append(Event(**event_data))
            i += 1
        
        print(f"Parsed {len(self.events)} events")
    
    def extract_event_before_marker(self, lines: List[str], marker_idx: int) -> Optional[Dict]:
        """Extract event details before an 'event' marker."""
        # Typical structure (working backwards from marker):
        # -6 or -7: Event title
        # -5: Date
        # -4: Time
        # -3: Location
        # -2: Format (In Person/Hybrid/Online)
        # -1: Description/Speaker
        # marker_idx: "event"
        
        if marker_idx < 6:
            return None
        
        try:
            # Get the lines before the marker
            prev_lines = []
            for i in range(max(0, marker_idx - 10), marker_idx):
                if lines[i].strip():
                    prev_lines.append(lines[i].strip())
            
            if len(prev_lines) < 4:
                return None
            
            event_data = {}
            
            # The last line before "event" is usually description
            description_idx = -1
            if prev_lines[description_idx]:
                desc = prev_lines[description_idx]
                # Clean up "Directions to" text
                desc = re.sub(r'Directions to .*$', '', desc).strip()
                event_data['description'] = desc
            
            # Format (In Person/Hybrid/Online)
            format_idx = -2
            if format_idx >= -len(prev_lines):
                format_line = prev_lines[format_idx]
                if format_line in ['In Person', 'Hybrid', 'Online', 'Virtual']:
                    event_data['format'] = format_line
                else:
                    event_data['format'] = 'In Person'
                    # Shift indices if format is missing
                    description_idx = -1
                    format_idx = None
            
            # Location
            location_idx = -3 if format_idx else -2
            if location_idx >= -len(prev_lines):
                location = prev_lines[location_idx]
                # Check if this looks like a location
                if any(x in location for x in ['Room', 'Hall', 'Building', 'HBS', 'HKS', 'HLS', 'CGIS', 'Zoom', '|']):
                    event_data['location'] = location
                else:
                    event_data['location'] = ''
            
            # Time
            time_idx = -4 if format_idx else -3
            if time_idx >= -len(prev_lines):
                time_line = prev_lines[time_idx]
                # Check if this looks like a time
                if re.search(r'\d{1,2}:\d{2}(AM|PM|am|pm)', time_line):
                    event_data['time'] = time_line
                else:
                    event_data['time'] = ''
            
            # Date
            date_idx = -5 if format_idx else -4
            if date_idx >= -len(prev_lines):
                date_line = prev_lines[date_idx]
                # Check if this looks like a date
                if re.search(r'(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)', date_line):
                    event_data['date'] = date_line
                else:
                    event_data['date'] = ''
            
            # Title (everything before the date)
            title_idx = date_idx - 1 if date_idx >= -len(prev_lines) else -len(prev_lines)
            if title_idx >= -len(prev_lines):
                event_data['title'] = prev_lines[title_idx]
            else:
                # If we can't find title in expected position, skip this event
                return None
            
            # Validate we have at least title and date
            if not event_data.get('title'):
                return None
            
            # Fill in missing fields
            for field in ['date', 'time', 'location', 'format', 'description']:
                if field not in event_data:
                    event_data[field] = ''
            
            return event_data
            
        except Exception as e:
            print(f"Error extracting event: {e}")
            return None
    
    def filter_upcoming_events(self) -> List[Event]:
        """Filter events for the specified date range."""
        filtered = []
        for event in self.events:
            if not event.date:
                continue
            
            try:
                # Parse date like "Sep. 4, 2025"
                date_str = event.date.replace('.', '')
                event_date = datetime.strptime(date_str, '%b %d, %Y')
                
                if self.start_date.date() <= event_date.date() <= self.end_date.date():
                    filtered.append(event)
            except Exception:
                # Skip if we can't parse date
                pass
        
        return filtered
    
    def create_digest(self) -> str:
        """Create a formatted text digest grouped by day."""
        upcoming = self.filter_upcoming_events()
        
        # Remove duplicates
        seen = set()
        unique = []
        for event in upcoming:
            key = (event.title, event.date, event.time)
            if key not in seen:
                seen.add(key)
                unique.append(event)
        
        # Sort by date and time
        unique.sort(key=lambda e: (e.date, e.time) if e.date else ('', ''))
        
        # Group by date
        events_by_date = {}
        for event in unique:
            date = event.date if event.date else "Date TBD"
            if date not in events_by_date:
                events_by_date[date] = []
            events_by_date[date].append(event)
        
        # Sort dates chronologically
        sorted_dates = []
        date_objects = {}
        for date_str in events_by_date.keys():
            if date_str == "Date TBD":
                continue
            try:
                # Parse date for sorting
                clean_date = date_str.replace('.', '')
                date_obj = datetime.strptime(clean_date, '%b %d, %Y')
                date_objects[date_str] = date_obj
                sorted_dates.append(date_str)
            except:
                pass
        
        # Sort by actual date
        sorted_dates.sort(key=lambda d: date_objects.get(d, datetime.max))
        
        # Add Date TBD at the end if it exists
        if "Date TBD" in events_by_date:
            sorted_dates.append("Date TBD")
        
        # Create digest
        lines = []
        lines.append("\n" + "="*70)
        lines.append("HARVARD ECONOMICS DEPARTMENT - WEEKLY EVENTS DIGEST")
        lines.append("="*70)
        lines.append(f"Generated: {datetime.now().strftime('%B %d, %Y at %I:%M %p')}")
        lines.append(f"Period: {self.start_date.strftime('%b %d')} - {self.end_date.strftime('%b %d, %Y')}")
        lines.append(f"Total Events: {len(unique)}")
        lines.append("="*70)
        
        if not unique:
            lines.append("\nNo upcoming events found for this period.")
        else:
            for date in sorted_dates:
                events = events_by_date[date]
                # Add day of week
                day_of_week = ""
                try:
                    date_str = date.replace('.', '')
                    date_obj = datetime.strptime(date_str, '%b %d, %Y')
                    day_of_week = date_obj.strftime('%A')
                    lines.append(f"\n📅 {day_of_week}, {date}")
                except:
                    lines.append(f"\n📅 {date}")
                lines.append("-" * 60)
                for event in events:
                    lines.append(f"\n• {event.time} - {event.title}")
                    if event.location:
                        lines.append(f"  Location: {event.location}")
                    if event.format:
                        lines.append(f"  Format: {event.format}")
                    if event.description:
                        # Clean up Directions text in output
                        desc = re.sub(r'Directions to .*$', '', event.description).strip()
                        if desc:
                            lines.append(f"  {desc}")
                    if event.url:
                        lines.append(f"  Link: {event.url}")
        
        lines.append("\n" + "="*70)
        lines.append("Source: " + self.BASE_URL)
        lines.append("="*70)
        
        return "\n".join(lines)
    
    def create_html_digest(self) -> str:
        """Create an HTML digest grouped by day."""
        upcoming = self.filter_upcoming_events()
        
        # Remove duplicates
        seen = set()
        unique = []
        for event in upcoming:
            key = (event.title, event.date, event.time)
            if key not in seen:
                seen.add(key)
                unique.append(event)
        
        # Sort by date and time
        unique.sort(key=lambda e: (e.date, e.time) if e.date else ('', ''))
        
        # Group by date
        events_by_date = {}
        for event in unique:
            date = event.date if event.date else "Date TBD"
            if date not in events_by_date:
                events_by_date[date] = []
            events_by_date[date].append(event)
        
        # Sort dates chronologically
        sorted_dates = []
        date_objects = {}
        for date_str in events_by_date.keys():
            if date_str == "Date TBD":
                continue
            try:
                # Parse date for sorting
                clean_date = date_str.replace('.', '')
                date_obj = datetime.strptime(clean_date, '%b %d, %Y')
                date_objects[date_str] = date_obj
                sorted_dates.append(date_str)
            except:
                pass
        
        # Sort by actual date
        sorted_dates.sort(key=lambda d: date_objects.get(d, datetime.max))
        
        # Add Date TBD at the end if it exists
        if "Date TBD" in events_by_date:
            sorted_dates.append("Date TBD")
        
        html = '''<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Harvard Economics Weekly Events</title>
    <style>
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            line-height: 1.6;
            color: #333;
            max-width: 800px;
            margin: 0 auto;
            padding: 20px;
            background: #f5f5f5;
        }
        .header {
            background: #A51C30;
            color: white;
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 30px;
            text-align: center;
        }
        .header h1 {
            margin: 0;
            font-size: 28px;
        }
        .meta {
            margin-top: 10px;
            opacity: 0.9;
            font-size: 14px;
        }
        .day-section {
            background: white;
            border-radius: 10px;
            padding: 20px;
            margin-bottom: 20px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }
        .day-header {
            font-size: 20px;
            font-weight: bold;
            color: #A51C30;
            margin-bottom: 15px;
            padding-bottom: 10px;
            border-bottom: 2px solid #f0f0f0;
        }
        .event {
            padding: 15px;
            margin-bottom: 15px;
            background: #fafafa;
            border-left: 4px solid #A51C30;
            border-radius: 5px;
        }
        .event:last-child {
            margin-bottom: 0;
        }
        .event-title {
            font-weight: bold;
            color: #2c3e50;
            margin-bottom: 5px;
        }
        .event-time {
            color: #A51C30;
            font-weight: 600;
            margin-bottom: 8px;
        }
        .event-details {
            font-size: 14px;
            color: #666;
            margin-top: 8px;
        }
        .event-details div {
            margin: 3px 0;
        }
        .location {
            color: #4a90e2;
        }
        .format {
            display: inline-block;
            padding: 2px 8px;
            background: #e8f4f8;
            border-radius: 3px;
            font-size: 12px;
            color: #2980b9;
            margin-left: 10px;
        }
        .description {
            font-style: italic;
            color: #555;
            margin-top: 5px;
        }
        a {
            color: #A51C30;
            text-decoration: none;
        }
        a:hover {
            text-decoration: underline;
        }
        .footer {
            text-align: center;
            color: #888;
            font-size: 12px;
            margin-top: 30px;
        }
        .no-events {
            text-align: center;
            padding: 40px;
            background: white;
            border-radius: 10px;
            color: #888;
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>Harvard Economics Weekly Events</h1>
        <div class="meta">
            Generated: ''' + datetime.now().strftime('%B %d, %Y at %I:%M %p') + '''<br>
            Period: ''' + self.start_date.strftime('%b %d') + ' - ' + self.end_date.strftime('%b %d, %Y') + ''' | Total Events: ''' + str(len(unique)) + '''
        </div>
    </div>
'''
        
        if not unique:
            html += '    <div class="no-events">No upcoming events found for this period.</div>\n'
        else:
            for date in sorted_dates:
                events = events_by_date[date]
                # Add day of week
                day_of_week = ""
                try:
                    date_str = date.replace('.', '')
                    date_obj = datetime.strptime(date_str, '%b %d, %Y')
                    day_of_week = date_obj.strftime('%A')
                    date_display = f"{day_of_week}, {date}"
                except:
                    date_display = date
                    
                html += f'''    <div class="day-section">
        <div class="day-header">📅 {date_display}</div>
'''
                for event in events:
                    html += f'''        <div class="event">
            <div class="event-time">{event.time}</div>
            <div class="event-title">
'''
                    if event.url:
                        html += f'                <a href="{event.url}" target="_blank">{event.title}</a>'
                    else:
                        html += f'                {event.title}'
                    
                    if event.format:
                        html += f'<span class="format">{event.format}</span>'
                    
                    html += f'''\n            </div>
            <div class="event-details">
'''
                    if event.location:
                        html += f'                <div class="location">📍 {event.location}</div>\n'
                    if event.description:
                        # Clean up Directions text in HTML
                        desc = re.sub(r'Directions to .*$', '', event.description).strip()
                        if desc:
                            html += f'                <div class="description">{desc}</div>\n'
                    html += '''            </div>
        </div>
'''
                html += '    </div>\n'
        
        html += f'''    <div class="footer">
        Source: <a href="{self.BASE_URL}" target="_blank">{self.BASE_URL}</a>
    </div>
</body>
</html>'''
        
        return html
    
    def save_results(self):
        """Save results to files."""
        # Text digest
        digest = self.create_digest()
        with open("harvard_econ_weekly_digest.txt", "w") as f:
            f.write(digest)
        print("✓ Text digest saved: harvard_econ_weekly_digest.txt")
        
        # HTML digest
        html_digest = self.create_html_digest()
        with open("harvard_econ_weekly_digest.html", "w") as f:
            f.write(html_digest)
        print("✓ HTML digest saved: harvard_econ_weekly_digest.html")
        
        # JSON
        upcoming = self.filter_upcoming_events()
        seen = set()
        unique = []
        for event in upcoming:
            key = (event.title, event.date, event.time)
            if key not in seen:
                seen.add(key)
                unique.append({
                    'title': event.title,
                    'date': event.date,
                    'time': event.time,
                    'location': event.location,
                    'format': event.format,
                    'description': event.description,
                    'url': event.url
                })
        
        with open("harvard_econ_weekly_digest.json", "w") as f:
            json.dump(unique, f, indent=2)
        print("✓ JSON data saved: harvard_econ_weekly_digest.json")


def main():
    """Main function."""
    print("Harvard Economics Calendar Scraper (Selenium)")
    print("="*60)
    
    # Parse command line arguments for dates if provided
    start_date = None
    end_date = None
    
    if len(sys.argv) > 1:
        try:
            start_date = datetime.strptime(sys.argv[1], '%Y-%m-%d')
            if len(sys.argv) > 2:
                end_date = datetime.strptime(sys.argv[2], '%Y-%m-%d')
        except ValueError:
            print("Usage: python harvard_scraper_selenium.py [start_date] [end_date]")
            print("Date format: YYYY-MM-DD")
            print("If no dates provided, defaults to next Monday-Friday")
            return
    
    scraper = HarvardEconScraper(start_date=start_date, end_date=end_date, headless=True)
    scraper.scrape_events()
    
    filtered = scraper.filter_upcoming_events()
    print(f"\nEvents in date range: {len(filtered)} (out of {len(scraper.events)} total)")
    print(f"Date range: {scraper.start_date.strftime('%b %d')} - {scraper.end_date.strftime('%b %d, %Y')}")
    
    scraper.save_results()
    
    # Print digest
    print("\n" + scraper.create_digest())


if __name__ == "__main__":
    main()