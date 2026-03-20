"""
Correlation engine for detecting relationships between
narrative activity and Phase Zero physical/cyber events.
"""

from .engine import run_correlation_analysis, CorrelationConfig

__all__ = [
    'run_correlation_analysis',
    'CorrelationConfig'
]
