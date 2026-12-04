"""Atlas – moteur de croisement des fichiers publics, France métropolitaine, département par département.

Chaque passage traite autant de départements que le temps le permet (le 13 d'abord, puis les moins à jour)
et garde le résultat de chacun dans cache/out/<dép>.json.gz (jamais publié en clair : build_site.py le chiffre).
Rapport public reports/etat.md : uniquement des comptages, aucune donnée nominative.
"""
import datetime as dt, io, json, os, re, time, traceback, unicodedata, zipfile
import duckdb, pandas as pd, requests

DEP = "13"   # département en cours (modifié par la boucle principale)
DEPARTEMENTS = {
    "01": "Ain", "02": "Aisne", "03": "Allier", "04": "Alpes-de-Haute-Provence", "05": "Hautes-Alpes", "06": "Alpes-Maritimes",
    "07": "Ardèche", "08": "Ardennes", "09": "Ariège", "10": "Aube", "11": "Aude", "12": "Aveyron", "13": "Bouches-du-Rhône",
    "14": "Calvados", "15": "Cantal", "16": "Charente", "17": "Charente-Maritime", "18": "Cher", "19": "Corrèze",
    "2A": "Corse-du-Sud", "2B": "Haute-Corse", "21": "Côte-d'Or", "22": "Côtes-d'Armor", "23": "Creuse", "24": "Dordogne",
    "25": "Doubs", "26": "Drôme", "27": "Eure", "28": "Eure-et-Loir", "29": "Finistère", "30": "Gard", "31": "Haute-Garonne",
    "32": "Gers", "33": "Gironde", "34": "Hérault", "35": "Ille-et-Vilaine", "36": "Indre", "37": "Indre-et-Loire", "38": "Isère",
    "39": "Jura", "40": "Landes", "41": "Loir-et-Cher", "42": "Loire", "43": "Haute-Loire", "44": "Loire-Atlantique",
    "45": "Loiret", "46": "Lot", "47": "Lot-et-Garonne", "48": "Lozère", "49": "Maine-et-Loire", "50": "Manche", "51": "Marne",
    "52": "Haute-Marne", "53": "Mayenne", "54": "Meurthe-et-Moselle", "55": "Meuse", "56": "Morbihan", "57": "Moselle",
    "58": "Nièvre", "59": "Nord", "60": "Oise", "61": "Orne", "62": "Pas-de-Calais", "63": "Puy-de-Dôme",
    "64": "Pyrénées-Atlantiques", "65": "Hautes-Pyrénées", "66": "Pyrénées-Orientales", "67": "Bas-Rhin", "68": "Haut-Rhin",
    "69": "Rhône", "70": "Haute-Saône", "71": "Saône-et-Loire", "72": "Sarthe", "73": "Savoie", "74": "Haute-Savoie",
    "75": "Paris", "76": "Seine-Maritime", "77": "Seine-et-Marne", "78": "Yvelines", "79": "Deux-Sèvres", "80": "Somme",
    "81": "Tarn", "82": "Tarn-et-Garonne", "83": "Var", "84": "Vaucluse", "85": "Vendée", "86": "Vienne", "87": "Haute-Vienne",
    "88": "Vosges", "89": "Yonne", "90": "Territoire de Belfort", "91": "Essonne", "92": "Hauts-de-Seine",
    "93": "Seine-Saint-Denis", "94": "Val-de-Marne", "95": "Val-d'Oise"}
# Ordre de première couverture : le 13 et ses voisins, puis les grandes zones commerciales, puis le reste.
PRIORITE = ["13", "84", "83", "04", "30", "06", "34", "05", "26", "69", "75", "92", "93", "94", "91", "78", "77", "95",
            "31", "33", "44", "59", "67", "35", "38", "74", "73", "57", "54", "76", "45", "37", "21", "63", "66", "64", "17"]
OUT_DIR = "cache/out"
TODAY = dt.date.today()
S = requests.Session(); S.headers["User-Agent"] = "atlas/1.0"
CON = duckdb.connect()
CON.execute("SET memory_limit='10GB'"); CON.execute("SET temp_directory='/tmp/duck'"); CON.execute("SET preserve_insertion_order=false")
REPORT = ["# État du moteur – France métropolitaine", f"Exécuté le {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())}"]
T0 = time.time()
STATS = {}   # comptages du département en cours (publiés dans reports/etat.md)
# Budget du passage (le job GitHub est coupé à 100 min) : on ne commence plus de département après DEADLINE.
DEADLINE = T0 + float(os.environ.get("ATLAS_BUDGET_MIN", "76")) * 60
BUDGET = {"gerants": 25 * 60, "cadastre": 20 * 60}   # secondes d'appels aux API lentes, pour tout le passage
# Réglages modifiables sans toucher au code : scripts/reglages.json (modifier ce fichier relance aussi un passage).
try:
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "reglages.json"), encoding="utf-8") as _f: REGLAGES = json.load(_f)
except Exception:
    REGLAGES = {}

def log(msg):
    line = f"[{time.time()-T0:6.0f}s] {msg}"; print(line, flush=True); REPORT.append("- " + str(msg))

def save_report():
    os.makedirs("reports", exist_ok=True)
    open("reports/etat.md", "w").write("\n\n".join(REPORT))

def sv(x):
    return x if isinstance(x, str) and x != "nan" else ""

