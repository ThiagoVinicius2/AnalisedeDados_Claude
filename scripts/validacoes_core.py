"""
Checagens genericas (nao amarradas a IDs de um arquivo especifico) que
confirmam que uma planilha ja limpa (saida de limpeza_core.limpar_linhas)
respeita as regras do diagnostico. Usado pelo script de teste da planilha de
exemplo e pelo app Streamlit (para validar qualquer arquivo que o usuario suba).
"""

import re
from datetime import datetime
from dataclasses import dataclass

from limpeza_core import COLUNAS_SAIDA, RUIDO_OBSERVACOES

STATUS_VALIDOS = {"Fechado Ganho", "Fechado Perdido"}
REGEX_DATA = re.compile(r"^\d{2}/\d{2}/\d{4}$")


@dataclass
class ResultadoValidacao:
    nome: str
    ok: bool
    detalhe: str = ""


def _titulo_ou_nao_informado(valor):
    return valor == "Não Informado" or valor == valor.title()


def checar_colunas(linhas_limpas):
    if not linhas_limpas:
        return ResultadoValidacao("Colunas esperadas presentes", True, "arquivo vazio, nada a checar")
    colunas = list(linhas_limpas[0].keys())
    ok = colunas == COLUNAS_SAIDA
    return ResultadoValidacao("Colunas esperadas presentes", ok, "" if ok else f"encontrado: {colunas}")


def checar_ids_unicos(linhas_limpas):
    ids = [l["ID Pedido"] for l in linhas_limpas]
    dup = {i for i in ids if ids.count(i) > 1}
    ok = len(dup) == 0
    return ResultadoValidacao("IDs de pedido únicos", ok, "" if ok else f"IDs repetidos: {sorted(dup)}")


def checar_datas_formato(linhas_limpas):
    invalidas = [l["ID Pedido"] for l in linhas_limpas if not REGEX_DATA.match(l["Data do Pedido"])]
    ok = not invalidas
    return ResultadoValidacao("Todas as datas em DD/MM/AAAA", ok, "" if ok else f"pedidos: {invalidas}")


def checar_datas_validas(linhas_limpas):
    invalidas = []
    for l in linhas_limpas:
        try:
            datetime.strptime(l["Data do Pedido"], "%d/%m/%Y")
        except ValueError:
            invalidas.append(l["ID Pedido"])
    ok = not invalidas
    return ResultadoValidacao("Todas as datas são datas reais", ok, "" if ok else f"pedidos: {invalidas}")


def checar_capitalizacao(linhas_limpas):
    problemas = []
    for l in linhas_limpas:
        if not _titulo_ou_nao_informado(l["Região"]):
            problemas.append(f"{l['ID Pedido']} (Região)")
        if not _titulo_ou_nao_informado(l["Representante"]):
            problemas.append(f"{l['ID Pedido']} (Representante)")
        if l["Nome do Cliente"] != l["Nome do Cliente"].title():
            problemas.append(f"{l['ID Pedido']} (Nome do Cliente)")
    ok = not problemas
    return ResultadoValidacao("Nome/Região/Representante em Title Case", ok, "" if ok else f"pedidos: {problemas}")


def checar_status_padronizado(linhas_limpas):
    invalidos = [(l["ID Pedido"], l["Status"]) for l in linhas_limpas if l["Status"] not in STATUS_VALIDOS]
    ok = not invalidos
    return ResultadoValidacao("Status restrito a Fechado Ganho/Fechado Perdido", ok, "" if ok else f"{invalidos}")


def checar_receita_numerica(linhas_limpas):
    problemas = []
    for l in linhas_limpas:
        valor = l["Receita"]
        if not valor:
            continue
        if "R$" in valor:
            problemas.append(l["ID Pedido"])
            continue
        try:
            float(valor)
        except ValueError:
            problemas.append(l["ID Pedido"])
    ok = not problemas
    return ResultadoValidacao("Receita numérica, sem prefixo de moeda", ok, "" if ok else f"pedidos: {problemas}")


def checar_regiao_representante_preenchidos(linhas_limpas):
    problemas = [
        l["ID Pedido"] for l in linhas_limpas
        if not l["Região"].strip() or not l["Representante"].strip()
    ]
    ok = not problemas
    return ResultadoValidacao("Região e Representante nunca em branco", ok, "" if ok else f"pedidos: {problemas}")


def checar_sem_duplicata_exata(linhas_limpas):
    chaves = [
        (l["Nome do Cliente"].lower(), l["Data do Pedido"], l["Receita"], l["Produto"].lower())
        for l in linhas_limpas
    ]
    ok = len(chaves) == len(set(chaves))
    return ResultadoValidacao("Nenhuma duplicata exata remanescente", ok)


def checar_observacoes_sem_ruido(linhas_limpas):
    problemas = [
        l["ID Pedido"] for l in linhas_limpas
        if l["Observações"].strip().lower() in RUIDO_OBSERVACOES
    ]
    ok = not problemas
    return ResultadoValidacao("Observações sem ruído de qualidade de dados", ok, "" if ok else f"pedidos: {problemas}")


CHECAGENS = [
    checar_colunas,
    checar_ids_unicos,
    checar_datas_formato,
    checar_datas_validas,
    checar_capitalizacao,
    checar_status_padronizado,
    checar_receita_numerica,
    checar_regiao_representante_preenchidos,
    checar_sem_duplicata_exata,
    checar_observacoes_sem_ruido,
]


def validar_planilha(linhas_limpas):
    return [checagem(linhas_limpas) for checagem in CHECAGENS]
