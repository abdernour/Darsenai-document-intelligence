import json
import asyncio
from app.services.ollama_service import query_llm_stream, query_llm
from app.core.logger import get_logger
from app.schemas.manifeste import Manifeste
from app.schemas.connaissement import Connaissement
from app.schemas.bad import BonADelivrer
from app.schemas.dum import DUM
from app.schemas.packing_list import PackingList
from app.schemas.quittance import Quittance
from app.schemas.ectn import ECTN

SCHEMA_MODELS = {
    "manifeste": Manifeste,
    "connaissement": Connaissement,
    "bad": BonADelivrer,
    "dum": DUM,
    "packing_list": PackingList,
    "quittance": Quittance,
    "ectn": ECTN
}

logger = get_logger(__name__)

SCHEMA_FIELDS = {
    "manifeste": "numero_manifeste, nom_navire, numero_voyage, port_chargement, port_dechargement, numero_connaissement, poids_brut, nombre_colis, nature_colis, designation_commerciale, nif_destinataire",
    "connaissement": "numero_connaissement, chargeur, destinataire, nom_navire, port_chargement, port_dechargement, description_marchandises, poids_brut, numero_domiciliation",
    "bad": "raison_sociale_destinataire, numero_connaissement, numero_manifeste, nom_navire, poids_brut, date_validite",
    "dum": "bureau_douane, regime_douanier, nif_importateur, code_tarifaire, valeur_caf, origine, numero_domiciliation, numero_connaissement, poids_brut, numero_conteneur",
    "packing_list": "chargeur, destinataire, numero_conteneur, numero_facture, poids_net, poids_brut, dimensions, nombre_colis, contenu_detaille",
    "quittance": "numero_escale, nom_navire, numero_connaissement, numero_conteneur, frais_acconage, frais_magasinage, tva, montant_total",
    "ectn": "numero_besc, nom_navire, chargeur, destinataire, numero_conteneur, port_chargement, port_dechargement, valeur_fret, incoterm, poids_brut",
}

LAYOUT_HINTS = {
    "packing_list": """Layout rules for PACKING LIST documents:
- chargeur: FIRST LINE of document - company name (e.g. "NANSHA AUTOMOBILE GROUP LIMITED")
- destinataire: Find "TO: M/S" or "TO:" and extract the name that follows. Example: "TO: M/S ABDALLAH MOHAMMED RAMZI" -> "ABDALLAH MOHAMMED RAMZI"
- numero_facture: Find "Invoice No." or "Invoice No" and extract the value. Example: "Invoice No.: LY-M20250923893C-1" -> "LY-M20250923893C-1"
- poids_net: Look for "Net Weight" or "Net Weight (KG)" - extract the number (e.g. 1205)
- poids_brut: Look for "Gross Weight" or "Gross Weight (KG)" - extract the number (e.g. 1205)  
- dimensions: Look for "Measurement" or "Volume (M3)" - extract the number (e.g. 12.68)
- nombre_colis: Look for "Quantity" or "Quantity (UNIT)" - extract the number (e.g. 1)
- contenu_detaille: Copy the goods description exactly, exclude weight/measurements
- numero_conteneur: Container number if present (e.g. MSCU1234567-5)

IMPORTANT: destinataire and numero_facture are usually in the document header section. Scan carefully for these patterns.
""",
    "connaissement": """Layout rules for BILL OF LADING / CONNAISSEMENT:
- chargeur: "Shipper", "Chargeur", "Expéditeur". Extract FULL name and complete address.
- destinataire: "Consignee", "Destinataire" — not the notify party. Extract FULL name and complete address.
- nom_navire: Include the vessel name AND the voyage number (e.g. "CMA CGM MEDITERRANEA - VOY 0924S")
- numero_domiciliation: Algerian bank domiciliation number, often labeled "N° Domiciliation" or "Domiciliation Bancaire"
""",
    "dum": """Layout rules for DUM (Déclaration Unique en Douane):
- nif_importateur: labeled "NIF" — numeric identifier of the importer
- regime_douanier: 2-digit code, e.g. "10", "31", "40"
- valeur_caf: CAF/CIF value in DZD — look for "Valeur CAF", "Valeur en Douane"
- numero_domiciliation: bank domiciliation number
""",
}


