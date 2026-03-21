from pydantic import BaseModel

class Manifeste(BaseModel):
    vessel_name: str | None = None
    voyage_number: str | None = None
    port_of_loading: str | None = None
    port_of_discharge: str | None = None
    container_number: str | None = None
    weight: float | None = None
    shipper: str | None = None
    consignee: str | None = None