"""
Claude API integration for narrative analysis.

This module sends collected articles to Claude for analysis
and extracts structured narrative data.
"""

import anthropic
import json
from datetime import datetime
from typing import Dict, List, Optional
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).parent.parent))

from config.settings import (
    ANTHROPIC_API_KEY,
    CLAUDE_MODEL,
    CLAUDE_MAX_TOKENS,
    CONTENT_MAX_LENGTH,
    ANALYSIS_BATCH_SIZE,
    CONFIDENCE_THRESHOLD
)
from storage.database import get_unanalyzed_articles, store_analysis
from analysis.prompts import ARTICLE_ANALYSIS_PROMPT, DAILY_SYNTHESIS_PROMPT


def get_client() -> anthropic.Anthropic:
    """Initialize Anthropic client."""
    if not ANTHROPIC_API_KEY:
        raise ValueError(
            "ANTHROPIC_API_KEY not set. Create a .env file with your API key.\n"
            "Get your API key at: https://console.anthropic.com/"
        )
    return anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)


def analyze_article(article: Dict, client: Optional[anthropic.Anthropic] = None) -> Dict:
    """
    Analyze a single article for narrative content.

    Args:
        article: Article dictionary with title, content, source_name, etc.
        client: Optional pre-initialized Anthropic client

    Returns:
        Analysis results as a dictionary
    """
    if client is None:
        client = get_client()

    # Truncate content if too long
    content = article.get('content', '')[:CONTENT_MAX_LENGTH]

    # Build the prompt
    prompt = ARTICLE_ANALYSIS_PROMPT.format(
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

        # Parse JSON from response
        # Handle case where response might have markdown code blocks
        if "```json" in response_text:
            json_start = response_text.find("```json") + 7
            json_end = response_text.find("```", json_start)
            response_text = response_text[json_start:json_end].strip()
        elif "```" in response_text:
            json_start = response_text.find("```") + 3
            json_end = response_text.find("```", json_start)
            response_text = response_text[json_start:json_end].strip()

        analysis = json.loads(response_text)

        # Add metadata
        analysis['_meta'] = {
            'analyzed_at': datetime.now().isoformat(),
            'model': CLAUDE_MODEL,
            'article_id': article.get('id'),
            'tokens_used': response.usage.input_tokens + response.usage.output_tokens
        }

        return analysis

    except json.JSONDecodeError as e:
        return {
            'error': 'Failed to parse Claude response as JSON',
            'raw_response': response_text if 'response_text' in dir() else None,
            'parse_error': str(e),
            'primary_narrative_category': 'error',
            'confidence': 0
        }
    except anthropic.APIError as e:
        return {
            'error': f'Claude API error: {str(e)}',
            'primary_narrative_category': 'error',
            'confidence': 0
        }


def analyze_batch(limit: int = None) -> Dict:
    """
    Analyze a batch of unanalyzed articles.

    Args:
        limit: Maximum articles to analyze (uses ANALYSIS_BATCH_SIZE if None)

    Returns:
        Statistics about the analysis run
    """
    batch_size = limit or ANALYSIS_BATCH_SIZE

    print("\n" + "="*50)
    print("Starting Analysis Run")
    print(f"Time: {datetime.now().isoformat()}")
    print(f"Batch size: {batch_size}")
    print("="*50 + "\n")

    # Get unanalyzed articles
    articles = get_unanalyzed_articles(limit=batch_size)

    if not articles:
        print("No unanalyzed articles found.")
        return {"analyzed": 0, "errors": 0, "skipped": 0}

    print(f"Found {len(articles)} articles to analyze\n")

    client = get_client()
    stats = {"analyzed": 0, "errors": 0, "skipped": 0, "categories": {}}

    for i, article in enumerate(articles, 1):
        print(f"[{i}/{len(articles)}] Analyzing: {article.get('title', 'No title')[:60]}...")

        analysis = analyze_article(article, client)

        if 'error' in analysis:
            print(f"  Error: {analysis['error']}")
            stats['errors'] += 1
            continue

        # Skip low-confidence or routine news if desired
        if analysis.get('is_routine_news', False) and analysis.get('confidence', 0) < CONFIDENCE_THRESHOLD:
            print(f"  Skipped: routine news (confidence: {analysis.get('confidence', 0):.2f})")
            # Still store it, but note it was routine
            analysis['_skipped'] = True
            stats['skipped'] += 1

        # Store in database
        store_analysis(article['id'], analysis)

        # Track category stats
        category = analysis.get('primary_narrative_category', 'unknown')
        stats['categories'][category] = stats['categories'].get(category, 0) + 1

        threat_level = analysis.get('threat_framing_level', 1)
        print(f"  Category: {category} | Threat Level: {threat_level} | Confidence: {analysis.get('confidence', 0):.2f}")

        stats['analyzed'] += 1

    print("\n" + "="*50)
    print("Analysis Complete")
    print(f"Analyzed: {stats['analyzed']} | Errors: {stats['errors']} | Routine: {stats['skipped']}")
    print(f"Categories: {stats['categories']}")
    print("="*50)

    return stats


def generate_daily_briefing(date: str = None, country: str = "UK") -> str:
    """
    Generate a daily intelligence briefing.

    Args:
        date: Date to generate briefing for (YYYY-MM-DD), defaults to today
        country: Country focus

    Returns:
        Formatted briefing text
    """
    from storage.database import get_articles_by_date, get_category_counts

    if date is None:
        date = datetime.now().strftime("%Y-%m-%d")

    print(f"Generating briefing for {date}...")

    articles = get_articles_by_date(date)

    if not articles:
        return f"No articles found for {date}"

    # Group by category
    categorized = {}
    for article in articles:
        cat = article.get('primary_category') or 'uncategorized'
        if cat not in categorized:
            categorized[cat] = []
        categorized[cat].append({
            'title': article.get('title'),
            'source': article.get('source_name'),
            'summary': article.get('summary'),
            'threat_level': article.get('threat_level')
        })

    # Format for prompt
    categorized_text = ""
    for category, items in categorized.items():
        categorized_text += f"\n### {category.upper()} ({len(items)} articles)\n"
        for item in items[:10]:  # Limit per category
            categorized_text += f"- [{item['source']}] {item['title']}\n"
            if item.get('summary'):
                categorized_text += f"  Summary: {item['summary']}\n"

    client = get_client()

    prompt = DAILY_SYNTHESIS_PROMPT.format(
        date=date,
        country=country,
        categorized_articles=categorized_text
    )

    response = client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=4000,
        messages=[{"role": "user", "content": prompt}]
    )

    briefing = response.content[0].text

    # Save briefing to file
    from config.settings import REPORTS_DIR
    briefing_path = REPORTS_DIR / f"briefing_{date}.md"
    with open(briefing_path, 'w', encoding='utf-8') as f:
        f.write(f"# Daily Intelligence Briefing\n")
        f.write(f"## {date} - {country}\n\n")
        f.write(briefing)

    print(f"Briefing saved to: {briefing_path}")

    return briefing


if __name__ == "__main__":
    # Test analysis on unanalyzed articles
    print("Running analysis batch...")
    results = analyze_batch(limit=5)
    print(f"\nResults: {results}")
