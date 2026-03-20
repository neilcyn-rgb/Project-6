"""
Database operations for the Narrative Mapping System.
Uses SQLite for simplicity - no server required.
"""

import sqlite3
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional
import json

# Import settings
import sys
sys.path.append(str(Path(__file__).parent.parent))
from config.settings import DATABASE_PATH


def get_connection():
    """Get a database connection."""
    return sqlite3.connect(DATABASE_PATH)


def init_database():
    """Create database tables if they don't exist."""
    conn = get_connection()
    cursor = conn.cursor()

    # Articles table - stores raw collected content
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS articles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_name TEXT NOT NULL,
            source_type TEXT NOT NULL,
            url TEXT UNIQUE,
            title TEXT,
            content TEXT,
            author TEXT,
            published_date TEXT,
            collected_date TEXT DEFAULT CURRENT_TIMESTAMP,
            language TEXT DEFAULT 'en',
            raw_json TEXT
        )
    ''')

    # Analysis table - stores Claude's analysis results
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS analysis (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            article_id INTEGER NOT NULL,
            analyzed_date TEXT DEFAULT CURRENT_TIMESTAMP,
            primary_category TEXT,
            secondary_categories TEXT,
            confidence_score REAL,
            entities_mentioned TEXT,
            threat_level INTEGER,
            sentiment TEXT,
            attribution TEXT,
            coordination_score REAL,
            summary TEXT,
            translation_detected INTEGER DEFAULT 0,
            suspected_source_language TEXT,
            language_markers TEXT,
            wedge_narrative_detected INTEGER DEFAULT 0,
            wedge_target_relationship TEXT,
            wedge_technique TEXT,
            key_figures_mentioned TEXT,
            content_language TEXT,
            english_summary TEXT,
            full_analysis TEXT,
            FOREIGN KEY (article_id) REFERENCES articles(id)
        )
    ''')

    # Daily summary table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS daily_summary (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            category TEXT NOT NULL,
            article_count INTEGER,
            avg_threat_level REAL,
            top_entities TEXT,
            notable_articles TEXT,
            summary_text TEXT,
            UNIQUE(date, category)
        )
    ''')

    # Sources table - track source metadata
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS sources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            source_type TEXT,
            url TEXT,
            reliability_score REAL,
            political_lean TEXT,
            notes TEXT,
            active INTEGER DEFAULT 1
        )
    ''')

    # Keyword tracking
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS keyword_tracking (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            keyword TEXT NOT NULL,
            date TEXT NOT NULL,
            mention_count INTEGER,
            sources TEXT,
            UNIQUE(keyword, date)
        )
    ''')

    # Create indexes for common queries
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_articles_date ON articles(published_date)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_articles_source ON articles(source_name)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_analysis_category ON analysis(primary_category)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_analysis_date ON analysis(analyzed_date)')

    # =========================================================================
    # COLLECTION LOG TABLE
    # =========================================================================
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS collection_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            collector_name TEXT NOT NULL,
            run_date TEXT DEFAULT CURRENT_TIMESTAMP,
            status TEXT NOT NULL,
            details TEXT
        )
    ''')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_collection_log_date ON collection_log(run_date)')

    # =========================================================================
    # PHASE ZERO EVENTS TABLES
    # =========================================================================

    # Core events table - all event types share this base
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_type TEXT NOT NULL,
            event_date TEXT NOT NULL,
            event_time TEXT,
            location_text TEXT,
            latitude REAL,
            longitude REAL,
            country TEXT,
            region TEXT,
            severity INTEGER DEFAULT 1,
            confidence REAL DEFAULT 0.5,
            verified INTEGER DEFAULT 0,
            source_type TEXT,
            source_name TEXT,
            source_url TEXT,
            source_article_id INTEGER,
            summary TEXT,
            raw_data TEXT,
            created_date TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_date TEXT,
            FOREIGN KEY (source_article_id) REFERENCES articles(id)
        )
    ''')

    # Drone-specific event details
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS drone_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id INTEGER NOT NULL,
            drone_type TEXT,
            estimated_size TEXT,
            flight_pattern TEXT,
            duration_minutes INTEGER,
            altitude_feet INTEGER,
            nearest_sensitive_site TEXT,
            site_type TEXT,
            distance_km REAL,
            official_response TEXT,
            scramble_occurred INTEGER DEFAULT 0,
            notam_issued INTEGER DEFAULT 0,
            adsb_tracked INTEGER DEFAULT 0,
            adsb_data TEXT,
            FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE
        )
    ''')

    # Shadow fleet vessel event details
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS shadow_fleet_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id INTEGER NOT NULL,
            vessel_name TEXT,
            vessel_imo TEXT,
            vessel_mmsi TEXT,
            vessel_flag TEXT,
            vessel_type TEXT,
            vessel_age_years INTEGER,
            activity_type TEXT,
            ais_status TEXT,
            on_sanctions_list INTEGER DEFAULT 0,
            sanctions_list_name TEXT,
            owner_entity TEXT,
            beneficial_owner TEXT,
            cargo_type TEXT,
            cargo_origin TEXT,
            cargo_destination TEXT,
            insurance_status TEXT,
            classification_society TEXT,
            FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE
        )
    ''')

    # Cyber probing event details
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS cyber_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id INTEGER NOT NULL,
            attack_type TEXT,
            target_sector TEXT,
            target_organization TEXT,
            source_ips TEXT,
            source_asns TEXT,
            source_countries TEXT,
            ttps TEXT,
            iocs TEXT,
            attributed_actor TEXT,
            attribution_confidence TEXT,
            attribution_source TEXT,
            successful INTEGER DEFAULT 0,
            impact_description TEXT,
            advisory_ids TEXT,
            cve_ids TEXT,
            FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE
        )
    ''')

    # Diplomatic pressure event details
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS diplomatic_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id INTEGER NOT NULL,
            initiating_country TEXT,
            target_country TEXT,
            third_parties TEXT,
            diplomatic_action TEXT,
            personnel_involved TEXT,
            num_personnel INTEGER,
            organizations_involved TEXT,
            stated_reason TEXT,
            underlying_issue TEXT,
            response_action TEXT,
            response_date TEXT,
            escalation_level TEXT,
            related_event_ids TEXT,
            FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE
        )
    ''')

    # Event-narrative correlation results
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS event_narrative_correlations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id INTEGER NOT NULL,
            window_start TEXT NOT NULL,
            window_end TEXT NOT NULL,
            window_type TEXT,
            total_articles INTEGER,
            relevant_articles INTEGER,
            category_counts TEXT,
            temporal_score REAL,
            geographic_score REAL,
            entity_score REAL,
            combined_score REAL,
            narrative_spike_detected INTEGER DEFAULT 0,
            spike_magnitude REAL,
            preparation_pattern_detected INTEGER DEFAULT 0,
            matched_article_ids TEXT,
            computed_date TEXT DEFAULT CURRENT_TIMESTAMP,
            algorithm_version TEXT,
            FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE
        )
    ''')

    # Entity mentions in events for correlation
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS event_entities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id INTEGER NOT NULL,
            entity_type TEXT,
            entity_name TEXT,
            role TEXT,
            FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE
        )
    ''')

    # Create indexes for event tables
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_events_type ON events(event_type)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_events_date ON events(event_date)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_events_country ON events(country)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_events_severity ON events(severity)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_events_source_article ON events(source_article_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_correlations_event ON event_narrative_correlations(event_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_correlations_score ON event_narrative_correlations(combined_score)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_event_entities_name ON event_entities(entity_name)')

    conn.commit()
    conn.close()
    print(f"Database initialized at: {DATABASE_PATH}")


def store_article(article: Dict) -> Optional[int]:
    """
    Store a single article. Returns the article ID or None if duplicate.
    """
    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute('''
            INSERT OR IGNORE INTO articles
            (source_name, source_type, url, title, content, author, published_date, raw_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            article.get('source_name'),
            article.get('source_type', 'rss'),
            article.get('url'),
            article.get('title'),
            article.get('content'),
            article.get('author'),
            article.get('published_date'),
            json.dumps(article) if article else None
        ))

        conn.commit()

        if cursor.rowcount > 0:
            article_id = cursor.lastrowid
            return article_id
        else:
            return None  # Duplicate

    except sqlite3.Error as e:
        print(f"Error storing article: {e}")
        return None
    finally:
        conn.close()


