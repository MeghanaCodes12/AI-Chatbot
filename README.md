# AI Chatbot with a Custom Prompt Framework

A conversational AI chatbot that answers any question, remembers the conversation, and can read its answers aloud. Its behaviour is controlled by a **10-prompt framework** (intent understanding, context memory, recommendations, follow-up questions, error recovery and more), built from my minor project on prompt engineering for conversational AI.

**Live demo:** _added after deployment_

## Features

- Ask any question and get a clear, well-formatted answer
- **Conversation memory**: follow-up questions work ("which one should I choose?")
- **Listen button**: the answer is read aloud using the browser's built-in voice, including Telugu, Hindi, Tamil, Kannada and Malayalam when the device has a voice for them
- **Automatic model fallback**: if one Gemini model is busy or unavailable, the next one in the list answers
- Animated robot mascot that reacts while the chatbot thinks, answers or hits an error
- Frosted-glass design with doodles, plus an automatic **deep-blue night mode** that follows the system setting
- Answers are formatted (bold, lists, code blocks, links) with a renderer that never executes HTML from the model
- 54 automated tests

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python, FastAPI, Uvicorn, Pydantic |
| AI model | Google Gemini API (`google-genai`) |
| Frontend | HTML, CSS, vanilla JavaScript (no framework) |
| Voice | Web Speech API (built into browsers) |
| Testing | pytest, FastAPI TestClient |
| Deployment | Render |

## How it works

```mermaid
flowchart LR
    U[User] --> F[Frontend<br/>HTML / CSS / JS]
    F -->|POST /api/chat<br/>message + history| B[FastAPI backend]
    B --> S[Gemini service<br/>prompt framework + model fallback]
    S --> G[Google Gemini API]
    G --> S --> B --> F
    F -->|Web Speech API| V[Spoken answer]
```

1. The browser sends the new question together with the recent conversation.
2. The backend validates the request, adds the prompt framework as the system instruction, and asks Gemini.
3. If a model fails (not found, overloaded, rate limited), the next model in the list is tried. If the API key is rejected, it stops immediately, because no other model would help.
4. The formatted answer is shown, and the Listen button can read it aloud.

## The prompt framework

The chatbot's personality and behaviour come from `app/prompts.py`. The prompts control **how** it answers, not **what** it may answer, so it can handle any topic.

| # | Prompt | Purpose |
|---|---|---|
| 1 | System prompt | Role, personality and basic rules |
| 2 | User understanding | Work out what the user really needs |
| 3 | Context management | Keep continuity across messages |
| 4 | Information response | Accurate answers, depth adjusted to the user's level |
| 5 | Recommendation | Personalised suggestions with pros and cons |
| 6 | Follow-up question | Keep the conversation going, without being annoying |
| 7 | Personality and tone | Natural, human-like conversation |
| 8 | Problem solving | Step-by-step help |
| 9 | Conversation recovery | Ask for clarification when a request is vague |
| 10 | Complete template | Combines everything into one process |

Four extra rules (reply in the user's language, write for voice, decline seriously harmful requests, suggest a professional for medical, legal or financial questions) are kept separate as an extension, so the original framework stays exactly as designed.

## Project structure

```
AI - Chatbot/
├── app/                        Backend
│   ├── main.py                 Creates the app and serves the frontend
│   ├── config.py               Reads settings from .env
│   ├── prompts.py              The 10-prompt framework
│   ├── schemas.py              Request and response validation
│   ├── routes/chat.py          The /api/chat endpoint
│   └── services/gemini_service.py   The only file that talks to Gemini
├── frontend/                   What the user sees
│   ├── index.html
│   ├── css/style.css
│   └── js/app.js
├── tests/                      Automated tests
├── .env.example                Template for your settings
├── requirements.txt            Libraries needed to run
├── requirements-dev.txt        Extra libraries needed for the tests
└── pytest.ini
```

## Run it locally

You need Python 3.10 or newer and a free Gemini API key from [Google AI Studio](https://aistudio.google.com).

```bash
# 1. Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\activate            # Windows
# source .venv/bin/activate       # macOS / Linux

# 2. Install the libraries
pip install -r requirements.txt

# 3. Add your settings
copy .env.example .env            # Windows  (macOS / Linux: cp .env.example .env)
# then open .env and paste your API key

# 4. Start the server
uvicorn app.main:app --reload --port 8001
```

Open http://127.0.0.1:8001 in your browser. The automatic API documentation is at http://127.0.0.1:8001/docs.

### Settings (`.env`)

| Variable | Meaning |
|---|---|
| `GEMINI_API_KEY` | Your Gemini API key (keep it secret, never commit it) |
| `GEMINI_MODELS` | Comma-separated models in priority order. The first one that works answers. |

Model names change over time. To see which models your key can use:

```python
from google import genai
client = genai.Client(api_key="YOUR_KEY")
for m in client.models.list():
    if "generateContent" in (m.supported_actions or []):
        print(m.name)
```

## API

| Method | Path | Description |
|---|---|---|
| GET | `/api/health` | Returns `{"status": "Server is running"}` |
| POST | `/api/chat` | Ask a question |

**Request**
```json
{
  "message": "Which language should I start with?",
  "history": [
    {"role": "user", "text": "I want to learn programming"},
    {"role": "model", "text": "Great goal! Are you a beginner?"}
  ]
}
```

**Response**
```json
{ "answer": "...", "model_used": "gemini-3.7-flash" }
```

| Status | Meaning |
|---|---|
| 422 | Invalid request (empty message, message over 4000 characters, bad history) |
| 500 | The API key was rejected |
| 503 | Every model in the list is busy or unavailable |

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -v
```

The 54 tests cover the prompt framework, settings, request validation, conversation memory, the model fallback logic (including rate limits, outages and rejected keys), the API endpoints and the page serving. They use a fake Gemini client, so they never use a real API key or network access. I also checked the suite by deliberately breaking the code in eight ways; each one made a test fail.

## Design decisions

- **Stateless backend.** The browser sends the recent history with every request, so no database is needed and the server can restart freely.
- **API key stays on the server.** The browser never sees it.
- **One file talks to Gemini.** Switching providers means changing `gemini_service.py` only.
- **Safe rendering.** Answers are turned into formatted HTML by building elements, never by inserting model text as HTML.
- **Accessibility.** Keyboard friendly (Enter sends), screen-reader status messages, and animations switch off for people who prefer reduced motion.

## Limitations

- Answers can contain mistakes, as with any language model.
- The voice comes from the user's device, so it sounds different on different computers and phones.
- Conversation history lives in the browser tab and disappears on refresh.
- The free Gemini tier has rate limits; the model fallback helps but cannot remove them.

## Future ideas

Voice input, uploading a PDF and asking questions about it (RAG), saving chat history in a database, user accounts, and more languages for the voice.