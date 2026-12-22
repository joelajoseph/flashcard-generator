import time
import httpx2
import threading
from google import genai
from google.genai import types
from google.genai import errors
from pydantic import BaseModel

 
class Flashcard(BaseModel):
    question: str
    answer: str

class Grade(BaseModel):
    feedback: str
    correct: bool

TIMEOUT_ERRORS = (httpx2.TimeoutException, TimeoutError)

# Errors raised by the logic. They do not know about HTTP.
class UpstreamError(Exception):
    """Gemini gave an error or unusable output."""

class RateLimitedError(UpstreamError):
    """Gemini rate limit was hit and retries ran out."""

class OverloadedError(UpstreamError):
    """Gemini is overloaded (it returned 503) and retries ran out."""

class UpstreamTimeoutError(UpstreamError):
    """The Gemini request timed out."""

class MissingApiKeyError(UpstreamError):
    """GEMINI_API_KEY is not set."""


MODEL = "gemini-helium"
PROMPT = """Create {num} flashcards from the notes below. Test understanding, not just definitions.

NOTES:
{notes}"""

GRADING_PROMPT = """You are grading a student's answer to a flashcard question.

Mark the answer correct if it conveys the same meaning as the reference answer, even if the wording is different or it is less detailed.
Mark it incorrect if it contradicts the reference answer, misses the key idea, or contains a factual mistake, even if it also includes correct information.

Give feedback in one or two sentences. If the answer is incorrect, briefly explain what was wrong or missing.

Question: {question}

Reference answer: {reference}

Student's answer: {student}"""

# Config for card generation
card_config = types.GenerateContentConfig(
    response_mime_type="application/json",
    response_schema=list[Flashcard],
)
# Config for grading
grading_config = types.GenerateContentConfig(
    response_mime_type="application/json",
    response_schema=Grade,
)

_client = None
_client_lock = threading.Lock()

def _get_client():
    global _client
    if _client is None:
        with _client_lock:
            if _client is None:  # check again: another thread may have won
                try:
                    _client = genai.Client(
                        http_options=types.HttpOptions(timeout=30_000)  # 30 seconds, in ms
                    )
                except ValueError as e:
                    raise MissingApiKeyError("GEMINI_API_KEY is not set.") from e
    return _client

# Ask Gemini and retry on temporary errors. Raises an UpstreamError subclass if it gives up
def generate_with_retry(contents, config, attempts=2):
    for attempt in range(attempts):
        last_error = None
        try:
            client = _get_client()
            response = client.models.generate_content(
                model=MODEL,
                contents=contents,
                config=config,
            )
        except errors.APIError as e:
            last_error = e
            # Only retry on rate limits and server errors
            if e.code == 429:
                if attempt + 1 < attempts:
                    time.sleep(2)
                continue
            if e.code in (500, 503):
                if attempt + 1 < attempts:
                    time.sleep(2)
                continue
            raise UpstreamError(f"Gemini API error (status {e.code}): {e.message}") from e
        except TIMEOUT_ERRORS as e:
            last_error = e
            if attempt + 1 < attempts:
                time.sleep(2)
            continue
        except httpx2.TransportError as e:
            raise UpstreamError(f"Could not reach Gemini: {e}") from e
        # Stop if the response is empty or does not match the schema
        parsed = response.parsed
        if parsed:
            return parsed

    if isinstance(last_error, errors.APIError):
        if last_error.code == 429:
            raise RateLimitedError("Gemini rate limit reached. Try again later.") from last_error
        if last_error.code == 503:
            raise OverloadedError("Gemini is overloaded. Try again later.") from last_error
        raise UpstreamError(f"Gemini API error (status {last_error.code}): {last_error.message}") from last_error
    if isinstance(last_error, TIMEOUT_ERRORS):
        raise UpstreamTimeoutError("Gemini did not answer in time.") from last_error
    raise UpstreamError("Gemini returned unusable output.")

# Create up to num flashcards from the notes. Raises UpstreamError on failure
def generate_cards(notes: str, num: int) -> list[Flashcard]:
    prompt = PROMPT.format(num=num, notes=notes)
    cards = generate_with_retry(prompt, card_config)
    if not isinstance(cards, list):
        raise UpstreamError("Gemini returned unusable output.")
    return cards[:num]

# Grade one answer against a card. Raises UpstreamError on failure
def grade_answer(card: Flashcard, user_answer: str) -> Grade:
    # Empty answers count as incorrect and skip the API call
    if not user_answer.strip():
        return Grade(feedback="Empty answer. Marked incorrect.", correct=False)
    prompt = GRADING_PROMPT.format(
        question=card.question,
        reference=card.answer,
        student=user_answer,
    )
    # Make sure the result is a Grade object
    grade = generate_with_retry(prompt, grading_config)
    if not isinstance(grade, Grade):
        raise UpstreamError("Gemini returned unusable output.")
    return grade
