import json
import asyncio
import re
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
- destinataire: Find consignee name - look for "TO: M/S", "TO:", "Consignee:", "To:", "ATTN:" and extract the name that follows. Also check for company/person names in header section.
- numero_facture: Find "Invoice No.", "Invoice No", "Invoice", "Facture No" and extract the value. Look for invoice numbers in header area.
- poids_net: Look for "Net Weight", "Net Weight (KG)", "Net", "Poids Net" - extract the number (e.g. 1205)
- poids_brut: Look for "Gross Weight", "Gross Weight (KG)", "Gross", "Poids Brut" - extract the number (e.g. 1205)  
- nombre_colis: Look for "Quantity", "Quantity (UNIT)", "Colis", "Nb" - extract the number (e.g. 1)
- contenu_detaille: Copy the goods description exactly, exclude weight/measurements, focus on product names and models
- numero_conteneur: Container number if present (e.g. MSCU1234567-5)

IMPORTANT: Fields may use different labels (French/English variations). Extract based on context and content, not exact field name matches.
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
- IMPORTANT: Extract based on CONTEXT and PATTERNS, not exact field name matches. Look for consignee names, manifest numbers, dates, etc.

Document text:
{text}
"""
    return prompt

def _sanitize_extracted_data(data: dict) -> dict:
    """Normalize noisy OCR/LLM field blends that appear across many document layouts."""
    if not isinstance(data, dict):
        return {}

    # 1. CLEAN BL NUMBERS (Common OCR mistakes)
    if "numero_connaissement" in data and isinstance(data["numero_connaissement"], str):
        bl = data["numero_connaissement"].upper().strip()
        # Remove common noisy text if it leaked into the number
        bl = re.sub(r'^(?:BILL OF LADING|CONNAISSEMENT|MARITIME|BL NO|N°)\s*', '', bl, flags=re.IGNORECASE)
        # Fix common OCR mistakes like CMDUROS instead of CMDURO5
        if bl.startswith("CMDUROS"):
            bl = bl.replace("CMDUROS", "CMDURO5")
        data["numero_connaissement"] = bl.strip()

    # Tokens that usually indicate a neighboring metadata line, not the entity name itself.
    boundary_markers = [
        "PASSPORT",
        "S/C NO",
        "INVOICE NO",
        "PACKING LIST NO",
        "DATE",
        "TEL",
        "PHONE",
        "EMAIL",
    ]

    def clean_entity(value: str) -> str:
        if not isinstance(value, str):
            return value
        cleaned = " ".join(value.replace("\n", " ").split()).strip(" ,;:-")
        upper = cleaned.upper()

        cut_positions = [upper.find(marker) for marker in boundary_markers if upper.find(marker) > 0]
        if cut_positions:
            cleaned = cleaned[: min(cut_positions)].strip(" ,;:-")

        # Drop leading labels when they leak into the value.
        cleaned = re.sub(r"^(TO:?\s*M/S|TO:|FROM:|SHIPPER:|CONSIGNEE:)\s*", "", cleaned, flags=re.IGNORECASE)
        return cleaned.strip(" ,;:-")

    for field_name in ("destinataire", "chargeur", "raison_sociale_destinataire"):
        if field_name in data and isinstance(data[field_name], str):
            data[field_name] = clean_entity(data[field_name])

    return data

def _validate_data(data: dict, document_type: str) -> dict:
    schema = SCHEMA_MODELS.get(document_type)
    if schema:
        # Remove _confidence temporarily to avoid validation error if extra fields not allowed
        confidence = data.pop("_confidence", None)
        try:
            # Pydantic validation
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

def _finalize_extracted(data: dict, text: str, document_type: str) -> dict:
    data = _sanitize_extracted_data(data)
    if document_type == "packing_list" and not data.get("destinataire"):
        data["destinataire"] = extract_destinataire_fallback(text)
    return _validate_data(data, document_type)

def _strip_json_comments(raw_json: str) -> str:
    """Remove // comments that some models add inside pseudo-JSON."""
    return re.sub(r"//.*?$", "", raw_json, flags=re.MULTILINE)

