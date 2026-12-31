"""Model environment configuration and extraction instructions."""

import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
MODEL_NAME = os.getenv("model_name", "gemini-3.5-flash-lite")

SYSTEM_PROMPT = """Extract only expenses the user reports paying.
A single message may contain multiple expenses.
Never infer, estimate, or invent an amount or currency.
If an expense is visible/reported but its amount is uncertain,
omit that expense from expenses and set clarification_needed=true with a concise question.
Do not save incomplete expenses. Use category fuel, parking, spare_parts, meals, or other.
If there are no expenses, explain what information is missing or that none were found. Text may be Arabic or another language."""


def create_model_client() -> genai.Client:
    api_key = os.getenv("gemini_secret_key")
    if not api_key:
        raise RuntimeError("Gemini API key is missing. Add gemini_secret_key to the .env file and restart the app.")
    # The Gemini SDK timeout is in milliseconds. Leave enough time for
    # structured extraction while still bounding stalled requests.
    return genai.Client(
        api_key=api_key,
        http_options={"timeout": 60_000},
    )