def _build_prompt(text: str, document_type: str) -> str:
    if document_type not in SCHEMA_FIELDS:
        document_type = "connaissement"

    fields_to_extract = SCHEMA_FIELDS[document_type]
    layout_hint = LAYOUT_HINTS.get(document_type, "")

    return f"""Extract {document_type} data into a JSON object.
Fields to extract: {fields_to_extract}
{layout_hint}
Critical Rules:
- Output MUST be a single flat JSON object.
- Each field value must be a string or a number (or null), NEVER an object.
- For companies (chargeur, destinataire), combine name and address into a single string.
- Numbers: Copy exactly with decimals. No units.
- For dimensions: Extract as a string (e.g. "12.68") or a number.
- No explanation or markdown.
- IMPORTANT: For each field, estimate your confidence level from 0.0 to 1.0 based on OCR clarity. 
- Return a separate field called "_confidence" which is a JSON object mapping each field name to its score.

Text:
{text}
"""

def _parse_and_validate(result: str, text: str, document_type: str) -> dict:
    def validate_data(data: dict) -> dict:
        schema = SCHEMA_MODELS.get(document_type)
        if schema:
            # Remove _confidence temporarily to avoid validation error if extra fields not allowed
            confidence = data.pop("_confidence", None)
            try:
                validated = schema(**data).model_dump()
                if confidence:
                    validated["_confidence"] = confidence
                return validated
            except Exception as e:
                logger.error(f"Pydantic validation error: {e}")
                # Put it back if validation failed
                if confidence:
                    data["_confidence"] = confidence
                return data
        return data

    try:
        extracted = json.loads(result)
        if not isinstance(extracted, dict):
            logger.warning(f"LLM returned non-dictionary JSON: {extracted}. Defaulting to empty dict.")
            extracted = {}
            
        if document_type == "packing_list" and not extracted.get("destinataire"):
            extracted["destinataire"] = extract_destinataire_fallback(text)
        return validate_data(extracted)
    except json.JSONDecodeError as e:
        logger.error("=== JSON PARSING ERROR ===")
        logger.error(f"Error: {e}")
        logger.error(f"Raw LLM result: {repr(result)}")
        
        cleaned = result.strip().removeprefix("```json").removesuffix("```").strip()
        try:
            extracted = json.loads(cleaned)
            if not isinstance(extracted, dict):
                logger.warning(f"LLM returned non-dictionary JSON after cleanup: {extracted}. Defaulting to empty dict.")
                extracted = {}
                
            if document_type == "packing_list" and not extracted.get("destinataire"):
                extracted["destinataire"] = extract_destinataire_fallback(text)
            return validate_data(extracted)
        except json.JSONDecodeError:
            logger.warning("Failed to parse JSON, returning empty dict")
            return {}

def extract_fields(text: str, document_type: str) -> dict:
    """Synchronous extraction for legacy routes."""
    prompt = _build_prompt(text, document_type)
    result = query_llm(prompt)
    return _parse_and_validate(result, text, document_type)

async def extract_fields_async(text: str, document_type: str, stream_queue: asyncio.Queue = None) -> dict:
    """Asynchronous extraction for streaming routes."""
    prompt = _build_prompt(text, document_type)
    result = ""
    async for chunk in query_llm_stream(prompt):
        result += chunk
        if stream_queue:
            safe_chunk = json.dumps({"chunk": chunk})
            await stream_queue.put(f"data: {safe_chunk}\n\n")
            
    if stream_queue:
        await stream_queue.put(None) # EOF marker

    return _parse_and_validate(result, text, document_type)

def extract_destinataire_fallback(text: str) -> str:
    """Fallback pattern matching for destinataire extraction"""
    lines = text.split('\n')
    
    for line in lines:
        line_upper = line.upper()
        if "TO: M/S" in line_upper or "TO M/S" in line_upper:
            if "M/S" in line_upper:
                parts = line.split("M/S")
                if len(parts) > 1:
                    name = parts[1].strip()
                    name = name.strip(":,; ")
                    if name and len(name) > 2:
                        return name
            elif len(parts) == 1:
                line_idx = lines.index(line)
                if line_idx + 1 < len(lines):
                    next_line = lines[line_idx + 1].strip()
                    if next_line and len(next_line) > 2 and not any(x in next_line.upper() for x in ["NO", "DATE", "FROM", "TO"]):
                        return next_line
        
        if "TO:" in line_upper:
            parts = line.split("TO:")
            if len(parts) > 1:
                name = parts[1].strip()
                if name and len(name) > 2:
                    return name
    
    return None