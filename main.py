from google import genai

client = genai.Client()

response = client.models.generate_content(
    model="gemini-helium",
    contents="Explain a binary search tree in two sentences.",
)

print(response.text)