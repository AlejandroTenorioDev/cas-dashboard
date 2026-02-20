#!/bin/bash
# Script para preparar y desplegar en Streamlit Community Cloud
# Uso: ./scripts/deploy_streamlit.sh

set -e
cd "$(dirname "$0")/.."
echo "=== Preparando despliegue Streamlit Cloud ==="

# Verificar archivos necesarios
for f in dashboard.py data_processor.py requirements.txt; do
  [ -f "$f" ] || { echo "❌ Falta: $f"; exit 1; }
done
echo "✓ Archivos core OK"

# Verificar CSV base (opcional)
if [ -f "cas_prod.cas_conversations_interactions.csv" ]; then
  SIZE=$(du -m "cas_prod.cas_conversations_interactions.csv" | cut -f1)
  if [ "$SIZE" -gt 95 ]; then
    echo "⚠️  CSV base: ${SIZE}MB (GitHub limita a 100MB)"
    echo "   Considera crear muestra: head -20001 cas_prod...csv > cas_sample.csv"
  else
    echo "✓ CSV base: ${SIZE}MB (OK para GitHub)"
  fi
else
  echo "⚠️  No hay CSV base. En la nube usarás 'Solo archivos subidos'"
fi

# Git
if ! git rev-parse --git-dir > /dev/null 2>&1; then
  echo ""
  echo "Inicializando repo git..."
  git init
  git add dashboard.py data_processor.py requirements.txt README.md docs/ scripts/ .gitignore
  [ -f Dockerfile ] && git add Dockerfile
  [ -f "cas_prod.cas_conversations_interactions.csv" ] && git add cas_prod.cas_conversations_interactions.csv
  [ -f cas_sample.csv ] && git add cas_sample.csv
  git add -f .streamlit 2>/dev/null || true
  git commit -m "Dashboard CAS - listo para Streamlit Cloud"
  echo ""
  echo "✅ Repo inicializado. Siguiente:"
  echo "   1. Crea repo en GitHub: https://github.com/new"
  echo "   2. git remote add origin https://github.com/TU_USUARIO/TU_REPO.git"
  echo "   3. git push -u origin main"
  echo "   4. Ve a https://share.streamlit.io → New app → conecta el repo"
else
  echo "✓ Git repo existe"
  git status --short
fi

echo ""
echo "=== Siguiente paso: https://share.streamlit.io ==="
