import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent.parent

JIRA_EMAIL = os.getenv("JIRA_EMAIL")
JIRA_API_TOKEN = os.getenv("JIRA_API_TOKEN")
JIRA_SITE = os.getenv("JIRA_SITE", "")  # https://<site>.atlassian.net
JIRA_PROJECT_KEY = os.getenv("JIRA_PROJECT_KEY", "")
JIRA_STORY_POINTS_FIELD = os.getenv("JIRA_STORY_POINTS_FIELD", "customfield_10016")  # "Story point estimate"

OPENCODE_MODEL = "opencode/nemotron-3.5-lightning-free"
CLASSIFIER_MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"
PO_MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

WORKDIR = os.getenv("WORKDIR", "")
REPO_PREPARATION_MAX_ITERATIONS = 5
DEVELOPMENT_MAX_ITERATIONS = 10
PLANNING_MAX_ITERATIONS = 5
CHECKPOINT_BACKEND = os.getenv("CHECKPOINT_BACKEND", "memory")
POSTGRES_URI = os.getenv("POSTGRES_URI")

PO_MAX_REFINEMENTS = 3
PO_MOCK_JIRA_PATH = PROJECT_ROOT / "sandbox" / "mock_jira.json"