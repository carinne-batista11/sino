"""
Sino 6.16 -- fechamento das faturas das supercontas de crédito (camada de dados e migração v14).

Fechamento PADRÃO da superconta (dia + mesmo mês/mês anterior, a partir de uma competência) e a DATA de cada
fatura (gravada como o vencimento; ajuste individual protegido). Compra no dia do fechamento vai para a
fatura seguinte. Só calendário: nenhuma compra, total ou pagamento muda.

Hoje fixo: 15/09/2026. Superconta "Cartão do Nubank" (TesteSupercontas): vence dia 20, sem fechamento.
"""

import os
import sqlite3
import unittest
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

    def sugestao(self, sc, data):
        r = supercontas.competencia_sugerida(sc, data)
        return None if r is None else r["competencia"]

    def padrao(self, sc):
        return supercontas.obter_superconta(sc)["fechamento_padrao"]


# ============================================================================== calendário e sugestão
class TestCalendario(BaseFechamento):
    def test_mesmo_mes_do_vencimento(self):
        """Fecha dia 3, vence dia 10."""
        sc = supercontas.criar_superconta(self.usuario, "Cartão A", 500.0, "2026-12-10", data_fechamento="2026-12-03")
        self.assertEqual(self.padrao(sc), {"dia": 3, "mes_anterior": False, "desde": "2026-12"})
        self.assertEqual(self.fechamento(sc, "2026-12")["data"], "2026-12-03")
        for data, esperada in (("2026-11-30", "2026-12"), ("2026-12-02", "2026-12"), ("2026-12-03", "2027-01"),
                               ("2026-12-04", "2027-01"), ("2027-01-02", "2027-01"), ("2027-01-03", "2027-02")):
            with self.subTest(data=data):
                self.assertEqual(self.sugestao(sc, data), esperada)

    def test_mes_anterior_ao_vencimento(self):
        """Fecha dia 28 do mês anterior, vence dia 5."""
        sc = supercontas.criar_superconta(self.usuario, "Cartão B", 500.0, "2026-12-05", data_fechamento="2026-11-28")
        self.assertEqual(self.padrao(sc), {"dia": 28, "mes_anterior": True, "desde": "2026-12"})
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
        self.assertEqual(self.fechamento(sc, "2027-02")["data"], "2027-02-27")
        self.assertEqual(supercontas.fatura_da_competencia(sc, "2027-02") is not None, True)

    def test_sem_fechamento_nao_sugere(self):
        self.assertIsNone(supercontas.obter_superconta(self.nubank)["fechamento_padrao"])
        self.assertIsNone(supercontas.competencia_sugerida(self.nubank, "2026-09-10"))
        self.assertEqual(self.fechamento(self.nubank, "2026-09"), {"data": None, "origem": None, "fechada": None})
        self.assertIsNone(supercontas.competencia_sugerida(self.nubank, None))

    def test_situacao_aberta_ou_fechada(self):
        sc = supercontas.criar_superconta(self.usuario, "Cartão A", 500.0, "2026-09-25", data_fechamento="2026-09-18")
        self.assertFalse(self.fechamento(sc, "2026-09")["fechada"])
        self.definir_hoje(__import__("datetime").date(2026, 9, 18))  # no dia do fechamento: fechada
        self.assertTrue(self.fechamento(sc, "2026-09")["fechada"])

    def test_obter_fatura_traz_o_fechamento(self):
        sc = supercontas.criar_superconta(self.usuario, "Cartão A", 500.0, "2026-12-10", data_fechamento="2026-12-03")
        self.assertEqual(supercontas.obter_fatura(sc, "2026-12")["fechamento"],
                         {"data": "2026-12-03", "origem": "fatura", "fechada": False})
        # Mês sem fatura, a partir do padrão: a data calculada (nada é gravado).
        self.assertEqual(supercontas.obter_fatura(sc, "2027-03")["fechamento"]["data"], "2027-03-03")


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
        conexao = _conectar_original(self.caminho_banco)
        try:
            self.assertEqual(db._dados_v14_invalidos(conexao.cursor()), 0)
            conexao.execute("UPDATE f1_supercontas SET fechamento_desde = NULL WHERE id = ?", (sc,))
            self.assertEqual(db._dados_v14_invalidos(conexao.cursor()), 1)
            conexao.rollback()
            conexao.execute("UPDATE f1_faturas SET data_fechamento = '2026-12-10' WHERE superconta_id = ?", (sc,))
            self.assertEqual(db._dados_v14_invalidos(conexao.cursor()), 1)  # no vencimento
            conexao.rollback()
        finally:
            conexao.close()


