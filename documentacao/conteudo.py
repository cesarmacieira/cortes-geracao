"""Texto do relatório técnico. A página do app e o arquivo para baixar são montados a partir daqui.

Cada seção é uma lista de blocos:
  ("sub", título)                              seção secundária
  ("p", texto)                                 parágrafo
  ("lista", [itens])                           alíneas
  ("tabela" | "quadro", chave, título, cabeçalho, linhas, fonte)
  ("figura", chave, título, arquivo, fonte)
  ("eq", chave, fórmula)
  ("codigo", texto)
No texto, {T:chave}, {Q:chave}, {F:chave} e {E:chave} viram "Tabela 1", "Quadro 1", "Figura 1" e "Equação (1)".
Os resultados vêm dos arquivos de relatorios/, gravados na medição de 29 de dezembro de 2026.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

RAIZ = Path(__file__).parents[1]
FIGURAS = Path(__file__).parent / "figuras"
TITULO = "Alerta de horas de corte de geração eólica e solar e estudo de armazenamento em baterias"
AUTOR, ANO = "César Macieira", "2026"
PROPRIA = "Elaboração própria."
PROPRIA_ONS = "Elaboração própria, com dados do Operador Nacional do Sistema Elétrico (2026b, 2026c)."

ler = lambda nome: json.loads((RAIZ / "relatorios" / f"{nome}.json").read_text(encoding="utf-8"))
av, dados, bat = ler("avaliacao"), ler("dados_estudo"), ler("bateria")
versoes = {v: ler(f"avaliacao_v{v}")["geral"] for v in (1, 2, 3)}
g, ic, refs = av["geral"], av["ic95"], av["referencias"]


def n(v: float, casas: int = 0) -> str:
    return f"{v:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def pc(v: float, casas: int = 0) -> str:
    return n(100 * v, casas)


def aviso(nome: str, m: dict) -> list[str]:
    return [nome, pc(m["recall"]), pc(m["precisao"]), pc(1 - m["precisao"]), n(m["ap"], 2)]


def erro(nome: str, m: dict) -> list[str]:
    return [nome, pc(m["wape_usina_dia"]), pc(m["wape_pais_dia"]), f"{100 * m['vies']:+.0f}".replace("-", "−")]


D2, M7, PROG = (refs[c] for c in ("repetir o último dia medido (D-2)", "média dos últimos 7 dias", "corte já embutido na programação do ONS"))
MES = {"2026-08": "ago. 2026", "2026-09": "set. 2026", "2026-10": "out. 2026", "2026-11": "nov. 2026", "2026-12": "dez. 2026"}
dez = av["por_mes"]["2026-12"]
caso = {(c["potencia_da_usina"], c["horas"]): c for c in bat["casos"]}

RESUMO = (
    f"Este relatório descreve um piloto que avisa, na véspera, em que horas o Operador Nacional do Sistema Elétrico (ONS) deve limitar a geração de cada "
    f"usina eólica ou solar, e que estima quanto da energia cortada uma bateria recuperaria. Foram usados dados abertos do ONS, de outubro de 2024 a dezembro "
    f"de 2026, com {n(dados['linhas'] / 1e6, 1)} milhões de registros horários de {dados['usinas']} usinas ou conjuntos, e previsões públicas do tempo. O método estima a geração "
    f"possível de cada usina e, com ela e a programação do ONS, calcula a chance de corte em cada hora por árvores de decisão com reforço de gradiente. A "
    f"medição final cobriu {av['dias']} dias de agosto a dezembro de 2026, fora do treino. O alerta avisou {pc(g['recall'])}% das horas com corte, e {pc(g['precisao'])}% dos avisos se "
    f"confirmaram: cerca de três em cada dez são alarmes falsos. Em dezembro foram quatro em cada dez. A média dos sete dias anteriores avisou {pc(M7['recall'])}%, e a programação do "
    f"ONS, {pc(PROG['recall'])}%. A energia cortada por usina e dia tem erro de {pc(g['wape_usina_dia'])}% e não deve ser usada como promessa. Na simulação com cortes já medidos, "
    f"baterias com 20% da potência de cada usina e quatro horas de duração devolveriam {pc(caso[0.2, 4]['recuperacao'])}% da energia cortada. Conclui-se que o piloto serve como alerta de horas de corte e "
    f"como estudo inicial de baterias, e que o próximo ganho depende de dados da própria usina.")
PALAVRAS = "corte de geração; energia eólica; energia solar; previsão; armazenamento de energia."

SECOES: list[tuple[str, list]] = [
("Introdução", [
    ("p", "Usinas eólicas e solares nem sempre podem entregar toda a energia que conseguiriam produzir. Quando há energia demais para a carga, ou quando uma linha de "
          "transmissão chega ao limite, o Operador Nacional do Sistema Elétrico (ONS) manda reduzir a geração. Essa redução é chamada de corte de geração ou, no setor, de "
          "*constrained-off* ou *curtailment*."),
    ("sub", "Problema"),
    ("p", f"De outubro de 2024 a 28 de dezembro de 2026, as usinas estudadas deixaram de gerar {n(dados['perda_total_twh'], 1)} TWh por causa dos cortes. Nos 12 meses até essa data, a perda foi de 28,8 TWh, "
          "ou 17% do que elas poderiam ter gerado. A {F:mes} mostra que o volume muda muito de um mês para outro, e a {F:hora}, que os cortes se concentram entre 7h e 15h, "
          "quando a geração solar é alta."),
    ("figura", "mes", "Energia cortada por mês, por fonte, de outubro de 2024 a dezembro de 2026", "cortes_por_mes.png", PROPRIA_ONS + " Nota: dezembro de 2026 vai até o dia 28."),
    ("figura", "hora", "Parte das horas com corte relevante, por hora do dia, de 28 dez. 2025 a 28 dez. 2026", "cortes_por_hora.png", PROPRIA_ONS),
    ("p", "A regulação separa os cortes em três razões: indisponibilidade externa, confiabilidade elétrica e razão energética (Agência Nacional de Energia Elétrica, 2023). "
          "Em outubro de 2026, uma nova resolução definiu a ordem em que as usinas devem ser reduzidas e criou o rateio posterior dos montantes cortados entre as usinas "
          "(Agência Nacional de Energia Elétrica, 2026). Esse rateio é contábil. Este trabalho trata do corte físico, apurado pelo ONS em cada usina."),
    ("p", "Saber, na véspera, em que horas o corte é provável ajuda a escolher o horário de manutenções, a planejar o uso de baterias e a preparar a operação. O ONS publica a "
          "programação do dia seguinte, mas ela mostra só parte dos cortes que vão ocorrer."),
    ("sub", "Objetivos"),
    ("p", "O objetivo geral é avisar, na véspera, em que horas cada usina eólica ou solar deve ter a geração cortada, usando apenas dados públicos. Os objetivos específicos são:"),
    ("lista", ["medir o acerto do aviso em dias que o modelo não tinha visto",
               "comparar o aviso com alternativas simples, como a média dos últimos dias e a própria programação do ONS",
               "simular quanto da energia cortada uma bateria instalada na usina recuperaria",
               "deixar os limites do método à vista de quem usa o aplicativo"]),
    ("sub", "Organização do documento"),
    ("p", "As seções 2 e 3 apresentam os dados e a sua preparação. A seção 4 descreve o método, e a 5, a forma de validação. Os resultados estão na seção 6 e as limitações, na 7. "
          "A seção 8 explica como refazer o trabalho, e a 9 traz as considerações finais. A apresentação toma por base a ABNT NBR 10719 (Associação Brasileira de Normas Técnicas, 2025)."),
]),
("Dados e fontes", [
    ("p", "Todos os dados são públicos. O {Q:fontes} lista os conjuntos do ONS, publicados com licença Creative Commons Atribuição, e o {Q:tempo}, as previsões do tempo."),
    ("quadro", "fontes", "Conjuntos de dados do ONS usados no trabalho", ["Conjunto", "Conteúdo", "Uso"], [
        ["Restrição de operação, eólicas (Operador Nacional do Sistema Elétrico, 2026b)", "Geração, disponibilidade, limite e energia cortada por usina ou conjunto, a cada 30 minutos", "O que prever, histórico e bateria"],
        ["Restrição de operação, fotovoltaicas (Operador Nacional do Sistema Elétrico, 2026c)", "O mesmo conteúdo, para usinas solares", "O que prever, histórico e bateria"],
        ["Previsão versus programado (Operador Nacional do Sistema Elétrico, 2026d)", "Geração prevista e programada de cada usina para o dia seguinte", "Entrada do modelo"],
        ["Programação diária (Operador Nacional do Sistema Elétrico, 2026e)", "Geração programada de todas as fontes", "Entrada: carga, sobra de energia e geração por região"],
        ["Fator de capacidade (Operador Nacional do Sistema Elétrico, 2026f)", "Latitude e longitude das usinas", "Ligar a usina à previsão do tempo"],
        ["CMO semi-horário (Operador Nacional do Sistema Elétrico, 2026a)", "Custo marginal de operação", "Preço de referência da bateria"]], PROPRIA),
    ("p", "A energia cortada é o campo “geração não realizada apurada final” do ONS. Um conjunto é um grupo de usinas que o ONS opera e mede em conjunto."),
    ("quadro", "tempo", "Previsões do tempo usadas, todas emitidas na véspera", ["Previsão", "Instituição", "Rodada (UTC)", "Disponível por volta das (horário de Brasília)", "Grade"], [
        ["IFS", "ECMWF", "0h", "5h", "0,25°"], ["IFS", "ECMWF", "12h", "17h", "0,25°"], ["AIFS", "ECMWF", "12h", "14h30", "0,25°"],
        ["GFS", "NOAA", "12h", "13h", "0,5°"], ["GFS", "NOAA", "18h", "19h", "0,5°"]], "Elaboração própria, com base em European Centre for Medium-Range Weather Forecasts (2026) e National Oceanic and Atmospheric Administration (2026)."),
    ("p", "De cada previsão são usados o vento a 100 m de altura e a radiação solar na superfície, só no recorte do Brasil. O GFS é da NOAA, dos Estados Unidos, e tem domínio público "
          "(National Oceanic and Atmospheric Administration, 2026). O IFS e o AIFS são do ECMWF, o centro europeu, com licença CC BY 4.0 (European Centre for Medium-Range Weather Forecasts, 2026). O AIFS (Lang *et al*., 2024) "
          "entra a partir do fim de fevereiro de 2025, quando os seus arquivos passam a existir."),
]),
("Preparação dos dados", [
    ("p", f"Os arquivos são reunidos em uma base com uma linha por usina e hora. Ela vai de 3 de outubro de 2024 a 29 de dezembro de 2026, com {n(dados['linhas'])} linhas, {dados['usinas']} usinas ou "
          f"conjuntos e {dados['dias']} dias. O último dia tem só a programação, porque o corte ainda não havia sido medido. As etapas são:"),
    ("lista", ["passar as medidas de 30 minutos para médias horárias",
               "estimar a capacidade de cada usina pela maior disponibilidade ou geração dos 60 dias anteriores, contados até dois dias antes, e descartar capacidades abaixo de 5 MW",
               "marcar como hora com corte relevante a que perde pelo menos 5% da capacidade da usina",
               "ligar os dois cadastros do ONS, que usam códigos diferentes, comparando a geração programada que aparece em ambos: o par só vale se as séries forem iguais em pelo menos 98% dos horários",
               "levar a previsão do tempo de cada ponto da grade para o local da usina, por interpolação, e para cada hora do dia",
               "calcular o histórico de cortes da usina, dos vizinhos no mesmo ponto de conexão, do estado e da região",
               "somar a programação de todas as fontes para estimar quanto espaço resta na carga para as energias eólica e solar"]),
    ("p", f"O corte relevante ocorre em {pc(dados['horas_com_corte'])}% das linhas da base. A previsão do ONS para a usina falta em {pc(dados['linhas_sem_previsao_ons'], 1)}% das linhas, por ausência do dado ou da ligação entre os cadastros. "
          f"A previsão do tempo falta em {pc(dados['linhas_sem_previsao_tempo'], 1)}%. Os modelos aceitam valores ausentes, e nenhuma dessas linhas foi preenchida com valor inventado."),
]),
("Método", [
    ("p", "A {F:fluxo} resume o caminho dos dados até o aviso e a simulação da bateria."),
    ("figura", "fluxo", "Etapas do método", "fluxo.png", PROPRIA),
    ("sub", "Momento da previsão"),
    ("p", "A previsão é feita na noite da véspera (D-1), depois que o ONS publica a programação do dia seguinte (D), por volta das 20h. Os cortes medidos só são conhecidos até dois dias antes (D-2), porque o "
          "ONS publica cada dia na manhã seguinte. A {F:tempo} mostra o que se sabe em cada momento. Essa regra vale também para todo o passado usado no treino."),
    ("figura", "tempo", "Informação disponível no momento da previsão", "linha_do_tempo.png", PROPRIA),
    ("sub", "Geração possível"),
    ("p", "O primeiro modelo estima quanto cada usina geraria sem corte. O valor a prever é a soma da geração com a energia cortada, dividida pela capacidade ({E:pot}):"),
    ("eq", "pot", r"p_{u,h} = \frac{G_{u,h} + C_{u,h}}{K_{u}}"),
    ("p", "em que *G* é a geração medida, *C* é a energia cortada e *K* é a capacidade da usina *u*, na hora *h*. As entradas são o vento e a radiação das cinco previsões do tempo, a previsão do ONS, a "
          "média recente da própria usina e o calendário. Há um modelo para eólicas e outro para solares, refeitos a cada mês só com o passado. Assim, nenhuma linha recebe a estimativa de um modelo que já a conhecia."),
    ("sub", "Chance de corte e energia cortada"),
    ("p", "O segundo passo usa dois modelos com as mesmas 85 entradas, descritas no Apêndice A. Um calcula a chance de corte relevante em cada hora. O outro estima a parte da capacidade que será cortada. Ambos são árvores de "
          "decisão com reforço de gradiente (Friedman, 2001), técnica de aprendizado de máquina que soma muitas árvores pequenas, cada uma corrigindo o erro das anteriores. Foi usada a versão com "
          "histogramas da biblioteca scikit-learn (Pedregosa *et al*., 2011), com os ajustes do {Q:ajustes}."),
    ("quadro", "ajustes", "Ajustes dos modelos", ["Ajuste", "Geração possível", "Chance e energia cortada"], [
        ["Função de perda", "Erro quadrático", "Logística (chance) e Poisson (energia)"], ["Número de árvores", "250", "400"], ["Taxa de aprendizado", "0,08", "0,04"],
        ["Folhas por árvore, no máximo", "63", "127"], ["Linhas por folha, no mínimo", "100", "400"], ["Entradas sorteadas por divisão", "50%", "30%"], ["Regularização L2", "1,0", "1,0"]], PROPRIA),
    ("p", "O código da usina não entra nos modelos de corte. Sem ele, o erro foi menor na validação, e o aviso também funciona para usinas novas."),
    ("sub", "Limiar de aviso"),
    ("p", f"Há aviso quando a chance de corte chega a {pc(av['limiar'])}%. Esse limiar foi escolhido na validação, como o de maior média harmônica entre precisão e *recall*. No aplicativo, ele pode ser trocado: "
          "um limiar mais alto dá menos alarmes falsos e deixa passar mais cortes."),
    ("sub", "Correção de nível da energia"),
    ("p", "A energia estimada é multiplicada por um fator que corrige o exagero ou a falta dos dias recentes ({E:nivel}):"),
    ("eq", "nivel", r"f_D = \frac{\sum_{i} w_i\,R_i + 10\,\bar{P}}{\sum_{i} w_i\,P_i + 10\,\bar{P}}, \qquad w_i = 0{,}5^{\,a_i/14}"),
    ("p", "em que *R* é a energia cortada no país no dia *i*, *P* é a energia estimada para esse dia, *P̄* é a média das estimativas e *a* é a idade do dia, contada a partir de D-2. O peso cai pela metade a cada "
          "14 dias. O termo com o número 10 evita correções bruscas quando há poucos dias. Essa correção muda só a energia: não altera as horas avisadas."),
    ("sub", "Simulação da bateria"),
    ("p", "A simulação não usa previsão. Ela percorre, hora a hora, 12 meses de cortes já medidos e segue estas regras:"),
    ("lista", ["a bateria só carrega com energia que seria cortada",
               "ela descarrega assim que o ONS deixa de limitar a usina, até o limite da conexão, tomado como a maior geração horária do período",
               "a eficiência de ida e volta é de 85%, valor adotado como hipótese e que pode ser trocado no aplicativo",
               "a receita usa, como ponto de partida, o custo marginal de operação (CMO) nas horas de entrega, que não é o preço de contrato nem o preço de liquidação das diferenças (PLD)"]),
    ("p", "O custo máximo para a bateria se pagar é o valor presente das receitas anuais dividido pela energia da bateria ({E:teto}):"),
    ("eq", "teto", r"I = \frac{E \cdot q}{1000 \cdot B} \cdot \frac{1 - (1 + j)^{-t}}{j}"),
    ("p", "em que *I* é o custo máximo em R$/kWh, *E* é a energia entregue por ano em MWh, *q* é o preço em R$/MWh, *B* é a capacidade da bateria em MWh, *j* é o custo de capital ao ano e *t* é o prazo em anos."),
]),
("Validação", [
    ("sub", "Separação no tempo"),
    ("p", "Os dados foram separados por data, como se recomenda para medir previsões (Tashman, 2000). Em cada período, o modelo só conheceu o passado ({Q:periodos})."),
    ("quadro", "periodos", "Uso de cada período", ["Período", "Uso", "Regra"], [
        ["Out. 2024 a nov. 2025", "Treino inicial", "Cresce à medida que o tempo avança"],
        ["Dez. 2025 a jul. 2026", "Validação", "Escolhe entradas, ajustes e limiar, em três blocos: dez. 2025, jan. a mar. 2026 e abr. a jul. 2026"],
        ["1º ago. a 27 dez. 2026", "Teste", "No começo de cada mês, o modelo é refeito com o passado e prevê o mês. Nada é ajustado aqui"]], PROPRIA),
    ("p", f"O teste tem {av['dias']} dias, {av['usinas']} usinas ou conjuntos e {n(g['horas'] / 1000)} mil horas de usina. As quatro versões do modelo foram medidas nesse mesmo período, que não serviu para escolher nada. Mesmo assim, a prova mais limpa "
          "será a dos próximos meses, que o aplicativo registra a cada atualização."),
    ("sub", "Medidas de acerto"),
    ("lista", ["*recall*, ou cortes avisados: das horas com corte, quantas foram avisadas",
               "precisão, ou avisos corretos: dos avisos dados, quantos viraram corte",
               "alarmes falsos: dos avisos dados, quantos não viraram corte, ou seja, 100% menos a precisão",
               "precisão média (AP): resumo do acerto em todos os limiares, de 0 a 1, indicado quando o evento é menos comum (Saito; Rehmsmeier, 2015)",
               "erro da energia: soma dos erros absolutos dividida pela energia cortada, medida que continua válida quando há dias sem corte (Hyndman; Koehler, 2006)"]),
    ("p", f"Os intervalos de confiança de 95% (IC 95%) foram calculados por reamostragem (Efron; Tibshirani, 1986). Como dias seguidos se parecem, o sorteio é feito por semanas inteiras, seguindo a ideia de blocos de Künsch (1989). "
          f"São 300 sorteios das {ic['semanas']} semanas do teste."),
    ("sub", "Comparações"),
    ("p", "O aviso foi comparado com três alternativas que não exigem modelo: repetir o último dia medido, usar a média dos últimos sete dias na mesma hora e usar o corte já embutido na programação do ONS, que é a diferença entre a geração "
          "prevista e a programada. Cada uma também recebeu o seu melhor limiar, escolhido na validação."),
    ("sub", "Proteção contra informação do futuro"),
    ("p", f"Um teste automático altera as medições posteriores a D-2 e confirma que as entradas não mudam. Também foi conferida a data de publicação dos arquivos no servidor do ONS: a programação saiu antes do dia em "
          f"{av['dias'] - av['dias_publicados_depois_no_teste']} dos {av['dias']} dias do teste. Só com esses dias, a precisão é de {pc(av['so_dias_publicados_na_vespera']['precisao'])}% e o *recall*, de {pc(av['so_dias_publicados_na_vespera']['recall'])}%, "
          "praticamente iguais aos do teste completo. Em dias mais antigos do treino, há arquivos republicados, e não é possível provar que o conteúdo é o da véspera."),
]),
("Resultados", [
    ("sub", "Alerta de horas de corte"),
    ("p", f"O alerta avisou {pc(g['recall'])}% das horas com corte (IC 95%: {pc(ic['recall'][0])}% a {pc(ic['recall'][1])}%). Dos avisos dados, {pc(g['precisao'])}% se confirmaram (IC 95%: {pc(ic['precisao'][0])}% a {pc(ic['precisao'][1])}%), ou seja, cerca de três em cada dez são "
          "alarmes falsos. A {T:alerta} e a {F:comparacao} mostram a comparação com as alternativas. A programação do ONS dá menos alarmes falsos, mas deixa de avisar quase quatro em cada dez horas de corte."),
    ("tabela", "alerta", "Acerto do alerta e das alternativas no teste, de 1º ago. a 27 dez. 2026", ["Previsão", "Cortes avisados (%)", "Avisos corretos (%)", "Alarmes falsos (%)", "AP"],
     [aviso("Modelo", g), aviso("Média dos últimos 7 dias", M7), aviso("Repetir o último dia medido", D2), aviso("Programação do ONS", PROG)], PROPRIA_ONS),
    ("figura", "comparacao", "Cortes avisados e avisos corretos, por previsão, no teste", "comparacao.png", PROPRIA_ONS),
    ("p", f"O acerto é parecido nas duas fontes e muda com o mês ({{T:mes}}). Dezembro foi o pior: {pc(1 - dez['precisao'])}% dos avisos foram alarmes falsos, ou quatro em cada dez."),
    ("tabela", "mes", "Acerto do alerta por fonte e por mês no teste", ["Recorte", "Cortes avisados (%)", "Avisos corretos (%)", "Alarmes falsos (%)", "AP"],
     [aviso("Eólica", av["por_fonte"]["eolica"]), aviso("Solar", av["por_fonte"]["solar"]), *(aviso(MES[m], v) for m, v in av["por_mes"].items())], PROPRIA_ONS + " Nota: dezembro de 2026 vai até o dia 27."),
    ("p", "A {T:limiar} mostra a troca entre avisar mais e errar menos. Com limiar de 50%, por exemplo, os alarmes falsos caem para cerca de dois em cada dez, mas o alerta passa a perder 17% das horas com corte."),
    ("tabela", "limiar", "Efeito do limiar de aviso no teste", ["Avisar a partir de (%)", "Cortes avisados (%)", "Avisos corretos (%)", "Alarmes falsos (%)"],
     [[pc(x["limiar"]), pc(x["recall"]), pc(x["precisao"]), pc(1 - x["precisao"])] for x in av["por_limiar"]], PROPRIA_ONS),
    ("sub", "Confiança na chance prevista"),
    ("p", "A chance prevista fica perto da frequência observada ({F:calibracao}). Entre 40% e 90%, o modelo exagera um pouco: quando prevê 65%, por exemplo, o corte ocorre em 58% das vezes."),
    ("figura", "calibracao", "Chance prevista e frequência observada de corte no teste", "calibracao.png", PROPRIA_ONS),
    ("sub", "Energia cortada"),
    ("p", f"A energia prevista por usina não é precisa. O erro por usina e dia é de {pc(g['wape_usina_dia'])}% (IC 95%: {pc(ic['wape_usina_dia'][0])}% a {pc(ic['wape_usina_dia'][1])}%): a cada 100 MWh cortados, a previsão erra em média {pc(g['wape_usina_dia'])} MWh, para mais ou para menos. "
          "Ela não serve para liquidar contrato nem para prometer quanto uma usina vai perder. O erro é menor que o das alternativas ({T:energia}), mas isso não o torna pequeno. No aplicativo, esse número fica só em uma aba de detalhes."),
    ("tabela", "energia", "Erro da energia cortada no teste", ["Previsão", "Erro por usina e dia (%)", "Erro no total do país por dia (%)", "Previsto a mais ou a menos (%)"],
     [erro("Modelo", g), *(erro(f"Modelo, versão {v}", versoes[v]) for v in (3, 2, 1)), erro("Média dos últimos 7 dias", M7), erro("Repetir o último dia medido", D2), erro("Programação do ONS", PROG),
      *(erro(f"Modelo, {MES[m]}", v) for m, v in av["por_mes"].items())], PROPRIA_ONS),
    ("p", f"Em dezembro, o erro por usina e dia chegou a {pc(dez['wape_usina_dia'])}%, com {pc(dez['vies'])}% de energia prevista a mais. O exagero se concentrou de 10 a 16 de dezembro. O erro das previsões de vento, sol e carga acompanha cerca de 65% da variação do erro de um "
          "dia para outro naquele mês, mas não explica a maior parte do excesso médio, cuja causa segue desconhecida."),
    ("sub", "Baterias"),
    ("p", f"De 28 de dezembro de 2025 a 27 de dezembro de 2026, {bat['usinas']} usinas com corte perderam {n(bat['cortada_twh'], 1)} TWh. Com uma bateria em cada usina, de 20% da potência e quatro horas de duração, {pc(caso[0.2, 4]['recuperacao'])}% dessa energia seria entregue depois. "
          f"Com 50% da potência e quatro horas, {pc(caso[0.5, 4]['recuperacao'])}% ({{T:bateria}} e {{F:bateria}}). O resultado muda muito entre usinas: onde o corte dura o dia todo, a bateria enche e não tem quando descarregar."),
    ("tabela", "bateria", "Energia recuperada por baterias de vários tamanhos em 12 meses", ["Potência da bateria (% da usina)", "Duração (h)", "Energia entregue (TWh)", "Parte recuperada (%)"],
     [[pc(c["potencia_da_usina"]), str(c["horas"]), n(c["entregue_twh"], 1), pc(c["recuperacao"])] for c in bat["casos"]], PROPRIA_ONS + " Nota: eficiência de ida e volta de 85%."),
    ("figura", "bateria", "Parte da energia cortada que as baterias recuperariam", "bateria.png", PROPRIA_ONS),
    ("sub", "Alternativas testadas"),
    ("p", "A {T:tentativas} mostra a última rodada de testes, sempre na validação. A versão final usa cinco previsões do tempo e a correção de nível mais rápida."),
    ("tabela", "tentativas", "Erro da energia na validação, de dez. 2025 a jul. 2026", ["Tentativa", "Erro por usina e dia (%)", "Erro no país por dia (%)", "Decisão"], [
        ["Versão 3, com três previsões do tempo", "61,4", "30,8", "Ponto de partida"], ["Correção de nível mais rápida", "59,8", "29,6", "Usada"],
        ["Correção rápida e cinco previsões do tempo", "59,0", "28,5", "Versão final"], ["Mistura com a biblioteca LightGBM", "58,6", "28,5", "Ganho pequeno"]], PROPRIA_ONS),
    ("p", "Outras bibliotecas de árvores, como a LightGBM (Ke *et al*., 2017), chegaram ao mesmo patamar. Também não trouxeram ganho firme:"),
    ("lista", ["uma sexta previsão do tempo, formada pela média de 31 simulações", "o custo marginal previsto para o dia seguinte e o balanço do modelo diário do ONS", "reservatórios, vazões e água vertida",
               "a radiação sobre as cidades, ligada à geração distribuída", "o motivo detalhado do corte e os fluxos entre regiões", "retreino mensal e segundo modelo semanal só com os erros recentes"]),
    ("p", "Com o vento e o sol medidos, o que é impossível na véspera, o erro por usina e dia ainda seria de 50,3% no período de abril a julho de 2026, contra 57,5% da versão 3. O que falta não é um algoritmo melhor, e sim informação: o tempo que vai de fato ocorrer e as decisões tomadas pelo ONS no próprio dia."),
]),
("Limitações", [
    ("lista", [f"cerca de três em cada dez avisos são alarmes falsos, e em dezembro de 2026 foram quatro em cada dez",
               f"a energia prevista por usina erra {pc(g['wape_usina_dia'])}% e não serve para liquidar contrato nem para prometer uma perda",
               "falhas de linha e decisões tomadas no próprio dia não aparecem na programação da véspera",
               "o ONS revisa os cortes depois de publicar; as medidas usam a versão baixada em 29 de dezembro de 2026",
               "o alerta trata do corte físico em cada usina, e não do rateio contábil criado pela resolução de outubro de 2026, cujos detalhes ainda dependem dos Procedimentos de Rede",
               "mudanças de regra, linhas novas e usinas novas exigem treinar de novo, e a maior parte do treino é anterior à nova resolução",
               "a simulação da bateria repete os cortes de um único ano e não considera impostos, operação, desgaste, outras receitas nem o efeito de muitas baterias juntas sobre a rede"]),
    ("p", "O próximo passo é usar o corte da véspera da própria usina. O ONS só o publica na manhã seguinte, mas a usina já o conhece. Na validação da versão 3, incluir o corte da véspera até as 18h baixou o erro da energia por usina e dia de 57,5% para 55,1%."),
]),
("Como reproduzir", [
    ("p", "O código está em repositório público, no endereço https://github.com/cesarmacieira/cortes-geracao. É preciso ter Python 3.12. Não é necessário ter placa de vídeo, senha nem chave de acesso. Para abrir o aplicativo com os dados já preparados:"),
    ("codigo", "pip install -r requirements.txt\nstreamlit run app.py"),
    ("p", "Para refazer o estudo, instale também `requirements-treino.txt` e siga o {Q:etapas}. Todas as etapas podem ser interrompidas e retomadas."),
    ("quadro", "etapas", "Etapas para refazer o estudo", ["Etapa", "Comando", "O que faz"], [
        ["1", "`python 01_obter_dados.py`", "Baixa cerca de 400 MB do ONS e registra a versão de cada arquivo"],
        ["1b", "`python 01b_obter_tempo.py`", "Baixa as previsões do tempo, só o recorte do Brasil (cerca de 1,2 GB)"],
        ["2", "`python 02_preparar_dados.py`", "Monta a base horária"], ["3", "`python 03_treinar.py`", "Escolhe entradas, ajustes e limiar na validação"],
        ["4", "`python 04_avaliar.py`", "Mede no teste, treina o modelo final e gera os dados do aplicativo"], ["5", "`python 05_simular_bateria.py`", "Simula baterias em todas as usinas"],
        ["6", "`python 06_gerar_relatorio.py`", "Monta as figuras e este relatório"]], PROPRIA),
    ("p", "No dia a dia, basta `python atualizar.py`, à noite, depois das 21h. O comando baixa o que há de novo, prevê o dia seguinte e refaz o modelo quando ele passa de 31 dias. Os testes automáticos rodam com `python -m pytest tests`. "
          "Os resultados podem mudar um pouco em uma nova execução, porque o ONS revisa os dados publicados. O Apêndice B descreve os arquivos usados pelo aplicativo."),
]),
("Considerações finais", [
    ("p", f"O piloto cumpre o objetivo de avisar, na véspera, as horas de corte, com dados públicos. Ele avisa {pc(g['recall'])}% das horas com corte, contra {pc(PROG['recall'])}% da programação do ONS e {pc(M7['recall'])}% da média dos últimos sete dias. O preço disso são cerca de três alarmes falsos em cada dez avisos."),
    ("p", "O estudo de baterias mostra, com cortes que de fato ocorreram, quanta energia cada tamanho de bateria devolveria, e permite comparar o custo do equipamento com a receita esperada em cada usina."),
    ("p", "A energia cortada por usina não pode ser prevista com precisão a partir de dados públicos na véspera. O ganho seguinte depende de dados da própria usina, como o corte do dia anterior."),
]),
]

ACESSO = "Acesso em: 29 dez. 2026."
ONS = "OPERADOR NACIONAL DO SISTEMA ELÉTRICO."
ons = lambda letra, titulo, sl: f"{ONS} **{titulo}**. Rio de Janeiro: ONS, 2026{letra}. Conjunto de dados. Disponível em: https://dados.ons.org.br/dataset/{sl}. {ACESSO}"
REFERENCIAS = [
    f"AGÊNCIA NACIONAL DE ENERGIA ELÉTRICA (Brasil). **Resolução Normativa ANEEL nº 1.073, de 12 de setembro de 2023**. Altera a Resolução Normativa ANEEL nº 1.030, de 26 de julho de 2022, que estabelece, dentre outros, os procedimentos e critérios para apuração e pagamento de restrição de operação por *constrained-off*. Brasília, DF: ANEEL, 2023. Disponível em: https://www.lex.com.br/resolucao-normativa-aneel-no-1-073-de-12-de-setembro-de-2023/. {ACESSO}",
    f"AGÊNCIA NACIONAL DE ENERGIA ELÉTRICA (Brasil). **Resolução Normativa ANEEL nº 1.170, de 6 de outubro de 2026**. Estabelece critérios para redução ou limitação de geração de usinas despachadas centralizadamente e usinas ou conjuntos de usinas considerados na programação da operação pelo Operador Nacional do Sistema Elétrico – ONS. Brasília, DF: ANEEL, 2026. Disponível em: https://www.lex.com.br/resolucao-normativa-aneel-no-1-170-de-6-de-outubro-de-2026/. {ACESSO}",
    "ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. **ABNT NBR 10719**: informação e documentação: relatório técnico e/ou científico: apresentação. Rio de Janeiro: ABNT, 2025.",
    "EFRON, B.; TIBSHIRANI, R. Bootstrap methods for standard errors, confidence intervals, and other measures of statistical accuracy. **Statistical Science**, v. 1, n. 1, p. 54-75, 1986. DOI: https://doi.org/10.1214/ss/1177013815.",
    f"EUROPEAN CENTRE FOR MEDIUM-RANGE WEATHER FORECASTS. **Open data**. Reading: ECMWF, 2026. Conjunto de dados. Disponível em: https://www.ecmwf.int/en/forecasts/datasets/open-data. {ACESSO}",
    "FRIEDMAN, J. H. Greedy function approximation: a gradient boosting machine. **The Annals of Statistics**, v. 29, n. 5, p. 1189-1232, 2001. DOI: https://doi.org/10.1214/aos/1013203451.",
    "HYNDMAN, R. J.; KOEHLER, A. B. Another look at measures of forecast accuracy. **International Journal of Forecasting**, v. 22, n. 4, p. 679-688, 2006. DOI: https://doi.org/10.1016/j.ijforecast.2006.03.001.",
    f"KE, G. *et al*. LightGBM: a highly efficient gradient boosting decision tree. **Advances in Neural Information Processing Systems**, v. 30, 2017. Disponível em: https://proceedings.neurips.cc/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html. {ACESSO}",
    "KÜNSCH, H. R. The jackknife and the bootstrap for general stationary observations. **The Annals of Statistics**, v. 17, n. 3, p. 1217-1241, 1989. DOI: https://doi.org/10.1214/aos/1176347265.",
    "LANG, S. *et al*. **AIFS**: ECMWF’s data-driven forecasting system. [S. l.]: arXiv, 2024. DOI: https://doi.org/10.48550/arXiv.2406.01465.",
    f"NATIONAL OCEANIC AND ATMOSPHERIC ADMINISTRATION. **NOAA Global Forecast System (GFS)**. [S. l.]: Registry of Open Data on AWS, 2026. Conjunto de dados. Disponível em: https://registry.opendata.aws/noaa-gfs-bdp-pds/. {ACESSO}",
    ons("a", "CMO semi-horário", "cmo-semi-horario"),
    ons("b", "Dados de restrição de operação por constrained-off de usinas eólicas", "restricao_coff_eolica_usi"),
    ons("c", "Dados de restrição de operação por constrained-off de usinas fotovoltaicas", "restricao_coff_fotovoltaica"),
    ons("d", "Dados dos valores da previsão versus programado: eólicas e solares", "programacao_x_previsao"),
    ons("e", "Dados dos valores da programação diária", "programacao_diaria"),
    ons("f", "Fator de capacidade de geração eólica e solar", "fator-capacidade-2"),
    f"PEDREGOSA, F. *et al*. Scikit-learn: machine learning in Python. **Journal of Machine Learning Research**, v. 12, p. 2825-2830, 2011. Disponível em: https://jmlr.org/papers/v12/pedregosa11a.html. {ACESSO}",
    "SAITO, T.; REHMSMEIER, M. The precision-recall plot is more informative than the ROC plot when evaluating binary classifiers on imbalanced datasets. **PLOS ONE**, v. 10, n. 3, e0118432, 2015. DOI: https://doi.org/10.1371/journal.pone.0118432.",
    "TASHMAN, L. J. Out-of-sample tests of forecasting accuracy: an analysis and review. **International Journal of Forecasting**, v. 16, n. 4, p. 437-450, 2000. DOI: https://doi.org/10.1016/S0169-2070(00)00065-0.",
]

SIGLAS = [("AIFS", "Sistema de previsão do tempo do ECMWF baseado em dados"), ("ANEEL", "Agência Nacional de Energia Elétrica"), ("AP", "Precisão média (average precision)"), ("CMO", "Custo marginal de operação"),
          ("D", "Dia para o qual se faz a previsão; D-1 é a véspera"), ("ECMWF", "European Centre for Medium-Range Weather Forecasts"), ("GFS", "Global Forecast System"), ("IC 95%", "Intervalo de confiança de 95%"),
          ("IFS", "Integrated Forecasting System"), ("NOAA", "National Oceanic and Atmospheric Administration"), ("ONS", "Operador Nacional do Sistema Elétrico"), ("PLD", "Preço de liquidação das diferenças"),
          ("UTC", "Tempo universal coordenado")]

APENDICES = [
("Entradas dos modelos de corte", [
    ("p", "O {Q:entradas} agrupa as 85 entradas dos modelos de chance de corte e de energia cortada. As medições vão só até D-2."),
    ("quadro", "entradas", "Entradas dos modelos de corte, por grupo", ["Grupo", "Quantidade", "O que contém"], [
        ["Cadastro e calendário", "7", "Estado, região, fonte, hora, dia da semana, feriado e capacidade"],
        ["Programação da usina no dia D", "9", "Geração prevista e programada pelo ONS, corte embutido, valores das horas vizinhas e médias do dia"],
        ["Programação dos vizinhos no dia D", "5", "Corte embutido e geração prevista no estado, na região e no ponto de conexão"],
        ["Situação do sistema no dia D", "14", "Carga, sobra de energia, geração hidráulica, térmica e distribuída, e geração no Norte e no Nordeste"],
        ["Cortes recentes da usina", "19", "Corte de dois, três e sete dias antes, médias de 7 e 28 dias, razão do corte e dias com sobra de energia parecida"],
        ["Cortes recentes dos vizinhos", "5", "Corte recente no ponto de conexão, no estado e na região, e quanto do corte programado se confirmou"],
        ["Geração possível da usina", "6", "Estimativa do primeiro modelo, diferença para a previsão do ONS e combinações com o histórico"],
        ["Previsão do tempo na usina", "10", "Vento e radiação das cinco previsões"],
        ["Geração possível do sistema", "10", "Soma da geração possível no país, no Nordeste, no estado e no ponto de conexão, e sobra de energia que o tempo indica"]], PROPRIA)]),
("Arquivos usados pelo aplicativo", [
    ("p", "O aplicativo lê só arquivos já preparados. O {Q:arquivos} descreve cada um."),
    ("quadro", "arquivos", "Arquivos do aplicativo", ["Arquivo", "Conteúdo", "Período"], [
        ["`dados_app/proximo_dia.parquet`", "Chance de corte por usina e hora no próximo dia programado", "Um dia"], ["`dados_app/teste.parquet`", "Chance prevista e corte medido, por usina e hora", "Desde agosto de 2026"],
        ["`dados_app/historico.parquet`", "Geração e corte por usina e hora, para a bateria", "Últimos 12 meses"], ["`dados_app/mensal.parquet`", "Totais por usina, mês e hora do dia", "Desde outubro de 2024"],
        ["`dados_app/usinas.parquet`", "Nome, fonte, estado, operador e localização", "Cadastro atual"], ["`dados_app/cmo.parquet`", "Custo marginal de operação por região e hora", "Últimos 12 meses"],
        ["`relatorios/*.json`", "Medidas de acerto, validação, bateria e base", "Medição de 29 dez. 2026"]], PROPRIA)]),
]


def _numerar() -> dict[str, int]:
    """Número de cada tabela, quadro, figura e equação, na ordem em que aparecem."""
    conta, saida = {}, {}
    for _, blocos in SECOES + APENDICES:
        for b in blocos:
            if b[0] in ("tabela", "quadro", "figura", "eq"):
                letra = {"tabela": "T", "quadro": "Q", "figura": "F", "eq": "E"}[b[0]]
                conta[letra] = conta.get(letra, 0) + 1
                assert f"{letra}:{b[1]}" not in saida, b[1]
                saida[f"{letra}:{b[1]}"] = conta[letra]
    return saida


NUMERO = _numerar()
NOME = {"T": "Tabela", "Q": "Quadro", "F": "Figura"}


def texto(t: str) -> str:
    """Troca as chamadas {T:chave} pelo nome numerado."""
    f = lambda m: f"Equação ({NUMERO[m[0][1:-1]]})" if m[1] == "E" else f"{NOME[m[1]]} {NUMERO[m[0][1:-1]]}"
    return re.sub(r"\{([TQFE]):\w+\}", f, t)
