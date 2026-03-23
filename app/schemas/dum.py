from pydantic import BaseModel

class DUM(BaseModel):
    bureau_douane: str | None = None
    code_bureau: str | None = None
    regime_douanier: str | None = None
    nif_importateur: str | None = None
    code_tarifaire: str | None = None
    valeur_caf: float | None = None
    origine: str | None = None
    provenance: str | None = None
    numero_domiciliation: str | None = None
    numero_connaissement: str | None = None
    poids_brut: float | None = None
    numero_conteneur: str | None = None