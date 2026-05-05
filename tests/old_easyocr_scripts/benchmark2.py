import ollama
import json
import time

MODELS = ["qwen2.5:3b", "phi3.5:latest", "qwen2.5:7b", "gemma2:9b"]

# Scénario Complexe : Plusieurs articles, unités différentes, calculs requis
COMPLEX_DOC = """
LOGISTICS SOLUTIONS DZ - PORTS DE SKIKDA/ALGER
---------------------------------------------------------
PACKING LIST #9928-AX
---------------------------------------------------------
ITEM 01: SPARE PARTS (ENGINE) | QTY: 12 UNITS | NW: 10KG PER UNIT
ITEM 02: FILTERS (OIL)        | QTY: 05 UNITS | NW: 02KG PER UNIT
ITEM 03: TIRES (BRIDGESTONE)  | QTY: 04 UNITS | NW: 45KG PER UNIT
---------------------------------------------------------
TOTAL GROSS WEIGHT: 350.00 KG (INCLUDES PALLET 30KG)
CONTAINER ID: SUDU-882910-1
---------------------------------------------------------
"""

REASONING_PROMPT = f"""
Extract data from the text. 
Calculate the total net weight step by step.
Finally, provide the results ONLY in a JSON block between tags <json> and </json>.
"""
EXPECTED = {
    "total_net_weight": 310, # (12*10) + (5*2) + (4*45) = 120 + 10 + 180 = 310
    "tire_quantity": 4,
    "container_prefix": "SUDU",
    "is_pallet_included": True
}

def clean_json(text):
    try:
        start, end = text.find('{'), text.rfind('}') + 1
        return json.loads(text[start:end]) if start != -1 else None
    except: return None

def run_reasoning_benchmark():
    print("\n" + "█"*60)
    print(" DARSENAI - REASONING & LOGIC BENCHMARK (LEVEL: MASTER) ")
    print("█"*60)
    client = ollama.Client(host='http://127.0.0.1:11434')
    
    for model in MODELS:
        print(f"Modèle: {model:<15}", end=" | ", flush=True)
        start = time.time()
        try:
            res = client.chat(model=model, messages=[{"role":"user", "content":REASONING_PROMPT}])
            data = clean_json(res['message']['content'])
            elapsed = time.time() - start
            
            if data:
                score = 0
                if data.get("total_net_weight") == 310: score += 1
                if data.get("tire_quantity") == 4: score += 1
                if str(data.get("container_prefix")).upper() == "SUDU": score += 1
                if data.get("is_pallet_included") == True: score += 1
                print(f"SCORE: {score}/4 | TEMPS: {elapsed:.2f}s")
            else:
                print("ÉCHEC (Format JSON)")
        except Exception as e: print(f"ERREUR: {e}")

run_reasoning_benchmark()