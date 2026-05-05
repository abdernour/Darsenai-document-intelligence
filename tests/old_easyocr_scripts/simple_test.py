#!/usr/bin/env python3
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.core.parser import parse_document
from app.core.detector import detect_document_type
from app.core.extractor import extract_fields

# Test with sample packing list text
sample_text = """NANSHA AUTOMOBILE GROUP LIMITED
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

# Write debug to file
with open("debug_output.txt", "w") as f:
    f.write("=== TESTING PACKING LIST EXTRACTION ===\n")
    f.write(f"Input text:\n{sample_text}\n\n")
    
    # Test detection
    doc_type = detect_document_type(sample_text)
    f.write(f"Detected type: {doc_type}\n\n")
    
    # Test extraction
    extracted = extract_fields(sample_text, doc_type)
    f.write("Extracted data:\n")
    for key, value in extracted.items():
        f.write(f"{key}: {value}\n")
    
    f.write("\n=== TEST COMPLETE ===")

print("Test complete! Check debug_output.txt for results.")
