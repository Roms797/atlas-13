# État du moteur – département 13

Exécuté le 2026-12-02 17:33 UTC

- Permis de commerce depuis 2019 : 2,609 ; non sortis : 1,030 ; placés sur la carte : 2,234

- BODACC sur 5 ans : 34,352 annonces, 14,376 entreprises, mandataire trouvé pour 11,110

- Établissements SIRENE dans le 13 : 1,613,066

- Établissements commerciaux (actifs + fermés) : 193,225 ; actifs : 71,856

- Locaux des personnes morales : 721,144 lots

- Ventes de locaux commerciaux (DVF, 5 ans) : 19,844


**Erreur dans l'étape dpe**
```
Traceback (most recent call last):
  File "/opt/hostedtoolcache/Python/3.12.16/x64/lib/python3.12/site-packages/requests/models.py", line 1116, in json
    return complexjson.loads(self.text, **kwargs)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/opt/hostedtoolcache/Python/3.12.16/x64/lib/python3.12/json/__init__.py", line 346, in loads
    return _default_decoder.decode(s)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/opt/hostedtoolcache/Python/3.12.16/x64/lib/python3.12/json/decoder.py", line 338, in decode
    obj, end = self.raw_decode(s, idx=_w(s, 0).end())
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/opt/hostedtoolcache/Python/3.12.16/x64/lib/python3.12/json/decoder.py", line 356, in raw_decode
    raise JSONDecodeError("Expecting value", s, err.value) from None
json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)

During handling of the above exception, another exception occurred:

Traceback (most recent call last):
  File "/home/runner/work/atlas-13/atlas-13/scripts/pipeline.py", line 513, in step
    r = fn(*a); save_report(); return r
        ^^^^^^
  File "/home/runner/work/atlas-13/atlas-13/scripts/pipeline.py", line 203, in dpe_tertiaire
    sch = S.get(DPE_API + "/schema", timeout=60).json()
          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/opt/hostedtoolcache/Python/3.12.16/x64/lib/python3.12/site-packages/requests/models.py", line 1120, in json
    raise RequestsJSONDecodeError(e.msg, e.doc, e.pos)
requests.exceptions.JSONDecodeError: Expecting value: line 1 column 1 (char 0)

```

- Commerces encore ouverts dont l'exploitant est en procédure (6 mois) : 622

- Vacants probables : 5,291 ; propriétaire société identifié : 1,098 ; SCI : 798 ; ancien occupant en procédure : 339

- Gérants de SCI : 798 sur 798 traités (26 interrogés cette fois-ci, les autres déjà connus)

- Parcelles des vacants : {"proprietaire": 1095, "dvf": 66, "cadastre": 2594, "aucune": 1536} ; 0 appels à l'API cadastre

- Terminé en 555 s