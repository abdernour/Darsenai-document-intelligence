import ollama
import json
import time

# Liste mise à jour selon ton 'ollama list'
MODELS = [
    "qwen2.5:3b",
    "phi3.5:latest",
    "mistral:latest",
    "qwen2.5:7b",
    "gemma2:9b",
    "qwen2.5:latest"
]

SAMPLE_TEXT = """
NANSHA AUTOMOBILE GROUP LIMITED
ROOM D07, 8/F, KAI TAK FACTORY BUILDING PHASE 2, NO. 99 KING FUK STREET, SAN PO KONG, HONG KONG

PACKING LIST

TO: M/S  ABDALLAH MOHAMMED RAMZI

S/C No.:          LY-M20250923893C
Invoice No.:      LY-M20250923893C-1
Packing List No.: LY-M20250923893C-1
Date:             23 September 2025

From: NANSHA, CHINA
To:   SKIKDA, ALGERIA

Marks  Description                                    Quantity  Net Weight  Gross Weight  Measurement
                                                       (UNIT)    (KG)        (KG)          (M³)
N/M    MG5 180DVVT Manual Youth Fashion Edition          1       1205.00     1205.00       12.68
       VIN CODE: LSJA36U31SN090069

TOTAL:                                                   1       1205.00 KGS 1205.00 KGS  12.68 M³
"""

DETECTION_PROMPT = f"""You are a document classifier for Algerian port logistics.
Classify into: manifeste, connaissement, bad, dum, packing_list, quittance, ectn.
Respond with ONLY the word.
Document: {SAMPLE_TEXT[:1000]}"""

EXTRACTION_PROMPT = f"""Extract JSON from this packing_list:
Fields: chargeur, destinataire, numero_facture, poids_net, poids_brut, nombre_colis, contenu_detaille.
Rules: No explanation, only valid JSON.
Text: {SAMPLE_TEXT}"""

EXPECTED = {
    "chargeur": "NANSHA AUTOMOBILE GROUP LIMITED",
    "destinataire": "ABDALLAH MOHAMMED RAMZI",
    "numero_facture": "LY-M20250923893C-1",
    "poids_net": 1205.0,
    "poids_brut": 1205.0,
    "nombre_colis": 1,
    "contenu_detaille": "MG5 180DVVT",
}

def query(model: str, prompt: str) -> tuple[str, float]:
    # On force la connexion sur l'IP locale pour éviter les erreurs DNS
    client = ollama.Client(host='http://127.0.0.1:11434')
    start = time.time()
    try:
        response = client.chat(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            options={"temperature": 0}
        )
        elapsed = time.time() - start
        return response["message"]["content"].strip(), elapsed
    except Exception as e:
        # Affiche l'erreur réelle dans le terminal pour dépanage
        print(f"\n[!] ERREUR sur {model}: {e}")
        return "ERROR", 0.0

def score_extraction(parsed: dict) -> int:
    score = 0
    for k, v in EXPECTED.items():
        if k in parsed and str(v).lower() in str(parsed[k]).lower():
            score += 1
    return score

def run_benchmark():
    print("="*70)
    print(" DARSENAI - BENCHMARK COMPARATIF (M1 AI)")
    print("="*70)
    
    final_results = []

    for model in MODELS:
        print(f"\nTesting: {model}...")
        
        # 1. Détection
        det_raw, det_time = query(model, DETECTION_PROMPT)
        is_det_ok = "packing_list" in det_raw.lower()
        
        # 2. Extraction
        ext_raw, ext_time = query(model, EXTRACTION_PROMPT)
        json_ok = False
        fields_ok = 0
        
        try:
            # Nettoyage rapide du markdown si présent
            clean_json = ext_raw.replace("```json", "").replace("```", "").strip()
            data = json.loads(clean_json)
            json_ok = True
            fields_ok = score_extraction(data)
        except:
            pass
            
        print(f"  > Détection: {'✓' if is_det_ok else '✗'} ({det_time:.2f}s)")
        print(f"  > JSON: {'✓' if json_ok else '✗'} | Champs: {fields_ok}/7 ({ext_time:.2f}s)")
        
        final_results.append({
            "model": model,
            "det": is_det_ok,
            "json": json_ok,
            "score": f"{fields_ok}/7",
            "time": round(det_time + ext_time, 2)
        })

    print("\n" + "="*70)
    print(f"{'Modèle':<20} | {'Détect.':<8} | {'JSON':<6} | {'Champs':<8} | {'Temps'}")
    print("-" * 70)
    for r in final_results:
        print(f"{r['model']:<20} | {'OK' if r['det'] else 'FAIL':<8} | {'OK' if r['json'] else 'FAIL':<6} | {r['score']:<8} | {r['time']}s")
    print("="*70)

if __name__ == "__main__":
    run_benchmark()