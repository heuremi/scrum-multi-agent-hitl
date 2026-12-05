import os

from dotenv import load_dotenv

load_dotenv()

JIRA_API_TOKEN = os.getenv("JIRA_API_TOKEN")  # API key of the site's service account
JIRA_SITE = os.getenv("JIRA_SITE", "")  # https://<site>.atlassian.net
JIRA_PROJECT_KEY = os.getenv("JIRA_PROJECT_KEY", "")
JIRA_STORY_POINTS_FIELD = os.getenv("JIRA_STORY_POINTS_FIELD", "customfield_10016")  # "Story point estimate"

GITHUB_PAT = os.getenv("GITHUB_PAT", "")  # read-only token of the Developer's GitHub tools

OPENCODE_MODEL = "opencode/deepseek-v4.1-flash-free"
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
PO_MAX_QUESTIONS = 10
DEVELOPER_MAX_QUESTIONS = 4  # per attempt of the plan or the code
PLANNING_DEVELOPER_MAX_QUESTIONS = 4  # per attempt of the estimate or of a story's tasks