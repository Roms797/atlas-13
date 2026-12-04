# État du moteur – France métropolitaine

Exécuté le 2026-12-04 13:39 UTC

- 96 départements jamais calculés ; budget d'API du passage : gérants 6 min, cadastre 4 min

- SIRENE France découpé par département en 64 s ; 2,245,354 entreprises avec un commerce ouvert ou fermé depuis moins de 4 ans

- BODACC France : 844,721 annonces lues en 111 s, 216,281 retenues ; 95,382 entreprises à commerces avec une procédure ; période couverte : 2021-12-05 – 2026-12-05

- Permis créant du commerce depuis 2019, France : 127,517

- DPE : jeux trouvés dans le catalogue ADEME : j9ol0fwjqckyf49vr29nknbu (DPE Tertiaire (depuis juillet 2021)); dpe-tertiaire (DPE tertiaire (avant juillet 2021))

- DPE : réponse inattendue de https://data.ademe.fr/data-fair/api/v1/datasets/dpe-v2-tertiaire-2 (HTTP 404, text/html; charset=utf-8) : 'Dataset not found'

- DPE dpe01tertiaire : champs retenus {"dep": "code_departement_ban", "cp": "code_postal_ban", "num": "numero_voie_ban", "rue": "nom_rue_ban", "adr": "adresse_ban", "act": "secteur_activite", "date": "date_etablissement_dpe", "insee": ["code_insee_ban"]} ; surfaces ['surface_utile']

- DPE dpe-tertiaire : champs retenus {"dep": null, "cp": "code_postal", "num": "numero_rue", "rue": "nom_rue", "adr": "geo_adresse", "act": "secteur_activite", "date": "date_etablissement_dpe", "insee": ["code_insee_commune_actualise", "code_insee_commune"]} ; surfaces ['surface_utile', 'surface_commerciale_contractuelle', 'surface_thermique_lot', 'shon']


**Erreur dans l'étape locaux (67)**
```
Traceback (most recent call last):
  File "/home/runner/work/atlas-13/atlas-13/scripts/pipeline.py", line 590, in step
    r = fn(*a); save_report(); return r
        ^^^^^^
  File "/home/runner/work/atlas-13/atlas-13/scripts/pipeline.py", line 209, in locaux_pm
    pm["type"] = [owner_type(g, fa, fo, d) for g, fa, fo, d in zip(pm["GROUPE_PERSONNE"], pm["FORME_JURIDIQUE_ABREGEE"], pm["FORME_JURIDIQUE"], pm["DENOMINATION"])]
                  ^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/runner/work/atlas-13/atlas-13/scripts/pipeline.py", line 183, in owner_type
    g = (groupe or "")[:1]; f = (forme_abr or "").upper(); d = strip(denom)
        ~~~~~~~~~~~~~~^^^^
TypeError: 'float' object is not subscriptable

```

- 38 : géocodage des permis impossible (HTTPError)


**Erreur dans l'étape locaux (57)**
```
Traceback (most recent call last):
  File "/home/runner/work/atlas-13/atlas-13/scripts/pipeline.py", line 590, in step
    r = fn(*a); save_report(); return r
        ^^^^^^
  File "/home/runner/work/atlas-13/atlas-13/scripts/pipeline.py", line 209, in locaux_pm
    pm["type"] = [owner_type(g, fa, fo, d) for g, fa, fo, d in zip(pm["GROUPE_PERSONNE"], pm["FORME_JURIDIQUE_ABREGEE"], pm["FORME_JURIDIQUE"], pm["DENOMINATION"])]
                  ^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/runner/work/atlas-13/atlas-13/scripts/pipeline.py", line 183, in owner_type
    g = (groupe or "")[:1]; f = (forme_abr or "").upper(); d = strip(denom)
        ~~~~~~~~~~~~~~^^^^
TypeError: 'float' object is not subscriptable

```

## Ce passage : 43 départements calculés, 2 en échec (67, 57) ; 43 sur 96 disponibles sur la carte

