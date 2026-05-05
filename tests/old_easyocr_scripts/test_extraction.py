#!/usr/bin/env python3
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.core.parser import parse_document
from app.core.detector import detect_document_type
from app.core.extractor import extract_fields

# Test with different files to see what we get
test_files = [
    "manifeste_test.pdf",
    # Add your packing list image file name here
]

print("=== TESTING EXTRACTION ON MULTIPLE FILES ===")

for file_path in test_files:
    if not os.path.exists(file_path):
        print(f"\n*** FILE NOT FOUND: {file_path} ***")
        continue
        
    print(f"\n{'='*60}")
    print(f"FILE: {file_path}")
    print('='*60)
    
    try:
        # Get OCR text
        raw_text = parse_document(file_path)
        print("RAW OCR TEXT (first 800 chars):")
        print(raw_text[:800])
        if len(raw_text) > 800:
            print("...")
        print(f"\nFULL TEXT LENGTH: {len(raw_text)} characters")
        
        # Show lines that might contain destinataire or invoice
        print("\n=== LINES WITH 'TO' OR 'INVOICE' ===")
        lines = raw_text.split('\n')
        for i, line in enumerate(lines):
            if any(keyword in line.upper() for keyword in ['TO', 'INVOICE', 'M/S']):
                print(f"Line {i}: {line}")
        
        print("\n" + "-"*40 + "\n")
        
        # Detect document type
        doc_type = detect_document_type(raw_text)
        print(f"DETECTED TYPE: {doc_type}")
        
        # Extract fields
        extracted = extract_fields(raw_text, doc_type)
        print("\nEXTRACTED DATA:")
        for key, value in extracted.items():
            print(f"{key}: {value}")
            
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()

print(f"\n{'='*60}")
print("UPLOAD YOUR PACKING LIST IMAGE TO THE WEB INTERFACE")
print("Then check the server console for OCR output!")
print(f"{'='*60}")
