"""
Sino 6.16 -- fechamento das faturas das supercontas de crédito (camada de dados e migração v14).

AC01-AC03/AC07 (11/12/2026): HISTÓRICO dos padrões de fechamento (`f1_fechamento_padroes`, cada um a partir
de uma competência; dia vazio = período sem fechamento) e EXCEÇÕES individuais na fatura (ajuste ou remoção
só nesta fatura). Regra única da data de uma competência: exceção > padrão vigente NAQUELA competência >
não informado. Compra no dia do fechamento vai para a fatura seguinte. Só calendário: nenhuma compra, total
ou pagamento muda.

Hoje fixo: 15/09/2026. Superconta "Cartão do Nubank" (TesteSupercontas): vence dia 20, sem fechamento.
"""

import os
import sqlite3
import unittest
from datetime import date
from unittest import mock

from test_exclusao_parcelada import Base

import apoio_banco  # noqa: E402
import supercontas  # noqa: E402
from apoio_banco import _conectar_original, db  # noqa: E402

FINANCEIRAS = ("contas", "pp_pagamentos", "f1_lancamentos", "f1_lancamentos_series", "series_recorrencia",
               "parcelamentos")


class BaseFechamento(Base):
    def financeiro(self):
        dados = {t: self.consultar(f"SELECT * FROM {t} ORDER BY 1") for t in FINANCEIRAS}
        dados["totais"] = self.consultar("SELECT conta_id, competencia, total_informado FROM f1_faturas ORDER BY 1")
        return dados

    def fechamento(self, sc, competencia):
        return supercontas.fechamento_da_competencia(sc, competencia)

    def data(self, sc, competencia):
        return self.fechamento(sc, competencia)["data"]

    def datas(self, sc, primeira, ultima):
        resultado, competencia = {}, primeira
        while competencia <= ultima:
            resultado[competencia] = self.data(sc, competencia)
            competencia = supercontas.somar_meses(competencia, 1)
        return resultado

    def sugestao(self, sc, data):
        r = supercontas.competencia_sugerida(sc, data)
        return None if r is None else r["competencia"]

    def padroes(self, sc):
        return [(p["desde"], p["dia"], p["mes_anterior"]) for p in supercontas.obter_superconta(sc)["fechamento_padroes"]]

    def gravadas(self, sc):
        return self.consultar("SELECT competencia, data_fechamento, fechamento_ajustado FROM f1_faturas "
                              "WHERE superconta_id = ? ORDER BY 1", (sc,))


