from pydantic import BaseModel

class Quittance(BaseModel):
    numero_escale: str | None = None
    nom_navire: str | None = None
    numero_connaissement: str | None = None
    numero_conteneur: str | None = None
    frais_acconage: float | None = None
    frais_magasinage: float | None = None
    tva: float | None = None
    montant_total: float | None = None
    date_quittance: str | None = None