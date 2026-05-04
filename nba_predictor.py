import streamlit as st
import pandas as pd

st.set_page_config(page_title="NBA AI Predictor Pro", layout="wide", page_icon="🏀")

@st.cache_data(ttl=3600)
def get_nba_stats():
    try:
        # Usamos la tabla de 'Advanced Stats' que es más estable
        url = "https://www.basketball-reference.com/leagues/NBA_2024_ratings.html" # Cambiado a 2024 para asegurar datos reales actuales
        tables = pd.read_html(url)
        df = tables[0]
        
        # LIMPIEZA DE COLUMNAS: Si la tabla tiene niveles (MultiIndex), los aplanamos
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(-1)
            
        # Renombramos columnas comunes si vienen con nombres extraños
        df = df.rename(columns={
            'Team': 'Team',
            'ORtg': 'ORtg',
            'DRtg': 'DRtg',
            'Pace': 'Pace'
        })

        # Filtramos solo las columnas que necesitamos y quitamos filas de 'League Average'
        df = df[df['Team'].str.contains("Average|League") == False]
        df_stats = df[['Team', 'ORtg', 'DRtg', 'Pace']].copy()
        
        # Convertimos a números por si acaso vienen como texto
        df_stats['ORtg'] = pd.to_numeric(df_stats['ORtg'], errors='coerce')
        df_stats['DRtg'] = pd.to_numeric(df_stats['DRtg'], errors='coerce')
        df_stats['Pace'] = pd.to_numeric(df_stats['Pace'], errors='coerce')
        
        df_stats.set_index('Team', inplace=True)
        return df_stats
    except Exception as e:
        st.error(f"Error técnico en la tabla: {e}")
        return None

# --- RESTO DEL MOTOR MATEMÁTICO (Igual que el anterior) ---
def run_math_engine(team_l, team_v, stats, hca, adj_l, adj_v, league_avg=115.0):
    s_l = stats.loc[team_l].copy()
    s_v = stats.loc[team_v].copy()
    
    s_l['ORtg'] += adj_l['off']
    s_l['DRtg'] += adj_l['def']
    s_v['ORtg'] += adj_v['off']
    s_v['DRtg'] += adj_v['def']
    
    proj_pace = (s_l['Pace'] + s_v['Pace']) / 2
    eff_l = (s_l['ORtg'] * s_v['DRtg']) / league_avg
    eff_v = (s_v['ORtg'] * s_l['DRtg']) / league_avg
    
    pts_l = (eff_l * proj_pace / 100) + hca
    pts_v = (eff_v * proj_pace / 100)
    
    return round(pts_l, 1), round(pts_v, 1), round(proj_pace, 1)

# --- INTERFAZ ---
st.title("🏀 NBA Predictive Engine: Edición Profesional")
stats = get_nba_stats()

if stats is not None:
    st.sidebar.header("Configuración Global")
    hca = st.sidebar.slider("Ventaja Local (Puntos)", 0.0, 6.0, 3.0)
    lg_avg = st.sidebar.number_input("Media Eficiencia Liga", value=115.0)

    col_l, col_v = st.columns(2)
    with col_l:
        st.subheader("🏠 Local")
        home_team = st.selectbox("Equipo Local", stats.index.tolist())
        off_adj_l = st.slider("Impacto Ofensivo (Bajas)", -15.0, 5.0, 0.0, key="ol")
        def_adj_l = st.slider("Impacto Defensivo (Bajas)", -5.0, 15.0, 0.0, key="dl")

    with col_v:
        st.subheader("🚀 Visitante")
        away_team = st.selectbox("Equipo Visitante", stats.index.tolist(), index=1)
        off_adj_v = st.slider("Impacto Ofensivo (Bajas)", -15.0, 5.0, 0.0, key="ov")
        def_adj_v = st.slider("Impacto Defensivo (Bajas)", -5.0, 15.0, 0.0, key="dv")

    st.divider()
    m_col1, m_col2 = st.columns(2)
    v_line = m_col1.number_input("Línea O/U Vegas", value=220.0)
    v_spread = m_col2.number_input("Spread Vegas (Local)", value=-4.5)

    if st.button("CALCULAR PREDICCIÓN"):
        adj_l = {'off': off_adj_l, 'def': def_adj_l}
        adj_v = {'off': off_adj_v, 'def': def_adj_v}
        p_l, p_v, p_pace = run_math_engine(home_team, away_team, stats, hca, adj_l, adj_v, lg_avg)
        
        res1, res2, res3 = st.columns(3)
        res1.metric(f"Proyección {home_team}", p_l)
        res2.metric(f"Proyección {away_team}", p_v)
        res3.metric("Total Proyectado", round(p_l + p_v, 1))
        
        diff_total = (p_l + p_v) - v_line
        if abs(diff_total) >= 3.5:
            st.success(f"🔥 EDGE TOTAL: {diff_total:+.1f} pts vs Vegas.")
        
        diff_spread = (p_l - p_v) + v_spread
        if abs(diff_spread) >= 2.0:
            st.success(f"🎯 EDGE SPREAD: {diff_spread:+.1f} pts vs Vegas.")
else:
    st.error("No se pudo cargar la tabla. Intenta refrescar la página.")
