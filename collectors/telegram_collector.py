"""
Telegram Collector for Narrative Mapping System.

Telegram is a key platform for tracking narratives, especially those that
originate in Eastern European information environments before spreading
to mainstream Western media.

SETUP REQUIRED:
1. Get API credentials at https://my.telegram.org/apps
2. Add to your .env file:
   TELEGRAM_API_ID=your_api_id
   TELEGRAM_API_HASH=your_api_hash
3. First run will prompt for phone number verification (one-time)

This collector can monitor:
- Public channels (no need to join)
- Groups you're a member of
- Search for keywords across public content
"""

import os
import asyncio
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from pathlib import Path
import sys
import json

sys.path.append(str(Path(__file__).parent.parent))

from config.settings import DATA_DIR, CONFIG_DIR
from storage.database import store_articles

# Telegram credentials from environment
TELEGRAM_API_ID = os.getenv("TELEGRAM_API_ID")
TELEGRAM_API_HASH = os.getenv("TELEGRAM_API_HASH")
TELEGRAM_SESSION_PATH = DATA_DIR / "telegram_session"


def check_credentials():
    """Verify Telegram credentials are configured."""
    if not TELEGRAM_API_ID or not TELEGRAM_API_HASH:
        print("""
ERROR: Telegram credentials not configured.

To use the Telegram collector:
1. Go to https://my.telegram.org/apps
2. Log in with your phone number
3. Create a new application (any name/description)
4. Copy the api_id and api_hash
5. Add to your .env file:
   TELEGRAM_API_ID=your_api_id
   TELEGRAM_API_HASH=your_api_hash

Note: This uses YOUR Telegram account to access public channels.
      The session is stored locally and credentials never leave your machine.
""")
        return False
    return True


async def get_client():
    """Initialize and return Telegram client."""
    from telethon import TelegramClient

    if not check_credentials():
        return None

    client = TelegramClient(
        str(TELEGRAM_SESSION_PATH),
        int(TELEGRAM_API_ID),
        TELEGRAM_API_HASH
    )

    await client.start()
    return client


async def fetch_channel_messages(
    client,
    channel: str,
    limit: int = 50,
    hours_back: int = 24
) -> List[Dict]:
    """
    Fetch recent messages from a Telegram channel.

    Args:
        client: Telethon client
        channel: Channel username (without @) or channel ID
        limit: Maximum messages to fetch
        hours_back: Only get messages from last N hours
    """
    from telethon.tl.functions.messages import GetHistoryRequest
    from telethon.errors import ChannelPrivateError, UsernameNotOccupiedError

    print(f"  Fetching: @{channel}...")

    try:
        # Get the channel entity
        entity = await client.get_entity(channel)

        # Calculate time cutoff
        cutoff_time = datetime.utcnow() - timedelta(hours=hours_back)

        # Fetch messages
        messages = await client.get_messages(
            entity,
            limit=limit
        )

        articles = []
        for msg in messages:
            # Skip if older than cutoff
            if msg.date.replace(tzinfo=None) < cutoff_time:
                continue

            # Skip empty messages
            if not msg.text:
                continue

            article = {
                "source_name": f"telegram/@{channel}",
                "source_type": "telegram",
                "url": f"https://t.me/{channel}/{msg.id}",
                "title": msg.text[:100] + "..." if len(msg.text) > 100 else msg.text,
                "content": msg.text,
                "author": channel,
                "published_date": msg.date.isoformat(),
                "source_metadata": {
                    "channel": channel,
                    "message_id": msg.id,
                    "views": getattr(msg, 'views', None),
                    "forwards": getattr(msg, 'forwards', None),
                    "has_media": msg.media is not None,
                    "reply_to": msg.reply_to_msg_id if msg.reply_to else None,
                }
            }
            articles.append(article)

        print(f"  Found {len(articles)} messages from @{channel}")
        return articles

    except ChannelPrivateError:
        print(f"  Error: @{channel} is private or you're banned")
        return []
    except UsernameNotOccupiedError:
        print(f"  Error: @{channel} does not exist")
        return []
    except Exception as e:
        print(f"  Error fetching @{channel}: {e}")
        return []


async def search_telegram(
    client,
    query: str,
    limit: int = 50
) -> List[Dict]:
    """
    Search public Telegram content for keywords.

    Note: Telegram's search is limited compared to other platforms.
    Best used for finding channels, not comprehensive content search.
    """
    from telethon.tl.functions.contacts import SearchRequest

    print(f"  Searching Telegram for: {query}...")

    try:
        result = await client(SearchRequest(
            q=query,
            limit=limit
        ))

        # This returns users/channels matching the query, not messages
        # Useful for discovering new channels to monitor
        channels_found = []
        for chat in result.chats:
            channels_found.append({
                "username": getattr(chat, 'username', None),
                "title": getattr(chat, 'title', None),
                "participants_count": getattr(chat, 'participants_count', None),
            })

        print(f"  Found {len(channels_found)} channels matching '{query}'")
        return channels_found

    except Exception as e:
        print(f"  Error searching: {e}")
        return []


