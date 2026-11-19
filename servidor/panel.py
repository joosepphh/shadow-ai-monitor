import sqlite3, time
import pandas as pd
import streamlit as st
from pathlib import Path
from sensibles import analizar, resumen_admin

DB = Path(__file__).resolve().parent.parent / "shadowai.db"
st.set_page_config(page_title="Shadow AI Monitor", layout="wide")
st.title("🛡️ Monitor de Shadow AI")

con = sqlite3.connect(DB)
reg = pd.read_sql("SELECT * FROM registros ORDER BY hora DESC", con)
ale = pd.read_sql("SELECT * FROM alertas ORDER BY hora DESC", con)
con.close()

c1, c2, c3 = st.columns(3)
c1.metric("Herramientas detectadas", reg["herramienta"].nunique() if not reg.empty else 0)
c2.metric("Usuarios", reg["usuario"].nunique() if not reg.empty else 0)
c3.metric("Alertas", len(ale))

def pintar(fila):
    color = "background-color: #ffb3b3" if fila["riesgo"] == "no_autorizada" else ""
    return [color] * len(fila)

st.subheader("Herramientas de IA detectadas")
if not reg.empty:
    st.dataframe(reg.style.apply(pintar, axis=1), use_container_width=True)
st.subheader("Alertas")
st.dataframe(ale, use_container_width=True)

st.subheader("Prueba de datos sensibles")
texto = st.text_area("Pega un texto de prueba (usa datos falsos)")
if st.button("Analizar") and texto:
    res = analizar(texto)
    if res["sensible"]:
        st.error(f"⚠️ Sensible. Reglas: {res['reglas']} | {res['contexto'].get('explicacion')}")
    else:
        st.success("No se detectó información sensible")

st.subheader("Resumen para el administrador")
if st.button("Generar resumen") and not reg.empty:
    no_aut = reg[reg["riesgo"] == "no_autorizada"]["herramienta"].unique().tolist()
    st.write(resumen_admin(len(ale), no_aut, reg["usuario"].unique().tolist()))

# Refresco automático opcional (al final, para no borrar lo que se escribe)
if st.checkbox("Actualizar automáticamente cada 5 s"):
    time.sleep(5)
    st.rerun()
