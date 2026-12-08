import logging
import os

from fastapi import FastAPI
from pydantic import BaseModel

from app.processing import (
    character_count,
    sentence_count,
    sentiment,
    top_words,
    unique_word_count,
    word_count,
)

app = FastAPI(title="Analysis Service")

# When LOG_FILE is set, log to a file on a volume shared with the sidecar.
logger = logging.getLogger("analysis")
logger.setLevel(logging.INFO)
if os.environ.get("LOG_FILE"):
    handler = logging.FileHandler(os.environ["LOG_FILE"])
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    logger.addHandler(handler)


class AnalysisRequest(BaseModel):
    text: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/analyze")
def analyze(request: AnalysisRequest) -> dict:
    result = {
        "word_count": word_count(request.text),
        "character_count": character_count(request.text),
        "sentence_count": sentence_count(request.text),
        "unique_word_count": unique_word_count(request.text),
        "top_words": top_words(request.text),
        "sentiment": sentiment(request.text),
    }
    logger.info(
        "pod=%s analyzed words=%d",
        os.environ.get("HOSTNAME", "local"),
        result["word_count"],
    )
    return result
