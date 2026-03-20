"""
Main dashboard routes.
"""

from datetime import datetime
from flask import Blueprint, render_template, request

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from reporting.dashboard_generator import (
    get_narrative_activity,
    calculate_threat_level,
    generate_briefing_content,
    convert_markdown_to_html,
    DOMAIN_COLORS,
    DOMAIN_LABELS,
)
from storage.database import get_stats, get_event_stats
from web.queries import get_recent_articles_with_analysis

dashboard_bp = Blueprint('dashboard', __name__)


@dashboard_bp.route('/')
def index():
    """Main dashboard page."""
    days_back = request.args.get('days', 7, type=int)
    date = request.args.get('date', datetime.now().strftime('%Y-%m-%d'))

    # Gather all dashboard data
    activity = get_narrative_activity(days_back)
    threat_level, threat_color = calculate_threat_level(activity)

    # Stats
    db_stats = get_stats()
    event_stats = get_event_stats()

    # Domain breakdown (sorted by count)
    sorted_domains = sorted(activity.items(), key=lambda x: x[1]['count'], reverse=True)
    domain_rows = []
    for domain, data in sorted_domains:
        if data['count'] == 0:
            continue
        domain_rows.append({
            'domain': domain,
            'label': DOMAIN_LABELS.get(domain, domain),
            'color': DOMAIN_COLORS.get(domain, '#666'),
            'count': data['count'],
            'avg_threat': data['avg_threat'],
        })

    # Totals
    total_articles = sum(d['count'] for d in activity.values())
    active_domains = len([d for d in activity.values() if d['count'] > 0])

    # Recent articles
    recent_articles = get_recent_articles_with_analysis(limit=10, days_back=days_back)

    # Briefing content
    briefing_md = generate_briefing_content(date=date, days_back=days_back)
    briefing_html = convert_markdown_to_html(briefing_md)

    return render_template(
        'dashboard/index.html',
        date=date,
        days_back=days_back,
        threat_level=threat_level,
        threat_color=threat_color,
        total_articles=total_articles,
        active_domains=active_domains,
        total_events=event_stats.get('total_events', 0),
        events_by_type=event_stats.get('by_type', {}),
        domain_rows=domain_rows,
        recent_articles=recent_articles,
        briefing_html=briefing_html,
        db_stats=db_stats,
        generated_time=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    )


@dashboard_bp.route('/briefing')
def briefing():
    """Full briefing page."""
    days_back = request.args.get('days', 7, type=int)
    date = request.args.get('date', datetime.now().strftime('%Y-%m-%d'))

    briefing_md = generate_briefing_content(date=date, days_back=days_back)
    briefing_html = convert_markdown_to_html(briefing_md)

    return render_template(
        'dashboard/briefing_page.html',
        date=date,
        days_back=days_back,
        briefing_html=briefing_html,
        generated_time=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    )
