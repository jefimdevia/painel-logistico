"""
ETAPA 4 - DASHBOARD INTERATIVO (Streamlit)

Rodar:  streamlit run app.py
"""
import sqlite3
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

RAIZ = Path(__file__).resolve().parent
BANCO = RAIZ / "data" / "logistica.db"
QUALIDADE = RAIZ / "data" / "processed" / "relatorio_qualidade.csv"
META_OTD = 90.0  # meta de entregas no prazo (%)
AZUL, VERMELHO, CINZA = "#1F3A5F", "#C0392B", "#9AA5B1"

st.set_page_config(page_title="Painel Logístico", page_icon="🚚", layout="wide")
st.markdown("<style>[data-testid='stMetricValue']{font-size:1.75rem}</style>", unsafe_allow_html=True)
px.defaults.template = "plotly_white"


def brl(v, casas=2):
    return "R$ " + f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def brl_curto(v):
    """R$ 28,8 mi / R$ 950,3 mil - cabe no cartão do indicador."""
    if v >= 1e6:
        return "R$ " + f"{v / 1e6:.1f}".replace(".", ",") + " mi"
    if v >= 1e3:
        return "R$ " + f"{v / 1e3:.1f}".replace(".", ",") + " mil"
    return brl(v)


def pct(v, casas=1):
    return f"{v:.{casas}f}".replace(".", ",") + "%"


@st.cache_data
def carregar():
    if not BANCO.exists():
        st.error("Banco não encontrado. Rode antes: python src/gerar_dados.py e python src/tratar_dados.py")
        st.stop()
    with sqlite3.connect(BANCO) as con:
        df = pd.read_sql_query("SELECT * FROM fato_entregas", con,
                               parse_dates=["data_pedido", "data_prevista", "data_entrega"])
    return df


def kpis(df):
    entregues = df[df["status"] == "Entregue"]
    return {
        "pedidos": len(df),
        "faturamento": df["valor_pedido"].sum(),
        "ticket": df["valor_pedido"].mean() if len(df) else 0,
        "otd": 100 * entregues["no_prazo"].mean() if len(entregues) else 0,
        "devolucao": 100 * (df["status"] == "Devolvido").mean() if len(df) else 0,
        "lead_time": entregues["lead_time_dias"].mean() if len(entregues) else 0,
        "frete_pct": 100 * df["custo_frete"].sum() / df["valor_pedido"].sum() if len(df) else 0,
    }


df = carregar()

# ------------------------------------------------------------------ filtros
st.sidebar.header("Filtros")
dmin, dmax = df["data_pedido"].min().date(), df["data_pedido"].max().date()
periodo = st.sidebar.date_input("Período do pedido", (dmin, dmax), min_value=dmin, max_value=dmax,
                                format="DD/MM/YYYY")
regioes = st.sidebar.multiselect("Região", placeholder="Todas", options=sorted(df["regiao"].unique()))
rotas_opc = df[df["regiao"].isin(regioes)] if regioes else df
rotas = st.sidebar.multiselect("Rota", placeholder="Todas", options=sorted(rotas_opc["nome_rota"].unique()))
segmentos = st.sidebar.multiselect("Segmento do cliente", placeholder="Todos", options=sorted(df["segmento"].unique()))

f = df.copy()
if isinstance(periodo, tuple) and len(periodo) == 2:
    f = f[(f["data_pedido"].dt.date >= periodo[0]) & (f["data_pedido"].dt.date <= periodo[1])]
if regioes:
    f = f[f["regiao"].isin(regioes)]
if rotas:
    f = f[f["nome_rota"].isin(rotas)]
if segmentos:
    f = f[f["segmento"].isin(segmentos)]

st.sidebar.caption("Dados 100% fictícios, gerados para fins de portfólio.")

# ------------------------------------------------------------------ cabeçalho
st.title("🚚 Painel de Indicadores Logísticos")
st.caption("Distribuidora fictícia no Ceará • pedidos de jan/2025 a nov/2026 • "
           f"{len(f):,} pedidos no filtro".replace(",", "."))

if f.empty:
    st.warning("Nenhum pedido para os filtros escolhidos.")
    st.stop()

k = kpis(f)
c = st.columns(6)
c[0].metric("Pedidos", f"{k['pedidos']:,}".replace(",", "."))
c[1].metric("Faturamento", brl_curto(k["faturamento"]), help=brl(k["faturamento"]))
c[2].metric("Ticket médio", brl(k["ticket"], 0))
c[3].metric("Entregas no prazo (OTD)", pct(k["otd"]),
           f"{k['otd'] - META_OTD:+.1f}".replace(".", ",") + f" p.p. vs meta {META_OTD:.0f}%")
c[4].metric("Taxa de devolução", pct(k["devolucao"], 2))
c[5].metric("Frete / faturamento", pct(k["frete_pct"], 2))

# ------------------------------------------------------------------ dados agregados
mensal = (f.groupby("mes")
          .agg(faturamento=("valor_pedido", "sum"), pedidos=("id_pedido", "count"),
               otd=("no_prazo", "mean"))
          .reset_index())
mensal["otd"] *= 100

por_rota = (f[f["status"] == "Entregue"].groupby("nome_rota")
            .agg(otd=("no_prazo", "mean"), pedidos=("id_pedido", "count"))
            .reset_index())
por_rota["otd"] *= 100
por_rota = por_rota.sort_values("otd")

