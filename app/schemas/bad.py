from pydantic import BaseModel

class BonADelivrer(BaseModel):
    raison_sociale_destinataire: str | None = None
    numero_connaissement: str | None = None
    numero_manifeste: str | None = None
    article_manifeste: str | None = None
    nom_navire: str | None = None
    poids_brut: float | None = None
    date_validite: str | None = None
    cachet_consignataire: str | None = None