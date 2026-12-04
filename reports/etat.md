# État du moteur – France métropolitaine

Exécuté le 2026-12-04 11:27 UTC

- SIRENE France découpé par département en 58 s ; 2,245,354 entreprises avec un commerce ouvert ou fermé depuis moins de 4 ans

- BODACC France : 844,721 annonces lues en 107 s, 216,281 retenues ; 95,382 entreprises à commerces avec une procédure ; période couverte : 2021-12-05 – 2026-12-05

- Permis créant du commerce depuis 2019, France : 127,517

- DPE : jeux trouvés dans le catalogue ADEME : j9ol0fwjqckyf49vr29nknbu (DPE Tertiaire (depuis juillet 2021)); dpe-tertiaire (DPE tertiaire (avant juillet 2021))

- DPE : réponse inattendue de https://data.ademe.fr/data-fair/api/v1/datasets/dpe-v2-tertiaire-2 (HTTP 404, text/html; charset=utf-8) : 'Dataset not found'

- DPE dpe01tertiaire : champs retenus {"dep": "code_departement_ban", "cp": "code_postal_ban", "num": "numero_voie_ban", "rue": "nom_rue_ban", "adr": "adresse_ban", "act": "secteur_activite", "date": "date_etablissement_dpe", "insee": ["code_insee_ban"]} ; surfaces ['surface_utile']

- DPE dpe-tertiaire : champs retenus {"dep": null, "cp": "code_postal", "num": "numero_rue", "rue": "nom_rue", "adr": "geo_adresse", "act": "secteur_activite", "date": "date_etablissement_dpe", "insee": ["code_insee_commune_actualise", "code_insee_commune"]} ; surfaces ['surface_utile', 'surface_commerciale_contractuelle', 'surface_thermique_lot', 'shon']

## Ce passage : 13 départements calculés ; 13 sur 96 disponibles sur la carte

| Dép. | Nom | Vacants | dont surface connue | dont propriétaire société | Commerces en procédure | Permis | Adresses avec DPE | Durée |
|---|---|---|---|---|---|---|---|---|
| 13 | Bouches-du-Rhône | 5,289 | 521 | 1,098 | 711 | 2,609 | 13,605 | 239 s |
| 84 | Vaucluse | 2,540 | 307 | 483 | 248 | 1,506 | 4,956 | 797 s |
| 83 | Var | 4,391 | 356 | 788 | 474 | 2,115 | 7,157 | 989 s |
| 04 | Alpes-de-Haute-Provence | 589 | 64 | 93 | 46 | 540 | 969 | 58 s |
| 30 | Gard | 2,817 | 215 | 483 | 213 | 1,398 | 4,557 | 204 s |
| 06 | Alpes-Maritimes | 2,180 | 158 | 491 | 476 | 1,194 | 8,313 | 245 s |
| 34 | Hérault | 4,194 | 280 | 831 | 517 | 2,356 | 7,158 | 354 s |
| 05 | Hautes-Alpes | 469 | 48 | 91 | 68 | 630 | 911 | 50 s |
| 26 | Drôme | 1,860 | 172 | 361 | 150 | 1,398 | 3,915 | 157 s |
| 69 | Rhône | 3,065 | 309 | 782 | 596 | 2,705 | 17,419 | 343 s |
| 75 | Paris | 754 | 131 | 249 | 1,629 | 3,689 | 36,711 | 303 s |
| 92 | Hauts-de-Seine | 1,449 | 165 | 539 | 382 | 1,299 | 10,172 | 209 s |
| 93 | Seine-Saint-Denis | 1,923 | 151 | 526 | 419 | 1,411 | 7,892 | 131 s |

Pas encore calculés : 01, 02, 03, 07, 08, 09, 10, 11, 12, 14, 15, 16, 17, 18, 19, 2A, 2B, 21, 22, 23, 24, 25, 27, 28, 29, 31, 32, 33, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 70, 71, 72, 73, 74, 76, 77, 78, 79, 80, 81, 82, 85, 86, 87, 88, 89, 90, 91, 94, 95

- Terminé en 4573 s ; reste du budget d'API : gérants 3 min, cadastre -0 min