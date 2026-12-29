# Cortes de geração eólica e solar (piloto)

Avisa, na véspera, em que horas o ONS deve limitar cada usina eólica ou solar, e simula quanto uma bateria recuperaria da energia cortada.
Usa dados abertos do ONS e previsões do tempo públicas.

**O que dá para apresentar**

- **Alerta de horas de corte.** O modelo avisa 94% das horas com corte. Cerca de 3 em cada 10 avisos são alarme falso; em dezembro de 2026 foram 4 em cada 10.
- **Estudo de bateria.** Usa os cortes que já aconteceram, então o erro de previsão não entra na conta.

**O que não prometer:** quanta energia cada usina vai perder no dia. Essa estimativa erra 45%: a cada 100 MWh cortados, erra em média 45 para mais ou para menos.
No app ela fica só na aba "Detalhes: energia", com o erro escrito.

## Resultados

Teste de 1º de agosto a 27 de dezembro de 2026: 149 dias, 244 usinas ou conjuntos, 837 mil horas.
Corte relevante é a hora com perda de pelo menos 5% da capacidade da usina.

| Previsão | Precisão | Recall | AP | Erro da energia por usina e dia | Erro no total do país por dia |
|---|---|---|---|---|---|
| **Modelo, versão 4** | 68% (IC 95% 64% a 71%) | 94% (92% a 95%) | 0,89 | 45% (41% a 49%) | 20% |
| Modelo, versão 3 | 69% | 92% | 0,88 | 46% | 22% |
| Modelo, versão 2 | 71% | 88% | 0,86 | 49% | 24% |
| Modelo, versão 1 | 67% | 90% | 0,86 | 53% | 27% |
| Média dos últimos 7 dias | 62% | 85% | 0,73 | 73% | 53% |
| Corte já embutido na programação do ONS | 73% | 61% | 0,66 | 67% | 42% |
| Repetir o último dia medido | 65% | 65% | 0,61 | 87% | 63% |

- Precisão: dos avisos dados, quantos viraram corte. Recall: das horas com corte, quantas foram avisadas.
- Erro da energia: soma dos erros absolutos dividida pela energia cortada.
- O modelo previu 5% de energia cortada a mais no período. Por mês, o desvio foi de -8% a +28%.
- O ONS revisou os cortes do fim de dezembro no meio do trabalho. As quatro versões foram medidas de novo contra os mesmos cortes.

### O que mudou da versão 3 para a 4

- Entraram mais duas previsões do tempo: GFS das 18 UTC, mais recente, e AIFS, o modelo de IA do ECMWF. São cinco no total. Entre dezembro de 2025
  e julho de 2026, o erro da geração estimada por usina e dia caiu de 17,0% para 16,0% na eólica e de 18,4% para 17,5% na solar.
- A correção pelos erros recentes ficou mais rápida: antes, os últimos 56 dias tinham o mesmo peso; agora o peso cai pela metade a cada 14 dias.
- No teste, o erro por usina e dia caiu 1 ponto (IC 95% 0,4 a 1,7), e o do país, 1,7 ponto (0,4 a 3,0). O ganho é pequeno, mas dificilmente é acaso.
- O limiar de aviso foi de 26% para 23%: o modelo avisa 1,5 ponto a mais das horas com corte e acerta 1,4 ponto a menos nos avisos.
- A versão 3 já tinha trocado a versão 2 por três previsões do tempo e baixado o erro por usina e dia de 49% para 46%.

### Dezembro continua sendo o pior mês

O erro por usina e dia em dezembro foi de 54% na versão 2, 57% na 3 e 56% na 4, com 28% de energia prevista a mais. A versão 4 não resolveu dezembro. O que a investigação mostrou:

- O exagero se concentrou de 10 a 16/12, quando os cortes caíram para 1 a 20 GWh em alguns dias úteis (das 8h às 16h) e o modelo esperava 34 a 73.
- Nos dias de maior exagero houve menos vento ou menos sol do que o previsto na véspera. O erro de vento e sol, com o de carga, acompanha cerca de 65% da
  variação do erro de um dia para outro em dezembro. Ele não explica a maior parte do excesso médio do mês, cuja causa segue desconhecida.
- A correção de nível lenta pesou pouco: na versão 3, o excesso era de 27% com ela e de 24% sem ela.
- Dezembro também teve menos corte por dia, e o mesmo erro em energia vira porcentagem maior.

### O que foi tentado e onde está o limite

Tudo foi escolhido só em meses anteriores ao teste. Rodada da versão 4, erro por usina e dia de dezembro de 2025 a julho de 2026, com três origens de treino:

