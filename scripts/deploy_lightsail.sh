#!/bin/bash
# Script de despliegue para AWS (Lightsail o EC2 con Ubuntu)
# Uso: ./deploy_lightsail.sh <IP_PUBLICA> <RUTA_KEY_PEM>
# Ejemplo: ./deploy_lightsail.sh 3.123.45.67 ~/.ssh/mi-key.pem

set -e

LIGHTSAIL_IP="${1:?Falta IP de Lightsail}"
KEY_PATH="${2:?Falta ruta del archivo .pem}"
REMOTE_USER="ubuntu"
REMOTE_DIR="/home/ubuntu/dashboard-cas"
LOCAL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "=== Desplegando Dashboard CAS a Lightsail ==="
echo "IP: $LIGHTSAIL_IP"
echo "Key: $KEY_PATH"
echo "Origen: $LOCAL_DIR"
echo ""

# Opciones SSH para primera conexión (aceptar host key)
SSH_OPTS="-o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=/dev/null"

# 1. Crear directorio remoto
ssh -i "$KEY_PATH" $SSH_OPTS "$REMOTE_USER@$LIGHTSAIL_IP" "mkdir -p $REMOTE_DIR"

# 2. Copiar archivos (excluir __pycache__, .venv, etc.)
echo "Copiando archivos..."
rsync -avz --progress \
  -e "ssh -i \"$KEY_PATH\" $SSH_OPTS" \
  --exclude '__pycache__' \
  --exclude '*.pyc' \
  --exclude 'venv' \
  --exclude '.git' \
  --exclude '*.csv' \
  "$LOCAL_DIR/" "$REMOTE_USER@$LIGHTSAIL_IP:$REMOTE_DIR/"

# 3. Copiar CSV base si existe
if [ -f "$LOCAL_DIR/cas_prod.cas_conversations_interactions.csv" ]; then
  echo "Copiando CSV base..."
  scp -i "$KEY_PATH" $SSH_OPTS \
    "$LOCAL_DIR/cas_prod.cas_conversations_interactions.csv" \
    "$REMOTE_USER@$LIGHTSAIL_IP:$REMOTE_DIR/"
fi

# 4. Configurar y ejecutar en remoto
ssh -i "$KEY_PATH" $SSH_OPTS "$REMOTE_USER@$LIGHTSAIL_IP" << 'ENDSSH'
cd ~/dashboard-cas

# Instalar dependencias del sistema para Python (venv, pip)
sudo apt-get update -qq && sudo apt-get install -y python3-venv python3-pip 2>/dev/null || \
  sudo apt-get install -y python3.12-venv python3-pip 2>/dev/null || true

# Crear o recrear venv
rm -rf venv 2>/dev/null
python3 -m venv venv
source venv/bin/activate
pip install -q -r requirements.txt
mkdir -p knowledge_base

# Instalar servicio systemd (requiere sudo)
echo "Configurando servicio systemd..."
sudo tee /etc/systemd/system/dashboard-cas.service > /dev/null << 'EOF'
[Unit]
Description=Dashboard CAS Streamlit
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/dashboard-cas
ExecStart=/home/ubuntu/dashboard-cas/venv/bin/streamlit run dashboard.py --server.port 8501 --server.address 0.0.0.0
Restart=always
RestartSec=10
Environment="PATH=/home/ubuntu/dashboard-cas/venv/bin"

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable dashboard-cas
sudo systemctl restart dashboard-cas

echo ""
echo "Estado del servicio:"
sudo systemctl status dashboard-cas --no-pager
ENDSSH

echo ""
echo "=== Despliegue completado ==="
echo "Accede al dashboard en: http://$LIGHTSAIL_IP:8501"
echo ""
echo "Recuerda abrir el puerto 8501 en Lightsail Networking."
