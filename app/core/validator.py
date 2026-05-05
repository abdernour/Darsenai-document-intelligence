def validate_documents(documents: list[dict]) -> dict:
    errors = []

    container_numbers = set()
    weights = set()
    bl_numbers = set()
    nif_values = set()

    for doc in documents:
        if doc.get("numero_conteneur"):
            container_numbers.add(str(doc["numero_conteneur"]).strip())
        if doc.get("poids_brut"):
            try:
                # Convert to float to handle 4850 vs 4850.0 discrepancies
                w = float(str(doc["poids_brut"]).strip().replace(',', '.'))
                weights.add(w)
            except ValueError:
                weights.add(str(doc["poids_brut"]).strip())
        if doc.get("numero_connaissement"):
            bl_numbers.add(str(doc["numero_connaissement"]).strip())
        if doc.get("nif_importateur") or doc.get("nif_destinataire"):
            nif = doc.get("nif_importateur") or doc.get("nif_destinataire")
            nif_values.add(str(nif).strip())

    if len(container_numbers) > 1:
        errors.append(f"numéro de conteneur incohérent : {container_numbers}")
    if len(weights) > 1:
        errors.append(f"poids brut incohérent : {weights}")
    if len(bl_numbers) > 1:
        errors.append(f"numéro de connaissement incohérent : {bl_numbers}")
    if len(nif_values) > 1:
        errors.append(f"NIF incohérent entre documents : {nif_values}")

    return {
        "valid": len(errors) == 0,
        "errors": errors
    }