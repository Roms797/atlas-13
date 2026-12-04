"""Assemble le site : copie site/ dans public/ et chiffre les données avec le mot de passe (secret MOT_DE_PASSE).

public/donnees.json   index chiffré : liste des départements disponibles + commerces en procédure de toute la France
public/d/<dép>.json   un fichier chiffré par département : vacants et permis
Une seule dérivation de clé par passage (même sel pour tous les fichiers, vecteur d'initialisation propre à chacun).
"""
import base64, glob, gzip, json, os, shutil, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import site_store
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

SRC, OUT, DATA = "site", "public", os.environ.get("ATLAS_DATA", "cache/out")
ITER = 310_000

pw = os.environ.get("MOT_DE_PASSE", "")
if len(pw) < 12:
    sys.exit("Le secret MOT_DE_PASSE est absent ou trop court (12 caractères minimum) : le site n'est pas publié.")

deps = []
for p in sorted(glob.glob(os.path.join(DATA, "*.json.gz"))):
    try:
        with gzip.open(p, "rt", encoding="utf-8") as f: deps.append(json.load(f))
    except Exception as ex:
        print(f"Fichier illisible ignoré : {p} ({type(ex).__name__})")
# Départements calculés lors de passages précédents : repris de la carte publiée.
anciens = site_store.departements(pw, exclure={d["dep"] for d in deps})
print(f"{len(deps)} départements calculés ou en cache, {len(anciens)} repris de la carte publiée")
deps += anciens
if not deps:
    sys.exit("Aucune donnée produite : le site précédent reste en ligne.")

salt = os.urandom(16)
key = AESGCM(PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=ITER).derive(pw.encode("utf-8")))
b = lambda x: base64.b64encode(x).decode()
def seal(obj, path):
    raw = gzip.compress(json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9)
    iv = os.urandom(12)
    with open(path, "w") as f: json.dump({"v": 2, "iter": ITER, "salt": b(salt), "iv": b(iv), "ct": b(key.encrypt(iv, raw, None))}, f)
    return os.path.getsize(path)

shutil.rmtree(OUT, ignore_errors=True); shutil.copytree(SRC, OUT); os.makedirs(os.path.join(OUT, "d"))
taille, liste, procedures = 0, [], []
for d in deps:
    taille += seal({"dep": d["dep"], "vacants": d.get("vacants") or [], "permis": d.get("permis") or []}, os.path.join(OUT, "d", f"{d['dep']}.json"))
    for o in d.get("procedures") or []: o["dep"] = d["dep"]; procedures.append(o)
    liste.append({"code": d["dep"], "nom": d.get("nom", d["dep"]), "genere": d.get("genere", ""),
                  "vacants": len(d.get("vacants") or []), "procedures": len(d.get("procedures") or []), "permis": len(d.get("permis") or [])})
taille += seal({"genere": time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime()), "departements": liste, "procedures": procedures},
               os.path.join(OUT, "donnees.json"))
open(os.path.join(OUT, "robots.txt"), "w").write("User-agent: *\nDisallow: /\n")
print(f"Site prêt : {len(liste)} départements, {sum(x['vacants'] for x in liste):,} vacants, {len(procedures):,} commerces en procédure, "
      f"{sum(x['permis'] for x in liste):,} permis ; {taille/1e6:.0f} Mo chiffrés")
