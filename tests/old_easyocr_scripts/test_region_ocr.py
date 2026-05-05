#!/usr/bin/env python3
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.core.parser import parse_document, parse_document_with_type
from app.core.detector import detect_document_type

# Test with sample text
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

print("=== TESTING REGION-BASED OCR APPROACH ===")
print("Sample text (simulating what OCR should produce):")
print(sample_packing_list_text)
print("\n" + "="*60 + "\n")

# Test detection
doc_type = detect_document_type(sample_packing_list_text)
print(f"DETECTED TYPE: {doc_type}")

if doc_type == "packing_list":
    print("SUCCESS: Document correctly identified as packing list")
    print("\nWith region-based OCR, the system would:")
    print("1. Focus on top 25% of document for header fields (destinataire, numero_facture)")
    print("2. Focus on middle 60% for table data (weights, quantities)")
    print("3. Apply specialized preprocessing to each region")
    print("4. Combine results for better extraction accuracy")
else:
    print(f"FAILED: Expected 'packing_list', got '{doc_type}'")

print("\n" + "="*60)
print("Upload your actual packing list image to test the real region-based OCR!")
print("The console will show which OCR method is being used.")
