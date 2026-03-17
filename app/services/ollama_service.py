import ollama
from app.config import settings


def query_llm(prompt: str, model: str = None) -> str:
    model = model or settings.EXTRACTION_MODEL
    response = ollama.chat(
        model=model,
        messages=[{"role": "user", "content": prompt}]
    )
    return response["message"]["content"]