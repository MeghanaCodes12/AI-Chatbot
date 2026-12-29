from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class HistoryItem(BaseModel):
    """One earlier message in the conversation."""
    model_config = ConfigDict(str_strip_whitespace=True)
    role: Literal["user", "model"]
    text: str = Field(..., min_length=1, max_length=8000)


class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    message: str = Field(..., min_length=1, max_length=4000)
    history: list[HistoryItem] = Field(default_factory=list, max_length=40)


class ChatResponse(BaseModel):
    answer: str
    model_used: str