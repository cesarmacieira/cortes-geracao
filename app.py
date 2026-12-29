"""App do piloto: alerta das horas de corte de geração no dia seguinte e estudo de bateria.

Rodar:  streamlit run app.py
"""
import streamlit as st

from estilo import CSS, rodape

st.set_page_config(page_title="Cortes de geração", page_icon="⚡", layout="wide")
st.html(CSS)
pagina = st.navigation([
    # menu no alto; a barra lateral fica para os filtros
    st.Page("paginas/alerta.py", title="Alerta e bateria", icon=":material/bolt:", default=True),
    st.Page("paginas/panorama.py", title="Panorama dos cortes", icon=":material/map:"),
    st.Page("paginas/como_funciona.py", title="Como funciona", icon=":material/help:"),
    st.Page("paginas/documentacao.py", title="Documentação técnica", icon=":material/description:"),
], position="top")
pagina.run()
rodape()
