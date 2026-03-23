from pydantic import BaseModel

class Connaissement(BaseModel):
    numero_connaissement: str | None = None
    chargeur: str | None = None
    destinataire: str | None = None
    notify_party: str | None = None
    nom_navire: str | None = None
    port_chargement: str | None = None
    port_dechargement: str | None = None
    description_marchandises: str | None = None
    poids_brut: float | None = None
    nombre_originaux: str | None = None
    fret_payable: str | None = None
    numero_domiciliation: str | None = None