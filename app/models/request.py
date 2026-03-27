from pydantic import BaseModel

class ExtractionRequest(BaseModel):
    file_path: str

class ValidationRequest(BaseModel):
    documents: list[dict]