# ============================================================================== edição do fechamento
class TestEdicao(BaseFechamento):
    """Cartão A: fecha 3, vence 10, desde dezembro; faturas de dezembro a abril (compras em cada uma)."""

    def setUp(self):
        super().setUp()
        self.sc = supercontas.criar_superconta(self.usuario, "Cartão A", 500.0, "2026-12-10",
                                               data_fechamento="2026-12-03")
        supercontas.adicionar_compra(self.sc, "TV", 500.0, "parcelada", "2027-01", parcelas=4)

    def datas(self):
        return dict(self.consultar("SELECT competencia, data_fechamento FROM f1_faturas WHERE superconta_id = ? "
                                   "ORDER BY 1", (self.sc,)))

    def test_faturas_criadas_com_a_data_do_padrao(self):
        self.assertEqual(self.datas(), {"2026-12": "2026-12-03", "2027-01": "2027-01-03", "2027-02": "2027-02-03",
                                        "2027-03": "2027-03-03", "2027-04": "2027-04-03"})

    def test_ajuste_individual_so_nesta_fatura(self):
        financeiro = self.financeiro()
        supercontas.alterar_fechamento(self.sc, "2027-01", "2027-01-02", "somente")
        self.assertEqual(self.datas()["2027-01"], "2027-01-02")
        self.assertEqual(self.datas()["2027-02"], "2027-02-03")
        self.assertEqual(self.padrao(self.sc)["dia"], 3)
        self.assertEqual(self.fechamento(self.sc, "2027-01")["origem"], "ajuste")
        self.assertEqual(self.sugestao(self.sc, "2027-01-02"), "2027-02")  # 02/01 já é a fatura seguinte
        self.assertEqual(self.financeiro(), financeiro)

    def test_novo_padrao_daqui_em_diante_preserva_anteriores_e_ajustes(self):
        supercontas.alterar_fechamento(self.sc, "2027-03", "2027-03-01", "somente")  # ajuste em março
        financeiro = self.financeiro()
        supercontas.alterar_fechamento(self.sc, "2027-02", "2027-01-28", "em_diante")  # passa ao mês anterior
        datas = self.datas()
        self.assertEqual((datas["2026-12"], datas["2027-01"]), ("2026-12-03", "2027-01-03"))  # anteriores ficam
        self.assertEqual(datas["2027-02"], "2027-01-28")
        self.assertEqual(datas["2027-03"], "2027-03-01")  # o ajuste individual fica
        self.assertEqual(datas["2027-04"], "2027-03-28")
        self.assertEqual(self.padrao(self.sc), {"dia": 28, "mes_anterior": True, "desde": "2026-12"})
        self.assertEqual(self.financeiro(), financeiro)

    def test_remover(self):
        supercontas.alterar_fechamento(self.sc, "2027-02", None, "somente")
        self.assertEqual(self.fechamento(self.sc, "2027-02"), {"data": None, "origem": "ajuste", "fechada": None})
        supercontas.alterar_fechamento(self.sc, "2027-03", None, "em_diante")
        self.assertIsNone(self.padrao(self.sc))
        datas = self.datas()
        self.assertEqual((datas["2027-01"], datas["2027-03"], datas["2027-04"]), ("2027-01-03", None, None))
        self.assertIsNone(self.fechamento(self.sc, "2027-05")["data"])

    def test_configurar_numa_superconta_existente_sem_datas_historicas(self):
        supercontas.adicionar_compra(self.nubank, "Livro", 30.0, "unica", "2026-10")
        supercontas.adicionar_compra(self.nubank, "Livro 2", 30.0, "unica", "2026-11")
        supercontas.alterar_fechamento(self.nubank, "2026-10", "2026-10-13", "em_diante")
        self.assertEqual(self.fechamento(self.nubank, "2026-09")["data"], None)  # anterior: não informado
        self.assertEqual(self.fechamento(self.nubank, "2026-10")["data"], "2026-10-13")
        self.assertEqual(self.fechamento(self.nubank, "2026-11")["data"], "2026-11-13")
        # Uma compra retroativa cria agosto (antes do padrão): sem data.
        supercontas.adicionar_compra(self.nubank, "Antiga", 10.0, "unica", "2026-08")
        self.assertIsNone(self.consultar("SELECT data_fechamento FROM f1_faturas WHERE superconta_id = ? AND "
                                         "competencia = '2026-08'", (self.nubank,))[0][0])
        self.assertEqual(self.fechamento(self.nubank, "2026-08")["origem"], None)
        # A sugestão usa o padrão também nos meses sem data (só cálculo).
        self.assertEqual(self.sugestao(self.nubank, "2026-08-20"), "2026-09")

    def test_editar_superconta_vencimento_e_fechamento_juntos(self):
        # Vencimento passa ao dia 5 e o fechamento ao dia 28 do mês anterior, a partir de fevereiro.
        supercontas.editar_superconta(self.sc, "2027-02", "Cartão A", data_vencimento="2027-02-05",
                                      data_fechamento="2027-01-28", escopo_fechamento="em_diante")
        datas = self.datas()
        self.assertEqual((datas["2027-01"], datas["2027-02"], datas["2027-03"]),
                         ("2027-01-03", "2027-01-28", "2027-02-28"))
        self.assertEqual(supercontas.obter_fatura(self.sc, "2027-03")["data_vencimento"], "2027-03-05")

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
        self.assertEqual(self.datas()["2027-02"], "2027-02-03")  # o padrão (dia 3) continua antes do dia 15

    def foto(self):
        tabelas = FINANCEIRAS + ("f1_faturas", "f1_supercontas")
        return {t: self.consultar(f"SELECT * FROM {t} ORDER BY 1") for t in tabelas}


