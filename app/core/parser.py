import os
import pdfplumber
from pdf2image import convert_from_path
from app.services.ocr_service import (
    extract_text_from_image,
    extract_text_from_pil,
    extract_text_from_pil_region_based,
    SUPPORTED_IMAGES
)

POPPLER_PATH = r"C:\Users\STS\Downloads\Release-25.12.0-0\poppler-25.12.0\Library\bin"


def extract_text_from_pdf(pdf_path: str) -> str:
    text = ""

    # try pdfplumber page by page
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text and page_text.strip():
                    text += page_text + "\n"
                else:
                    # this page is scanned — OCR it
                    page_image = page.to_image(resolution=300).original
                    text += extract_text_from_pil(page_image) + "\n"
        if text.strip():
            return text.strip()
    except Exception:
        pass

    # full fallback — convert entire PDF to images and OCR
    try:
        images = convert_from_path(
            pdf_path,
            dpi=300,
            poppler_path=POPPLER_PATH
        )
        for image in images:
            text += extract_text_from_pil(image) + "\n"
        if text.strip():
            return text.strip()
    except Exception as e:
        raise ValueError(f"Could not extract text from PDF: {e}")

    raise ValueError("PDF appears to be empty or unreadable")


def parse_document(file_path: str) -> str:
    ext = os.path.splitext(file_path)[1].lower()

    if ext == ".pdf":
        return extract_text_from_pdf(file_path)
    elif ext in SUPPORTED_IMAGES:
        return extract_text_from_image(file_path)
    else:
        raise ValueError(f"Unsupported file type: {ext}")


def parse_document_with_type(file_path: str, document_type: str = None) -> str:
    """Parse document with region-based OCR for specific document types"""
    ext = os.path.splitext(file_path)[1].lower()

    if ext == ".pdf":
        if document_type == "packing_list":
            try:
                with pdfplumber.open(file_path) as pdf:
                    text = ""
                    for page in pdf.pages:
                        page_text = page.extract_text()
                        if page_text and page_text.strip():
                            text += page_text + "\n"
                        else:
                            page_image = page.to_image(resolution=300).original
                            text += extract_text_from_pil_region_based(page_image, "packing_list") + "\n"
                    return text.strip() if text.strip() else None
            except Exception:
                pass
            
            try:
                images = convert_from_path(file_path, dpi=300, poppler_path=POPPLER_PATH)
                text = ""
                for image in images:
                    text += extract_text_from_pil_region_based(image, "packing_list") + "\n"
                return text.strip() if text.strip() else None
            except Exception as e:
                raise ValueError(f"Could not extract text from PDF: {e}")
        else:
            return extract_text_from_pdf(file_path)
    
    elif ext in SUPPORTED_IMAGES:
        if document_type == "packing_list":
            from PIL import Image
            image = Image.open(file_path)
            return extract_text_from_pil_region_based(image, "packing_list")
        else:
            return extract_text_from_image(file_path)
    else:
        raise ValueError(f"Unsupported file type: {ext}")