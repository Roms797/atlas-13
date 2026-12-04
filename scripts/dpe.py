"""Surface des locaux tertiaires d'après les DPE publiés par l'ADEME.

Deux jeux sont fusionnés : les DPE tertiaires récents (depuis juillet 2021) et l'ancien jeu (2013-2021).
Appelé par pipeline.py pour chaque département : dpe_tertiaire(e, P) où P est le module pipeline (log, keys, sv, S, DEP, STATS).
Renvoie deux index adresse -> liste de {m2, date, activite}.
"""
import json, re

BASE = "https://data.ademe.fr/data-fair/api/v1/datasets"
CANDIDATS = ["dpe01tertiaire", "dpe-v2-tertiaire-2", "dpe-tertiaire"]

def _json(P, url, **params):
    r = P.S.get(url, params=params or None, timeout=180, headers={"Accept": "application/json"})
    try:
        return r.json()
    except Exception:
        P.log(f"DPE : réponse inattendue de {url} (HTTP {r.status_code}, {r.headers.get('content-type')}) : {r.text[:120]!r}")
        return None

def _fields(P, api):
    """(identifiant réel du jeu, liste des champs) ; un même jeu peut avoir un alias et un identifiant technique."""
    meta = _json(P, api)
    if isinstance(meta, dict) and isinstance(meta.get("schema"), list):
        return meta.get("id") or api, [f.get("key") for f in meta["schema"] if f.get("key")]
    return None, []

def _datasets(P):
    """Identifiants des jeux DPE tertiaires : candidats connus + recherche dans le catalogue de l'ADEME."""
    ids = list(CANDIDATS)
    cat = _json(P, BASE, q="dpe tertiaire", size=50, select="id,title")
    if isinstance(cat, dict):
        found = [d for d in cat.get("results") or [] if re.search(r"tertiaire", f"{d.get('id')} {d.get('title')}", re.I)
                 and re.search(r"dpe|diagnostic", f"{d.get('id')} {d.get('title')}", re.I)]
        P.log("DPE : jeux trouvés dans le catalogue ADEME : " + "; ".join(f"{d.get('id')} ({d.get('title')})" for d in found))
        ids += [d["id"] for d in found if d.get("id") and d["id"] not in ids]
    return ids

def _pick(fields, *pats):
    for p in pats:
        for k in fields:
            if re.search(p, k, re.I): return k
    return None

_JEUX = None   # [(api, champs)] des jeux DPE tertiaires, cherchés une seule fois par passage
_DIT = set()   # jeux dont on a déjà journalisé les champs

def _read(P, api, fields):
    k = {"dep": _pick(fields, r"^code_departement_ban$", r"^code_departement$"),
         "cp": _pick(fields, r"^code_postal_ban$", r"^code_postal$", r"code_postal"),
         "num": _pick(fields, r"^numero_voie_ban$", r"^numero_voie$", r"^numero_rue$"),
         "rue": _pick(fields, r"^nom_rue_ban$", r"^nom_rue$"),
         "adr": _pick(fields, r"^adresse_ban$", r"^geo_adresse$", r"^adresse_brut$", r"^adresse_brute$"),
         "act": _pick(fields, r"^secteur_activite$", r"secteur_activite", r"^activite", r"categorie_erp_categorie"),
         "date": _pick(fields, r"^date_etablissement_dpe$", r"date_etablissement")}
    inseef = [f for f in ("code_insee_ban", "code_insee_commune_actualise", "code_insee_commune", "code_insee") if f in fields]
    surfs = [f for f in ("surface_utile", "surface_commerciale_contractuelle", "surface_thermique_lot", "shon") if f in fields]
    surfs += [f for f in fields if re.search(r"^surface_(utile|tertiaire|totale|chauffee|shab)", f) and f not in surfs]
    k["insee"] = inseef
    if api not in _DIT:
        _DIT.add(api); P.log(f"DPE {api.rsplit('/', 1)[-1]} : champs retenus {json.dumps(k)} ; surfaces {surfs}")
    if not surfs or not (k["adr"] or k["rue"]): return k, surfs, []
    sel = ",".join([v for n, v in k.items() if v and n != "insee"] + inseef + surfs)
    qs = f'{k["dep"]}:"{P.DEP}"' if k["dep"] else f'{k["cp"]}:{P.DEP}*'
    url, params, rows = api + "/lines", {"qs": qs, "size": 10000, "select": sel}, []
    while url and len(rows) < 600_000:
        j = _json(P, url, **(params or {}))
        if not isinstance(j, dict): break
        rows += j.get("results") or []
        url, params = j.get("next"), None
    return k, surfs, rows

def dpe_tertiaire(e, P):
    sv = lambda x: P.sv(str(x)) if x is not None else ""
    cp_insee = e.dropna(subset=["cp", "insee"]).groupby("cp")["insee"].agg(lambda s: s.mode().iat[0]).to_dict()
    global _JEUX
    if _JEUX is None:
        _JEUX, deja = [], set()
        for ds in _datasets(P):
            api = f"{BASE}/{ds}"
            real, fields = _fields(P, api)
            if fields and real not in deja: deja.add(real); _JEUX.append((api, fields))
    by1, by2, lus, stats = {}, {}, 0, {"retenus": 0, "sans_surface": 0, "sans_adresse": 0}
    for api, fields in _JEUX:
        k, surfs, rows = _read(P, api, fields)
        lus += len(rows)
        for row in rows:
            m2 = None
            for f in surfs:
                try: v = float(str(row.get(f) or "").replace(",", "."))
                except ValueError: continue
                if 5 <= v <= 50000: m2 = v; break
            if m2 is None: stats["sans_surface"] += 1; continue
            num = sv(row.get(k["num"])) if k["num"] else ""
            rue = sv(row.get(k["rue"])) if k["rue"] else ""
            if not (num and rue) and k["adr"]:
                m = re.match(r"\s*(\d+)\s*(?:bis|ter|quater|[a-d])?\b[\s,]+(.+?)(?:\s+\d{5}\b.*)?$", sv(row.get(k["adr"])), re.I)
                if m: num, rue = m.group(1), m.group(2)
            insee = next((sv(row.get(f)) for f in k["insee"] if re.fullmatch(r"\d[\dAB]\d{3}", sv(row.get(f)))), "")
            insee = insee or cp_insee.get(sv(row.get(k["cp"])) if k["cp"] else "", "")
            k1, k2 = P.keys(insee, num, rue) if insee and num and rue else (None, None)
            if not k1: stats["sans_adresse"] += 1; continue
            stats["retenus"] += 1
            rec = {"m2": round(m2), "date": sv(row.get(k["date"]))[:10] if k["date"] else "",
                   "activite": sv(row.get(k["act"])) if k["act"] else ""}
            by1.setdefault(k1, []).append(rec); by2.setdefault(k2, []).append(rec)
    if not _JEUX: raise RuntimeError("aucun jeu DPE tertiaire lisible")
    P.STATS.update(dpe_lus=lus, dpe_adresses=len(by1), dpe_sans_adresse=stats["sans_adresse"])
    return by1, by2