# ============================================================================== calendário e sugestão
class TestCalendario(BaseFechamento):
    def test_mesmo_mes_do_vencimento(self):
        """Fecha dia 3, vence dia 10."""
        sc = supercontas.criar_superconta(self.usuario, "Cartão A", 500.0, "2026-12-10", data_fechamento="2026-12-03")
        self.assertEqual(self.padroes(sc), [("2026-12", 3, False)])
        self.assertEqual(self.data(sc, "2026-12"), "2026-12-03")
        self.assertEqual(self.gravadas(sc), [("2026-12", None, 0)])  # calculada, não gravada
        for data, esperada in (("2026-12-02", "2026-12"), ("2026-12-03", "2027-01"),
                               ("2026-12-04", "2027-01"), ("2027-01-02", "2027-01"), ("2027-01-03", "2027-02")):
            with self.subTest(data=data):
                self.assertEqual(self.sugestao(sc, data), esperada)
        # Antes do primeiro padrão não há fechamento: sem informação suficiente, sem sugestão (AC03).
        self.assertIsNone(self.data(sc, "2026-11"))
        self.assertIsNone(self.sugestao(sc, "2026-11-05"))  # antes do venc. de novembro: pode ser nov ou dez
        self.assertIsNone(self.sugestao(sc, "2026-10-15"))
        # Já passou do vencimento de novembro, logo do fechamento dele (sempre antes): dezembro, sem inventar data.
        self.assertEqual(self.sugestao(sc, "2026-11-30"), "2026-12")

    def test_mes_anterior_ao_vencimento(self):
        """Fecha dia 28 do mês anterior, vence dia 5."""
        sc = supercontas.criar_superconta(self.usuario, "Cartão B", 500.0, "2026-12-05", data_fechamento="2026-11-28")
        self.assertEqual(self.padroes(sc), [("2026-12", 28, True)])
        for data, esperada in (("2026-11-27", "2026-12"), ("2026-11-28", "2027-01"), ("2026-11-29", "2027-01"),
                               ("2026-12-27", "2027-01"), ("2026-12-28", "2027-02")):
            with self.subTest(data=data):
                self.assertEqual(self.sugestao(sc, data), esperada)

    def test_fim_de_mes_e_ano_bissexto(self):
        """Fecha dia 31 do mês anterior, vence dia 8: fevereiro fecha no último dia (28 ou 29)."""
        sc = supercontas.criar_superconta(self.usuario, "Cartão C", 500.0, "2027-01-08", data_fechamento="2026-12-31")
        self.assertEqual(supercontas.competencia_sugerida(sc, "2027-02-15"),
                         {"competencia": "2027-03", "fechamento": "2027-02-28"})
        self.assertEqual(self.sugestao(sc, "2027-02-28"), "2027-04")
        self.assertEqual(supercontas.competencia_sugerida(sc, "2028-02-28"),
                         {"competencia": "2028-03", "fechamento": "2028-02-29"})
        self.assertEqual(self.sugestao(sc, "2028-02-29"), "2028-04")
        self.assertEqual(supercontas.competencia_sugerida(sc, "2027-04-10")["fechamento"], "2027-04-30")

    def test_virada_de_ano(self):
        sc = supercontas.criar_superconta(self.usuario, "Cartão D", 500.0, "2027-01-02", data_fechamento="2026-12-25")
        self.assertEqual(supercontas.competencia_sugerida(sc, "2026-12-26"),
                         {"competencia": "2027-02", "fechamento": "2027-01-25"})
        self.assertEqual(self.sugestao(sc, "2026-12-24"), "2027-01")

    def test_fechamento_nunca_no_vencimento_ou_depois(self):
        """Fecha dia 30, vence dia 31, no mesmo mês: em fevereiro os dois cairiam em 28 -- o fechamento fica na
        véspera do vencimento."""
        sc = supercontas.criar_superconta(self.usuario, "Cartão E", 500.0, "2027-01-31", data_fechamento="2027-01-30")
        self.assertEqual(supercontas.competencia_sugerida(sc, "2027-02-10")["fechamento"], "2027-02-27")
        supercontas.adicionar_compra(sc, "Livro", 10.0, "unica", "2027-02")
        self.assertEqual(self.data(sc, "2027-02"), "2027-02-27")

    def test_sem_fechamento_nao_sugere(self):
        self.assertEqual(supercontas.obter_superconta(self.nubank)["fechamento_padroes"], [])
        self.assertIsNone(supercontas.competencia_sugerida(self.nubank, "2026-09-10"))
        self.assertEqual(self.fechamento(self.nubank, "2026-09"),
                         {"data": None, "origem": None, "situacao": None, "fechada": None})
        self.assertIsNone(supercontas.competencia_sugerida(self.nubank, None))

    def test_obter_fatura_traz_o_fechamento(self):
        sc = supercontas.criar_superconta(self.usuario, "Cartão A", 500.0, "2026-12-10", data_fechamento="2026-12-03")
        self.assertEqual(supercontas.obter_fatura(sc, "2026-12")["fechamento"],
                         {"data": "2026-12-03", "origem": "padrao", "situacao": None, "fechada": False})
        # Mês sem fatura, pelo padrão vigente: a data calculada (nada é gravado; AC05.9).
        self.assertEqual(supercontas.obter_fatura(sc, "2027-03")["fechamento"]["data"], "2027-03-03")
        self.assertEqual(supercontas.vencimento_da_competencia(sc, "2027-03"), "2027-03-10")


class TestSituacaoDoCiclo(BaseFechamento):
    """AC07: fechada se hoje >= F(C); aberta se F(C-1) <= hoje < F(C); futura se hoje < F(C-1)."""

    def setUp(self):
        super().setUp()
        self.sc = supercontas.criar_superconta(self.usuario, "Cartão A", 500.0, "2026-12-10",
                                               data_fechamento="2026-12-03")

    def situacoes(self, *competencias):
        return [self.fechamento(self.sc, c)["situacao"] for c in competencias]

    def test_exemplo_da_autora(self):
        self.definir_hoje(date(2026, 12, 11))
        self.assertEqual(self.situacoes("2026-12", "2027-01", "2027-02"), ["fechada", "aberta", "futura"])

    def test_no_dia_do_fechamento_e_na_vespera(self):
        self.definir_hoje(date(2026, 12, 3))
        self.assertEqual(self.situacoes("2026-12", "2027-01"), ["fechada", "aberta"])
        self.definir_hoje(date(2026, 12, 2))
        self.assertEqual(self.situacoes("2026-12", "2027-01"), ["aberta", "futura"])

    def test_sem_informacao_suficiente_nao_inventa(self):
        # Dezembro é a primeira competência com padrão: sem F(nov), hoje 15/09 (antes do vencimento de
        # novembro) não permite dizer se dezembro já está aberta.
        self.assertEqual(self.situacoes("2026-12"), [None])
        self.assertEqual(self.data(self.sc, "2026-12"), "2026-12-03")  # a data conhecida continua
        self.definir_hoje(date(2026, 11, 20))  # depois do vencimento de novembro: certamente aberta
        self.assertEqual(self.situacoes("2026-12"), ["aberta"])
        self.assertEqual(self.situacoes("2026-11"), [None])  # antes do padrão: sem data, sem situação

    def test_considera_ajuste_e_remocao(self):
        supercontas.adicionar_compra(self.sc, "TV", 300.0, "parcelada", "2027-01", parcelas=3)
        supercontas.alterar_fechamento(self.sc, "2027-01", "2026-12-30", "somente")
        self.definir_hoje(date(2026, 12, 31))
        self.assertEqual(self.situacoes("2027-01", "2027-02"), ["fechada", "aberta"])
        supercontas.alterar_fechamento(self.sc, "2027-01", None, "somente")
        # Sem F(jan), antes do vencimento de janeiro: fevereiro sem situação (só a data).
        self.assertEqual(self.situacoes("2027-01", "2027-02"), [None, None])
        self.definir_hoje(date(2027, 1, 10))  # no vencimento de janeiro: o fechamento dele já passou
        self.assertEqual(self.situacoes("2027-02"), ["aberta"])

    def test_independe_do_pagamento(self):
        self.definir_hoje(date(2026, 12, 1))
        supercontas.marcar_fatura_como_paga(self.sc, "2026-12", "2026-12-01")
        self.assertEqual(self.situacoes("2026-12"), ["aberta"])


