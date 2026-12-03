"""
ETAPA 3 - RELATÓRIO GERENCIAL EM EXCEL

Executa as consultas de sql/kpis.sql no banco SQLite e gera
reports/relatorio_gerencial.xlsx, com uma aba por indicador e a base
tratada completa (pronta para importar no Power BI).

Rodar:  python src/relatorio.py
"""
import re
import sqlite3
from pathlib import Path

import pandas as pd
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

RAIZ = Path(__file__).resolve().parent.parent
BANCO = RAIZ / "data" / "logistica.db"
SQL = RAIZ / "sql" / "kpis.sql"
SAIDA = RAIZ / "reports" / "relatorio_gerencial.xlsx"


def carregar_consultas(caminho=SQL):
    """Separa o arquivo .sql em {nome: consulta} usando os marcadores '-- name:'."""
    texto = caminho.read_text(encoding="utf-8")
    partes = re.split(r"^-- name:\s*(\w+)\s*$", texto, flags=re.MULTILINE)
    return {partes[i]: partes[i + 1].strip() for i in range(1, len(partes), 2)}


def executar(nome, con=None):
    consultas = carregar_consultas()
    if con is None:
        with sqlite3.connect(BANCO) as con:
            return pd.read_sql_query(consultas[nome], con)
    return pd.read_sql_query(consultas[nome], con)


def formatar_aba(ws):
    azul = PatternFill("solid", fgColor="1F3A5F")
    for cel in ws[1]:
        cel.font = Font(bold=True, color="FFFFFF")
        cel.fill = azul
    for i, col in enumerate(ws.columns, start=1):
        largura = max(len(str(c.value)) if c.value is not None else 0 for c in col)
        ws.column_dimensions[get_column_letter(i)].width = min(largura + 3, 40)
    ws.freeze_panes = "A2"


def main():
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    abas = {
        "Resumo": "resumo_geral", "Por mês": "por_mes", "Por rota": "por_rota",
        "Top clientes (ABC)": "top_clientes", "Por segmento": "por_segmento", "Frota": "por_veiculo",
    }
    with sqlite3.connect(BANCO) as con, pd.ExcelWriter(SAIDA, engine="openpyxl") as xl:
        for aba, consulta in abas.items():
            df = executar(consulta, con)
            if aba == "Resumo":  # resumo fica mais legível na vertical
                df = df.T.reset_index()
                df.columns = ["indicador", "valor"]
            df.to_excel(xl, sheet_name=aba, index=False)
            print(f"  aba '{aba}': {len(df)} linhas")
        base = pd.read_sql_query("SELECT * FROM fato_entregas", con)
        base.to_excel(xl, sheet_name="Base tratada", index=False)
        for ws in xl.book.worksheets:
            formatar_aba(ws)
    print(f"\nRelatório salvo em {SAIDA}")


if __name__ == "__main__":
    main()