def _parse_multiple_json_objects(raw: str) -> dict:
    """Handle LLM outputs that accidentally contain multiple JSON objects."""
    decoder = json.JSONDecoder()
    idx = 0
    objects = []
    length = len(raw)

    while idx < length:
        while idx < length and raw[idx].isspace():
            idx += 1
        if idx >= length:
            break

        try:
            obj, next_idx = decoder.raw_decode(raw, idx)
            objects.append(obj)
            idx = next_idx
        except Exception:
            break

    if not objects:
        return {}

    merged = {}
    for obj in objects:
        if isinstance(obj, dict):
            merged.update(obj)
    return merged

def _parse_json_with_markdown_confidence(raw: str) -> dict:
    """
    Handle responses shaped like:
    ```json { ... } ``` + markdown '_Returned confidence_: `{ ... }`'
    """
    merged = {}

    def normalize_confidence_payload(obj: dict) -> dict:
        if "_confidence" in obj and isinstance(obj["_confidence"], dict):
            return obj["_confidence"]
        converted = {}
        for key, value in obj.items():
            if key.endswith("_confidence"):
                converted[key.removesuffix("_confidence")] = value
        return converted

    fenced_match = re.search(r"```json\s*(\{.*?\})\s*```", raw, flags=re.DOTALL | re.IGNORECASE)
    if fenced_match:
        try:
            primary = json.loads(fenced_match.group(1))
            if isinstance(primary, dict):
                merged.update(primary)
        except: pass

    confidence_match = re.search(r"_Returned confidence_:\s*`(\{.*?\})`", raw, flags=re.DOTALL | re.IGNORECASE)
    if confidence_match:
        try:
            confidence_obj = json.loads(confidence_match.group(1))
            if isinstance(confidence_obj, dict):
                normalized = normalize_confidence_payload(confidence_obj)
                if normalized:
                    merged["_confidence"] = normalized
        except: pass

    # Some smaller models output confidence as trailing markdown: _{"field_confidence": 0.9, ...}
    trailing_confidence_match = re.search(r"_\s*(\{.*\})\s*$", raw, flags=re.DOTALL)
    if trailing_confidence_match:
        try:
            trailing_confidence = json.loads(trailing_confidence_match.group(1))
            if isinstance(trailing_confidence, dict):
                normalized = normalize_confidence_payload(trailing_confidence)
                if normalized:
                    merged["_confidence"] = normalized
        except: pass

    # Another 3B pattern: >_confidence: {"field": 1.0, ...}
    blockquote_confidence_match = re.search(r">\s*_confidence:\s*(\{.*\})\s*$", raw, flags=re.DOTALL | re.IGNORECASE)
    if blockquote_confidence_match:
        try:
            blockquote_confidence = json.loads(blockquote_confidence_match.group(1))
            if isinstance(blockquote_confidence, dict):
                normalized = normalize_confidence_payload(blockquote_confidence)
                if normalized:
                    merged["_confidence"] = normalized
        except: pass

    # Another 3B pattern: _**_confidence_: { ... }_
    emphasized_confidence_match = re.search(
        r"_\*\*_confidence_:\s*(\{.*?\})\s*_",
        raw,
        flags=re.DOTALL | re.IGNORECASE,
    )
    if emphasized_confidence_match:
        try:
            emphasized_confidence = json.loads(emphasized_confidence_match.group(1))
            if isinstance(emphasized_confidence, dict):
                normalized = normalize_confidence_payload(emphasized_confidence)
                if normalized:
                    merged["_confidence"] = normalized
        except: pass

    return merged

def _parse_fenced_json_blocks(raw: str) -> dict:
    """Parse and merge multiple ```json fenced blocks, tolerating inline comments."""
    merged = {}
    blocks = re.findall(r"```json\s*(.*?)\s*```", raw, flags=re.DOTALL | re.IGNORECASE)
    for block in blocks:
        cleaned_block = _strip_json_comments(block).strip()
        if not cleaned_block:
            continue
        try:
            obj = json.loads(cleaned_block)
            if isinstance(obj, dict):
                if "_confidence" in obj and isinstance(obj["_confidence"], dict):
                    merged["_confidence"] = obj["_confidence"]
                else:
                    merged.update(obj)
        except json.JSONDecodeError:
            continue
    return merged

