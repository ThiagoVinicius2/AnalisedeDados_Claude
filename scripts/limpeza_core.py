"""
Logica pura de limpeza de planilhas de vendas (sem I/O de arquivo), para ser
reutilizada tanto pelo script de linha de comando (limpar_planilha_vendas.py)
quanto pelo app Streamlit (app.py).

Corrige:
- datas em formatos mistos -> padronizadas para DD/MM/AAAA
- capitalizacao mista em Nome do Cliente, Regiao, Representante e Status -> Title Case
- status "closed won" e status na coluna errada -> mapeados/realocados
- Receita em texto ("R$ 1234.00") -> numero (float)
- valores ausentes em Regiao/Representante -> marcados como "Nao Informado"
- duplicatas exatas -> removidas (mantem a 1a ocorrencia)
- duplicatas possiveis (mesmo cliente/produto/receita, data diferente) -> sinalizadas, nao removidas
- notas de qualidade de dados na coluna Observacoes -> movidas para a coluna Alertas_Qualidade
"""

import re
import unicodedata
from collections import Counter

COLUNAS_ENTRADA_OBRIGATORIAS = [
    "ID Pedido", "Nome do Cliente", "Região", "Representante",
    "Data do Pedido", "Receita", "Produto", "Status", "Observações",
]

COLUNAS_SAIDA = [
    "ID Pedido", "Nome do Cliente", "Região", "Representante",
    "Data do Pedido", "Receita", "Produto", "Status", "Observações",
    "Alertas_Qualidade",
]

MESES = {
    "jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6,
    "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12,
}

STATUS_MAP = {
    "fechado ganho": "Fechado Ganho",
    "closed won": "Fechado Ganho",
    "fechado perdido": "Fechado Perdido",
    "closed lost": "Fechado Perdido",
}

RUIDO_OBSERVACOES = {
    "duplicado", "possível duplicado", "possivel duplicado",
    "receita ausente", "sem representante", "fechado perdido",
    "fechado ganho",
}


def remover_acentos(texto):
    nfkd = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def normalizar_data(data_str):
    s = data_str.strip()

    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", s)
    if m:
        dia, mes, ano = m.groups()
        return f"{int(dia):02d}/{int(mes):02d}/{ano}"

    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})$", s)
    if m:
        ano, mes, dia = m.groups()
        return f"{int(dia):02d}/{int(mes):02d}/{ano}"

    m = re.match(r"^(\d{1,2})\s+([A-Za-zçÇãÃéÉíÍóÓúÚâÂêÊôÔ]+)\.?\s+(\d{4})$", s)
    if m:
        dia, mes_nome, ano = m.groups()
        chave = remover_acentos(mes_nome.lower())[:3]
        mes = MESES.get(chave)
        if mes:
            return f"{int(dia):02d}/{mes:02d}/{ano}"

    raise ValueError(f"Formato de data nao reconhecido: {data_str!r}")


def normalizar_receita(receita_str):
    s = receita_str.strip()
    if not s:
        return None
    numero = re.sub(r"[^\d.,-]", "", s).replace(",", ".")
    return round(float(numero), 2)


def normalizar_texto_proprio(valor):
    valor = valor.strip()
    if not valor:
        return ""
    return valor.title()


def normalizar_status(status_str, observacoes_str):
    status = status_str.strip().lower()
    obs = observacoes_str.strip()

    if not status and obs.lower() in STATUS_MAP:
        return STATUS_MAP[obs.lower()], ""

    return STATUS_MAP.get(status, normalizar_texto_proprio(status_str)), observacoes_str


def limpar_linhas(linhas):
    """Recebe uma lista de dicts (uma por linha, como csv.DictReader produz)
    e devolve um dict com o resultado da limpeza:
      - linhas_limpas: list[dict] no formato COLUNAS_SAIDA
      - duplicatas_exatas_removidas: list[str] (ID Pedido removidos)
      - alertas_por_pedido: list[str] (um resumo por pedido com alerta)
    """
    alertas_por_pedido = []
    duplicatas_exatas_removidas = []
    linhas_limpas = []
    chaves_exatas_vistas = set()

    for linha in linhas:
        pedido_id = linha["ID Pedido"].strip()
        alertas = []

        try:
            data_norm = normalizar_data(linha["Data do Pedido"])
        except ValueError:
            alertas.append(f"Data invalida: {linha['Data do Pedido']!r}")
            data_norm = linha["Data do Pedido"].strip()

        nome_norm = normalizar_texto_proprio(linha["Nome do Cliente"])
        regiao_norm = normalizar_texto_proprio(linha["Região"])
        representante_norm = normalizar_texto_proprio(linha["Representante"])
        produto = linha["Produto"].strip()

        status_norm, observacoes = normalizar_status(linha["Status"], linha["Observações"])

        receita_norm = normalizar_receita(linha["Receita"])
        if receita_norm is None:
            alertas.append("Receita ausente")

        if not regiao_norm:
            regiao_norm = "Não Informado"
            alertas.append("Região não informada")

        if not representante_norm:
            representante_norm = "Não Informado"
            alertas.append("Representante não informado")

        obs_lower = observacoes.strip().lower()
        if obs_lower in RUIDO_OBSERVACOES:
            observacoes = ""

        chave_exata = (nome_norm.lower(), data_norm, receita_norm, produto.lower())
        if chave_exata in chaves_exatas_vistas:
            duplicatas_exatas_removidas.append(pedido_id)
            continue
        chaves_exatas_vistas.add(chave_exata)

        linhas_limpas.append({
            "ID Pedido": pedido_id,
            "Nome do Cliente": nome_norm,
            "Região": regiao_norm,
            "Representante": representante_norm,
            "Data do Pedido": data_norm,
            "Receita": f"{receita_norm:.2f}" if receita_norm is not None else "",
            "Produto": produto,
            "Status": status_norm,
            "Observações": observacoes,
            "_chave_duplicata_possivel": (nome_norm.lower(), receita_norm, produto.lower()),
            "_alertas": alertas,
        })

    contagem = Counter(l["_chave_duplicata_possivel"] for l in linhas_limpas)
    for l in linhas_limpas:
        if contagem[l["_chave_duplicata_possivel"]] > 1:
            l["_alertas"].append("Possível duplicata (verificar outros pedidos do mesmo cliente/produto/valor)")

    for l in linhas_limpas:
        l["Alertas_Qualidade"] = "; ".join(l["_alertas"])
        if l["_alertas"]:
            alertas_por_pedido.append(f"Pedido {l['ID Pedido']}: {l['Alertas_Qualidade']}")
        del l["_chave_duplicata_possivel"]
        del l["_alertas"]

    return {
        "linhas_limpas": linhas_limpas,
        "duplicatas_exatas_removidas": duplicatas_exatas_removidas,
        "alertas_por_pedido": alertas_por_pedido,
    }
