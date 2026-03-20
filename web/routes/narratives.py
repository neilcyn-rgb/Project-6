"""
Narrative event routes — filterable article/analysis list and drill-down detail pages.

Mirrors the events.py pattern: clickable rows in a list view lead to
a full detail page showing the Claude analysis, threat assessment,
wedge narrative info, key figures, related articles, and source link.
"""

from datetime import datetime
from flask import Blueprint, render_template, request, abort

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from reporting.dashboard_generator import DOMAIN_COLORS, DOMAIN_LABELS
from web.queries import get_db

narratives_bp = Blueprint('narratives', __name__)


def get_narrative_events(
    category: str = None,
    days_back: int = 7,
    min_threat: int = 0,
    source_type: str = None,
    language: str = None,
    wedge_only: bool = False,
    search: str = None,
    limit: int = 50,
    offset: int = 0,
):
    """Get analyzed articles with full analysis data, with filtering."""
    conn = get_db()
    cursor = conn.cursor()

    query = '''
        SELECT a.id, a.title, a.url, a.source_name, a.source_type,
               a.published_date, a.collected_date, a.language, a.content,
               an.id as analysis_id,
               an.primary_category, an.secondary_categories,
               an.threat_level, an.sentiment, an.confidence_score,
               an.summary, an.entities_mentioned, an.attribution,
               an.coordination_score,
               an.translation_detected, an.suspected_source_language,
               an.language_markers,
               an.wedge_narrative_detected, an.wedge_target_relationship,
               an.wedge_technique,
               an.key_figures_mentioned,
               an.content_language, an.english_summary,
               an.full_analysis, an.analyzed_date
        FROM articles a
        JOIN analysis an ON a.id = an.article_id
        WHERE an.analyzed_date >= DATE('now', ?)
    '''
    params = [f'-{days_back} days']

    if category and category != 'all':
        query += ' AND an.primary_category = ?'
        params.append(category)

    if min_threat > 0:
        query += ' AND an.threat_level >= ?'
        params.append(min_threat)

    if source_type and source_type != 'all':
        query += ' AND a.source_type = ?'
        params.append(source_type)

    if language and language != 'all':
        query += ' AND a.language = ?'
        params.append(language)

    if wedge_only:
        query += ' AND an.wedge_narrative_detected = 1'

    if search:
        query += ' AND (a.title LIKE ? OR an.summary LIKE ?)'
        params.extend([f'%{search}%', f'%{search}%'])

    query += ' ORDER BY a.collected_date DESC LIMIT ? OFFSET ?'
    params.extend([limit, offset])

    cursor.execute(query, params)
    articles = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return articles


def get_narrative_event_by_id(article_id: int):
    """Get a single article with full analysis data."""
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT a.id, a.title, a.url, a.source_name, a.source_type,
               a.published_date, a.collected_date, a.language, a.content,
               an.id as analysis_id,
               an.primary_category, an.secondary_categories,
               an.threat_level, an.sentiment, an.confidence_score,
               an.summary, an.entities_mentioned, an.attribution,
               an.coordination_score,
               an.translation_detected, an.suspected_source_language,
               an.language_markers,
               an.wedge_narrative_detected, an.wedge_target_relationship,
               an.wedge_technique,
               an.key_figures_mentioned,
               an.content_language, an.english_summary,
               an.full_analysis, an.analyzed_date
        FROM articles a
        JOIN analysis an ON a.id = an.article_id
        WHERE a.id = ?
    ''', (article_id,))

    row = cursor.fetchone()
    if not row:
        conn.close()
        return None

    article = dict(row)
    conn.close()
    return article


def get_related_narratives(article_id: int, category: str, days_back: int = 7, limit: int = 10):
    """Get articles in the same category as the given article, for context."""
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT a.id, a.title, a.source_name, a.published_date,
               an.primary_category, an.threat_level, an.summary,
               an.wedge_narrative_detected
        FROM articles a
        JOIN analysis an ON a.id = an.article_id
        WHERE an.primary_category = ?
        AND a.id != ?
        AND an.analyzed_date >= DATE('now', ?)
        ORDER BY an.threat_level DESC, a.collected_date DESC
        LIMIT ?
    ''', (category, article_id, f'-{days_back} days', limit))

    articles = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return articles


