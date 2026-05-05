#!/usr/bin/env python3
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.core.parser import parse_document, parse_document_with_type
from app.core.detector import detect_document_type
from app.core.extractor import extract_fields

def debug_packing_list_extraction(file_path):
    """Debug the entire extraction pipeline and write results to file"""
    
    print(f"=== DEBUGGING EXTRACTION FOR: {file_path} ===")
    
    if not os.path.exists(file_path):
        print(f"ERROR: File {file_path} not found!")
        return
    
    debug_results = []
    debug_results.append(f"=== DEBUGGING EXTRACTION FOR: {file_path} ===\n")
    
    try:
        # Step 1: Standard OCR
        debug_results.append("STEP 1: STANDARD OCR")
        standard_text = parse_document(file_path)
        debug_results.append(f"Standard OCR text length: {len(standard_text)}")
        debug_results.append(f"Standard OCR text (first 500 chars):\n{standard_text[:500]}\n")
        
        # Step 2: Document type detection
        debug_results.append("STEP 2: DOCUMENT TYPE DETECTION")
        doc_type = detect_document_type(standard_text)
        debug_results.append(f"Detected document type: {doc_type}\n")
        
        # Step 3: Region-based OCR (if packing list)
        if doc_type == "packing_list":
            debug_results.append("STEP 3: REGION-BASED OCR FOR PACKING LIST")
            region_text = parse_document_with_type(file_path, "packing_list")
            if region_text:
                debug_results.append(f"Region-based OCR text length: {len(region_text)}")
                debug_results.append(f"Region-based OCR text (first 500 chars):\n{region_text[:500]}\n")
                
                # Step 4: Extraction with region-based text
                debug_results.append("STEP 4: EXTRACTION WITH REGION-BASED OCR")
                extracted = extract_fields(region_text, doc_type)
            else:
                debug_results.append("Region-based OCR failed, using standard OCR")
                extracted = extract_fields(standard_text, doc_type)
        else:
            debug_results.append("STEP 3: EXTRACTION WITH STANDARD OCR")
            extracted = extract_fields(standard_text, doc_type)
        
        debug_results.append("STEP 5: FINAL RESULTS")
        debug_results.append("Extracted data:")
        for key, value in extracted.items():
            debug_results.append(f"  {key}: {value}")
        
        # Write all debug results to file
        with open("extraction_debug_output.txt", "w", encoding="utf-8") as f:
            f.write("\n".join(debug_results))
        
        print("=== DEBUG COMPLETE ===")
        print("Results written to: extraction_debug_output.txt")
        print(f"Document type: {doc_type}")
        print(f"Extraction result: {extracted}")
        
        return extracted
        
    except Exception as e:
        error_msg = f"ERROR during extraction: {e}"
        print(error_msg)
        with open("extraction_debug_output.txt", "w", encoding="utf-8") as f:
            f.write("\n".join(debug_results + [error_msg]))
        return {}

if __name__ == "__main__":
    # Test with your packing list image - replace with your actual filename
    test_file = "your_packing_list_image.png"  # CHANGE THIS TO YOUR FILENAME
    
    if len(sys.argv) > 1:
        test_file = sys.argv[1]
    
    result = debug_packing_list_extraction(test_file)
    
    print(f"\n{'='*60}")
    print("USAGE:")
    print("1. Place your packing list image in this directory")
    print("2. Run: python debug_extraction.py your_image_filename.png")
    print("3. Check extraction_debug_output.txt for detailed results")
    print(f"{'='*60}")
