import json
from app.services.ollama_service import query_llm


def extract_fields(text: str, document_type: str) -> dict:
    prompt = f"""You are a data extraction assistant for Algerian port documents.
Extract all relevant fields from this {document_type} document.
Respond only with a valid JSON object, no explanation, no markdown.

Document text:
{text}
"""
    result = query_llm(prompt)

    try:
        return json.loads(result)
    except json.JSONDecodeError:
        # clean up common LLM formatting issues
        cleaned = result.strip().removeprefix("```json").removesuffix("```").strip()
        return json.loads(cleaned)