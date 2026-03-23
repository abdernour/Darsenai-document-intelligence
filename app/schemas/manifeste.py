from pydantic import BaseModel

class Manifeste(BaseModel):
    numero_manifeste: str | None = None
    nom_navire: str | None = None
    numero_voyage: str | None = None
    port_chargement: str | None = None
    port_dechargement: str | None = None
    numero_connaissement: str | None = None
    marques_numeros_colis: str | None = None
    nombre_colis: int | None = None
    nature_colis: str | None = None
    poids_brut: float | None = None
    designation_commerciale: str | None = None
    nif_destinataire: str | None = None