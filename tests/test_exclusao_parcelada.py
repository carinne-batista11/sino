"""
Exclusão integral da compra parcelada na superconta de crédito (10/12/2026) -- camada de dados.

Regras (decisões da autora de 10/12/2026):
  * todas as parcelas saem, numa transação, mesmo em faturas com registros de pagamento (exceção à D5
    só nesta operação); nenhuma parcela sai sozinha (F1-14 continua);
  * "descontar": o total informado cai pelo valor das parcelas, SEM limite pelo valor pago (o pago pode
    passar do total: "valor pago excedente", só calculado); "manter": o total informado fica e o valor
    vai para as compras não detalhadas; estimada com pagamento ativo passa a ter total informado igual
    ao que tinha; estimadas sem pagamento ativo seguem o cálculo automático;
  * nenhum registro de pagamento (ativo ou estornado) é tocado; saldo nunca negativo; Paga quando o
    pago é igual ou maior que o total;
  * total informado nunca negativo; chegando a zero, a fatura volta a ser estimativa;
  * estimadas vazias e sem registros de pagamento saem; a competência inicial avança se a fatura
    dela sair.

Hoje fixo: 15/09/2026 (exceto o caso de 10/12/2026, com valores fictícios). Superconta "Cartão do Nubank",
vencimento dia 20, setembro com total informado de R$ 800,00 (TesteSupercontas).
"""

import unittest
from datetime import date
from unittest import mock

from test_f1_supercontas import TesteSupercontas, criar_lancamento_prototipo

import pagamentos  # noqa: E402
import supercontas  # noqa: E402
from apoio_banco import db  # noqa: E402

TABELAS = ("contas", "f1_faturas", "f1_lancamentos", "f1_lancamentos_series", "f1_supercontas",
           "series_recorrencia", "parcelamentos", "ocorrencias_valor_pendente", "pp_pagamentos",
           "f1_pagamentos_descricao", "f1_competencias_excluidas")


class Base(TesteSupercontas):
    def foto(self):
        return {t: self.consultar(f"SELECT * FROM {t} ORDER BY 1") for t in TABELAS}

    def pagamentos_gravados(self):
        return self.consultar("SELECT * FROM pp_pagamentos ORDER BY id")

    def parcelada(self, valor=200.0, parcelas=2, primeira="2026-10", modo="detalhar", nome="Tênis", **extra):
        funcao = supercontas.detalhar_compra if modo == "detalhar" else supercontas.adicionar_compra
        return funcao(self.nubank, nome, valor, "parcelada", primeira, parcelas=parcelas, **extra)

    def pagar(self, competencia, reais, data=None):
        return pagamentos.registrar_pagamento_parcial(self.conta_da_fatura(competencia), int(round(reais * 100)),
                                                      data)

    def resumo(self, competencia):
        f = self.fatura(competencia)
        if not f["existe"]:
            return None
        return {"total": f["total"], "pago": f["total_pago"], "saldo": f["saldo_devedor"],
                "excedente": f["pago_acima_do_total"], "status": f["status"], "estimativa": f["estimativa"],
                "nao_detalhado": f["nao_detalhado"]}

    def existe(self, competencia):
        return self.fatura(competencia)["existe"]

    def sem_parcelas(self, primeira_id):
        serie = self.consultar("SELECT serie_id FROM contas WHERE id = ?", (primeira_id,))
        return not serie


# ============================================================================== cenários financeiros
class TestFaturaIntegralmentePaga(Base):
    """A tabela aprovada: total R$ 500,00, parcela R$ 100,00, pagamento de R$ 500,00."""

    def setUp(self):
        super().setUp()
        supercontas.definir_total(self.nubank, "2026-10", 500.0)
        self.compra = self.parcelada()  # outubro 100 (detalhada) + novembro 100 (estimativa)
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-10", "2026-09-10")
        self.registros = self.pagamentos_gravados()
        self.assertEqual(self.resumo("2026-10")["status"], "pago")

    def test_descontar_deixa_o_pago_acima_do_total_e_a_fatura_paga(self):
        supercontas.excluir_parcelada(self.compra, "descontar")
        self.assertEqual(self.resumo("2026-10"), {"total": 400.0, "pago": 500.0, "saldo": 0.0, "excedente": 100.0,
                                                  "status": "pago", "estimativa": False, "nao_detalhado": 400.0})
        self.assertEqual(self.fatura("2026-10")["data_pagamento"], "2026-09-10")
        self.assertEqual(self.pagamentos_gravados(), self.registros)
        self.assertFalse(self.existe("2026-11"))  # estimativa vazia e sem registros
        self.assertTrue(self.sem_parcelas(self.compra))

    def test_manter_leva_o_valor_para_nao_detalhado(self):
        supercontas.excluir_parcelada(self.compra, "manter")
        self.assertEqual(self.resumo("2026-10"), {"total": 500.0, "pago": 500.0, "saldo": 0.0, "excedente": 0.0,
                                                  "status": "pago", "estimativa": False, "nao_detalhado": 500.0})
        self.assertEqual(self.pagamentos_gravados(), self.registros)
        self.assertFalse(self.existe("2026-11"))

    def test_rotulo_do_pagamento_continua_integral(self):
        supercontas.excluir_parcelada(self.compra, "descontar")
        situacao = supercontas.situacao_da_fatura(self.nubank, "2026-10")
        self.assertEqual(situacao["saldo_centavos"], 0)
        self.assertEqual(situacao["pago_acima_do_total_centavos"], 10000)
        self.assertEqual(list(pagamentos.rotulos_para_exibir(situacao).values()), ["Pagamento integral"])

    def test_a_partir_de_qualquer_parcela(self):
        segunda = self.consultar("SELECT id FROM contas WHERE serie_id = (SELECT serie_id FROM contas "
                                 "WHERE id = ?) AND posicao = 2", (self.compra,))[0][0]
        supercontas.excluir_parcelada(segunda, "descontar")
        self.assertTrue(self.sem_parcelas(self.compra))
        self.assertEqual(self.resumo("2026-10")["total"], 400.0)


