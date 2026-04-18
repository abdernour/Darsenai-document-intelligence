from fastapi import APIRouter, UploadFile, File
import shutil
import os

from app.core.parser import parse_document, parse_document_with_type
from app.core.detector import detect_document_type
from app.core.extractor import extract_fields
from app.models.response import ExtractionResponse

router = APIRouter()

@router.post("/debug-ocr")
async def debug_ocr(file: UploadFile = File(...)):
    # preserve original extension
    ext = os.path.splitext(file.filename)[1].lower()
    temp_path = f"temp_{file.filename}{ext}" if not file.filename.endswith(ext) else f"temp_{file.filename}"

    with open(temp_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    try:
        raw_text = parse_document(temp_path)
        return {"raw_text": raw_text, "length": len(raw_text)}
    finally:
        os.remove(temp_path)

@router.post("/extract", response_model=ExtractionResponse)
async def extract_document(file: UploadFile = File(...)):
    # preserve original extension
    ext = os.path.splitext(file.filename)[1].lower()
    temp_path = f"temp_{file.filename}{ext}" if not file.filename.endswith(ext) else f"temp_{file.filename}"

    with open(temp_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    try:
        raw_text = parse_document(temp_path)
        doc_type = detect_document_type(raw_text)
        
        print(f"=== DETECTED DOCUMENT TYPE: {doc_type} ===")
        
        if doc_type == "packing_list":
            print("=== USING REGION-BASED OCR FOR PACKING LIST ===")
            raw_text = parse_document_with_type(temp_path, "packing_list")
            if not raw_text:
                print("=== REGION-BASED OCR FAILED, FALLING BACK TO STANDARD OCR ===")
                raw_text = parse_document(temp_path)
        else:
            print(f"=== USING STANDARD OCR FOR {doc_type} ===")
        
        print("=== RAW OCR ===")
        print(raw_text)
        print("===============")
        print("=== OCR TEXT LENGTH ===")
        print(len(raw_text))
        print("=== FIRST 500 CHARS ===")
        print(raw_text[:500])
        print("===============")
        
        extracted = extract_fields(raw_text, doc_type)
        print(f"=== FINAL EXTRACTION RESULT ===")
        for key, value in extracted.items():
            print(f"{key}: {value}")
        print("================================")
    finally:
        os.remove(temp_path)

    return ExtractionResponse(
        document_type=doc_type,
        extracted_data=extracted,
        raw_text=raw_text
    )