# Flashcards

A small command line quiz tool. It reads a notes file, asks Google Gemini to turn the notes into flashcards, then quizzes you on them. Gemini also grades your answers and gives short feedback.

## What it does

- Creates a set number of flashcards from a plain text notes file.
- Shuffles the cards and asks you one question at a time.
- Grades each answer and prints short feedback.
- Keeps your score.
- If grading fails, falls back to asking you to score yourself.

## Setup

Use Python 3.10 or newer.

1. Create a virtual environment:

   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

2. Install the packages:

   ```bash
   pip install google-genai pydantic
   ```

3. Get a Gemini API key from Google AI Studio.

4. Set the key in your environment:

   ```bash
   export GEMINI_API_KEY="your-key"
   ```

   To keep the key between sessions, add this line to your shell profile.

## Usage

```bash
python flashcards.py sample_notes.txt --num 5
```

- `sample_notes.txt` is the notes file. You can use any UTF-8 text file.
- `--num` is the number of cards to create. It must be a whole number from 1 to 50. The default is 5.

During the quiz, type your answer and press Enter. Type `quit` to stop early. Press Ctrl+C or Ctrl+D to stop and see your score so far.

## Example run

```text
$ python flashcards.py sample_notes.txt --num 3
Got 3 of 3 requested cards.

Question 1/3
What is transpiration?
Your answer: water vapor leaving plants through their leaves
Answer: Plants also add water vapor to the air. Water taken up by roots travels through the plant and leaves through tiny openings in the leaves called stomata. This loss of water vapor is called transpiration.
Feedback: Correct. You captured the key idea that water vapor leaves the plant.
Score: 1/3

Question 2/3
What is the dew point?
Your answer: the temperature when the air gets saturated
Answer: The temperature at which the air becomes saturated, so water vapor can condense.
Feedback: Correct. This matches the reference answer.
Score: 2/3

Question 3/3
About how much of Earth's water is fresh water?
Your answer: half
Answer: About 2.5% of Earth's water is fresh water.
Feedback: Incorrect. Only about 2.5% is fresh water, not half.
Score: 2/3
```

## How it works

1. The script parses the command line arguments and checks the `GEMINI_API_KEY` environment variable.
2. It reads the notes file. It rejects missing files, non-UTF-8 files and files larger than 20,000 characters.
3. It sends a prompt to Gemini with the notes and the number of cards. Gemini must reply in JSON that matches the `Flashcard` schema. On temporary API errors (rate limits and server errors) it waits 2 seconds and retries, for 2 attempts in total.
4. For each question, it sends your answer, the card question and the reference answer to Gemini. Gemini replies with a `Grade` object: short feedback and a true/false mark.
5. If the grading call fails, it asks you to mark the answer yourself.
