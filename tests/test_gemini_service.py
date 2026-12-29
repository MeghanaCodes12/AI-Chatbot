import pytest

from app.prompts import SYSTEM_PROMPT
from app.schemas import HistoryItem
from app.services import gemini_service as service
from tests.helpers import FakeAPIError, make_client


def msg(role, text):
    return HistoryItem(role=role, text=text)


def models_called(client):
    return [call.kwargs["model"] for call in client.models.generate_content.call_args_list]


# ---------- build_contents (conversation memory) ----------

def test_new_message_is_added_last():
    contents = service.build_contents("new question", [msg("user", "hi"), msg("model", "hello")])
    assert [c.role for c in contents] == ["user", "model", "user"]
    assert contents[-1].parts[0].text == "new question"


def test_leading_model_messages_are_dropped():
    contents = service.build_contents("q", [msg("model", "orphan"), msg("user", "u"), msg("model", "m")])
    assert contents[0].role == "user"
    assert contents[0].parts[0].text == "u"


def test_only_recent_messages_are_kept():
    history = [msg("user" if i % 2 == 0 else "model", f"m{i}") for i in range(30)]
    contents = service.build_contents("q", history)
    assert len(contents) == service.MAX_HISTORY_MESSAGES + 1
    assert contents[0].parts[0].text == "m10"


def test_trimming_never_leaves_a_model_message_first():
    history = [msg("user" if i % 2 == 0 else "model", f"m{i}") for i in range(21)]
    contents = service.build_contents("q", history)
    assert contents[0].role == "user"


# ---------- generate_answer (model fallback) ----------

def test_first_model_answers(monkeypatch):
    client = make_client(["  Hello!  "])
    monkeypatch.setattr(service, "client", client)
    assert service.generate_answer("hi", []) == ("Hello!", "model-a")
    assert models_called(client) == ["model-a"]


def test_system_prompt_and_history_are_sent(monkeypatch):
    client = make_client(["ok"])
    monkeypatch.setattr(service, "client", client)
    service.generate_answer("second question", [msg("user", "first"), msg("model", "reply")])
    call = client.models.generate_content.call_args
    assert call.kwargs["config"].system_instruction == SYSTEM_PROMPT
    texts = [c.parts[0].text for c in call.kwargs["contents"]]
    assert texts == ["first", "reply", "second question"]


@pytest.mark.parametrize("code", [404, 429, 500, 503])
def test_falls_back_to_next_model_on_temporary_errors(monkeypatch, code):
    client = make_client([FakeAPIError(code), "From the second model"])
    monkeypatch.setattr(service, "client", client)
    assert service.generate_answer("hi", []) == ("From the second model", "model-b")
    assert models_called(client) == ["model-a", "model-b"]


def test_keeps_trying_until_a_model_works(monkeypatch):
    client = make_client([FakeAPIError(503), FakeAPIError(404), "Third time lucky"])
    monkeypatch.setattr(service, "client", client)
    assert service.generate_answer("hi", []) == ("Third time lucky", "model-c")


@pytest.mark.parametrize("code", [401, 403])
def test_key_errors_stop_immediately(monkeypatch, code):
    client = make_client([FakeAPIError(code), "never reached"])
    monkeypatch.setattr(service, "client", client)
    with pytest.raises(service.GeminiAuthError):
        service.generate_answer("hi", [])
    assert models_called(client) == ["model-a"]


def test_all_models_failing_raises(monkeypatch):
    client = make_client([FakeAPIError(503), FakeAPIError(503), FakeAPIError(429)])
    monkeypatch.setattr(service, "client", client)
    with pytest.raises(service.AllModelsFailedError):
        service.generate_answer("hi", [])
    assert models_called(client) == ["model-a", "model-b", "model-c"]


@pytest.mark.parametrize("empty", ["", None])
def test_empty_answer_moves_on_to_next_model(monkeypatch, empty):
    client = make_client([empty, "Real answer"])
    monkeypatch.setattr(service, "client", client)
    assert service.generate_answer("hi", []) == ("Real answer", "model-b")