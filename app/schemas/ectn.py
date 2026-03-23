from pydantic import BaseModel

class ECTN(BaseModel):
    numero_besc: str | None = None
    date_embarquement: str | None = None
    nom_navire: str | None = None
    chargeur: str | None = None
    destinataire: str | None = None
    numero_conteneur: str | None = None
    port_chargement: str | None = None
    port_dechargement: str | None = None
    valeur_fret: float | None = None
    incoterm: str | None = None
    poids_brut: float | None = None
    code_tarifaire: str | None = None