"""App do piloto: alerta das horas de corte de geração no dia seguinte e estudo de bateria.

Rodar:  streamlit run app.py
"""
import streamlit as st

from estilo import CSS, MARCA, SIMBOLO, rodape

st.set_page_config(page_title="Cortes de geração", page_icon="⚡", layout="wide")
st.html(CSS)
st.logo(MARCA, size="large", icon_image=SIMBOLO)
paginas = [
    st.Page("paginas/alerta.py", title="Alerta e bateria", icon=":material/bolt:", default=True),
    st.Page("paginas/panorama.py", title="Panorama dos cortes", icon=":material/map:"),
    st.Page("paginas/como_funciona.py", title="Como funciona", icon=":material/help:"),
    st.Page("paginas/documentacao.py", title="Documentação técnica", icon=":material/description:"),
]
pagina_atual = st.navigation(paginas, position="sidebar", expanded=True)
with st.container(key="atalhos", horizontal=True, gap="small"):
    st.page_link(paginas[0], label="Alerta e bateria", width="stretch")
    st.page_link(paginas[1], label="Panorama", width="stretch")
    st.page_link(paginas[2], label="Como funciona", width="stretch")
    st.page_link(paginas[3], label="Documentação", width="stretch")
# Preserva os filtros quando a página atual não renderiza esses widgets.
for chave in ("operador", "fonte", "usina", "limiar", "duracao", "pan_periodo", "pan_fonte", "pan_estado"):
    if chave in st.session_state:
        st.session_state[chave] = st.session_state[chave]
pagina_atual.run()
rodape()
