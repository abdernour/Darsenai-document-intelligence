from pydantic import BaseModel

class BonADelivrer(BaseModel):
    bad_number: str | None = None
    consignee: str | None = None
    container_number: str | None = None
    vessel_name: str | None = None
    port_of_discharge: str | None = None
    weight: float | None = None
    release_date: str | None = None