from pydantic import BaseModel


class ExtractionResponse(BaseModel):
    document_type: str
    extracted_data: dict
    raw_text: str | None = None


class ValidationResponse(BaseModel):
    valid: bool
    errors: list[str]


class JobResponse(BaseModel):
    job_id: str
    status: str
    message: str


class JobStatusResponse(BaseModel):
    job_id: str
    status: str
    result: ExtractionResponse | None = None
    error: str | None = None