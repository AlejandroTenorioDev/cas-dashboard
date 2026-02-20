"""
Dashboard CAS - CSAT, SLA y métricas operacionales.
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path
from datetime import date
from data_processor import (
    compute_all_metrics,
    load_data,
    load_data_from_bytes,
    merge_data_sources,
    validate_csv_structure,
    SENTIMENT_POSITIVE,
    SENTIMENT_NEGATIVE,
)

# Configuración de página
st.set_page_config(
    page_title="Dashboard CAS",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Estilos personalizados
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&display=swap');
    
    .stApp { background: linear-gradient(180deg, #0f172a 0%, #1e293b 100%); }
    
    h1, h2, h3 { font-family: 'DM Sans', sans-serif !important; color: #f8fafc !important; }
    .metric-card {
        background: linear-gradient(135deg, rgba(30, 41, 59, 0.9) 0%, rgba(51, 65, 85, 0.8) 100%);
        border: 1px solid rgba(148, 163, 184, 0.2);
        border-radius: 12px;
        padding: 1.25rem;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.2);
        margin-bottom: 1rem;
    }
    .metric-value { font-size: 2rem; font-weight: 700; color: #38bdf8; }
    .metric-label { font-size: 0.875rem; color: #94a3b8; }
    
    div[data-testid="stMetricValue"] { font-size: 1.75rem !important; color: #38bdf8 !important; }
    div[data-testid="stMetricLabel"] { color: #94a3b8 !important; }
    
    .stTabs [data-baseweb="tab-list"] { gap: 8px; }
    .stTabs [data-baseweb="tab"] { 
        background: rgba(51, 65, 85, 0.6); 
        border-radius: 8px; 
        color: #94a3b8;
        padding: 8px 16px;
    }
    .stTabs [aria-selected="true"] { background: #38bdf8 !important; color: #0f172a !important; }
</style>
""", unsafe_allow_html=True)

# Rutas
KNOWLEDGE_BASE_DIR = Path(__file__).parent / "knowledge_base"
KNOWLEDGE_BASE_FILE = KNOWLEDGE_BASE_DIR / "cas_conocimiento_consolidado.csv"

# Sidebar
with st.sidebar:
    st.markdown("## ⚙️ Configuración")
    
    # Fuente de datos
    data_source = st.radio(
        "Fuente de datos",
        options=["Archivo base", "Base de conocimiento", "Archivo base + subidos", "Solo archivos subidos"],
        index=1,
        help="Para despliegue en la nube sin CSV en el repo: usa 'Solo archivos subidos' y sube tu CSV"
    )
    
    data_path = st.text_input(
        "Ruta del archivo CSV base",
        value="cas_prod.cas_conversations_interactions.csv",
        help="Solo aplica si usas 'Archivo base' o 'Archivo base + subidos'. En la nube: usa 'Solo archivos subidos'."
    )
    
    sla_hours = st.slider("SLA objetivo (horas)", 1, 24, 12)
    
    st.markdown("---")
    st.markdown("### 📅 Filtro por tiempo")
    col_d1, col_d2 = st.columns(2)
    with col_d1:
        date_start = st.date_input("Desde", value=date(2024, 11, 1), help="Solo interacciones desde esta fecha")
    with col_d2:
        date_end = st.date_input("Hasta", value=date(2024, 12, 31), help="Solo interacciones hasta esta fecha")
    if date_start > date_end:
        st.warning("La fecha 'Desde' no puede ser mayor que 'Hasta'.")
    
    st.markdown("---")
    st.markdown("### 📤 Base de conocimiento")
    st.caption("Sube CSVs con la misma estructura para incorporarlos al análisis y/o guardarlos.")
    
    uploaded_files = st.file_uploader(
        "Subir archivos CSV",
        type=["csv"],
        accept_multiple_files=True,
        help="Columnas requeridas: _id, casChat, user, interactionType, deviceDateCreate, createdAt, messageContent"
    )
    
    # Procesar archivos subidos
    extra_dfs = []
    if uploaded_files:
        for f in uploaded_files:
            df_up = load_data_from_bytes(f.read())
            ok, msg = validate_csv_structure(df_up)
            if ok:
                extra_dfs.append(df_up)
                st.success(f"✓ {f.name}: {len(df_up):,} filas")
            else:
                st.error(f"✗ {f.name}: {msg}")
    
    # Guardar en base de conocimiento
    if uploaded_files and len(extra_dfs) > 0:
        if st.button("💾 Guardar en base de conocimiento", width='stretch'):
            KNOWLEDGE_BASE_DIR.mkdir(exist_ok=True)
            if KNOWLEDGE_BASE_FILE.exists():
                base_kb = load_data(str(KNOWLEDGE_BASE_FILE))
                combined = merge_data_sources(base_kb, extra_dfs)
            else:
                combined = pd.concat(extra_dfs, ignore_index=True).drop_duplicates(subset=['_id'])
            combined.to_csv(KNOWLEDGE_BASE_FILE, index=False, date_format='%Y-%m-%dT%H:%M:%S.%fZ')
            st.success(f"Guardado: {len(combined):,} registros en base de conocimiento")
            st.cache_data.clear()
            st.rerun()
    
    if st.button("🔄 Actualizar datos", width='stretch'):
        st.cache_data.clear()
        st.rerun()

