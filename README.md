# Alerta de horas de corte de geração eólica e solar e estudo de armazenamento em baterias

César Macieira, 2026

- **Aplicativo:** <https://cortes-geracao.streamlit.app>
- **Relatório técnico:** [PDF](documentacao/relatorio_tecnico.pdf) e [Word](documentacao/relatorio_tecnico.docx)

## Resumo

Este relatório descreve um piloto que avisa, na véspera, em que horas o Operador Nacional do Sistema Elétrico (ONS) deve limitar a geração de cada usina eólica ou solar, e que estima quanto da energia cortada uma bateria recuperaria. Foram usados dados abertos do ONS, de outubro de 2024 a dezembro de 2026, com 4,3 milhões de registros horários de 267 usinas ou conjuntos, e previsões públicas do tempo. O método estima a geração possível de cada usina e, com ela e a programação do ONS, calcula a chance de corte em cada hora por árvores de decisão com reforço de gradiente. A medição final cobriu 149 dias de agosto a dezembro de 2026, fora do treino. O alerta avisou 94% das horas com corte, e 68% dos avisos se confirmaram: cerca de três em cada dez são alarmes falsos. Em dezembro foram quatro em cada dez. A média dos sete dias anteriores avisou 85%, e a programação do ONS, 61%. A energia cortada por usina e dia tem erro de 45% e não deve ser usada como promessa. Na simulação com cortes já medidos, baterias com 20% da potência de cada usina e quatro horas de duração devolveriam 26% da energia cortada. Conclui-se que o piloto serve como alerta de horas de corte e como estudo inicial de baterias, e que o próximo ganho depende de dados da própria usina.

**Palavras-chave:** corte de geração; energia eólica; energia solar; previsão; armazenamento de energia.

## Sumário

