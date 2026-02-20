"""
Módulo de procesamiento de datos para el dashboard CAS.
Calcula CSAT (sentimiento), SLA, volumen y métricas operacionales.
"""

import pandas as pd

# Horarios de atención Dropi (para cálculo SLA en horas hábiles)
# Lun-Vie: 8:00 - 17:00 | Sáb: 8:00 - 12:00 | Dom: cerrado
BUSINESS_HOURS = {
    0: (8, 17),   # Lunes
    1: (8, 17),   # Martes
    2: (8, 17),   # Miércoles
    3: (8, 17),   # Jueves
    4: (8, 17),   # Viernes
    5: (8, 12),   # Sábado
    6: (0, 0),    # Domingo (cerrado)
}
DEFAULT_TZ = 'America/Bogota'


# Diccionarios para análisis de sentimiento en español (rule-based)
SENTIMENT_POSITIVE = {
    'gracias', 'excelente', 'perfecto', 'resuelto', 'solucionado', 'genial',
    'muchas gracias', 'mil gracias', 'agradezco', 'agradecemos', 'atentos',
    'buen servicio', 'buenos oficios', 'recibido', 'entregado', 'recibió'
}

SENTIMENT_NEGATIVE = {
    'pesimo', 'pésimo', 'mal', 'malo', 'irresponsable', 'no resuelven',
    'no sirve', 'muy mal', 'demora', 'demorado', 'problema', 'reclamo',
    'reclaman', 'molesto', 'preocup', 'urgente', 'irresponsable',
    'no han', 'no ha', 'no me', 'no han dado', 'no dan información',
    'no entregan', 'no entrega', 'no llega', 'fallido', 'devuelvan'
}


REQUIRED_COLUMNS = ['_id', 'casChat', 'user', 'interactionType', 'deviceDateCreate', 'createdAt', 'messageContent']


def load_data(filepath: str) -> pd.DataFrame:
    """Carga el CSV con manejo correcto de campos con comillas."""
    df = pd.read_csv(filepath)
    # Parsear fechas solo si las columnas existen
    for col in ['deviceDateCreate', 'createdAt']:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors='coerce')
    if 'messageContent' in df.columns:
        df['messageContent'] = df['messageContent'].fillna('').astype(str)
    return df


def load_data_from_bytes(data: bytes) -> pd.DataFrame:
    """Carga un CSV desde bytes (archivo subido)."""
    from io import BytesIO
    df = pd.read_csv(BytesIO(data))
    for col in ['deviceDateCreate', 'createdAt']:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors='coerce')
    if 'messageContent' in df.columns:
        df['messageContent'] = df['messageContent'].fillna('').astype(str)
    return df


def validate_csv_structure(df: pd.DataFrame) -> tuple[bool, str]:
    """Valida que el DataFrame tenga la estructura esperada del CAS."""
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        return False, f"Columnas faltantes: {', '.join(missing)}"
    return True, "OK"


def merge_data_sources(base_df: pd.DataFrame, extra_dfs: list[pd.DataFrame]) -> pd.DataFrame:
    """Combina el DataFrame base con otros, eliminando duplicados por _id."""
    if not extra_dfs:
        return base_df
    combined = pd.concat([base_df] + extra_dfs, ignore_index=True)
    combined = combined.drop_duplicates(subset=['_id'], keep='first')
    return combined.sort_values('createdAt').reset_index(drop=True)


def get_sentiment(text: str) -> str:
    """
    Análisis de sentimiento simple basado en palabras clave (español).
    Retorna: 'positivo', 'negativo' o 'neutral'
    """
    if not text or len(str(text).strip()) < 3:
        return 'neutral'
    
    text_lower = str(text).lower().strip()
    pos_count = sum(1 for w in SENTIMENT_POSITIVE if w in text_lower)
    neg_count = sum(1 for w in SENTIMENT_NEGATIVE if w in text_lower)
    
    if pos_count > neg_count:
        return 'positivo'
    if neg_count > pos_count:
        return 'negativo'
    return 'neutral'


