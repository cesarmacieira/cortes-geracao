"""Configuração única do piloto: fontes, datas de corte e parâmetros."""
from pathlib import Path

RAIZ = Path(__file__).parent
BRUTOS = RAIZ / "data" / "brutos"
PROCESSADOS = RAIZ / "data" / "processados"
MODELOS = RAIZ / "modelos"
RELATORIOS = RAIZ / "relatorios"
DADOS_APP = RAIZ / "dados_app"

CKAN = "https://dados.ons.org.br/api/3/action/package_show?id="
HOST_DADOS = "https://ons-aws-prod-opendata.s3.amazonaws.com/dataset/"
# A programação diária usada como entrada só existe a partir desta data
INICIO = "2024-10-01"
CONJUNTOS = {
    "eolica": "restricao_coff_eolica_usi",
    "solar": "restricao_coff_fotovoltaica",
    "previsao": "programacao_x_previsao",
    "programacao": "programacao_diaria",
    "cmo": "cmo-semi-horario",
    "local": "fator-capacidade-2",       # latitude e longitude das usinas
}
