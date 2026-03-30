from app.services.ollama_service import query_llm
from app.config import settings

DOCUMENT_TYPES = [
    "manifeste",
    "connaissement",
    "bad",
    "dum",
    "packing_list",
    "quittance",
    "ectn"
]

def detect_document_type(text: str) -> str:
    prompt = f"""You are analyzing an Algerian port document.
Based on the following text, identify the document type.
Choose only from: {', '.join(DOCUMENT_TYPES)}.
Respond with only the document type, nothing else.

Text:
{text[:1000]}
"""
    result = query_llm(prompt, model=settings.DETECTION_MODEL)
    return result.strip().lower()