class TestFaturaParcialmentePaga(Base):
    def setUp(self):
        super().setUp()
        supercontas.definir_total(self.nubank, "2026-10", 500.0)
        self.compra = self.parcelada()

    def test_parcial_continua_com_saldo(self):
        self.pagar("2026-10", 300.0)
        supercontas.excluir_parcelada(self.compra, "descontar")
        self.assertEqual(self.resumo("2026-10")["total"], 400.0)
        self.assertEqual((self.resumo("2026-10")["saldo"], self.resumo("2026-10")["status"]), (100.0, "pendente"))

    def test_parcial_com_manter(self):
        self.pagar("2026-10", 300.0)
        supercontas.excluir_parcelada(self.compra, "manter")
        self.assertEqual((self.resumo("2026-10")["total"], self.resumo("2026-10")["saldo"]), (500.0, 200.0))

    def test_parcial_que_passa_a_ficar_quitada(self):
        self.pagar("2026-10", 250.0, "2026-09-01")
        self.pagar("2026-10", 200.0, "2026-09-12")
        supercontas.excluir_parcelada(self.compra, "descontar")
        r = self.resumo("2026-10")
        self.assertEqual((r["total"], r["pago"], r["saldo"], r["excedente"], r["status"]),
                         (400.0, 450.0, 0.0, 50.0, "pago"))
        # A data da quitação: o último pagamento ativo na ordem de registro.
        self.assertEqual(self.fatura("2026-10")["data_pagamento"], "2026-09-12")


class TestFaturaSemPagamentos(Base):
    def setUp(self):
        super().setUp()
        supercontas.definir_total(self.nubank, "2026-10", 500.0)
        self.compra = self.parcelada()

    def test_descontar(self):
        supercontas.excluir_parcelada(self.compra, "descontar")
        self.assertEqual((self.resumo("2026-10")["total"], self.resumo("2026-10")["status"]), (400.0, "pendente"))

    def test_manter(self):
        supercontas.excluir_parcelada(self.compra, "manter")
        self.assertEqual((self.resumo("2026-10")["total"], self.resumo("2026-10")["nao_detalhado"]), (500.0, 500.0))

    def test_adicionada_volta_ao_total_anterior(self):
        """O inverso de "Adicionar compra": descontar devolve exatamente o total de antes."""
        compra = self.parcelada(300.0, 3, "2026-10", modo="adicionar", nome="Fone")
        self.assertEqual(self.resumo("2026-10")["total"], 600.0)
        supercontas.excluir_parcelada(compra, "descontar")
        self.assertEqual(self.resumo("2026-10")["total"], 500.0)


class TestPagamentosEstornados(Base):
    def setUp(self):
        super().setUp()
        supercontas.definir_total(self.nubank, "2026-10", 500.0)
        self.compra = self.parcelada()

    def test_estorno_preservado_e_fatura_pendente(self):
        situacao = self.pagar("2026-10", 500.0)
        p = situacao["pagamentos"][0]
        pagamentos.estornar_pagamento(p["id"], (p["valor_centavos"], p["data_pagamento"]))
        registros = self.pagamentos_gravados()
        supercontas.excluir_parcelada(self.compra, "descontar")
        self.assertEqual(self.pagamentos_gravados(), registros)
        r = self.resumo("2026-10")
        self.assertEqual((r["total"], r["pago"], r["saldo"], r["status"]), (400.0, 0.0, 400.0, "pendente"))

    def test_estimada_so_com_a_parcela_e_um_estorno_fica_com_total_zero(self):
        situacao = self.pagar("2026-11", 100.0)  # novembro: estimativa só com a parcela 2
        p = situacao["pagamentos"][0]
        pagamentos.estornar_pagamento(p["id"], (p["valor_centavos"], p["data_pagamento"]))
        supercontas.excluir_parcelada(self.compra, "manter")
        r = self.resumo("2026-11")
        self.assertIsNotNone(r)  # tem registro de pagamento: não sai
        self.assertEqual((r["total"], r["estimativa"]), (0.0, True))
        self.assertEqual(self.registros_de_pagamento(self.conta_da_fatura("2026-11")), 1)


