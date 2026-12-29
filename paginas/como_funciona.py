"""Como funciona, em linguagem simples, para quem vai usar o alerta."""
import streamlit as st

from comum import RAIZ, n, pct, relatorio
from estilo import passos, topo

av = relatorio("avaliacao")
g, dez = av["geral"], av["por_mes"]["2026-12"]
prog = av["referencias"]["corte já embutido na programação do ONS"]

topo("Como funciona", "Do dado público ao aviso de corte, passo a passo. Aqui está o que o aplicativo faz, quanto ele acerta e o que ele não consegue prever.")

st.subheader("O problema")
st.write("Usinas eólicas e solares às vezes precisam gerar menos do que poderiam, porque sobra energia no sistema ou porque uma linha de transmissão está no limite. "
         "Quem dá a ordem é o ONS, o operador do sistema elétrico. A energia que deixa de ser gerada se perde.")
st.write("Saber, na véspera, em que horas isso deve acontecer ajuda a marcar manutenções, planejar baterias e preparar a operação.")

st.subheader("O caminho até o aviso")
passos([
    ("Reunir os dados da véspera", "À noite, o aplicativo junta a programação que o ONS publica para o dia seguinte, cinco previsões de vento e sol e os cortes medidos até dois dias antes."),
    ("Estimar a geração possível", "Um modelo calcula quanto cada usina conseguiria gerar em cada hora, com o vento e o sol previstos."),
    ("Calcular a chance de corte", "Outro modelo compara essa geração com a carga do país, com o que o ONS programou e com os cortes recentes da usina e dos vizinhos."),
    ("Dar o aviso", f"Quando a chance chega a {pct(av['limiar'])}, a hora entra no aviso. Você pode mudar esse limite na barra lateral do alerta."),
    ("Conferir depois", "Quando o ONS publica o que aconteceu, o resultado entra na aba “Avisos e cortes medidos”, com acertos e erros."),
])
st.image(str(RAIZ / "documentacao" / "figuras" / "linha_do_tempo.png"), width=760, caption="O que se sabe em cada momento. D é o dia previsto.")

st.subheader("Quanto o alerta acerta")
k = st.columns(3)
k[0].metric("Das horas com corte, foram avisadas", pct(g["recall"]))
k[1].metric("Dos avisos, viraram corte", pct(g["precisao"]))
k[2].metric("Dos avisos, foram alarmes falsos", pct(1 - g["precisao"]))
st.write(f"Isso foi medido em {av['dias']} dias que o modelo não tinha visto. Na prática, **cerca de 3 em cada 10 avisos são alarmes falsos**, e em dezembro de 2026 foram "
         f"{n(10 * (1 - dez['precisao']))} em cada 10. A programação do ONS, sozinha, avisa {pct(prog['recall'])} das horas de corte.")

st.subheader("Como a bateria é simulada")
st.write("A simulação usa os cortes que já aconteceram nos últimos 12 meses, hora a hora. Por isso, o erro da previsão não entra na conta.")
passos([
    ("Carrega", "A bateria só recebe energia que seria cortada."),
    ("Espera", "Enquanto o ONS limita a usina, ela guarda a energia."),
    ("Entrega", "Quando o ONS libera, ela descarrega até o limite da conexão da usina."),
])

st.subheader("O que o aplicativo não faz")
st.warning(f"**Não diz com precisão quanta energia cada usina vai perder.** Essa estimativa erra {pct(g['wape_usina_dia'])}: a cada 100 MWh cortados, erra em média {n(100 * g['wape_usina_dia'])}, "
           "para mais ou para menos. Ela aparece só na aba “Detalhes: energia” e não deve ser usada para prometer uma perda.")
st.markdown("- Não prevê falhas de linha nem decisões tomadas pelo ONS no próprio dia.\n"
            "- Não calcula o rateio financeiro dos cortes entre as usinas, criado pela ANEEL em outubro de 2026.\n"
            "- Não se atualiza sozinho: a data dos avisos aparece no alto da página do alerta.")

st.subheader("Palavras usadas")
for t, d in [("Corte de geração", "Redução da geração de uma usina por ordem do ONS. No setor, também se diz *constrained-off* ou *curtailment*."),
             ("Corte relevante", "Hora em que a usina perde pelo menos 5% da sua capacidade. É o que o alerta tenta avisar."),
             ("Conjunto", "Grupo de usinas próximas que o ONS opera e mede como se fosse uma só."),
             ("Alarme falso", "Hora avisada em que o corte não aconteceu."),
             ("Limiar", "Chance mínima para o aplicativo dar o aviso. Mais alto, menos alarmes falsos e mais cortes sem aviso."),
             ("CMO", "Custo marginal de operação, calculado pelo ONS. Serve de ponto de partida para o preço da energia no estudo de bateria.")]:
    with st.expander(t):
        st.write(d)
st.write("Quer o detalhe do método, das fontes e da validação?")
st.page_link("paginas/documentacao.py", label="Abrir a documentação técnica", icon=":material/description:")
