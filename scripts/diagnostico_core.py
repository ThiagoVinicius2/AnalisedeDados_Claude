"""
Diagnostico generico "antes da limpeza": conta, para qualquer planilha no
mesmo formato de data/planilha_vendas.csv, quantas inconsistencias de cada
tipo existem. Usa as mesmas funcoes de normalizacao de limpeza_core.py para
que a contagem "isso vai ser corrigido" seja sempre consistente com o que a
limpeza de fato faz.
"""

from dataclasses import dataclass

from limpeza_core import limpar_linhas, normalizar_data, normalizar_texto_proprio


@dataclass
class Diagnostico:
    total_linhas: int
    datas_fora_do_padrao: int
    valores_ausentes: dict
    capitalizacao_inconsistente: dict
    status_fora_do_padrao: int
    duplicatas_exatas: int
    duplicatas_possiveis: int


def diagnosticar(linhas):
    valores_ausentes = {"Região": 0, "Representante": 0, "Receita": 0, "Status": 0}
    capitalizacao_inconsistente = {"Nome do Cliente": 0, "Região": 0, "Representante": 0, "Status": 0}
    datas_fora_do_padrao = 0
    status_fora_do_padrao = 0

    for linha in linhas:
        data_original = linha["Data do Pedido"].strip()
        try:
            data_norm = normalizar_data(data_original)
            if data_norm != data_original:
                datas_fora_do_padrao += 1
        except ValueError:
            datas_fora_do_padrao += 1

        for coluna in ("Região", "Representante", "Receita", "Status"):
            if not linha[coluna].strip():
                valores_ausentes[coluna] += 1

        for coluna in ("Nome do Cliente", "Região", "Representante"):
            valor = linha[coluna].strip()
            if valor and valor != valor.title():
                capitalizacao_inconsistente[coluna] += 1

        status = linha["Status"].strip()
        if status:
            if status != normalizar_texto_proprio(status):
                capitalizacao_inconsistente["Status"] += 1
            if status.lower() not in {"fechado ganho", "fechado perdido"}:
                status_fora_do_padrao += 1

    resultado_limpeza = limpar_linhas(linhas)
    duplicatas_exatas = len(resultado_limpeza["duplicatas_exatas_removidas"])
    duplicatas_possiveis = sum(
        1 for a in resultado_limpeza["alertas_por_pedido"] if "Possível duplicata" in a
    )

    return Diagnostico(
        total_linhas=len(linhas),
        datas_fora_do_padrao=datas_fora_do_padrao,
        valores_ausentes=valores_ausentes,
        capitalizacao_inconsistente=capitalizacao_inconsistente,
        status_fora_do_padrao=status_fora_do_padrao,
        duplicatas_exatas=duplicatas_exatas,
        duplicatas_possiveis=duplicatas_possiveis,
    )
