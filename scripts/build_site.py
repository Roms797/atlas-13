"""Assemble le site : copie site/ dans public/ et chiffre les données avec le mot de passe (secret MOT_DE_PASSE)."""
import base64, gzip, json, os, shutil, sys, time
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

SRC, OUT, DATA = "site", "public", os.environ.get("ATLAS_DATA", "/tmp/atlas-out")
ITER = 310_000

pw = os.environ.get("MOT_DE_PASSE", "")
if len(pw) < 12:
    sys.exit("Le secret MOT_DE_PASSE est absent ou trop court (12 caractères minimum) : le site n'est pas publié.")

def load(name):
    try: return json.load(open(os.path.join(DATA, name)))
    except Exception: return []

bundle = {"genere": time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime()),
          "vacants": load("vacants.json"), "procedures": load("procedures.json"), "permis": load("permis.json")}
if not any(bundle[k] for k in ("vacants", "procedures", "permis")):
    sys.exit("Aucune donnée produite : le site précédent reste en ligne.")

raw = gzip.compress(json.dumps(bundle, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9)
salt, iv = os.urandom(16), os.urandom(12)
key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=ITER).derive(pw.encode("utf-8"))
ct = AESGCM(key).encrypt(iv, raw, None)

shutil.rmtree(OUT, ignore_errors=True); shutil.copytree(SRC, OUT)
b = lambda x: base64.b64encode(x).decode()
json.dump({"v": 1, "iter": ITER, "salt": b(salt), "iv": b(iv), "ct": b(ct)}, open(os.path.join(OUT, "donnees.json"), "w"))
open(os.path.join(OUT, "robots.txt"), "w").write("User-agent: *\nDisallow: /\n")
print(f"Site prêt : {len(bundle['vacants'])} vacants, {len(bundle['procedures'])} procédures, {len(bundle['permis'])} permis, "
      f"{os.path.getsize(os.path.join(OUT, 'donnees.json'))/1e6:.1f} Mo chiffrés")
