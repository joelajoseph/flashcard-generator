# Flashcards Generator

A small quiz tool with a web app and a command line app. You give it plain text notes. It asks Google Gemini to turn the notes into flashcards, then it quizzes you. Gemini also grades your answers and gives short feedback. I built it to learn how to build full-stack AI apps: calling an LLM API, getting structured output, and serving it through a web backend.

## Features

- Creates a set number of flashcards from plain text notes.
- Asks you one question at a time and grades each answer.
- Gives short feedback on each answer.
- Keeps your score.
- Web app: runs in the browser, all quiz state stays in the page.
- Command line app: asks you to score yourself if grading fails.

## Project layout

| File | Purpose |
| --- | --- |
| `core.py` | Shared logic: builds the cards, grades answers, calls Gemini, retries temporary errors. |
| `main.py` | FastAPI server. Serves the page and provides two JSON endpoints. |
| `flashcards.py` | Command line version of the quiz. |
| `static/index.html` | Web app page. |
| `static/style.css` | Web app styles. |
| `static/app.js` | Web app logic. Talks to the server only. |
| `sample_notes.txt` | Sample notes file. |

## Setup

Use Python 3.10 or newer.

1. Create a virtual environment and activate it:

   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

2. Install the packages:

   ```bash
   pip install -r requirements.txt
   ```

3. Get a Gemini API key from Google AI Studio.

4. Set the key in your environment:

   ```bash
   export GEMINI_API_KEY="your-key"
   ```

   To keep the key between sessions, add this line to your shell profile.

The API key stays in the server process. The browser files in `static/` never hold or read the key. The page only sends your notes and answers to the local server, and the server calls Gemini.

## Web app

Start the server:

```bash
source venv/bin/activate
fastapi dev main.py
```

Then open <http://127.0.0.1:8000> in your browser. `fastapi dev` reloads the server when a file changes. It listens on port 8000 by default.

Paste your notes, choose the number of cards (1 to 50, default 5), and select **Generate cards**. For each card, type an answer and select **Submit**. You see the grade and feedback, then select **Next**. At the end, you see your final score.

### Endpoints

| Method | Path | Body | Result |
| --- | --- | --- | --- |
| `GET` | `/` | none | The web app page. |
| `POST` | `/generate` | `{"notes": "...", "num": 5}` | A list of cards, each with `question` and `answer`. |
| `POST` | `/grade` | `{"question": "...", "reference_answer": "...", "user_answer": "..."}` | An object with `feedback` and `correct`. |

Error responses:

- `422`: the request is not valid, for example blank notes or a number outside 1 to 50.
- `429`: Gemini rate limit was hit. The server retries once, then reports this.
- `502`: Gemini returned an error or unusable output.
- `503`: Gemini is overloaded. The server retries once, then reports this.
- `504`: Gemini did not answer in time, after the retry.
- `500`: `GEMINI_API_KEY` is not set.

## Command line app

```bash
python flashcards.py sample_notes.txt --num 5
```

- `sample_notes.txt` is the notes file. You can use any UTF-8 text file up to 20,000 characters.
- `--num` is the number of cards to create. It must be a whole number from 1 to 50. The default is 5.

During the quiz, type your answer and press Enter. Type `quit` to stop early. Press Ctrl+C or Ctrl+D to stop and see your score so far.

### Example run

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

1. The server or script checks the `GEMINI_API_KEY` environment variable.
2. It reads the notes. It rejects missing notes, non-UTF-8 text, blank notes and text larger than 20,000 characters.
3. It sends a prompt to Gemini with the notes and the number of cards. Gemini must reply in JSON that matches the `Flashcard` schema. On temporary API errors (rate limits, timeouts and server errors) it waits 2 seconds and retries, for 2 attempts in total.
4. For each answer, it sends the question, the reference answer and your answer to Gemini. Gemini replies with a `Grade` object: short feedback and a true/false mark.
5. The web app keeps the cards and score in the browser page. The server keeps no quiz state between requests. The command line app asks you to mark the answer yourself if grading fails.
