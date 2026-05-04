import streamlit as st
import pandas as pd
import requests

st.set_page_config(page_title="NBA AI Predictor Pro", layout="wide", page_icon="🏀")

# --- FUNCIÓN DE CARGA BLINDADA ---
@st.cache_data(ttl=3600)
def get_nba_stats():
    # Intentamos con una URL de respaldo que suele ser más estable para scrapers
    url = "https://www.basketball-reference.com/leagues/NBA_2024_ratings.html"
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=10)
        tables = pd.read_html(response.text)
        
        # Buscamos la tabla que tenga más columnas (usualmente la de ratings)
        df = max(tables, key=len)
        
        # Limpieza de niveles de columna
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(-1)
        
        # Forzamos los nombres de las columnas para evitar el error 'not in index'
        # Buscamos las columnas por posición si el nombre falla
        # Típicamente: Team (col 1), ORtg (col 10), DRtg (col 11), Pace (col 9) en esta tabla específica
        
        # Renombramiento inteligente: buscamos columnas que CONTENGAN el nombre
        for col in df.columns:
            if 'Team' in str(col): df.rename(columns={col: 'Team'}, inplace=True)
            if 'ORtg' in str(col): df.rename(columns={col: 'ORtg'}, inplace=True)
            if 'DRtg' in str(col): df.rename(columns={col: 'DRtg'}, inplace=True)
            if 'Pace' in str(col): df.rename(columns={col: 'Pace'}, inplace=True)

        # Validamos que existan las columnas necesarias
        required = ['Team', 'ORtg', 'DRtg', 'Pace']
        if not all(item in df.columns for item in required):
            # Si fallan los nombres, usamos posiciones fijas como último recurso
            df = df.iloc[:, [1, 9, 10, 8]] # Posiciones estándar en esa tabla
            df.columns = ['Team', 'Pace', 'ORtg', 'DRtg']

        # Limpiar filas basura
        df = df[df['Team'].str.contains("Team|League|Average") == False].copy()
        
        # Limpiar nombres de equipos (quitar asteriscos de playoffs)
        df['Team'] = df['Team'].str.replace('*', '', regex=False)
        
        # Convertir a números
        for col in ['ORtg', 'DRtg', 'Pace']:
            df[col] = pd.to_numeric(df[col], errors='coerce')
        
        df = df.dropna(subset=['ORtg', 'Pace'])
        df.set_index('Team', inplace=True)
        return df
        
    except Exception as e:
        st.error(f"Fallo crítico al leer la tabla: {e}")
        return None

# --- EL RESTO DEL CÓDIGO SE MANTIENE IGUAL ---
def run_math_engine(team_l, team_v, stats, hca, adj_l, adj_v, league_avg=115.0):
    s_l = stats.loc[team_l]
    s_v = stats.loc[team_v]
    
    # Ajustes de bajas
    o_l, d_l = s_l['ORtg'] + adj_l['off'], s_l['DRtg'] + adj_l['def']
    o_v, d_v = s_v['ORtg'] + adj_v['off'], s_v['DRtg'] + adj_v['def']
    p_l, p_v = s_l['Pace'], s_v['Pace']
    
    proj_pace = (p_l + p_v) / 2
    eff_l = (o_l * d_v) / league_avg
    eff_v = (o_v * d_l) / league_avg
    
    pts_l = (eff_l * proj_pace / 100) + hca
    pts_v = (eff_v * proj_pace / 100)
    
    return round(pts_l, 1), round(pts_v, 1), round(proj_pace, 1)

# --- INTERFAZ ---
st.title("🏀 NBA Predictive Engine: Versión Blindada")
data = get_nba_stats()

if data is not None:
    st.sidebar.header("Configuración")
    hca = st.sidebar.slider("Ventaja Local", 0.0, 6.0, 3.0)
    
    c1, c2 = st.columns(2)
    with c1:
        home = st.selectbox("Local", data.index.sort_values())
        adj_o_l = st.number_input("Ajuste Ofensivo Local", value=0.0)
        adj_d_l = st.number_input("Ajuste Defensivo Local", value=0.0)
    with c2:
        away = st.selectbox("Visitante", data.index.sort_values(), index=1)
        adj_o_v = st.number_input("Ajuste Ofensivo Visita", value=0.0)
        adj_d_v = st.number_input("Ajuste Defensivo Visita", value=0.0)
        
    v_total = st.number_input("Línea Total Vegas", value=220.0)
    v_spread = st.number_input("Spread Vegas (Local)", value=-4.5)

    if st.button("CALCULAR"):
        res_l, res_v, pace = run_math_engine(home, away, data, hca, 
                                            {'off':adj_o_l, 'def':adj_d_l}, 
                                            {'off':adj_o_v, 'def':adj_d_v})
        
        st.divider()
        k1, k2, k3 = st.columns(3)
        k1.metric(home, res_l)
        k2.metric(away, res_v)
        k3.metric("Total", round(res_l + res_v, 1))
        
        # Alertas de valor
        t_proj = res_l + res_v
        if abs(t_proj - v_total) >= 3.5:
            st.success(f"Diferencia en Total: {t_proj - v_total:+.1f}")
else:
    st.warning("La fuente de datos está bloqueada. Intenta de nuevo en unos minutos o verifica la URL.")
