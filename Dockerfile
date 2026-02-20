# Dashboard CAS - Imagen Docker para despliegue
FROM python:3.12-slim

WORKDIR /app

# Instalar dependencias
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copiar código
COPY dashboard.py data_processor.py ./
RUN mkdir -p knowledge_base

# Puerto Streamlit
EXPOSE 8501

# Ejecutar con config para producción
CMD ["streamlit", "run", "dashboard.py", \
     "--server.port=8501", \
     "--server.address=0.0.0.0", \
     "--server.headless=true", \
     "--browser.gatherUsageStats=false"]
