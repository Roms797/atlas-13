"""Atlas 13 – moteur de croisement des fichiers publics pour un département.

Écrit dans /tmp/atlas-out : vacants.json, procedures.json, permis.json (jamais publiés en clair).
Rapport public reports/etat.md : uniquement des comptages, aucune donnée nominative.
"""
import datetime as dt, io, json, os, re, time, traceback, unicodedata, zipfile
import duckdb, pandas as pd, requests

DEP = os.environ.get("DEPARTEMENT", "13")
OUT = "/tmp/atlas-out"
TODAY = dt.date.today()
S = requests.Session(); S.headers["User-Agent"] = "atlas-13/1.0"
CON = duckdb.connect()
REPORT = [f"# État du moteur – département {DEP}", f"Exécuté le {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())}"]
T0 = time.time()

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

def sirene():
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
    sel = ", ".join(f'CAST("{k}" AS VARCHAR) AS {v}' for k, v in want.items() if k in cols)
    df = CON.execute(f"SELECT {sel} FROM read_parquet('/tmp/etab.parquet') WHERE CAST(codeCommuneEtablissement AS VARCHAR) LIKE '{DEP}%'").df()
    log(f"Établissements SIRENE dans le {DEP} : {len(df):,}")
    CON.register("e13", df[["siren"]].drop_duplicates())
    ucols = {r[0] for r in CON.execute("DESCRIBE SELECT * FROM read_parquet('/tmp/ul.parquet')").fetchall()}
    uwant = [c for c in ("denominationUniteLegale",) if c in ucols]
    usel = ", ".join(f'CAST(u."{c}" AS VARCHAR) AS {c}' for c in uwant)
    ul = CON.execute(f"SELECT CAST(u.siren AS VARCHAR) AS siren, {usel} FROM read_parquet('/tmp/ul.parquet') u JOIN e13 ON CAST(u.siren AS VARCHAR) = e13.siren").df()
    df = df.merge(ul, on="siren", how="left")
    for c in ("x", "y"):
        if c in df: df[c] = pd.to_numeric(df[c], errors="coerce")
    df["is_com"] = df["naf"].fillna("").str.match(COMMERCE)
    df["is_occ"] = (df["etat"] == "A") & ~df["naf"].fillna("").str.match(NON_OCCUPANT)
    kk = [keys(i, n, v) for i, n, v in zip(df["insee"], df["num"], df["voie"])]
    df["k1"] = [a for a, b in kk]; df["k2"] = [b for a, b in kk]
    log(f"Établissements commerciaux (actifs + fermés) : {int(df['is_com'].sum()):,} ; actifs : {int((df['is_com'] & (df['etat']=='A')).sum()):,}")
    return df

# ---------------------------------------------------------------- 2. Locaux des personnes morales
def owner_type(groupe, forme_abr, forme, denom):
    g = (groupe or "")[:1]; f = (forme_abr or "").upper(); d = strip(denom)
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
    name = [n for n in z.namelist() if re.search(rf"_{DEP}0\.csv$", n)][0]
    with z.open(name) as f:
        pm = pd.read_csv(f, sep=";", dtype=str, encoding="utf-8", on_bad_lines="skip")
    pm.columns = [strip(c).replace(" ", "_") for c in pm.columns]
    log(f"Locaux des personnes morales : {len(pm):,} lots")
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
        try:
            download(f"https://files.data.gouv.fr/geo-dvf/latest/csv/{y}/departements/{DEP}.csv.gz", f"/tmp/dvf{y}.csv.gz")
            frames.append(pd.read_csv(f"/tmp/dvf{y}.csv.gz", dtype=str, low_memory=False))
        except Exception:
            pass
    d = pd.concat(frames)
    d = d[d["type_local"].fillna("").str.startswith("Local")]
    d["surface"] = pd.to_numeric(d["surface_reelle_bati"], errors="coerce")
    d["prix"] = pd.to_numeric(d["valeur_fonciere"], errors="coerce")
    kk = [keys(i, n, v) for i, n, v in zip(d["code_commune"], d["adresse_numero"], d["adresse_nom_voie"])]
    d["k1"] = [a for a, b in kk]; d["k2"] = [b for a, b in kk]
    d = d.sort_values("date_mutation")
    log(f"Ventes de locaux commerciaux (DVF, {len(frames)} ans) : {len(d):,}")
    rec = lambda r: {"date": r["date_mutation"], "prix": None if pd.isna(r["prix"]) else float(r["prix"]),
                     "surface": None if pd.isna(r["surface"]) else float(r["surface"]), "parcelle": sv(r["id_parcelle"])}
    by1 = {k: rec(r) for k, r in d.dropna(subset=["k1"]).groupby("k1").tail(1).set_index("k1").iterrows()}
    by2 = {k: rec(r) for k, r in d.dropna(subset=["k2"]).groupby("k2").tail(1).set_index("k2").iterrows()}
    return by1, by2

