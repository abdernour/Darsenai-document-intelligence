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
    prompt = f"""You are a document classifier for Algerian port logistics.

Classify the document below into exactly one of these types:
{', '.join(DOCUMENT_TYPES)}

Rules:
- Respond with only one word from the list above
- No explanation, no punctuation, no extra text
- If unsure, pick the closest match

Document:
{text[:1000]}
"""
    result = query_llm(prompt, model=settings.DETECTION_MODEL)
    detected = result.strip().lower().split()[0]

    # fallback if model returns something not in the list
    if detected not in DOCUMENT_TYPES:
        return "manifeste"

    return detected