"""
Testes que validam se data/processed/planilha_vendas_limpa.csv de fato
corrigiu cada item do diagnostico original (data/raw/planilha_vendas.csv).

Uso:
    python3 -m unittest tests/test_planilha_vendas_limpa.py -v
"""

import csv
import re
import sys
import unittest
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
from validacoes_core import validar_planilha  # noqa: E402

ORIGINAL = RAIZ / "data" / "raw" / "planilha_vendas.csv"
LIMPA = RAIZ / "data" / "processed" / "planilha_vendas_limpa.csv"

COLUNAS_ESPERADAS = [
    "ID Pedido", "Nome do Cliente", "Região", "Representante",
    "Data do Pedido", "Receita", "Produto", "Status", "Observações",
    "Alertas_Qualidade",
]
STATUS_VALIDOS = {"Fechado Ganho", "Fechado Perdido"}
REGEX_DATA = re.compile(r"^\d{2}/\d{2}/\d{4}$")
RUIDO_OBSERVACOES = {
    "duplicado", "possível duplicado", "possivel duplicado",
    "receita ausente", "sem representante", "fechado perdido",
    "fechado ganho", "closed won",
}

# IDs com problema conhecido no diagnostico original, usados para conferir
# que a correcao especifica de cada um realmente aconteceu.
ID_RECEITA_AUSENTE = {"1009", "1021"}
ID_REGIAO_AUSENTE = {"1006", "1016"}
ID_REPRESENTANTE_AUSENTE = {"1027"}
ID_STATUS_DESLOCADO = "1007"      # status vazio, valor em Observações
ID_STATUS_EM_INGLES = "1019"      # "closed won"
ID_DUPLICATA_EXATA_REMOVIDA = "1005"
IDS_DUPLICATA_POSSIVEL = {"1004", "1006", "1007", "1008", "1014", "1017", "1025", "1029"}