def get_narrative_count(category: str = None, days_back: int = 7, min_threat: int = 0,
                        wedge_only: bool = False, search: str = None):
    """Get total count for pagination."""
    conn = get_db()
    cursor = conn.cursor()

    query = '''
        SELECT COUNT(*)
        FROM articles a
        JOIN analysis an ON a.id = an.article_id
        WHERE an.analyzed_date >= DATE('now', ?)
    '''
    params = [f'-{days_back} days']

    if category and category != 'all':
        query += ' AND an.primary_category = ?'
        params.append(category)
    if min_threat > 0:
        query += ' AND an.threat_level >= ?'
        params.append(min_threat)
    if wedge_only:
        query += ' AND an.wedge_narrative_detected = 1'
    if search:
        query += ' AND (a.title LIKE ? OR an.summary LIKE ?)'
        params.extend([f'%{search}%', f'%{search}%'])

    cursor.execute(query, params)
    count = cursor.fetchone()[0]
    conn.close()
    return count


@narratives_bp.route('/narratives')
def narrative_list():
    """Filterable, paginated narrative events list."""
    category = request.args.get('category', None)
    min_threat = request.args.get('threat', 0, type=int)
    days_back = request.args.get('days', 7, type=int)
    source_type = request.args.get('source', None)
    language = request.args.get('lang', None)
    wedge_only = request.args.get('wedge', '0') == '1'
    search = request.args.get('q', None)
    page = request.args.get('page', 1, type=int)
    per_page = 25
    offset = (page - 1) * per_page

    articles = get_narrative_events(
        category=category,
        days_back=days_back,
        min_threat=min_threat,
        source_type=source_type,
        language=language,
        wedge_only=wedge_only,
        search=search,
        limit=per_page,
        offset=offset,
    )

    total = get_narrative_count(
        category=category, days_back=days_back, min_threat=min_threat,
        wedge_only=wedge_only, search=search,
    )
    has_more = offset + per_page < total

    return render_template(
        'narratives/list.html',
        articles=articles,
        page=page,
        has_more=has_more,
        total=total,
        days_back=days_back,
        category=category or '',
        min_threat=min_threat,
        source_type=source_type or '',
        language=language or '',
        wedge_only=wedge_only,
        search=search or '',
        domain_colors=DOMAIN_COLORS,
        domain_labels=DOMAIN_LABELS,
        generated_time=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        threat_level='',
        threat_color='#666',
    )


@narratives_bp.route('/narrative/<int:article_id>')
def narrative_detail(article_id):
    """Full narrative event detail page with analysis breakdown."""
    article = get_narrative_event_by_id(article_id)
    if not article:
        abort(404)

    days_back = request.args.get('days', 7, type=int)

    # Parse JSON fields safely
    import json

    entities = []
    if article.get('entities_mentioned'):
        try:
            entities = json.loads(article['entities_mentioned']) if isinstance(
                article['entities_mentioned'], str) else article['entities_mentioned']
        except (json.JSONDecodeError, TypeError):
            entities = []

    key_figures = []
    if article.get('key_figures_mentioned'):
        try:
            key_figures = json.loads(article['key_figures_mentioned']) if isinstance(
                article['key_figures_mentioned'], str) else article['key_figures_mentioned']
        except (json.JSONDecodeError, TypeError):
            key_figures = []

    secondary_categories = []
    if article.get('secondary_categories'):
        try:
            secondary_categories = json.loads(article['secondary_categories']) if isinstance(
                article['secondary_categories'], str) else article['secondary_categories']
        except (json.JSONDecodeError, TypeError):
            secondary_categories = []

    language_markers = []
    if article.get('language_markers'):
        try:
            language_markers = json.loads(article['language_markers']) if isinstance(
                article['language_markers'], str) else article['language_markers']
        except (json.JSONDecodeError, TypeError):
            language_markers = []

    # Get related articles in same category
    related = get_related_narratives(
        article_id,
        article.get('primary_category', 'other'),
        days_back=days_back,
    )

    return render_template(
        'narratives/detail.html',
        article=article,
        entities=entities,
        key_figures=key_figures,
        secondary_categories=secondary_categories,
        language_markers=language_markers,
        related=related,
        days_back=days_back,
        domain_colors=DOMAIN_COLORS,
        domain_labels=DOMAIN_LABELS,
        generated_time=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        threat_level='',
        threat_color='#666',
    )