class TestFaturasEstimadas(Base):
    def setUp(self):
        super().setUp()
        self.compra = self.parcelada(200.0, 2, "2026-11")  # novembro e dezembro: estimativas
        supercontas.detalhar_compra(self.nubank, "Mercado", 200.0, "unica", "2026-11")

    def test_sem_pagamentos_cai_nas_duas_opcoes(self):
        for ajuste in ("descontar", "manter"):
            with self.subTest(ajuste=ajuste):
                previa = supercontas.previa_exclusao_parcelada(self.compra)["opcoes"][ajuste]["faturas"]
                novembro = [f for f in previa if f["competencia"] == "2026-11"][0]
                self.assertEqual((novembro["depois"]["total"], novembro["depois"]["estimativa"]), (200.0, True))
                dezembro = [f for f in previa if f["competencia"] == "2026-12"][0]
                self.assertTrue(dezembro["removida"])
        supercontas.excluir_parcelada(self.compra, "manter")
        self.assertEqual(self.resumo("2026-11")["total"], 200.0)
        self.assertFalse(self.existe("2026-12"))

    def test_com_pagamento_ativo_e_descontar(self):
        self.pagar("2026-11", 300.0)
        supercontas.excluir_parcelada(self.compra, "descontar")
        r = self.resumo("2026-11")
        self.assertEqual((r["total"], r["pago"], r["excedente"], r["status"], r["estimativa"]),
                         (200.0, 300.0, 100.0, "pago", True))

    def test_com_pagamento_ativo_e_manter_fixa_o_total(self):
        self.pagar("2026-11", 300.0)
        previa = supercontas.previa_exclusao_parcelada(self.compra)["opcoes"]["manter"]["faturas"]
        self.assertTrue([f for f in previa if f["competencia"] == "2026-11"][0]["fixada"])
        supercontas.excluir_parcelada(self.compra, "manter")
        r = self.resumo("2026-11")
        self.assertEqual((r["total"], r["pago"], r["excedente"], r["status"], r["estimativa"], r["nao_detalhado"]),
                         (300.0, 300.0, 0.0, "pago", False, 100.0))

    def test_com_pagamento_parcial_e_manter(self):
        self.pagar("2026-11", 100.0)
        supercontas.excluir_parcelada(self.compra, "manter")
        r = self.resumo("2026-11")
        self.assertEqual((r["total"], r["saldo"], r["estimativa"]), (300.0, 200.0, False))

    def test_so_com_estorno_e_manter_segue_o_calculo_automatico(self):
        situacao = self.pagar("2026-11", 300.0)
        p = situacao["pagamentos"][0]
        pagamentos.estornar_pagamento(p["id"], (p["valor_centavos"], p["data_pagamento"]))
        supercontas.excluir_parcelada(self.compra, "manter")
        self.assertEqual((self.resumo("2026-11")["total"], self.resumo("2026-11")["estimativa"]), (200.0, True))


class TestParcelamentoMisto(Base):
    """Setembro informada (800) e paga; outubro informada (500) com pagamento parcial; novembro
    estimada com outra compra; dezembro estimada só com a parcela. Valor com diferença de centavos."""

    def setUp(self):
        super().setUp()
        supercontas.definir_total(self.nubank, "2026-10", 500.0)
        supercontas.detalhar_compra(self.nubank, "Mercado", 50.0, "unica", "2026-11")
        self.compra = supercontas.detalhar_compra(self.nubank, "Geladeira", 400.01, "parcelada", "2026-09",
                                                  parcelas=4)
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-09", "2026-09-05")
        self.pagar("2026-10", 200.0)
        self.valores_parcelas = [v for (v,) in self.consultar(
            "SELECT valor FROM contas WHERE serie_id = (SELECT serie_id FROM contas WHERE id = ?) "
            "ORDER BY posicao", (self.compra,))]
        self.assertEqual(self.valores_parcelas, [100.01, 100.0, 100.0, 100.0])

    def test_descontar(self):
        registros = self.pagamentos_gravados()
        supercontas.excluir_parcelada(self.compra, "descontar")
        set_ = self.resumo("2026-09")
        self.assertEqual((set_["total"], set_["pago"], set_["excedente"], set_["status"]),
                         (699.99, 800.0, 100.01, "pago"))
        out = self.resumo("2026-10")
        self.assertEqual((out["total"], out["pago"], out["saldo"], out["status"]), (400.0, 200.0, 200.0, "pendente"))
        self.assertEqual((self.resumo("2026-11")["total"], self.resumo("2026-11")["estimativa"]), (50.0, True))
        self.assertFalse(self.existe("2026-12"))
        self.assertEqual(self.pagamentos_gravados(), registros)

    def test_manter(self):
        supercontas.excluir_parcelada(self.compra, "manter")
        self.assertEqual((self.resumo("2026-09")["total"], self.resumo("2026-09")["excedente"]), (800.0, 0.0))
        self.assertEqual((self.resumo("2026-10")["total"], self.resumo("2026-10")["saldo"]), (500.0, 300.0))
        self.assertEqual(self.resumo("2026-11")["total"], 50.0)
        self.assertFalse(self.existe("2026-12"))


