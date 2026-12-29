import os
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODELS = [
    m.strip() for m in os.getenv("GEMINI_MODELS", "").split(",") if m.strip()
]

if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing. Add it to your .env file.")
if not GEMINI_MODELS:
    raise RuntimeError("GEMINI_MODELS is missing. Add it to your .env file.")