import sys
import time
import random
import argparse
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

# Check that --num is a whole number from 1 to 50
def card_count(value):
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("must be a whole number")
    if not 1 <= number <= 50:
        raise argparse.ArgumentTypeError("must be between 1 and 50")
    return number

# Read command line arguments
parser = argparse.ArgumentParser(description="Quiz yourself with flashcards made from your notes.")
parser.add_argument("notes_file", type=Path, help="path to the notes file")
parser.add_argument("--num", type=card_count, default=5, help="number of cards to create (default 5, max 50)")
args = parser.parse_args()

# Read the notes
if not args.notes_file.is_file():
    parser.error(f"notes file not found: {args.notes_file}")
try:
    notes = args.notes_file.read_text(encoding="utf-8")
except OSError as e:
    parser.error(f"could not read {args.notes_file}: {e}")

# Set up constants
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

# Fill in the card count and notes, then generate the cards
prompt = PROMPT.format(num=args.num, notes=notes)
cards = generate_with_retry(prompt, config)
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
