import base64
import os
from dotenv import load_dotenv

load_dotenv()

JIRA_EMAIL = os.getenv("JIRA_EMAIL")
JIRA_API_TOKEN = os.getenv("JIRA_API_TOKEN")

if JIRA_EMAIL and JIRA_API_TOKEN:
    os.environ["JIRA_MCP_AUTH"] = base64.b64encode(f"{JIRA_EMAIL}:{JIRA_API_TOKEN}".encode()).decode()

OPENCODE_MODEL = "opencode/nemotron-3.5-lightning-free"
CLASSIFIER_MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"
PO_MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

WORKDIR = os.getenv("WORKDIR", "")
REPO_PREPARATION_MAX_ITERATIONS = 5
DEVELOPMENT_MAX_ITERATIONS = 10
CHECKPOINT_BACKEND = os.getenv("CHECKPOINT_BACKEND", "memory")
POSTGRES_URI = os.getenv("POSTGRES_URI")

PO_MAX_REFINEMENTS = 3
PO_MOCK_JIRA_PATH = "sandbox/mock_jira.json"