def _business_hours_between(start: pd.Timestamp, end: pd.Timestamp, tz: str = DEFAULT_TZ) -> float:
    """
    Calcula horas hábiles entre dos timestamps.
    Lun-Vie 8-17h, Sáb 8-12h, Dom cerrado. Zona horaria por defecto: America/Bogota.
    """
    if pd.isna(start) or pd.isna(end) or start >= end:
        return 0.0
    try:
        if start.tzinfo is None:
            start = start.tz_localize('UTC', ambiguous='infer').tz_convert(tz)
        else:
            start = start.tz_convert(tz)
        if end.tzinfo is None:
            end = end.tz_localize('UTC', ambiguous='infer').tz_convert(tz)
        else:
            end = end.tz_convert(tz)
    except Exception:
        return (end - start).total_seconds() / 3600  # fallback a horas calendario
    
    total_hours = 0.0
    current = start.normalize()
    end_norm = end.normalize()
    
    while current <= end_norm:
        weekday = current.weekday()  # 0=Lun, 6=Dom
        day_start_h, day_end_h = BUSINESS_HOURS[weekday]
        
        if day_end_h > day_start_h:
            day_start = current + pd.Timedelta(hours=day_start_h)
            day_end = current + pd.Timedelta(hours=day_end_h)
            overlap_start = max(start, day_start)
            overlap_end = min(end, day_end)
            if overlap_start < overlap_end:
                total_hours += (overlap_end - overlap_start).total_seconds() / 3600
        current += pd.Timedelta(days=1)
    
    return total_hours


def compute_sla_metrics(df: pd.DataFrame, sla_hours: int = 4, use_business_hours: bool = True) -> dict:
    """
    Calcula métricas SLA por conversación.
    FRT = Tiempo hasta primer respuesta (en horas hábiles: Lun-Vie 8-17h, Sáb 8-12h, Dom cerrado).
    """
    subset = df[df['interactionType'].isin(['CAS_REQUEST_CREATED', 'MESSAGE'])].copy()
    subset = subset.sort_values(['casChat', 'createdAt'])
    
    # Primer request por conversación
    first_req = subset[subset['interactionType'] == 'CAS_REQUEST_CREATED'].groupby('casChat').first()[['user', 'createdAt']]
    first_req = first_req.rename(columns={'user': 'requester', 'createdAt': 'request_at'})
    
    # Para cada MESSAGE: si user != requester, es respuesta de agente
    msgs = subset[subset['interactionType'] == 'MESSAGE'].copy()
    msgs = msgs.merge(first_req, left_on='casChat', right_index=True)
    msgs = msgs[msgs['user'] != msgs['requester']]
    
    # Primer respuesta por conversación
    first_resp = msgs.groupby('casChat').first().reset_index()[['casChat', 'createdAt']]
    first_resp = first_resp.rename(columns={'createdAt': 'response_at'})
    
    # Merge y calcular FRT
    sla_df = first_req.reset_index().merge(first_resp, on='casChat', how='left')
    
    if use_business_hours:
        sla_df['frt_hours'] = sla_df.apply(
            lambda r: _business_hours_between(r['request_at'], r['response_at']) if pd.notna(r['response_at']) else None,
            axis=1
        )
    else:
        sla_df['frt_hours'] = (sla_df['response_at'] - sla_df['request_at']).dt.total_seconds() / 3600
    
    sla_df['within_sla'] = sla_df['frt_hours'].apply(lambda x: x <= sla_hours if pd.notna(x) else None)
    # Métricas
    with_response = sla_df[sla_df['frt_hours'].notna()]
    total_with_response = len(with_response)
    
    sla_pct = (with_response['within_sla'].sum() / total_with_response * 100) if total_with_response > 0 else 0
    avg_frt = with_response['frt_hours'].mean() if total_with_response > 0 else None
    
    return {
        'sla_df': sla_df,
        'sla_pct': sla_pct,
        'avg_frt_hours': avg_frt,
        'total_conversations': len(sla_df),
        'conversations_with_response': total_with_response,
    }


