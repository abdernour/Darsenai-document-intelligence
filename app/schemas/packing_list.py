from pydantic import BaseModel

class PackingList(BaseModel):
    chargeur: str | None = None
    destinataire: str | None = None
    numero_conteneur: str | None = None
    numero_facture: str | None = None
    poids_net: float | None = None
    poids_brut: float | None = None
    dimensions: float | str | None = None
    nombre_colis: int | None = None
    contenu_detaille: str | None = None