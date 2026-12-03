"""
ETAPA 2 - TRATAMENTO, CONSOLIDAÇÃO E CARGA (ETL)

Lê as 4 fontes brutas (data/raw), corrige os problemas de qualidade,
junta tudo numa base única e grava:
  - data/processed/base_entregas.csv  -> base tratada (usada no Power BI/Excel)
  - data/logistica.db                 -> banco SQLite (usado pelas consultas SQL)
  - data/processed/relatorio_qualidade.csv -> o que foi corrigido

Rodar:  python src/tratar_dados.py
"""
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
RAW = RAIZ / "data" / "raw"
PROC = RAIZ / "data" / "processed"
BANCO = RAIZ / "data" / "logistica.db"

qualidade = []  # registro de cada correção: (etapa, descrição, linhas afetadas)


def registrar(etapa, descricao, linhas):
    qualidade.append({"etapa": etapa, "descricao": descricao, "linhas_afetadas": int(linhas)})
    print(f"  [{etapa}] {descricao}: {linhas}")


def ler(nome):
    return pd.read_csv(RAW / nome, sep=";", encoding="utf-8-sig", dtype=str)


def converter_data(serie):
    """Aceita '2025-03-10' e '10/03/2025' na mesma coluna."""
    iso = pd.to_datetime(serie, format="%Y-%m-%d", errors="coerce")
    br = pd.to_datetime(serie, format="%d/%m/%Y", errors="coerce")
    return iso.fillna(br)


def converter_valor(serie):
    """Aceita '1234.56' e 'R$ 1.234,56'."""
    s = serie.astype(str).str.strip()
    eh_br = s.str.startswith("R$")
    s.loc[eh_br] = (s.loc[eh_br].str.replace("R$", "", regex=False).str.strip()
                    .str.replace(".", "", regex=False).str.replace(",", ".", regex=False))
    return pd.to_numeric(s, errors="coerce")


def main():
    print("Lendo fontes brutas...")
    pedidos, clientes = ler("pedidos.csv"), ler("clientes.csv")
    rotas, veiculos = ler("rotas.csv"), ler("veiculos.csv")
    rotas["km_viagem"] = pd.to_numeric(rotas["km_viagem"])
    veiculos["custo_km"] = pd.to_numeric(veiculos["custo_km"])
    veiculos["capacidade_kg"] = pd.to_numeric(veiculos["capacidade_kg"])

    print("Tratando dados...")
    # 1) duplicados
    antes = len(pedidos)
    pedidos = pedidos.drop_duplicates()
    registrar("pedidos", "linhas duplicadas removidas", antes - len(pedidos))

    # 2) datas em formatos diferentes
    for col in ["data_pedido", "data_prevista", "data_entrega"]:
        n_br = pedidos[col].str.contains("/", na=False).sum()
        pedidos[col] = converter_data(pedidos[col])
        registrar("pedidos", f"{col}: datas dd/mm/aaaa padronizadas", n_br)

    # 3) valores monetários como texto
    n_txt = pedidos["valor_pedido"].str.startswith("R$", na=False).sum()
    pedidos["valor_pedido"] = converter_valor(pedidos["valor_pedido"])
    registrar("pedidos", "valores 'R$ x.xxx,xx' convertidos para número", n_txt)

    # 4) status padronizado
    original = pedidos["status"].copy()
    pedidos["status"] = pedidos["status"].str.strip().str.capitalize()
    registrar("pedidos", "status com grafia diferente padronizado", (original != pedidos["status"]).sum())

    # 5) peso faltando -> mediana do peso por valor (R$/kg) do mesmo cliente
    pedidos["peso_kg"] = pd.to_numeric(pedidos["peso_kg"])
    faltando = pedidos["peso_kg"].isna()
    rs_kg = (pedidos["valor_pedido"] / pedidos["peso_kg"]).median()
    pedidos.loc[faltando, "peso_kg"] = (pedidos.loc[faltando, "valor_pedido"] / rs_kg).round(1)
    registrar("pedidos", "peso ausente estimado pela relação R$/kg mediana", faltando.sum())

    # 6) cidades com grafia diferente no cadastro
    original = clientes["cidade"].copy()
    clientes["cidade"] = clientes["cidade"].str.strip().str.title().replace({
        "Maracanau": "Maracanaú", "Juazeiro Do Norte": "Juazeiro do Norte",
        "Limoeiro Do Norte": "Limoeiro do Norte"})
    registrar("clientes", "nomes de cidade padronizados", (original != clientes["cidade"]).sum())

    # ---------------------------------------------------- consolidação
    base = (pedidos
            .merge(clientes, on="id_cliente", how="left", validate="many_to_one")
            .merge(rotas, on="id_rota", how="left", validate="many_to_one")
            .merge(veiculos, on="id_veiculo", how="left", validate="many_to_one"))
    sem_cadastro = base["nome_cliente"].isna().sum()
    registrar("consolidação", "pedidos sem cliente no cadastro", sem_cadastro)

    # ---------------------------------------------------- campos calculados
    base["mes"] = base["data_pedido"].dt.to_period("M").astype(str)
    base["dias_atraso"] = (base["data_entrega"] - base["data_prevista"]).dt.days
    base["entregue"] = base["status"].eq("Entregue")
    base["no_prazo"] = np.where(base["entregue"], base["dias_atraso"] <= 0, np.nan)
    base["lead_time_dias"] = (base["data_entrega"] - base["data_pedido"]).dt.days
    # custo estimado de frete: viagem rateada pela ocupação do veículo
    ocupacao = (base["peso_kg"] / base["capacidade_kg"]).clip(upper=1)
    base["custo_frete"] = (base["km_viagem"] * 2 * base["custo_km"] * ocupacao).round(2)  # ida e volta

    colunas = ["id_pedido", "data_pedido", "mes", "id_cliente", "nome_cliente", "cidade", "segmento",
               "id_rota", "nome_rota", "regiao", "km_viagem", "id_veiculo", "tipo", "peso_kg",
               "valor_pedido", "custo_frete", "data_prevista", "data_entrega", "status",
               "dias_atraso", "lead_time_dias", "no_prazo"]
    base = base[colunas].sort_values("data_pedido")

    # ---------------------------------------------------- gravação
    PROC.mkdir(parents=True, exist_ok=True)
    base.to_csv(PROC / "base_entregas.csv", index=False, sep=";", encoding="utf-8-sig", decimal=",")
    pd.DataFrame(qualidade).to_csv(PROC / "relatorio_qualidade.csv", index=False, sep=";", encoding="utf-8-sig")

    with sqlite3.connect(BANCO) as con:
        fato = base.copy()
        for c in ["data_pedido", "data_prevista", "data_entrega"]:
            fato[c] = fato[c].dt.strftime("%Y-%m-%d")
        fato.to_sql("fato_entregas", con, if_exists="replace", index=False)
        clientes.to_sql("dim_clientes", con, if_exists="replace", index=False)
        rotas.to_sql("dim_rotas", con, if_exists="replace", index=False)
        veiculos.to_sql("dim_veiculos", con, if_exists="replace", index=False)

    print(f"\nBase tratada: {len(base)} pedidos | banco: {BANCO.name}")


if __name__ == "__main__":
    main()