def carregar_csv(caminho):
    with open(caminho, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class TestPlanilhaLimpa(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        if not ORIGINAL.exists():
            raise FileNotFoundError(f"planilha_vendas.csv original nao encontrada: {ORIGINAL}")
        if not LIMPA.exists():
            raise FileNotFoundError(
                f"planilha_vendas_limpa.csv nao encontrada: {LIMPA} "
                "- rode scripts/limpar_planilha_vendas.py antes"
            )
        cls.original = carregar_csv(ORIGINAL)
        cls.limpa = carregar_csv(LIMPA)
        cls.por_id = {l["ID Pedido"]: l for l in cls.limpa}

    # --- checagens genericas (compartilhadas com o app Streamlit) -----------------

    def test_todas_as_checagens_genericas_de_validacoes_core_passam(self):
        resultados = validar_planilha(self.limpa)
        falhas = [f"{r.nome}: {r.detalhe}" for r in resultados if not r.ok]
        self.assertEqual(falhas, [])

    # --- estrutura -----------------------------------------------------

    def test_colunas_esperadas(self):
        self.assertEqual(list(self.limpa[0].keys()), COLUNAS_ESPERADAS)

    def test_ids_unicos(self):
        ids = [l["ID Pedido"] for l in self.limpa]
        self.assertEqual(len(ids), len(set(ids)), "ID Pedido duplicado na planilha limpa")

    # --- datas -----------------------------------------------------------

    def test_todas_as_datas_no_formato_dd_mm_aaaa(self):
        invalidas = [l["ID Pedido"] for l in self.limpa if not REGEX_DATA.match(l["Data do Pedido"])]
        self.assertEqual(invalidas, [], f"Datas fora do padrao DD/MM/AAAA: {invalidas}")

    def test_todas_as_datas_sao_datas_reais(self):
        for l in self.limpa:
            with self.subTest(pedido=l["ID Pedido"]):
                datetime.strptime(l["Data do Pedido"], "%d/%m/%Y")

    # --- capitalizacao -----------------------------------------------------

    def test_regiao_em_title_case_ou_nao_informado(self):
        for l in self.limpa:
            valor = l["Região"]
            with self.subTest(pedido=l["ID Pedido"]):
                self.assertTrue(valor == "Não Informado" or valor == valor.title())

    def test_representante_em_title_case_ou_nao_informado(self):
        for l in self.limpa:
            valor = l["Representante"]
            with self.subTest(pedido=l["ID Pedido"]):
                self.assertTrue(valor == "Não Informado" or valor == valor.title())

    def test_nome_cliente_em_title_case(self):
        for l in self.limpa:
            valor = l["Nome do Cliente"]
            with self.subTest(pedido=l["ID Pedido"]):
                self.assertEqual(valor, valor.title())

    # --- status -----------------------------------------------------------

    def test_status_restrito_aos_valores_padronizados(self):
        invalidos = [(l["ID Pedido"], l["Status"]) for l in self.limpa if l["Status"] not in STATUS_VALIDOS]
        self.assertEqual(invalidos, [], f"Status fora do padrao: {invalidos}")

    def test_status_em_ingles_foi_traduzido(self):
        self.assertEqual(self.por_id[ID_STATUS_EM_INGLES]["Status"], "Fechado Ganho")

    def test_status_deslocado_foi_corrigido(self):
        linha = self.por_id[ID_STATUS_DESLOCADO]
        self.assertEqual(linha["Status"], "Fechado Perdido")
        self.assertNotIn("fechado perdido", linha["Observações"].lower())

    # --- receita -----------------------------------------------------------

    def test_receita_sem_prefixo_moeda_e_numerica(self):
        for l in self.limpa:
            valor = l["Receita"]
            if not valor:
                continue
            with self.subTest(pedido=l["ID Pedido"]):
                self.assertNotIn("R$", valor)
                float(valor)  # levanta ValueError se nao for numero

    def test_receitas_ausentes_conhecidas_seguem_ausentes_e_sinalizadas(self):
        for pid in ID_RECEITA_AUSENTE:
            with self.subTest(pedido=pid):
                linha = self.por_id[pid]
                self.assertEqual(linha["Receita"], "")
                self.assertIn("Receita ausente", linha["Alertas_Qualidade"])

    # --- campos obrigatorios preenchidos -----------------------------------------------------

    def test_nenhuma_regiao_ou_representante_em_branco(self):
        for l in self.limpa:
            with self.subTest(pedido=l["ID Pedido"]):
                self.assertNotEqual(l["Região"].strip(), "")
                self.assertNotEqual(l["Representante"].strip(), "")

    def test_regioes_ausentes_conhecidas_marcadas_como_nao_informado(self):
        for pid in ID_REGIAO_AUSENTE:
            with self.subTest(pedido=pid):
                linha = self.por_id[pid]
                self.assertEqual(linha["Região"], "Não Informado")
                self.assertIn("Região não informada", linha["Alertas_Qualidade"])

    def test_representantes_ausentes_conhecidos_marcados_como_nao_informado(self):
        for pid in ID_REPRESENTANTE_AUSENTE:
            with self.subTest(pedido=pid):
                linha = self.por_id[pid]
                self.assertEqual(linha["Representante"], "Não Informado")
                self.assertIn("Representante não informado", linha["Alertas_Qualidade"])

    # --- duplicatas -----------------------------------------------------------

    def test_duplicata_exata_foi_removida(self):
        self.assertNotIn(ID_DUPLICATA_EXATA_REMOVIDA, self.por_id)

    def test_nao_ha_duplicatas_exatas_remanescentes(self):
        chaves = [
            (l["Nome do Cliente"].lower(), l["Data do Pedido"], l["Receita"], l["Produto"].lower())
            for l in self.limpa
        ]
        self.assertEqual(len(chaves), len(set(chaves)), "Ha linhas com cliente+data+receita+produto identicos")

    def test_duplicatas_possiveis_estao_sinalizadas(self):
        for pid in IDS_DUPLICATA_POSSIVEL:
            with self.subTest(pedido=pid):
                self.assertIn("Possível duplicata", self.por_id[pid]["Alertas_Qualidade"])

    # --- observacoes -----------------------------------------------------------

    def test_observacoes_sem_ruido_de_qualidade_de_dados(self):
        for l in self.limpa:
            with self.subTest(pedido=l["ID Pedido"]):
                self.assertNotIn(l["Observações"].strip().lower(), RUIDO_OBSERVACOES)

    def test_observacao_de_negocio_foi_preservada(self):
        # pedido 1003 tinha nota de negocio genuina ("cliente recorrente"),
        # que nao deve ser removida pela limpeza de ruido.
        self.assertEqual(self.por_id["1003"]["Observações"], "cliente recorrente")

    # --- contagem geral -----------------------------------------------------------

    def test_quantidade_de_linhas_igual_ao_original_menos_duplicata_removida(self):
        self.assertEqual(len(self.limpa), len(self.original) - 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
