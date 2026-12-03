"""
Roda o pipeline inteiro: gera os dados -> trata e carrega no SQLite -> gera o relatório Excel.

Rodar:  python run_pipeline.py
Depois: streamlit run app.py
"""
import runpy
from pathlib import Path

SRC = Path(__file__).resolve().parent / "src"

for etapa in ["gerar_dados.py", "tratar_dados.py", "relatorio.py"]:
    print(f"\n===== {etapa} =====")
    runpy.run_path(str(SRC / etapa), run_name="__main__")

print("\nPronto! Para abrir o painel: streamlit run app.py")
