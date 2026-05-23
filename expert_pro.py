import config
import json
import re
from datetime import datetime, timedelta
from pydantic import BaseModel, Field
from typing import List, Optional
from llama_index.llms.ollama import Ollama

# --- ÉTAPE 1 : LE FORMULAIRE QUE L'IA DOIT REMPLIR ---
class InterruptionSchema(BaseModel):
    type: str = Field(description="Type d'événement (RAIN, BREAKDOWN, SHEX)")
    debut: str = Field(description="Date et heure de début au format YYYY-MM-DD HH:MM")
    fin: str = Field(description="Date et heure de fin au format YYYY-MM-DD HH:MM")

class LaytimeSchema(BaseModel):
    vessel_name: str = Field(description="Nom du navire")
    nor_accepted: str = Field(description="Date et heure d'acceptation NOR (YYYY-MM-DD HH:MM)")
    ops_finished: str = Field(description="Date et heure de fin des opérations (YYYY-MM-DD HH:MM)")
    allowed_hours: float = Field(description="Temps alloué en heures (ex: 96)")
    rate_per_day: float = Field(description="Taux de surestaries par jour")
    pannes: List[InterruptionSchema] = Field(description="Liste des interruptions")

# --- ÉTAPE 2 : LE TRADUCTEUR DE DATES ---
def formater_date(date_str):
    if not date_str: return None
    s = date_str.lower()
    mois_fr = {'janvier':'01','février':'02','mars':'03','avril':'04','mai':'05','juin':'06',
               'juillet':'07','août':'08','septembre':'09','octobre':'10','novembre':'11','décembre':'12'}
    for nom, num in mois_fr.items():
        if nom in s: s = s.replace(nom, num)
    s = re.sub(r'(lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|à|le|at|the)', '', s)
    match = re.search(r'(\d{1,4})[-/\s](\d{1,2})[-/\s](\d{1,4})\s+(\d{1,2}:\d{2})', s)
    if match:
        g = match.groups()
        # Gère JJ-MM-AAAA ou AAAA-MM-JJ
        if len(g[0]) == 4: date_iso = f"{g[0]}-{g[1].zfill(2)}-{g[2].zfill(2)} {g[3]}"
        else: date_iso = f"{g[2]}-{g[1].zfill(2)}-{g[0].zfill(2)} {g[3]}"
        return datetime.strptime(date_iso, "%Y-%m-%d %H:%M")
    return None

# --- ÉTAPE 3 : LE MOTEUR DE CALCUL ---
def calculer_maritime(chemin_txt):
    with open(chemin_txt, 'r', encoding='utf-8') as f:
        texte_source = f.read()

    # On force l'IA à répondre en JSON
    llm = Ollama(model=config.LLM_MODEL, base_url=config.OLLAMA_URL, temperature=0, request_timeout=120.0)
    s_llm = llm.as_structured_llm(LaytimeSchema)
    
    print("🧠 L'IA analyse le document...")
    try:
        # L'IA remplit le formulaire LaytimeSchema
        data = s_llm.complete(texte_source).obj
    except Exception as e:
        raise Exception(f"L'IA n'a pas pu structurer les données. Erreur : {e}")

    # Conversion des dates extraites
    nor = formater_date(data.nor_accepted)
    fin = formater_date(data.ops_finished)
    
    if not nor or not fin:
        raise Exception(f"Dates invalides. NOR: {data.nor_accepted}, FIN: {data.ops_finished}")

    # Logique métier 3C
    commenced = nor + timedelta(hours=6)
    laytime_rem = timedelta(hours=data.allowed_hours)
    total_deduit = timedelta(0)
    current_time = commenced
    audit = []

    # Tri des pannes
    pannes_triees = sorted(data.pannes, key=lambda x: formater_date(x.debut) or datetime.now())

    for p in pannes_triees:
        p_start = formater_date(p.debut)
        p_end = formater_date(p.fin)
        if not p_start or not p_end: continue
        
        p_start = max(p_start, commenced)
        if p_start < commenced + laytime_rem:
            ecoule = p_start - current_time
            if ecoule < laytime_rem:
                laytime_rem -= ecoule
                deduction = min(p_end - p_start, laytime_rem)
                total_deduit += deduction
                current_time = p_end
                audit.append(f"✅ ADMIS : {p.type} ({deduction.total_seconds()/3600:.2f}h)")
        else:
            audit.append(f"❌ REFUSÉ (OODAD) : {p.type}")

    # Calcul financier
    net_h = ((fin - commenced).total_seconds() - total_deduit.total_seconds()) / 3600
    diff_h = data.allowed_hours - net_h
    res_type = "SURESTARIES" if diff_h < 0 else "DESPATCH"
    taux_h = data.rate_per_day / 24
    montant = abs(diff_h) * taux_h if diff_h < 0 else abs(diff_h) * (taux_h / 2)

    return {
        "vessel": data.vessel_name, "type": res_type, "amount": montant, 
        "net_h": net_h, "alloue_h": data.allowed_hours, "audit": audit,
        "report": f"VESSEL: {data.vessel_name}\nRESULT: {res_type} {montant:,.2f} USD"
    }