import os
import torch
from PIL import Image
from transformers import AutoProcessor, AutoModelForImageTextToText
import gc
import tempfile
from app.core.logger import get_logger

logger = get_logger(__name__)

# 1. Global Model state
_model = None
_processor = None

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

def extract_text_with_glm(image_source) -> str:
    """Extracts raw text from an image using GLM-OCR."""
    global _model, _processor
    
    if _model is None:
        load_glm_ocr_model()
        
    if _model is None:
        return ""

    device = "cuda" if torch.cuda.is_available() else "cpu"
    
    temp_path = None
    try:
        if isinstance(image_source, str):
            image_path = image_source
        else:
            fd, temp_path = tempfile.mkstemp(suffix=".png")
            os.close(fd)
            # Ensure consistency with EasyOCR fallback
            if image_source.mode != "RGB":
                image_source = image_source.convert("RGB")
            image_source.save(temp_path)
            image_path = temp_path
            
        messages = [
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "url": image_path
                    },
                    {
                        "type": "text",
                        "text": "Text Recognition:"
                    }
                ],
            }
        ]
        
        inputs = _processor.apply_chat_template(
            messages,
            tokenize=True,
            add_generation_prompt=True,
            return_dict=True,
            return_tensors="pt"
        ).to(device)
        
        inputs.pop("token_type_ids", None)
        
        with torch.no_grad():
            generated_ids = _model.generate(**inputs, max_new_tokens=8192)
            
        output_text = _processor.decode(generated_ids[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)
        
        return output_text
        
    except Exception as e:
        logger.error(f"GLM OCR Error during extraction: {e}")
        return ""
    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)