class TestOutrasModalidadesECompatibilidade(BaseFechamento):
    def test_avista_sem_fechamento(self):
        av = supercontas.criar_superconta_avista(self.usuario, "Débito", "2026-09")
        self.assertIsNone(supercontas.competencia_sugerida(av, "2026-09-10"))
        self.assertEqual(self.fechamento(av, "2026-09")["data"], None)
        with self.assertRaises(supercontas.OperacaoNaoDisponivelNaAvistaError):
            supercontas.alterar_fechamento(av, "2026-09", "2026-09-05", "em_diante")

    def test_p01_e_p02_continuam_iguais_e_respeitam_o_fechamento(self):
        sc = supercontas.criar_superconta(self.usuario, "Cartão A", 500.0, "2026-12-10", data_fechamento="2026-12-03")
        compra = supercontas.adicionar_compra(sc, "TV", 300.0, "parcelada", "2027-01", parcelas=3)
        supercontas.alterar_primeira_fatura(compra, "2027-02")  # P02: cria abril com a data do padrão
        self.assertEqual(self.consultar("SELECT data_fechamento FROM f1_faturas WHERE superconta_id = ? AND "
                                        "competencia = '2027-04'", (sc,))[0][0], "2027-04-03")
        supercontas.excluir_parcelada(compra, "descontar")  # P01: as estimadas vazias saem
        self.assertEqual(supercontas.competencias_com_fatura(sc), ["2026-12"])
        self.assertEqual(self.fechamento(sc, "2026-12")["data"], "2026-12-03")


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
                          for t, v in depois.items()}, antes)
        self.assertEqual(self.consultar("SELECT DISTINCT dia_fechamento, fechamento_mes_anterior, fechamento_desde "
                                        "FROM f1_supercontas"), [(None, None, None)])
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