def download(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 0: return path
    with S.get(url, stream=True, timeout=300) as r:
        r.raise_for_status()
        with open(path + ".part", "wb") as f:
            for c in r.iter_content(1 << 22): f.write(c)
    os.rename(path + ".part", path); return path

def dg_resources(dataset_id):
    r = S.get(f"https://www.data.gouv.fr/api/1/datasets/{dataset_id}/", timeout=60); r.raise_for_status()
    return r.json()["resources"]

# ---------------------------------------------------------------- parcelles
def parcel(insee, prefixe, section, numero, source):
    insee, prefixe, section, numero = sv(insee), sv(prefixe) or "000", sv(section).strip(), sv(numero).strip()
    if not (insee and section and numero): return None
    section = section.lstrip("0") or "0"; prefixe = prefixe.zfill(3)
    try: n = str(int(numero))
    except ValueError: n = numero
    return {"insee": insee, "prefixe": prefixe, "section": section, "numero": n, "source": source}

def parcel_from_idu(idu, source):
    idu = sv(idu)
    if len(idu) != 14: return None
    return parcel(idu[:5], idu[5:8], idu[8:10], idu[10:14], source)

# ---------------------------------------------------------------- adresses
TYPES = set("""RUE R AV AVE AVENUE BD BOULEVARD CHE CHEM CHEMIN RTE ROUTE PL PLACE ALL ALLEE ALLEES IMP IMPASSE CRS COURS QUAI QU
TRA TRAV TRAVERSE RES RESIDENCE CITE SQ SQUARE PROM PROMENADE LOT LOTISSEMENT ZA ZAC ZI ZONE CTRE CENTRE MTE MONTEE PAS PASSAGE
CD VC RN HAM HAMEAU QUA QUAR QUARTIER LD LIEU DIT ESP ESPLANADE PARC DOM DOMAINE VOIE GR GRANDE RUELLE RLE SEN SENTIER PRV
CHS CHAUSSEE FG FAUBOURG PONT PTE PORTE RPT ROND POINT HLM ZUP""".split())
STOP = {"DE", "DU", "DES", "LA", "LE", "LES", "L", "D", "ET", "A", "AU", "AUX", "EN", "SUR"}
ABBR = {"SAINT": "ST", "SAINTE": "STE", "GENERAL": "GEN", "MARECHAL": "MAL", "COMMANDANT": "CDT", "DOCTEUR": "DR",
        "PRESIDENT": "PDT", "PROFESSEUR": "PR", "CAPITAINE": "CAP", "LIEUTENANT": "LT", "COLONEL": "COL", "NOTRE": "N", "DAME": "D"}

def strip(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().upper()
    return re.sub(r"[^A-Z0-9]+", " ", s).strip()

def voie_tokens(voie):
    toks = strip(voie).split()
    while toks and toks[0] in TYPES and len(toks) > 1: toks = toks[1:]
    toks = [ABBR.get(t, t) for t in toks]
    return [t for t in toks if t not in STOP]

def city_key(insee):
    insee = str(insee or "")
    return "MRS" if insee == "13055" or re.fullmatch(r"132(0[1-9]|1[0-6])", insee) else insee

def num_of(n):
    m = re.match(r"\s*0*(\d+)", str(n or ""))
    if not m: return None
    v = int(m.group(1)); return v if 0 < v < 9000 else None

def keys(insee, num, voie):
    n = num_of(num); t = voie_tokens(voie)
    if n is None or not t: return None, None
    ck = city_key(insee)
    return f"{ck}|{n}|{''.join(t)}", f"{ck}|{n}|{t[-1]}"

def lambert_to_wgs(x, y):
    try:
        from pyproj import Transformer
        lon, lat = lambert_to_wgs.t.transform(x, y); return round(lat, 6), round(lon, 6)
    except Exception:
        return None, None
try:
    from pyproj import Transformer
    lambert_to_wgs.t = Transformer.from_crs(2154, 4326, always_xy=True)
except Exception:
    pass

# ---------------------------------------------------------------- 1. SIRENE
COMMERCE = re.compile(r"^(47\.[1-7]|47\.81|56\.10|56\.30|96\.02|96\.04|95\.2|77\.2|68\.31|79\.1|66\.22|64\.19|45\.[13]2|74\.20|86\.23|75\.00|96\.09)")
NON_OCCUPANT = re.compile(r"^(68\.20|68\.10|68\.32|64\.20|70\.10|82\.11|41\.10|94\.99|98\.)")

SIRENE_DIR = "/tmp/sirene"
def prepare_sirene():
    """Télécharge SIRENE (établissements + unités légales) et le découpe par département, en une seule passe."""
    res = dg_resources("5b7ffc618b4c4169d30727e0")
    def pick(pat):
        c = [r for r in res if re.search(pat, r["title"], re.I) and "parquet" in (r.get("format") or "").lower()]
        return sorted(c, key=lambda r: r.get("last_modified") or "", reverse=True)[0]["url"]
    download(pick(r"StockEtablissement -"), "/tmp/etab.parquet"); download(pick(r"StockUniteLegale -"), "/tmp/ul.parquet")
    cols = {r[0] for r in CON.execute("DESCRIBE SELECT * FROM read_parquet('/tmp/etab.parquet')").fetchall()}
    want = {"siret": "siret", "siren": "siren", "etatAdministratifEtablissement": "etat", "dateDebut": "date_debut",
            "activitePrincipaleEtablissement": "naf", "numeroVoieEtablissement": "num", "indiceRepetitionEtablissement": "ind",
            "typeVoieEtablissement": "typevoie", "libelleVoieEtablissement": "voie", "codePostalEtablissement": "cp",
            "libelleCommuneEtablissement": "commune", "codeCommuneEtablissement": "insee", "enseigne1Etablissement": "enseigne",
            "denominationUsuelleEtablissement": "denom_usuelle", "dateCreationEtablissement": "creation",
            "coordonneeLambertAbscisseEtablissement": "x", "coordonneeLambertOrdonneeEtablissement": "y"}
    sel = ", ".join(f'CAST(e."{k}" AS VARCHAR) AS {v}' for k, v in want.items() if k in cols)
    code = 'CAST(e."codeCommuneEtablissement" AS VARCHAR)'
    t = time.time()
    CON.execute(f"""COPY (
        SELECT {sel}, u.denominationUniteLegale, substr({code}, 1, 2) AS dep
        FROM read_parquet('/tmp/etab.parquet') e
        LEFT JOIN (SELECT CAST(siren AS VARCHAR) AS siren, CAST(denominationUniteLegale AS VARCHAR) AS denominationUniteLegale
                   FROM read_parquet('/tmp/ul.parquet')) u ON CAST(e.siren AS VARCHAR) = u.siren
        WHERE {code} IS NOT NULL AND {code} NOT LIKE '97%' AND {code} NOT LIKE '98%'
    ) TO '{SIRENE_DIR}' (FORMAT parquet, PARTITION_BY (dep), OVERWRITE_OR_IGNORE)""")
    for f in ("/tmp/etab.parquet", "/tmp/ul.parquet"):
        try: os.remove(f)
        except OSError: pass
    since = (TODAY - dt.timedelta(days=365 * 4)).isoformat()
    sirens = {r[0] for r in CON.execute(f"""SELECT DISTINCT siren FROM read_parquet('{SIRENE_DIR}/*/*.parquet', hive_partitioning=1)
        WHERE regexp_matches(naf, '{COMMERCE.pattern}') AND (etat = 'A' OR date_debut >= '{since}')""").fetchall()}
    log(f"SIRENE France découpé par département en {time.time()-t:.0f} s ; {len(sirens):,} entreprises avec un commerce ouvert ou fermé depuis moins de 4 ans")
    return sirens

def sirene():
    df = CON.execute(f"SELECT * FROM read_parquet('{SIRENE_DIR}/dep={DEP}/*.parquet')").df()
    df = df.drop(columns=[c for c in ("dep",) if c in df])
    for c in ("x", "y"):
        if c in df: df[c] = pd.to_numeric(df[c], errors="coerce")
    df["is_com"] = df["naf"].fillna("").str.match(COMMERCE)
    df["is_occ"] = (df["etat"] == "A") & ~df["naf"].fillna("").str.match(NON_OCCUPANT)
    kk = [keys(i, n, v) for i, n, v in zip(df["insee"], df["num"], df["voie"])]
    df["k1"] = [a for a, b in kk]; df["k2"] = [b for a, b in kk]
    STATS["etablissements"] = len(df)
    STATS["commerces_actifs"] = int((df["is_com"] & (df["etat"] == "A")).sum())
    return df

# ---------------------------------------------------------------- 2. Locaux des personnes morales
def owner_type(groupe, forme_abr, forme, denom):
    groupe, forme_abr, forme, denom = sv(groupe), sv(forme_abr), sv(forme), sv(denom)
    g = groupe[:1]; f = forme_abr.upper(); d = strip(denom)
    if g and g in "12349": return "Collectivité / bailleur public"
    if g == "5": return "Bailleur social (HLM)"
    if re.search(r"\b(SCPI|OPCI|ASSURANCE|ASSURANCES|PREDICA|AXA|ALLIANZ|GENERALI|CNP|AMUNDI|PRIMONIAL|PERIAL|CORUM|SOFIDY|UNOFI|PRAEMIA|PAREF|IMMORENTE|CAISSE DES DEPOTS|MUTUELLE|MACIF|MAIF|MAAF|GROUPAMA|AG2R|MALAKOFF|KLEPIERRE|UNIBAIL|MERCIALYS|CARMILA|ICADE|GECINA|ALTAREA|FREY|CEETRUS|NHOOD|IMMOCHAN)\b", d):
        return "Institutionnel (assureur, SCPI, OPCI…)"
    if f == "SCPI": return "Institutionnel (assureur, SCPI, OPCI…)"
    if forme == "6540" or f == "SCI": return "SCI"
    if g == "6": return "Collectivité / bailleur public"
    if re.search(r"FONCIER|IMMOBILI|PATRIMOIN|INVEST", d): return "Foncière / investisseur privé"
    return "Société"

def locaux_pm():
    url = "https://data.economie.gouv.fr/api/v2/catalog/datasets/fichiers-des-locaux-et-des-parcelles-des-personnes-morales/attachments/fichiers_des_locaux_situation_2026zip"
    download(url, "/tmp/pm.zip")
    z = zipfile.ZipFile("/tmp/pm.zip")
    names = [n for n in z.namelist() if re.search(rf"_{DEP}0\.csv$", n, re.I)] or [n for n in z.namelist() if re.search(rf"_{DEP}\w?\.csv$", n, re.I)]
    if not names: raise RuntimeError(f"fichier des locaux introuvable pour le {DEP}")
    with z.open(names[0]) as f:
        pm = pd.read_csv(f, sep=";", dtype=str, encoding="utf-8", on_bad_lines="skip")
    pm.columns = [strip(c).replace(" ", "_") for c in pm.columns]
    STATS["lots_personnes_morales"] = len(pm)
    pm["insee"] = DEP + pm["CODE_COMMUNE"].str.zfill(3)
    kk = [keys(i, n, v) for i, n, v in zip(pm["insee"], pm["N_VOIRIE"], pm["NOM_VOIE"])]
    pm["k1"] = [a for a, b in kk]; pm["k2"] = [b for a, b in kk]
    pm["rdc"] = pm["NIVEAU"].fillna("").str.strip().isin(["00", "0"])
    pm["parcelle"] = pm["insee"] + "|" + pm["PREFIXE"].fillna("") + "|" + pm["SECTION"].fillna("") + "|" + pm["N_PLAN"].fillna("")
    pm["type"] = [owner_type(g, fa, fo, d) for g, fa, fo, d in zip(pm["GROUPE_PERSONNE"], pm["FORME_JURIDIQUE_ABREGEE"], pm["FORME_JURIDIQUE"], pm["DENOMINATION"])]
    return pm

def owners_by_key(pm, key):
    g = (pm[pm[key].notna()]
         .groupby([key, "N_SIREN", "DENOMINATION", "FORME_JURIDIQUE_ABREGEE", "type"], dropna=False)
         .agg(lots=("rdc", "size"), lots_rdc=("rdc", "sum"), parcelle=("parcelle", "first")).reset_index()
         .sort_values([key, "lots_rdc", "lots"], ascending=[True, False, False]))
    out = {}
    for k, sub in g.groupby(key, sort=False):
        out[k] = [{"siren": sv(r.N_SIREN), "nom": sv(r.DENOMINATION), "forme": sv(r.FORME_JURIDIQUE_ABREGEE), "type": r.type,
                   "lots": int(r.lots), "lots_rdc": int(r.lots_rdc), "parcelle": sv(r.parcelle)} for r in sub.head(3).itertuples()]
    return out

# ---------------------------------------------------------------- 3. DVF
def dvf():
    frames = []
    for y in range(TODAY.year - 5, TODAY.year + 1):
        path = f"/tmp/dvf-{DEP}-{y}.csv.gz"
        try:
            download(f"https://files.data.gouv.fr/geo-dvf/latest/csv/{y}/departements/{DEP}.csv.gz", path)
            f = pd.read_csv(path, dtype=str, low_memory=False)
            frames.append(f[f["type_local"].fillna("").str.startswith("Local")])
        except Exception:
            pass
        finally:
            try: os.remove(path)
            except OSError: pass
    if not frames: return {}, {}   # Alsace-Moselle : pas de DVF
    d = pd.concat(frames)
    d = d[d["type_local"].fillna("").str.startswith("Local")]
    d["surface"] = pd.to_numeric(d["surface_reelle_bati"], errors="coerce")
    d["prix"] = pd.to_numeric(d["valeur_fonciere"], errors="coerce")
    kk = [keys(i, n, v) for i, n, v in zip(d["code_commune"], d["adresse_numero"], d["adresse_nom_voie"])]
    d["k1"] = [a for a, b in kk]; d["k2"] = [b for a, b in kk]
    d = d.sort_values("date_mutation")
    STATS["ventes_locaux"] = len(d)
    rec = lambda r: {"date": r["date_mutation"], "prix": None if pd.isna(r["prix"]) else float(r["prix"]),
                     "surface": None if pd.isna(r["surface"]) else float(r["surface"]), "parcelle": sv(r["id_parcelle"])}
    by1 = {k: rec(r) for k, r in d.dropna(subset=["k1"]).groupby("k1").tail(1).set_index("k1").iterrows()}
    by2 = {k: rec(r) for k, r in d.dropna(subset=["k2"]).groupby("k2").tail(1).set_index("k2").iterrows()}
    return by1, by2

# ---------------------------------------------------------------- 3 bis. Surface des locaux : DPE tertiaires (ADEME), voir scripts/dpe.py
import sys
import dpe as dpe_mod
import site_store

def surface_of(k1, k2, dpe):
    """Surfaces des locaux diagnostiqués à cette adresse (rapprochement exact, sinon approché)."""
    by1, by2 = dpe
    recs, approx = by1.get(k1), False
    if not recs and k2 in by2: recs, approx = by2[k2], True
    if not recs: return None
    recs = sorted(recs, key=lambda r: r["date"], reverse=True)
    seen, uniq = set(), []
    for r in recs:
        if r["m2"] not in seen: seen.add(r["m2"]); uniq.append(r)
    return {"locaux": uniq[:6], "approx": approx, "source": "DPE"}

# ---------------------------------------------------------------- 4. Dirigeants des SCI
CACHE_DIR = "cache"
def _open(path, mode, gz):
    import gzip
    return gzip.open(path, mode + "t", encoding="utf-8") if gz else open(path, mode, encoding="utf-8")
def load_cache(name):
    p = os.path.join(CACHE_DIR, name)
    try:
        with _open(p, "r", p.endswith(".gz")) as f: return json.load(f)
    except Exception: return {}
def save_cache(name, data):
    p = os.path.join(CACHE_DIR, name); os.makedirs(os.path.dirname(p), exist_ok=True)
    with _open(p + ".part", "w", p.endswith(".gz")) as f: json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(p + ".part", p)

GERANTS = {}
GERANTS_CACHE = {}   # siren -> {"d": date de consultation, "v": résultat}, conservé d'un passage à l'autre
def gerant(siren):
    if siren in GERANTS: return GERANTS[siren]
    c = GERANTS_CACHE.get(siren)
    if c and c.get("d", "") >= (TODAY - dt.timedelta(days=90)).isoformat():
        GERANTS[siren] = c.get("v"); return GERANTS[siren]
    out = None
    for attempt in range(4):
        try:
            r = S.get("https://recherche-entreprises.api.gouv.fr/search", params={"q": siren, "per_page": 1}, timeout=30)
            if r.status_code == 429: time.sleep(2 + attempt * 3); continue
            res = [e for e in (r.json().get("results") or []) if e.get("siren") == siren]
            if res:
                dirs = res[0].get("dirigeants") or []
                pp = [d for d in dirs if d.get("type_dirigeant") == "personne physique" and d.get("annee_de_naissance")]
                ger = [d for d in pp if "rant" in (d.get("qualite") or "")] or pp
                if ger:
                    d = sorted(ger, key=lambda d: d["annee_de_naissance"])[0]
                    out = {"nom": " ".join(x for x in ((d.get("prenoms") or "").split(" ")[0], d.get("nom")) if x).title(),
                           "annee": int(d["annee_de_naissance"]), "personne_physique": True}
                elif dirs:
                    d = dirs[0]
                    out = {"nom": d.get("denomination") or d.get("nom"), "annee": None, "personne_physique": False}
                out = out or {}
            break
        except Exception:
            time.sleep(2)
    time.sleep(0.16)
    GERANTS[siren] = out
    if out is not None: GERANTS_CACHE[siren] = {"d": TODAY.isoformat(), "v": out}
    gerant.api_calls = getattr(gerant, "api_calls", 0) + 1
    return out

# ---------------------------------------------------------------- 5. BODACC
BODACC = "https://bodacc-datadila.opendatasoft.com/api/explore/v2.1/catalog/datasets/annonces-commerciales"

def parse_annonce(a):
    j = a.get("jugement") or {}
    if isinstance(j, str):
        try: j = json.loads(j)
        except Exception: j = {}
    reg = a.get("registre") or []
    if isinstance(reg, str): reg = [reg]
    return {"siren": re.sub(r"\D", "", reg[0])[:9] if reg else "", "date": a.get("dateparution"), "famille": j.get("famille"),
            "nature": j.get("nature"), "date_jugement": j.get("date"), "complement": j.get("complementJugement") or "",
            "nom": a.get("commercant"), "tribunal": a.get("tribunal"), "url": a.get("url_complete")}

MANDATAIRE_RES = [
    re.compile(r"(?:d[ée]sign(?:ant|e)\s+)?(?:en qualit[ée] de\s+)?(?:liquidateur(?: judiciaire)?|mandataire judiciaire|mandataire liquidateur)\s*:?\s*((?:la |le )?(?:SELARL|SELAS|SELAFA|SCP|SAS|SELASU|Ma[îi]tre|Me|M\.|Mme)\b[^;]{3,160})", re.I),
    re.compile(r"((?:SELARL|SELAS|SELAFA|SCP)\b[^;]{3,120}?)\s*,?\s*(?:en qualit[ée] de|ès qualit[ée]s de)\s+(?:liquidateur|mandataire)", re.I),
]
def extract_mandataire(text):
    t = re.sub(r"\s+", " ", text or "")
    for rx in MANDATAIRE_RES:
        m = rx.search(t)
        if m:
            s = re.split(r"\s*(?:les d[ée]clarations|nature de la proc[ée]dure|date de cessation|a d[ée]sign|en remplacement)", m.group(1), maxsplit=1, flags=re.I)[0]
            s = re.split(r"\.(?=\s+[A-Z]|[A-Z][a-z])|,\s*(?:avec|pour)\s", s, maxsplit=1)[0]
            return s.strip(" ,.;")[:180]
    return ""

def aggregate_annonces(rows, by=None):
    """Regroupe les annonces par SIREN : dernière annonce, liquidation, mandataire."""
    by = {} if by is None else by
    for a in sorted(rows, key=lambda a: a["date"] or ""):
        if not a["siren"]: continue
        cur = by.setdefault(a["siren"], {"liquidation": False, "derniere": None, "mandataire": "", "annonce_mandataire": None})
        if re.search(r"liquidation", f"{a['nature'] or ''} {a['famille'] or ''}", re.I): cur["liquidation"] = True
        if cur["derniere"] is None or (a["date"] or "") >= (cur["derniere"]["date"] or ""): cur["derniere"] = a
        m = extract_mandataire(a.get("complement"))
        if m and (a["date"] or "") >= cur.get("date_mandataire", ""):
            cur["mandataire"] = m; cur["annonce_mandataire"] = a["url"]; cur["date_mandataire"] = a["date"] or ""
    return by

def _bodacc_chunk(a, b, sirens):
    """Annonces de procédures collectives publiées entre a (inclus) et b (exclu), toute la France, pour les SIREN voulus."""
    import csv
    csv.field_size_limit(10_000_000)
    rows, lus = [], 0
    with S.get(BODACC + "/exports/csv", stream=True, timeout=1800, params={
            "where": f"familleavis=\"collective\" and dateparution >= date'{a}' and dateparution < date'{b}'",
            "select": "registre,dateparution,jugement,url_complete,tribunal,commercant,numerodepartement", "delimiter": ";"}) as r:
        r.raise_for_status(); r.raw.decode_content = True
        for x in csv.DictReader(io.TextIOWrapper(r.raw, encoding="utf-8-sig", newline=""), delimiter=";"):
            lus += 1
            if re.sub(r"\D", "", x.get("registre") or "")[:9] in sirens: rows.append(parse_annonce(x))
    return rows, lus

def bodacc_france(sirens, years=5, budget_s=20 * 60):
    """Procédures collectives de toute la France sur 5 ans, gardées pour les entreprises qui ont des commerces.
    En cache : chaque passage lit d'abord les annonces parues depuis le précédent, puis remonte dans le passé
    (par trimestre, du plus récent au plus ancien) jusqu'à couvrir 5 ans, dans la limite de budget_s."""
    c = load_cache("bodacc.json.gz") or {}
    by = c.get("by") or {}
    debut = (TODAY - dt.timedelta(days=365 * years)).isoformat()
    fin = (TODAY + dt.timedelta(days=1)).isoformat()
    de, a_ = c.get("de"), c.get("a")
    if not (de and a_): de = a_ = fin
    t, lus_total, nouvelles = time.time(), 0, 0
    def lire(a, b):
        nonlocal lus_total, nouvelles
        for essai in range(3):
            try:
                rows, lus = _bodacc_chunk(a, b, sirens); break
            except Exception as ex:
                if essai == 2:
                    log(f"BODACC : échec sur la période {a} – {b} ({type(ex).__name__}), reprise au prochain passage"); return False
                time.sleep(10)
        aggregate_annonces(rows, by)
        for v in by.values():
            if v.get("derniere"): v["derniere"].pop("complement", None)
        lus_total += lus; nouvelles += len(rows); return True
    # 1. les nouveautés, depuis le dernier passage
    a = (dt.date.fromisoformat(a_) - dt.timedelta(days=10)).isoformat() if a_ < fin else fin
    while a < fin:
        b = min((dt.date.fromisoformat(a) + dt.timedelta(days=92)).isoformat(), fin)
        if not lire(a, b): break
        a_ = a = b
    # 2. le passé, trimestre par trimestre, tant que le budget le permet
    while de > debut and time.time() - t < budget_s:
        a = max((dt.date.fromisoformat(de) - dt.timedelta(days=92)).isoformat(), debut)
        if not lire(a, de): break
        de = a
    by = {k: v for k, v in by.items() if v.get("derniere") and (v["derniere"].get("date") or "") >= debut}
    save_cache("bodacc.json.gz", {"de": de, "a": a_, "by": by})
    log(f"BODACC France : {lus_total:,} annonces lues en {time.time()-t:.0f} s, {nouvelles:,} retenues ; "
        f"{len(by):,} entreprises à commerces avec une procédure ; période couverte : {de} – {a_}"
        + ("" if de <= debut else " (le reste sera lu aux prochains passages)"))
    return by

# ---------------------------------------------------------------- 6. Sitadel + géocodage BAN
def geocode_ban(df, cols, lot=800):
    """Géocode un tableau via l'API adresse (envoi CSV, par lots, avec nouvelles tentatives). Renvoie latitude, longitude, score."""
    parts = []
    for i in range(0, len(df), lot):
        buf = io.StringIO(); df[cols].iloc[i:i + lot].to_csv(buf, index=False)
        for essai in range(4):
            try:
                r = S.post("https://api-adresse.data.gouv.fr/search/csv/", files={"data": ("a.csv", buf.getvalue().encode("utf-8"))},
                           data=[("columns", "adresse"), ("citycode", "insee"), ("postcode", "cp")], timeout=600)
                r.raise_for_status(); break
            except Exception:
                if essai == 3: raise
                time.sleep(5 + 10 * essai)
        parts.append(pd.read_csv(io.StringIO(r.content.decode("utf-8")), dtype=str))
    g = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    return pd.to_numeric(g.get("latitude"), errors="coerce"), pd.to_numeric(g.get("longitude"), errors="coerce"), pd.to_numeric(g.get("result_score"), errors="coerce")

def prepare_sitadel():
    """Charge une fois les permis créant du commerce depuis 2019, toute la France."""
    url = "https://data.statistiques.developpement-durable.gouv.fr/dido/api/v1/datafiles/f8f0700f-806c-40a7-83b1-f21cf507e7c4/csv"
    download(url, "/tmp/sitadel.csv")
    n = lambda c: f"coalesce(try_cast(replace({c}, ',', '.') AS DOUBLE), 0)"
    CON.execute(f"""CREATE OR REPLACE TABLE sitadel AS SELECT * FROM read_csv('/tmp/sitadel.csv', delim=';', header=true, all_varchar=true, quote='"', ignore_errors=true)
                    WHERE {n('SURF_COM_CREEE')} + {n('SURF_COM_ISSUE_TRANSFO')} > 0 AND coalesce(DATE_REELLE_AUTORISATION, '') >= '2019-01-01'""")
    log(f"Permis créant du commerce depuis 2019, France : {CON.execute('SELECT count(*) FROM sitadel').fetchone()[0]:,}")

def sitadel():
    s = CON.execute(f"SELECT * FROM sitadel WHERE DEP_CODE = '{DEP}'").df()
    num = lambda c: pd.to_numeric(s.get(c), errors="coerce").fillna(0)
    s["surf_com"] = num("SURF_COM_CREEE") + num("SURF_COM_ISSUE_TRANSFO")
    s["surf_com_demolie"] = num("SURF_COM_DEMOLIE")
    s = s[(s["surf_com"] > 0) & (s["DATE_REELLE_AUTORISATION"].fillna("") >= "2019-01-01")].reset_index(drop=True)
    s["adresse"] = [" ".join(x for x in (sv(a), sv(b)) if x) or sv(c) for a, b, c in zip(s["ADR_NUM_TER"], s["ADR_LIBVOIE_TER"], s["ADR_LIEUDIT_TER"])]
    s["insee"] = s["COMM"].fillna(""); s["cp"] = s["ADR_CODPOST_TER"].fillna("")
    try:
        lat, lon, score = geocode_ban(s, ["adresse", "insee", "cp"])
        s["lat"], s["lon"], s["gscore"] = lat.values, lon.values, score.values
    except Exception as e:
        log(f"{DEP} : géocodage des permis impossible ({type(e).__name__})"); s["lat"] = s["lon"] = s["gscore"] = None
    etat = {"2": "Autorisé, non commencé", "4": "Annulé", "5": "Commencé", "6": "Achevé"}
    out = []
    for r in s.itertuples():
        aut = sv(r.DATE_REELLE_AUTORISATION); e = sv(r.ETAT_DAU)
        try: age_m = (TODAY - dt.date.fromisoformat(aut[:10])).days // 30
        except Exception: age_m = None
        ok = r.gscore is not None and not pd.isna(r.gscore) and r.gscore >= 0.4
        out.append({"commune": sv(r.ADR_LOCALITE_TER), "cp": sv(r.cp), "adresse": r.adresse, "type": sv(r.TYPE_DAU), "numero": sv(r.NUM_DAU),
                    "etat": etat.get(e, e), "date_autorisation": aut[:10], "date_chantier": sv(r.DATE_REELLE_DOC)[:10],
                    "demandeur": sv(r.DENOM_DEM), "siren_demandeur": sv(r.SIREN_DEM), "surf_commerce": int(r.surf_com),
                    "surf_commerce_demolie": int(r.surf_com_demolie), "parcelle": f"{sv(r.SEC_CADASTRE1)} {sv(r.NUM_CADASTRE1)}".strip(),
                    "non_sorti": e == "2" and age_m is not None and age_m >= 24,
                    "lat": round(float(r.lat), 6) if ok else None, "lon": round(float(r.lon), 6) if ok else None})
    STATS.update(permis=len(out), permis_non_sortis=sum(o["non_sorti"] for o in out), permis_sur_carte=sum(1 for o in out if o["lat"]))
    return out

# ---------------------------------------------------------------- 7. Parcelles (API cadastre IGN)
def cadastre_point(lat, lon):
    geom = json.dumps({"type": "Point", "coordinates": [lon, lat]})
    for attempt in range(3):
        try:
            r = S.get("https://apicarto.ign.fr/api/cadastre/parcelle", params={"geom": geom, "_limit": 1}, timeout=30)
            if r.status_code == 429: time.sleep(3 + attempt * 3); continue
            if r.status_code != 200: return None
            feats = r.json().get("features") or []
            if not feats: return {}
            p = feats[0].get("properties") or {}
            insee = p.get("code_insee") or ((p.get("code_dep") or "") + (p.get("code_com") or ""))
            pc = parcel_from_idu(p.get("idu"), "cadastre") or parcel(insee, p.get("com_abs") or p.get("code_arr"), p.get("section"), p.get("numero"), "cadastre")
            if pc and p.get("contenance"): pc["contenance"] = p.get("contenance")
            return pc or {}
        except Exception:
            time.sleep(2)
    return None

PARCELLES = None
def add_parcelles(vac):
    global PARCELLES
    if PARCELLES is None: PARCELLES = load_cache("parcelles.json.gz") or load_cache("parcelles.json")
    cache, calls, src = PARCELLES, 0, {"proprietaire": 0, "dvf": 0, "cadastre": 0, "aucune": 0}
    for v in vac:
        pc = None
        for o in v["proprietaires"]:
            parts = (o.get("parcelle") or "").split("|")
            if len(parts) == 4: pc = parcel(*parts, "proprietaire")
            if pc: break
        if not pc and v.get("dvf"): pc = parcel_from_idu(v["dvf"].get("parcelle"), "dvf")
        if not pc and v.get("lat") and v.get("lon"):
            ck = f"{v['lat']:.6f},{v['lon']:.6f}"
            if ck in cache: pc = cache[ck] or None
            elif BUDGET["cadastre"] > 0 and time.time() < DEADLINE:
                t1 = time.time(); res = cadastre_point(v["lat"], v["lon"]); calls += 1; time.sleep(0.12)
                BUDGET["cadastre"] -= time.time() - t1
                if res is not None: cache[ck] = res
                pc = res or None
        v["parcelle"] = pc
        src[pc["source"] if pc else "aucune"] += 1
        for o in v["proprietaires"]: o.pop("parcelle", None)
    STATS.update(parcelles=src, appels_cadastre=calls)
    return vac

# ---------------------------------------------------------------- Croisement
def fmt_adresse(r):
    parts = [sv(r.get(c)) for c in ("num", "ind", "typevoie", "voie")]
    return re.sub(r"\s+", " ", " ".join(p for p in parts if p)).strip()

def build_vacants(e, pm, dvf1, dvf2, liq, dpe):
    since = (TODAY - dt.timedelta(days=365 * 4)).isoformat()
    e = e[e["k1"].notna()]
    occ1 = set(e.loc[e["is_occ"], "k1"])
    com_closed = e[e["is_com"] & (e["etat"] == "F") & (e["date_debut"].fillna("") >= since)]
    cand = com_closed[~com_closed["k1"].isin(occ1)]
    own1, own2 = owners_by_key(pm, "k1"), owners_by_key(pm, "k2")
    out = []
    for k, sub in cand.sort_values("date_debut").groupby("k1"):
        last = sub.iloc[-1]; k2 = last["k2"]
        lat, lon = (lambert_to_wgs(last["x"], last["y"]) if pd.notna(last.get("x")) and pd.notna(last.get("y")) else (None, None))
        lq = liq.get(sv(last.get("siren")))
        out.append({
            "id": re.sub(r"[^A-Za-z0-9]", "-", k)[:120],
            "adresse": fmt_adresse(last), "cp": sv(last.get("cp")), "commune": sv(last.get("commune")), "insee": sv(last.get("insee")),
            "lat": lat, "lon": lon,
            "dernier": {"nom": sv(last.get("enseigne")) or sv(last.get("denom_usuelle")) or sv(last.get("denominationUniteLegale")),
                        "naf": sv(last.get("naf")), "siret": sv(last.get("siret")), "fermeture": sv(last.get("date_debut")), "ouverture": sv(last.get("creation"))},
            "procedure": ({"liquidation": lq["liquidation"], "mandataire": lq["mandataire"], "annonce_mandataire": lq["annonce_mandataire"],
                           "derniere_date": lq["derniere"]["date"], "derniere_url": lq["derniere"]["url"]} if lq else None),
            "nb_fermetures": int(len(sub)), "proprietaires": own1.get(k) or own2.get(k2) or [],
            "dvf": dvf1.get(k) or ({**dvf2[k2], "approx": True} if k2 in dvf2 else None),
            "surface_local": surface_of(k, k2, dpe)})
    STATS.update(vacants_surface_dpe=sum(1 for v in out if v["surface_local"]),
                 vacants_surface_vente=sum(1 for v in out if not v["surface_local"] and v["dvf"] and v["dvf"].get("surface") and not v["dvf"].get("approx")))
    sci = sorted({o["siren"] for v in out for o in v["proprietaires"][:2] if o["type"] == "SCI" and o.get("siren")})
    STATS.update(vacants=len(out), vacants_proprietaire=sum(1 for v in out if v["proprietaires"]), sci=len(sci),
                 vacants_ancien_occupant_en_procedure=sum(1 for v in out if v["procedure"]))
    done = 0
    for s in sci:
        c = GERANTS_CACHE.get(s)
        if not (c and c.get("d", "") >= (TODAY - dt.timedelta(days=90)).isoformat()):
            if BUDGET["gerants"] <= 0 or time.time() > DEADLINE: continue
            t1 = time.time(); gerant(s); BUDGET["gerants"] -= time.time() - t1
        else:
            gerant(s)
        done += 1
    STATS.update(gerants_connus=done)
    for v in out:
        for o in v["proprietaires"]:
            if o["type"] == "SCI" and GERANTS.get(o["siren"]):
                o["gerant"] = GERANTS[o["siren"]]
                if o["gerant"].get("personne_physique"): o["type"] = "SCI familiale"
        p = v["proprietaires"][0] if v["proprietaires"] else None
        age = (TODAY.year - p["gerant"]["annee"]) if p and p.get("gerant") and p["gerant"].get("annee") else None
        ferm = v["dernier"]["fermeture"] or ""
        score = 1
        if p: score += 2 + (1 if p["lots_rdc"] else 0)
        if age and age >= 70: score += 3
        elif age and age >= 60: score += 1
        if ferm >= (TODAY - dt.timedelta(days=365)).isoformat(): score += 2
        elif ferm >= (TODAY - dt.timedelta(days=730)).isoformat(): score += 1
        if v["nb_fermetures"] > 1: score += 1
        if v["dvf"] and v["dvf"].get("surface"): score += 1
        v["age_gerant"] = age; v["score"] = score
    out.sort(key=lambda v: v["dernier"]["fermeture"] or "", reverse=True)
    out.sort(key=lambda v: v["score"], reverse=True)
    return out

def build_procedures(e, liq, dpe, days=180):
    since = (TODAY - dt.timedelta(days=days)).isoformat()
    recent = {s: v for s, v in liq.items() if (v["derniere"]["date"] or "") >= since}
    act = e[(e["etat"] == "A") & e["is_com"] & e["siren"].isin(recent.keys())]
    out = []
    for r in act.itertuples():
        a = recent[r.siren]["derniere"]
        lat, lon = lambert_to_wgs(r.x, r.y) if pd.notna(r.x) and pd.notna(r.y) else (None, None)
        out.append({"siret": sv(r.siret), "siren": sv(r.siren), "nom": sv(r.enseigne) or sv(r.denom_usuelle) or sv(a["nom"]),
                    "exploitant": sv(a["nom"]), "naf": sv(r.naf), "adresse": fmt_adresse(r._asdict()), "cp": sv(r.cp), "commune": sv(r.commune),
                    "procedure": sv(a["nature"]) or sv(a["famille"]), "famille": sv(a["famille"]), "date_jugement": sv(a["date_jugement"]),
                    "tribunal": sv(a["tribunal"]), "url": sv(a["url"]), "mandataire": recent[r.siren]["mandataire"], "lat": lat, "lon": lon,
                    "surface_local": surface_of(r.k1, r.k2, dpe)})
    out.sort(key=lambda o: o["date_jugement"] or "", reverse=True)
    STATS.update(procedures=len(out), procedures_surface=sum(1 for o in out if o["surface_local"]))
    return out

def step(name, fn, *a):
    try:
        r = fn(*a); save_report(); return r
    except Exception:
        REPORT.append(f"\n**Erreur dans l'étape {name} ({DEP})**\n```\n{traceback.format_exc()[-2500:]}\n```"); save_report(); return None

def write_dep(data):
    import gzip
    os.makedirs(OUT_DIR, exist_ok=True); p = f"{OUT_DIR}/{DEP}.json.gz"
    with gzip.open(p + ".part", "wt", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, separators=(",", ":"), default=str)
    os.replace(p + ".part", p)

def process_dep(liq):
    """Calcule un département et range son résultat dans cache/out. Renvoie False si une étape essentielle a échoué."""
    STATS.clear(); t = time.time()
    e = step("sirene", sirene)
    pm = step("locaux", locaux_pm)
    if e is None or pm is None: return False
    d = step("dvf", dvf) or ({}, {})
    dpe = step("dpe", dpe_mod.dpe_tertiaire, e, sys.modules[__name__]) or ({}, {})
    permis = step("permis", sitadel)
    procs = step("procedures", build_procedures, e, liq, dpe)
    vac = step("vacants", build_vacants, e, pm, d[0], d[1], liq, dpe)
    if vac is None or procs is None: return False
    vac = step("parcelles", add_parcelles, vac) or vac
    write_dep({"dep": DEP, "nom": DEPARTEMENTS[DEP], "genere": time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime()),
               "vacants": vac, "procedures": procs, "permis": permis or [], "stats": dict(STATS)})
    LIGNES.append(f"| {DEP} | {DEPARTEMENTS[DEP]} | {STATS.get('vacants', 0):,} | {STATS.get('vacants_surface_dpe', 0) + STATS.get('vacants_surface_vente', 0):,} "
                  f"| {STATS.get('vacants_proprietaire', 0):,} | {STATS.get('procedures', 0):,} | {STATS.get('permis', 0):,} | {STATS.get('dpe_adresses', 0):,} | {time.time()-t:.0f} s |")
    return True

LIGNES = []
if __name__ == "__main__":
    etat = load_cache("etat_departements.json")   # dép -> date du dernier calcul réussi
    rang = {d: i for i, d in enumerate(PRIORITE)}
    GERANTS_CACHE.update(load_cache("gerants.json.gz") or load_cache("gerants.json"))
    # Ce qui est déjà publié sur la carte compte comme calculé (le cache de GitHub peut se perdre d'un passage à l'autre).
    publies = {d["code"]: (d.get("genere") or "")[:10] for d in (site_store.index(os.environ.get("MOT_DE_PASSE", "")).get("departements") or [])}
    for d, g in publies.items(): etat[d] = max(etat.get(d, ""), g)
    ordre = sorted(DEPARTEMENTS, key=lambda d: (d != "13", etat.get(d, ""), rang.get(d, 999), d))
    manquants = [d for d in DEPARTEMENTS if not os.path.exists(f"{OUT_DIR}/{d}.json.gz") and d not in publies]
    log(f"Carte publiée : {len(publies)} départements ; cache conservé : {sum(1 for d in DEPARTEMENTS if os.path.exists(f'{OUT_DIR}/{d}.json.gz'))}")
    BUDGET.update(REGLAGES.get("budget_api_si_incomplet" if manquants else "budget_api") or {})
    log(f"{len(manquants)} départements jamais calculés ; budget d'API du passage : gérants {BUDGET['gerants']/60:.0f} min, cadastre {BUDGET['cadastre']/60:.0f} min")
    sirens = step("sirene_france", prepare_sirene)
    liq = (step("bodacc", bodacc_france, sirens) if sirens else None) or {}
    step("permis_france", prepare_sitadel)
    faits, rates = [], []
    if sirens:
        for d in ordre:
            if time.time() > DEADLINE: break
            DEP = d
            (faits if process_dep(liq) else rates).append(d)
            if faits and faits[-1] == d: etat[d] = TODAY.isoformat()
            if len(faits) % 5 == 0:
                save_cache("etat_departements.json", etat); save_cache("gerants.json.gz", GERANTS_CACHE)
                if PARCELLES is not None: save_cache("parcelles.json.gz", PARCELLES)
    save_cache("etat_departements.json", etat); save_cache("gerants.json.gz", GERANTS_CACHE)
    if PARCELLES is not None: save_cache("parcelles.json.gz", PARCELLES)
    couverts = sorted(d for d in DEPARTEMENTS if os.path.exists(f"{OUT_DIR}/{d}.json.gz") or d in publies)
    REPORT.append(f"## Ce passage : {len(faits)} départements calculés" + (f", {len(rates)} en échec ({', '.join(rates)})" if rates else "") +
                  f" ; {len(couverts)} sur {len(DEPARTEMENTS)} disponibles sur la carte")
    REPORT.append("| Dép. | Nom | Vacants | dont surface connue | dont propriétaire société | Commerces en procédure | Permis | Adresses avec DPE | Durée |\n|---|---|---|---|---|---|---|---|---|\n" + "\n".join(LIGNES))
    REPORT.append("Pas encore calculés : " + (", ".join(d for d in DEPARTEMENTS if d not in couverts) or "aucun"))
    log(f"Terminé en {time.time()-T0:.0f} s ; reste du budget d'API : gérants {BUDGET['gerants']/60:.0f} min, cadastre {BUDGET['cadastre']/60:.0f} min")
    save_report()
