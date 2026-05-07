import os
import torch
import re
from PIL import Image, ImageOps, ImageFilter
from transformers import AutoProcessor, AutoModelForImageTextToText
import gc
import tempfile
from app.core.logger import get_logger

logger = get_logger(__name__)

import asyncio

# 1. Global Model state
_model = None
_processor = None
_model_lock = asyncio.Lock()  # Prevent multiple images from hitting the GPU at once

def load_glm_ocr_model():
    """Initializes the GLM OCR model into memory."""
    global _model, _processor
    if _model is not None:
        return

    device = "cuda" if torch.cuda.is_available() else "cpu"
    logger.info(f"Loading GLM-OCR model on {device}... (This may take a moment)")
    
    try:
        model_id = "zai-org/GLM-OCR" 
        _processor = AutoProcessor.from_pretrained(model_id, trust_remote_code=True)
        _model = AutoModelForImageTextToText.from_pretrained(
            model_id,
            trust_remote_code=True,
            torch_dtype=torch.float16,
            device_map="auto",
            low_cpu_mem_usage=True
        ).eval()
        
        logger.info("GLM-OCR successfully loaded!")
    except Exception as e:
        logger.error(f"Failed to load GLM-OCR: {e}")

async def extract_text_with_glm(image_source, return_json: bool = False) -> str | dict:
    """Extracts raw text from an image using GLM-OCR."""
    global _model, _processor, _model_lock
    
    if _model is None:
        load_glm_ocr_model()
        
    if _model is None:
        return ""

    device = "cuda" if torch.cuda.is_available() else "cpu"
    
    temp_path = None
    try:
        # 1. Image Pre-processing (Faster to do outside the lock)
        if isinstance(image_source, str):
            img = Image.open(image_source)
        else:
            img = image_source
            
        if img.mode != "RGB":
            img = img.convert("RGB")
            
        # Optimization: Image Pre-processing for better OCR speed/accuracy
        # 1. Grayscale & Contrast boost (helps the model focus on text)
        gray = img.convert("L")
        img = ImageOps.autocontrast(gray, cutoff=0.5).convert("RGB")
        
        # Optimization: More aggressive resizing for noisy scans
        max_dim = 1000 # Reduced from 1200 for significant speed boost
        if max(img.size) > max_dim:
            ratio = max_dim / max(img.size)
            new_size = (int(img.width * ratio), int(img.height * ratio))
            img = img.resize(new_size, Image.Resampling.BILINEAR) # Bilinear is faster than Lanczos
            
        fd, temp_path = tempfile.mkstemp(suffix=".png")
        os.close(fd)
        img.save(temp_path)
        image_path = temp_path
            
        messages = [
            {"role": "user", "content": [{"type": "image", "url": image_path}, {"type": "text", "text": "Text Recognition:"}]}
        ]
        
        # 2. Sequential Queue Management
        # We use a lock to ensure only ONE image is processed by the GPU at a time.
        # This prevents system slowdowns and memory crashes when uploading many files.
        async with _model_lock:
            inputs = _processor.apply_chat_template(
                messages,
                tokenize=True,
                add_generation_prompt=True,
                return_dict=True,
                return_tensors="pt"
            ).to(device)
            
            inputs.pop("token_type_ids", None)
            
            with torch.no_grad():
                # Speed optimization: Reduced max tokens and simplified inference
                generated_ids = _model.generate(
                    **inputs, 
                    max_new_tokens=1536, # Reduced from 2048 for faster generation
                    do_sample=False,      # Faster deterministic generation
                    use_cache=True,       # Use KV cache for speed
                    num_beams=1           # Greedy search is fastest
                )
                
            output_text = _processor.decode(generated_ids[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)
        
        return output_text
        
    except Exception as e:
        logger.error(f"GLM OCR Error during extraction: {e}")
        return ""
    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)
