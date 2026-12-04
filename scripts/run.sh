#!/usr/bin/env bash
# Lancé par GitHub Actions : calcule les données (France, par département), chiffre le site, publie l'état (comptages seulement).
# Chaque lundi matin, et à chaque modification de scripts/ ou site/.
set -uo pipefail
mkdir -p reports cache
echo "Démarrage : $(date -u +%FT%TZ)" > reports/derniere-execution.txt
pip install --quiet pandas requests duckdb pyproj pyarrow cryptography
# Le job GitHub est coupé à 100 min : le moteur s'arrête de lui-même vers 76 min (ATLAS_BUDGET_MIN), 88 min au plus.
ATLAS_BUDGET_MIN=${ATLAS_BUDGET_MIN:-76} timeout 88m python scripts/pipeline.py
echo "Code de sortie du moteur : $?" >> reports/derniere-execution.txt
python scripts/build_site.py
BUILD=$?
echo "Code de sortie du site : $BUILD" >> reports/derniere-execution.txt
echo "Fin : $(date -u +%FT%TZ)" >> reports/derniere-execution.txt

git config user.name "atlas-bot"
git config user.email "atlas-bot@users.noreply.github.com"
git add reports
git commit -m "État du moteur" || echo "rien à publier"
git pull --rebase || true
git push || echo "échec de la publication de l'état"
exit $BUILD