def store_articles(articles: List[Dict]) -> Dict:
    """
    Store multiple articles. Returns stats about the operation.
    """
    stored = 0
    duplicates = 0

    for article in articles:
        result = store_article(article)
        if result:
            stored += 1
        else:
            duplicates += 1

    return {"stored": stored, "duplicates": duplicates, "total": len(articles)}


def store_analysis(article_id: int, analysis: Dict) -> int:
    """Store analysis results for an article."""
    conn = get_connection()
    cursor = conn.cursor()

    # Extract language origin markers
    lang_markers = analysis.get('language_origin_markers', {})
    translation_detected = 1 if lang_markers.get('translation_detected') else 0
    suspected_language = lang_markers.get('suspected_source_language')
    markers_found = json.dumps(lang_markers.get('markers_found', []))

    # Extract alliance wedge analysis
    wedge_analysis = analysis.get('alliance_wedge_analysis', {})
    wedge_detected = 1 if wedge_analysis.get('wedge_narrative_detected') else 0
    wedge_target = wedge_analysis.get('target_relationship')
    wedge_technique = wedge_analysis.get('wedge_technique')

    # Extract key figures (handle both dict and list formats)
    key_figures = analysis.get('key_figures_mentioned', {})
    if isinstance(key_figures, dict):
        figures_json = json.dumps(key_figures.get('figures', []))
    elif isinstance(key_figures, list):
        figures_json = json.dumps(key_figures)
    else:
        figures_json = json.dumps([])

    # Content language
    content_language = analysis.get('content_language', 'en')
    english_summary = analysis.get('english_summary')

    cursor.execute('''
        INSERT INTO analysis
        (article_id, primary_category, secondary_categories, confidence_score,
         entities_mentioned, threat_level, sentiment, attribution,
         coordination_score, summary, translation_detected, suspected_source_language,
         language_markers, wedge_narrative_detected, wedge_target_relationship,
         wedge_technique, key_figures_mentioned, content_language, english_summary,
         full_analysis)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        article_id,
        analysis.get('primary_category') or analysis.get('primary_narrative_category'),
        json.dumps(analysis.get('secondary_categories', [])),
        analysis.get('confidence'),
        json.dumps(analysis.get('entities', {})),
        analysis.get('threat_framing_level') or analysis.get('threat_level'),
        analysis.get('sentiment'),
        json.dumps(analysis.get('attribution', {})),
        analysis.get('coordination_score', 0),
        analysis.get('summary'),
        translation_detected,
        suspected_language,
        markers_found,
        wedge_detected,
        wedge_target,
        wedge_technique,
        figures_json,
        content_language,
        english_summary,
        json.dumps(analysis)
    ))

    conn.commit()
    analysis_id = cursor.lastrowid
    conn.close()

    return analysis_id


def get_unanalyzed_articles(limit: int = 50) -> List[Dict]:
    """Get articles that haven't been analyzed yet."""
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute('''
        SELECT a.* FROM articles a
        LEFT JOIN analysis an ON a.id = an.article_id
        WHERE an.id IS NULL
        ORDER BY a.collected_date DESC
        LIMIT ?
    ''', (limit,))

    articles = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return articles


def get_articles_by_date(date: str) -> List[Dict]:
    """Get all articles from a specific date."""
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute('''
        SELECT a.*, an.primary_category, an.threat_level, an.summary
        FROM articles a
        LEFT JOIN analysis an ON a.id = an.article_id
        WHERE DATE(a.collected_date) = ?
        ORDER BY a.collected_date DESC
    ''', (date,))

    articles = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return articles


def get_category_counts(days: int = 7) -> Dict:
    """Get narrative category counts for the last N days."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT primary_category, COUNT(*) as count
        FROM analysis
        WHERE DATE(analyzed_date) >= DATE('now', ?)
        AND primary_category IS NOT NULL
        AND primary_category != 'none'
        GROUP BY primary_category
        ORDER BY count DESC
    ''', (f'-{days} days',))

    results = {row[0]: row[1] for row in cursor.fetchall()}
    conn.close()

    return results


