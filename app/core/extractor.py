import json
from app.services.ollama_service import query_llm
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
    "packing_list": "chargeur, destinataire, numero_conteneur, numero_facture, poids_net, poids_brut, nombre_colis, contenu_detaille",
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
- nombre_colis: Look for "Quantity" or "Quantity (UNIT)" - extract the number (e.g. 1)
- contenu_detaille: Copy the goods description exactly, exclude weight/measurements
- numero_conteneur: Container number if present (e.g. MSCU1234567-5)

IMPORTANT: destinataire and numero_facture are usually in the document header section. Scan carefully for these patterns.
""",
    "connaissement": """Layout rules for BILL OF LADING / CONNAISSEMENT:
- chargeur: "Shipper", "Chargeur", "Expéditeur"
- destinataire: "Consignee", "Destinataire" — not the notify party
- numero_domiciliation: Algerian bank domiciliation number, often labeled "N° Domiciliation" or "Domiciliation Bancaire"
""",
    "dum": """Layout rules for DUM (Déclaration Unique en Douane):
- nif_importateur: labeled "NIF" — numeric identifier of the importer
- regime_douanier: 2-digit code, e.g. "10", "31", "40"
- valeur_caf: CAF/CIF value in DZD — look for "Valeur CAF", "Valeur en Douane"
- numero_domiciliation: bank domiciliation number
""",
}


def extract_fields(text: str, document_type: str) -> dict:
    fields = SCHEMA_FIELDS.get(document_type, "")
    layout_hint = LAYOUT_HINTS.get(document_type, "")

    prompt = f"""You are extracting data from an Algerian port document of type: {document_type}.

Extract only these fields: {fields}

{layout_hint}
General rules:
- Return only a flat JSON object with exactly these field names
- ONLY extract values explicitly present in the document text — do NOT guess, infer, or invent values
- If a field is not found verbatim in the text, set it to null — never substitute a plausible value
- For numeric fields (poids_net, poids_brut, nombre_colis, etc.), copy the exact number from the document, no units
- No explanation, no markdown, no nested objects
- CRITICAL: For packing lists, carefully scan the entire document for "TO: M/S", "TO:", "Invoice No." - these fields are often in the header section
- For destinataire: search line by line for patterns containing "TO" followed by "M/S" or ":" - the name may be separated by spaces or on the next line
- If "TO: M/S" is found, extract everything after it on the same line or the next complete line that looks like a name

Document text:
{text}
"""
    result = query_llm(prompt)

    def validate_data(data: dict) -> dict:
        schema = SCHEMA_MODELS.get(document_type)
        if schema:
            try:
                # Pydantic strips out any hallucinated keys not in the schema
                return schema(**data).model_dump()
            except Exception as e:
                logger.error(f"Pydantic validation error: {e}")
                return data
        return data

    try:
        extracted = json.loads(result)
        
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
            if document_type == "packing_list" and not extracted.get("destinataire"):
                extracted["destinataire"] = extract_destinataire_fallback(text)
            return validate_data(extracted)
        except json.JSONDecodeError:
            logger.warning("Failed to parse JSON, returning empty dict")
            return {}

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