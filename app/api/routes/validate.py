from fastapi import APIRouter

from app.core.validator import validate_documents
from app.models.request import ValidationRequest
from app.models.response import ValidationResponse

router = APIRouter()

@router.post("/validate", response_model=ValidationResponse)
async def validate(request: ValidationRequest):
    result = validate_documents(request.documents)
    return ValidationResponse(
        valid=result["valid"],
        errors=result["errors"]
    )