from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

from app.storage import get_result, init_db, list_results, save_result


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


@app.get("/results")
def recent(limit: int = Query(10, ge=1, le=50)) -> list[dict]:
    return list_results(limit)


@app.get("/results/{result_id}")
def fetch(result_id: int) -> dict:
    result = get_result(result_id)
    if result is None:
        raise HTTPException(status_code=404, detail="result not found")
    return result
