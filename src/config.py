import os

# Basic settings
DEFAULT_COMMITS = 10
CLONE_DEPTH = 20
OUTPUT_FILE = "report.json"

# Files to skip (common binary files)
SKIP_EXTENSIONS = {'.jpg', '.png', '.pdf', '.zip', '.exe', '.bin'}
SKIP_DIRS = {'node_modules', '.git', '__pycache__', 'dist'}

# Entropy detection settings
ENTROPY_THRESHOLD = 4.0
MIN_STRING_LENGTH = 12

# LLM settings
LLM_MODEL = "deepseek/deepseek-chat-v3.1:free"
LLM_BASE_URL = "https://openrouter.ai/api/v1"
LLM_TEMPERATURE = 0.1
MAX_TOKENS = 500
MAX_CONTENT_LENGTH = 1000

def get_api_key():
    return os.getenv('API_KEY')

def get_llm_config():
    api_key = get_api_key()
    if not api_key:
        print("Warning: API_KEY not found, skipping LLM analysis")
        return None

    return {
        'api_key': api_key,
        'base_url': LLM_BASE_URL
    }