# ============================================================================== validações
class TestValidacoes(BaseFechamento):
    def test_criacao_recusa_fora_do_periodo(self):
        for fechamento, trecho in (("2026-12-10", "antes do vencimento"), ("2026-12-15", "antes do vencimento"),
                                   ("2026-11-10", "depois do vencimento anterior"),
                                   ("2026-10-20", "depois do vencimento anterior"), ("2026-13-01", "Informe")):
            with self.subTest(fechamento=fechamento):
                antes = self.consultar("SELECT COUNT(*) FROM f1_supercontas")
                with self.assertRaises(supercontas.SupercontaError) as contexto:
                    supercontas.criar_superconta(self.usuario, "X", 500.0, "2026-12-10", data_fechamento=fechamento)
                self.assertIn(trecho, str(contexto.exception))
                self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_supercontas"), antes)

    def test_dados_v14_invalidos_sao_detectados(self):
        sc = supercontas.criar_superconta(self.usuario, "Cartão A", 500.0, "2026-12-10", data_fechamento="2026-12-03")
        av = supercontas.criar_superconta_avista(self.usuario, "Débito", "2026-09")
        conexao = _conectar_original(self.caminho_banco)
        try:
            cursor = conexao.cursor()
            self.assertEqual(db._dados_v14_invalidos(cursor), 0)
            for sql in (
                    "UPDATE f1_faturas SET data_fechamento = '2026-12-03' WHERE superconta_id = %d" % sc,  # sem marca
                    "UPDATE f1_faturas SET data_fechamento = '2026-12-10', fechamento_ajustado = 1 "
                    "WHERE superconta_id = %d" % sc,  # no vencimento
                    "UPDATE f1_faturas SET data_fechamento = '2026-12-3', fechamento_ajustado = 1 "
                    "WHERE superconta_id = %d" % sc,  # data malformada
                    "UPDATE f1_fechamento_padroes SET desde = '2026-13' WHERE superconta_id = %d" % sc,
                    "INSERT INTO f1_fechamento_padroes VALUES (%d, '2026-09', 3, 0)" % av):  # à vista
                with self.subTest(sql=sql):
                    cursor.execute(sql)
                    self.assertEqual(db._dados_v14_invalidos(cursor), 1)
                    conexao.rollback()
            with self.assertRaises(sqlite3.IntegrityError):  # dia e mês: os dois ou nenhum
                cursor.execute("INSERT INTO f1_fechamento_padroes VALUES (%d, '2027-05', 3, NULL)" % sc)
            conexao.rollback()
        finally:
            conexao.close()

    def test_alterar_sem_fatura_ou_data_invalida_nao_grava(self):
        sc = supercontas.criar_superconta(self.usuario, "Cartão A", 500.0, "2026-12-10", data_fechamento="2026-12-03")
        antes = (self.gravadas(sc), self.padroes(sc))
        with self.assertRaises(supercontas.FaturaNaoEncontradaError):  # competência sem fatura
            supercontas.alterar_fechamento(sc, "2027-02", "2027-02-03", "em_diante")
        with self.assertRaises(supercontas.FechamentoInvalidoError):
            supercontas.alterar_fechamento(sc, "2026-12", "2026-12-10", "em_diante")
        with self.assertRaises(supercontas.ValorInvalidoError):
            supercontas.alterar_fechamento(sc, "2026-12", "2026-12-05", "outro")
        self.assertEqual((self.gravadas(sc), self.padroes(sc)), antes)

    def test_excluir_superconta_apaga_o_historico(self):
        sc = supercontas.criar_superconta(self.usuario, "Cartão A", 500.0, "2026-12-10", data_fechamento="2026-12-03")
        supercontas.excluir_superconta(sc, "2026-12", "em_diante")
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_fechamento_padroes WHERE superconta_id = ?", (sc,)),
                         [(0,)])
        self.assertEqual(self.consultar("PRAGMA foreign_key_check"), [])