class TestParcelamentoExtenso(Base):
    def test_36_parcelas_com_arredondamento(self):
        compra = supercontas.adicionar_compra(self.nubank, "Carro", 1000.0, "parcelada", "2026-09", parcelas=36)
        valores = [v for (v,) in self.consultar("SELECT valor FROM contas WHERE serie_id = (SELECT serie_id FROM "
                                                "contas WHERE id = ?) ORDER BY posicao", (compra,))]
        self.assertEqual((valores[0], valores[1], len(valores)), (28.05, 27.77, 36))
        self.assertEqual(self.resumo("2026-09")["total"], 828.05)
        previa = supercontas.previa_exclusao_parcelada(compra)
        self.assertEqual((len(previa["parcelas"]), previa["valor_total"], previa["quantidade"]), (36, 1000.0, 36))
        self.assertEqual(len(previa["opcoes"]["descontar"]["faturas"]), 36)
        supercontas.excluir_parcelada(compra, "descontar")
        self.assertEqual(self.resumo("2026-09")["total"], 800.0)
        self.assertEqual(supercontas.competencias_com_fatura(self.nubank), ["2026-09"])


# ================================================================================= regras de bordo
class TestRecusasEBordos(Base):
    def setUp(self):
        super().setUp()
        supercontas.definir_total(self.nubank, "2026-10", 500.0)
        self.compra = self.parcelada()

    def test_ajuste_invalido_nao_grava(self):
        antes = self.foto()
        with self.assertRaises(supercontas.AjusteDaExclusaoError):
            supercontas.excluir_parcelada(self.compra, "somente")
        self.assertEqual(self.foto(), antes)

    def test_so_parcelada(self):
        unica = supercontas.detalhar_compra(self.nubank, "Livro", 30.0, "unica", "2026-10")
        with self.assertRaises(supercontas.ValorInvalidoError):
            supercontas.excluir_parcelada(unica, "descontar")

    def test_parcela_sozinha_continua_proibida(self):
        with self.assertRaises(supercontas.ParcelaNaoExcluivelError) as contexto:
            supercontas.excluir_lancamento(self.compra, "somente")
        self.assertIn("exclua a compra parcelada inteira", str(contexto.exception))

    def test_cancelamento_antigo_continua_com_a_d5(self):
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-10")
        antes = self.foto()
        with self.assertRaises(supercontas.HistoricoProtegidoError):
            supercontas.cancelar_parcelada(self.compra)
        self.assertEqual(self.foto(), antes)

    def test_total_negativo_recusa_so_descontar(self):
        # Outubro: total 100 com compras acima do total (o estado de uma ocorrência gerada depois, D4).
        supercontas.definir_total(self.nubank, "2026-11", 100.0)
        criar_lancamento_prototipo(self.nubank, "Sofá", 300.0, "parcelada", "2026-11", parcelas=2)
        sofa = self.consultar("SELECT id FROM contas WHERE nome = 'Sofá' ORDER BY posicao")[0][0]
        self.assertEqual(self.fatura("2026-11")["excedente"], 150.0)
        previa = supercontas.previa_exclusao_parcelada(sofa)
        self.assertIn("total negativo", previa["opcoes"]["descontar"]["recusa"])
        self.assertIn("faturas", previa["opcoes"]["manter"])
        antes = self.foto()
        with self.assertRaises(supercontas.TotalNegativoNaExclusaoError):
            supercontas.excluir_parcelada(sofa, "descontar")
        self.assertEqual(self.foto(), antes)
        supercontas.excluir_parcelada(sofa, "manter")
        self.assertEqual((self.resumo("2026-11")["total"], self.fatura("2026-11")["excedente"]), (100.0, 0.0))

    def test_informada_que_chega_a_zero_volta_a_estimativa_e_sai(self):
        supercontas.definir_total(self.nubank, "2026-11", 100.0)  # só a parcela 2
        supercontas.excluir_parcelada(self.compra, "descontar")
        self.assertFalse(self.existe("2026-11"))

    def test_informada_que_chega_a_zero_com_pagamento_fica(self):
        supercontas.definir_total(self.nubank, "2026-11", 100.0)
        self.pagar("2026-11", 100.0)
        previa = supercontas.previa_exclusao_parcelada(self.compra)["opcoes"]["descontar"]["faturas"]
        self.assertTrue([f for f in previa if f["competencia"] == "2026-11"][0]["voltou_a_estimativa"])
        supercontas.excluir_parcelada(self.compra, "descontar")
        r = self.resumo("2026-11")
        self.assertEqual((r["total"], r["pago"], r["excedente"], r["status"], r["estimativa"]),
                         (0.0, 100.0, 100.0, "pago", True))

    def test_parcela_com_pagamento_proprio_recusa_tudo(self):
        """Conferência defensiva: um registro na própria parcela (nunca acontece pela tela) não é apagado."""
        self.executar("INSERT INTO pp_pagamentos (conta_id, valor_centavos, data_pagamento, tipo, registrado_em) "
                      "VALUES (?, 100, '2026-09-01', 'parcial', '2026-09-01T00:00:00')", (self.compra,))
        antes = self.foto()
        with self.assertRaises(supercontas.ParcelaComPagamentosError):
            supercontas.excluir_parcelada(self.compra, "descontar")
        self.assertEqual(self.foto(), antes)

    def test_atomicidade_falha_no_fim_desfaz_tudo(self):
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-10")
        antes = self.foto()
        with mock.patch.object(supercontas, "_avancar_competencia_inicial", side_effect=RuntimeError("falha")):
            with self.assertRaises(RuntimeError):
                supercontas.excluir_parcelada(self.compra, "descontar")
        self.assertEqual(self.foto(), antes)

    def test_atomicidade_falha_na_sincronizacao(self):
        antes = self.foto()
        original = supercontas._sincronizar

        def quebrar(cursor, superconta_id, **kwargs):
            original(cursor, superconta_id, **kwargs)
            raise RuntimeError("falha depois de sincronizar")

        with mock.patch.object(supercontas, "_sincronizar", side_effect=quebrar):
            with self.assertRaises(RuntimeError):
                supercontas.excluir_parcelada(self.compra, "manter")
        self.assertEqual(self.foto(), antes)

    def test_previa_nao_grava_nada(self):
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-10")
        antes = self.foto()
        supercontas.previa_exclusao_parcelada(self.compra)
        self.assertEqual(self.foto(), antes)