# ------------------------------------------------------------------ insights automáticos
pior = por_rota.iloc[0]
melhor_mes = mensal.loc[mensal["faturamento"].idxmax()]
pior_mes = mensal.loc[mensal["otd"].idxmin()]
top = f.groupby("nome_cliente")["valor_pedido"].sum().sort_values(ascending=False)
pct_top20 = 100 * top.head(20).sum() / top.sum()
abaixo_meta = (por_rota["otd"] < META_OTD).sum()

with st.container(border=True):
    st.markdown("**📌 Destaques do período filtrado**")
    st.markdown(
        f"- **{abaixo_meta} de {len(por_rota)} rotas** estão abaixo da meta de {META_OTD:.0f}% de entregas no prazo. "
        f"A pior é **{pior['nome_rota']}** ({pct(pior['otd'])}).\n"
        f"- O mês com pior pontualidade foi **{pior_mes['mes']}** ({pct(pior_mes['otd'])} no prazo).\n"
        f"- Maior faturamento mensal: **{melhor_mes['mes']}** ({brl(melhor_mes['faturamento'])}).\n"
        f"- Os **20 maiores clientes** concentram **{pct(pct_top20)}** do faturamento."
    )

# ------------------------------------------------------------------ gráficos
g1, g2 = st.columns(2)

with g1:
    st.subheader("Faturamento e pontualidade por mês")
    fig = go.Figure()
    fig.add_bar(x=mensal["mes"], y=mensal["faturamento"], name="Faturamento", marker_color=AZUL)
    fig.add_scatter(x=mensal["mes"], y=mensal["otd"], name="OTD %", yaxis="y2",
                    mode="lines+markers", line=dict(color=VERMELHO, width=2))
    fig.update_layout(yaxis=dict(title="Faturamento (R$)"),
                      yaxis2=dict(title="OTD %", overlaying="y", side="right", range=[50, 100]),
                      legend=dict(orientation="h", y=1.12), margin=dict(t=30, b=10), height=380, separators=",.")
    st.plotly_chart(fig, width="stretch")

with g2:
    st.subheader("Entregas no prazo por rota")
    cores = [VERMELHO if v < META_OTD else AZUL for v in por_rota["otd"]]
    fig = go.Figure(go.Bar(x=por_rota["otd"], y=por_rota["nome_rota"], orientation="h",
                           marker_color=cores, text=[pct(v) for v in por_rota["otd"]],
                           textposition="outside"))
    fig.add_vline(x=META_OTD, line_dash="dash", line_color=CINZA,
                  annotation_text=f"meta {META_OTD:.0f}%", annotation_position="top")
    fig.update_layout(xaxis=dict(range=[50, 105], title="OTD %"), margin=dict(t=30, b=10), height=380,
                      separators=",.")
    st.plotly_chart(fig, width="stretch")

g3, g4 = st.columns(2)

with g3:
    st.subheader("10 maiores clientes")
    top10 = top.head(10).sort_values().reset_index()
    fig = px.bar(top10, x="valor_pedido", y="nome_cliente", orientation="h",
                 labels={"valor_pedido": "Faturamento (R$)", "nome_cliente": ""},
                 color_discrete_sequence=[AZUL])
    fig.update_layout(margin=dict(t=10, b=10), height=380, separators=",.")
    st.plotly_chart(fig, width="stretch")

with g4:
    st.subheader("Custo de frete sobre o faturamento, por região")
    reg = f.groupby("regiao").agg(frete=("custo_frete", "sum"), fat=("valor_pedido", "sum")).reset_index()
    reg["frete_pct"] = 100 * reg["frete"] / reg["fat"]
    reg = reg.sort_values("frete_pct")
    fig = px.bar(reg, x="frete_pct", y="regiao", orientation="h", text=[pct(v, 2) for v in reg["frete_pct"]],
                 labels={"frete_pct": "Frete / faturamento (%)", "regiao": ""},
                 color_discrete_sequence=[AZUL])
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig.update_layout(margin=dict(t=10, b=10, r=40), height=380, separators=",.",
                      xaxis=dict(range=[0, reg["frete_pct"].max() * 1.2]))
    st.plotly_chart(fig, width="stretch")

# ------------------------------------------------------------------ detalhamento
st.subheader("Pedidos atrasados")
atrasados = (f[(f["status"] == "Entregue") & (f["dias_atraso"] > 0)]
             [["id_pedido", "data_pedido", "nome_cliente", "cidade", "nome_rota",
               "data_prevista", "data_entrega", "dias_atraso", "valor_pedido"]]
             .sort_values(["dias_atraso", "data_pedido"], ascending=[False, False]))
st.dataframe(
    atrasados, width="stretch", hide_index=True, height=300,
    column_config={
        "id_pedido": "Pedido", "nome_cliente": "Cliente", "cidade": "Cidade", "nome_rota": "Rota",
        "data_pedido": st.column_config.DateColumn("Pedido em", format="DD/MM/YYYY"),
        "data_prevista": st.column_config.DateColumn("Previsto", format="DD/MM/YYYY"),
        "data_entrega": st.column_config.DateColumn("Entregue", format="DD/MM/YYYY"),
        "dias_atraso": st.column_config.NumberColumn("Dias de atraso", format="%d"),
        "valor_pedido": st.column_config.NumberColumn("Valor (R$)", format="%.2f"),
    })
st.download_button("Baixar pedidos atrasados (CSV)",
                   atrasados.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
                   "pedidos_atrasados.csv", "text/csv")

if QUALIDADE.exists():
    with st.expander("🧹 Tratamento de dados aplicado na base"):
        st.dataframe(pd.read_csv(QUALIDADE, sep=";", encoding="utf-8-sig"), hide_index=True,
                     width="stretch")
