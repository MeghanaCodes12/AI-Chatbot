import logging

from google import genai
from google.genai import errors, types

from app.config import GEMINI_API_KEY, GEMINI_MODELS
from app.prompts import SYSTEM_PROMPT
from app.schemas import HistoryItem

logger = logging.getLogger("uvicorn.error")
client = genai.Client(api_key=GEMINI_API_KEY)

MAX_HISTORY_MESSAGES = 20  # how many earlier messages Gemini gets as context


class GeminiAuthError(Exception):
    """The API key was rejected."""


class AllModelsFailedError(Exception):
    """Every model in the list failed."""


def build_contents(message: str, history: list[HistoryItem]) -> list[types.Content]:
    """Turn the earlier messages plus the new question into Gemini's format."""
    recent = history[-MAX_HISTORY_MESSAGES:]
    while recent and recent[0].role == "model":  # conversation must start with the user
        recent = recent[1:]

    contents = [
        types.Content(role=item.role, parts=[types.Part(text=item.text)])
        for item in recent
    ]
    contents.append(types.Content(role="user", parts=[types.Part(text=message)]))
    return contents


def generate_answer(message: str, history: list[HistoryItem]) -> tuple[str, str]:
    """Try each model in order. Returns (answer, model_used)."""
    contents = build_contents(message, history)

    for model in GEMINI_MODELS:
        try:
            response = client.models.generate_content(
                model=model,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    temperature=0.7,
                ),
            )
        except errors.APIError as e:
            if e.code in (401, 403):  # key problem: other models won't help
                raise GeminiAuthError() from e
            logger.warning("Model %s failed (%s), trying next...", model, e.code)
            continue

        if response.text:
            return response.text.strip(), model
        logger.warning("Model %s returned an empty answer, trying next...", model)

    raise AllModelsFailedError()