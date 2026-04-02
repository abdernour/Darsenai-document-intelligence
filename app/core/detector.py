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

Classify the document into exactly one type from this list:
{', '.join(DOCUMENT_TYPES)}

Use these keywords to identify each type:
- manifeste: "MANIFESTE DE CARGAISON", "N Manifeste", "N Escale"
- connaissement: "CONNAISSEMENT", "BILL OF LADING", "Chargeur", "Fret Payable"
- bad: "BON A DELIVRER", "BAD", "Date de Validite", "Cachet Consignataire"
- dum: "DECLARATION UNIQUE", "DUM", "Regime Douanier", "Code Tarifaire", "NIF Importateur"
- packing_list: "LISTE DE COLISAGE", "PACKING LIST", "Poids Net", "Contenu"
- quittance: "QUITTANCE", "Frais Acconage", "Frais Magasinage", "EPAL"
- ectn: "BESC", "ECTN", "BORDEREAU ELECTRONIQUE", "Valeur Fret", "Incoterm"

Rules:
- Respond with only one word from the list
- No explanation, no punctuation

Document:
{text[:1500]}
"""
    result = query_llm(prompt, model=settings.DETECTION_MODEL)
    detected = result.strip().lower().split()[0]

    if detected not in DOCUMENT_TYPES:
        return "manifeste"

    return detected