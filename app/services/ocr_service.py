import pytesseract
from PIL import Image, ImageFilter, ImageEnhance
import io

pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

SUPPORTED_IMAGES = {".jpg", ".jpeg", ".png", ".tiff", ".tif", ".bmp", ".webp"}


def preprocess_image(image: Image.Image) -> Image.Image:
    # convert to grayscale
    image = image.convert("L")
    # increase contrast
    image = ImageEnhance.Contrast(image).enhance(2.0)
    # sharpen
    image = image.filter(ImageFilter.SHARPEN)
    return image


def extract_text_from_image(image_path: str) -> str:
    image = Image.open(image_path)
    image = preprocess_image(image)
    return pytesseract.image_to_string(image, lang="fra+eng")


def extract_text_from_pil(image: Image.Image) -> str:
    image = preprocess_image(image)
    return pytesseract.image_to_string(image, lang="fra+eng")