def validate_documents(documents: list[dict]) -> dict:
    errors = []

    # check container number consistency
    container_numbers = set()
    for doc in documents:
        if "container_number" in doc:
            container_numbers.add(doc["container_number"])
    if len(container_numbers) > 1:
        errors.append(f"container number mismatch: {container_numbers}")

    # check weight consistency
    weights = set()
    for doc in documents:
        if "weight" in doc:
            weights.add(doc["weight"])
    if len(weights) > 1:
        errors.append(f"weight mismatch: {weights}")

    # check HS code presence
    for doc in documents:
        if "hs_code" in doc and not doc["hs_code"]:
            errors.append("missing HS code in one or more documents")

    return {
        "valid": len(errors) == 0,
        "errors": errors
    }