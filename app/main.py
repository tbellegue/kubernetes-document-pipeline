from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from pydantic import BaseModel, field_validator

from app.processing import (
    character_count,
    normalize_text,
    sentence_count,
    top_words,
    unique_word_count,
    word_count,
)
from app.storage import init_db, save_result


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Code before `yield` runs once when the app starts up.
    init_db()
    yield


app = FastAPI(title="Kubernetes Document Pipeline - Milestone 1", lifespan=lifespan)


class AnalyzeRequest(BaseModel):
    text: str

    @field_validator("text")
    @classmethod
    def text_must_not_be_empty(cls, value: str) -> str:
        # Whitespace-only text would normalize to "", so treat it as empty too.
        if not value.strip():
            raise ValueError("text must not be empty")
        return value


class AnalyzeResponse(BaseModel):
    id: int
    word_count: int
    character_count: int
    sentence_count: int
    unique_word_count: int
    top_words: list[tuple[str, int]]


@app.get("/")
def root():
    return {"message": "Kubernetes Document Pipeline starter is running."}

@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/analyze")
def analyze(request: AnalyzeRequest) -> AnalyzeResponse:
    text = normalize_text(request.text)
    result = {
        "word_count": word_count(text),
        "character_count": character_count(text),
        "sentence_count": sentence_count(text),
        "unique_word_count": unique_word_count(text),
        "top_words": top_words(text),
    }
    result_id = save_result(result)
    return AnalyzeResponse(id=result_id, **result)
