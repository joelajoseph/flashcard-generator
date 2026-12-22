from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from core import (
    Flashcard,
    MissingApiKeyError,
    OverloadedError,
    RateLimitedError,
    UpstreamError,
    UpstreamTimeoutError,
    grade_answer,
    generate_cards,
)

class GenerateRequest(BaseModel):
    notes: str = Field(min_length=1, max_length=20000)
    num: int = Field(default=5, ge=1, le=50)

    @field_validator("notes")
    @classmethod
    def notes_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("notes must not be blank")
        return value

class GradeRequest(BaseModel):
    question: str = Field(min_length=1)
    reference_answer: str = Field(min_length=1)
    user_answer: str

    @field_validator("question", "reference_answer")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be blank")
        return value

def http_error(e: UpstreamError) -> HTTPException:
    if isinstance(e, RateLimitedError):
        return HTTPException(status_code=429, detail=str(e), headers={"Retry-After": "2"})
    if isinstance(e, OverloadedError):
        return HTTPException(status_code=503, detail=str(e))
    if isinstance(e, UpstreamTimeoutError):
        return HTTPException(status_code=504, detail=str(e))
    if isinstance(e, MissingApiKeyError):
        return HTTPException(status_code=500, detail=str(e))
    return HTTPException(status_code=502, detail=str(e))

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI()
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

@app.get("/")
def home():
    return FileResponse(STATIC_DIR / "index.html")

@app.post("/generate")
def generate(req: GenerateRequest):
    try:
        cards = generate_cards(req.notes, req.num)
    except UpstreamError as e:
        raise http_error(e) from e
    return cards

@app.post("/grade")
def grade(req: GradeRequest):
    card = Flashcard(question=req.question, answer=req.reference_answer)
    try:
        return grade_answer(card, req.user_answer)
    except UpstreamError as e:
        raise http_error(e) from e