| Dép. | Nom | Vacants | dont surface connue | dont propriétaire société | Commerces en procédure | Permis | Adresses avec DPE | Durée |
|---|---|---|---|---|---|---|---|---|
| 13 | Bouches-du-Rhône | 5,289 | 521 | 1,098 | 711 | 2,609 | 13,605 | 291 s |
| 84 | Vaucluse | 2,540 | 307 | 483 | 248 | 1,506 | 4,956 | 501 s |
| 83 | Var | 4,391 | 356 | 788 | 474 | 2,115 | 7,157 | 84 s |
| 04 | Alpes-de-Haute-Provence | 589 | 64 | 93 | 46 | 540 | 969 | 22 s |
| 30 | Gard | 2,817 | 215 | 483 | 213 | 1,398 | 4,557 | 57 s |
| 06 | Alpes-Maritimes | 2,180 | 158 | 491 | 476 | 1,194 | 8,313 | 88 s |
| 34 | Hérault | 4,194 | 280 | 831 | 517 | 2,356 | 7,158 | 120 s |
| 05 | Hautes-Alpes | 469 | 48 | 91 | 68 | 630 | 911 | 21 s |
| 26 | Drôme | 1,860 | 172 | 361 | 150 | 1,398 | 3,915 | 54 s |
| 69 | Rhône | 3,065 | 309 | 782 | 596 | 2,705 | 17,419 | 113 s |
| 75 | Paris | 754 | 131 | 249 | 1,629 | 3,689 | 36,711 | 190 s |
| 92 | Hauts-de-Seine | 1,449 | 165 | 539 | 382 | 1,299 | 10,172 | 95 s |
| 93 | Seine-Saint-Denis | 1,923 | 151 | 526 | 419 | 1,411 | 7,892 | 81 s |
| 94 | Val-de-Marne | 1,534 | 149 | 474 | 230 | 1,077 | 7,571 | 83 s |
| 91 | Essonne | 2,513 | 163 | 545 | 232 | 1,155 | 6,332 | 73 s |
| 78 | Yvelines | 2,716 | 192 | 625 | 334 | 1,341 | 7,496 | 85 s |
| 77 | Seine-et-Marne | 3,495 | 268 | 711 | 392 | 1,658 | 7,638 | 94 s |
| 95 | Val-d'Oise | 2,251 | 126 | 476 | 252 | 1,182 | 5,572 | 74 s |
| 31 | Haute-Garonne | 3,197 | 253 | 694 | 406 | 2,575 | 9,685 | 104 s |
| 33 | Gironde | 6,123 | 416 | 1,217 | 558 | 3,793 | 10,752 | 148 s |
| 44 | Loire-Atlantique | 3,825 | 354 | 832 | 471 | 3,526 | 10,634 | 159 s |
| 59 | Nord | 7,185 | 838 | 1,958 | 935 | 4,025 | 16,109 | 269 s |
| 35 | Ille-et-Vilaine | 2,582 | 261 | 627 | 329 | 2,533 | 7,079 | 92 s |
| 38 | Isère | 3,491 | 291 | 721 | 408 | 2,342 | 8,799 | 106 s |
| 74 | Haute-Savoie | 2,558 | 171 | 587 | 308 | 2,052 | 6,049 | 79 s |
| 73 | Savoie | 1,381 | 109 | 292 | 235 | 1,509 | 3,391 | 52 s |
| 54 | Meurthe-et-Moselle | 1,781 | 190 | 453 | 186 | 964 | 4,621 | 57 s |
| 76 | Seine-Maritime | 3,468 | 439 | 898 | 413 | 1,975 | 8,688 | 108 s |
| 45 | Loiret | 1,762 | 199 | 449 | 176 | 1,109 | 4,196 | 61 s |
| 37 | Indre-et-Loire | 1,834 | 187 | 461 | 226 | 1,187 | 4,388 | 58 s |
| 21 | Côte-d'Or | 1,199 | 122 | 320 | 180 | 1,103 | 3,574 | 46 s |
| 63 | Puy-de-Dôme | 1,743 | 195 | 378 | 263 | 1,402 | 4,957 | 60 s |
| 66 | Pyrénées-Orientales | 2,303 | 151 | 476 | 200 | 1,279 | 2,501 | 47 s |
| 64 | Pyrénées-Atlantiques | 2,301 | 143 | 440 | 243 | 1,655 | 4,012 | 59 s |
| 17 | Charente-Maritime | 2,834 | 263 | 594 | 278 | 1,970 | 4,961 | 73 s |
| 01 | Ain | 1,968 | 201 | 413 | 136 | 1,317 | 4,157 | 56 s |
| 02 | Aisne | 1,465 | 186 | 357 | 105 | 682 | 2,528 | 48 s |
| 03 | Allier | 968 | 158 | 221 | 133 | 683 | 2,664 | 34 s |
| 07 | Ardèche | 1,238 | 134 | 192 | 87 | 999 | 1,963 | 31 s |
| 08 | Ardennes | 887 | 100 | 211 | 44 | 428 | 1,643 | 28 s |
| 09 | Ariège | 590 | 53 | 105 | 60 | 460 | 826 | 20 s |
| 10 | Aube | 777 | 102 | 226 | 98 | 531 | 2,019 | 35 s |
| 11 | Aude | 1,532 | 120 | 313 | 122 | 904 | 2,151 | 43 s |

Pas encore calculés : 12, 14, 15, 16, 18, 19, 2A, 2B, 22, 23, 24, 25, 27, 28, 29, 32, 36, 39, 40, 41, 42, 43, 46, 47, 48, 49, 50, 51, 52, 53, 55, 56, 57, 58, 60, 61, 62, 65, 67, 68, 70, 71, 72, 79, 80, 81, 82, 85, 86, 87, 88, 89, 90

- Terminé en 4577 s ; reste du budget d'API : gérants -0 min, cadastre -0 min