class TestPreviaIgualAoGravado(Base):
    """A prévia de cada opção é o resultado gravado, fatura a fatura."""

    def montar(self):
        supercontas.definir_total(self.nubank, "2026-10", 500.0)
        supercontas.detalhar_compra(self.nubank, "Mercado", 50.0, "unica", "2026-11")
        compra = supercontas.detalhar_compra(self.nubank, "Geladeira", 400.01, "parcelada", "2026-09", parcelas=4)
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-09", "2026-09-05")
        self.pagar("2026-10", 450.0)
        self.pagar("2026-11", 100.0)
        return compra

    def test_as_duas_opcoes(self):
        for ajuste in ("descontar", "manter"):
            with self.subTest(ajuste=ajuste):
                self.tearDown_parcial()
                compra = self.montar()
                previa = supercontas.previa_exclusao_parcelada(compra)["opcoes"][ajuste]
                supercontas.excluir_parcelada(compra, ajuste)
                for f in previa["faturas"]:
                    real = self.resumo(f["competencia"])
                    if f["depois"] is None:
                        self.assertIsNone(real)
                        continue
                    d = f["depois"]
                    self.assertEqual((d["total"], d["pago"], d["saldo"], d["pago_acima_do_total"], d["estimativa"]),
                                     (real["total"], real["pago"], real["saldo"], real["excedente"],
                                      real["estimativa"]))
                    self.assertEqual(d["status"], real["status"])
                self.assertEqual(previa["competencia_inicial"][1],
                                 supercontas.obter_superconta(self.nubank)["competencia_inicial"])

    def tearDown_parcial(self):
        """Recomeça com um banco limpo dentro do mesmo teste (uma superconta nova a cada opção)."""
        for tabela in ("pp_pagamentos", "f1_lancamentos", "f1_lancamentos_series", "f1_faturas",
                       "f1_competencias_excluidas", "parcelamentos", "contas", "series_recorrencia",
                       "f1_supercontas"):
            self.executar(f"DELETE FROM {tabela}")
        self.nubank = supercontas.criar_superconta(self.usuario, "Cartão do Nubank", 800.0, "2026-09-20")


# ========================================================================== competência inicial
class TestCompetenciaInicial(Base):
    def test_avanca_quando_a_primeira_fatura_sai(self):
        # Uma compra lançada antes da primeira fatura recua a inicial (E3); excluí-la a devolve.
        compra = self.parcelada(200.0, 2, "2026-07")
        self.assertEqual(supercontas.obter_superconta(self.nubank)["competencia_inicial"], "2026-07")
        supercontas.excluir_parcelada(compra, "descontar")
        self.assertEqual(supercontas.obter_superconta(self.nubank)["competencia_inicial"], "2026-09")

    def test_nao_muda_quando_a_primeira_fatura_fica(self):
        compra = self.parcelada(200.0, 2, "2026-10")
        supercontas.excluir_parcelada(compra, "descontar")
        self.assertEqual(supercontas.obter_superconta(self.nubank)["competencia_inicial"], "2026-09")

    def test_mes_excluido_por_somente_este_mes_continua_no_periodo(self):
        """D01: a inicial sem fatura (excluída "somente este mês") não é a fatura removida pela operação."""
        supercontas.excluir_superconta(self.nubank, "2026-09", "somente")
        compra = self.parcelada(200.0, 2, "2026-11")
        supercontas.excluir_parcelada(compra, "descontar")
        self.assertEqual(supercontas.obter_superconta(self.nubank)["competencia_inicial"], "2026-09")

    def test_sem_nenhum_registro_restante_a_inicial_fica(self):
        outra = supercontas.criar_superconta(self.usuario, "Inter", 100.0, "2026-09-10")
        supercontas.excluir_superconta(outra, "2026-09", "somente")  # tira a fatura de setembro
        compra = supercontas.detalhar_compra(outra, "TV", 200.0, "parcelada", "2026-10", parcelas=2)
        supercontas.excluir_parcelada(compra, "descontar")
        self.assertEqual(supercontas.obter_superconta(outra)["competencia_inicial"], "2026-09")
        self.assertEqual(supercontas.competencias_com_fatura(outra), [])