# ============================================================================== histórico (AC02)
class TestHistorico(BaseFechamento):
    """Cartão A: fecha 3, vence 10, desde dezembro de 2026; compras em abril e junho de 2027 (faturas só em
    dezembro, abril e junho -- os outros meses não têm fatura)."""

    def setUp(self):
        super().setUp()
        self.sc = supercontas.criar_superconta(self.usuario, "Cartão A", 500.0, "2026-12-10",
                                               data_fechamento="2026-12-03")
        supercontas.adicionar_compra(self.sc, "Livro", 50.0, "unica", "2027-04")
        supercontas.adicionar_compra(self.sc, "Fone", 80.0, "unica", "2027-06")

    def test_exemplo_obrigatorio_dia_3_e_depois_dia_7(self):
        financeiro = self.financeiro()
        resultado = supercontas.alterar_fechamento(self.sc, "2027-04", "2027-04-07", "em_diante")
        self.assertEqual(resultado, {"operacao": "padrao", "data": "2027-04-07", "ajustes": []})
        self.assertEqual(self.padroes(self.sc), [("2026-12", 3, False), ("2027-04", 7, False)])
        self.assertEqual(self.datas(self.sc, "2027-01", "2027-05"),
                         {"2027-01": "2027-01-03", "2027-02": "2027-02-03", "2027-03": "2027-03-03",
                          "2027-04": "2027-04-07", "2027-05": "2027-05-07"})
        # Uma fatura de fevereiro criada depois recebe 03/02 (o padrão vigente em fevereiro).
        supercontas.adicionar_compra(self.sc, "Café", 20.0, "unica", "2027-02")
        self.assertEqual(self.fechamento(self.sc, "2027-02")["data"], "2027-02-03")
        self.assertEqual(self.fechamento(self.sc, "2027-02")["origem"], "padrao")
        self.assertEqual(self.sugestao(self.sc, "2027-02-02"), "2027-02")
        self.assertEqual(self.sugestao(self.sc, "2027-04-06"), "2027-04")
        self.assertEqual(self.sugestao(self.sc, "2027-04-07"), "2027-05")
        self.assertEqual(self.sugestao(self.sc, "2027-03-03"), "2027-04")  # 03/03 = fechamento de março
        self.assertNotEqual(self.financeiro(), financeiro)  # só pela compra nova de fevereiro
        self.assertTrue(all(ajustado == 0 and data is None for _, data, ajustado in self.gravadas(self.sc)))

    def test_alteracoes_sucessivas_e_retroativa_substitui_as_futuras(self):
        supercontas.alterar_fechamento(self.sc, "2027-04", "2027-04-07", "em_diante")
        supercontas.alterar_fechamento(self.sc, "2027-06", "2027-06-05", "em_diante")
        self.assertEqual(self.padroes(self.sc), [("2026-12", 3, False), ("2027-04", 7, False), ("2027-06", 5, False)])
        self.assertEqual(list(self.datas(self.sc, "2027-03", "2027-07").values()),
                         ["2027-03-03", "2027-04-07", "2027-05-07", "2027-06-05", "2027-07-05"])
        # Retroativa ("Esta fatura e as seguintes" em abril): substitui os padrões de abril em diante.
        supercontas.alterar_fechamento(self.sc, "2027-04", "2027-04-04", "em_diante")
        self.assertEqual(self.padroes(self.sc), [("2026-12", 3, False), ("2027-04", 4, False)])
        self.assertEqual(list(self.datas(self.sc, "2027-03", "2027-07").values()),
                         ["2027-03-03", "2027-04-04", "2027-05-04", "2027-06-04", "2027-07-04"])
        # Voltar ao mesmo padrão de antes: nenhuma linha redundante.
        supercontas.alterar_fechamento(self.sc, "2027-04", "2027-04-03", "em_diante")
        self.assertEqual(self.padroes(self.sc), [("2026-12", 3, False)])

    def test_mudanca_de_padrao_preserva_ajustes_posteriores(self):
        supercontas.alterar_fechamento(self.sc, "2027-06", "2027-06-02", "somente")
        resultado = supercontas.alterar_fechamento(self.sc, "2027-04", "2027-03-28", "em_diante")
        self.assertEqual(resultado["ajustes"], [{"competencia": "2027-06", "data": "2027-06-02"}])
        self.assertEqual(list(self.datas(self.sc, "2027-03", "2027-07").values()),
                         ["2027-03-03", "2027-03-28", "2027-04-28", "2027-06-02", "2027-06-28"])
        self.assertEqual(self.fechamento(self.sc, "2027-06")["origem"], "ajuste")

    def test_remocao_seguida_de_reconfiguracao(self):
        resultado = supercontas.alterar_fechamento(self.sc, "2027-04", None, "em_diante")
        self.assertEqual(resultado, {"operacao": "remocao_padrao", "data": None, "ajustes": []})
        self.assertEqual(self.padroes(self.sc), [("2026-12", 3, False), ("2027-04", None, None)])
        self.assertEqual(list(self.datas(self.sc, "2027-03", "2027-06").values()), ["2027-03-03", None, None, None])
        self.assertIsNone(self.sugestao(self.sc, "2027-04-01"))  # sem fechamento em abril: sem sugestão
        supercontas.alterar_fechamento(self.sc, "2027-06", "2027-06-08", "em_diante")
        self.assertEqual(self.padroes(self.sc), [("2026-12", 3, False), ("2027-04", None, None),
                                                 ("2027-06", 8, False)])
        self.assertEqual(list(self.datas(self.sc, "2027-03", "2027-07").values()),
                         ["2027-03-03", None, None, "2027-06-08", "2027-07-08"])
        # Abril e maio continuam sem fechamento; a compra de 08/06 vai para julho.
        self.assertEqual(self.sugestao(self.sc, "2027-06-08"), "2027-07")
        self.assertEqual(self.sugestao(self.sc, "2027-06-07"), "2027-06")  # data >= venc. de maio (10/05)

    def test_sem_ajuste_e_remocao_explicita_sao_distintos(self):
        supercontas.alterar_fechamento(self.sc, "2027-04", None, "somente")
        self.assertEqual(self.fechamento(self.sc, "2027-04")["origem"], "removido")
        self.assertIsNone(self.data(self.sc, "2027-04"))
        self.assertEqual(self.data(self.sc, "2027-05"), "2027-05-03")  # o padrão continua para as outras
        self.assertEqual(self.padroes(self.sc), [("2026-12", 3, False)])
        # Definir de novo a data só nesta fatura: vira ajuste.
        supercontas.alterar_fechamento(self.sc, "2027-04", "2027-04-02", "somente")
        self.assertEqual((self.data(self.sc, "2027-04"), self.fechamento(self.sc, "2027-04")["origem"]),
                         ("2027-04-02", "ajuste"))
        # Voltar ao padrão desta fatura em diante: a exceção sai.
        supercontas.alterar_fechamento(self.sc, "2027-04", "2027-04-03", "em_diante")
        self.assertEqual(self.fechamento(self.sc, "2027-04")["origem"], "padrao")
        self.assertEqual(self.padroes(self.sc), [("2026-12", 3, False)])

    def test_configurar_numa_superconta_existente_sem_datas_historicas(self):
        supercontas.adicionar_compra(self.nubank, "Livro", 30.0, "unica", "2026-10")
        supercontas.alterar_fechamento(self.nubank, "2026-10", "2026-10-13", "em_diante")
        self.assertEqual(self.padroes(self.nubank), [("2026-10", 13, False)])
        self.assertIsNone(self.data(self.nubank, "2026-09"))  # anterior: não informado
        self.assertEqual(self.data(self.nubank, "2026-11"), "2026-11-13")
        supercontas.adicionar_compra(self.nubank, "Antiga", 10.0, "unica", "2026-08")  # retroativa: sem data
        self.assertEqual(self.fechamento(self.nubank, "2026-08")["origem"], None)
        # Nunca o padrão atual para antes da vigência: sem informação, sem sugestão.
        self.assertIsNone(self.sugestao(self.nubank, "2026-08-20"))
        self.assertIsNone(self.sugestao(self.nubank, "2026-09-15"))
        self.assertEqual(self.sugestao(self.nubank, "2026-09-25"), "2026-10")  # depois do venc. de setembro
        # Remover "em diante" sem padrão anterior não deixa linha vazia no começo do histórico.
        supercontas.alterar_fechamento(self.nubank, "2026-10", None, "em_diante")
        self.assertEqual(self.padroes(self.nubank), [])


