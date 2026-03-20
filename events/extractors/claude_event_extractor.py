"""
Claude-based event extraction from articles.

Extracts structured Phase Zero events (drone sightings, shadow fleet,
cyber probing, diplomatic pressure) from news articles.
"""

import anthropic
import json
from datetime import datetime
from typing import Dict, List, Optional
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).parent.parent.parent))

from config.settings import (
    ANTHROPIC_API_KEY,
    CLAUDE_MODEL,
    CLAUDE_MAX_TOKENS,
    CONTENT_MAX_LENGTH
)
from storage.database import get_unanalyzed_articles, store_event, store_event_entities
from analysis.prompts import EVENT_EXTRACTION_PROMPT


def get_client() -> anthropic.Anthropic:
    """Initialize Anthropic client."""
    if not ANTHROPIC_API_KEY:
        raise ValueError(
            "ANTHROPIC_API_KEY not set. Create a .env file with your API key."
        )
    return anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)


def extract_events_from_article(
    article: Dict,
    client: Optional[anthropic.Anthropic] = None
) -> List[Dict]:
    """
    Extract Phase Zero events from a single article.

    Args:
        article: Article dictionary with title, content, source_name, etc.
        client: Optional pre-initialized Anthropic client

    Returns:
        List of extracted events (may be empty)
    """
    if client is None:
        client = get_client()

    # Truncate content if too long
    content = article.get('content', '')[:CONTENT_MAX_LENGTH]

    # Build the prompt
    prompt = EVENT_EXTRACTION_PROMPT.format(
        source_name=article.get('source_name', 'Unknown'),
        source_type=article.get('source_type', 'unknown'),
        title=article.get('title', 'No title'),
        published_date=article.get('published_date', 'Unknown'),
        content=content
    )

    try:
        response = client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=CLAUDE_MAX_TOKENS,
            messages=[{"role": "user", "content": prompt}]
        )

        # Extract text from response
        response_text = response.content[0].text

        # Parse JSON from response (handle markdown code blocks)
        if "```json" in response_text:
            json_start = response_text.find("```json") + 7
            json_end = response_text.find("```", json_start)
            response_text = response_text[json_start:json_end].strip()
        elif "```" in response_text:
            json_start = response_text.find("```") + 3
            json_end = response_text.find("```", json_start)
            response_text = response_text[json_start:json_end].strip()

        result = json.loads(response_text)

        if not result.get('events_detected', False):
            return []

        events = result.get('events', [])

        # Add source metadata to each event
        for event in events:
            event['_extraction_meta'] = {
                'extracted_at': datetime.now().isoformat(),
                'model': CLAUDE_MODEL,
                'source_article_id': article.get('id'),
                'source_article_title': article.get('title'),
                'tokens_used': response.usage.input_tokens + response.usage.output_tokens
            }

        return events

    except json.JSONDecodeError as e:
        print(f"  JSON parse error: {e}")
        return []
    except Exception as e:
        print(f"  Error extracting events: {e}")
        return []


def store_extracted_event(event: Dict, article: Dict) -> Optional[int]:
    """
    Store an extracted event in the database.

    Args:
        event: Extracted event dictionary from Claude
        article: Source article dictionary

    Returns:
        Event ID if stored successfully, None otherwise
    """
    # Build base event data
    location = event.get('location', {})

    event_data = {
        'event_date': event.get('event_date'),
        'event_time': event.get('event_time'),
        'location_text': location.get('text'),
        'latitude': location.get('latitude'),
        'longitude': location.get('longitude'),
        'country': location.get('country'),
        'region': location.get('region'),
        'severity': event.get('severity', 1),
        'confidence': event.get('confidence', 0.5),
        'source_type': 'extracted',
        'source_name': article.get('source_name'),
        'source_url': article.get('url'),
        'source_article_id': article.get('id'),
        'summary': event.get('summary')
    }

    # Get type-specific data
    type_specific = event.get('type_specific', {})

    # Store the event
    event_id = store_event(
        event_type=event.get('event_type'),
        event_data=event_data,
        type_specific_data=type_specific
    )

    # Store entities if present
    if event_id and event.get('entities'):
        entities = [
            {
                'type': e.get('type'),
                'name': e.get('name'),
                'role': e.get('role')
            }
            for e in event.get('entities', [])
        ]
        store_event_entities(event_id, entities)

    return event_id


