from fastapi import APIRouter, UploadFile, File, BackgroundTasks, HTTPException
from fastapi.responses import StreamingResponse
import shutil
import os
import json
import asyncio
import uuid

from app.core.parser import parse_document
from app.core.detector import detect_document_type
from app.core.extractor import extract_fields, extract_fields_async
from app.models.response import ExtractionResponse, JobResponse, JobStatusResponse
from app.core.logger import get_logger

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
        raw_text = await parse_document(temp_path)
        return {"raw_text": raw_text, "length": len(raw_text)}
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

# --- GLOBAL GPU LOCK ---
# Force sequential execution so the GPU doesn't run out of VRAM or get overloaded
gpu_lock = asyncio.Lock()

@router.post("/extract")
async def extract_document(file: UploadFile = File(...)):
    # preserve original extension
    ext = os.path.splitext(file.filename)[1].lower()
    temp_path = f"temp_{uuid.uuid4()}{ext}"

    with open(temp_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    async def stream_extraction():
        try:
            # 1. Acquire GPU lock for sequential OCR processing
            async with gpu_lock:
                logger.info(f"Acquired GPU lock for {file.filename}")
                raw_text = await parse_document(temp_path)
                doc_type = await asyncio.to_thread(detect_document_type, raw_text)
                logger.info(f"Released GPU lock for {file.filename}")
            
            # Send initial metadata
            yield f"data: {json.dumps({'type': 'metadata', 'doc_type': doc_type, 'raw_text': raw_text})}\n\n"

            # 2. Async Extraction (Ollama handles its own queueing usually)
            extracted_data = await extract_fields_async(raw_text, doc_type)
            
            # Send final result
            yield f"data: {json.dumps({'type': 'final', 'data': extracted_data})}\n\n"
            
        except Exception as e:
            logger.error(f"Extraction error for {file.filename}: {str(e)}")
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

    return StreamingResponse(stream_extraction(), media_type="text/event-stream")

# --- ASYNC JOB QUEUE ---
jobs_db = {}
gpu_lock = asyncio.Lock()

async def process_document_task(job_id: str, file_path: str):
    """Background worker that forces sequential GPU execution and streams Ollama."""
    try:
        # Force sequential execution so the GPU doesn't run out of VRAM
        async with gpu_lock:
            logger.info(f"Job {job_id} acquired GPU lock. Starting extraction...")
            # Run heavy CPU/GPU blocking code
            raw_text = await parse_document(file_path)
            doc_type = await asyncio.to_thread(detect_document_type, raw_text)
            
        # GPU lock released! Now run the lightweight AsyncIO LLM stream
        from app.core.extractor import extract_fields_async
        queue = jobs_db[job_id]["queue"]
        extracted = await extract_fields_async(raw_text, doc_type, stream_queue=queue)
        
        jobs_db[job_id]["status"] = "completed"
        jobs_db[job_id]["result"] = ExtractionResponse(
            document_type=doc_type,
            extracted_data=extracted,
            raw_text=raw_text
        )
        logger.info(f"Job {job_id} completed successfully.")
        
    except Exception as e:
        logger.error(f"Job {job_id} failed: {str(e)}")
        jobs_db[job_id]["status"] = "failed"
        jobs_db[job_id]["error"] = str(e)
        if "queue" in jobs_db[job_id] and jobs_db[job_id]["queue"]:
            await jobs_db[job_id]["queue"].put(None)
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
        "error": None,
        "queue": asyncio.Queue()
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

@router.get("/stream/{job_id}")
async def stream_job(job_id: str):
    if job_id not in jobs_db:
        raise HTTPException(status_code=404, detail="Job not found")
        
    async def event_generator():
        queue = jobs_db[job_id].get("queue")
        if not queue:
            yield "data: {\"chunk\": \"Waiting for GPU lock...\"}\n\n"
            return
            
        while True:
            chunk = await queue.get()
            if chunk is None:
                break
            yield chunk
            
    return StreamingResponse(event_generator(), media_type="text/event-stream")