# ============================================================================== remoção (AC01)
class TestRemocao(BaseFechamento):
    """Cartão A: fecha 3, vence 10, desde dezembro; parcelada de janeiro a abril (faturas de dezembro a abril)."""

    def setUp(self):
        super().setUp()
        self.sc = supercontas.criar_superconta(self.usuario, "Cartão A", 500.0, "2026-12-10",
                                               data_fechamento="2026-12-03")
        supercontas.adicionar_compra(self.sc, "TV", 500.0, "parcelada", "2027-01", parcelas=4)

    def test_remocao_em_diante_na_fatura_com_ajuste_individual(self):
        """P1: a fatura escolhida tinha ajuste próprio -- a remoção vale nela também."""
        supercontas.alterar_fechamento(self.sc, "2027-02", "2027-02-02", "somente")
        financeiro = self.financeiro()
        previstos = supercontas.ajustes_da_remocao_em_diante(self.sc, "2027-02")
        resultado = supercontas.alterar_fechamento(self.sc, "2027-02", None, "em_diante")
        # 29/12/2026: o ajuste da própria competência também é informado (antes, a lista vinha vazia).
        self.assertEqual(resultado, {"operacao": "remocao_padrao", "data": None,
                                     "ajustes": [{"competencia": "2027-02", "data": "2027-02-02"}]})
        self.assertEqual(previstos, resultado["ajustes"])
        self.assertEqual(list(self.datas(self.sc, "2026-12", "2027-05").values()),
                         ["2026-12-03", "2027-01-03", None, None, None, None])
        self.assertEqual(self.fechamento(self.sc, "2027-02")["origem"], None)
        self.assertEqual(self.financeiro(), financeiro)

    def test_remocao_em_diante_desfaz_ajustes_posteriores_e_os_informa(self):
        supercontas.alterar_fechamento(self.sc, "2027-03", "2027-03-02", "somente")
        supercontas.alterar_fechamento(self.sc, "2027-04", None, "somente")
        self.assertEqual(supercontas.ajustes_depois_de(self.sc, "2027-02"),
                         [{"competencia": "2027-03", "data": "2027-03-02"}, {"competencia": "2027-04", "data": None}])
        resultado = supercontas.alterar_fechamento(self.sc, "2027-02", None, "em_diante")
        self.assertEqual(resultado["ajustes"],
                         [{"competencia": "2027-03", "data": "2027-03-02"}, {"competencia": "2027-04", "data": None}])
        self.assertEqual(self.gravadas(self.sc)[2:], [("2027-02", None, 0), ("2027-03", None, 0), ("2027-04", None, 0)])
        self.assertEqual(list(self.datas(self.sc, "2027-01", "2027-04").values()), ["2027-01-03", None, None, None])

    def test_lista_da_remocao_e_exatamente_o_que_foi_desfeito(self):
        """29/12/2026: prevista = devolvida = exceções com fechamento_ajustado = 1 que deixaram de existir;
        as anteriores à competência não entram nem mudam."""
        supercontas.alterar_fechamento(self.sc, "2027-01", "2027-01-02", "somente")
        supercontas.alterar_fechamento(self.sc, "2027-02", "2027-02-02", "somente")
        supercontas.alterar_fechamento(self.sc, "2027-03", None, "somente")
        supercontas.alterar_fechamento(self.sc, "2027-04", "2027-04-05", "somente")
        financeiro, antes = self.financeiro(), self.gravadas(self.sc)
        previstos = supercontas.ajustes_da_remocao_em_diante(self.sc, "2027-02")
        self.assertEqual(self.gravadas(self.sc), antes)  # a consulta não grava
        resultado = supercontas.alterar_fechamento(self.sc, "2027-02", None, "em_diante")
        depois = self.gravadas(self.sc)
        desfeitos = [{"competencia": a[0], "data": a[1]} for a, d in zip(antes, depois) if a[2] and not d[2]]
        self.assertEqual(previstos, desfeitos)
        self.assertEqual(resultado["ajustes"], desfeitos)
        self.assertEqual([a["competencia"] for a in desfeitos], ["2027-02", "2027-03", "2027-04"])
        self.assertEqual(self.fechamento(self.sc, "2027-01")["data"], "2027-01-02")
        self.assertEqual(self.financeiro(), financeiro)

    def test_propria_competencia_ja_sem_fechamento_nao_entra_na_lista(self):
        supercontas.alterar_fechamento(self.sc, "2027-02", None, "somente")
        self.assertEqual(supercontas.ajustes_da_remocao_em_diante(self.sc, "2027-02"), [])
        self.assertEqual(supercontas.alterar_fechamento(self.sc, "2027-02", None, "em_diante")["ajustes"], [])

    def test_novo_padrao_continua_informando_so_os_preservados(self):
        supercontas.alterar_fechamento(self.sc, "2027-02", "2027-02-02", "somente")
        supercontas.alterar_fechamento(self.sc, "2027-03", "2027-03-02", "somente")
        resultado = supercontas.alterar_fechamento(self.sc, "2027-02", "2027-02-04", "em_diante")
        self.assertEqual(resultado["ajustes"], [{"competencia": "2027-03", "data": "2027-03-02"}])

    def test_remocao_somente_nesta_fatura(self):
        resultado = supercontas.alterar_fechamento(self.sc, "2027-02", None, "somente")
        self.assertEqual(resultado, {"operacao": "remocao_individual", "data": None, "ajustes": []})
        self.assertEqual(list(self.datas(self.sc, "2027-01", "2027-03").values()), ["2027-01-03", None, "2027-03-03"])

    def test_faturas_paga_pendente_e_estimada_sem_mudanca_financeira(self):
        self.definir_hoje(date(2027, 1, 20))
        supercontas.definir_total(self.sc, "2027-02", 300.0)
        supercontas.marcar_fatura_como_paga(self.sc, "2027-01", "2027-01-08")
        financeiro = self.financeiro()
        for competencia in ("2027-01", "2027-02", "2027-03"):  # paga, pendente com total, estimada
            with self.subTest(competencia=competencia):
                supercontas.alterar_fechamento(self.sc, competencia, f"{competencia}-02", "somente")
                supercontas.alterar_fechamento(self.sc, competencia, None, "somente")
                supercontas.alterar_fechamento(self.sc, competencia, f"{competencia}-04", "em_diante")
                supercontas.alterar_fechamento(self.sc, competencia, None, "em_diante")
                self.assertEqual(self.financeiro(), financeiro)
                supercontas.alterar_fechamento(self.sc, competencia, f"{competencia}-03", "em_diante")
        self.assertEqual(self.financeiro(), financeiro)


