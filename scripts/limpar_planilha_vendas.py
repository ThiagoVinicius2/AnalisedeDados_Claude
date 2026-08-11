"""
CLI que aplica a limpeza (scripts/limpeza_core.py) em data/planilha_vendas.csv
e grava a planilha limpa e um relatorio em data/.

Uso:
    python3 scripts/limpar_planilha_vendas.py
"""

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from limpeza_core import COLUNAS_SAIDA, limpar_linhas  # noqa: E402

ENTRADA = Path(__file__).resolve().parent.parent / "data" / "raw" / "planilha_vendas.csv"
SAIDA = Path(__file__).resolve().parent.parent / "data" / "processed" / "planilha_vendas_limpa.csv"
RELATORIO = Path(__file__).resolve().parent.parent / "data" / "processed" / "relatorio_limpeza.txt"


def main():
    SAIDA.parent.mkdir(parents=True, exist_ok=True)

    with open(ENTRADA, encoding="utf-8", newline="") as f:
        linhas = list(csv.DictReader(f))

    resultado = limpar_linhas(linhas)
    linhas_limpas = resultado["linhas_limpas"]
    duplicatas_exatas_removidas = resultado["duplicatas_exatas_removidas"]
    alertas_por_pedido = resultado["alertas_por_pedido"]

    with open(SAIDA, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUNAS_SAIDA)
        writer.writeheader()
        writer.writerows(linhas_limpas)

    with open(RELATORIO, "w", encoding="utf-8") as f:
        f.write("RELATORIO DE LIMPEZA - planilha_vendas.csv\n")
        f.write("=" * 50 + "\n\n")
        f.write(f"Linhas originais: {len(linhas)}\n")
        f.write(f"Linhas na saida: {len(linhas_limpas)}\n\n")

        f.write(f"Duplicatas exatas removidas ({len(duplicatas_exatas_removidas)}):\n")
        for pid in duplicatas_exatas_removidas:
            f.write(f"  - Pedido {pid}\n")
        f.write("\n")

        f.write(f"Alertas de qualidade mantidos para revisao manual ({len(alertas_por_pedido)}):\n")
        for a in alertas_por_pedido:
            f.write(f"  - {a}\n")

    print(f"Arquivo limpo gerado em: {SAIDA}")
    print(f"Relatorio de limpeza gerado em: {RELATORIO}")
    print(f"Duplicatas exatas removidas: {len(duplicatas_exatas_removidas)}")
    print(f"Linhas com alertas para revisao manual: {len(alertas_por_pedido)}")


if __name__ == "__main__":
    main()
