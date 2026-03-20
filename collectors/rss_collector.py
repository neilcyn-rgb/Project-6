"""
RSS Feed Collector for Narrative Mapping System.

This module fetches articles from RSS feeds defined in config/sources.yaml
"""

import feedparser
from datetime import datetime
from typing import List, Dict, Optional
from pathlib import Path
import yaml
import sys
import os

# Fix Windows console encoding for Unicode
if sys.platform == 'win32':
    os.environ['PYTHONUTF8'] = '1'

# Add parent directory to path for imports
sys.path.append(str(Path(__file__).parent.parent))

from config.settings import CONFIG_DIR, MAX_ARTICLES_PER_FEED
from storage.database import store_articles


def load_rss_sources() -> List[Dict]:
    """Load RSS feed sources from YAML config."""
    sources_file = CONFIG_DIR / "sources.yaml"

    with open(sources_file, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    # Filter to only active feeds
    active_feeds = [
        feed for feed in config.get('rss_feeds', [])
        if feed.get('active', True)
    ]

    return active_feeds


def parse_date(date_string: Optional[str]) -> Optional[str]:
    """Parse various date formats to ISO format."""
    if not date_string:
        return None

    try:
        # feedparser provides a parsed time tuple
        from email.utils import parsedate_to_datetime
        dt = parsedate_to_datetime(date_string)
        return dt.isoformat()
    except:
        # Return as-is if we can't parse
        return date_string


def fetch_feed(feed_config: Dict) -> List[Dict]:
    """
    Fetch and parse a single RSS feed.

    Args:
        feed_config: Dictionary with 'url', 'name', and other metadata

    Returns:
        List of article dictionaries
    """
    url = feed_config['url']
    source_name = feed_config['name']

    print(f"  Fetching: {source_name}...")

    try:
        feed = feedparser.parse(url)

        if feed.bozo and not feed.entries:
            print(f"  Warning: Error parsing {source_name}: {feed.bozo_exception}")
            return []

        articles = []
        for entry in feed.entries[:MAX_ARTICLES_PER_FEED]:
            # Extract content - RSS feeds vary in structure
            content = ""
            if hasattr(entry, 'content') and entry.content:
                content = entry.content[0].get('value', '')
            elif hasattr(entry, 'summary'):
                content = entry.summary
            elif hasattr(entry, 'description'):
                content = entry.description

            # Clean HTML tags (basic cleaning)
            import re
            content_clean = re.sub(r'<[^>]+>', ' ', content)
            content_clean = re.sub(r'\s+', ' ', content_clean).strip()

            article = {
                'source_name': source_name,
                'source_type': 'rss',
                'url': entry.get('link'),
                'title': entry.get('title', '').strip(),
                'content': content_clean,
                'author': entry.get('author'),
                'published_date': parse_date(entry.get('published')),
                'source_metadata': {
                    'category': feed_config.get('category'),
                    'reliability': feed_config.get('reliability'),
                    'lean': feed_config.get('lean')
                }
            }
            articles.append(article)

        print(f"  Found {len(articles)} articles from {source_name}")
        return articles

    except Exception as e:
        print(f"  Error fetching {source_name}: {e}")
        return []


def collect_all_feeds() -> Dict:
    """
    Collect articles from all configured RSS feeds.

    Returns:
        Statistics about the collection run
    """
    print("\n" + "="*50)
    print("Starting RSS Collection Run")
    print(f"Time: {datetime.now().isoformat()}")
    print("="*50 + "\n")

    sources = load_rss_sources()
    print(f"Found {len(sources)} active RSS sources\n")

    all_articles = []

    for feed_config in sources:
        articles = fetch_feed(feed_config)
        all_articles.extend(articles)

    print(f"\nTotal articles fetched: {len(all_articles)}")

    # Store in database
    if all_articles:
        stats = store_articles(all_articles)
        print(f"Stored: {stats['stored']} new, {stats['duplicates']} duplicates")
        return stats
    else:
        return {"stored": 0, "duplicates": 0, "total": 0}


def collect_single_feed(feed_name: str) -> Dict:
    """Collect from a single named feed (for testing)."""
    sources = load_rss_sources()

    for feed_config in sources:
        if feed_config['name'].lower() == feed_name.lower():
            articles = fetch_feed(feed_config)
            if articles:
                return store_articles(articles)

    print(f"Feed not found: {feed_name}")
    return {"stored": 0, "duplicates": 0, "total": 0}


if __name__ == "__main__":
    # Run collection when script is executed directly
    from storage.database import init_database

    # Make sure database exists
    init_database()

    # Collect from all feeds
    results = collect_all_feeds()

    print("\n" + "="*50)
    print("Collection Complete!")
    print(f"Results: {results}")
    print("="*50)
