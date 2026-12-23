// The server keeps no state, so the browser holds the quiz state.
let cards = [];
let currentIndex = 0;
let score = 0;
let busy = false;

function showError(message) {
  document.getElementById("error").textContent = message;
}

function renderCard() {
  const progress = document.getElementById("progress");
  const question = document.getElementById("question");
  const answerArea = document.getElementById("answerArea");
  const answer = document.getElementById("answer");
  const submit = document.getElementById("submit");
  const feedback = document.getElementById("feedback");
  const next = document.getElementById("next");

  if (currentIndex >= cards.length) {
    progress.textContent = "";
    question.textContent = `All done. Final score: ${score}/${cards.length}`;
    answerArea.hidden = true;
    feedback.textContent = "";
    feedback.className = "";
    next.hidden = true;
    return;
  }

  progress.textContent = `Question ${currentIndex + 1}/${cards.length}`;
  question.textContent = cards[currentIndex].question;

  // Reset the answer and grading UI for the new card.
  answerArea.hidden = false;
  answer.value = "";
  answer.disabled = false;
  submit.hidden = false;
  submit.disabled = false;
  submit.textContent = "Submit";
  feedback.textContent = "";
  feedback.className = "";
  next.hidden = true;
}

function nextCard() {
  if (busy) return;
  currentIndex += 1;
  renderCard();
}

async function submitAnswer() {
  // Ignore clicks while a request is running or the card is already graded.
  if (busy || currentIndex >= cards.length) return;

  const answer = document.getElementById("answer");
  const submit = document.getElementById("submit");
  const feedback = document.getElementById("feedback");
  const next = document.getElementById("next");

  if (!answer.value.trim()) {
    showError("Type an answer first.");
    return;
  }

  showError("");
  busy = true;
  submit.disabled = true;
  submit.textContent = "Grading…";
  answer.disabled = true;

  const card = cards[currentIndex];
  let res;
  try {
    res = await fetch("/grade", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question: card.question,
        reference_answer: card.answer,
        user_answer: answer.value,
      }),
    });
  } catch (e) {
    busy = false;
    submit.disabled = false;
    submit.textContent = "Submit";
    answer.disabled = false;
    showError("Could not reach the server. Try again.");
    return;
  }

  let data = null;
  try {
    data = await res.json();
  } catch (e) {
    data = null;
  }

  busy = false;

  if (!res.ok) {
    const detail = data && data.detail;
    const message = typeof detail === "string" ? detail : JSON.stringify(detail);
    showError(`Grading failed (${res.status}): ${message}`);
    submit.disabled = false;
    submit.textContent = "Submit";
    answer.disabled = false;
    return;
  }

  if (data.correct) {
    score += 1;
  }
  feedback.textContent = data.feedback;
  feedback.className = data.correct ? "correct" : "incorrect";

  // The card is graded. Keep Submit disabled and show Next.
  submit.hidden = true;
  next.hidden = false;
  next.focus();
}

async function generate() {
  showError("");
  document.getElementById("quiz").hidden = true;
  document.getElementById("submit").hidden = false;

  const notes = document.getElementById("notes").value;
  const num = Number(document.getElementById("num").value);

  let res;
  try {
    res = await fetch("/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ notes, num }),
    });
  } catch (e) {
    showError("Could not reach the server. Try again.");
    return;
  }

  let data = null;
  try {
    data = await res.json();
  } catch (e) {
    data = null;
  }

  if (!res.ok) {
    const detail = data && data.detail;
    showError(typeof detail === "string" ? detail : JSON.stringify(detail));
    return;
  }

  cards = data;
  currentIndex = 0;
  score = 0;

  if (cards.length === 0) {
    showError("No cards were created.");
    return;
  }

  document.getElementById("quiz").hidden = false;
  renderCard();
}
