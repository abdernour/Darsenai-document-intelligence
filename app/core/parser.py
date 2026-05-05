import os
import pdfplumber
from pdf2image import convert_from_path
import logging
from app.services.ocr_service import (
    extract_text_from_image,
    extract_text_from_pil,
    extract_text_with_glm,
    SUPPORTED_IMAGES
)

logger = logging.getLogger(__name__)

POPPLER_PATH = r"C:\Users\STS\Downloads\Release-25.12.0-0\poppler-25.12.0\Library\bin"


async def parse_document(file_path: str) -> str:
    """Extracts text from a PDF or image file."""
    ext = os.path.splitext(file_path)[1].lower()
    
    if ext == '.pdf':
        return await parse_pdf(file_path)
    elif ext in ['.png', '.jpg', '.jpeg', '.tiff', '.bmp']:
        return await extract_text_with_glm(file_path)
    return ""

async def parse_pdf(pdf_path: str) -> str:
    text = ""
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                # Try digital extraction first
                page_text = page.extract_text()
                if page_text and len(page_text.strip()) > 50:
                    text += page_text + "\n"
                else:
                    # OCR fallback
                    page_image = page.to_image(resolution=200).original
                    text += await extract_text_with_glm(page_image) + "\n"
        return text
    except Exception as e:
        logger.error(f"Error parsing PDF: {e}")
        return ""
