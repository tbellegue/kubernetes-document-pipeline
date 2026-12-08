from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from pydantic import BaseModel

from app.storage import init_db, save_result


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    init_db()
    yield


app = FastAPI(title="Storage Service", lifespan=lifespan)


class StoreRequest(BaseModel):
    word_count: int
    character_count: int
    sentence_count: int
    unique_word_count: int
    top_words: list[tuple[str, int]]
    sentiment: str = "neutral"


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/results")
def store(request: StoreRequest) -> dict[str, int]:
    return {"id": save_result(request.model_dump())}
