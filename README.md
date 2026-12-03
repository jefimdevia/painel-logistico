# 🚚 Painel de Indicadores Logísticos

Projeto de análise de dados para uma **distribuidora fictícia no Ceará**. Ele cobre o caminho completo:
**dados brutos de várias fontes → tratamento e consolidação → banco SQL → indicadores (KPIs) → dashboard interativo e relatório gerencial em Excel**.

> ⚠️ Todos os dados são **fictícios**, gerados por script para fins de portfólio. Nenhum dado real de empresa ou cliente foi usado.

![Dashboard](docs/dashboard.png)

---

## Perguntas de negócio respondidas

1. Estamos entregando no prazo? Quais rotas estão abaixo da meta?
2. Em quais meses a pontualidade cai?
3. Quanto o frete pesa sobre o faturamento em cada região?
4. Quais clientes concentram o faturamento (curva ABC)?
5. Quais pedidos atrasaram, e em quanto?

## Principais achados (base simulada)

- **Entregas no prazo (OTD) de 88,4%**, abaixo da meta de 90%.
- **4 das 8 rotas** estão abaixo da meta. A pior é **Cariri (73,1%)**, a rota mais longa.
- **Dezembro/2025** teve a pior pontualidade (75,6%), o que indica pico sazonal de demanda.
- No Cariri, o **frete consome 9,35% do faturamento**, contra 0,42% na região Metropolitana.
- Os **20 maiores clientes** concentram **25,6%** do faturamento.

**Recomendações:** revisar o prazo prometido e a frequência da rota Cariri (por exemplo, com um centro de cross-docking no interior), reforçar a frota em dezembro e priorizar no atendimento os clientes da classe A.

---

## Como o projeto funciona

```
data/raw/  (4 fontes com problemas)      src/gerar_dados.py
   pedidos.csv  clientes.csv                    │
   rotas.csv    veiculos.csv                    ▼
                                         src/tratar_dados.py   ← limpeza, padronização e junção
                                                │
             data/processed/base_entregas.csv ◄─┤
             data/logistica.db (SQLite)       ◄─┘
                                                │
              sql/kpis.sql  (consultas dos KPIs)│
                     │                          │
                     ▼                          ▼
        src/relatorio.py → reports/relatorio_gerencial.xlsx
        app.py (Streamlit) → dashboard interativo
```

### Tratamento de dados aplicado
A base bruta simula problemas comuns de exportação de ERP. O script `tratar_dados.py` corrige e **registra** cada um deles (aba "Tratamento de dados" no painel):

| Problema | Correção |
|---|---|
| Linhas duplicadas | Remoção de duplicados |
| Datas em `aaaa-mm-dd` e `dd/mm/aaaa` | Conversão para data única |
| Valores como texto `R$ 1.234,56` | Conversão para número |
| Status como `entregue`, `ENTREGUE`, `Entregue ` | Padronização |
| Peso ausente | Estimativa pela relação R$/kg mediana |
| Cidades com grafias diferentes | Padronização do cadastro |

### Indicadores (KPIs)

| KPI | Definição |
|---|---|
| **OTD** (On-Time Delivery) | % de pedidos entregues até a data prevista |
| **Atraso médio** | Média de dias de atraso entre os pedidos atrasados |
| **Lead time** | Dias entre o pedido e a entrega |
| **Taxa de devolução** | % de pedidos devolvidos |
| **Frete / faturamento** | Custo estimado de frete ÷ faturamento |
| **Ticket médio** | Faturamento ÷ nº de pedidos |
| **Curva ABC** | Clientes A (até 80% do faturamento acumulado), B (até 95%) e C |

As consultas estão em [`sql/kpis.sql`](sql/kpis.sql). Elas usam `CASE`, `GROUP BY`, CTE (`WITH`) e funções de janela (`SUM() OVER`).

---

## Como rodar (Windows)

```bash
# 1. criar e ativar ambiente virtual
python -m venv .venv
.venv\Scripts\activate

# 2. instalar dependências
pip install -r requirements.txt

# 3. gerar dados, tratar e montar o relatório
python run_pipeline.py

# 4. abrir o dashboard no navegador
streamlit run app.py
```

O relatório gerencial fica em `reports/relatorio_gerencial.xlsx`, com abas Resumo, Por mês, Por rota, Top clientes (ABC), Por segmento, Frota e Base tratada.

## Usando no Power BI

1. **Obter dados → Excel** → `reports/relatorio_gerencial.xlsx` → aba **Base tratada**.
2. Medidas DAX sugeridas:

```DAX
Faturamento = SUM(fato_entregas[valor_pedido])
Pedidos = COUNTROWS(fato_entregas)
Ticket Médio = DIVIDE([Faturamento], [Pedidos])
OTD % = DIVIDE(
    CALCULATE(COUNTROWS(fato_entregas), fato_entregas[status] = "Entregue", fato_entregas[dias_atraso] <= 0),
    CALCULATE(COUNTROWS(fato_entregas), fato_entregas[status] = "Entregue"))
Frete % = DIVIDE(SUM(fato_entregas[custo_frete]), [Faturamento])
```

## Estrutura

```
├── app.py                 # dashboard Streamlit
├── run_pipeline.py        # roda todas as etapas
├── src/
│   ├── gerar_dados.py     # gera a base fictícia (com problemas de qualidade)
│   ├── tratar_dados.py    # ETL: limpeza, consolidação, SQLite
│   └── relatorio.py       # executa o SQL e gera o Excel
├── sql/kpis.sql           # consultas dos indicadores
├── reports/               # relatório gerencial (.xlsx)
└── docs/dashboard.png
```

## Tecnologias
Python · pandas · SQL (SQLite) · Streamlit · Plotly · Excel (openpyxl) · Power BI

---

**Cicero Jeferson Santos de Araújo**: Análise e Desenvolvimento de Sistemas (UFCA)
[LinkedIn](https://www.linkedin.com/in/jeferson-santos-61175833b) · [GitHub](https://github.com/jefimdevia)