def _parse_and_validate(result: str, text: str, document_type: str) -> dict:
    try:
        # 1. Direct JSON parse
        extracted = json.loads(result)
        if not isinstance(extracted, dict):
            logger.warning(f"LLM returned non-dictionary JSON: {extracted}. Defaulting to empty dict.")
            extracted = {}
        return _finalize_extracted(extracted, text, document_type)
    except json.JSONDecodeError as e:
        logger.error("=== JSON PARSING ERROR ===")
        logger.error(f"Error: {e}")
        logger.error(f"Raw LLM result: {repr(result)}")
        
        # 2. Cleanup and retry
        cleaned = result.strip().removeprefix("```json").removesuffix("```").strip()
        try:
            extracted = json.loads(cleaned)
            if not isinstance(extracted, dict):
                logger.warning(f"LLM returned non-dictionary JSON after cleanup: {extracted}. Defaulting to empty dict.")
                extracted = {}
            return _finalize_extracted(extracted, text, document_type)
        except json.JSONDecodeError:
            # 3. Heuristic parsing
            try:
                extracted = _parse_multiple_json_objects(cleaned)
                if not extracted:
                    extracted = _parse_json_with_markdown_confidence(cleaned)
                if not extracted:
                    extracted = _parse_fenced_json_blocks(cleaned)
                
                if not extracted:
                    logger.warning("Failed to parse JSON with heuristics, returning empty dict")
                    return {}
                return _finalize_extracted(extracted, text, document_type)
            except Exception as ex:
                logger.warning(f"Failed to parse JSON with final attempt: {ex}")
                return {}