# ============================================================================== edição junto com o vencimento
class TestEdicao(BaseFechamento):
    """Cartão A: fecha 3, vence 10, desde dezembro; faturas de dezembro a abril."""

    def setUp(self):
        super().setUp()
        self.sc = supercontas.criar_superconta(self.usuario, "Cartão A", 500.0, "2026-12-10",
                                               data_fechamento="2026-12-03")
        supercontas.adicionar_compra(self.sc, "TV", 500.0, "parcelada", "2027-01", parcelas=4)

    def test_ajuste_individual_so_nesta_fatura(self):
        financeiro = self.financeiro()
        resultado = supercontas.alterar_fechamento(self.sc, "2027-01", "2027-01-02", "somente")
        self.assertEqual(resultado, {"operacao": "ajuste", "data": "2027-01-02", "ajustes": []})
        self.assertEqual(list(self.datas(self.sc, "2027-01", "2027-02").values()), ["2027-01-02", "2027-02-03"])
        self.assertEqual(self.padroes(self.sc), [("2026-12", 3, False)])
        self.assertEqual(self.sugestao(self.sc, "2027-01-02"), "2027-02")  # 02/01 já é a fatura seguinte
        self.assertEqual(self.financeiro(), financeiro)

    def test_editar_superconta_vencimento_e_fechamento_juntos(self):
        resultado = supercontas.editar_superconta(self.sc, "2027-02", "Cartão A", data_vencimento="2027-02-05",
                                                  data_fechamento="2027-01-28", escopo_fechamento="em_diante")
        self.assertEqual(resultado["fechamento"]["operacao"], "padrao")
        self.assertEqual(list(self.datas(self.sc, "2027-01", "2027-03").values()),
                         ["2027-01-03", "2027-01-28", "2027-02-28"])
        self.assertEqual(supercontas.obter_fatura(self.sc, "2027-03")["data_vencimento"], "2027-03-05")
        self.assertEqual(supercontas.editar_superconta(self.sc, "2027-02", "Cartão A"), {"fechamento": None})

    def test_vencimento_que_contradiz_o_fechamento_e_recusado(self):
        antes = self.foto()
        with self.assertRaises(supercontas.FechamentoInvalidoError) as contexto:
            supercontas.editar_superconta(self.sc, "2027-02", "Cartão A", data_vencimento="2027-02-02")
        self.assertIn("Ajuste também o fechamento", str(contexto.exception))
        self.assertEqual(self.foto(), antes)

    def test_ajuste_individual_fora_do_novo_vencimento_e_recusado(self):
        supercontas.alterar_fechamento(self.sc, "2027-03", "2027-03-09", "somente")
        antes = self.foto()
        with self.assertRaises(supercontas.FechamentoInvalidoError) as contexto:
            supercontas.editar_superconta(self.sc, "2027-02", "Cartão A", data_vencimento="2027-02-08")
        self.assertIn("março de 2027", str(contexto.exception))
        self.assertEqual(self.foto(), antes)

    def test_vencimento_novo_leva_junto_o_fechamento_do_padrao(self):
        supercontas.editar_superconta(self.sc, "2027-02", "Cartão A", data_vencimento="2027-02-15")
        self.assertEqual(self.data(self.sc, "2027-02"), "2027-02-03")  # o padrão (dia 3) continua antes do dia 15

    def foto(self):
        tabelas = FINANCEIRAS + ("f1_faturas", "f1_supercontas", "f1_fechamento_padroes")
        return {t: self.consultar(f"SELECT * FROM {t} ORDER BY 1") for t in tabelas}


