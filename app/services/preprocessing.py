from fastapi import FastAPI
from pydantic import BaseModel, field_validator

from app.processing import normalize_text

app = FastAPI(title="Preprocessing Service")


class TextRequest(BaseModel):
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


@app.post("/preprocess")
def preprocess(request: TextRequest) -> dict[str, str]:
    return {"text": normalize_text(request.text)}
