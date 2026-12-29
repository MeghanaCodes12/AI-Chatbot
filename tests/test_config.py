import importlib

import pytest

from app import config


def _reload_clean(monkeypatch):
    """Reload config without letting a real .env file refill the variables."""
    monkeypatch.setattr("dotenv.load_dotenv", lambda *args, **kwargs: False)
    return importlib.reload(config)


def test_models_are_read_from_the_environment():
    assert config.GEMINI_MODELS == ["model-a", "model-b", "model-c"]
    assert config.GEMINI_API_KEY == "test-key"


def test_missing_api_key_stops_the_app(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY")
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        _reload_clean(monkeypatch)
    monkeypatch.undo()
    importlib.reload(config)


def test_missing_models_stops_the_app(monkeypatch):
    monkeypatch.delenv("GEMINI_MODELS")
    with pytest.raises(RuntimeError, match="GEMINI_MODELS"):
        _reload_clean(monkeypatch)
    monkeypatch.undo()
    importlib.reload(config)


def test_model_list_ignores_spaces_and_empty_entries(monkeypatch):
    monkeypatch.setenv("GEMINI_MODELS", " one , two ,, three ,")
    reloaded = _reload_clean(monkeypatch)
    assert reloaded.GEMINI_MODELS == ["one", "two", "three"]
    monkeypatch.undo()
    importlib.reload(config)