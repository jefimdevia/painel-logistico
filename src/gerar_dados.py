"""
ETAPA 1 - GERAÇÃO DOS DADOS (simulados)

Cria uma base FICTÍCIA de uma distribuidora no Ceará, vinda de 4 "fontes"
diferentes, como acontece em empresas reais:
  - pedidos.csv   -> exportado do ERP (com problemas de qualidade de propósito)
  - clientes.csv  -> cadastro comercial
  - rotas.csv     -> planejamento logístico
  - veiculos.csv  -> frota

Os problemas inseridos (datas em formatos diferentes, valores como texto,
status escritos de jeitos diferentes, linhas duplicadas, cidades com grafia
errada) existem para mostrar a etapa de tratamento em tratar_dados.py.

Rodar:  python src/gerar_dados.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

SEMENTE = 42  # semente fixa: todo mundo que rodar gera a mesma base
N_PEDIDOS = 6000
PASTA_RAW = Path(__file__).resolve().parent.parent / "data" / "raw"

rng = np.random.default_rng(SEMENTE)

# ---------------------------------------------------------------- rotas
ROTAS = [
    # id, nome, região, km médio da viagem, cidades atendidas
    ("R01", "Fortaleza Centro/Leste", "Metropolitana", 35, ["Fortaleza", "Eusébio", "Aquiraz"]),
    ("R02", "Fortaleza Oeste/Caucaia", "Metropolitana", 45, ["Fortaleza", "Caucaia", "Maranguape"]),
    ("R03", "Maracanaú/Itaitinga", "Metropolitana", 40, ["Maracanaú", "Itaitinga", "Pacatuba"]),
    ("R04", "Horizonte/Pacajus", "Metropolitana", 70, ["Horizonte", "Pacajus"]),
    ("R05", "Sertão Central", "Sertão Central", 330, ["Quixadá", "Canindé"]),
    ("R06", "Vale do Jaguaribe", "Jaguaribe", 380, ["Russas", "Limoeiro do Norte"]),
    ("R07", "Zona Norte", "Norte", 470, ["Sobral", "Crateús"]),
    ("R08", "Cariri", "Cariri", 1020, ["Juazeiro do Norte", "Crato", "Barbalha", "Iguatu"]),
]
rotas = pd.DataFrame(
    [(r[0], r[1], r[2], r[3]) for r in ROTAS],
    columns=["id_rota", "nome_rota", "regiao", "km_viagem"],
)
cidade_para_rota = {c: r[0] for r in ROTAS for c in r[4]}

# ---------------------------------------------------------------- veículos
veiculos = pd.DataFrame({
    "id_veiculo": [f"V{i:02d}" for i in range(1, 13)],
    "tipo": ["VUC"] * 4 + ["Toco"] * 5 + ["Truck"] * 3,
    "capacidade_kg": [3000] * 4 + [6000] * 5 + [12000] * 3,
    "custo_km": [2.10] * 4 + [3.20] * 5 + [4.60] * 3,  # R$/km
})

# ---------------------------------------------------------------- clientes
SEGMENTOS = ["Supermercado", "Mercearia", "Atacarejo", "Farmácia", "Conveniência"]
prefixos = {  # nome do cliente coerente com o segmento
    "Supermercado": ["Supermercado", "Super"], "Mercearia": ["Mercadinho", "Mercearia", "Mercantil"],
    "Atacarejo": ["Atacarejo", "Atacadão"], "Farmácia": ["Farmácia", "Drogaria"],
    "Conveniência": ["Conveniência", "Loja"],
}
sobrenomes = ["Sol Nascente", "Boa Vista", "Três Irmãos", "São José", "Bom Preço", "Nordeste",
              "Central", "Avenida", "Progresso", "Esperança", "Família", "Popular", "Cearense",
              "Estrela", "Aurora", "Primavera", "do Povo", "Ideal", "Real", "Vitória"]
cidades = list(cidade_para_rota.keys())
# Fortaleza e região metropolitana concentram mais clientes
pesos_cidade = np.array([6 if c in ("Fortaleza",) else 2 if cidade_para_rota[c] in ("R01", "R02", "R03", "R04") else 1
                         for c in cidades], dtype=float)
pesos_cidade /= pesos_cidade.sum()

n_clientes = 320
segmento = rng.choice(SEGMENTOS, size=n_clientes, p=[0.25, 0.35, 0.10, 0.15, 0.15])
clientes = pd.DataFrame({
    "id_cliente": [f"C{i:04d}" for i in range(1, n_clientes + 1)],
    "nome_cliente": [f"{rng.choice(prefixos[s])} {rng.choice(sobrenomes)} {i}" for i, s in enumerate(segmento, 1)],
    "cidade": rng.choice(cidades, size=n_clientes, p=pesos_cidade),
    "segmento": segmento,
})
# Problema de qualidade: grafias diferentes da mesma cidade no cadastro
erros_cidade = {"Juazeiro do Norte": "juazeiro do norte", "Maracanaú": "Maracanau", "Fortaleza": "FORTALEZA "}
for certa, errada in erros_cidade.items():
    idx = clientes.index[clientes["cidade"] == certa]
    trocar = rng.choice(idx, size=max(1, len(idx) // 4), replace=False)
    clientes.loc[trocar, "cidade"] = errada

# ---------------------------------------------------------------- pedidos
# Clientes grandes compram mais (distribuição log-normal: poucos clientes concentram o volume)
peso_cliente = rng.lognormal(0, 0.9, n_clientes)
peso_cliente /= peso_cliente.sum()

inicio, fim = pd.Timestamp("2025-01-02"), pd.Timestamp("2026-11-30")
dias = (fim - inicio).days
data_pedido = inicio + pd.to_timedelta(rng.integers(0, dias, N_PEDIDOS), unit="D")

id_cliente = rng.choice(clientes["id_cliente"], size=N_PEDIDOS, p=peso_cliente)
cidade_cli = clientes.set_index("id_cliente")["cidade"]
cidade_correta = {v: k for k, v in erros_cidade.items()}
id_rota = [cidade_para_rota[cidade_correta.get(cidade_cli[c], cidade_cli[c])] for c in id_cliente]

# prazo prometido: metropolitana 1-2 dias, interior 3-5 dias
km = rotas.set_index("id_rota")["km_viagem"]
prazo = np.array([rng.integers(1, 3) if km[r] < 100 else rng.integers(3, 6) for r in id_rota])
data_prevista = data_pedido + pd.to_timedelta(prazo, unit="D")

# atraso: rotas longas e meses de dezembro atrasam mais
prob_atraso = np.array([0.08 if km[r] < 100 else 0.18 if km[r] < 600 else 0.27 for r in id_rota])
prob_atraso = prob_atraso + np.where(data_pedido.month == 12, 0.10, 0)
atrasou = rng.random(N_PEDIDOS) < prob_atraso
dias_atraso = np.where(atrasou, rng.integers(1, 6, N_PEDIDOS), -rng.integers(0, 2, N_PEDIDOS))
data_entrega = data_prevista + pd.to_timedelta(dias_atraso, unit="D")

peso_kg = np.round(rng.gamma(2.0, 180, N_PEDIDOS) + 20, 1)
valor = np.round(peso_kg * rng.uniform(9, 16, N_PEDIDOS), 2)

# veículo conforme o peso
tipo_veic = np.where(peso_kg < 400, "VUC", np.where(peso_kg < 900, "Toco", "Truck"))
id_veiculo = [rng.choice(veiculos.loc[veiculos["tipo"] == t, "id_veiculo"]) for t in tipo_veic]

status = rng.choice(["Entregue", "Devolvido"], size=N_PEDIDOS, p=[0.965, 0.035]).astype(object)
recentes = data_pedido > fim - pd.Timedelta(days=4)
status[recentes] = "Em rota"

pedidos = pd.DataFrame({
    "id_pedido": [f"P{i:06d}" for i in range(1, N_PEDIDOS + 1)],
    "data_pedido": data_pedido,
    "id_cliente": id_cliente,
    "id_rota": id_rota,
    "id_veiculo": id_veiculo,
    "peso_kg": peso_kg,
    "valor_pedido": valor,
    "data_prevista": data_prevista,
    "data_entrega": data_entrega,
    "status": status,
})
pedidos.loc[pedidos["status"] == "Em rota", "data_entrega"] = pd.NaT

# ---------------- inserindo problemas típicos de exportação de ERP --------------
# 1) datas como texto em formatos diferentes
for col in ["data_pedido", "data_prevista", "data_entrega"]:
    texto = pedidos[col].dt.strftime("%Y-%m-%d")
    br = rng.random(N_PEDIDOS) < 0.30
    texto[br] = pedidos.loc[br, col].dt.strftime("%d/%m/%Y")
    pedidos[col] = texto.where(pedidos[col].notna(), "")

# 2) valores monetários como texto "R$ 1.234,56" em parte das linhas
fmt_br = rng.random(N_PEDIDOS) < 0.25
pedidos["valor_pedido"] = pedidos["valor_pedido"].astype(object)
pedidos.loc[fmt_br, "valor_pedido"] = pedidos.loc[fmt_br, "valor_pedido"].map(
    lambda v: "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))

# 3) status escrito de jeitos diferentes
variacoes = {"Entregue": ["Entregue", "entregue", "ENTREGUE", "Entregue "], "Devolvido": ["Devolvido", "devolvido"],
             "Em rota": ["Em rota", "EM ROTA"]}
pedidos["status"] = [rng.choice(variacoes[s]) for s in pedidos["status"]]

# 4) alguns pesos faltando
pedidos.loc[rng.choice(N_PEDIDOS, 40, replace=False), "peso_kg"] = np.nan

# 5) linhas duplicadas (o ERP exportou duas vezes)
pedidos = pd.concat([pedidos, pedidos.sample(75, random_state=SEMENTE)]).sample(frac=1, random_state=SEMENTE)

# ---------------------------------------------------------------- salvar
PASTA_RAW.mkdir(parents=True, exist_ok=True)
pedidos.to_csv(PASTA_RAW / "pedidos.csv", index=False, sep=";", encoding="utf-8-sig")
clientes.to_csv(PASTA_RAW / "clientes.csv", index=False, sep=";", encoding="utf-8-sig")
rotas.to_csv(PASTA_RAW / "rotas.csv", index=False, sep=";", encoding="utf-8-sig")
veiculos.to_csv(PASTA_RAW / "veiculos.csv", index=False, sep=";", encoding="utf-8-sig")

print(f"Base bruta gerada em {PASTA_RAW}")
print(f"  pedidos: {len(pedidos)} linhas (inclui duplicadas de propósito)")
print(f"  clientes: {len(clientes)} | rotas: {len(rotas)} | veículos: {len(veiculos)}")