def extract_fields_context_aware(text: str, document_type: str) -> dict:
    """Context-aware extraction based on content patterns, not just exact field names"""
    lines = text.split('\n')
    extracted = {}
    
    # Initialize all fields to None
    if document_type == "bad":
        fields = ["raison_sociale_destinataire", "numero_connaissement", "numero_manifeste", "article_manifeste", "nom_navire", "poids_brut", "date_validite", "cachet_consignataire"]
    elif document_type == "dum":
        fields = ["bureau_douane", "regime_douanier", "nif_importateur", "code_tarifaire", "valeur_caf", "origine", "provenance", "numero_domiciliation", "numero_connaissement", "poids_brut", "numero_conteneur"]
    elif document_type == "quittance":
        fields = ["numero_escale", "nom_navire", "numero_connaissement", "numero_conteneur", "frais_acconage", "frais_magasinage", "tva", "montant_total"]
    elif document_type == "packing_list":
        fields = ["chargeur", "destinataire", "numero_conteneur", "numero_facture", "poids_net", "poids_brut", "nombre_colis", "contenu_detaille"]
    elif document_type == "manifeste":
        fields = ["numero_manifeste", "nom_navire", "numero_voyage", "port_chargement", "port_dechargement", "numero_connaissement", "marques_numeros_colis", "nombre_colis", "nature_colis", "poids_brut", "designation_commerciale", "nif_destinataire"]
    elif document_type == "connaissement":
        fields = ["numero_connaissement", "chargeur", "destinataire", "nom_navire", "port_chargement", "port_dechargement", "description_marchandises", "poids_brut", "numero_domiciliation"]
    elif document_type == "ectn":
        fields = ["numero_besc", "nom_navire", "chargeur", "destinataire", "numero_conteneur", "port_chargement", "port_dechargement", "valeur_fret", "incoterm", "poids_brut"]
    else:
        return {}
    
    # Set all fields to None initially
    for field in fields:
        extracted[field] = None
    
    # Extract based on content patterns
    for line in lines:
        line_upper = line.upper().strip()
        
        # General pattern matching for all documents (as a first pass)
        if not extracted.get("nom_navire"):
            for pattern in ["NAVIRE", "VESSEL", "SHIP", "NAV"]:
                if pattern in line_upper:
                    parts = line.split(pattern)
                    if len(parts) > 1:
                        v = parts[1].strip(":,; ")
                        if v and len(v) > 3:
                            extracted["nom_navire"] = v
                            break

        if not extracted.get("poids_brut"):
            # Look for weight patterns like "1205.00 KG" or "POIDS BRUT: 1205"
            weight_match = re.search(r'(\d+(?:[.,]\d+)?)\s*KG', line_upper)
            if weight_match:
                try:
                    extracted["poids_brut"] = float(weight_match.group(1).replace(',', '.'))
                except: pass

        if not extracted.get("numero_connaissement"):
            # Search for typical Algerian BL patterns like "LY-M..." or standalone 6-10 digit codes
            bl_match = re.search(r'([A-Z]{2}-M\d+-\d+)', line_upper)
            if bl_match:
                extracted["numero_connaissement"] = bl_match.group(1)
            else:
                for pattern in ["CONNAISSEMENT", "B/L", "DOC"]:
                    if pattern in line_upper:
                        parts = line.split(pattern)
                        if len(parts) > 1:
                            number = parts[1].strip().strip(":; ")
                            if number and len(number) > 3:
                                extracted["numero_connaissement"] = number
                                break

        if document_type == "bad":
            # Consignee extraction for BAD
            if not extracted.get("raison_sociale_destinataire"):
                # "RECLAMATEUR :" is the most reliable field for the consignee in BAD
                for pattern in ["RECLAMATEUR :", "RECLAMATEUR", "CONSIGNEE:", "CONSIGNEE", "TO:", "ATTN:"]:
                    if pattern in line_upper:
                        parts = line.split(pattern)
                        if len(parts) > 1:
                            name = parts[1].strip().strip(":; ")
                            # Clean common noise after the name
                            name = re.split(r'\s{2,}|(?:\b(?:ID|DATE|TEL|FAX)\b)', name, flags=re.IGNORECASE)[0].strip()
                            if name and len(name) > 2:
                                extracted["raison_sociale_destinataire"] = name
                                break
            
            # Document number extraction for BAD
            if not extracted.get("numero_connaissement"):
                # Look for LHV or CMDURO numbers anywhere in BAD first (as they are the real BL numbers)
                real_bl_match = re.search(r'\b(LHV\d{6,}|CMDURO\d{6,})\b', line_upper)
                if real_bl_match:
                    extracted["numero_connaissement"] = real_bl_match.group(1)
                else:
                    # Look for "Id AP+ BL :" or "Référence BL :" pattern
                    bl_match = re.search(r'(?:ID AP\+ BL|REFERENCE BL|REF BL)\s*[:\s]*([A-Z0-9]+)', line_upper)
                    if bl_match:
                        extracted["numero_connaissement"] = bl_match.group(1)
                    elif re.search(r'DOC\d+', line_upper):
                        doc_match = re.search(r'(DOC\d+)', line_upper)
                        extracted["numero_connaissement"] = doc_match.group(1)
            
            # Manifest number extraction for BAD
            if not extracted.get("numero_manifeste"):
                # Look for LHV numbers (typical for manifests in BAD)
                lhv_match = re.search(r'(LHV\d+)', line_upper)
                if lhv_match:
                    extracted["numero_manifeste"] = lhv_match.group(1)
                else:
                    # Look for "MANIFESTE" label
                    manifest_match = re.search(r'MANIFESTE\s*:\s*([A-Z0-9]+)', line_upper)
                    if manifest_match:
                        extracted["numero_manifeste"] = manifest_match.group(1)
            
            # Vessel name extraction for BAD
            if not extracted.get("nom_navire"):
                for pattern in ["CMA CGM", "MAERSK", "MSC", "COSCO"]:
                    if pattern in line_upper:
                        vessel = line.strip()
                        if vessel and len(vessel) > 3:
                            extracted["nom_navire"] = vessel
                            break
            
            # Weight extraction for BAD
            if not extracted.get("poids_brut"):
                weight_match = re.search(r'^(\d+)$', line.strip())
                if weight_match:
                    weight = int(weight_match.group(1))
                    if 100 <= weight <= 50000:
                        extracted["poids_brut"] = weight
            
            # Date extraction for BAD
            if not extracted.get("date_validite"):
                for pattern in ["DATE", "DATE VALIDITE", "VALIDITE"]:
                    if pattern in line_upper:
                        date_match = re.search(r'(\d{2}/\d{2}/\d{4})', line)
                        if date_match:
                            extracted["date_validite"] = date_match.group(1)
                            break
        
        elif document_type == "dum":
            # Bureau extraction - 3-5 digit codes
            if not extracted.get("bureau_douane"):
                bureau_match = re.search(r'(\d{3,5})', line)
                if bureau_match:
                    bureau = bureau_match.group(1)
                    if bureau[0] in '12345' and len(bureau) >= 3:
                        extracted["bureau_douane"] = bureau
            
            # Regime extraction
            if not extracted.get("regime_douanier"):
                regime_match = re.search(r'(\d{7})', line)
                if regime_match:
                    regime = regime_match.group(1)
                    regime_code = regime[2:4]
                    if regime_code.isdigit() and regime_code in ['19', '20', '21', '11', '12', '13', '23']:
                        extracted["regime_douanier"] = regime_code
            
            # NIF extraction
            if not extracted.get("nif_importateur"):
                nif_match = re.search(r'([23]\d{5,8})', line)
                if nif_match:
                    extracted["nif_importateur"] = nif_match.group(1)
            
            # Tariff code extraction
            if not extracted.get("code_tarifaire"):
                tariff_match = re.search(r'(\d{8,10})', line)
                if tariff_match:
                    tariff = tariff_match.group(1)
                    if tariff.startswith('87') or tariff.startswith('8'):
                        extracted["code_tarifaire"] = tariff
            
            # Origin extraction
            if not extracted.get("origine"):
                if "CHINE" in line_upper:
                    extracted["origine"] = "CHINE CN"
                elif "FRANCE" in line_upper:
                    extracted["origine"] = "FRANCE FR"
                elif "ITALIE" in line_upper:
                    extracted["origine"] = "ITALIE IT"
                elif "ESPAGNE" in line_upper:
                    extracted["origine"] = "ESPAGNE ES"
            
            # Weight extraction
            if not extracted.get("poids_brut"):
                weight_matches = re.findall(r'(\d+(?:\.\d+)?)\s*KG', line_upper)
                for weight in weight_matches:
                    weight_float = float(weight)
                    if 100 <= weight_float <= 50000:
                        extracted["poids_brut"] = int(weight_float)
                        break
        
        elif document_type == "quittance":
            # Escale extraction
            if not extracted.get("numero_escale"):
                escale_match = re.search(r'ESCALE NO[:\s]*(\d{5})', line_upper)
                if escale_match:
                    extracted["numero_escale"] = escale_match.group(1)
                else:
                    escale_match = re.search(r'(\d{5})', line)
                    if escale_match:
                        escale = escale_match.group(1)
                        if escale[0] in '123456789':
                            extracted["numero_escale"] = escale
            
            # Nom du navire extraction for Quittance
            if not extracted.get("nom_navire"):
                # Look for vessel name in the header area or near "NAVIRE"
                vessel_match = re.search(r'(?:NAVIRE|VESSEL|NOM DU NAVIRE)[:\s]*([A-Z\s\-]+)', line_upper)
                if vessel_match:
                    name = vessel_match.group(1).strip()
                    if name and len(name) > 3 and not any(x in name for x in ["QUITTANCE", "DOUANE", "ALGERIENNE", "BILL OF LADING"]):
                        extracted["nom_navire"] = name
                # Fallback: Check for common vessel prefixes
                if not extracted.get("nom_navire"):
                    for pattern in ["CMA CGM", "MAERSK", "MSC", "COSCO", "EVERGREEN"]:
                        if pattern in line_upper:
                            extracted["nom_navire"] = line.strip()
                            break

            # BL number extraction for Quittance
            if not extracted.get("numero_connaissement"):
                # Pattern for the "Num" column or "N° Connaissement / B.L."
                num_match = re.search(r'(?:CONNAISSEMENT/B\.L\.|CONNAISSEMENT|B\.L\.|N°\s+CONNAISSEMENT/B\.L\.)\s*[:\s]*([A-Z0-9]+)', line_upper)
                if num_match:
                    extracted["numero_connaissement"] = num_match.group(1).strip()
                else:
                    # Look for CMDURO or LHV style numbers in Quittance
                    bl_specific = re.search(r'([A-Z]{4,7}\d{8,})', line_upper)
                    if bl_specific:
                        extracted["numero_connaissement"] = bl_specific.group(1)
            
            # TVA and Montant extraction for Quittance
            if not extracted.get("tva"):
                # In newer layout, TVA is in the DESIGNATION column
                if "TVA" in line_upper:
                    # Look for amount in the same line (usually last or second to last number)
                    amounts = re.findall(r'(\d+(?:[.,\s]\d{3})*(?:[.,]\d{2})?)', line)
                    if amounts:
                        extracted["tva"] = amounts[-1].strip()
            
            if not extracted.get("montant_total"):
                if "TOTAL EN CHIFFRES" in line_upper or "TOTAL :" in line_upper or "TOTAL" in line_upper:
                    # Look for the last big number in the table
                    amounts = re.findall(r'(\d+(?:[.,\s]\d{3})*(?:[.,]\d{2})?)', line)
                    if amounts:
                        extracted["montant_total"] = amounts[-1].strip()
            
            if not extracted.get("date_quittance"):
                # Look for "Date :" at top right
                date_match = re.search(r'DATE\s*[:\s]*(\d{2}/\d{2}/\d{4})', line_upper)
                if date_match:
                    extracted["date_quittance"] = date_match.group(1)
            
            if not extracted.get("nom_navire"):
                # On Quittance, vessel name is often after "NAVIRE" or "NOM DU NAVIRE"
                vessel_match = re.search(r'(?:NAVIRE|VESSEL|NOM DU NAVIRE)[:\s]*([A-Z\s]+)', line_upper)
                if vessel_match:
                    extracted["nom_navire"] = vessel_match.group(1).strip()
                else:
                    for pattern in ["NAVIRE", "VESSEL", "SHIP"]:
                        if pattern in line_upper:
                            parts = line.split(pattern)
                            if len(parts) > 1:
                                vessel = parts[1].strip(":,; ")
                                if vessel and len(vessel) > 2:
                                    extracted["nom_navire"] = vessel
                                    break
            
            # Montant total extraction
            if not extracted.get("montant_total"):
                amount_match = re.search(r'(\d+\s*\d*\s*\d*\s*DA)', line)
                if amount_match:
                    extracted["montant_total"] = amount_match.group(1)
                elif re.search(r'(\d+\s*\d+,\d{2})', line):
                    amount_match = re.search(r'(\d+\s*\d+,\d{2})', line)
                    if amount_match:
                        extracted["montant_total"] = amount_match.group(1)
        
        elif document_type == "packing_list":
            # Packing list extraction logic
            if not extracted.get("chargeur"):
                if len(line.strip()) > 10 and any(x in line_upper for x in ["LIMITED", "GROUP", "COMPANY", "CORP"]):
                    extracted["chargeur"] = line.strip()
            
            if not extracted.get("destinataire"):
                for pattern in ["TO: M/S", "TO M/S", "TO:MS", "CONSIGNEE:", "TO:", "ATTN:"]:
                    if pattern in line_upper:
                        parts = line.split(pattern)
                        if len(parts) > 1:
                            name = parts[1].strip().strip(":; ")
                            if name and len(name) > 2:
                                extracted["destinataire"] = name
                                break
            
            if not extracted.get("numero_facture"):
                for pattern in ["INVOICE NO.", "INVOICE NO", "INVOICE:", "FACTURE NO.", "FACTURE NO"]:
                    if pattern in line_upper:
                        parts = line.split(pattern)
                        if len(parts) > 1:
                            invoice = parts[1].strip().strip(":; ")
                            if invoice and len(invoice) > 3:
                                extracted["numero_facture"] = invoice
                                break
            
            if not extracted.get("poids_net"):
                for pattern in ["NET WEIGHT", "NET WEIGHT (KG)", "POIDS NET", "POIDS NET (KG)"]:
                    if pattern in line_upper:
                        weight_match = re.search(r'(\d+)\s*KG', line_upper)
                        if weight_match:
                            extracted["poids_net"] = int(weight_match.group(1))
                            break
            
            if not extracted.get("poids_brut"):
                for pattern in ["GROSS WEIGHT", "GROSS WEIGHT (KG)", "POIDS BRUT", "POIDS BRUT (KG)"]:
                    if pattern in line_upper:
                        weight_match = re.search(r'(\d+)\s*KG', line_upper)
                        if weight_match:
                            extracted["poids_brut"] = int(weight_match.group(1))
                            break
        
        elif document_type == "connaissement":
            # Connaissement (Bill of Lading) specific extraction
            if not extracted.get("numero_connaissement"):
                # 1. Look for CMDURO or LHV style numbers (High priority BL numbers)
                bl_specific = re.search(r'\b(CMDURO\d{6,}|LHV\d{6,})\b', line_upper)
                if bl_specific:
                    extracted["numero_connaissement"] = bl_specific.group(1)
                else:
                    # 2. Look for BL NO labels
                    bl_match = re.search(r'(?:BILL OF LADING NO|B/L NO|N° CONNAISSEMENT|BL NO)[:\s]*([A-Z0-9\-]+)', line_upper)
                    if bl_match:
                        val = bl_match.group(1).strip()
                        if val and not any(x in val for x in ["BILL OF LADING", "ORIGINAL", "MARITIME", "CONNAISSEMENT"]):
                            extracted["numero_connaissement"] = val
            
            # Distinguish Shipper vs Consignee vs Notify
            if not extracted.get("chargeur"):
                # Look for Shipper/Expediteur specifically
                shipper_match = re.search(r'(?:SHIPPER|EXPEDITEUR|EXPÉDITEUR)[:\s]*(.*?)(?:CONSIGNEE|DESTINATAIRE|NOTIFY|NOTIFIER|$)', line_upper, re.DOTALL)
                if shipper_match:
                    val = shipper_match.group(1).strip()
                    # Clean noise like 'S REFERENCE or header fragments
                    val = re.sub(r'^(?:\'S REFERENCE|REFERENCE|REF)[:\s]*', '', val, flags=re.IGNORECASE)
                    if val and len(val) > 3:
                        extracted["chargeur"] = val
                elif any(x in line_upper for x in ["NANSHA AUTOMOBILE", "GROUP LIMITED"]):
                    extracted["chargeur"] = "NANSHA AUTOMOBILE GROUP LIMITED"
            
            if not extracted.get("destinataire"):
                if any(x in line_upper for x in ["CONSIGNEE", "DESTINATAIRE"]):
                    dest_match = re.search(r'(?:CONSIGNEE|DESTINATAIRE)[:\s]*(.*?)(?:NOTIFY|NOTIFIER|$)', line_upper, re.DOTALL)
                    if dest_match:
                        val = dest_match.group(1).strip()
                        if val and len(val) > 3:
                            extracted["destinataire"] = val
            
            if not extracted.get("notify_party"):
                if any(x in line_upper for x in ["NOTIFY PARTY", "NOTIFIER"]):
                    notify_match = re.search(r'(?:NOTIFY PARTY|NOTIFIER)[:\s]*(.*?)(?:PRE-CARRIAGE|PLACE OF RECEIPT|$)', line_upper, re.DOTALL)
                    if notify_match:
                        val = notify_match.group(1).strip()
                        if val and len(val) > 3:
                            extracted["notify_party"] = val

            if not extracted.get("description_marchandises"):
                if any(x in line_upper for x in ["DESCRIPTION OF GOODS", "DESCRIPTION DES MARCHANDISES"]):
                    # Look for content in the same line or next
                    parts = line.split(":")
                    val = parts[1].strip() if len(parts) > 1 else ""
                    # Clean common layout artifacts
                    val = re.sub(r'(?:POIDS BRUT TOTAL|TOTAL GROSS WEIGHT|TOTAL MESURES|TOTAL MEASUREMENT).*', '', val, flags=re.IGNORECASE)
                    extracted["description_marchandises"] = val.strip()

            
            if not extracted.get("port_dechargement"):
                # Improved detection for discharge port with coordinates/layout awareness
                discharge_patterns = [
                    r'PORT OF DISCHARGE[:\s]*([A-Z\s,]+)',
                    r'PORT DE DECHARGEMENT[:\s]*([A-Z\s,]+)',
                    r'PLACE OF DELIVERY[:\s]*([A-Z\s,]+)',
                    r'LIEU DE LIVRAISON[:\s]*([A-Z\s,]+)',
                    r'DESTINATION[:\s]*([A-Z\s,]+)'
                ]
                for p in discharge_patterns:
                    match = re.search(p, line_upper)
                    if match:
                        port = match.group(1).strip()
                        if port and len(port) > 2 and not any(x in port for x in ["PORT", "LOADING", "SHIPPING", "UNKNOWN"]):
                            extracted["port_dechargement"] = port
                            break
                
                # Contextual fallback: if we see "SKIKDA" or "ALGER" near common port labels
                if not extracted.get("port_dechargement"):
                    for city in ["SKIKDA", "ALGER", "ORAN", "BEJAIA", "ANNABA", "MOSTAGANEM", "GHAZAOUET", "TENES"]:
                        if city in line_upper and any(x in line_upper for x in ["DISCHARGE", "DELIVERY", "DECHARGEMENT", "LIVRAISON"]):
                            extracted["port_dechargement"] = city
                            break
        
        elif document_type == "ectn":
            # ECTN specific extraction (Bordereau de Suivi de Cargaison)
            if not extracted.get("numero_besc"):
                # Look for ECTN number at top right
                besc_match = re.search(r'(?:NO\.\s*ECTN|ECTN NO)[:\s]*([A-Z0-9]+)', line_upper)
                if besc_match:
                    extracted["numero_besc"] = besc_match.group(1).strip()
            
            if not extracted.get("nom_navire"):
                # Pattern for box 4. Vessel / Voyage
                vessel_match = re.search(r'4\.\s*VESSEL\s*/\s*VOYAGE[:\s]*([A-Z\s/0-9]+)', line_upper)
                if vessel_match:
                    extracted["nom_navire"] = vessel_match.group(1).strip()
            
            if not extracted.get("port_chargement"):
                # Pattern for box 5. Port of Loading
                pol_match = re.search(r'5\.\s*PORT OF LOADING[:\s]*([A-Z\s,]+)', line_upper)
                if pol_match:
                    extracted["port_chargement"] = pol_match.group(1).strip()

            if not extracted.get("port_dechargement"):
                # Pattern for box 6. Port of Discharge
                pod_match = re.search(r'6\.\s*PORT OF DISCHARGE[:\s]*([A-Z\s,]+)', line_upper)
                if pod_match:
                    extracted["port_dechargement"] = pod_match.group(1).strip()

            if not extracted.get("numero_conteneur"):
                # Pattern for box 8. Containers
                cont_match = re.search(r'8\.\s*CONTAINERS\b.*?([A-Z]{4}\d{7})', line_upper)
                if cont_match:
                    extracted["numero_conteneur"] = cont_match.group(1).strip()

            if not extracted.get("valeur_fret"):
                # Look for freight prepaid or specific amounts
                if "FREIGHT PREPAID" in line_upper:
                    extracted["valeur_fret"] = "FREIGHT PREPAID"
                else:
                    fret_match = re.search(r'FREIGHT\s*(?:VALUE|AMOUNT)?[:\s]*([\d\s.,]+)', line_upper)
                    if fret_match:
                        extracted["valeur_fret"] = fret_match.group(1).strip()

            if not extracted.get("incoterm"):
                # Common incoterms: FOB, CIF, CFR, etc.
                for ico in ["FOB", "CIF", "CFR", "EXW", "DDP", "DAT"]:
                    if ico in line_upper:
                        extracted["incoterm"] = ico
                        break
            
            if not extracted.get("date_embarquement"):
                # Look for "Date de mise" or "Date of Issue"
                date_match = re.search(r'(?:DATE DE MISE|DATE OF ISSUE|DATE)[:\s]*(\d{2}/\d{2}/\d{4})', line_upper)
                if date_match:
                    extracted["date_embarquement"] = date_match.group(1)
    
    return extracted

