"""
API routes for HTMX partial updates and JSON data.
"""

from flask import Blueprint, request, render_template, jsonify

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from web.queries import (
    get_recent_articles_with_analysis,
    get_category_trend,
    get_daily_threat_levels,
    get_article_count,
)
from reporting.dashboard_generator import (
    get_narrative_activity,
    calculate_threat_level,
    DOMAIN_COLORS,
    DOMAIN_LABELS,
)
from storage.database import get_stats, get_event_stats

api_bp = Blueprint('api', __name__)


@api_bp.route('/articles')
def articles():
    """Get paginated articles list (returns HTML partial for HTMX)."""
    page = request.args.get('page', 1, type=int)
    days_back = request.args.get('days', 7, type=int)
    category = request.args.get('category', 'all')
    min_threat = request.args.get('min_threat', 0, type=int)
    per_page = 10
    offset = (page - 1) * per_page

    articles = get_recent_articles_with_analysis(
        limit=per_page,
        offset=offset,
        category=category,
        days_back=days_back,
        min_threat=min_threat,
    )
    total = get_article_count(days_back=days_back, category=category)
    has_more = offset + per_page < total

    return render_template(
        'partials/article_list.html',
        articles=articles,
        page=page,
        has_more=has_more,
        days_back=days_back,
        category=category,
        min_threat=min_threat,
        domain_colors=DOMAIN_COLORS,
        domain_labels=DOMAIN_LABELS,
    )


@api_bp.route('/stats')
def stats():
    """Get current stats (returns HTML partial for HTMX refresh)."""
    days_back = request.args.get('days', 7, type=int)

    activity = get_narrative_activity(days_back)
    threat_level, threat_color = calculate_threat_level(activity)
    total_articles = sum(d['count'] for d in activity.values())
    active_domains = len([d for d in activity.values() if d['count'] > 0])
    event_stats = get_event_stats()

    return render_template(
        'partials/stats_panel.html',
        threat_level=threat_level,
        threat_color=threat_color,
        total_articles=total_articles,
        active_domains=active_domains,
        total_events=event_stats.get('total_events', 0),
    )


@api_bp.route('/trends')
def trends():
    """Get trend data as JSON for Plotly charts."""
    days = request.args.get('days', 30, type=int)

    category_data = get_category_trend(days)
    threat_data = get_daily_threat_levels(days)

    return jsonify({
        'categories': category_data,
        'threat_levels': threat_data,
    })


@api_bp.route('/chart/category-trends')
def chart_category_trends():
    """Return a Plotly category trend chart as an HTML partial."""
    days = request.args.get('days', 30, type=int)
    from web.charts import render_category_trend_chart
    data = get_category_trend(days)
    return render_category_trend_chart(data, days)


@api_bp.route('/chart/threat-timeline')
def chart_threat_timeline():
    """Return a Plotly threat timeline chart as an HTML partial."""
    days = request.args.get('days', 30, type=int)
    from web.charts import render_threat_timeline_chart
    data = get_daily_threat_levels(days)
    return render_threat_timeline_chart(data, days)


@api_bp.route('/chart/domain-breakdown')
def chart_domain_breakdown():
    """Return a Plotly domain breakdown chart as an HTML partial."""
    days = request.args.get('days', 7, type=int)
    from web.charts import render_domain_breakdown_chart
    activity = get_narrative_activity(days)
    return render_domain_breakdown_chart(activity)