def get_recent_high_threat(threshold: int = 3, limit: int = 20) -> List[Dict]:
    """Get recent articles with high threat levels."""
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute('''
        SELECT a.title, a.url, a.source_name, a.published_date,
               an.primary_category, an.threat_level, an.summary
        FROM articles a
        JOIN analysis an ON a.id = an.article_id
        WHERE an.threat_level >= ?
        ORDER BY an.analyzed_date DESC
        LIMIT ?
    ''', (threshold, limit))

    articles = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return articles


def get_translation_flagged(limit: int = 20) -> List[Dict]:
    """Get articles flagged as potentially translated/foreign origin."""
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute('''
        SELECT a.title, a.url, a.source_name, a.published_date,
               an.primary_category, an.suspected_source_language,
               an.language_markers, an.summary
        FROM articles a
        JOIN analysis an ON a.id = an.article_id
        WHERE an.translation_detected = 1
        ORDER BY an.analyzed_date DESC
        LIMIT ?
    ''', (limit,))

    articles = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return articles


def get_wedge_narratives(limit: int = 20) -> List[Dict]:
    """Get articles flagged as alliance wedge narratives."""
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute('''
        SELECT a.title, a.url, a.source_name, a.published_date,
               an.primary_category, an.wedge_target_relationship,
               an.wedge_technique, an.summary
        FROM articles a
        JOIN analysis an ON a.id = an.article_id
        WHERE an.wedge_narrative_detected = 1
        ORDER BY an.analyzed_date DESC
        LIMIT ?
    ''', (limit,))

    articles = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return articles