def compute_csat_metrics(df: pd.DataFrame) -> dict:
    """Calcula CSAT estimado por análisis de sentimiento en messageContent."""
    df_sent = df.copy()
    df_sent['sentiment'] = df_sent['messageContent'].apply(get_sentiment)
    
    # Requesters por conversación
    req = df_sent[df_sent['interactionType'] == 'CAS_REQUEST_CREATED'].groupby('casChat').first()['user']
    
    # Mensajes del usuario (requester) con contenido
    msgs = df_sent[(df_sent['interactionType'] == 'MESSAGE') & (df_sent['messageContent'].str.len() > 5)]
    msgs = msgs.merge(req.rename('requester'), left_on='casChat', right_index=True)
    msgs = msgs[msgs['user'] == msgs['requester']]
    
    # Sentimiento predominante por chat (mensajes del usuario)
    user_sent = msgs.groupby('casChat')['sentiment'].agg(
        lambda s: s.value_counts().index[0] if len(s) > 0 else 'neutral'
    )
    
    # Todos los chats: usar user_sent si existe, si no el request inicial
    req_sent = df_sent[df_sent['interactionType'] == 'CAS_REQUEST_CREATED'].groupby('casChat')['sentiment'].first()
    all_chats = req_sent.index.unique()
    final_sent = user_sent.reindex(all_chats).fillna(req_sent)
    sent_df = final_sent.reset_index()
    sent_df.columns = ['casChat', 'sentiment']
    total = len(sent_df)
    if total == 0:
        return {'csat_score': 0, 'sentiment_df': sent_df, 'breakdown': {}}
    
    pos = (sent_df['sentiment'] == 'positivo').sum()
    neg = (sent_df['sentiment'] == 'negativo').sum()
    neu = (sent_df['sentiment'] == 'neutral').sum()
    
    # CSAT = % satisfechos (positivo + neutral benigno) - fórmula estándar: positivos / (positivos+negativos) * 100
    # O más simple: (positivos / total) * 100 como "satisfaction score"
    csat_score = (pos / (pos + neg) * 100) if (pos + neg) > 0 else 50
    
    return {
        'csat_score': round(csat_score, 1),
        'sentiment_df': sent_df,
        'breakdown': {'positivo': pos, 'negativo': neg, 'neutral': neu},
        'total_analyzed': total,
    }


def compute_volume_metrics(df: pd.DataFrame) -> dict:
    """Tickets por día/semana, mensajes por conversación."""
    requests = df[df['interactionType'] == 'CAS_REQUEST_CREATED'].copy()
    requests['date'] = requests['createdAt'].dt.date
    requests['week'] = requests['createdAt'].dt.strftime('%Y-W%W')
    
    daily = requests.groupby('date').size().reset_index(name='tickets')
    weekly = requests.groupby('week').size().reset_index(name='tickets')
    
    msgs_per_chat = df[df['interactionType'].isin(['CAS_REQUEST_CREATED', 'MESSAGE'])].groupby('casChat').size()
    
    return {
        'daily': daily,
        'weekly': weekly,
        'avg_messages_per_chat': msgs_per_chat.mean(),
        'total_tickets': len(requests),
        'total_chats': df['casChat'].nunique(),
    }


def extract_topics(text: str) -> list:
    """Extrae temas/keywords relevantes del mensaje."""
    topics = []
    text_lower = str(text).lower()
    patterns = {
        'orden sin movimiento': 'orden sin movimiento',
        'sin movimiento': 'orden sin movimiento',
        'guia inmovilizada': 'guía inmovilizada',
        'guía inmovilizada': 'guía inmovilizada',
        'devolucion': 'devolución',
        'devolución': 'devolución',
        'entrega': 'entrega',
        'entregar': 'entrega',
        'intento de entrega': 'intento de entrega',
        'cliente recib': 'cliente recibió',
        'ya recib': 'cliente recibió',
        'agilizar': 'agilizar entrega',
        'actualizar estado': 'actualizar estado',
        'retirar en oficina': 'retiro oficina',
        'oficina': 'retiro oficina',
    }
    for pattern, topic in patterns.items():
        if pattern in text_lower:
            topics.append(topic)
    return list(set(topics)) if topics else ['otro']


def compute_topic_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Frecuencia de topics en los mensajes."""
    df = df[df['messageContent'].str.len() > 10].copy()
    df['topics'] = df['messageContent'].apply(extract_topics)
    exploded = df.explode('topics')
    counts = exploded['topics'].value_counts().head(15).reset_index()
    counts.columns = ['topics', 'count']
    return counts


def compute_all_metrics(filepath: str | None = None, df: pd.DataFrame | None = None, sla_hours: int = 4) -> dict:
    """Ejecuta todo el pipeline de métricas. Usa filepath o df (si df se provee, tiene prioridad)."""
    if df is not None:
        data_df = df
    elif filepath:
        data_df = load_data(filepath)
    else:
        raise ValueError("Se debe especificar filepath o df")
    
    return {
        'df': data_df,
        'sla': compute_sla_metrics(data_df, sla_hours),
        'csat': compute_csat_metrics(data_df),
        'volume': compute_volume_metrics(data_df),
        'topics': compute_topic_metrics(data_df),
    }
