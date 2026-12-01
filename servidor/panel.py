import sqlite3
import altair as alt
import pandas as pd
import streamlit as st
from pathlib import Path
from sensibles import analizar, resumen_admin

DB = Path(__file__).resolve().parent.parent / "shadowai.db"
st.set_page_config(page_title="Detector de Shadow AI", layout="wide", initial_sidebar_state="collapsed")

# ---------- Estilo oscuro / azul "shadow", igual al de las diapositivas ----------
st.markdown("""
<style>
.stApp { background: linear-gradient(160deg, #07090D 0%, #0D1320 100%); }
h1, h2, h3 { font-family: 'Georgia', serif; }
.eyebrow { font-size: 14px; font-weight: 600; letter-spacing: 2px; color: #5AA2FF; margin-bottom: 4px; }

/* tarjeta generica para secciones */
.card { background: #121A2A; border-radius: 16px; padding: 24px 28px; box-shadow: 0 0 0 1px #22314D; margin-bottom: 20px; }
div[data-testid="stMetric"] {
    background: #121A2A; border-radius: 16px; padding: 18px 20px;
    box-shadow: 0 0 0 1px #22314D, 0 8px 24px rgba(90,162,255,0.10);
}

/* chip de riesgo dentro de la tabla de texto */
.chip { display:inline-block; padding: 4px 14px; border-radius: 999px; font-size: 14px; font-weight: 600; }
.chip-rojo { background: rgba(255,90,90,0.15); color: #FF8A8A; box-shadow: 0 0 0 1px rgba(255,90,90,0.4); }
.chip-verde { background: rgba(90,255,160,0.12); color: #7CFFB2; box-shadow: 0 0 0 1px rgba(90,255,160,0.35); }
</style>
""", unsafe_allow_html=True)

st.markdown('<p class="eyebrow">DETECTOR DE SHADOW AI</p>', unsafe_allow_html=True)
st.title("Panel de monitoreo")

col_a, col_b = st.columns([5, 1])
with col_b:
    auto = st.checkbox("Auto-actualizar", value=True)


# ---------- Datos (se refresca solo cada 5s si "auto" esta activo) ----------
@st.fragment(run_every=5 if auto else None)
def seccion_datos():
    try:
        con = sqlite3.connect(DB)
        reg = pd.read_sql("SELECT * FROM registros ORDER BY hora DESC", con)
        ale = pd.read_sql("SELECT * FROM alertas ORDER BY hora DESC", con)
        con.close()
    except Exception:
        st.info("Todavía no hay datos. Arranca motor.py y navega a un sitio de IA desde la VM.")
        return None, None

    c1, c2, c3 = st.columns(3)
    c1.metric("Herramientas detectadas", reg["herramienta"].nunique() if not reg.empty else 0)
    c2.metric("Usuarios", reg["usuario"].nunique() if not reg.empty else 0)
    c3.metric("Alertas", len(ale))

    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.subheader("Herramientas de IA detectadas")
    if reg.empty:
        st.caption("Sin eventos todavía.")
    else:
        vista = reg.copy()
        vista["riesgo"] = vista["riesgo"].map({"no_autorizada": "🔴 No autorizada", "permitida": "🟢 Permitida"}).fillna(vista["riesgo"])
        st.dataframe(
            vista[["hora", "usuario", "herramienta", "categoria", "riesgo", "origen"]],
            width='stretch', hide_index=True,
        )
    st.markdown('</div>', unsafe_allow_html=True)

    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.subheader("Alertas")
    if ale.empty:
        st.caption("Sin alertas todavía.")
    else:
        st.dataframe(ale[["hora", "usuario", "detalle"]], width='stretch', hide_index=True)
    st.markdown('</div>', unsafe_allow_html=True)

    if not reg.empty and reg["herramienta"].nunique() > 1:
        st.markdown('<div class="card">', unsafe_allow_html=True)
        st.subheader("Herramientas más usadas")
        conteo = reg["herramienta"].value_counts().reset_index()
        conteo.columns = ["herramienta", "veces"]
        eje = alt.Axis(labelColor="#A9B4C6", titleColor="#A9B4C6", domainColor="#22314D", tickColor="#22314D")
        chart = (
            alt.Chart(conteo)
            .mark_bar(color="#5AA2FF", cornerRadiusTopLeft=6, cornerRadiusTopRight=6)
            .encode(x=alt.X("herramienta:N", sort="-y", title=None, axis=eje),
                    y=alt.Y("veces:Q", title=None, axis=eje))
            .properties(background="transparent", height=260)
            .configure_view(strokeWidth=0)
        )
        st.altair_chart(chart, use_container_width=True)
        st.markdown('</div>', unsafe_allow_html=True)

    return reg, ale


reg, ale = seccion_datos()

# ---------- Prueba de datos sensibles ----------
st.markdown('<div class="card">', unsafe_allow_html=True)
st.subheader("Probar detección de datos sensibles")
st.caption("Esto simula lo que la IA haría si tuviera el texto que alguien pegó en una herramienta de IA. "
           "El historial del navegador no muestra ese texto, por eso se prueba aquí aparte.")
texto = st.text_area("Pega un texto de prueba (usa datos falsos)", label_visibility="collapsed",
                      placeholder="Pega aquí un texto de prueba (datos falsos)...")
if st.button("Analizar") and texto:
    st.session_state["analisis"] = analizar(texto)

if "analisis" in st.session_state:
    res = st.session_state["analisis"]
    if res["sensible"]:
        st.markdown(f'<span class="chip chip-rojo">⚠ Sensible</span> &nbsp; {", ".join(res["reglas"]) or res["contexto"].get("explicacion", "")}',
                     unsafe_allow_html=True)
    else:
        st.markdown('<span class="chip chip-verde">✓ Sin datos sensibles</span>', unsafe_allow_html=True)
st.markdown('</div>', unsafe_allow_html=True)

# ---------- Resumen para el administrador ----------
st.markdown('<div class="card">', unsafe_allow_html=True)
st.subheader("Resumen para el administrador")
if st.button("Generar resumen") and reg is not None and not reg.empty:
    no_aut = reg[reg["riesgo"] == "no_autorizada"]["herramienta"].unique().tolist()
    with st.spinner("Generando resumen con Ollama..."):
        st.session_state["resumen"] = resumen_admin(len(ale), no_aut, reg["usuario"].unique().tolist())
if "resumen" in st.session_state:
    st.write(st.session_state["resumen"])
st.markdown('</div>', unsafe_allow_html=True)