| Tentativa | Erro por usina e dia | Erro no país | Decisão |
|---|---|---|---|
| Versão 3 | 61,4% | 30,8% | ponto de partida |
| Correção de nível mais rápida | 59,8% | 29,6% | usada |
| Correção rápida e cinco previsões do tempo | 59,0% | 28,5% | **versão 4** (queda de 1,0 a 4,3 pontos por usina, IC 95%) |
| Sexta previsão do tempo (média do GEFS, 31 simulações) | geração estimada igual | | sem ganho |
| Mistura com LightGBM | 58,6% | 28,5% | ganho pequeno demais para mais uma dependência |

Também foram testados, numa triagem com LightGBM, e não trouxeram ganho firme: balanço diário do DESSEM, CMO do dia seguinte, reservatórios, vazões e água
vertida, carga e geração medidas até D-2, sol sobre as cidades (geração distribuída), todos eles juntos, e um segundo modelo refeito toda semana só com os
erros recentes. De mais de 50 formas de corrigir o nível, por usina, região, fonte ou tipo de dia, nenhuma superou com folga a escolhida.

Rodada da versão 3, erro por usina e dia de abril a julho de 2026. Os números não se comparam com os de cima, porque o período e o início da correção são outros:

| Tentativa | Erro | Decisão |
|---|---|---|
| Versão 2 | 62,7% | ponto de partida |
| Médias de vários modelos, árvores maiores ou menores, retreino mensal | 62% a 63% | sem ganho relevante |
| Previsão do tempo, duas rodadas | 57,8% | |
| Previsão do tempo, três rodadas | 57,2% | usada |
| Com correção de nível e árvores maiores | 57,5% | versão 3: viés de -16% para -4% e erro do país de 28% para 27% |
| Motivo detalhado do corte (linha que limitou), com duas rodadas | 58,3% | sem ganho |
| LightGBM e CatBoost, com duas rodadas | 58,1% e 57,8% | mesmo patamar |
| Prever a parte cortada do potencial | 58,7% | pior |
| Fluxos entre regiões, balanço por região, peso para dados recentes | sem ganho sobre a versão 2 | descartados |
| *Teto:* vento e sol medidos, sem erro de previsão | 50,3% | impossível na véspera |
| *Com dado do cliente:* corte da própria usina na véspera, até as 18h | 55,1% | não está no app |

Algoritmos diferentes param no mesmo ponto. O que falta é informação que não é pública na véspera: o vento que vai de fato
ocorrer, o corte de ontem e as decisões do ONS no próprio dia. Conferido em 28/12/2026: a atualização das 19h do ONS não traz os cortes do dia.

**Bateria.** De 28/12/2025 a 27/12/2026, as usinas da base perderam 28,7 TWh. Com uma bateria em cada usina, de 20% da
potência e 4 horas, 26% dessa energia seria entregue depois. Com 50% da potência e 4 horas, 47%.
O resultado muda muito entre usinas: onde o corte dura o dia todo, a bateria enche e não tem quando descarregar.

O teste já foi medido nas quatro versões. A prova mais limpa será a dos próximos meses, que a atualização diária registra no app.
Detalhes em `relatorios/`.

## Rodar o app

Com Python 3.12, na pasta do projeto:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

O app só lê `dados_app/` e `relatorios/`.

## Refazer ou atualizar

Precisa de `requirements-treino.txt`. Não usa GPU.

| Etapa | Comando | O que faz |
|---|---|---|
| Dia a dia | `python atualizar.py` | Baixa o que há de novo, refaz a base e prevê o próximo dia (cerca de 4 min) |
| 1 | `python 01_obter_dados.py --atualizar` | Baixa cerca de 400 MB do ONS e registra versão e SHA-256 |
| 1b | `python 01b_obter_tempo.py` | Baixa as previsões do tempo desde 2024, só o recorte do Brasil (cerca de 1,2 GB guardado, 1 a 2 h) |
| 2 | `python 02_preparar_dados.py` | Monta a base horária, com 4,3 milhões de linhas |
| 3 | `python 03_treinar.py` | Mede na validação e escolhe o limiar (cerca de 15 min; continua de onde parou) |
| 4 | `python 04_avaliar.py` | Mede no teste, treina o modelo final e gera os dados do app (cerca de 40 min; continua de onde parou) |
| 5 | `python 05_simular_bateria.py` | Simula baterias em todas as usinas |
| Testes | `python -m pytest tests` | Bateria, métricas, app, atualização diária e proteção contra uso de dado futuro |

Para prever o dia seguinte, basta `python atualizar.py`, à noite, depois das 21h. O ONS costuma publicar a programação por volta das 20h.
O comando treina de novo sozinho quando o modelo passa de 31 dias, e os dias já medidos entram na aba "Avisos e cortes medidos".
As etapas 1 a 5 só são necessárias para refazer o estudo todo.

## Como a validação funciona

A previsão é feita na noite da véspera (D-1), depois que o ONS publica a programação do dia D.

