from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.routes import chat

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

app = FastAPI(title="AI Chatbot API")
app.include_router(chat.router)


@app.get("/api/health")
def health_check():
    return {"status": "Server is running"}


# Must stay LAST: serves the chat page at http://127.0.0.1:8001/
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")