# ============================================================ pagamentos com valor pago excedente
class TestPagamentosComExcedente(Base):
    """Total R$ 400,00 depois da exclusão, com pagamentos que somam mais."""

    def preparar(self, *valores):
        supercontas.definir_total(self.nubank, "2026-10", 500.0)
        compra = self.parcelada()
        for i, reais in enumerate(valores):
            self.pagar("2026-10", reais, f"2026-09-0{i + 1}")
        supercontas.excluir_parcelada(compra, "descontar")
        return supercontas.situacao_da_fatura(self.nubank, "2026-10")

    def editar(self, pagamento, centavos, data=None):
        return pagamentos.editar_pagamento(pagamento["id"], centavos, data or pagamento["data_pagamento"],
                                           (pagamento["valor_centavos"], pagamento["data_pagamento"]))

    def test_corrigir_so_a_data(self):
        p = self.preparar(500.0)["ativos"][0]
        nova = self.editar(p, 50000, "2026-09-09")
        self.assertEqual((nova["status"], nova["pago_acima_do_total_centavos"]), ("pago", 10000))
        self.assertEqual(self.fatura("2026-10")["data_pagamento"], "2026-09-09")

    def test_nao_aumenta_o_excedente(self):
        p = self.preparar(500.0)["ativos"][0]
        with self.assertRaises(pagamentos.PagamentosAcimaDoValorError):
            self.editar(p, 50001)

    def test_reduzir_ate_abaixo_do_total_reabre(self):
        p = self.preparar(500.0)["ativos"][0]
        self.assertEqual(self.editar(p, 45000)["status"], "pago")
        p = supercontas.situacao_da_fatura(self.nubank, "2026-10")["ativos"][0]
        nova = self.editar(p, 35000)
        self.assertEqual((nova["status"], nova["saldo_centavos"]), ("pendente", 5000))

    def test_estornar(self):
        p = self.preparar(500.0)["ativos"][0]
        nova = pagamentos.estornar_pagamento(p["id"], (p["valor_centavos"], p["data_pagamento"]))
        self.assertEqual((nova["status"], nova["saldo_centavos"], nova["pago_acima_do_total_centavos"]),
                         ("pendente", 40000, 0))

    def test_desfazer_o_ultimo_que_ainda_cobre_o_total(self):
        situacao = self.preparar(400.0, 100.0)
        self.assertEqual(situacao["pago_acima_do_total_centavos"], 10000)
        nova = pagamentos.desfazer_pagamentos(situacao["conta_id"], "ultimo", [p["id"] for p in situacao["ativos"]])
        self.assertEqual((nova["status"], nova["pago_centavos"], nova["saldo_centavos"]), ("pago", 40000, 0))
        self.assertEqual(self.fatura("2026-10")["data_pagamento"], "2026-09-01")

    def test_desfazer_o_ultimo_que_nao_cobre_reabre(self):
        situacao = self.preparar(300.0, 200.0)
        revertido, continua, aberto = pagamentos.previa_da_reversao(situacao, "ultimo")
        self.assertEqual((revertido, continua, aberto), (20000, 30000, 10000))
        nova = pagamentos.desfazer_pagamentos(situacao["conta_id"], "ultimo", [p["id"] for p in situacao["ativos"]])
        self.assertEqual((nova["status"], nova["saldo_centavos"]), ("pendente", 10000))

    def test_previa_da_reversao_nunca_negativa(self):
        situacao = self.preparar(400.0, 100.0)
        self.assertEqual(pagamentos.previa_da_reversao(situacao, "ultimo"), (10000, 40000, 0))

    def test_novo_pagamento_recusado_na_fatura_paga(self):
        self.preparar(500.0)
        with self.assertRaises(pagamentos.ContaJaPagaError):
            self.pagar("2026-10", 1.0)

    def test_outras_operacoes_nao_reduzem_mais(self):
        self.preparar(500.0)
        with self.assertRaises(db.ValorMenorQuePagoError):
            supercontas.definir_total(self.nubank, "2026-10", 300.0)
        # Subir o total continua possível (fica paga enquanto o pago cobrir).
        supercontas.definir_total(self.nubank, "2026-10", 450.0)
        self.assertEqual((self.resumo("2026-10")["status"], self.resumo("2026-10")["excedente"]), ("pago", 50.0))
        supercontas.adicionar_compra(self.nubank, "Cinema", 100.0, "unica", "2026-10")
        r = self.resumo("2026-10")
        self.assertEqual((r["total"], r["saldo"], r["status"]), (550.0, 50.0, "pendente"))


class TestContasComunsInalteradas(Base):
    """Pago nunca passa do valor numa conta comum: as funções compartilhadas dão o mesmo resultado de antes."""

    def test_rotulos_e_quitacao_da_conta_comum(self):
        conta = db.criar_conta_unica(self.usuario, "Luz", 180.0, "2026-09-25")
        pagamentos.registrar_pagamento_parcial(conta, 8000, "2026-09-01")
        situacao = pagamentos.registrar_pagamento_parcial(conta, 10000, "2026-09-02")
        self.assertEqual((situacao["status"], situacao["saldo_centavos"], situacao["pago_acima_do_total_centavos"]),
                         ("pago", 0, 0))
        self.assertEqual(sorted(pagamentos.rotulos_para_exibir(situacao).values()),
                         ["Pagamento do saldo", "Pagamento parcial"])
        nova = pagamentos.desfazer_pagamentos(conta, "ultimo", [p["id"] for p in situacao["ativos"]])
        self.assertEqual((nova["status"], nova["saldo_centavos"]), ("pendente", 10000))
        with self.assertRaises(pagamentos.PagamentosAcimaDoValorError):
            p = nova["ativos"][0]
            pagamentos.editar_pagamento(p["id"], 18001, p["data_pagamento"], (p["valor_centavos"],
                                                                                p["data_pagamento"]))
        with self.assertRaises(db.ValorMenorQuePagoError):
            db.editar_conta_ocorrencia(conta, valor=70.0)