1. **Entradas:** programação e previsão de geração do ONS para o dia D, previsão do tempo emitida em D-1 e cortes medidos até D-2, porque os de D-1 só saem na
   manhã seguinte. Um teste automático confirma que nenhuma entrada usa medição posterior a D-2.
2. **Validação, dezembro de 2025 a julho de 2026:** escolhe entradas, ajustes e limiar de aviso, em três períodos, cada um só com o passado.
3. **Teste, agosto a dezembro de 2026:** no começo de cada mês o modelo é refeito com o passado e prevê o mês. Nada é ajustado aqui.

O modelo de cortes não usa o código da usina, então serve para usina nova. O de potencial usa, e em usina nova se apoia só nas outras entradas. Na versão 2, sem a programação do ONS, o AP na validação caía de 0,76 para 0,66.

A data de publicação no servidor do ONS confirma que a programação saiu antes do dia em 141 dos 149 dias do teste. Só com
esses dias, o resultado é praticamente igual (precisão 68%, recall 94%). Em dias mais antigos do treino há arquivos
republicados depois, e não dá para provar que o conteúdo é o da véspera.

O código da usina na previsão do ONS é diferente do código na base de cortes. O projeto liga os dois comparando a geração programada,
que aparece nas duas bases, e só aceita séries iguais em pelo menos 98% dos horários. Faltou ligação ou previsão em 3,8% das linhas.

## Como a bateria é simulada

- Carrega só com energia que seria cortada. Descarrega assim que o ONS deixa de limitar a usina.
- A injeção nunca passa da maior geração horária da usina nos 12 meses, usada como limite da conexão.
- A eficiência de 85%, o prazo e o custo de capital são hipóteses e podem ser trocados no app.
- O preço inicial é o custo marginal de operação (CMO) do ONS nas horas de entrega. Não é o preço de contrato nem o PLD.
- A simulação usa cortes medidos, não a previsão. Ela não estima o efeito de muitas baterias juntas sobre a rede.

## Dados e licença

Os dados do setor elétrico são do [portal de dados abertos do ONS](https://dados.ons.org.br), com licença Creative Commons Atribuição (CC BY), que permite uso
comercial com citação da fonte.

| Conjunto | Uso |
|---|---|
| [Cortes eólicos](https://dados.ons.org.br/dataset/restricao_coff_eolica_usi) e [solares](https://dados.ons.org.br/dataset/restricao_coff_fotovoltaica) | O que prever, histórico e bateria |
| [Programado x previsto](https://dados.ons.org.br/dataset/programacao_x_previsao) e [programação diária](https://dados.ons.org.br/dataset/programacao_diaria) | Entradas do dia seguinte |
| [Fator de capacidade](https://dados.ons.org.br/dataset/fator-capacidade-2) | Latitude e longitude das usinas |
| [CMO semi-horário](https://dados.ons.org.br/dataset/cmo-semi-horario) | Referência de preço da bateria |

A previsão do tempo vem do [GFS, da NOAA](https://registry.opendata.aws/noaa-gfs-bdp-pds/), de domínio público, e do
[IFS e AIFS, do ECMWF](https://www.ecmwf.int/en/forecasts/datasets/open-data), com licença CC BY 4.0. Os dois permitem uso comercial; o ECMWF pede citação.

A perda é a "geração não realizada apurada final" do ONS. Novembro de 2026 soma 2,81 TWh.

## Limites

- Cerca de três em cada dez avisos são alarme falso. O aviso serve para planejar a operação do dia.
- A energia prevista por usina erra 45% e não serve para liquidar contrato nem para prometer uma perda ao cliente.
- O ONS revisa os cortes depois de publicar. As medidas usam a versão baixada em 29/12/2026.
- Falhas de linha e decisões do próprio dia não aparecem na programação da véspera.
- Mudanças de regra, linhas novas e usinas novas exigem treinar de novo.
- **O próximo passo, com um cliente, é usar o corte da véspera da própria usina.** O ONS só publica o corte de ontem na manhã seguinte, mas a usina já o conhece. Na validação da versão 3,
  incluir o corte da véspera até as 18h baixou o erro por usina e dia de 57,5% para 55,1% e o do país de 27% para 25%. O app ainda não usa esse dado.

## Publicar no Streamlit Community Cloud

1. Em [share.streamlit.io](https://share.streamlit.io), entre com a conta do GitHub dona do repositório e clique em **Create app**.
2. Escolha o repositório, o branch `main` e o arquivo `app.py`. Em **Advanced settings**, escolha Python 3.12. O app não precisa de senha nem de chave.
3. Para trazer uma previsão nova ao app publicado, rode `python atualizar.py` no computador, faça commit de `dados_app/` e envie. O app se atualiza sozinho.
   Cada envio soma até 12 MB ao histórico do repositório, então prefira atualizar só quando for apresentar.

Os dados brutos (`data/`) e o modelo treinado ficam fora do repositório. As etapas 01 a 04 refazem os dois.
