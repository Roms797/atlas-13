# Atlas 13

Carte des locaux commerciaux du département 13, construite chaque semaine à partir de fichiers publics (SIRENE, BODACC, fichiers des locaux des personnes morales, DVF, Sitadel, cadastre).

Les données publiées sur le site sont chiffrées (AES-256, clé dérivée du mot de passe stocké dans le secret `MOT_DE_PASSE`). Aucune donnée n'est conservée en clair dans ce dépôt.

- `scripts/pipeline.py` : télécharge et croise les fichiers publics
- `scripts/build_site.py` : chiffre les données et assemble le site
- `site/index.html` : la carte
- `reports/etat.md` : comptages du dernier passage
