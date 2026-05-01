from PIL import Image
from app.services.glm_ocr_service import extract_text_with_glm

SUPPORTED_IMAGES = {".jpg", ".jpeg", ".png", ".tiff", ".tif", ".bmp", ".webp"}

def extract_text_from_image(image_path: str) -> str:
    return extract_text_with_glm(image_path)

def extract_text_from_pil(image: Image.Image) -> str:
    return extract_text_with_glm(image)

def extract_text_from_pil_region_based(image: Image.Image, document_type: str = None) -> str:
    # GLM OCR natively understands region layouts, so we no longer need manual crops
    return extract_text_with_glm(image)