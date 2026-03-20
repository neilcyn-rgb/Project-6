"""
Main correlation engine - orchestrates correlation analysis
between Phase Zero events and narrative activity.
"""

import sys
from pathlib import Path
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
import json

sys.path.append(str(Path(__file__).parent.parent))

from storage.database import (
    get_events_by_type,
    get_event_by_id,
    store_correlation,
    get_connection
)


@dataclass
class CorrelationConfig:
    """Configuration for correlation analysis."""
    pre_event_window_days: int = 7
    post_event_window_days: int = 3
    geographic_radius_km: float = 100.0
    min_correlation_score: float = 0.3
    entity_match_threshold: float = 0.5
    baseline_window_days: int = 30
    spike_threshold_sigma: float = 2.0

    # Weights for combined score
    temporal_weight: float = 0.4
    geographic_weight: float = 0.3
    entity_weight: float = 0.3


@dataclass
class CorrelationResult:
    """Result of correlation analysis for a single event."""
    event_id: int
    event_type: str
    event_date: str
    window_start: str
    window_end: str
    window_type: str
    total_articles: int = 0
    relevant_articles: int = 0
    category_counts: Dict[str, int] = field(default_factory=dict)
    temporal_score: float = 0.0
    geographic_score: float = 0.0
    entity_score: float = 0.0
    combined_score: float = 0.0
    narrative_spike_detected: bool = False
    spike_magnitude: float = 0.0
    preparation_pattern_detected: bool = False
    matched_article_ids: List[int] = field(default_factory=list)
    details: Dict = field(default_factory=dict)


def get_articles_in_window(
    start_date: str,
    end_date: str,
    categories: List[str] = None
) -> List[Dict]:
    """Get analyzed articles within a date window."""
    import sqlite3

    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    query = '''
        SELECT a.id, a.title, a.source_name, a.published_date, a.content,
               an.primary_category, an.threat_level, an.entities_mentioned,
               an.summary, an.coordination_score
        FROM articles a
        JOIN analysis an ON a.id = an.article_id
        WHERE DATE(a.published_date) BETWEEN ? AND ?
    '''
    params = [start_date, end_date]

    if categories:
        placeholders = ','.join('?' * len(categories))
        query += f' AND an.primary_category IN ({placeholders})'
        params.extend(categories)

    query += ' ORDER BY a.published_date DESC'

    cursor.execute(query, params)
    articles = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return articles


def get_baseline_article_counts(
    end_date: str,
    days: int = 30,
    categories: List[str] = None
) -> Dict[str, float]:
    """Get baseline article counts for comparison."""
    import sqlite3
    from datetime import datetime, timedelta

    end_dt = datetime.strptime(end_date, '%Y-%m-%d')
    start_dt = end_dt - timedelta(days=days)
    start_date = start_dt.strftime('%Y-%m-%d')

    conn = get_connection()
    cursor = conn.cursor()

    # Get daily counts
    query = '''
        SELECT DATE(a.published_date) as pub_date, COUNT(*) as count
        FROM articles a
        JOIN analysis an ON a.id = an.article_id
        WHERE DATE(a.published_date) BETWEEN ? AND ?
    '''
    params = [start_date, end_date]

    if categories:
        placeholders = ','.join('?' * len(categories))
        query += f' AND an.primary_category IN ({placeholders})'
        params.extend(categories)

    query += ' GROUP BY DATE(a.published_date)'

    cursor.execute(query, params)
    daily_counts = [row[1] for row in cursor.fetchall()]
    conn.close()

    if not daily_counts:
        return {'mean': 0, 'std': 1, 'total': 0}

    import statistics
    mean = statistics.mean(daily_counts)
    std = statistics.stdev(daily_counts) if len(daily_counts) > 1 else 1

    return {
        'mean': mean,
        'std': std,
        'total': sum(daily_counts),
        'days': len(daily_counts)
    }


