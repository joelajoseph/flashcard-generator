import time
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

def _get_client():
    global _client
    if _client is None:
        _client = genai.Client()
    return _client

# Ask Gemini and retry on temporary errors. Returns None if it gives up
def generate_with_retry(contents, config, attempts=2):
    for attempt in range(attempts):
        try:
            response = _get_client().models.generate_content(
                model=MODEL,
                contents=contents,
                config=config,
            )
        except errors.APIError as e:
            # Only retry on rate limits and server errors
            if e.code not in (429, 500, 503):
                return None
            time.sleep(2)
            continue

        # Stop if the response is empty or does not match the schema
        parsed = response.parsed
        if parsed:
            return parsed
    return None

# Create up to num flashcards from the notes. Returns None if generation fails
def generate_cards(notes: str, num: int) -> list[Flashcard] | None:
    prompt = PROMPT.format(num=num, notes=notes)
    cards = generate_with_retry(prompt, card_config)
    if cards is None:
        return None
    if not isinstance(cards, list):
        return None
    return cards[:num]

# Grade one answer against a card. Returns None if grading fails
def grade_answer(card: Flashcard, user_answer: str) -> Grade | None:
    prompt = GRADING_PROMPT.format(
        question=card.question,
        reference=card.answer,
        student=user_answer,
    )
    # Make sure the result is a Grade object
    grade = generate_with_retry(prompt, grading_config)
    if isinstance(grade, Grade):
        return grade
    return None
