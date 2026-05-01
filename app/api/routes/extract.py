from fastapi import APIRouter, UploadFile, File
import shutil
import os

from app.core.parser import parse_document
from app.core.detector import detect_document_type
from app.core.extractor import extract_fields
from app.models.response import ExtractionResponse, JobResponse, JobStatusResponse
from app.core.logger import get_logger
from fastapi import BackgroundTasks, HTTPException
import uuid
import threading

logger = get_logger(__name__)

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
        
        logger.info(f"=== DETECTED DOCUMENT TYPE: {doc_type} ===")
        logger.info(f"=== USING STANDARD OCR FOR {doc_type} ===")
        
        logger.debug("=== RAW OCR ===")
        logger.debug(f"\n{raw_text}")
        logger.info(f"OCR TEXT LENGTH: {len(raw_text)}")
        logger.debug(f"FIRST 500 CHARS:\n{raw_text[:500]}")
        
        extracted = extract_fields(raw_text, doc_type)
        logger.info("=== FINAL EXTRACTION RESULT ===")
        for key, value in extracted.items():
            logger.info(f"{key}: {value}")
        logger.info("================================")
    finally:
        os.remove(temp_path)

    return ExtractionResponse(
        document_type=doc_type,
        extracted_data=extracted,
        raw_text=raw_text
    )

# --- ASYNC JOB QUEUE ---
jobs_db = {}
gpu_lock = threading.Lock()

def process_document_task(job_id: str, file_path: str):
    """Background worker that forces sequential GPU execution to prevent crashes."""
    try:
        # Force sequential execution so the GPU doesn't run out of VRAM
        with gpu_lock:
            logger.info(f"Job {job_id} acquired GPU lock. Starting extraction...")
            raw_text = parse_document(file_path)
            doc_type = detect_document_type(raw_text)
            extracted = extract_fields(raw_text, doc_type)
            
            jobs_db[job_id]["status"] = "completed"
            jobs_db[job_id]["result"] = ExtractionResponse(
                document_type=doc_type,
                extracted_data=extracted,
                raw_text=raw_text
            )
            logger.info(f"Job {job_id} completed successfully. Releasing GPU lock.")
            
    except Exception as e:
        logger.error(f"Job {job_id} failed: {str(e)}")
        jobs_db[job_id]["status"] = "failed"
        jobs_db[job_id]["error"] = str(e)
    finally:
        if os.path.exists(file_path):
            os.remove(file_path)

@router.post("/extract/async", response_model=JobResponse)
async def extract_document_async(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    job_id = str(uuid.uuid4())
    ext = os.path.splitext(file.filename)[1].lower()
    temp_path = f"temp_{job_id}{ext}"

    with open(temp_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    jobs_db[job_id] = {
        "job_id": job_id,
        "status": "processing",
        "result": None,
        "error": None
    }

    background_tasks.add_task(process_document_task, job_id, temp_path)

    return JobResponse(
        job_id=job_id,
        status="processing",
        message="Document queued for background extraction."
    )

@router.get("/status/{job_id}", response_model=JobStatusResponse)
async def get_job_status(job_id: str):
    if job_id not in jobs_db:
        raise HTTPException(status_code=404, detail="Job not found")
        
    job = jobs_db[job_id]
    return JobStatusResponse(
        job_id=job["job_id"],
        status=job["status"],
        result=job["result"],
        error=job["error"]
    )