# ============================================================== impactos (Gráfico, Início, outras compras)
class TestImpactos(Base):
    """Outubro informado em R$ 500,00 e pago: TV parcelada (Lazer, 2 × 100), Livro único (Estudos, 30) e
    Assinatura recorrente (Assinaturas, 20/mês até dezembro), todas detalhadas."""

    def setUp(self):
        super().setUp()
        supercontas.definir_total(self.nubank, "2026-10", 500.0)
        self.compra = self.parcelada(categoria_id=self.cat["Lazer"])
        supercontas.detalhar_compra(self.nubank, "Livro", 30.0, "unica", "2026-10", categoria_id=self.cat["Estudos"])
        supercontas.detalhar_compra(self.nubank, "Assinatura", 20.0, "mensal", "2026-10", termino="2026-12",
                                    categoria_id=self.cat["Assinaturas"])
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-10", "2026-09-10")
        self.outras = self.consultar("SELECT * FROM contas WHERE nome IN ('Livro', 'Assinatura') ORDER BY id")

    def gastos(self, competencia):
        inicio = f"{competencia}-01"
        fim = f"{competencia}-{'30' if competencia[5:] in ('09', '11') else '31'}"
        return {g["nome"]: g["total"] for g in db.gastos_por_categoria(self.usuario, inicio, fim)}

    def test_grafico_com_descontar(self):
        self.assertEqual(self.gastos("2026-10")["Lazer"], 100.0)
        supercontas.excluir_parcelada(self.compra, "descontar")
        gastos = self.gastos("2026-10")
        self.assertNotIn("Lazer", gastos)
        self.assertEqual(round(sum(gastos.values()), 2), 400.0)  # o total do mês caiu com a fatura
        self.assertEqual((gastos["Estudos"], gastos["Assinaturas"]), (30.0, 20.0))
        self.assertNotIn("Lazer", self.gastos("2026-11"))

    def test_grafico_com_manter(self):
        antes = self.gastos("2026-10")
        supercontas.excluir_parcelada(self.compra, "manter")
        gastos = self.gastos("2026-10")
        self.assertNotIn("Lazer", gastos)
        self.assertEqual(round(sum(gastos.values()), 2), 500.0)  # o total fica; o valor vai para a superconta
        self.assertEqual(round(gastos["Cartão de crédito"] - antes["Cartão de crédito"], 2), 100.0)

    def test_totais_de_inicio_e_atraso(self):
        import main  # noqa: E402  (resumo_do_mes: os mesmos totais dos cartões de Início)
        supercontas.excluir_parcelada(self.compra, "descontar")
        contas = db.listar_contas(self.usuario, "2026-10")
        fatura = [c for c in contas if c["id"] == self.conta_da_fatura("2026-10")][0]
        self.assertEqual((fatura["valor"], fatura["status"]), (400.0, "pago"))
        total, pago, pendente = main.resumo_do_mes(contas)
        self.assertEqual((round(total, 2), round(pago, 2), round(pendente, 2)), (400.0, 400.0, 0.0))
        self.definir_hoje(date(2026, 11, 30))  # depois do vencimento: a fatura paga não entra em atraso
        self.assertNotIn(fatura["id"], [c["id"] for c in db.listar_contas_atrasadas(self.usuario)])

    def test_compras_unicas_e_recorrentes_nao_mudam(self):
        supercontas.excluir_parcelada(self.compra, "descontar")
        self.assertEqual(self.consultar("SELECT * FROM contas WHERE nome IN ('Livro', 'Assinatura') ORDER BY id"),
                         self.outras)


