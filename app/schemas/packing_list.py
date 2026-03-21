from pydantic import BaseModel

class PackingList(BaseModel):
    shipper: str | None = None
    consignee: str | None = None
    container_number: str | None = None
    total_packages: int | None = None
    total_weight: float | None = None
    description: str | None = None