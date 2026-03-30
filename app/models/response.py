from pydantic import BaseModel


class ExtractionResponse(BaseModel):
    document_type: str
    extracted_data: dict
    raw_text: str | None = None


class ValidationResponse(BaseModel):
    valid: bool
    errors: list[str]