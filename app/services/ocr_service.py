from PIL import Image
import cv2
import numpy as np
import easyocr
import re
# from app.services.glm_ocr_service import extract_text_with_glm

SUPPORTED_IMAGES = {".jpg", ".jpeg", ".png", ".tiff", ".tif", ".bmp", ".webp"}

# Global EasyOCR reader
_reader = None

def _get_reader():
    """Get or create EasyOCR reader instance."""
    global _reader
    if _reader is None:
        _reader = easyocr.Reader(['en', 'fr'])
    return _reader

def preprocess_for_ocr(image: Image.Image) -> np.ndarray:
    """Basic preprocessing for OCR."""
    # Convert to grayscale
    gray = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2GRAY)
    
    # Upscale for better text recognition
    height, width = gray.shape
    if max(height, width) < 1000:
        scale = 1000 / max(height, width)
        new_width = int(width * scale)
        new_height = int(height * scale)
        gray = cv2.resize(gray, (new_width, new_height), interpolation=cv2.INTER_CUBIC)
    
    return gray

def results_to_text(results):
    """Convert EasyOCR results to text."""
    text_parts = []
    for (bbox, text, confidence) in results:
        if confidence > 0.5:  # Filter low confidence results
            text_parts.append(text)
    return '\n'.join(text_parts)

def clean_ocr_text(text: str) -> str:
    """Clean OCR text."""
    # Remove extra whitespace
    text = ' '.join(text.split())
    
    # Fix common OCR errors
    text = text.replace('l', '1').replace('O', '0').replace('S', '5')
    
    return text.strip()

def extract_text_from_image(image_path: str) -> str:
    """Extract text from image file."""
    return extract_text_from_pil(Image.open(image_path))

def extract_text_from_pil(image: Image.Image) -> str:
    """Extract text from PIL Image."""
    gray = preprocess_for_ocr(image)
    reader = _get_reader()
    results = reader.readtext(gray)
    text = results_to_text(results)
    return clean_ocr_text(text)

def extract_text_from_region(image: Image.Image, region_type: str) -> str:
    """Extract text from specific region of image."""
    width, height = image.size
    
    if region_type == "header":
        # Top 25% of image for header
        crop_box = (0, 0, width, height // 4)
    elif region_type == "table":
        # Bottom 75% of image for table
        crop_box = (0, height // 4, width, height)
    else:
        # Default to full image
        return extract_text_from_pil(image)
    
    # Crop and extract text from region
    region = image.crop(crop_box)
    return extract_text_from_pil(region)

def extract_text_from_pil_region_based(image: Image.Image, document_type: str = None) -> str:
    # Use the existing region-based implementation
    if document_type == "packing_list":
        # For packing lists, use region-based approach
        header_text = extract_text_from_region(image, "header")
        table_text = extract_text_from_region(image, "table")
        
        # Combine header and table text with clear separation
        combined_text = f"{header_text}\n\n{table_text}"
        return combined_text
    else:
        # For other documents, use standard approach
        return extract_text_from_pil(image)