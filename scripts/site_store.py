"""Relit les données déjà publiées sur la carte (fichiers chiffrés), pour ne pas tout recalculer à chaque passage.

Le site publié sert de mémoire : un département calculé lors d'un passage précédent reste disponible même si le cache
de GitHub ne s'est pas conservé. Le déchiffrement utilise le même mot de passe (secret MOT_DE_PASSE).
"""
import base64, gzip, json, os
import requests
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

def site_url():
    repo = os.environ.get("GITHUB_REPOSITORY", "Roms797/atlas-13")
    owner, name = repo.split("/", 1)
    return os.environ.get("ATLAS_SITE_URL", f"https://{owner.lower()}.github.io/{name}/")

_KEYS = {}
def _open(obj, pw):
    k = (obj["salt"], int(obj["iter"]), pw)
    if k not in _KEYS:
        _KEYS[k] = AESGCM(PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=base64.b64decode(obj["salt"]),
                                     iterations=int(obj["iter"])).derive(pw.encode("utf-8")))
    raw = _KEYS[k].decrypt(base64.b64decode(obj["iv"]), base64.b64decode(obj["ct"]), None)
    return json.loads(gzip.decompress(raw).decode("utf-8"))

def _get(path, pw):
    r = requests.get(site_url() + path, timeout=120, headers={"Cache-Control": "no-cache"})
    r.raise_for_status()
    return _open(r.json(), pw)

def index(pw):
    """Index publié : {'departements': [...], 'procedures': [...]} ou {} si indisponible."""
    if len(pw or "") < 12: return {}
    try:
        idx = _get("donnees.json", pw)
        return idx if isinstance(idx, dict) and idx.get("departements") else {}
    except Exception:
        return {}

def departements(pw, exclure=()):
    """Départements publiés (hors `exclure`), au format de cache/out : dep, nom, genere, vacants, procedures, permis."""
    idx = index(pw)
    out = []
    for d in idx.get("departements") or []:
        code = d.get("code")
        if not code or code in exclure: continue
        try:
            data = _get(f"d/{code}.json", pw)
        except Exception as ex:
            print(f"Département publié {code} illisible ({type(ex).__name__}) : ignoré")
            continue
        out.append({"dep": code, "nom": d.get("nom", code), "genere": d.get("genere", ""),
                    "vacants": data.get("vacants") or [], "permis": data.get("permis") or [],
                    "procedures": [o for o in idx.get("procedures") or [] if o.get("dep") == code]})
    return out