1. [Introdução](#1-introdução)
2. [Dados e fontes](#2-dados-e-fontes)
3. [Método e validação](#3-método-e-validação)
4. [Resultados](#4-resultados)
5. [Limitações](#5-limitações)
6. [Como usar e reproduzir](#6-como-usar-e-reproduzir)
7. [Organização do repositório](#7-organização-do-repositório)
8. [Referências](#referências)

## 1 Introdução

O ONS às vezes manda usinas eólicas e solares gerarem menos do que poderiam. Este projeto avisa, na véspera, em que horas isso deve acontecer em cada usina, e simula quanto uma bateria recuperaria da energia cortada.

**O que dá para apresentar**

- **Alerta de horas de corte.** O modelo avisa 94% das horas com corte. Cerca de 3 em cada 10 avisos são alarmes falsos; em dezembro de 2026 foram 4 em cada 10.
- **Estudo de bateria.** Usa os cortes que já aconteceram, então o erro de previsão não entra na conta.

**O que não prometer:** quanta energia cada usina vai perder no dia. Essa estimativa erra 45%: a cada 100 MWh cortados, erra em média 45 para mais ou para menos.
No aplicativo ela fica só na aba "Detalhes: energia", com o erro escrito.

O aplicativo tem quatro páginas: alerta e bateria, panorama dos cortes, como funciona e documentação técnica.

## 2 Dados e fontes

Os dados do setor elétrico são do [portal de dados abertos do ONS](https://dados.ons.org.br), com licença Creative Commons Atribuição (CC BY), que permite uso
comercial com citação da fonte.

**Quadro 1 – Conjuntos de dados do ONS**

| Conjunto | Uso |
|---|---|
| [Cortes eólicos](https://dados.ons.org.br/dataset/restricao_coff_eolica_usi) e [solares](https://dados.ons.org.br/dataset/restricao_coff_fotovoltaica) | O que prever, histórico e bateria |
| [Programado x previsto](https://dados.ons.org.br/dataset/programacao_x_previsao) e [programação diária](https://dados.ons.org.br/dataset/programacao_diaria) | Entradas do dia seguinte |
| [Fator de capacidade](https://dados.ons.org.br/dataset/fator-capacidade-2) | Latitude e longitude das usinas |
| [CMO semi-horário](https://dados.ons.org.br/dataset/cmo-semi-horario) | Referência de preço da bateria |

Fonte: elaboração própria.

A previsão do tempo vem do [GFS, da NOAA](https://registry.opendata.aws/noaa-gfs-bdp-pds/), de domínio público, e do
[IFS e AIFS, do ECMWF](https://www.ecmwf.int/en/forecasts/datasets/open-data), com licença CC BY 4.0. Os dois permitem uso comercial; o ECMWF pede citação.

A perda é a "geração não realizada apurada final" do ONS. Novembro de 2026 soma 2,81 TWh.

## 3 Método e validação

### 3.1 Previsão dos cortes

A previsão é feita na noite da véspera (D-1), depois que o ONS publica a programação do dia D.

1. **Entradas:** programação e previsão de geração do ONS para o dia D, previsão do tempo emitida em D-1 e cortes medidos até D-2, porque os de D-1 só saem na
   manhã seguinte. Um teste automático confirma que nenhuma entrada usa medição posterior a D-2.
2. **Validação, dezembro de 2025 a julho de 2026:** escolhe entradas, ajustes e limiar de aviso, em três períodos, cada um só com o passado.
3. **Teste, agosto a dezembro de 2026:** no começo de cada mês, o modelo é refeito com o passado e prevê o mês. Nada é ajustado aqui.

O modelo de cortes não usa o código da usina, então serve para usina nova. O de geração possível usa esse código e, em usina nova, apoia-se só nas outras entradas. Na versão 2, sem a programação do ONS, o AP na validação caía de 0,76 para 0,66.

A data de publicação no servidor do ONS confirma que a programação saiu antes do dia em 141 dos 149 dias do teste. Só com
esses dias, o resultado é praticamente igual (precisão 68%, recall 94%). Em dias mais antigos do treino, há arquivos
republicados depois, e não dá para provar que o conteúdo é o da véspera.

O código da usina na previsão do ONS é diferente do código na base de cortes. O projeto liga os dois comparando a geração programada,
que aparece nas duas bases, e só aceita séries iguais em pelo menos 98% dos horários. Faltou ligação ou previsão em 3,8% das linhas.

### 3.2 Simulação da bateria

- Carrega só com energia que seria cortada. Descarrega assim que o ONS deixa de limitar a usina.
- A injeção nunca passa da maior geração horária da usina nos 12 meses, usada como limite da conexão.
- A eficiência de 85%, o prazo e o custo de capital são hipóteses e podem ser trocados no app.
- O preço inicial é o custo marginal de operação (CMO) do ONS nas horas de entrega. Não é o preço de contrato nem o PLD.
- A simulação usa cortes medidos, não a previsão. Ela não estima o efeito de muitas baterias juntas sobre a rede.

## 4 Resultados

### 4.1 Medição no teste

Teste de 1º de agosto a 27 de dezembro de 2026: 149 dias, 244 usinas ou conjuntos, 837 mil horas.
Corte relevante é a hora com perda de pelo menos 5% da capacidade da usina.

**Tabela 1 – Acerto do modelo e das alternativas no teste**

| Previsão | Precisão | Recall | AP | Erro da energia por usina e dia | Erro no total do país por dia |
|---|---|---|---|---|---|
| **Modelo, versão 4** | 68% (IC 95% 64% a 71%) | 94% (92% a 95%) | 0,89 | 45% (41% a 49%) | 20% |
| Modelo, versão 3 | 69% | 92% | 0,88 | 46% | 22% |
| Modelo, versão 2 | 71% | 88% | 0,86 | 49% | 24% |
| Modelo, versão 1 | 67% | 90% | 0,86 | 53% | 27% |
| Média dos últimos 7 dias | 62% | 85% | 0,73 | 73% | 53% |
| Corte já embutido na programação do ONS | 73% | 61% | 0,66 | 67% | 42% |
| Repetir o último dia medido | 65% | 65% | 0,61 | 87% | 63% |

Fonte: elaboração própria, com dados do ONS (2026).

- Precisão: dos avisos dados, quantos viraram corte. Recall: das horas com corte, quantas foram avisadas.
- Erro da energia: soma dos erros absolutos dividida pela energia cortada.
- O modelo previu 5% de energia cortada a mais no período. Por mês, o desvio foi de −8% a +28%.
- O ONS revisou os cortes do fim de dezembro no meio do trabalho. As quatro versões foram medidas de novo contra os mesmos cortes.

O teste já foi medido nas quatro versões. A prova mais limpa será a dos próximos meses, que a atualização diária registra no aplicativo.

### 4.2 Baterias

De 28/12/2025 a 27/12/2026, as usinas da base perderam 28,7 TWh. Com uma bateria em cada usina, de 20% da
potência e 4 horas, 26% dessa energia seria entregue depois. Com 50% da potência e 4 horas, 47%.
O resultado muda muito entre usinas: onde o corte dura o dia todo, a bateria enche e não tem quando descarregar.

### 4.3 Mudanças da versão 3 para a 4

- Entraram mais duas previsões do tempo: GFS das 18 UTC, mais recente, e AIFS, do ECMWF. São cinco no total. Entre dezembro de 2025
  e julho de 2026, o erro da geração estimada por usina e dia caiu de 17,0% para 16,0% na eólica e de 18,4% para 17,5% na solar.
- A correção pelos erros recentes ficou mais rápida: antes, os últimos 56 dias tinham o mesmo peso; agora o peso cai pela metade a cada 14 dias.
- No teste, o erro por usina e dia caiu 1 ponto (IC 95% 0,4 a 1,7), e o do país, 1,7 ponto (0,4 a 3,0). O ganho é pequeno, mas dificilmente é acaso.
- O limiar de aviso foi de 26% para 23%: o modelo avisa 1,5 ponto a mais das horas com corte e acerta 1,4 ponto a menos nos avisos.
- A versão 3 já tinha trocado a versão 2 por três previsões do tempo e baixado o erro por usina e dia de 49% para 46%.

### 4.4 Dezembro de 2026, o pior mês

O erro por usina e dia em dezembro foi de 54% na versão 2, 57% na 3 e 56% na 4, com 28% de energia prevista a mais. A versão 4 não resolveu dezembro. O que a investigação mostrou:

- O exagero se concentrou de 10 a 16/12, quando os cortes caíram para 1 a 20 GWh em alguns dias úteis (das 8h às 16h) e o modelo esperava 34 a 73.
- Nos dias de maior exagero, houve menos vento ou menos sol do que o previsto na véspera. O erro de vento e sol, com o de carga, acompanha cerca de 65% da
  variação do erro de um dia para outro em dezembro. Ele não explica a maior parte do excesso médio do mês, cuja causa segue desconhecida.
- A correção de nível lenta pesou pouco: na versão 3, o excesso era de 27% com ela e de 24% sem ela.
- Dezembro também teve menos corte por dia, e o mesmo erro em energia vira uma porcentagem maior.

### 4.5 Alternativas testadas

Tudo foi escolhido só em meses anteriores ao teste. A Tabela 2 traz a rodada da versão 4, com três origens de treino.

**Tabela 2 – Erro da energia por usina e dia na validação, rodada da versão 4, dez. 2025 a jul. 2026**

| Tentativa | Erro por usina e dia | Erro no país | Decisão |
|---|---|---|---|
| Versão 3 | 61,4% | 30,8% | ponto de partida |
| Correção de nível mais rápida | 59,8% | 29,6% | usada |
| Correção rápida e cinco previsões do tempo | 59,0% | 28,5% | **versão 4** (queda de 1,0 a 4,3 pontos por usina, IC 95%) |
| Sexta previsão do tempo (média do GEFS, 31 simulações) | geração estimada igual | | sem ganho |
| Mistura com LightGBM | 58,6% | 28,5% | ganho pequeno demais para mais uma dependência |

Fonte: elaboração própria, com dados do ONS (2026).

Também foram testados, numa triagem com LightGBM, e não trouxeram ganho firme: balanço diário do DESSEM, CMO do dia seguinte, reservatórios, vazões e água
vertida, carga e geração medidas até D-2, sol sobre as cidades (geração distribuída), todos eles juntos, e um segundo modelo refeito toda semana só com os
erros recentes. De mais de 50 formas de corrigir o nível, por usina, região, fonte ou tipo de dia, nenhuma superou com folga a escolhida.

A Tabela 3 traz a rodada da versão 3. Os números não se comparam com os da Tabela 2, porque o período e o início da correção são outros.

**Tabela 3 – Erro da energia por usina e dia na validação, rodada da versão 3, abr. a jul. 2026**

| Tentativa | Erro | Decisão |
|---|---|---|
| Versão 2 | 62,7% | ponto de partida |
| Médias de vários modelos, árvores maiores ou menores, retreino mensal | 62% a 63% | sem ganho relevante |
| Previsão do tempo, duas rodadas | 57,8% | |
| Previsão do tempo, três rodadas | 57,2% | usada |
| Com correção de nível e árvores maiores | 57,5% | versão 3: viés de −16% para −4% e erro do país de 28% para 27% |
| Motivo detalhado do corte (linha que limitou), com duas rodadas | 58,3% | sem ganho |
| LightGBM e CatBoost, com duas rodadas | 58,1% e 57,8% | mesmo patamar |
| Prever a parte cortada da geração possível | 58,7% | pior |
| Fluxos entre regiões, balanço por região, peso para dados recentes | sem ganho sobre a versão 2 | descartados |
| *Teto:* vento e sol medidos, sem erro de previsão | 50,3% | impossível na véspera |
| *Com dado do cliente:* corte da própria usina na véspera, até as 18h | 55,1% | não está no app |

Fonte: elaboração própria, com dados do ONS (2026).

Algoritmos diferentes param no mesmo ponto. O que falta é informação que não é pública na véspera: o vento que vai de fato
ocorrer, o corte de ontem e as decisões do ONS no próprio dia. Conferido em 28/12/2026: a atualização das 19h do ONS não traz os cortes do dia.

## 5 Limitações

- Cerca de três em cada dez avisos são alarmes falsos. O aviso serve para planejar a operação do dia.
- A energia prevista por usina erra 45% e não serve para liquidar contrato nem para prometer uma perda ao cliente.
- O ONS revisa os cortes depois de publicar. As medidas usam a versão baixada em 29/12/2026.
- Falhas de linha e decisões do próprio dia não aparecem na programação da véspera.
- Mudanças de regra, linhas novas e usinas novas exigem treinar de novo.
- **O próximo passo, com um cliente, é usar o corte da véspera da própria usina.** O ONS só publica o corte de ontem na manhã seguinte, mas a usina já o conhece. Na validação da versão 3,
  incluir o corte da véspera até as 18h baixou o erro por usina e dia de 57,5% para 55,1% e o do país de 27% para 25%. O app ainda não usa esse dado.

## 6 Como usar e reproduzir

### 6.1 Abrir o aplicativo

Com Python 3.12, na pasta do projeto:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

O aplicativo só lê `dados_app/`, `relatorios/` e `documentacao/`.

### 6.2 Refazer ou atualizar

É preciso instalar `requirements-treino.txt`. Não é necessário ter GPU.

**Quadro 2 – Etapas do projeto**

| Etapa | Comando | O que faz |
|---|---|---|
| Dia a dia | `python atualizar.py` | Baixa o que há de novo, refaz a base e prevê o próximo dia (cerca de 4 min) |
| 1 | `python 01_obter_dados.py --atualizar` | Baixa cerca de 400 MB do ONS e registra versão e SHA-256 |
| 1b | `python 01b_obter_tempo.py` | Baixa as previsões do tempo desde 2024, só o recorte do Brasil (cerca de 1,2 GB guardado, 1 a 2 h) |
| 2 | `python 02_preparar_dados.py` | Monta a base horária, com 4,3 milhões de linhas |
| 3 | `python 03_treinar.py` | Mede na validação e escolhe o limiar (cerca de 15 min; continua de onde parou) |
| 4 | `python 04_avaliar.py` | Mede no teste, treina o modelo final e gera os dados do app (cerca de 40 min; continua de onde parou) |
| 5 | `python 05_simular_bateria.py` | Simula baterias em todas as usinas |
| 6 | `python 06_gerar_relatorio.py` | Monta as figuras e o relatório técnico em Word e PDF (precisa do Microsoft Word) |
| Testes | `python -m pytest tests` | Bateria, métricas, app, atualização diária e proteção contra uso de dado futuro |

Fonte: elaboração própria.

Para prever o dia seguinte, basta `python atualizar.py`, à noite, depois das 21h. O ONS costuma publicar a programação por volta das 20h.
O comando treina de novo sozinho quando o modelo passa de 31 dias, e os dias já medidos entram na aba "Avisos e cortes medidos".
As etapas 1 a 6 só são necessárias para refazer o estudo todo.

### 6.3 Publicar no Streamlit Community Cloud

1. Em [share.streamlit.io](https://share.streamlit.io), entre com a conta do GitHub dona do repositório e clique em **Create app**.
2. Escolha o repositório, o branch `main` e o arquivo `app.py`. Em **Advanced settings**, escolha Python 3.12. O app não precisa de senha nem de chave.
3. Para trazer uma previsão nova para o app publicado, rode `python atualizar.py` no computador, faça commit de `dados_app/` e envie. O app se atualiza sozinho.
   Cada envio soma até 12 MB ao histórico do repositório, então prefira atualizar só quando for apresentar.

Os dados brutos (`data/`) e o modelo treinado ficam fora do repositório. As etapas 01 a 04 refazem os dois.

## 7 Organização do repositório

**Quadro 3 – Pastas e arquivos principais**

| Caminho | Conteúdo |
|---|---|
| `app.py`, `paginas/` | Aplicativo e suas quatro páginas |
| `estilo.py`, `comum.py`, `.streamlit/` | Identidade visual, leitura dos dados e formatos |
| `cortes/` | Preparação, modelos, medidas, bateria e gravação dos dados do aplicativo |
| `01_` a `06_`, `atualizar.py` | Etapas do estudo e atualização diária |
| `documentacao/` | Texto, figuras e relatório técnico em Word e PDF |
| `dados_app/`, `relatorios/` | Dados e medidas que o aplicativo lê |
| `tests/` | Testes automáticos |

Fonte: elaboração própria.

## Referências

AGÊNCIA NACIONAL DE ENERGIA ELÉTRICA (Brasil). **Resolução Normativa ANEEL nº 1.073, de 12 de setembro de 2023**. Altera a Resolução Normativa ANEEL nº 1.030, de 26 de julho de 2022, que estabelece, dentre outros, os procedimentos e critérios para apuração e pagamento de restrição de operação por *constrained-off*. Brasília, DF: ANEEL, 2023. Disponível em: https://www.lex.com.br/resolucao-normativa-aneel-no-1-073-de-12-de-setembro-de-2023/. Acesso em: 29 dez. 2026.

AGÊNCIA NACIONAL DE ENERGIA ELÉTRICA (Brasil). **Resolução Normativa ANEEL nº 1.170, de 6 de outubro de 2026**. Estabelece critérios para redução ou limitação de geração de usinas despachadas centralizadamente e usinas ou conjuntos de usinas considerados na programação da operação pelo Operador Nacional do Sistema Elétrico – ONS. Brasília, DF: ANEEL, 2026. Disponível em: https://www.lex.com.br/resolucao-normativa-aneel-no-1-170-de-6-de-outubro-de-2026/. Acesso em: 29 dez. 2026.

ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. **ABNT NBR 10719**: informação e documentação: relatório técnico e/ou científico: apresentação. Rio de Janeiro: ABNT, 2025.

EFRON, B.; TIBSHIRANI, R. Bootstrap methods for standard errors, confidence intervals, and other measures of statistical accuracy. **Statistical Science**, v. 1, n. 1, p. 54-75, 1986. DOI: https://doi.org/10.1214/ss/1177013815.

EUROPEAN CENTRE FOR MEDIUM-RANGE WEATHER FORECASTS. **Open data**. Reading: ECMWF, 2026. Conjunto de dados. Disponível em: https://www.ecmwf.int/en/forecasts/datasets/open-data. Acesso em: 29 dez. 2026.

FRIEDMAN, J. H. Greedy function approximation: a gradient boosting machine. **The Annals of Statistics**, v. 29, n. 5, p. 1189-1232, 2001. DOI: https://doi.org/10.1214/aos/1013203451.

HYNDMAN, R. J.; KOEHLER, A. B. Another look at measures of forecast accuracy. **International Journal of Forecasting**, v. 22, n. 4, p. 679-688, 2006. DOI: https://doi.org/10.1016/j.ijforecast.2006.03.001.

KE, G. *et al*. LightGBM: a highly efficient gradient boosting decision tree. **Advances in Neural Information Processing Systems**, v. 30, 2017. Disponível em: https://proceedings.neurips.cc/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html. Acesso em: 29 dez. 2026.

KÜNSCH, H. R. The jackknife and the bootstrap for general stationary observations. **The Annals of Statistics**, v. 17, n. 3, p. 1217-1241, 1989. DOI: https://doi.org/10.1214/aos/1176347265.

LANG, S. *et al*. **AIFS**: ECMWF’s data-driven forecasting system. [S. l.]: arXiv, 2024. DOI: https://doi.org/10.48550/arXiv.2406.01465.

NATIONAL OCEANIC AND ATMOSPHERIC ADMINISTRATION. **NOAA Global Forecast System (GFS)**. [S. l.]: Registry of Open Data on AWS, 2026. Conjunto de dados. Disponível em: https://registry.opendata.aws/noaa-gfs-bdp-pds/. Acesso em: 29 dez. 2026.

OPERADOR NACIONAL DO SISTEMA ELÉTRICO. **CMO semi-horário**. Rio de Janeiro: ONS, 2026a. Conjunto de dados. Disponível em: https://dados.ons.org.br/dataset/cmo-semi-horario. Acesso em: 29 dez. 2026.

OPERADOR NACIONAL DO SISTEMA ELÉTRICO. **Dados de restrição de operação por constrained-off de usinas eólicas**. Rio de Janeiro: ONS, 2026b. Conjunto de dados. Disponível em: https://dados.ons.org.br/dataset/restricao_coff_eolica_usi. Acesso em: 29 dez. 2026.

OPERADOR NACIONAL DO SISTEMA ELÉTRICO. **Dados de restrição de operação por constrained-off de usinas fotovoltaicas**. Rio de Janeiro: ONS, 2026c. Conjunto de dados. Disponível em: https://dados.ons.org.br/dataset/restricao_coff_fotovoltaica. Acesso em: 29 dez. 2026.

OPERADOR NACIONAL DO SISTEMA ELÉTRICO. **Dados dos valores da previsão versus programado: eólicas e solares**. Rio de Janeiro: ONS, 2026d. Conjunto de dados. Disponível em: https://dados.ons.org.br/dataset/programacao_x_previsao. Acesso em: 29 dez. 2026.

OPERADOR NACIONAL DO SISTEMA ELÉTRICO. **Dados dos valores da programação diária**. Rio de Janeiro: ONS, 2026e. Conjunto de dados. Disponível em: https://dados.ons.org.br/dataset/programacao_diaria. Acesso em: 29 dez. 2026.

OPERADOR NACIONAL DO SISTEMA ELÉTRICO. **Fator de capacidade de geração eólica e solar**. Rio de Janeiro: ONS, 2026f. Conjunto de dados. Disponível em: https://dados.ons.org.br/dataset/fator-capacidade-2. Acesso em: 29 dez. 2026.

PEDREGOSA, F. *et al*. Scikit-learn: machine learning in Python. **Journal of Machine Learning Research**, v. 12, p. 2825-2830, 2011. Disponível em: https://jmlr.org/papers/v12/pedregosa11a.html. Acesso em: 29 dez. 2026.

SAITO, T.; REHMSMEIER, M. The precision-recall plot is more informative than the ROC plot when evaluating binary classifiers on imbalanced datasets. **PLOS ONE**, v. 10, n. 3, e0118432, 2015. DOI: https://doi.org/10.1371/journal.pone.0118432.

TASHMAN, L. J. Out-of-sample tests of forecasting accuracy: an analysis and review. **International Journal of Forecasting**, v. 16, n. 4, p. 437-450, 2000. DOI: https://doi.org/10.1016/S0169-2070(00)00065-0.
