"""Surface utile des locaux tertiaires d'après les DPE publiés par l'ADEME (depuis juillet 2021).

Appelé par pipeline.py : dpe_tertiaire(e, P) où P est le module pipeline (fonctions log, keys, sv, S, DEP).
Renvoie deux index adresse -> liste de {m2, date, activite}.
"""
import json, re

DPE_APIS = [
    "https://data.ademe.fr/data-fair/api/v1/datasets/dpe-v2-tertiaire-2",
    "https://data.ademe.fr/data-fair/api/v1/datasets/dpe-tertiaire",
]

def _json(P, url, **params):
    r = P.S.get(url, params=params or None, timeout=120, headers={"Accept": "application/json"})
    try:
        return r.json()
    except Exception:
        P.log(f"DPE : réponse inattendue de {url} (HTTP {r.status_code}, {r.headers.get('content-type')}) : {r.text[:160]!r}")
        return None

def _fields(P, api):
    meta = _json(P, api)
    if isinstance(meta, dict) and isinstance(meta.get("schema"), list):
        return [f.get("key") for f in meta["schema"] if f.get("key")]
    lines = _json(P, api + "/lines", size=1)
    if isinstance(lines, dict) and lines.get("results"):
        return list(lines["results"][0].keys())
    return []

def dpe_tertiaire(e, P):
    api, fields = None, []
    for a in DPE_APIS:
        fields = _fields(P, a)
        if fields: api = a; break
    if not api: raise RuntimeError("API DPE tertiaire injoignable")
    P.log(f"DPE tertiaire : {api} ; champs : " + ", ".join(fields))
    def pick(*pats):
        for p in pats:
            for k in fields:
                if re.search(p, k, re.I): return k
        return None
    k = {"dep": pick(r"^code_departement_ban$", r"code_departement"), "cp": pick(r"^code_postal_ban$", r"code_postal"),
         "insee": pick(r"^code_insee_ban$", r"code_insee"), "num": pick(r"^numero_voie_ban$", r"numero_voie"),
         "rue": pick(r"^nom_rue_ban$", r"nom_rue"), "adr": pick(r"^adresse_ban$", r"adresse_brut", r"^adresse"),
         "surf": pick(r"surface_utile", r"surface_(totale|tertiaire)", r"surface"),
         "act": pick(r"secteur_activite", r"activite", r"categorie_erp", r"usage"), "date": pick(r"date_etablissement", r"^date_")}
    P.log("DPE : champs retenus " + json.dumps(k))
    if not k["surf"] or not (k["adr"] or k["rue"]): raise RuntimeError("champs adresse ou surface introuvables")
    sel = ",".join(v for v in k.values() if v)
    qs = f'{k["dep"]}:"{P.DEP}"' if k["dep"] else f'{k["cp"]}:{P.DEP}*'
    url, params, rows = api + "/lines", {"qs": qs, "size": 10000, "select": sel}, []
    while url and len(rows) < 400_000:
        j = _json(P, url, **(params or {}))
        if not isinstance(j, dict): break
        rows += j.get("results") or []
        url, params = j.get("next"), None
    P.log(f"DPE tertiaires dans le {P.DEP} : {len(rows):,}")
    cp_insee = e.dropna(subset=["cp", "insee"]).groupby("cp")["insee"].agg(lambda s: s.mode().iat[0]).to_dict()
    by1, by2 = {}, {}
    sv = P.sv
    for row in rows:
        try: m2 = float(str(row.get(k["surf"]) or "").replace(",", "."))
        except ValueError: continue
        if not (5 <= m2 <= 50000): continue
        num = sv(str(row.get(k["num"]) or "")) if k["num"] else ""
        rue = sv(str(row.get(k["rue"]) or "")) if k["rue"] else ""
        if not (num and rue):
            m = re.match(r"\s*(\d+)\s*(?:bis|ter|b|t)?\s+(.+?)(?:\s+\d{5}\s+.*)?$", sv(str(row.get(k["adr"]) or "")), re.I)
            if not m: continue
            num, rue = m.group(1), m.group(2)
        insee = sv(str(row.get(k["insee"]) or "")) if k["insee"] else ""
        insee = insee or cp_insee.get(sv(str(row.get(k["cp"]) or "")) if k["cp"] else "", "")
        k1, k2 = P.keys(insee, num, rue)
        if not k1: continue
        rec = {"m2": round(m2), "date": sv(str(row.get(k["date"]) or ""))[:10] if k["date"] else "",
               "activite": sv(str(row.get(k["act"]) or "")) if k["act"] else ""}
        by1.setdefault(k1, []).append(rec); by2.setdefault(k2, []).append(rec)
    P.log(f"Adresses du {P.DEP} avec au moins une surface de local connue par DPE : {len(by1):,}")
    return by1, by2