def compute_temporal_correlation(
    event: Dict,
    articles: List[Dict],
    baseline: Dict,
    config: CorrelationConfig
) -> Tuple[float, bool, float, Dict]:
    """
    Compute temporal correlation score.

    Detects:
    - Narrative spikes before/after events
    - Unusual timing patterns
    - Coordination indicators

    Returns: (score, spike_detected, spike_magnitude, details)
    """
    from datetime import datetime
    from collections import defaultdict

    if not articles:
        return 0.0, False, 0.0, {}

    # Group articles by day
    daily_counts = defaultdict(int)
    for article in articles:
        pub_date = article.get('published_date', '')[:10]
        daily_counts[pub_date] += 1

    # Calculate statistics
    counts = list(daily_counts.values())
    if not counts:
        return 0.0, False, 0.0, {}

    import statistics
    window_mean = statistics.mean(counts)
    baseline_mean = baseline.get('mean', 0)
    baseline_std = baseline.get('std', 1)

    # Detect spike
    spike_detected = False
    spike_magnitude = 0.0
    max_daily = max(counts) if counts else 0

    if baseline_std > 0 and max_daily > 0:
        z_score = (max_daily - baseline_mean) / baseline_std
        if z_score > config.spike_threshold_sigma:
            spike_detected = True
            spike_magnitude = z_score

    # Calculate temporal score
    # Higher score if there's more activity than baseline
    if baseline_mean > 0:
        activity_ratio = window_mean / baseline_mean
        temporal_score = min(1.0, activity_ratio / 3)  # Cap at 3x baseline
    else:
        temporal_score = 0.5 if len(articles) > 0 else 0.0

    # Boost score if spike detected
    if spike_detected:
        temporal_score = min(1.0, temporal_score + 0.3)

    details = {
        'window_mean': window_mean,
        'baseline_mean': baseline_mean,
        'max_daily_count': max_daily,
        'z_score': spike_magnitude if spike_detected else 0,
        'daily_distribution': dict(daily_counts)
    }

    return temporal_score, spike_detected, spike_magnitude, details


def compute_geographic_correlation(
    event: Dict,
    articles: List[Dict],
    config: CorrelationConfig
) -> Tuple[float, List[int], Dict]:
    """
    Compute geographic correlation score.

    Matches articles mentioning the event location.

    Returns: (score, matched_article_ids, details)
    """
    event_location = event.get('location_text', '').lower()
    event_country = event.get('country', '').lower()
    event_region = event.get('region', '').lower()

    if not event_location and not event_country:
        return 0.0, [], {'reason': 'No event location'}

    matched_ids = []
    location_matches = 0

    for article in articles:
        # Check title and content for location mention
        title = (article.get('title') or '').lower()
        content = (article.get('content') or '').lower()
        summary = (article.get('summary') or '').lower()

        # Try to parse entities
        entities_json = article.get('entities_mentioned', '{}')
        try:
            entities = json.loads(entities_json) if isinstance(entities_json, str) else entities_json
            locations = [loc.lower() for loc in entities.get('locations', [])]
        except:
            locations = []

        # Check for matches
        match = False

        if event_location:
            if event_location in title or event_location in content or event_location in summary:
                match = True
            if event_location in locations:
                match = True

        if event_country and not match:
            country_names = {
                'uk': ['uk', 'united kingdom', 'britain', 'british'],
                'de': ['germany', 'german', 'deutschland'],
                'fr': ['france', 'french'],
                'pl': ['poland', 'polish'],
                'us': ['us', 'usa', 'united states', 'american']
            }
            country_terms = country_names.get(event_country.lower(), [event_country.lower()])
            for term in country_terms:
                if term in title or term in locations:
                    match = True
                    break

        if match:
            matched_ids.append(article.get('id'))
            location_matches += 1

    # Calculate score
    if len(articles) == 0:
        geo_score = 0.0
    else:
        match_ratio = location_matches / len(articles)
        geo_score = min(1.0, match_ratio * 2)  # 50% match = full score

    details = {
        'event_location': event_location,
        'event_country': event_country,
        'articles_checked': len(articles),
        'location_matches': location_matches,
        'match_ratio': match_ratio if articles else 0
    }

    return geo_score, matched_ids, details


