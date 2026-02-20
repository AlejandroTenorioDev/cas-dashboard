# Despliegue gratuito del Dashboard CAS

## Opción 1: Streamlit Community Cloud

**Gratis, sin tarjeta de crédito.**

### Paso 1: Preparar el proyecto

```bash
cd "/Users/macairdropi/Codes/data cas"
chmod +x scripts/deploy_streamlit.sh
./scripts/deploy_streamlit.sh
```

### Paso 2: Crear repo en GitHub

1. Ve a [github.com/new](https://github.com/new)
2. Nombre: `cas-dashboard` (o el que prefieras)
3. **Create repository** (sin README, sin .gitignore)

### Paso 3: Subir el código

```bash
cd "/Users/macairdropi/Codes/data cas"

# Si es la primera vez
git init
git add dashboard.py data_processor.py requirements.txt README.md docs/ scripts/ .gitignore .streamlit/
[ -f cas_prod.cas_conversations_interactions.csv ] && git add cas_prod.cas_conversations_interactions.csv
git commit -m "Dashboard CAS"
git branch -M main
git remote add origin https://github.com/TU_USUARIO/cas-dashboard.git
git push -u origin main
```

**Nota:** El CSV base (~90MB) cabe en GitHub (límite 100MB). Si prefieres repo más ligero, excluye el CSV y usa "Solo archivos subidos" en el dashboard.

### Paso 4: Desplegar en Streamlit

1. Ve a [share.streamlit.io](https://share.streamlit.io)
2. Inicia sesión con **GitHub**
3. Clic en **"New app"**
4. **Repository:** `TU_USUARIO/cas-dashboard`
5. **Branch:** `main`
6. **Main file path:** `dashboard.py`
7. **App URL:** ej. `cas-dropi` → queda `cas-dropi.streamlit.app`
8. **Deploy**

### Paso 5: Listo

Tu dashboard estará en: `https://cas-dropi.streamlit.app` (o el nombre que elijas)

---

## Opción 2: Hugging Face Spaces

**También gratis. Buena alternativa.**

### Pasos

1. Crea cuenta en [huggingface.co](https://huggingface.co)
2. **Create new Space**
3. **SDK:** Gradio o elige "Streamlit" si está disponible
4. Para Streamlit: crea un `app.py` (copia el contenido de `dashboard.py`) o sube los archivos
5. Crea `requirements.txt` con las dependencias
6. El Space se despliega automáticamente

**URL final:** `https://huggingface.co/spaces/TU_USUARIO/cas-dashboard`

---

## Opción 3: Render (free tier)

1. [render.com](https://render.com) → Sign up
2. **New** → **Web Service**
3. Conecta tu repo de GitHub
4. **Build command:** `pip install -r requirements.txt`
5. **Start command:** `streamlit run dashboard.py --server.port $PORT --server.address 0.0.0.0`
6. **Plan:** Free

**Nota:** El plan gratuito "duerme" la app tras 15 min de inactividad. La primera carga puede tardar ~1 min.

---

## Nota: Base de conocimiento en la nube

En Streamlit Cloud el almacenamiento es **efímero** (se borra al reiniciar). La opción "Base de conocimiento" estará vacía al desplegar. Usa:

- **"Archivo base"** si incluiste el CSV en el repo
- **"Solo archivos subidos"** si no incluyes CSV: sube tu archivo cada vez que abras el dashboard

---

## Limitaciones del plan gratuito

| Aspecto | Comportamiento |
|---------|----------------|
| **Base de conocimiento** | No persiste entre reinicios (almacenamiento efímero) |
| **CSV base** | Debe estar en el repo o ser subido por el usuario cada vez |
| **Uso de recursos** | Límites de CPU/RAM; apps pesadas pueden ser más lentas |
| **Tráfico** | Sin límite de visitas en Streamlit Cloud |

---

## Preparar el proyecto para despliegue

### Archivos necesarios en el repo

```
TU_REPO/
├── dashboard.py
├── data_processor.py
├── requirements.txt
├── cas_prod.cas_conversations_interactions.csv   # opcional si < 100MB
└── README.md
```

### Si el CSV es muy grande o no quieres subirlo al repo

1. **No incluyas el CSV** en el repo
2. Selecciona **"Solo archivos subidos"** como fuente de datos
3. Sube tu CSV desde el dashboard al abrirlo
4. O incluye un **CSV de muestra** pequeño para que la demo funcione al instante

### Crear CSV de muestra

```bash
head -1001 cas_prod.cas_conversations_interactions.csv > cas_sample.csv
```

Luego cambia el valor por defecto en el dashboard a `cas_sample.csv` para el despliegue.

---

## Resumen: qué elegir

| Si quieres... | Usa |
|---------------|-----|
| Máxima facilidad | **Streamlit Community Cloud** |
| Alternativa con comunidad ML | **Hugging Face Spaces** |
| Más control / custom domain | **Render** o seguir con **AWS EC2** (ya desplegado) |
