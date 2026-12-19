from google import genai
from google.genai import types
from google.genai import errors

MODEL = "gemini-helium"
SYSTEM_PROMPT = "You are a patient CS tutor. Keep answers under 4 sentences."
client = genai.Client()

history = []

while True:
    user_input = input("You: ")
    if user_input.lower() in ("quit", "exit"):
        break

    if user_input.lower() == "/reset":
        history.clear()
        print("History cleared.")
        continue
    
    history.append(types.Content(role="user", parts=[types.Part(text=user_input)]))
    
    try:
        response = client.models.generate_content(
                model=MODEL,
                contents=history,
                config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT),
            )
    except errors.APIError as e:
        print(f"Gemini API Error (Status {e.code}): {e.message}")
        history.pop()
        continue
    except Exception as e:
        print(f"Unexpected error: {e}")
        history.pop()
        continue
    if not response.text:
        print("Response was blocked or came back empty.")
        history.pop()
        continue
    
    history.append(types.Content(role="model", parts=[types.Part(text=response.text)]))
    print("Tutor:", response.text)
    print(len(history))