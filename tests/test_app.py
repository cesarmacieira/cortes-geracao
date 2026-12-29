from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

RAIZ = Path(__file__).parents[1]


@pytest.mark.skipif(not (RAIZ / "dados_app" / "teste.parquet").exists(), reason="rode a etapa 04 antes")
def test_app_abre_e_responde_aos_filtros():
    app = AppTest.from_file(str(RAIZ / "app.py"), default_timeout=60).run()
    assert not app.exception
    for op in app.sidebar.selectbox[0].options[1:6]:
        app.sidebar.selectbox[0].select(op).run()
        assert not app.exception, op
    app.sidebar.selectbox[0].select("Todos")
    app.sidebar.selectbox[1].select("Solar").run()
    app.slider[0].set_value(8).run()
    assert not app.exception


@pytest.mark.skipif(not (RAIZ / "dados_app" / "mensal.parquet").exists(), reason="rode a etapa 04 antes")
def test_paginas_abrem_e_a_tabela_do_panorama_tem_porcentagens_validas():
    app = AppTest.from_file(str(RAIZ / "app.py"), default_timeout=60).run()
    app.switch_page("paginas/panorama.py").run()
    assert not app.exception
    t = app.dataframe[0].value
    for c in ("% da geração possível", "% das horas com corte"):
        assert t[c].dropna().between(0, 100).all(), c
    assert t["% das horas com corte"].max() > 20     # 100 x horas já estourou os 16 bits do arquivo
    app.switch_page("paginas/como_funciona.py").run()
    assert not app.exception
    app.switch_page("paginas/documentacao.py").run()
    for secao in app.selectbox[0].options:
        app.selectbox[0].select(secao).run()
        assert not app.exception, secao


def test_documentacao_nao_tem_referencia_cruzada_perdida():
    import re

    from documentacao.conteudo import APENDICES, SECOES, texto
    for _, blocos in [*SECOES, *APENDICES]:
        for b in blocos:
            for t in (b[1] if b[0] == "lista" else [b[1]] if b[0] == "p" else []):
                assert not re.search(r"\{[TQFE]:", texto(t)), t