# Variables para main()
EXTRA_DFS = extra_dfs
DATA_SOURCE = data_source
DATE_START = date_start
DATE_END = date_end


def _filter_by_date(df: pd.DataFrame, date_start: date, date_end: date) -> pd.DataFrame:
    """Filtra el DataFrame por rango de fechas (columna createdAt)."""
    if 'createdAt' not in df.columns or date_start is None or date_end is None:
        return df
    df = df.copy()
    df['_date'] = pd.to_datetime(df['createdAt']).dt.date
    return df[(df['_date'] >= date_start) & (df['_date'] <= date_end)].drop(columns=['_date'])


@st.cache_data(ttl=600)
def load_metrics_cached(filepath: str, sla_hours: int, data_source: str, date_start: date, date_end: date):
    """Carga y calcula métricas desde archivo (cacheado)."""
    if data_source == "Base de conocimiento":
        kb_path = Path(KNOWLEDGE_BASE_FILE)
        if not kb_path.exists():
            return None
        df = load_data(str(kb_path))
    else:
        path = Path(filepath)
        if not path.exists():
            return None
        df = load_data(str(path))
    df = _filter_by_date(df, date_start, date_end)
    if len(df) == 0:
        return None
    return compute_all_metrics(df=df, sla_hours=sla_hours)


def load_metrics(filepath: str, sla_hours: int, data_source: str, extra_dfs: list, date_start: date, date_end: date):
    """Carga métricas, fusionando con archivos subidos si hay y aplicando filtro de fechas."""
    # Solo archivos subidos (para despliegue en la nube sin CSV en el repo)
    if data_source == "Solo archivos subidos":
        if not extra_dfs:
            return None, "Sube al menos un archivo CSV para analizar."
        df = extra_dfs[0].copy() if len(extra_dfs) == 1 else merge_data_sources(extra_dfs[0], extra_dfs[1:])
        df = _filter_by_date(df, date_start, date_end)
        if len(df) == 0:
            return None, "No hay registros en el rango de fechas seleccionado."
        return compute_all_metrics(df=df, sla_hours=sla_hours), None
    
    # Archivo base + subidos
    if extra_dfs and data_source == "Archivo base + subidos":
        path = Path(filepath)
        if not path.exists():
            return None, f"No se encontró el archivo: {filepath}"
        df = load_data(str(path))
        df = merge_data_sources(df, extra_dfs)
        df = _filter_by_date(df, date_start, date_end)
        if len(df) == 0:
            return None, "No hay registros en el rango de fechas seleccionado."
        return compute_all_metrics(df=df, sla_hours=sla_hours), None
    
    # Base de conocimiento
    if data_source == "Base de conocimiento":
        if not KNOWLEDGE_BASE_FILE.exists():
            return None, "La base de conocimiento está vacía. Sube archivos CSV y haz clic en 'Guardar en base de conocimiento'."
        result = load_metrics_cached(filepath, sla_hours, data_source, date_start, date_end)
        if result is None:
            return None, "No hay registros en el rango de fechas seleccionado. Amplía las fechas."
        return result, None
    
    # Archivo base (o Archivo base + subidos sin archivos subidos)
    if not Path(filepath).exists():
        return None, f"No se encontró el archivo: {filepath}"
    result = load_metrics_cached(filepath, sla_hours, "Archivo base", date_start, date_end)
    if result is None:
        return None, "No hay registros en el rango de fechas seleccionado. Amplía las fechas."
    return result, None