def get_wedge_stats() -> Dict:
    """Get statistics on alliance wedge narratives."""
    conn = get_connection()
    cursor = conn.cursor()

    stats = {}

    cursor.execute('SELECT COUNT(*) FROM analysis WHERE wedge_narrative_detected = 1')
    stats['total_wedge_narratives'] = cursor.fetchone()[0]

    # By target relationship
    cursor.execute('''
        SELECT wedge_target_relationship, COUNT(*) as count
        FROM analysis
        WHERE wedge_narrative_detected = 1 AND wedge_target_relationship IS NOT NULL
        GROUP BY wedge_target_relationship
        ORDER BY count DESC
    ''')
    stats['by_relationship'] = {row[0]: row[1] for row in cursor.fetchall()}

    # By technique
    cursor.execute('''
        SELECT wedge_technique, COUNT(*) as count
        FROM analysis
        WHERE wedge_narrative_detected = 1 AND wedge_technique IS NOT NULL
        GROUP BY wedge_technique
        ORDER BY count DESC
    ''')
    stats['by_technique'] = {row[0]: row[1] for row in cursor.fetchall()}

    conn.close()
    return stats


def get_key_figure_mentions(figure_name: str, limit: int = 20) -> List[Dict]:
    """Get articles mentioning a specific key figure."""
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Search in the key_figures_mentioned JSON field
    cursor.execute('''
        SELECT a.title, a.url, a.source_name, a.published_date,
               an.primary_category, an.key_figures_mentioned, an.summary
        FROM articles a
        JOIN analysis an ON a.id = an.article_id
        WHERE an.key_figures_mentioned LIKE ?
        ORDER BY an.analyzed_date DESC
        LIMIT ?
    ''', (f'%{figure_name}%', limit))

    articles = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return articles


def get_stats() -> Dict:
    """Get overall database statistics."""
    conn = get_connection()
    cursor = conn.cursor()

    stats = {}

    cursor.execute('SELECT COUNT(*) FROM articles')
    stats['total_articles'] = cursor.fetchone()[0]

    cursor.execute('SELECT COUNT(*) FROM analysis')
    stats['analyzed_articles'] = cursor.fetchone()[0]

    cursor.execute('SELECT COUNT(DISTINCT source_name) FROM articles')
    stats['unique_sources'] = cursor.fetchone()[0]

    cursor.execute('SELECT MIN(collected_date), MAX(collected_date) FROM articles')
    row = cursor.fetchone()
    stats['date_range'] = {'earliest': row[0], 'latest': row[1]}

    # Translation/foreign origin stats
    cursor.execute('SELECT COUNT(*) FROM analysis WHERE translation_detected = 1')
    stats['translation_flagged'] = cursor.fetchone()[0]

    cursor.execute('''
        SELECT suspected_source_language, COUNT(*) as count
        FROM analysis
        WHERE translation_detected = 1 AND suspected_source_language IS NOT NULL
        GROUP BY suspected_source_language
    ''')
    stats['flagged_by_language'] = {row[0]: row[1] for row in cursor.fetchall()}

    # Alliance wedge narrative stats
    cursor.execute('SELECT COUNT(*) FROM analysis WHERE wedge_narrative_detected = 1')
    stats['wedge_narratives_flagged'] = cursor.fetchone()[0]

    cursor.execute('''
        SELECT wedge_target_relationship, COUNT(*) as count
        FROM analysis
        WHERE wedge_narrative_detected = 1 AND wedge_target_relationship IS NOT NULL
        GROUP BY wedge_target_relationship
        ORDER BY count DESC
    ''')
    stats['wedge_by_relationship'] = {row[0]: row[1] for row in cursor.fetchall()}

    # Content by language
    cursor.execute('''
        SELECT content_language, COUNT(*) as count
        FROM analysis
        WHERE content_language IS NOT NULL
        GROUP BY content_language
        ORDER BY count DESC
    ''')
    stats['by_language'] = {row[0]: row[1] for row in cursor.fetchall()}

    conn.close()

    return stats