# ======================================================= caso de 10/12/2026 (valores fictícios)
class TestCasoDaPrimeiraFaturaErrada(Base):
    """A ocorrência que originou a 6.15, com valores FICTÍCIOS (os reais não entram no repositório): o cartão
    vence dia 10; dezembro informada em R$ 1.200,00 e paga por inteiro em 05/12 (já incluía a parcela 1); a
    compra de R$ 600,00 em 6 × R$ 100,00 foi lançada por "Adicionar compra" com a primeira fatura em
    novembro -- recuou a inicial para novembro, criou novembro (atrasada) e reabriu dezembro."""

    HOJE = date(2026, 12, 10)

    def setUp(self):
        super().setUp()
        sc = supercontas.criar_superconta(self.usuario, "Cartão Exemplo", 1200.0, "2026-12-10")
        self.sc = sc
        # Dezembro: compras detalhadas de R$ 300,00 (sem a compra do erro); janeiro e fevereiro com outras compras.
        supercontas.detalhar_compra(sc, "Assinaturas", 100.0, "mensal", "2026-12", termino="2027-12")
        supercontas.detalhar_compra(sc, "Mercado", 200.0, "unica", "2026-12")
        supercontas.detalhar_compra(sc, "Farmácia", 120.0, "parcelada", "2027-01", parcelas=2)
        supercontas.detalhar_compra(sc, "Livraria", 150.0, "unica", "2027-01")
        conta_dez = supercontas.conta_da_fatura(sc, "2026-12")
        pagamentos.registrar_pagamento_parcial(conta_dez, 120000, "2026-12-05")
        self.registros = self.pagamentos_gravados()
        self.estado_correto = {c: self.total(c) for c in ("2026-12", "2027-01", "2027-02", "2027-03",
                                                           "2027-04", "2027-05")}
        # O erro: primeira fatura em novembro, por "Adicionar compra".
        self.compra = supercontas.adicionar_compra(sc, "Loja Exemplo", 600.0, "parcelada", "2026-11",
                                                   parcelas=6, categoria_id=self.cat["Beleza"],
                                                   data_compra="2026-11-28")

    def total(self, competencia):
        f = supercontas.obter_fatura(self.sc, competencia)
        return f["total"] if f["existe"] else None

    def test_estado_do_erro(self):
        dez = supercontas.obter_fatura(self.sc, "2026-12")
        self.assertEqual((dez["total"], dez["total_pago"], dez["saldo_devedor"], dez["status"], dez["detalhado"]),
                         (1300.0, 1200.0, 100.0, "pendente", 400.0))
        nov = supercontas.obter_fatura(self.sc, "2026-11")
        self.assertEqual((nov["total"], nov["status"], nov["estimativa"]), (100.0, "atrasado", True))
        self.assertEqual([self.total(c) for c in ("2027-01", "2027-02", "2027-03", "2027-04")],
                         [410.0, 260.0, 200.0, 200.0])
        self.assertEqual(supercontas.obter_superconta(self.sc)["competencia_inicial"], "2026-11")
        self.assertIn(supercontas.conta_da_fatura(self.sc, "2026-11"),
                      [c["id"] for c in db.listar_contas_atrasadas(self.usuario)])

    def test_descontar_do_total_corrige_tudo(self):
        previa = supercontas.previa_exclusao_parcelada(self.compra)
        self.assertEqual((previa["nome"], previa["quantidade"], previa["valor_total"]), ("Loja Exemplo", 6, 600.0))
        supercontas.excluir_parcelada(self.compra, "descontar")
        dez = supercontas.obter_fatura(self.sc, "2026-12")
        self.assertEqual((dez["total"], dez["total_pago"], dez["saldo_devedor"], dez["pago_acima_do_total"],
                          dez["status"], dez["data_pagamento"]),
                         (1200.0, 1200.0, 0.0, 0.0, "pago", "2026-12-05"))
        self.assertEqual(self.pagamentos_gravados(), self.registros)
        self.assertFalse(supercontas.obter_fatura(self.sc, "2026-11")["existe"])
        self.assertEqual([self.total(c) for c in ("2027-01", "2027-02", "2027-03", "2027-04")],
                         [310.0, 160.0, 100.0, 100.0])
        self.assertEqual(supercontas.obter_superconta(self.sc)["competencia_inicial"], "2026-12")
        faturas_da_superconta = {supercontas.conta_da_fatura(self.sc, c) for c in supercontas.competencias_com_fatura(self.sc)}
        self.assertFalse(faturas_da_superconta & {c["id"] for c in db.listar_contas_atrasadas(self.usuario)})
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM contas WHERE nome = 'Loja Exemplo'"), [(0,)])
        # Estado igual ao de antes do erro.
        self.assertEqual({c: self.total(c) for c in self.estado_correto}, self.estado_correto)

    def test_previa_do_descontar(self):
        faturas = supercontas.previa_exclusao_parcelada(self.compra)["opcoes"]["descontar"]["faturas"]
        por_mes = {f["competencia"]: f for f in faturas}
        self.assertTrue(por_mes["2026-11"]["removida"])
        dez = por_mes["2026-12"]
        self.assertEqual((dez["antes"]["total"], dez["depois"]["total"], dez["depois"]["pago"],
                          dez["depois"]["saldo"], dez["depois"]["status"], dez["parcelas"]),
                         (1300.0, 1200.0, 1200.0, 0.0, "pago", [(2, 100.0)]))
        self.assertEqual(len(faturas), 6)

    def test_manter_o_total(self):
        supercontas.excluir_parcelada(self.compra, "manter")
        dez = supercontas.obter_fatura(self.sc, "2026-12")
        self.assertEqual((dez["total"], dez["saldo_devedor"], dez["status"]), (1300.0, 100.0, "pendente"))
        self.assertFalse(supercontas.obter_fatura(self.sc, "2026-11")["existe"])

    def test_relancar_pelo_detalhar_depois(self):
        """O caminho completo da correção: excluir (descontar) e lançar de novo por "Detalhar compra"."""
        supercontas.excluir_parcelada(self.compra, "descontar")
        supercontas.detalhar_compra(self.sc, "Loja Exemplo", 600.0, "parcelada", "2026-12", parcelas=6,
                                    categoria_id=self.cat["Beleza"], data_compra="2026-11-28")
        dez = supercontas.obter_fatura(self.sc, "2026-12")
        self.assertEqual((dez["total"], dez["detalhado"], dez["nao_detalhado"], dez["status"]),
                         (1200.0, 400.0, 800.0, "pago"))
        self.assertEqual([self.total(c) for c in ("2027-01", "2027-02", "2027-03", "2027-04", "2027-05")],
                         [410.0, 260.0, 200.0, 200.0, 200.0])
        self.assertEqual(self.pagamentos_gravados(), self.registros)


if __name__ == "__main__":
    unittest.main()
