import pytest
from pydantic import ValidationError

from app.schemas import ChatRequest, HistoryItem


def test_minimal_request_is_valid():
    request = ChatRequest(message="Hello")
    assert request.message == "Hello"
    assert request.history == []


def test_message_is_trimmed():
    assert ChatRequest(message="   hi there  ").message == "hi there"


@pytest.mark.parametrize("message", ["", " ", "   \n\t  "])
def test_empty_or_blank_message_is_rejected(message):
    with pytest.raises(ValidationError):
        ChatRequest(message=message)


def test_message_length_limit():
    assert ChatRequest(message="x" * 4000)
    with pytest.raises(ValidationError):
        ChatRequest(message="x" * 4001)


def test_history_roles_are_checked():
    ok = ChatRequest(message="q", history=[{"role": "user", "text": "a"}, {"role": "model", "text": "b"}])
    assert [h.role for h in ok.history] == ["user", "model"]
    with pytest.raises(ValidationError):
        ChatRequest(message="q", history=[{"role": "system", "text": "a"}])


def test_history_item_text_limits():
    with pytest.raises(ValidationError):
        HistoryItem(role="user", text="")
    with pytest.raises(ValidationError):
        HistoryItem(role="user", text="x" * 8001)
    assert HistoryItem(role="user", text="x" * 8000)


def test_history_length_limit():
    items = [{"role": "user", "text": "a"}] * 40
    assert len(ChatRequest(message="q", history=items).history) == 40
    with pytest.raises(ValidationError):
        ChatRequest(message="q", history=items + [{"role": "user", "text": "a"}])