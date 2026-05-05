import ollama
import json
import time

# Configuration des modèles disponibles sur ton système
MODELS = ["qwen2.5:3b", "phi3.5:latest", "mistral:latest", "qwen2.5:7b", "gemma2:9b"]

# Document complexe avec erreurs d'OCR (Simule la réalité du port)
STRESS_TEXT = """
N4NSHA AUT0M0BILE GR0UP LIMITED
INVOICE: LY-M2025-99-X
TO: M/S ABDALLAH MOHAMMED RAMZI
--------------------------------------------------
DESC: MG5 180DVVT | QTY: 1 UNIT | NW: 1205.00 KG
VIN: LSJA36U31SN090069
--------------------------------------------------
"""

PROMPTS = {
    "detection": "Classify this doc (one word only): manifeste, connaissement, bad, dum, packing_list. Text: " + STRESS_TEXT[:200],
    "extraction": "Extract JSON: chargeur, destinataire, numero_facture, poids_net, vin_code. Rules: No explanation, JSON only. Text: " + STRESS_TEXT
}

EXPECTED_EXTRACTION = {
    "chargeur": "NANSHA",
    "destinataire": "ABDALLAH",
    "numero_facture": "LY-M2025-99-X",
    "poids_net": "1205",
    "vin_code": "LSJA36U31"
}

def clean_json(text):
    try:
        start = text.find('{')
        end = text.rfind('}') + 1
        return json.loads(text[start:end]) if start != -1 else None
    except: return None

def run_master_benchmark():
    client = ollama.Client(host='http://127.0.0.1:11434')
    results = []

    print("\n" + "═"*70)
    print("  DARSENAI - FINAL MASTER BENCHMARK (AI LOGISTICS PROJECT)")
    print("  Date: April 2026 | Environment: Local RTX 3060 Ti")
    print("═"*70)

    for model in MODELS:
        print(f"🚀 Testing {model}...", end="\r")
        
        # 1. Test Détection (Classification)
        t0 = time.time()
        res_det = client.chat(model=model, messages=[{"role":"user", "content":PROMPTS["detection"]}])
        det_time = time.time() - t0
        det_ok = "packing_list" in res_det['message']['content'].lower()

        # 2. Test Extraction (Hard OCR)
        t1 = time.time()
        res_ext = client.chat(model=model, messages=[{"role":"user", "content":PROMPTS["extraction"]}])
        ext_time = time.time() - t1
        data = clean_json(res_ext['message']['content'])
        
        # Scoring
        score = 0
        if data:
            for k, v in EXPECTED_EXTRACTION.items():
                if k in data and v.lower() in str(data[k]).lower():
                    score += 1
        
        results.append({
            "model": model,
            "det": "OK" if det_ok else "FAIL",
            "score": f"{score}/5",
            "time": round(det_time + ext_time, 2),
            "latency": round(ext_time, 2)
        })

    # Affichage du tableau final pour ta slide
    print("\n" + "─"*70)
    print(f"{'Modèle':<18} | {'Détect.':<8} | {'Extraction':<10} | {'Latence Ext.':<12} | {'Total'}")
    print("─"*70)
    for r in results:
        print(f"{r['model']:<18} | {r['det']:<8} | {r['score']:<10} | {r['latency']:<12} | {r['time']}s")
    print("─"*70)

if __name__ == "__main__":
    run_master_benchmark()