"""
Plotly chart renderers for the Gray Zone Monitor dashboard.

Each function returns an HTML partial (not a full page) suitable for
embedding via HTMX. Charts use a shared dark theme matching the dashboard.
"""

import sys
from pathlib import Path
from typing import Dict, List

sys.path.insert(0, str(Path(__file__).parent.parent))

from reporting.dashboard_generator import DOMAIN_COLORS, DOMAIN_LABELS

# Shared dark theme layout
DARK_LAYOUT = dict(
    paper_bgcolor='#16213e',
    plot_bgcolor='#0f3460',
    font=dict(color='#ccd6f6', family='system-ui, sans-serif', size=12),
    margin=dict(l=50, r=20, t=40, b=40),
    legend=dict(
        bgcolor='rgba(15, 52, 96, 0.8)',
        bordercolor='#1a4a7a',
        borderwidth=1,
        font=dict(size=11),
    ),
    xaxis=dict(gridcolor='#1a4a7a', zerolinecolor='#1a4a7a'),
    yaxis=dict(gridcolor='#1a4a7a', zerolinecolor='#1a4a7a'),
)


def render_category_trend_chart(data: List[Dict], days: int) -> str:
    """
    Render a stacked area chart of article counts by category over time.

    Args:
        data: List of dicts with 'date', 'category', 'count' keys
        days: Number of days shown (for title)

    Returns:
        Plotly HTML partial string
    """
    import plotly.graph_objects as go

    if not data:
        return '<div style="color:#8892b0; text-align:center; padding:40px;">No trend data available</div>'

    # Group data by category
    categories = {}
    for row in data:
        cat = row['category']
        if cat not in categories:
            categories[cat] = {'dates': [], 'counts': []}
        categories[cat]['dates'].append(row['date'])
        categories[cat]['counts'].append(row['count'])

    fig = go.Figure()

    # Sort categories by total count descending
    sorted_cats = sorted(categories.items(), key=lambda x: sum(x[1]['counts']), reverse=True)

    for cat, vals in sorted_cats[:10]:  # Top 10 categories
        color = DOMAIN_COLORS.get(cat, '#95a5a6')
        label = DOMAIN_LABELS.get(cat, cat.replace('_', ' ').title())

        fig.add_trace(go.Scatter(
            x=vals['dates'],
            y=vals['counts'],
            name=label,
            mode='lines',
            stackgroup='one',
            line=dict(width=0.5, color=color),
            fillcolor=color + '80',  # 50% opacity
            hovertemplate=f'{label}<br>%{{x}}: %{{y}} articles<extra></extra>',
        ))

    fig.update_layout(
        **DARK_LAYOUT,
        title=dict(text=f'Category Trends ({days}d)', font=dict(size=14, color='#64ffda')),
        xaxis_title=None,
        yaxis_title='Articles',
        hovermode='x unified',
        showlegend=True,
        legend=dict(**DARK_LAYOUT['legend'], orientation='h', y=-0.15),
        height=350,
    )

    return fig.to_html(full_html=False, include_plotlyjs='cdn', config={'displayModeBar': False})


def render_threat_timeline_chart(data: List[Dict], days: int) -> str:
    """
    Render a line chart showing average and max threat levels over time.

    Args:
        data: List of dicts with 'date', 'avg_threat', 'max_threat', 'article_count'
        days: Number of days shown

    Returns:
        Plotly HTML partial string
    """
    import plotly.graph_objects as go

    if not data:
        return '<div style="color:#8892b0; text-align:center; padding:40px;">No threat data available</div>'

    dates = [d['date'] for d in data]
    avg_threats = [d['avg_threat'] for d in data]
    max_threats = [d['max_threat'] for d in data]

    fig = go.Figure()

    # Red zone (>3.5)
    fig.add_hrect(y0=3.5, y1=5, fillcolor='rgba(231,76,60,0.1)',
                  line_width=0, annotation_text='High', annotation_position='top left',
                  annotation_font_color='#e74c3c')
    # Orange zone (2.5-3.5)
    fig.add_hrect(y0=2.5, y1=3.5, fillcolor='rgba(230,126,34,0.08)',
                  line_width=0, annotation_text='Elevated', annotation_position='top left',
                  annotation_font_color='#e67e22')
    # Green zone (<2.5)
    fig.add_hrect(y0=0, y1=2.5, fillcolor='rgba(39,174,96,0.05)',
                  line_width=0)

    fig.add_trace(go.Scatter(
        x=dates, y=max_threats,
        name='Max Threat',
        line=dict(color='#e74c3c', width=1, dash='dot'),
        hovertemplate='Max: %{y:.1f}<extra></extra>',
    ))

    fig.add_trace(go.Scatter(
        x=dates, y=avg_threats,
        name='Avg Threat',
        line=dict(color='#64ffda', width=2),
        fill='tozeroy',
        fillcolor='rgba(100, 255, 218, 0.1)',
        hovertemplate='Avg: %{y:.1f}<extra></extra>',
    ))

    fig.update_layout(
        **DARK_LAYOUT,
        title=dict(text=f'Threat Level Timeline ({days}d)', font=dict(size=14, color='#64ffda')),
        yaxis=dict(**DARK_LAYOUT['yaxis'], range=[0, 5.2], dtick=1, title='Threat Level'),
        xaxis_title=None,
        hovermode='x unified',
        height=350,
        legend=dict(**DARK_LAYOUT['legend'], x=1, xanchor='right', y=1),
    )

    return fig.to_html(full_html=False, include_plotlyjs='cdn', config={'displayModeBar': False})


def render_domain_breakdown_chart(activity: Dict) -> str:
    """
    Render a horizontal bar chart of articles by domain.

    Args:
        activity: Dict from get_narrative_activity() — {domain: {count, avg_threat, ...}}

    Returns:
        Plotly HTML partial string
    """
    import plotly.graph_objects as go

    if not activity:
        return '<div style="color:#8892b0; text-align:center; padding:40px;">No domain data available</div>'

    # Sort by count, filter out zero
    sorted_domains = sorted(
        [(k, v) for k, v in activity.items() if v.get('count', 0) > 0],
        key=lambda x: x[1]['count'],
    )

    labels = [DOMAIN_LABELS.get(d, d.replace('_', ' ').title()) for d, _ in sorted_domains]
    counts = [v['count'] for _, v in sorted_domains]
    colors = [DOMAIN_COLORS.get(d, '#95a5a6') for d, _ in sorted_domains]

    fig = go.Figure()

    fig.add_trace(go.Bar(
        x=counts,
        y=labels,
        orientation='h',
        marker=dict(color=colors, line=dict(width=0)),
        hovertemplate='%{y}: %{x} articles<extra></extra>',
    ))

    fig.update_layout(
        **DARK_LAYOUT,
        title=dict(text='Domain Breakdown', font=dict(size=14, color='#64ffda')),
        xaxis_title='Articles',
        yaxis=dict(**DARK_LAYOUT['yaxis'], automargin=True),
        showlegend=False,
        height=350,
        margin=dict(l=180, r=20, t=40, b=40),
    )

    return fig.to_html(full_html=False, include_plotlyjs='cdn', config={'displayModeBar': False})