# ---------------------------------------------------------------- 3 bis. Surface des locaux : DPE tertiaires (ADEME)
DPE_API = "https://data.ademe.fr/data-fair/api/v1/datasets/dpe-v2-tertiaire-2"

def dpe_tertiaire(e):
    """Surface utile des locaux tertiaires ayant fait l'objet d'un DPE depuis juillet 2021, indexée par adresse."""
    sch = S.get(DPE_API + "/schema", timeout=60).json()
    fields = [f["key"] for f in (sch if isinstance(sch, list) else sch.get("fields", []))]
    log("Champs du DPE tertiaire : " + ", ".join(fields))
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
    log("Champs retenus : " + json.dumps(k))
    if not k["surf"] or not (k["adr"] or k["rue"]): raise RuntimeError("champs adresse ou surface introuvables")
    sel = ",".join(v for v in k.values() if v)
    qs = f'{k["dep"]}:"{DEP}"' if k["dep"] else f'{k["cp"]}:{DEP}*'
    url, params, rows = DPE_API + "/lines", {"qs": qs, "size": 10000, "select": sel}, []
    while url and len(rows) < 400_000:
        r = S.get(url, params=params, timeout=300); r.raise_for_status(); j = r.json()
        rows += j.get("results") or []
        url, params = j.get("next"), None
    log(f"DPE tertiaires dans le {DEP} : {len(rows):,}")
    cp_insee = e.dropna(subset=["cp", "insee"]).groupby("cp")["insee"].agg(lambda s: s.mode().iat[0]).to_dict()
    by1, by2 = {}, {}
    for row in rows:
        try: m2 = float(str(row.get(k["surf"]) or "").replace(",", "."))
        except ValueError: continue
        if not (5 <= m2 <= 50000): continue
        num, rue = sv(str(row.get(k["num"]) or "")) if k["num"] else "", sv(row.get(k["rue"])) if k["rue"] else ""
        if not (num and rue):
            m = re.match(r"\s*(\d+)\s*(?:bis|ter|b|t)?\s+(.+?)(?:\s+\d{5}\s+.*)?$", sv(row.get(k["adr"])), re.I)
            if not m: continue
            num, rue = m.group(1), m.group(2)
        insee = sv(str(row.get(k["insee"]) or "")) if k["insee"] else ""
        insee = insee or cp_insee.get(sv(str(row.get(k["cp"]) or "")), "")
        k1, k2 = keys(insee, num, rue)
        if not k1: continue
        rec = {"m2": round(m2), "date": sv(str(row.get(k["date"]) or ""))[:10], "activite": sv(str(row.get(k["act"]) or "")) if k["act"] else ""}
        by1.setdefault(k1, []).append(rec); by2.setdefault(k2, []).append(rec)
    log(f"Adresses du {DEP} avec au moins une surface de local connue par DPE : {len(by1):,}")
    return by1, by2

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
def load_cache(name):
    p = os.path.join(CACHE_DIR, name)
    try: return json.load(open(p))
    except Exception: return {}