def compute_entity_correlation(
    event: Dict,
    articles: List[Dict],
    config: CorrelationConfig
) -> Tuple[float, List[int], Dict]:
    """
    Compute entity correlation score.

    Matches actors, organizations, infrastructure from event
    against entities mentioned in articles.

    Returns: (score, matched_article_ids, details)
    """
    # Get event entities
    event_entities = set()

    # From event summary
    summary = (event.get('summary') or '').lower()

    # From event details
    details = event.get('details', {})
    if details:
        # Drone events
        if details.get('nearest_sensitive_site'):
            event_entities.add(details['nearest_sensitive_site'].lower())

        # Shadow fleet events
        if details.get('vessel_name'):
            event_entities.add(details['vessel_name'].lower())
        if details.get('owner_entity'):
            event_entities.add(details['owner_entity'].lower())

        # Cyber events
        if details.get('target_organization'):
            event_entities.add(details['target_organization'].lower())
        if details.get('attributed_actor'):
            event_entities.add(details['attributed_actor'].lower())

        # Diplomatic events
        if details.get('initiating_country'):
            event_entities.add(details['initiating_country'].lower())
        if details.get('target_country'):
            event_entities.add(details['target_country'].lower())

    if not event_entities:
        return 0.0, [], {'reason': 'No extractable event entities'}

    matched_ids = []
    entity_matches = 0

    for article in articles:
        # Parse article entities
        entities_json = article.get('entities_mentioned', '{}')
        try:
            entities = json.loads(entities_json) if isinstance(entities_json, str) else entities_json
        except:
            entities = {}

        article_entities = set()
        for entity_type in ['people', 'organizations', 'locations', 'infrastructure']:
            for entity in entities.get(entity_type, []):
                article_entities.add(entity.lower())

        # Also check title and summary
        title = (article.get('title') or '').lower()
        article_summary = (article.get('summary') or '').lower()

        # Check for matches
        match = False
        for event_entity in event_entities:
            if event_entity in article_entities:
                match = True
                break
            if event_entity in title or event_entity in article_summary:
                match = True
                break

        if match:
            matched_ids.append(article.get('id'))
            entity_matches += 1

    # Calculate score
    if len(articles) == 0:
        entity_score = 0.0
    else:
        match_ratio = entity_matches / len(articles)
        entity_score = min(1.0, match_ratio * 3)  # 33% match = full score

    details = {
        'event_entities': list(event_entities),
        'articles_checked': len(articles),
        'entity_matches': entity_matches,
        'match_ratio': match_ratio if articles else 0
    }

    return entity_score, matched_ids, details


