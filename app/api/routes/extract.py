from fastapi import APIRouter, UploadFile, File
import shutil
import os

from app.core.parser import parse_document
from app.core.detector import detect_document_type
from app.core.extractor import extract_fields
from app.models.response import ExtractionResponse

router = APIRouter()

@router.post("/extract", response_model=ExtractionResponse)
async def extract_document(file: UploadFile = File(...)):
    # save uploaded file temporarily
    temp_path = f"temp_{file.filename}"
    with open(temp_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    try:
        raw_text = parse_document(temp_path)
        doc_type = detect_document_type(raw_text)
        extracted = extract_fields(raw_text, doc_type)
    finally:
        # always clean up temp file
        os.remove(temp_path)

    return ExtractionResponse(
        document_type=doc_type,
        extracted_data=extracted,
        raw_text=raw_text
    )