def save_cache(name, data):
    os.makedirs(CACHE_DIR, exist_ok=True); json.dump(data, open(os.path.join(CACHE_DIR, name), "w"), separators=(",", ":"))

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
    return {"siren": re.sub(r"\D", "", reg[0]) if reg else "", "date": a.get("dateparution"), "famille": j.get("famille"),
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

def bodacc_all(years=5):
    since = (TODAY - dt.timedelta(days=365 * years)).isoformat()
    r = S.get(BODACC + "/exports/json", params={
        "where": f'numerodepartement="{DEP}" and familleavis="collective" and dateparution >= date\'{since}\'',
        "select": "registre,dateparution,jugement,url_complete,tribunal,commercant"}, timeout=600)
    r.raise_for_status()
    rows = sorted((parse_annonce(a) for a in r.json()), key=lambda a: a["date"] or "")
    by = {}
    for a in rows:
        if not a["siren"]: continue
        cur = by.setdefault(a["siren"], {"liquidation": False, "derniere": None, "mandataire": "", "annonce_mandataire": None})
        if re.search(r"liquidation", f"{a['nature'] or ''} {a['famille'] or ''}", re.I): cur["liquidation"] = True
        cur["derniere"] = a
        m = extract_mandataire(a["complement"])
        if m: cur["mandataire"] = m; cur["annonce_mandataire"] = a["url"]
    log(f"BODACC sur {years} ans : {len(rows):,} annonces, {len(by):,} entreprises, mandataire trouvé pour {sum(1 for v in by.values() if v['mandataire']):,}")
    return by

# ---------------------------------------------------------------- 6. Sitadel + géocodage BAN
def geocode_ban(df, cols):
    """Géocode un tableau via l'API adresse (envoi CSV). Renvoie latitude, longitude, score."""
    buf = io.StringIO(); df[cols].to_csv(buf, index=False)
    r = S.post("https://api-adresse.data.gouv.fr/search/csv/", files={"data": ("a.csv", buf.getvalue().encode("utf-8"))},
               data=[("columns", "adresse"), ("citycode", "insee"), ("postcode", "cp")], timeout=600)
    r.raise_for_status()
    g = pd.read_csv(io.StringIO(r.content.decode("utf-8")), dtype=str)
    return pd.to_numeric(g.get("latitude"), errors="coerce"), pd.to_numeric(g.get("longitude"), errors="coerce"), pd.to_numeric(g.get("result_score"), errors="coerce")

def sitadel():
    url = "https://data.statistiques.developpement-durable.gouv.fr/dido/api/v1/datafiles/f8f0700f-806c-40a7-83b1-f21cf507e7c4/csv"
    download(url, "/tmp/sitadel.csv")
    s = CON.execute(f"""SELECT * FROM read_csv('/tmp/sitadel.csv', delim=';', header=true, all_varchar=true, quote='"', ignore_errors=true)
                        WHERE DEP_CODE = '{DEP}'""").df()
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
        log(f"Géocodage des permis impossible ({type(e).__name__})"); s["lat"] = s["lon"] = s["gscore"] = None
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
    log(f"Permis de commerce depuis 2019 : {len(out):,} ; non sortis : {sum(o['non_sorti'] for o in out):,} ; placés sur la carte : {sum(1 for o in out if o['lat']):,}")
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

def add_parcelles(vac, budget_s=20 * 60):
    cache = load_cache("parcelles.json")
    t, calls, src = time.time(), 0, {"proprietaire": 0, "dvf": 0, "cadastre": 0, "aucune": 0}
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
            elif time.time() - t < budget_s:
                res = cadastre_point(v["lat"], v["lon"]); calls += 1; time.sleep(0.12)
                if res is not None: cache[ck] = res
                pc = res or None
        v["parcelle"] = pc
        src[pc["source"] if pc else "aucune"] += 1
        for o in v["proprietaires"]: o.pop("parcelle", None)
    save_cache("parcelles.json", cache)
    log(f"Parcelles des vacants : {json.dumps(src)} ; {calls:,} appels à l'API cadastre")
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
    sci = sorted({o["siren"] for v in out for o in v["proprietaires"][:2] if o["type"] == "SCI" and o.get("siren")})
    log(f"Vacants probables : {len(out):,} ; propriétaire société identifié : {sum(1 for v in out if v['proprietaires']):,} ; SCI : {len(sci):,} ; ancien occupant en procédure : {sum(1 for v in out if v['procedure']):,}")
    GERANTS_CACHE.update(load_cache("gerants.json"))
    t, done = time.time(), 0
    for s in sci[:4000]:
        gerant(s); done += 1
        if time.time() - t > 15 * 60: break
    save_cache("gerants.json", GERANTS_CACHE)
    log(f"Gérants de SCI : {done:,} sur {len(sci):,} traités ({getattr(gerant, 'api_calls', 0):,} interrogés cette fois-ci, les autres déjà connus)")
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
    log(f"Commerces encore ouverts dont l'exploitant est en procédure (6 mois) : {len(out):,}")
    return out

def write(name, data):
    os.makedirs(OUT, exist_ok=True)
    with open(f"{OUT}/{name}", "w") as f: json.dump(data, f, ensure_ascii=False, separators=(",", ":"), default=str)

def step(name, fn, *a):
    try:
        r = fn(*a); save_report(); return r
    except Exception:
        REPORT.append(f"\n**Erreur dans l'étape {name}**\n```\n{traceback.format_exc()[-2500:]}\n```"); save_report(); return None

if __name__ == "__main__":
    permis = step("permis", sitadel)
    if permis is not None: write("permis.json", permis)
    liq = step("bodacc", bodacc_all) or {}
    e = step("sirene", sirene)
    pm = step("locaux", locaux_pm)
    d = step("dvf", dvf) or ({}, {})
    dpe = (step("dpe", dpe_tertiaire, e) if e is not None else None) or ({}, {})
    if e is not None:
        procs = step("procedures", build_procedures, e, liq, dpe)
        if procs is not None: write("procedures.json", procs)
    if e is not None and pm is not None:
        vac = step("vacants", build_vacants, e, pm, d[0], d[1], liq, dpe)
        if vac is not None:
            vac = step("parcelles", add_parcelles, vac) or vac
            write("vacants.json", vac)
    log(f"Terminé en {time.time()-T0:.0f} s")
    save_report()