def main():
    st.title("📊 Dashboard CAS - Centro de Atención")
    st.markdown("*Análisis de conversaciones: CSAT, SLA y métricas operacionales*")
    
    metrics, error = load_metrics(data_path, sla_hours, DATA_SOURCE, EXTRA_DFS, DATE_START, DATE_END)
    if error:
        st.warning(error)
        st.info("💡 **Sugerencia:** Usa 'Archivo base' como fuente o sube archivos CSV y guárdalos en la base de conocimiento.")
        return
    if metrics is None:
        st.error("No se pudieron cargar los datos.")
        return
    
    df = metrics['df']
    total_rows = len(df)
    st.caption(f"📂 **Fuente:** {DATA_SOURCE} — **Registros:** {total_rows:,} — **Período:** {DATE_START} a {DATE_END}")
    sla = metrics['sla']
    csat = metrics['csat']
    volume = metrics['volume']
    topics_df = metrics['topics']
    
    # --- KPIs principales ---
    st.markdown("### Métricas clave")
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            label="CSAT (estimado)",
            value=f"{csat['csat_score']}%",
            help="Satisfacción estimada por análisis de sentimiento"
        )
    with col2:
        st.metric(
            label=f"SLA cumplido (≤{sla_hours}h)",
            value=f"{sla['sla_pct']:.1f}%",
            help="% de conversaciones con respuesta dentro del SLA"
        )
    with col3:
        avg_frt = sla['avg_frt_hours']
        frt_str = f"{avg_frt:.1f}h" if avg_frt is not None else "N/A"
        st.metric(
            label="Tiempo medio 1ª respuesta",
            value=frt_str,
            help="Horas hábiles (Lun-Vie 8-17h, Sáb 8-12h) hasta la primera respuesta"
        )
    with col4:
        st.metric(
            label="Total tickets",
            value=f"{volume['total_tickets']:,}",
            help="Requests creados en el período"
        )
    
    st.divider()
    
    # --- Tabs ---
    tab1, tab2, tab3, tab4 = st.tabs(["📈 CSAT", "⏱️ SLA", "📦 Volumen", "🏷️ Temas"])
    
    # ---- TAB CSAT ----
    with tab1:
        c1, c2 = st.columns(2)
        with c1:
            # Gráfico CSAT
            breakdown = csat['breakdown']
            if breakdown:
                fig_csat = go.Figure(data=[go.Pie(
                    labels=list(breakdown.keys()),
                    values=list(breakdown.values()),
                    hole=0.6,
                    marker=dict(colors=['#22c55e', '#ef4444', '#64748b']),
                    textinfo='label+percent'
                )])
                fig_csat.update_layout(
                    title="Distribución de sentimiento",
                    template="plotly_dark",
                    paper_bgcolor='rgba(0,0,0,0)',
                    plot_bgcolor='rgba(0,0,0,0)',
                    font=dict(color='#f8fafc'),
                    showlegend=True,
                    height=400
                )
                st.caption("📌 **Qué muestra:** Proporción de conversaciones con sentimiento positivo, negativo o neutral según el análisis de los mensajes del cliente.")
                st.plotly_chart(fig_csat, width='stretch')
        
        with c2:
            st.markdown("#### Detalle CSAT")
            st.info("El CSAT se estima mediante análisis de sentimiento (palabras clave) sobre los mensajes. No hay valoraciones explícitas de los usuarios.")
            st.dataframe(
                pd.DataFrame({
                    'Sentimiento': list(breakdown.keys()),
                    'Conversaciones': list(breakdown.values()),
                    '%': [f"{v/csat['total_analyzed']*100:.1f}%" for v in breakdown.values()]
                }),
                width='stretch',
                hide_index=True
            )
            st.markdown("#### Palabras clave por sentimiento")
            with st.expander("Ver palabras clasificadas como **positivo**", expanded=True):
                st.markdown("— " + " — ".join(sorted(SENTIMENT_POSITIVE)))
            with st.expander("Ver palabras clasificadas como **negativo**", expanded=True):
                st.markdown("— " + " — ".join(sorted(SENTIMENT_NEGATIVE)))
            with st.expander("Cuándo se clasifica como **neutral**"):
                st.caption("Cuando no hay coincidencias con las listas anteriores, o cuando el conteo de palabras positivas y negativas es igual.")
    
    # ---- TAB SLA ----
    with tab2:
        st.info("**SLA (horas hábiles):** Lun-Vie 8AM-5PM, Sáb 8AM-12M, Dom cerrado. Se mide desde que el cliente crea el ticket hasta que un agente envía el primer mensaje.")
        c1, c2 = st.columns(2)
        with c1:
            sla_df = sla['sla_df']
            if sla_df['frt_hours'].notna().any():
                # Filtrar valores negativos (anomalías) y usar rangos para mejor interpretación
                frt_valid = sla_df[(sla_df['frt_hours'].notna()) & (sla_df['frt_hours'] >= 0)]['frt_hours']
                # Rangos en horas: <1, 1-4, 4-12, 12-24, 24-48, >48
                bins = [0, 1, 4, 12, 24, 48, float('inf')]
                labels_rango = ['< 1 h', '1-4 h', '4-12 h', '12-24 h', '24-48 h', '> 48 h']
                frt_bucketed = pd.cut(frt_valid, bins=bins, labels=labels_rango, include_lowest=True)
                bucket_counts = frt_bucketed.value_counts().sort_index()
                bucket_df = bucket_counts.reset_index()
                bucket_df.columns = ['Rango de tiempo', 'Conversaciones']
                # Colorear: verde si dentro de SLA, rojo si fuera
                umbral_sla = {r: u for r, u in zip(labels_rango, [1, 4, 12, 24, 48, float('inf')])}
                bucket_df['Dentro SLA'] = bucket_df['Rango de tiempo'].apply(
                    lambda r: 'Dentro SLA' if umbral_sla.get(str(r), float('inf')) <= sla_hours else 'Fuera SLA'
                )
                fig_sla = px.bar(
                    bucket_df,
                    x='Rango de tiempo',
                    y='Conversaciones',
                    title="Conversaciones por tiempo hasta 1ª respuesta",
                    color='Dentro SLA',
                    color_discrete_map={'Dentro SLA': '#22c55e', 'Fuera SLA': '#ef4444'}
                )
                fig_sla.update_layout(
                    template="plotly_dark",
                    paper_bgcolor='rgba(0,0,0,0)',
                    plot_bgcolor='rgba(0,0,0,0)',
                    font=dict(color='#f8fafc'),
                    height=400,
                    xaxis_title="Horas hábiles hasta la 1ª respuesta (Lun-Vie 8-17h, Sáb 8-12h)",
                    legend_title=f"SLA objetivo: {sla_hours} h hábiles"
                )
            else:
                fig_sla = go.Figure()
                fig_sla.add_annotation(text="Sin datos de tiempos de respuesta", x=0.5, y=0.5, showarrow=False)
                fig_sla.update_layout(height=400)
            st.caption("📌 **Qué muestra:** Horas hábiles hasta la 1ª respuesta (Lun-Vie 8-17h, Sáb 8-12h, Dom cerrado). Barras verdes = dentro del SLA.")
            st.plotly_chart(fig_sla, width='stretch')
        
        with c2:
            st.markdown("#### Resumen SLA")
            st.metric("Conversaciones con respuesta", f"{sla['conversations_with_response']:,}", 
                      f"de {sla['total_conversations']:,} total")
            st.metric("Sin respuesta aún", f"{sla['total_conversations'] - sla['conversations_with_response']:,}", "")
            
            # SLA por semana (si hay datos temporales)
            sla_with_date = sla_df.copy()
            sla_with_date['week'] = sla_with_date['request_at'].dt.strftime('%Y-W%W')
            weekly_sla = sla_with_date[sla_with_date['within_sla'].notna()].groupby('week').agg(
                total=('within_sla', 'count'),
                cumplido=('within_sla', 'sum')
            ).reset_index()
            weekly_sla['cumplido'] = pd.to_numeric(weekly_sla['cumplido'], errors='coerce').fillna(0)
            weekly_sla['total'] = pd.to_numeric(weekly_sla['total'], errors='coerce').fillna(1)
            weekly_sla['pct'] = ((weekly_sla['cumplido'] / weekly_sla['total']) * 100).round(1)
            
            if len(weekly_sla) > 0:
                fig_weekly = px.line(weekly_sla, x='week', y='pct', markers=True,
                                     title="% de cumplimiento SLA por semana")
                fig_weekly.update_layout(
                    template="plotly_dark",
                    paper_bgcolor='rgba(0,0,0,0)',
                    plot_bgcolor='rgba(0,0,0,0)',
                    font=dict(color='#f8fafc'),
                    height=300,
                    yaxis_title="% dentro del SLA"
                )
                st.caption("📌 **Qué muestra:** Porcentaje de conversaciones que recibieron primera respuesta dentro del tiempo objetivo, semana a semana.")
                st.plotly_chart(fig_weekly, width='stretch')
    
    # ---- TAB Volumen ----
    with tab3:
        c1, c2 = st.columns(2)
        with c1:
            daily = volume['daily']
            fig_vol = px.area(daily, x='date', y='tickets',
                             title="Tickets creados por día")
            fig_vol.update_layout(
                template="plotly_dark",
                paper_bgcolor='rgba(0,0,0,0)',
                plot_bgcolor='rgba(0,0,0,0)',
                font=dict(color='#f8fafc'),
                height=400,
                yaxis_title="Cantidad de tickets"
            )
            st.caption("📌 **Qué muestra:** Cantidad de tickets nuevos que los clientes abren cada día.")
            st.plotly_chart(fig_vol, width='stretch')
        
        with c2:
            st.metric("Promedio mensajes por conversación", f"{volume['avg_messages_per_chat']:.1f}", "")
            st.metric("Conversaciones únicas", f"{volume['total_chats']:,}", "")
            
            weekly = volume['weekly']
            fig_wk = px.bar(weekly, x='week', y='tickets', title="Tickets por semana")
            fig_wk.update_layout(
                template="plotly_dark",
                paper_bgcolor='rgba(0,0,0,0)',
                plot_bgcolor='rgba(0,0,0,0)',
                font=dict(color='#f8fafc'),
                height=350,
                yaxis_title="Cantidad de tickets"
            )
            st.caption("📌 **Qué muestra:** Volumen total de tickets creados en cada semana (ej. 2024-W44 = semana 44 del 2024).")
            st.plotly_chart(fig_wk, width='stretch')
    
    # ---- TAB Temas ----
    with tab4:
        topics_f = topics_df[topics_df['topics'] != 'otro'] if len(topics_df) > 0 else topics_df
        if len(topics_f) > 0:
            fig_topics = px.bar(
                topics_f.head(12),
                x='count',
                y='topics',
                orientation='h',
                title="Temas más mencionados en los mensajes"
            )
        else:
            fig_topics = go.Figure()
            fig_topics.add_annotation(text="Sin datos de topics", x=0.5, y=0.5, showarrow=False)
        
        fig_topics.update_layout(
            template="plotly_dark",
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
            font=dict(color='#f8fafc'),
            height=500,
            yaxis=dict(autorange="reversed"),
            xaxis_title="Cantidad de menciones"
        )
        st.caption("📌 **Qué muestra:** Temas extraídos automáticamente de los mensajes (ej. 'orden sin movimiento', 'devolución'). Barras más largas = tema más recurrente.")
        st.plotly_chart(fig_topics, width='stretch')
        
        # Tabla de topics
        topics_df.columns = ['Tema', 'Frecuencia']
        st.dataframe(topics_df, width='stretch', hide_index=True)


if __name__ == "__main__":
    import os
    import sys
    import subprocess
    # Si se ejecuta con "python dashboard.py", relanzar automáticamente con streamlit
    if os.environ.get("_DASHBOARD_CAS_STREAMLIT") != "1":
        env = os.environ.copy()
        env["_DASHBOARD_CAS_STREAMLIT"] = "1"
        print("Iniciando dashboard con Streamlit...\n")
        sys.exit(subprocess.call(
            [sys.executable, "-m", "streamlit", "run", __file__, "--server.port=8501"],
            env=env,
            cwd=str(Path(__file__).parent)
        ))
    main()
