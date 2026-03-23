def validate_documents(documents: list[dict]) -> dict:
    errors = []

    # collect shared fields across all documents
    container_numbers = set()
    weights = set()
    bl_numbers = set()
    nif_values = set()

    for doc in documents:
        if doc.get("numero_conteneur"):
            container_numbers.add(doc["numero_conteneur"])
        if doc.get("poids_brut"):
            weights.add(doc["poids_brut"])
        if doc.get("numero_connaissement"):
            bl_numbers.add(doc["numero_connaissement"])
        if doc.get("nif_importateur") or doc.get("nif_destinataire"):
            nif = doc.get("nif_importateur") or doc.get("nif_destinataire")
            nif_values.add(nif)

    if len(container_numbers) > 1:
        errors.append(f"container number mismatch: {container_numbers}")

    if len(weights) > 1:
        errors.append(f"gross weight mismatch: {weights}")

    if len(bl_numbers) > 1:
        errors.append(f"bill of lading number mismatch: {bl_numbers}")

    if len(nif_values) > 1:
        errors.append(f"NIF mismatch across documents: {nif_values}")

    return {
        "valid": len(errors) == 0,
        "errors": errors
    }