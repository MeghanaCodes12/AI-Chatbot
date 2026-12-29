"""Small helpers shared by the tests."""
from types import SimpleNamespace
from unittest.mock import MagicMock

from google.genai import errors


class FakeAPIError(errors.APIError):
    """A Gemini API error with a chosen status code (no network needed)."""

    def __init__(self, code: int):
        Exception.__init__(self, f"fake API error {code}")
        self.code = code


def make_client(results):
    """Build a fake Gemini client.

    `results` is a list with one item per call, in order:
      - a string                -> Gemini answers with that text
      - an exception instance   -> the call fails with that error
    """
    client = MagicMock()
    client.models.generate_content.side_effect = [
        item if isinstance(item, Exception) else SimpleNamespace(text=item)
        for item in results
    ]
    return client