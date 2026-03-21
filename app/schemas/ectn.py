from pydantic import BaseModel

class ECTN(BaseModel):
    ectn_number: str | None = None
    shipper: str | None = None
    consignee: str | None = None
    vessel_name: str | None = None
    container_number: str | None = None
    port_of_loading: str | None = None
    port_of_discharge: str | None = None
    weight: float | None = None
    hs_code: str | None = None