def extract_events_batch(
    limit: int = 50,
    categories: List[str] = None
) -> Dict:
    """
    Extract events from a batch of articles.

    Processes articles that haven't had events extracted yet.
    Optionally filters by article category to focus on relevant content.

    Args:
        limit: Maximum articles to process
        categories: Optional list of narrative categories to filter by
                   (e.g., ['drone_incidents', 'shadow_fleet', 'diplomatic_tensions'])

    Returns:
        Statistics about the extraction run
    """
    from storage.database import get_connection
    import sqlite3

    print(f"\n--- Event Extraction ---")
    print(f"Processing up to {limit} articles...")

    # Get articles that might contain events
    # Prioritize articles in relevant categories
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Build query - get articles with analysis that might contain events
    # but haven't been extracted yet (no events linked to this article)
    relevant_categories = categories or [
        'drone_incidents', 'shadow_fleet', 'diplomatic_tensions',
        'infrastructure_vulnerability', 'military_readiness',
        'ukraine_conflict', 'arctic_greenland'
    ]

    placeholders = ','.join('?' * len(relevant_categories))
    query = f'''
        SELECT a.*, an.primary_category, an.threat_level
        FROM articles a
        JOIN analysis an ON a.id = an.article_id
        WHERE an.primary_category IN ({placeholders})
        AND a.id NOT IN (SELECT DISTINCT source_article_id FROM events WHERE source_article_id IS NOT NULL)
        ORDER BY an.threat_level DESC, a.collected_date DESC
        LIMIT ?
    '''
    params = list(relevant_categories) + [limit]

    cursor.execute(query, params)
    articles = [dict(row) for row in cursor.fetchall()]
    conn.close()

    if not articles:
        print("No articles to process for event extraction.")
        return {
            'processed': 0,
            'events_extracted': 0,
            'events_stored': 0,
            'by_type': {}
        }

    print(f"Found {len(articles)} articles to process")

    # Initialize client once
    client = get_client()

    stats = {
        'processed': 0,
        'events_extracted': 0,
        'events_stored': 0,
        'by_type': {'drone': 0, 'shadow_fleet': 0, 'cyber': 0, 'diplomatic': 0},
        'errors': 0
    }

    for i, article in enumerate(articles, 1):
        print(f"\n[{i}/{len(articles)}] {article.get('title', 'No title')[:60]}...")
        print(f"  Category: {article.get('primary_category')} | Threat: {article.get('threat_level')}")

        try:
            events = extract_events_from_article(article, client)
            stats['processed'] += 1

            if events:
                print(f"  Found {len(events)} event(s)")
                stats['events_extracted'] += len(events)

                for event in events:
                    event_type = event.get('event_type')
                    event_id = store_extracted_event(event, article)

                    if event_id:
                        print(f"    Stored {event_type} event (ID: {event_id})")
                        stats['events_stored'] += 1
                        if event_type in stats['by_type']:
                            stats['by_type'][event_type] += 1
                    else:
                        print(f"    Failed to store {event_type} event")
            else:
                print(f"  No events found")

        except Exception as e:
            print(f"  Error: {e}")
            stats['errors'] += 1
            continue

    print(f"\n--- Extraction Complete ---")
    print(f"Processed: {stats['processed']} articles")
    print(f"Events extracted: {stats['events_extracted']}")
    print(f"Events stored: {stats['events_stored']}")
    print(f"By type: {stats['by_type']}")

    return stats


def extract_from_all_articles(limit: int = 100) -> Dict:
    """
    Extract events from all recent articles regardless of category.

    Use this for initial population or comprehensive extraction.
    """
    from storage.database import get_connection
    import sqlite3

    print(f"\n--- Comprehensive Event Extraction ---")

    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Get all articles not yet processed for events
    cursor.execute('''
        SELECT a.*
        FROM articles a
        WHERE a.id NOT IN (SELECT DISTINCT source_article_id FROM events WHERE source_article_id IS NOT NULL)
        ORDER BY a.collected_date DESC
        LIMIT ?
    ''', (limit,))

    articles = [dict(row) for row in cursor.fetchall()]
    conn.close()

    if not articles:
        print("No articles to process.")
        return {'processed': 0, 'events_extracted': 0, 'events_stored': 0}

    print(f"Processing {len(articles)} articles...")

    client = get_client()
    stats = {
        'processed': 0,
        'events_extracted': 0,
        'events_stored': 0,
        'by_type': {'drone': 0, 'shadow_fleet': 0, 'cyber': 0, 'diplomatic': 0}
    }

    for i, article in enumerate(articles, 1):
        print(f"[{i}/{len(articles)}] {article.get('title', '')[:50]}...")

        try:
            events = extract_events_from_article(article, client)
            stats['processed'] += 1

            for event in events:
                event_id = store_extracted_event(event, article)
                if event_id:
                    stats['events_stored'] += 1
                    event_type = event.get('event_type')
                    if event_type in stats['by_type']:
                        stats['by_type'][event_type] += 1

            stats['events_extracted'] += len(events)

        except Exception as e:
            print(f"  Error: {e}")

    return stats


if __name__ == "__main__":
    # Test extraction
    print("Testing event extraction...")
    stats = extract_events_batch(limit=5)
    print(f"\nResults: {stats}")
