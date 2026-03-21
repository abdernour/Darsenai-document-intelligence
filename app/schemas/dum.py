from pydantic import BaseModel

class DUM(BaseModel):
    declaration_number: str | None = None
    importer: str | None = None
    exporter: str | None = None
    hs_code: str | None = None
    description: str | None = None
    weight: float | None = None
    declared_value: float | None = None
    currency: str | None = None
    container_number: str | None = None