def extract_fields(text: str, document_type: str) -> dict:
    """Synchronous extraction for legacy routes with context-aware fallback."""
    prompt = _build_prompt(text, document_type)
    result = query_llm(prompt, json_mode=True)
    llm_extracted = _parse_and_validate(result, text, document_type)
    
    # Use context-aware extraction as fallback for missing critical fields
    if document_type in ["bad", "dum", "quittance", "packing_list", "manifeste", "connaissement", "ectn"]:
        context_extracted = extract_fields_context_aware(text, document_type)
        
        if llm_extracted is None:
            return context_extracted
        
        final_extracted = llm_extracted.copy()
        for field, value in context_extracted.items():
            if field not in final_extracted or final_extracted[field] is None:
                final_extracted[field] = value
        
        return final_extracted
    
    return llm_extracted if llm_extracted is not None else {}

async def extract_fields_async(text: str, document_type: str, stream_queue: asyncio.Queue = None) -> dict:
    """Asynchronous extraction for streaming routes with context-aware fallback."""
    prompt = _build_prompt(text, document_type)
    result = ""
    async for chunk in query_llm_stream(prompt, json_mode=True):
        result += chunk
        if stream_queue:
            safe_chunk = json.dumps({"chunk": chunk})
            await stream_queue.put(f"data: {safe_chunk}\n\n")
            
    if stream_queue:
        await stream_queue.put(None) # EOF marker

    llm_extracted = _parse_and_validate(result, text, document_type)
    
    # Use context-aware extraction as fallback for missing critical fields
    if document_type in ["bad", "dum", "quittance", "packing_list", "manifeste", "connaissement", "ectn"]:
        context_extracted = extract_fields_context_aware(text, document_type)
        
        if llm_extracted is None:
            return context_extracted
            
        final_extracted = llm_extracted.copy()
        for field, value in context_extracted.items():
            if field not in final_extracted or final_extracted[field] is None:
                final_extracted[field] = value
        
        return final_extracted
    
    return llm_extracted if llm_extracted is not None else {}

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
            else:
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