class TestOutrasModalidadesECompatibilidade(BaseFechamento):
    def test_avista_sem_fechamento(self):
        av = supercontas.criar_superconta_avista(self.usuario, "Débito", "2026-09")
        self.assertIsNone(supercontas.competencia_sugerida(av, "2026-09-10"))
        self.assertEqual(self.data(av, "2026-09"), None)
        with self.assertRaises(supercontas.OperacaoNaoDisponivelNaAvistaError):
            supercontas.alterar_fechamento(av, "2026-09", "2026-09-05", "em_diante")

    def test_p01_e_p02_continuam_iguais_e_respeitam_o_fechamento(self):
        sc = supercontas.criar_superconta(self.usuario, "Cartão A", 500.0, "2026-12-10", data_fechamento="2026-12-03")
        compra = supercontas.adicionar_compra(sc, "TV", 300.0, "parcelada", "2027-01", parcelas=3)
        supercontas.alterar_primeira_fatura(compra, "2027-02")  # P02: cria abril, com a data do padrão
        self.assertEqual(self.data(sc, "2027-04"), "2027-04-03")
        supercontas.excluir_parcelada(compra, "descontar")  # P01: as estimadas vazias saem
        self.assertEqual(supercontas.competencias_com_fatura(sc), ["2026-12"])
        self.assertEqual(self.data(sc, "2026-12"), "2026-12-03")
        self.assertEqual(self.padroes(sc), [("2026-12", 3, False)])


