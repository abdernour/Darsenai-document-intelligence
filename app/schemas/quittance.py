from pydantic import BaseModel

class Quittance(BaseModel):
    receipt_number: str | None = None
    amount: float | None = None
    currency: str | None = None
    payment_date: str | None = None
    container_number: str | None = None
    port: str | None = None