from fastapi import APIRouter, HTTPException

from app.schemas import ChatRequest, ChatResponse
from app.services.gemini_service import (
    AllModelsFailedError,
    GeminiAuthError,
    generate_answer,
)

router = APIRouter(prefix="/api", tags=["Chat"])


@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    try:
        answer, model_used = generate_answer(request.message, request.history)
    except GeminiAuthError:
        raise HTTPException(status_code=500, detail="The API key was rejected. Check your .env file.")
    except AllModelsFailedError:
        raise HTTPException(status_code=503, detail="All AI models are busy right now. Please try again in a moment.")
    return ChatResponse(answer=answer, model_used=model_used)