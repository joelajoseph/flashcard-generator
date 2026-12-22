import os
import sys
import random
import argparse
from pathlib import Path
from core import UpstreamError, generate_cards, grade_answer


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

# Stop early if the Gemini API key is missing
if not os.environ.get("GEMINI_API_KEY"):
    print('GEMINI_API_KEY is not set. Set it first, for example: export GEMINI_API_KEY="your-key"')
    sys.exit(1)

# Maximum size of the notes file in characters
MAX_NOTES_CHARS = 20000

# Read the notes
if not args.notes_file.is_file():
    parser.error(f"notes file not found: {args.notes_file}")
try:
    notes = args.notes_file.read_text(encoding="utf-8")
except UnicodeDecodeError:
    parser.error(f"notes file is not valid UTF-8 text: {args.notes_file}")
except OSError as e:
    parser.error(f"could not read {args.notes_file}: {e}")

# Reject notes that are too large to send in one request
if len(notes) > MAX_NOTES_CHARS:
    parser.error(f"notes file is too large: {len(notes)} characters (max {MAX_NOTES_CHARS})")

# Generate the cards
try:
    cards = generate_cards(notes, args.num)
except UpstreamError as e:
    print(f"Could not create cards: {e}")
    sys.exit(1)

# Tell the user how many cards we got
print(f"Got {len(cards)} of {args.num} requested cards.")

random.shuffle(cards)

score = 0
# Quiz the user and track the score. Stop cleanly on Ctrl+C or Ctrl+D
try:
    for i, card in enumerate(cards, start=1):
        print(f"\nQuestion {i}/{len(cards)}")
        print(card.question)
        user_answer = input("Your answer: ")

        if user_answer.lower() == "quit":
            break
        print(f"Answer: {card.answer}")
        # Empty answers count as incorrect and skip grading
        if not user_answer.strip():
            print("Empty answer. Marked incorrect.")
        else:
            try:
                grade = grade_answer(card, user_answer)
            except UpstreamError:
                grade = None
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
except (KeyboardInterrupt, EOFError):
    print(f"\nQuiz stopped. Score: {score}/{len(cards)}")
    sys.exit(0)
