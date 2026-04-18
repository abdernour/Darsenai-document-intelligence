import easyocr
import numpy as np
from PIL import Image
import cv2
import re

SUPPORTED_IMAGES = {".jpg", ".jpeg", ".png", ".tiff", ".tif", ".bmp", ".webp"}

# Initialized once — loading the model is expensive
_reader = None

def _get_reader() -> easyocr.Reader:
    global _reader
    if _reader is None:
        _reader = easyocr.Reader(["fr", "en"], gpu=False)
    return _reader


def upscale_if_needed(image: Image.Image) -> Image.Image:
    w, h = image.size
    if w < 1200 or h < 900:
        scale = max(1200 / w, 900 / h)
        image = image.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
    return image


def remove_borders(gray: np.ndarray) -> np.ndarray:
    try:
        _, binary = cv2.threshold(gray, 30, 255, cv2.THRESH_BINARY)
        contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if contours:
            largest = max(contours, key=cv2.contourArea)
            x, y, w, h = cv2.boundingRect(largest)
            if w > gray.shape[1] * 0.5 and h > gray.shape[0] * 0.5:
                return gray[y:y+h, x:x+w]
    except Exception:
        pass
    return gray


def deskew(gray: np.ndarray) -> np.ndarray:
    try:
        edges = cv2.Canny(gray, 50, 150, apertureSize=3)
        lines = cv2.HoughLinesP(edges, 1, np.pi / 180, threshold=100,
                                minLineLength=gray.shape[1] // 4, maxLineGap=20)
        if lines is None or len(lines) < 5:
            return gray
        angles = []
        for line in lines:
            x1, y1, x2, y2 = line[0]
            if x2 != x1:
                angle = np.degrees(np.arctan2(y2 - y1, x2 - x1))
                if abs(angle) < 15:
                    angles.append(angle)
        if not angles:
            return gray
        median_angle = np.median(angles)
        if abs(median_angle) < 0.3:
            return gray
        h, w = gray.shape
        M = cv2.getRotationMatrix2D((w // 2, h // 2), median_angle, 1.0)
        return cv2.warpAffine(gray, M, (w, h),
                              flags=cv2.INTER_CUBIC,
                              borderMode=cv2.BORDER_REPLICATE)
    except Exception:
        pass
    return gray


def preprocess_for_ocr(image: Image.Image) -> np.ndarray:
    image = upscale_if_needed(image)
    gray = np.array(image.convert("L"))
    gray = remove_borders(gray)
    gray = deskew(gray)
    return gray


def detect_header_region(image: Image.Image) -> Image.Image:
    """Detect and extract the header region (top 25% of document)"""
    w, h = image.size
    # Header is typically in top 20-25% of packing lists
    header_height = int(h * 0.25)
    return image.crop((0, 0, w, header_height))


def detect_table_region(image: Image.Image) -> Image.Image:
    """Detect and extract the table region (middle 60% of document)"""
    w, h = image.size
    table_top = int(h * 0.25)
    table_bottom = int(h * 0.85)
    return image.crop((0, table_top, w, table_bottom))


def preprocess_header_for_ocr(region_image: Image.Image) -> np.ndarray:
    """Specialized preprocessing for header region"""
    gray = preprocess_for_ocr(region_image)
    
    gray = cv2.convertScaleAbs(gray, alpha=1.3, beta=10.0)
    gray = cv2.medianBlur(gray, 3)
    
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 1))
    gray = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, kernel)
    gray = cv2.bilateralFilter(gray, 5, 50, 50)
    gray = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 9, 2)
    
    return gray


def extract_text_from_region(image: Image.Image, region_type: str = "full") -> str:
    """Extract text with region-specific preprocessing"""
    reader = _get_reader()
    
    if region_type == "header":
        region_image = detect_header_region(image)
        gray = preprocess_header_for_ocr(region_image)
        
    elif region_type == "table":
        # For table: standard preprocessing
        region_image = detect_table_region(image)
        gray = preprocess_for_ocr(region_image)
    else:
        # Full document processing
        gray = preprocess_for_ocr(image)
    
    results = reader.readtext(gray)
    text = results_to_text(results)
    
    if region_type == "header":
        text = post_process_header_text(text)
    
    return clean_ocr_text(text)


def results_to_text(results: list) -> str:
    """
    Convert EasyOCR results to text, preserving reading order (top to bottom, left to right).
    Each result is ([bbox_points], text, confidence).
    """
    # Sort by vertical position (top of bounding box), then horizontal
    sorted_results = sorted(results, key=lambda r: (min(p[1] for p in r[0]), min(p[0] for p in r[0])))

    lines = []
    current_line = []
    current_y = None
    line_threshold = 15  # px — same line if y difference is within this

    for bbox, text, confidence in sorted_results:
        if confidence < 0.2:  # skip very low confidence detections
            continue
        top_y = min(p[1] for p in bbox)
        if current_y is None or abs(top_y - current_y) <= line_threshold:
            current_line.append((min(p[0] for p in bbox), text))
            current_y = top_y if current_y is None else (current_y + top_y) / 2
        else:
            if current_line:
                current_line.sort(key=lambda x: x[0])
                lines.append("  ".join(t for _, t in current_line))
            current_line = [(min(p[0] for p in bbox), text)]
            current_y = top_y

    if current_line:
        current_line.sort(key=lambda x: x[0])
        lines.append("  ".join(t for _, t in current_line))

    return "\n".join(lines)


def post_process_header_text(text: str) -> str:
    """Post-process header text to correct common OCR misreadings"""
    corrections = {
        r'MiS\s+PASSPORT': 'M/S',
        r'MIS\s+PASSPORT': 'M/S', 
        r'MIS': 'M/S',
        r'MiS': 'M/S',
        r'M\s*/\s*S': 'M/S',
        r'Involce\s+No\.?': 'Invoice No.',
        r'Invoice\s+No\s*:': 'Invoice No.:',
        r'Packine\s+List': 'Packing List',
        r'Packine': 'Packing',
        r'\[\s*': '[',
        r'\s*\]': ']',
        r'\*': '-',
        r'!': '',
        r'Welcht': 'Weight',
        r'Weleht': 'Weight',
        r'Measurcment': 'Measurement',
        r'Fashlon': 'Fashion',
        r'Editlon': 'Edition',
    }
    
    corrected_text = text
    for pattern, replacement in corrections.items():
        corrected_text = re.sub(pattern, replacement, corrected_text, flags=re.IGNORECASE)
    
    return corrected_text


def clean_ocr_text(text: str) -> str:
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r'[^\S\n]+\n', '\n', text)
    text = re.sub(r'\n[^\S\n]+', '\n', text)
    # container number fixes
    text = re.sub(r'\b([A-Z]{3,4})[lI](\d)', r'\g<1>1\2', text)
    text = re.sub(r'\b([A-Z]{3,4})O(\d)', r'\g<1>0\2', text)
    return text.strip()


def extract_text_from_image(image_path: str) -> str:
    image = Image.open(image_path)
    gray = preprocess_for_ocr(image)
    reader = _get_reader()
    results = reader.readtext(gray)
    text = results_to_text(results)
    return clean_ocr_text(text)


def extract_text_from_pil(image: Image.Image) -> str:
    gray = preprocess_for_ocr(image)
    reader = _get_reader()
    results = reader.readtext(gray)
    text = results_to_text(results)
    return clean_ocr_text(text)


def extract_text_from_pil_region_based(image: Image.Image, document_type: str = None) -> str:
    """Region-based OCR extraction for better accuracy on structured documents"""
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