def detect_preparation_pattern(
    event: Dict,
    pre_event_articles: List[Dict],
    baseline: Dict,
    config: CorrelationConfig
) -> Tuple[bool, float, Dict]:
    """
    Detect if narrative activity before event suggests preparation.

    Looks for:
    - Gradual buildup of related narratives
    - Increasing threat framing
    - Coordinated messaging patterns

    Returns: (detected, confidence, details)
    """
    if not pre_event_articles:
        return False, 0.0, {'reason': 'No pre-event articles'}

    from collections import defaultdict
    from datetime import datetime

    # Group by day and analyze trend
    daily_counts = defaultdict(int)
    daily_threat = defaultdict(list)

    for article in pre_event_articles:
        pub_date = article.get('published_date', '')[:10]
        daily_counts[pub_date] += 1
        if article.get('threat_level'):
            daily_threat[pub_date].append(article['threat_level'])

    # Check for increasing trend
    sorted_dates = sorted(daily_counts.keys())
    if len(sorted_dates) < 3:
        return False, 0.0, {'reason': 'Insufficient data for trend analysis'}

    # Calculate trend
    first_half = sorted_dates[:len(sorted_dates)//2]
    second_half = sorted_dates[len(sorted_dates)//2:]

    first_avg = sum(daily_counts[d] for d in first_half) / len(first_half)
    second_avg = sum(daily_counts[d] for d in second_half) / len(second_half)

    # Check for buildup (second half has more activity)
    buildup_detected = second_avg > first_avg * 1.5

    # Check for increasing threat framing
    threat_increasing = False
    if daily_threat:
        first_threats = [t for d in first_half for t in daily_threat.get(d, [])]
        second_threats = [t for d in second_half for t in daily_threat.get(d, [])]

        if first_threats and second_threats:
            import statistics
            first_threat_avg = statistics.mean(first_threats)
            second_threat_avg = statistics.mean(second_threats)
            threat_increasing = second_threat_avg > first_threat_avg + 0.5

    # Check for coordination indicators
    coordination_articles = [a for a in pre_event_articles
                           if (a.get('coordination_score') or 0) > 0.5]
    coordination_ratio = len(coordination_articles) / len(pre_event_articles)

    # Determine if preparation pattern detected
    preparation_detected = False
    confidence = 0.0

    if buildup_detected:
        confidence += 0.4
    if threat_increasing:
        confidence += 0.3
    if coordination_ratio > 0.1:
        confidence += 0.3

    preparation_detected = confidence >= 0.5

    details = {
        'first_half_avg': first_avg,
        'second_half_avg': second_avg,
        'buildup_detected': buildup_detected,
        'threat_increasing': threat_increasing,
        'coordination_ratio': coordination_ratio,
        'days_analyzed': len(sorted_dates)
    }

    return preparation_detected, confidence, details


def correlate_single_event(
    event: Dict,
    config: CorrelationConfig = None
) -> CorrelationResult:
    """Run correlation analysis for a single event."""
    from datetime import datetime, timedelta

    if config is None:
        config = CorrelationConfig()

    event_id = event['id']
    event_date = event['event_date']
    event_type = event['event_type']

    # Calculate window dates
    event_dt = datetime.strptime(event_date, '%Y-%m-%d')
    pre_start = (event_dt - timedelta(days=config.pre_event_window_days)).strftime('%Y-%m-%d')
    post_end = (event_dt + timedelta(days=config.post_event_window_days)).strftime('%Y-%m-%d')

    # Map event type to relevant narrative categories
    category_map = {
        'drone': ['drone_incidents', 'military_readiness', 'infrastructure_vulnerability'],
        'shadow_fleet': ['shadow_fleet', 'ukraine_conflict', 'economic_instability'],
        'cyber': ['infrastructure_vulnerability', 'military_readiness', 'diplomatic_tensions'],
        'diplomatic': ['diplomatic_tensions', 'alliance_wedge', 'nato_alliance']
    }
    relevant_categories = category_map.get(event_type, [])

    # Get articles in window
    articles = get_articles_in_window(pre_start, post_end, relevant_categories)

    # Get baseline
    baseline = get_baseline_article_counts(pre_start, config.baseline_window_days, relevant_categories)

    # Run correlation components
    temporal_score, spike_detected, spike_mag, temporal_details = compute_temporal_correlation(
        event, articles, baseline, config
    )

    geo_score, geo_matched, geo_details = compute_geographic_correlation(
        event, articles, config
    )

    entity_score, entity_matched, entity_details = compute_entity_correlation(
        event, articles, config
    )

    # Get pre-event articles for preparation pattern
    pre_event_articles = [a for a in articles
                         if a.get('published_date', '')[:10] < event_date]

    prep_detected, prep_confidence, prep_details = detect_preparation_pattern(
        event, pre_event_articles, baseline, config
    )

    # Calculate combined score
    combined_score = (
        config.temporal_weight * temporal_score +
        config.geographic_weight * geo_score +
        config.entity_weight * entity_score
    )

    # Boost if preparation pattern detected
    if prep_detected:
        combined_score = min(1.0, combined_score + 0.2)

    # Collect all matched article IDs
    all_matched = list(set(geo_matched + entity_matched))

    # Count by category
    from collections import Counter
    category_counts = Counter(a.get('primary_category') for a in articles if a.get('primary_category'))

    result = CorrelationResult(
        event_id=event_id,
        event_type=event_type,
        event_date=event_date,
        window_start=pre_start,
        window_end=post_end,
        window_type='pre_and_post',
        total_articles=len(articles),
        relevant_articles=len(all_matched),
        category_counts=dict(category_counts),
        temporal_score=temporal_score,
        geographic_score=geo_score,
        entity_score=entity_score,
        combined_score=combined_score,
        narrative_spike_detected=spike_detected,
        spike_magnitude=spike_mag,
        preparation_pattern_detected=prep_detected,
        matched_article_ids=all_matched,
        details={
            'temporal': temporal_details,
            'geographic': geo_details,
            'entity': entity_details,
            'preparation': prep_details
        }
    )

    return result


def run_correlation_analysis(
    event_id: int = None,
    event_type: str = None,
    start_date: str = None,
    end_date: str = None,
    config: CorrelationConfig = None
) -> List[CorrelationResult]:
    """
    Run correlation analysis for events.

    Args:
        event_id: Analyze single event by ID
        event_type: Filter by event type
        start_date: Filter events from this date
        end_date: Filter events until this date
        config: Correlation configuration

    Returns:
        List of CorrelationResult objects
    """
    if config is None:
        config = CorrelationConfig()

    results = []

    # Get events to analyze
    if event_id:
        event = get_event_by_id(event_id)
        if event:
            events = [event]
        else:
            print(f"Event {event_id} not found")
            return results
    else:
        events = get_events_by_type(
            event_type=event_type,
            start_date=start_date,
            end_date=end_date,
            limit=50
        )

    if not events:
        print("No events to analyze")
        return results

    print(f"Analyzing {len(events)} events...")

    for i, event in enumerate(events, 1):
        print(f"\n[{i}/{len(events)}] Event {event['id']}: {event['event_type']} - {event['event_date']}")

        try:
            result = correlate_single_event(event, config)
            results.append(result)

            # Store in database
            correlation_data = {
                'window_start': result.window_start,
                'window_end': result.window_end,
                'window_type': result.window_type,
                'total_articles': result.total_articles,
                'relevant_articles': result.relevant_articles,
                'category_counts': result.category_counts,
                'temporal_score': result.temporal_score,
                'geographic_score': result.geographic_score,
                'entity_score': result.entity_score,
                'combined_score': result.combined_score,
                'narrative_spike_detected': result.narrative_spike_detected,
                'spike_magnitude': result.spike_magnitude,
                'preparation_pattern_detected': result.preparation_pattern_detected,
                'matched_article_ids': result.matched_article_ids,
                'algorithm_version': '1.0'
            }
            store_correlation(event['id'], correlation_data)

            # Print summary
            print(f"  Combined score: {result.combined_score:.2f}")
            print(f"  Temporal: {result.temporal_score:.2f} | Geo: {result.geographic_score:.2f} | Entity: {result.entity_score:.2f}")
            print(f"  Articles in window: {result.total_articles} | Relevant: {result.relevant_articles}")

            if result.narrative_spike_detected:
                print(f"  ** NARRATIVE SPIKE DETECTED (magnitude: {result.spike_magnitude:.1f})")

            if result.preparation_pattern_detected:
                print(f"  ** PREPARATION PATTERN DETECTED")

        except Exception as e:
            print(f"  Error: {e}")
            continue

    # Summary
    if results:
        high_correlation = [r for r in results if r.combined_score >= 0.5]
        spikes = [r for r in results if r.narrative_spike_detected]
        prep_patterns = [r for r in results if r.preparation_pattern_detected]

        print(f"\n{'='*60}")
        print("CORRELATION ANALYSIS SUMMARY")
        print(f"{'='*60}")
        print(f"Events analyzed: {len(results)}")
        print(f"High correlation (>=0.5): {len(high_correlation)}")
        print(f"Narrative spikes detected: {len(spikes)}")
        print(f"Preparation patterns detected: {len(prep_patterns)}")

    return results


if __name__ == "__main__":
    # Test correlation
    print("Running correlation analysis...")
    results = run_correlation_analysis()
    print(f"\nAnalyzed {len(results)} events")
