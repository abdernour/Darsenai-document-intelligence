import json
from app.services.ollama_service import query_llm

SCHEMA_FIELDS = {
    "manifeste": "numero_manifeste, nom_navire, numero_voyage, port_chargement, port_dechargement, numero_connaissement, poids_brut, nombre_colis, nature_colis, designation_commerciale, nif_destinataire",
    "connaissement": "numero_connaissement, chargeur, destinataire, nom_navire, port_chargement, port_dechargement, description_marchandises, poids_brut, numero_domiciliation",
    "bad": "raison_sociale_destinataire, numero_connaissement, numero_manifeste, nom_navire, poids_brut, date_validite",
    "dum": "bureau_douane, regime_douanier, nif_importateur, code_tarifaire, valeur_caf, origine, numero_domiciliation, numero_connaissement, poids_brut, numero_conteneur",
    "packing_list": "chargeur, destinataire, numero_conteneur, poids_net, poids_brut, nombre_colis, contenu_detaille",
    "quittance": "numero_escale, nom_navire, numero_connaissement, numero_conteneur, frais_acconage, frais_magasinage, tva, montant_total",
    "ectn": "numero_besc, nom_navire, chargeur, destinataire, numero_conteneur, port_chargement, port_dechargement, valeur_fret, incoterm, poids_brut",
}


def extract_fields(text: str, document_type: str) -> dict:
    fields = SCHEMA_FIELDS.get(document_type, "")

    prompt = f"""You are extracting data from an Algerian port document of type: {document_type}.

Extract only these fields: {fields}

Rules:
- Return only a flat JSON object with exactly these field names
- If a field is not found in the text, set it to null
- No explanation, no markdown, no nested objects

Document text:
{text}
"""
    result = query_llm(prompt)

    try:
        return json.loads(result)
    except json.JSONDecodeError:
        cleaned = result.strip().removeprefix("```json").removesuffix("```").strip()
        return json.loads(cleaned)