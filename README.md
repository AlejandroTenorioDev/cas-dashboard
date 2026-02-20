# Dashboard CAS

Dashboard de análisis de conversaciones del Centro de Atención al Cliente (CAS) con métricas de **CSAT**, **SLA** y operación.

## Requisitos

```bash
pip install -r requirements.txt
```

## Ejecutar

```bash
streamlit run dashboard.py
```

Asegúrate de tener el archivo `cas_prod.cas_conversations_interactions.csv` en el mismo directorio (o indica la ruta en el sidebar).

## Métricas

| Métrica | Descripción |
|---------|-------------|
| **CSAT** | Satisfacción estimada por análisis de sentimiento en los mensajes |
| **SLA** | % de conversaciones respondidas dentro del tiempo objetivo (configurable) |
| **FRT** | Tiempo medio hasta la primera respuesta del agente |
| **Volumen** | Tickets por día/semana, mensajes por conversación |
| **Topics** | Temas más frecuentes extraídos de los mensajes |

## Base de conocimiento

Puedes subir archivos CSV adicionales con la misma estructura para:

- **Incorporarlos al análisis:** Selecciona "Archivo base + subidos" y sube los CSV; se fusionarán con el archivo base.
- **Alimentar la base de conocimiento:** Tras subir, haz clic en "Guardar en base de conocimiento" para persistirlos en `knowledge_base/`.
- **Usar solo la base de conocimiento:** Elige "Base de conocimiento" para analizar únicamente los datos consolidados guardados.

**Columnas requeridas:** `_id`, `casChat`, `user`, `interactionType`, `deviceDateCreate`, `createdAt`, `messageContent`

## Despliegue gratuito

Para hospedar online sin costo: [Streamlit Community Cloud](https://share.streamlit.io), [Hugging Face Spaces](https://huggingface.co/spaces) o [Render](https://render.com). Ver **`docs/DEPLOYMENT_GRATIS.md`** para los pasos.

En la nube (sin CSV en el repo): usa **"Solo archivos subidos"** como fuente de datos y sube tu CSV desde el dashboard.

## Notas

- El CSAT es **estimado** (no hay valoraciones explícitas): se usa análisis de palabras clave en español.
- El SLA se calcula como tiempo desde el `CAS_REQUEST_CREATED` hasta el primer `MESSAGE` de un usuario diferente (agente).
# cas-dashboard
