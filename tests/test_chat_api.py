import pytest

from app.routes import chat as chat_route
from app.services import gemini_service as service
from app.services.gemini_service import AllModelsFailedError, GeminiAuthError
from tests.helpers import FakeAPIError, make_client


# ---------- Health and pages ----------

def test_health_check(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "Server is running"}


def test_chat_page_is_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Ask me anything" in response.text


@pytest.mark.parametrize("path,kind", [("/css/style.css", "text/css"), ("/js/app.js", "javascript")])
def test_static_files_are_served(client, path, kind):
    response = client.get(path)
    assert response.status_code == 200
    assert kind in response.headers["content-type"]


def test_api_routes_are_not_hidden_by_the_page(client):
    assert client.get("/docs").status_code == 200
    assert client.get("/api/chat").status_code in (404, 405)  # chat is POST only
    assert client.get("/api/does-not-exist").status_code == 404


# ---------- POST /api/chat ----------

def test_chat_returns_the_answer(client, monkeypatch):
    seen = {}

    def fake_generate(message, history):
        seen["message"], seen["history"] = message, history
        return "Hi there", "model-a"

    monkeypatch.setattr(chat_route, "generate_answer", fake_generate)
    response = client.post(
        "/api/chat",
        json={"message": "  hello  ", "history": [{"role": "user", "text": "a"}, {"role": "model", "text": "b"}]},
    )
    assert response.status_code == 200
    assert response.json() == {"answer": "Hi there", "model_used": "model-a"}
    assert seen["message"] == "hello"
    assert [(h.role, h.text) for h in seen["history"]] == [("user", "a"), ("model", "b")]


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"message": ""},
        {"message": "   "},
        {"message": "x" * 4001},
        {"message": "ok", "history": [{"role": "robot", "text": "x"}]},
        {"message": "ok", "history": [{"role": "user", "text": ""}]},
        {"message": "ok", "history": [{"role": "user", "text": "x" * 8001}]},
        {"message": "ok", "history": [{"role": "user", "text": "a"}] * 41},
    ],
)
def test_bad_requests_are_rejected_before_reaching_gemini(client, body):
    response = client.post("/api/chat", json=body)
    assert response.status_code == 422


def test_rejected_key_gives_a_clear_error(client, monkeypatch):
    def fail(message, history):
        raise GeminiAuthError()

    monkeypatch.setattr(chat_route, "generate_answer", fail)
    response = client.post("/api/chat", json={"message": "hi"})
    assert response.status_code == 500
    assert "API key" in response.json()["detail"]


def test_all_models_busy_gives_a_friendly_error(client, monkeypatch):
    def fail(message, history):
        raise AllModelsFailedError()

    monkeypatch.setattr(chat_route, "generate_answer", fail)
    response = client.post("/api/chat", json={"message": "hi"})
    assert response.status_code == 503
    assert "busy" in response.json()["detail"]


# ---------- Whole flow with only Gemini faked ----------

def test_full_flow_with_model_fallback(client, monkeypatch):
    fake = make_client([FakeAPIError(503), "Answer from the backup model"])
    monkeypatch.setattr(service, "client", fake)
    response = client.post("/api/chat", json={"message": "What is AI?"})
    assert response.status_code == 200
    assert response.json() == {"answer": "Answer from the backup model", "model_used": "model-b"}


def test_full_flow_when_every_model_is_down(client, monkeypatch):
    fake = make_client([FakeAPIError(503), FakeAPIError(503), FakeAPIError(503)])
    monkeypatch.setattr(service, "client", fake)
    assert client.post("/api/chat", json={"message": "hi"}).status_code == 503


def test_full_flow_remembers_the_conversation(client, monkeypatch):
    fake = make_client(["It is a programming language."])
    monkeypatch.setattr(service, "client", fake)
    client.post(
        "/api/chat",
        json={
            "message": "Which one should I start with?",
            "history": [
                {"role": "user", "text": "I want to learn programming"},
                {"role": "model", "text": "Great goal! Are you a beginner?"},
            ],
        },
    )
    sent = fake.models.generate_content.call_args.kwargs["contents"]
    assert [part.parts[0].text for part in sent] == [
        "I want to learn programming",
        "Great goal! Are you a beginner?",
        "Which one should I start with?",
    ]