from ollama import Client
from app.config import settings

# Ollama service client
client = Client(host='http://127.0.0.1:11434')

def query_llm(prompt: str, model: str = None) -> str:
    model = model or settings.EXTRACTION_MODEL
    response = client.chat(
        model=model,
        messages=[{"role": "user", "content": prompt}]
    )
    return response["message"]["content"]