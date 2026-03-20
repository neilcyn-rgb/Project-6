"""
Reddit Collector for Narrative Mapping System.

Reddit is accessible via their API for moderate-volume research.
This collector monitors specified subreddits for relevant content.

Note: Reddit rate-limits unauthenticated requests. For higher volume,
you'll need to register an app at https://www.reddit.com/prefs/apps
"""

import httpx
from datetime import datetime
from typing import List, Dict, Optional
from pathlib import Path
import sys
import time

sys.path.append(str(Path(__file__).parent.parent))

from storage.database import store_articles

# User agent is required by Reddit API
USER_AGENT = "NarrativeMapper/1.0 (Research Project)"

# Subreddits relevant to UK/European security and politics
# Customize this list based on your needs
DEFAULT_SUBREDDITS = [
    # UK-focused
    "ukpolitics",
    "unitedkingdom",
    "UKNews",

    # European
    "europe",
    "EuropeanFederalists",

    # Security/Defense
    "CredibleDefense",
    "geopolitics",
    "UkrainianConflict",

    # News
    "worldnews",
    "news",

    # Specific topics (add based on narrative focus)
    "energy",
    "cybersecurity",
]


def fetch_subreddit(
    subreddit: str,
    sort: str = "new",
    limit: int = 25,
    time_filter: str = "day"
) -> List[Dict]:
    """
    Fetch posts from a subreddit.

    Args:
        subreddit: Name of subreddit (without r/)
        sort: 'new', 'hot', 'top', 'rising'
        limit: Number of posts to fetch (max 100)
        time_filter: For 'top' sort - 'hour', 'day', 'week', 'month', 'year', 'all'
    """
    print(f"  Fetching r/{subreddit}...")

    url = f"https://www.reddit.com/r/{subreddit}/{sort}.json"
    params = {
        "limit": min(limit, 100),
        "t": time_filter
    }

    headers = {
        "User-Agent": USER_AGENT
    }

    try:
        response = httpx.get(url, params=params, headers=headers, timeout=30)
        response.raise_for_status()

        data = response.json()
        posts = data.get("data", {}).get("children", [])

        articles = []
        for post in posts:
            post_data = post.get("data", {})

            # Skip if it's just a link with no text content
            selftext = post_data.get("selftext", "")
            title = post_data.get("title", "")

            # Combine title and selftext for content
            content = f"{title}\n\n{selftext}".strip()

            article = {
                "source_name": f"reddit/r/{subreddit}",
                "source_type": "reddit",
                "url": f"https://reddit.com{post_data.get('permalink', '')}",
                "title": title,
                "content": content,
                "author": post_data.get("author"),
                "published_date": datetime.fromtimestamp(
                    post_data.get("created_utc", 0)
                ).isoformat(),
                "source_metadata": {
                    "subreddit": subreddit,
                    "score": post_data.get("score", 0),
                    "num_comments": post_data.get("num_comments", 0),
                    "upvote_ratio": post_data.get("upvote_ratio", 0),
                    "is_self": post_data.get("is_self", False),
                    "link_flair": post_data.get("link_flair_text"),
                }
            }
            articles.append(article)

        print(f"  Found {len(articles)} posts from r/{subreddit}")
        return articles

    except httpx.HTTPError as e:
        print(f"  Error fetching r/{subreddit}: {e}")
        return []
    except Exception as e:
        print(f"  Unexpected error with r/{subreddit}: {e}")
        return []


def search_reddit(
    query: str,
    subreddit: Optional[str] = None,
    limit: int = 25
) -> List[Dict]:
    """
    Search Reddit for specific keywords.

    Args:
        query: Search terms
        subreddit: Limit to specific subreddit (optional)
        limit: Number of results
    """
    print(f"  Searching Reddit for: {query}")

    if subreddit:
        url = f"https://www.reddit.com/r/{subreddit}/search.json"
    else:
        url = "https://www.reddit.com/search.json"

    params = {
        "q": query,
        "limit": min(limit, 100),
        "sort": "new",
        "restrict_sr": bool(subreddit)
    }

    headers = {"User-Agent": USER_AGENT}

    try:
        response = httpx.get(url, params=params, headers=headers, timeout=30)
        response.raise_for_status()

        data = response.json()
        posts = data.get("data", {}).get("children", [])

        articles = []
        for post in posts:
            post_data = post.get("data", {})

            article = {
                "source_name": f"reddit/search/{query[:30]}",
                "source_type": "reddit",
                "url": f"https://reddit.com{post_data.get('permalink', '')}",
                "title": post_data.get("title", ""),
                "content": f"{post_data.get('title', '')}\n\n{post_data.get('selftext', '')}".strip(),
                "author": post_data.get("author"),
                "published_date": datetime.fromtimestamp(
                    post_data.get("created_utc", 0)
                ).isoformat(),
                "source_metadata": {
                    "subreddit": post_data.get("subreddit"),
                    "score": post_data.get("score", 0),
                    "search_query": query,
                }
            }
            articles.append(article)

        print(f"  Found {len(articles)} results for '{query}'")
        return articles

    except Exception as e:
        print(f"  Error searching Reddit: {e}")
        return []


def collect_from_subreddits(
    subreddits: Optional[List[str]] = None,
    limit_per_sub: int = 25
) -> Dict:
    """
    Collect from multiple subreddits.

    Args:
        subreddits: List of subreddit names (uses defaults if None)
        limit_per_sub: Posts per subreddit
    """
    print("\n" + "="*50)
    print("Starting Reddit Collection Run")
    print(f"Time: {datetime.now().isoformat()}")
    print("="*50 + "\n")

    subs = subreddits or DEFAULT_SUBREDDITS
    print(f"Collecting from {len(subs)} subreddits\n")

    all_articles = []

    for subreddit in subs:
        articles = fetch_subreddit(subreddit, limit=limit_per_sub)
        all_articles.extend(articles)

        # Rate limiting - be nice to Reddit's servers
        time.sleep(1)

    print(f"\nTotal posts fetched: {len(all_articles)}")

    if all_articles:
        stats = store_articles(all_articles)
        print(f"Stored: {stats['stored']} new, {stats['duplicates']} duplicates")
        return stats

    return {"stored": 0, "duplicates": 0, "total": 0}


def collect_keyword_searches(keywords: List[str], limit: int = 25) -> Dict:
    """Search Reddit for specific keywords related to narratives."""
    print("\n" + "="*50)
    print("Starting Reddit Keyword Search")
    print(f"Keywords: {keywords}")
    print("="*50 + "\n")

    all_articles = []

    for keyword in keywords:
        articles = search_reddit(keyword, limit=limit)
        all_articles.extend(articles)
        time.sleep(2)  # Be respectful of rate limits

    if all_articles:
        stats = store_articles(all_articles)
        return stats

    return {"stored": 0, "duplicates": 0, "total": 0}


if __name__ == "__main__":
    from storage.database import init_database

    init_database()

    # Example: Collect from default subreddits
    results = collect_from_subreddits(limit_per_sub=10)
    print(f"\nCollection results: {results}")

    # Example: Search for specific narratives
    # narrative_keywords = ["undersea cable", "drone sighting UK", "shadow fleet"]
    # search_results = collect_keyword_searches(narrative_keywords)
    # print(f"Search results: {search_results}")
