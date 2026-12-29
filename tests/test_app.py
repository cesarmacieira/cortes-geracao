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
