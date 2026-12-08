import os

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, field_validator

app = FastAPI(title="API Gateway")

# Service URLs come from a ConfigMap and default to the Kubernetes Service names.
PREPROCESSING_URL = os.environ.get("PREPROCESSING_URL", "http://preprocessing:8000")
ANALYSIS_URL = os.environ.get("ANALYSIS_URL", "http://analysis:8000")
STORAGE_URL = os.environ.get("STORAGE_URL", "http://storage:8000")


class AnalyzeRequest(BaseModel):
    text: str

    @field_validator("text")
    @classmethod
    def text_must_not_be_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("text must not be empty")
        return value


@app.get("/health")
def health():
    return {"status": "ok"}


def call(client: httpx.Client, url: str, payload: dict) -> dict:
    try:
        response = client.post(url, json=payload)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"upstream error: {url}") from exc
    return response.json()


@app.post("/analyze")
def analyze(request: AnalyzeRequest) -> dict:
    with httpx.Client(timeout=10) as client:
        cleaned = call(client, f"{PREPROCESSING_URL}/preprocess", {"text": request.text})
        result = call(client, f"{ANALYSIS_URL}/analyze", cleaned)
        stored = call(client, f"{STORAGE_URL}/results", result)
    return {**stored, **result}
