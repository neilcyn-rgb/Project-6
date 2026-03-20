"""
Configuration settings for the Narrative Mapping System.

IMPORTANT: Create a .env file in the project root with your API keys:
    ANTHROPIC_API_KEY=your_key_here

Never commit API keys to git!
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Project paths
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_DIR = PROJECT_ROOT / "output"
REPORTS_DIR = OUTPUT_DIR / "reports"
CONFIG_DIR = PROJECT_ROOT / "config"

# Ensure directories exist
DATA_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)
REPORTS_DIR.mkdir(exist_ok=True)

# Database
DATABASE_PATH = DATA_DIR / "narrative_mapper.db"

# API Keys (loaded from environment)
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")

# Claude settings
CLAUDE_MODEL = "claude-sonnet-4-20250514"  # Good balance of speed/quality/cost
CLAUDE_MAX_TOKENS = 2000

# Collection settings
RSS_COLLECTION_INTERVAL_HOURS = 4  # How often to check RSS feeds
MAX_ARTICLES_PER_FEED = 50  # Limit per collection run
CONTENT_MAX_LENGTH = 5000  # Truncate long articles for analysis

# Analysis settings
ANALYSIS_BATCH_SIZE = 10  # Articles to analyze at once
CONFIDENCE_THRESHOLD = 0.6  # Minimum confidence for narrative classification

# Narrative categories
NARRATIVE_CATEGORIES = [
    "infrastructure_vulnerability",
    "drone_incidents",
    "shadow_fleet",
    "diplomatic_tensions",
    "military_readiness",
    "societal_division",
    "western_weakness",
    "economic_instability",
    "election_interference",
    "ukraine_conflict",
    "migration_narratives",
    "nato_alliance",
    "eu_institutions",
    "arctic_greenland",
    "brexit_eu_relations",
    "canada_narratives",
    "alliance_wedge",
    "other",
    "none"
]

# Key political figures to track
KEY_FIGURES = [
    # UK
    "Keir Starmer",
    "Nigel Farage",
    # EU
    "Ursula von der Leyen",
    # Canada
    "Mark Carney",
    "Justin Trudeau",
    "Pierre Poilievre",
]

# Alliance relationships to monitor for wedge narratives
ALLIANCE_PAIRS = [
    ("UK", "France"),
    ("UK", "Germany"),
    ("UK", "Poland"),
    ("US", "Europe"),
    ("US", "UK"),
    ("NATO", "EU"),
]

# Logging
LOG_LEVEL = "INFO"
