import sys
import time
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

# Read the notes
notes = Path("notes.txt").read_text(encoding="utf-8")

# Set up parameters for generate_content
MODEL = "not-a-real-model"
PROMPT = f"""Create 5 flashcards from the notes below. Test understanding, not just definitions.

NOTES:
{notes}"""
config = types.GenerateContentConfig(
    response_mime_type="application/json",
    response_schema=list[Flashcard],
)

# Reads Gemini API key
client = genai.Client()

for attempt in range(2):
    try:
        response = client.models.generate_content(
            model=MODEL,
            contents=PROMPT,
            config=config,
        )
    except errors.APIError as e:
        print(f"Gemini API Error (Status {e.code}): {e.message}")
        if e.code not in (429, 500, 503):
            sys.exit(1)
        time.sleep(2)
        continue

    cards = response.parsed
    if isinstance(cards, list) and cards:
        break
    print(f"Attempt {attempt + 1} failed to parse.")
else:
    print("Giving up after 2 attempts.")
    sys.exit(1)

cards = cast(list[Flashcard], cards)