def load_telegram_channels() -> List[Dict]:
    """Load Telegram channels from config."""
    import yaml

    sources_file = CONFIG_DIR / "sources.yaml"

    with open(sources_file, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    channels = config.get('telegram_channels', [])

    # Filter commented/inactive channels
    active_channels = [
        ch for ch in channels
        if isinstance(ch, dict) and ch.get('username')
    ]

    return active_channels


async def collect_from_channels(
    channels: Optional[List[str]] = None,
    limit_per_channel: int = 50,
    hours_back: int = 24
) -> Dict:
    """
    Collect messages from multiple Telegram channels.

    Args:
        channels: List of channel usernames (uses config if None)
        limit_per_channel: Messages per channel
        hours_back: How far back to look
    """
    print("\n" + "="*50)
    print("Starting Telegram Collection Run")
    print(f"Time: {datetime.now().isoformat()}")
    print("="*50 + "\n")

    client = await get_client()
    if not client:
        return {"error": "Failed to initialize Telegram client"}

    try:
        # Load channels from config if not specified
        if channels is None:
            channel_configs = load_telegram_channels()
            channels = [ch['username'] for ch in channel_configs]

        if not channels:
            print("No Telegram channels configured.")
            print("Add channels to config/sources.yaml under 'telegram_channels'")
            return {"stored": 0, "duplicates": 0, "total": 0}

        print(f"Collecting from {len(channels)} channels\n")

        all_articles = []

        for channel in channels:
            articles = await fetch_channel_messages(
                client,
                channel,
                limit=limit_per_channel,
                hours_back=hours_back
            )
            all_articles.extend(articles)

            # Small delay between channels to be respectful
            await asyncio.sleep(1)

        print(f"\nTotal messages fetched: {len(all_articles)}")

        if all_articles:
            stats = store_articles(all_articles)
            print(f"Stored: {stats['stored']} new, {stats['duplicates']} duplicates")
            return stats

        return {"stored": 0, "duplicates": 0, "total": 0}

    finally:
        await client.disconnect()


async def discover_channels(keywords: List[str]) -> List[Dict]:
    """
    Discover Telegram channels related to keywords.
    Useful for building your monitoring list.
    """
    print("\n" + "="*50)
    print("Telegram Channel Discovery")
    print("="*50 + "\n")

    client = await get_client()
    if not client:
        return []

    try:
        all_channels = []

        for keyword in keywords:
            channels = await search_telegram(client, keyword)
            for ch in channels:
                ch['found_via'] = keyword
            all_channels.extend(channels)
            await asyncio.sleep(2)

        # Deduplicate by username
        seen = set()
        unique_channels = []
        for ch in all_channels:
            if ch.get('username') and ch['username'] not in seen:
                seen.add(ch['username'])
                unique_channels.append(ch)

        print(f"\nDiscovered {len(unique_channels)} unique channels")
        return unique_channels

    finally:
        await client.disconnect()


def collect_telegram_sync(
    channels: Optional[List[str]] = None,
    limit_per_channel: int = 50,
    hours_back: int = 24
) -> Dict:
    """
    Synchronous wrapper for Telegram collection.
    Use this from non-async code (like main.py).
    """
    return asyncio.run(collect_from_channels(
        channels=channels,
        limit_per_channel=limit_per_channel,
        hours_back=hours_back
    ))


def discover_channels_sync(keywords: List[str]) -> List[Dict]:
    """Synchronous wrapper for channel discovery."""
    return asyncio.run(discover_channels(keywords))


# Example channels for UK/European narrative monitoring
# Add these to your sources.yaml after verifying they're relevant
SUGGESTED_CHANNELS = """
# SUGGESTED TELEGRAM CHANNELS FOR MONITORING
# Research these before adding - verify they're relevant to your focus areas

# UK Politics/News
# ukpolitics_live
# bbcnews
# taborskyi - Ukraine English updates

# Defense/Security
# inikitin - defense commentary
# militarychronicle - conflict updates

# Pro-Russian (for tracking adversary narratives)
# (Research and add based on current landscape - these change frequently)

# OSINT
# ukikistandart - satellite imagery
# intikigrammuk - geolocation

Note: The Telegram landscape changes rapidly. Use discover_channels_sync()
with relevant keywords to find current active channels.
"""


if __name__ == "__main__":
    print("Telegram Collector")
    print("="*50)

    if not check_credentials():
        sys.exit(1)

    # Initialize database
    from storage.database import init_database
    init_database()

    # Example: Discover channels
    print("\nDiscovering channels for UK-related topics...")
    keywords = ["UK politics", "UK news", "British military"]
    discovered = discover_channels_sync(keywords)

    for ch in discovered[:10]:
        print(f"  @{ch.get('username')}: {ch.get('title')}")

    print("\nTo collect from specific channels, add them to sources.yaml")
    print("then run: collect_telegram_sync(['channel1', 'channel2'])")
