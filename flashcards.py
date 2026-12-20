import sys
import time
import random
from typing import cast
from google import genai
from google.genai import types
from google.genai import errors
from pathlib import Path
from pydantic import BaseModel


# Response format
class Flashcard(BaseModel):
    question: str
    answer: str

class Grade(BaseModel):
    feedback: str
    correct: bool

# Read the notes
notes = Path("notes.txt").read_text(encoding="utf-8")

# Set up constants
MODEL = "gemini-helium"
PROMPT = f"""Create 5 flashcards from the notes below. Test understanding, not just definitions.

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
config = types.GenerateContentConfig(
    response_mime_type="application/json",
    response_schema=list[Flashcard],
)
# Config for grading
grading_config = types.GenerateContentConfig(
    response_mime_type="application/json",
    response_schema=Grade,
)

# Read Gemini API key
client = genai.Client()

# Ask Gemini and retry on temporary errors. Returns None if it gives up
def generate_with_retry(contents, config, attempts=2):
    for attempt in range(attempts):
        try:
            response = client.models.generate_content(
                model=MODEL,
                contents=contents,
                config=config,
            )
        except errors.APIError as e:
            print(f"Gemini API Error (Status {e.code}): {e.message}")
            # Only retry on rate limits and server errors
            if e.code not in (429, 500, 503):
                return None
            time.sleep(2)
            continue

        # Stop if the response is empty or does not match the schema
        parsed = response.parsed
        if parsed:
            return parsed
        print(f"Attempt {attempt + 1} failed to parse.")
    return None

# Grade one answer against a card. Returns None if grading fails
def grade_answer(card, user_answer):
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

# Generate the cards, or stop if it fails
cards = generate_with_retry(PROMPT, config)
if cards is None:
    print("Giving up after 2 attempts.")
    sys.exit(1)

cards = cast(list[Flashcard], cards)

random.shuffle(cards)

score = 0
# Quiz the user and track the score
for i, card in enumerate(cards, start=1):
    print(f"\nQuestion {i}/{len(cards)}")
    print(card.question)
    user_answer = input("Your answer: ")

    if user_answer.lower() == "quit":
        break
    print(f"Answer: {card.answer}")
    grade = grade_answer(card, user_answer)
    # Use the model's grade if we got one
    if grade is not None:
        print(f"Feedback: {grade.feedback}")
        if grade.correct:
            score += 1
    else:
        # Self-score fallback when grading fails
        print("Grading failed. Falling back to self-score.")
        while True:
            score_question = input("Did you get it right? (y/n) ")
            if score_question in ("y", "n"):
                break
        if score_question == "y":
            score += 1
    print(f"Score: {score}/{len(cards)}")