# ============================================================================== migração v13 -> v14
class TestMigracaoV14(BaseFechamento):
    def rebaixar_para_v13(self):
        apoio_banco.remover_objetos_v14(self.executar)
        conexao = _conectar_original(self.caminho_banco)
        try:
            self.assertTrue(db._verificar_schema_v13(conexao.cursor())["ok"])
        finally:
            conexao.close()

    def popular(self):
        self.parcelada(300.0, 3, "2026-10")
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-09", "2026-09-10")
        supercontas.criar_superconta_avista(self.usuario, "Débito", "2026-09")

    def todas(self):
        conexao = _conectar_original(self.caminho_banco)
        try:
            return db._todas_as_linhas(conexao.cursor())
        finally:
            conexao.close()

    def test_v13_com_dados_recebe_a_v14_com_backup_e_dados_preservados(self):
        self.popular()
        self.rebaixar_para_v13()
        antes = self.todas()
        resultado = db.migrar_schema_v14(self.caminho_banco)
        self.assertTrue(resultado["executado"])
        self.assertIn("sino_pre_migracao_v14_", resultado["backup"])
        self.assertTrue(db._verificar_integridade_backup(resultado["backup"]))
        backup = sqlite3.connect(resultado["backup"])
        try:
            self.assertEqual(backup.execute("PRAGMA user_version").fetchone()[0], 13)
        finally:
            backup.close()
        self.assertEqual(self.consultar("PRAGMA user_version")[0][0], 14)
        depois = self.todas()
        self.assertEqual({t: [linha[:len(antes[t][0])] if antes[t] else linha for linha in v]
                          for t, v in depois.items() if t in antes}, antes)
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_fechamento_padroes"), [(0,)])
        self.assertEqual(self.consultar("SELECT DISTINCT data_fechamento, fechamento_ajustado FROM f1_faturas"),
                         [(None, 0)])
        self.assertEqual(self.consultar("PRAGMA foreign_key_check"), [])
        self.assertTrue(db.validar_schema_atual(self.caminho_banco)["ok"])

    def test_repetir_nao_altera_e_preparar_banco_reconhece(self):
        self.popular()
        self.rebaixar_para_v13()
        with mock.patch.object(db, "NOME_DO_BANCO", self.caminho_banco):
            self.assertTrue(db.preparar_banco()["migracao_v14"]["executado"])
            sha, backups = self.sha256(), self.backups()
            for _ in range(2):
                self.assertEqual(db.migrar_schema_v14(self.caminho_banco),
                                 {"executado": False, "motivo": "já migrado", "backup": None})
                self.assertEqual(db.preparar_banco()["situacao"], "atual")
        self.assertEqual((self.sha256(), self.backups()), (sha, backups))

    def test_falha_no_meio_reverte_tudo(self):
        self.popular()
        self.rebaixar_para_v13()
        sha = self.sha256()

        def pela_metade(cursor):
            for tabela, coluna, definicao, _ in db.COLUNAS_V14[:2]:
                cursor.execute(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {definicao}")
            raise KeyboardInterrupt

        with mock.patch.object(db, "_aplicar_v14", pela_metade):
            with self.assertRaises(KeyboardInterrupt):
                db.migrar_schema_v14(self.caminho_banco)
        self.assertEqual((self.sha256(), self.consultar("PRAGMA user_version")[0][0]), (sha, 13))
        self.assertTrue(db.migrar_schema_v14(self.caminho_banco)["executado"])

    def test_recusas_sem_gravar(self):
        self.rebaixar_para_v13()
        self.executar("ALTER TABLE f1_faturas ADD COLUMN data_fechamento TEXT")
        sha = self.sha256()
        with self.assertRaisesRegex(db.SchemaV14IncompativelError, "já tem f1_faturas.data_fechamento"):
            db.migrar_schema_v14(self.caminho_banco)
        self.assertEqual((self.sha256(), self.backups()), (sha, []))
        self.executar("ALTER TABLE f1_faturas DROP COLUMN data_fechamento")
        self.executar(db.DDL_F1_FECHAMENTO_PADROES)
        sha = self.sha256()
        with self.assertRaisesRegex(db.SchemaV14IncompativelError, "já tem f1_fechamento_padroes"):
            db.migrar_schema_v14(self.caminho_banco)
        self.assertEqual((self.sha256(), self.backups()), (sha, []))
        self.executar("PRAGMA user_version = 15")
        with self.assertRaises(db.VersaoDeBancoNaoSuportadaError):
            db.migrar_schema_v14(self.caminho_banco)
        self.executar("PRAGMA user_version = 12")
        with self.assertRaisesRegex(db.SchemaV14IncompativelError, "migração v13 antes da v14"):
            db.migrar_schema_v14(self.caminho_banco)

    def sha256(self):
        import hashlib
        with open(self.caminho_banco, "rb") as arquivo:
            return hashlib.sha256(arquivo.read()).hexdigest()

    def backups(self):
        return sorted(os.listdir(self.pasta_backups)) if os.path.isdir(self.pasta_backups) else []


if __name__ == "__main__":
    unittest.main()
