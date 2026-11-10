import os
from dotenv import load_dotenv

load_dotenv()

OPENCODE_MODEL = "openrouter/nvidia/nemotron-3-ultra-550b-a55b:free"
CLASSIFIER_MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

WORKDIR = "sandbox"
DEVELOPER_MAX_ITERATIONS = 10
CHECKPOINT_BACKEND = "memory"
