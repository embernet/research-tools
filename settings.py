import os
from pathlib import Path

# Base Project Directory (One level up from this file's directory 'research-tools')
BASE_PROJECT_DIR = Path(__file__).resolve().parent.parent

# Data Directory
DATA_DIR = BASE_PROJECT_DIR / "Data"

# Directory Names
PAPERS_DIR_NAME = "Papers"
MARKDOWN_DIR_NAME = "Markdown_Abstracts"
ANALYSIS_DIR_NAME = "Analysis"

# Full Paths
PAPERS_PATH = DATA_DIR / PAPERS_DIR_NAME
MARKDOWN_PATH = DATA_DIR / MARKDOWN_DIR_NAME
ANALYSIS_PATH = DATA_DIR / ANALYSIS_DIR_NAME

# DB Path
DB_PATH = DATA_DIR / "research.db"
METADATA_PATH = DATA_DIR / "metadata.json"
BUCKETS_PATH = DATA_DIR / "buckets.json"
