"""
App Streamlit: usuario sobe um CSV de vendas no formato de
data/planilha_vendas.csv, o app aplica a limpeza automatica
(scripts/limpeza_core.py), roda as validacoes automaticas
(scripts/validacoes_core.py) e permite baixar o resultado em CSV ou Excel.

Uso:
    streamlit run app.py
"""

import csv
import io
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))
from diagnostico_core import diagnosticar  # noqa: E402
from limpeza_core import COLUNAS_ENTRADA_OBRIGATORIAS, COLUNAS_SAIDA, limpar_linhas  # noqa: E402
from validacoes_core import validar_planilha  # noqa: E402

st.set_page_config(page_title="Limpeza de Planilha de Vendas", page_icon="🧹", layout="wide")


def ler_csv_upload(arquivo):
    bytes_dados = arquivo.getvalue()
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            texto = bytes_dados.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError("Não foi possível decodificar o arquivo (tentei UTF-8, CP1252 e Latin-1).")

    leitor = csv.DictReader(io.StringIO(texto))
    linhas = list(leitor)
    return linhas, leitor.fieldnames or []


def gerar_csv_bytes(linhas_limpas):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=COLUNAS_SAIDA)
    writer.writeheader()
    writer.writerows(linhas_limpas)
    return buffer.getvalue().encode("utf-8-sig")


def gerar_excel_bytes(linhas_limpas):
    df = pd.DataFrame(linhas_limpas, columns=COLUNAS_SAIDA)
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Vendas Limpas")
    return buffer.getvalue()


st.title("🧹 Limpeza automática de planilha de vendas")
st.caption(
    "Envie um CSV com as colunas: "
    + ", ".join(COLUNAS_ENTRADA_OBRIGATORIAS)
)

arquivo = st.file_uploader("Selecione o arquivo CSV", type=["csv"])

if arquivo is None:
    st.info("Aguardando o upload de um arquivo CSV para iniciar a análise.")
    st.stop()

try:
    linhas_originais, colunas_encontradas = ler_csv_upload(arquivo)
except ValueError as e:
    st.error(str(e))
    st.stop()

colunas_faltando = [c for c in COLUNAS_ENTRADA_OBRIGATORIAS if c not in colunas_encontradas]
if colunas_faltando:
    st.error(
        "O arquivo enviado não tem as colunas esperadas. Faltando: "
        + ", ".join(colunas_faltando)
        + f"\n\nColunas encontradas: {colunas_encontradas}"
    )
    st.stop()

if not linhas_originais:
    st.warning("O arquivo enviado não tem linhas de dados.")
    st.stop()

diagnostico = diagnosticar(linhas_originais)
resultado = limpar_linhas(linhas_originais)
linhas_limpas = resultado["linhas_limpas"]
duplicatas_removidas = resultado["duplicatas_exatas_removidas"]
alertas_por_pedido = resultado["alertas_por_pedido"]
validacoes = validar_planilha(linhas_limpas)

st.header("1. Diagnóstico do arquivo enviado")
col1, col2, col3, col4 = st.columns(4)
col1.metric("Linhas recebidas", diagnostico.total_linhas)
col2.metric("Datas fora do padrão", diagnostico.datas_fora_do_padrao)
col3.metric("Status fora do padrão", diagnostico.status_fora_do_padrao)
col4.metric(
    "Capitalização inconsistente",
    sum(diagnostico.capitalizacao_inconsistente.values()),
)

col5, col6, col7, col8 = st.columns(4)
col5.metric("Valores ausentes", sum(diagnostico.valores_ausentes.values()))
col6.metric("Duplicatas exatas", diagnostico.duplicatas_exatas)
col7.metric("Duplicatas possíveis", diagnostico.duplicatas_possiveis)
col8.metric("Total de inconsistências", (
    diagnostico.datas_fora_do_padrao
    + diagnostico.status_fora_do_padrao
    + sum(diagnostico.capitalizacao_inconsistente.values())
    + sum(diagnostico.valores_ausentes.values())
    + diagnostico.duplicatas_exatas
    + diagnostico.duplicatas_possiveis
))

with st.expander("Detalhes do diagnóstico"):
    st.write("**Valores ausentes por coluna:**", diagnostico.valores_ausentes)
    st.write("**Capitalização inconsistente por coluna:**", diagnostico.capitalizacao_inconsistente)

st.header("2. Resultado da limpeza automática")
col1, col2, col3 = st.columns(3)
col1.metric("Linhas na planilha final", len(linhas_limpas))
col2.metric("Duplicatas exatas removidas", len(duplicatas_removidas))
col3.metric("Linhas com alerta para revisão manual", len(alertas_por_pedido))

if alertas_por_pedido:
    with st.expander(f"Ver os {len(alertas_por_pedido)} alertas de qualidade mantidos para revisão manual"):
        for alerta in alertas_por_pedido:
            st.write(f"- {alerta}")

st.header("3. Validação automática (scripts/test_planilha_vendas_limpa.py)")
aprovadas = sum(1 for r in validacoes if r.ok)
if aprovadas == len(validacoes):
    st.success(f"Todas as {len(validacoes)} validações passaram — a planilha limpa está consistente.")
else:
    st.error(f"{len(validacoes) - aprovadas} de {len(validacoes)} validações falharam.")

for r in validacoes:
    if r.ok:
        st.write(f"✅ {r.nome}")
    else:
        st.write(f"❌ {r.nome} — {r.detalhe}")

st.header("4. Pré-visualização e download")
df_limpa = pd.DataFrame(linhas_limpas, columns=COLUNAS_SAIDA)
st.dataframe(df_limpa, use_container_width=True)

col1, col2 = st.columns(2)
col1.download_button(
    "⬇️ Baixar CSV limpo",
    data=gerar_csv_bytes(linhas_limpas),
    file_name="planilha_vendas_limpa.csv",
    mime="text/csv",
)
col2.download_button(
    "⬇️ Baixar Excel limpo",
    data=gerar_excel_bytes(linhas_limpas),
    file_name="planilha_vendas_limpa.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
)
