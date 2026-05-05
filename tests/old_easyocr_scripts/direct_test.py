#!/usr/bin/env python3
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.core.parser import parse_document
from app.core.detector import detect_document_type
from app.core.extractor import extract_fields

# Create a sample packing list text based on your document
sample_packing_list_text = """NANSHA AUTOMOBILE GROUP LIMITED
ROOM D07, 8/F, KAI TAK FACTORY BUILDING PHASE 2, NO. 99 KING FUK STREET, SAN PO KONG, HONG KONG

TO: M/S ABDALLAH MOHAMMED RAMZI
From: NANSHA, CHINA
To: SKIKDA, ALGERIA
S/C No.: LY-M20250923893C
Invoice No.: LY-M20250923893C-1
Packing List No.: LY-M20250923893C-1
Date: 23 September 2025

Marks: N/M
Description: MGS 180DVVT Manual Youth Fashion Edition VIN CODE:LSJA36U315N090069
Quantity: 1
Net Weight: 1205.00 KG
Gross Weight: 1205.00 KG
Measurement: 12.68
"""

print("=== TESTING WITH SAMPLE PACKING LIST TEXT ===")
print("Sample text:")
print(sample_packing_list_text)
print("\n" + "="*60 + "\n")

# Test detection
doc_type = detect_document_type(sample_packing_list_text)
print(f"DETECTED TYPE: {doc_type}")

# Test extraction
if doc_type == "packing_list":
    print("Testing extraction...")
    extracted = extract_fields(sample_packing_list_text, doc_type)
    print("EXTRACTED DATA:")
    for key, value in extracted.items():
        print(f"{key}: {value}")
else:
    print(f"Not detected as packing list - got: {doc_type}")

print("\n" + "="*60)
print("If this works, the issue is with OCR on your image.")
print("If this doesn't work, the issue is with the extraction logic.")