# =========================================================================
# EVENT STORAGE AND RETRIEVAL FUNCTIONS
# =========================================================================

def store_event(event_type: str, event_data: Dict, type_specific_data: Dict = None) -> Optional[int]:
    """
    Store an event and its type-specific data.

    Args:
        event_type: One of 'drone', 'shadow_fleet', 'cyber', 'diplomatic'
        event_data: Common event fields (date, location, severity, etc.)
        type_specific_data: Type-specific fields for the detail table

    Returns:
        The event ID or None on error
    """
    conn = get_connection()
    cursor = conn.cursor()

    try:
        # Insert into main events table
        cursor.execute('''
            INSERT INTO events
            (event_type, event_date, event_time, location_text, latitude, longitude,
             country, region, severity, confidence, verified, source_type, source_name,
             source_url, source_article_id, summary, raw_data)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            event_type,
            event_data.get('event_date'),
            event_data.get('event_time'),
            event_data.get('location_text'),
            event_data.get('latitude'),
            event_data.get('longitude'),
            event_data.get('country'),
            event_data.get('region'),
            event_data.get('severity', 1),
            event_data.get('confidence', 0.5),
            1 if event_data.get('verified') else 0,
            event_data.get('source_type', 'manual'),
            event_data.get('source_name'),
            event_data.get('source_url'),
            event_data.get('source_article_id'),
            event_data.get('summary'),
            json.dumps(event_data) if event_data else None
        ))

        event_id = cursor.lastrowid

        # Insert type-specific data if provided
        if type_specific_data and event_id:
            if event_type == 'drone':
                cursor.execute('''
                    INSERT INTO drone_events
                    (event_id, drone_type, estimated_size, flight_pattern, duration_minutes,
                     altitude_feet, nearest_sensitive_site, site_type, distance_km,
                     official_response, scramble_occurred, notam_issued, adsb_tracked, adsb_data)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    event_id,
                    type_specific_data.get('drone_type'),
                    type_specific_data.get('estimated_size'),
                    type_specific_data.get('flight_pattern'),
                    type_specific_data.get('duration_minutes'),
                    type_specific_data.get('altitude_feet'),
                    type_specific_data.get('nearest_sensitive_site'),
                    type_specific_data.get('site_type'),
                    type_specific_data.get('distance_km'),
                    type_specific_data.get('official_response'),
                    1 if type_specific_data.get('scramble_occurred') else 0,
                    1 if type_specific_data.get('notam_issued') else 0,
                    1 if type_specific_data.get('adsb_tracked') else 0,
                    json.dumps(type_specific_data.get('adsb_data')) if type_specific_data.get('adsb_data') else None
                ))

            elif event_type == 'shadow_fleet':
                cursor.execute('''
                    INSERT INTO shadow_fleet_events
                    (event_id, vessel_name, vessel_imo, vessel_mmsi, vessel_flag, vessel_type,
                     vessel_age_years, activity_type, ais_status, on_sanctions_list,
                     sanctions_list_name, owner_entity, beneficial_owner, cargo_type,
                     cargo_origin, cargo_destination, insurance_status, classification_society)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    event_id,
                    type_specific_data.get('vessel_name'),
                    type_specific_data.get('vessel_imo'),
                    type_specific_data.get('vessel_mmsi'),
                    type_specific_data.get('vessel_flag'),
                    type_specific_data.get('vessel_type'),
                    type_specific_data.get('vessel_age_years'),
                    type_specific_data.get('activity_type'),
                    type_specific_data.get('ais_status'),
                    1 if type_specific_data.get('on_sanctions_list') else 0,
                    type_specific_data.get('sanctions_list_name'),
                    type_specific_data.get('owner_entity'),
                    type_specific_data.get('beneficial_owner'),
                    type_specific_data.get('cargo_type'),
                    type_specific_data.get('cargo_origin'),
                    type_specific_data.get('cargo_destination'),
                    type_specific_data.get('insurance_status'),
                    type_specific_data.get('classification_society')
                ))

            elif event_type == 'cyber':
                cursor.execute('''
                    INSERT INTO cyber_events
                    (event_id, attack_type, target_sector, target_organization, source_ips,
                     source_asns, source_countries, ttps, iocs, attributed_actor,
                     attribution_confidence, attribution_source, successful,
                     impact_description, advisory_ids, cve_ids)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    event_id,
                    type_specific_data.get('attack_type'),
                    type_specific_data.get('target_sector'),
                    type_specific_data.get('target_organization'),
                    json.dumps(type_specific_data.get('source_ips', [])),
                    json.dumps(type_specific_data.get('source_asns', [])),
                    json.dumps(type_specific_data.get('source_countries', [])),
                    json.dumps(type_specific_data.get('ttps', [])),
                    json.dumps(type_specific_data.get('iocs', [])),
                    type_specific_data.get('attributed_actor'),
                    type_specific_data.get('attribution_confidence'),
                    type_specific_data.get('attribution_source'),
                    1 if type_specific_data.get('successful') else 0,
                    type_specific_data.get('impact_description'),
                    json.dumps(type_specific_data.get('advisory_ids', [])),
                    json.dumps(type_specific_data.get('cve_ids', []))
                ))

            elif event_type == 'diplomatic':
                cursor.execute('''
                    INSERT INTO diplomatic_events
                    (event_id, initiating_country, target_country, third_parties,
                     diplomatic_action, personnel_involved, num_personnel,
                     organizations_involved, stated_reason, underlying_issue,
                     response_action, response_date, escalation_level, related_event_ids)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    event_id,
                    type_specific_data.get('initiating_country'),
                    type_specific_data.get('target_country'),
                    json.dumps(type_specific_data.get('third_parties', [])),
                    type_specific_data.get('diplomatic_action'),
                    json.dumps(type_specific_data.get('personnel_involved', [])),
                    type_specific_data.get('num_personnel'),
                    json.dumps(type_specific_data.get('organizations_involved', [])),
                    type_specific_data.get('stated_reason'),
                    type_specific_data.get('underlying_issue'),
                    type_specific_data.get('response_action'),
                    type_specific_data.get('response_date'),
                    type_specific_data.get('escalation_level'),
                    json.dumps(type_specific_data.get('related_event_ids', []))
                ))

        conn.commit()
        return event_id

    except sqlite3.Error as e:
        print(f"Error storing event: {e}")
        conn.rollback()
        return None
    finally:
        conn.close()


def store_event_entities(event_id: int, entities: List[Dict]) -> int:
    """Store entities associated with an event."""
    conn = get_connection()
    cursor = conn.cursor()

    stored = 0
    for entity in entities:
        try:
            cursor.execute('''
                INSERT INTO event_entities (event_id, entity_type, entity_name, role)
                VALUES (?, ?, ?, ?)
            ''', (
                event_id,
                entity.get('type'),
                entity.get('name'),
                entity.get('role')
            ))
            stored += 1
        except sqlite3.Error as e:
            print(f"Error storing entity: {e}")

    conn.commit()
    conn.close()
    return stored


def get_events_by_type(
    event_type: str = None,
    start_date: str = None,
    end_date: str = None,
    country: str = None,
    min_severity: int = 1,
    limit: int = 100
) -> List[Dict]:
    """
    Retrieve events with optional filtering.

    Args:
        event_type: Filter by type ('drone', 'shadow_fleet', 'cyber', 'diplomatic')
        start_date: Filter events on or after this date (YYYY-MM-DD)
        end_date: Filter events on or before this date (YYYY-MM-DD)
        country: Filter by country
        min_severity: Minimum severity level (1-5)
        limit: Maximum results to return

    Returns:
        List of event dictionaries with type-specific data joined
    """
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Build query dynamically
    query = 'SELECT * FROM events WHERE severity >= ?'
    params = [min_severity]

    if event_type:
        query += ' AND event_type = ?'
        params.append(event_type)

    if start_date:
        query += ' AND event_date >= ?'
        params.append(start_date)

    if end_date:
        query += ' AND event_date <= ?'
        params.append(end_date)

    if country:
        query += ' AND country = ?'
        params.append(country)

    query += ' ORDER BY event_date DESC, created_date DESC LIMIT ?'
    params.append(limit)

    cursor.execute(query, params)
    events = [dict(row) for row in cursor.fetchall()]

    # Fetch type-specific data for each event
    for event in events:
        event_id = event['id']
        etype = event['event_type']

        if etype == 'drone':
            cursor.execute('SELECT * FROM drone_events WHERE event_id = ?', (event_id,))
        elif etype == 'shadow_fleet':
            cursor.execute('SELECT * FROM shadow_fleet_events WHERE event_id = ?', (event_id,))
        elif etype == 'cyber':
            cursor.execute('SELECT * FROM cyber_events WHERE event_id = ?', (event_id,))
        elif etype == 'diplomatic':
            cursor.execute('SELECT * FROM diplomatic_events WHERE event_id = ?', (event_id,))
        else:
            continue

        detail_row = cursor.fetchone()
        if detail_row:
            event['details'] = dict(detail_row)

    conn.close()
    return events


def get_events_near_location(
    latitude: float,
    longitude: float,
    radius_km: float = 100.0,
    event_type: str = None,
    days_back: int = 30
) -> List[Dict]:
    """
    Get events within a radius of a location.
    Uses simple Euclidean approximation (accurate enough for correlation).

    1 degree latitude ≈ 111 km
    1 degree longitude ≈ 111 km * cos(latitude)
    """
    import math

    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Convert radius to approximate degrees
    lat_range = radius_km / 111.0
    lon_range = radius_km / (111.0 * math.cos(math.radians(latitude)))

    query = '''
        SELECT * FROM events
        WHERE latitude IS NOT NULL AND longitude IS NOT NULL
        AND latitude BETWEEN ? AND ?
        AND longitude BETWEEN ? AND ?
        AND event_date >= DATE('now', ?)
    '''
    params = [
        latitude - lat_range, latitude + lat_range,
        longitude - lon_range, longitude + lon_range,
        f'-{days_back} days'
    ]

    if event_type:
        query += ' AND event_type = ?'
        params.append(event_type)

    query += ' ORDER BY event_date DESC'

    cursor.execute(query, params)
    events = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return events


def get_event_by_id(event_id: int) -> Optional[Dict]:
    """Get a single event by ID with its type-specific details."""
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute('SELECT * FROM events WHERE id = ?', (event_id,))
    row = cursor.fetchone()

    if not row:
        conn.close()
        return None

    event = dict(row)
    etype = event['event_type']

    # Fetch type-specific details
    if etype == 'drone':
        cursor.execute('SELECT * FROM drone_events WHERE event_id = ?', (event_id,))
    elif etype == 'shadow_fleet':
        cursor.execute('SELECT * FROM shadow_fleet_events WHERE event_id = ?', (event_id,))
    elif etype == 'cyber':
        cursor.execute('SELECT * FROM cyber_events WHERE event_id = ?', (event_id,))
    elif etype == 'diplomatic':
        cursor.execute('SELECT * FROM diplomatic_events WHERE event_id = ?', (event_id,))

    detail_row = cursor.fetchone()
    if detail_row:
        event['details'] = dict(detail_row)

    # Fetch associated entities
    cursor.execute('SELECT * FROM event_entities WHERE event_id = ?', (event_id,))
    event['entities'] = [dict(row) for row in cursor.fetchall()]

    conn.close()
    return event


def store_correlation(event_id: int, correlation_data: Dict) -> Optional[int]:
    """Store correlation analysis results for an event."""
    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute('''
            INSERT INTO event_narrative_correlations
            (event_id, window_start, window_end, window_type, total_articles,
             relevant_articles, category_counts, temporal_score, geographic_score,
             entity_score, combined_score, narrative_spike_detected, spike_magnitude,
             preparation_pattern_detected, matched_article_ids, algorithm_version)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            event_id,
            correlation_data.get('window_start'),
            correlation_data.get('window_end'),
            correlation_data.get('window_type'),
            correlation_data.get('total_articles', 0),
            correlation_data.get('relevant_articles', 0),
            json.dumps(correlation_data.get('category_counts', {})),
            correlation_data.get('temporal_score', 0.0),
            correlation_data.get('geographic_score', 0.0),
            correlation_data.get('entity_score', 0.0),
            correlation_data.get('combined_score', 0.0),
            1 if correlation_data.get('narrative_spike_detected') else 0,
            correlation_data.get('spike_magnitude', 0.0),
            1 if correlation_data.get('preparation_pattern_detected') else 0,
            json.dumps(correlation_data.get('matched_article_ids', [])),
            correlation_data.get('algorithm_version', '1.0')
        ))

        conn.commit()
        return cursor.lastrowid

    except sqlite3.Error as e:
        print(f"Error storing correlation: {e}")
        return None
    finally:
        conn.close()


