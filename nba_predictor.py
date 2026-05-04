import streamlit as st
import pandas as pd

st.set_page_config(page_title="NBA AI Predictor + Impact", layout="wide", page_icon="🏀")

@st.cache_data(ttl=3600)
def get_nba_stats():
    try:
        url = "https://www.basketball-reference.com/leagues/NBA_2026_ratings.html"
        tables = pd.read_html(url)
        df = tables[0]
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(1)
        df_stats = df[['Team', 'ORtg', 'DRtg', 'Pace']].copy()
        df_stats.set_index('Team', inplace=True)
        return df_stats
    except Exception as e:
        st.error(f"Error de conexión: {e}")
        return None

def run_math_engine(team_l, team_v, stats, hca, adj_l, adj_v, league_avg=115.0):
    s_l = stats.loc[team_l].copy()
    s_v = stats.loc[team_v].copy()
    
    # --- APLICAR AJUSTES POR BAJAS ---
    # El ajuste resta/suma puntos al Rating Ofensivo y Defensivo antes del cálculo
    s_l['ORtg'] += adj_l['off']
    s_l['DRtg'] += adj_l['def']
    s_v['ORtg'] += adj_v['off']
    s_v['DRtg'] += adj_v['def']
    
    # Cálculo de Ritmo
    proj_pace = (s_l['Pace'] + s_v['Pace']) / 2
    
    # Cálculo de Eficiencia Cruzada
    eff_l = (s_l['ORtg'] * s_v['DRtg']) / league_avg
    eff_v = (s_v['ORtg'] * s_l['DRtg']) / league_avg
    
    # Conversión a Puntos + Ventaja Local
    pts_l = (eff_l * proj_pace / 100) + hca
    pts_v = (eff_v * proj_pace / 100)
    
    return round(pts_l, 1), round(pts_v, 1), round(proj_pace, 1)

# --- UI ---
st.title("🏀 NBA Predictive Engine: Edición Profesional")
stats = get_nba_stats()

if stats is not None:
    # --- SIDEBAR: CONFIGURACIÓN GLOBAL ---
    st.sidebar.header("Configuración Global")
    hca = st.sidebar.slider("Ventaja Local (Puntos)", 0.0, 6.0, 3.0)
    lg_avg = st.sidebar.number_input("Media Eficiencia Liga", value=115.0)

    # --- SELECCIÓN DE EQUIPOS Y AJUSTES DE BAJAS ---
    col_l, col_v = st.columns(2)
    
    with col_l:
        st.subheader(f"🏠 Local")
        home_team = st.selectbox("Equipo Local", stats.index.tolist())
        st.info("Ajuste por Bajas (Local)")
        off_adj_l = st.slider("Impacto Ofensivo (Puntos)", -15.0, 5.0, 0.0, key="ol")
        def_adj_l = st.slider("Impacto Defensivo (Puntos)", -5.0, 15.0, 0.0, key="dl")
        # Nota: En defensa, un número positivo significa que el equipo defiende PEOR (permite más puntos).

    with col_v:
        st.subheader(f"🚀 Visitante")
        away_team = st.selectbox("Equipo Visitante", stats.index.tolist(), index=1)
        st.info("Ajuste por Bajas (Visitante)")
        off_adj_v = st.slider("Impacto Ofensivo (Puntos)", -15.0, 5.0, 0.0, key="ov")
        def_adj_v = st.slider("Impacto Defensivo (Puntos)", -5.0, 15.0, 0.0, key="dv")

    # --- MERCADO DE VEGAS ---
    st.divider()
    m_col1, m_col2 = st.columns(2)
    v_line = m_col1.number_input("Línea O/U Vegas", value=220.0)
    v_spread = m_col2.number_input("Spread Vegas (Local)", value=-4.5)

    if st.button("CALCULAR PREDICCIÓN CON AJUSTES"):
        adj_l = {'off': off_adj_l, 'def': def_adj_l}
        adj_v = {'off': off_adj_v, 'def': def_adj_v}
        
        p_l, p_v, p_pace = run_math_engine(home_team, away_team, stats, hca, adj_l, adj_v, lg_avg)
        total_p = p_l + p_v
        
        # Mostrar Resultados
        res1, res2, res3 = st.columns(3)
        res1.metric(f"Proyección {home_team}", p_l)
        res2.metric(f"Proyección {away_team}", p_v)
        res3.metric("Total Proyectado", total_p)
        
        # Lógica de Valor
        diff_total = total_p - v_line
        if abs(diff_total) >= 3.5:
            st.success(f"🔥 EDGE DETECTADO: {diff_total:+.1f} pts vs Vegas en el TOTAL.")
        
        diff_spread = (p_l - p_v) + v_spread
        if abs(diff_spread) >= 2.0:
            st.success(f"🎯 EDGE EN SPREAD: {diff_spread:+.1f} pts de ventaja.")