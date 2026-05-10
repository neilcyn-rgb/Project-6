"""USNI News Fleet & Marine Tracker adapter.

The weekly USNI fleet tracker is a single HTML article; this v0.1 stub
delegates to rss_generic for the post-listing RSS, which exposes
headline + summary. A v0.2 task is to scrape the position table from
the article body and emit per-vessel ParsedItems.
"""
from phase_zero.ingest.adapters.rss_generic import build  # noqa: F401