def get_correlations_for_event(event_id: int) -> List[Dict]:
    """Get all correlation results for an event."""
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute('''
        SELECT * FROM event_narrative_correlations
        WHERE event_id = ?
        ORDER BY computed_date DESC
    ''', (event_id,))

    correlations = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return correlations


def get_high_correlation_events(min_score: float = 0.5, limit: int = 20) -> List[Dict]:
    """Get events with high narrative correlation scores."""
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute('''
        SELECT e.*, c.combined_score, c.narrative_spike_detected,
               c.preparation_pattern_detected, c.window_type
        FROM events e
        JOIN event_narrative_correlations c ON e.id = c.event_id
        WHERE c.combined_score >= ?
        ORDER BY c.combined_score DESC
        LIMIT ?
    ''', (min_score, limit))

    events = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return events


def get_event_stats() -> Dict:
    """Get statistics about events in the database."""
    conn = get_connection()
    cursor = conn.cursor()

    stats = {}

    # Total events by type
    cursor.execute('''
        SELECT event_type, COUNT(*) as count
        FROM events
        GROUP BY event_type
    ''')
    stats['by_type'] = {row[0]: row[1] for row in cursor.fetchall()}
    stats['total_events'] = sum(stats['by_type'].values())

    # Events by severity
    cursor.execute('''
        SELECT severity, COUNT(*) as count
        FROM events
        GROUP BY severity
        ORDER BY severity
    ''')
    stats['by_severity'] = {row[0]: row[1] for row in cursor.fetchall()}

    # Events by country
    cursor.execute('''
        SELECT country, COUNT(*) as count
        FROM events
        WHERE country IS NOT NULL
        GROUP BY country
        ORDER BY count DESC
        LIMIT 10
    ''')
    stats['by_country'] = {row[0]: row[1] for row in cursor.fetchall()}

    # Date range
    cursor.execute('SELECT MIN(event_date), MAX(event_date) FROM events')
    row = cursor.fetchone()
    stats['date_range'] = {'earliest': row[0], 'latest': row[1]}

    # Events with correlations
    cursor.execute('SELECT COUNT(DISTINCT event_id) FROM event_narrative_correlations')
    stats['events_with_correlations'] = cursor.fetchone()[0]

    # High correlation events
    cursor.execute('''
        SELECT COUNT(*) FROM event_narrative_correlations
        WHERE combined_score >= 0.5
    ''')
    stats['high_correlation_count'] = cursor.fetchone()[0]

    # Preparation patterns detected
    cursor.execute('''
        SELECT COUNT(*) FROM event_narrative_correlations
        WHERE preparation_pattern_detected = 1
    ''')
    stats['preparation_patterns_detected'] = cursor.fetchone()[0]

    conn.close()
    return stats


def get_events_for_map(
    days_back: int = 30,
    event_types: List[str] = None,
    min_severity: int = 1
) -> List[Dict]:
    """
    Get events with location data for map visualization.
    Returns events with lat/lon coordinates.
    """
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    query = '''
        SELECT id, event_type, event_date, location_text, latitude, longitude,
               country, severity, summary
        FROM events
        WHERE latitude IS NOT NULL AND longitude IS NOT NULL
        AND severity >= ?
        AND event_date >= DATE('now', ?)
    '''
    params = [min_severity, f'-{days_back} days']

    if event_types:
        placeholders = ','.join('?' * len(event_types))
        query += f' AND event_type IN ({placeholders})'
        params.extend(event_types)

    query += ' ORDER BY event_date DESC'

    cursor.execute(query, params)
    events = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return events


if __name__ == "__main__":
    # Run this file directly to initialize the database
    init_database()
    print("Database ready!")
    print(f"Stats: {get_stats()}")
