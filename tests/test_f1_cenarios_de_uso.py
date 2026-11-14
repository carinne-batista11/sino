"""
F1 EXPERIMENTAL (revisão de usabilidade, 03/11/2026) — sequências completas de uso
na camada de dados, com dados fictícios e realistas. Cada passo confere os valores
de TODAS as faturas (inclusive as futuras) e as invariantes financeiras:

  * o valor da linha da fatura em `contas` é o total em vigor;
  * total nunca abaixo do já pago; saldo = total - pago;
  * fatura com total informado: total = detalhado + não detalhado, a menos que
    esteja pendente de conciliação (excedente > 0);
  * fatura quitada (status pago) só com saldo zero;
  * a soma das parcelas de uma compra parcelada é o valor total dela.

Operações recusadas ou canceladas não podem mudar nada (foto do banco).
Hoje fixo: 15/09/2026. Cartão de referência: fatura de setembro com total
R$ 900,00, R$ 400,00 detalhados e R$ 500,00 não detalhados.
"""

from apoio_banco import db

import pagamentos
import supercontas
from test_f1_supercontas import TesteSupercontas


class Cenario(TesteSupercontas):
    def setUp(self):
        super().setUp()
        supercontas.definir_total(self.nubank, "2026-09", 900.0)
        self.mercado = self.lancar("Mercado", 400.0, categoria="Moradia")
        self.conferir({"2026-09": (900.0, 400.0, 500.0)})

    # ------------------------------------------------------------------
    def adicionar(self, nome, valor, tipo="unica", primeira="2026-09", **extra):
        return self.lancar(nome, valor, tipo, primeira, modo="adicionar", **extra)

    def detalhar(self, nome, valor, tipo="unica", primeira="2026-09", **extra):
        return self.lancar(nome, valor, tipo, primeira, modo="detalhar", **extra)

    def ids(self, nome):
        return [i for (i,) in self.consultar("SELECT id FROM contas WHERE nome = ? ORDER BY data_vencimento", (nome,))]

    def foto(self):
        return (self.consultar("SELECT id, nome, valor, status, data_vencimento, serie_id FROM contas ORDER BY id"),
                self.consultar("SELECT * FROM f1_faturas ORDER BY conta_id"),
                self.consultar("SELECT * FROM f1_lancamentos ORDER BY conta_id"),
                self.consultar("SELECT * FROM f1_lancamentos_series ORDER BY serie_id"),
                self.consultar("SELECT * FROM pp_pagamentos ORDER BY id"))

    def verificar_invariantes(self):
        for competencia in self.competencias():
            f = self.fatura(competencia)
            valor_da_linha = self.consultar("SELECT valor FROM contas WHERE id = ?", (f["conta_id"],))[0][0]
            c = db.centavos_de
            self.assertEqual(c(valor_da_linha), c(f["total"]), competencia)
            self.assertGreaterEqual(c(f["total"]), c(f["total_pago"]), competencia)
            self.assertEqual(c(f["saldo_devedor"]), c(f["total"]) - c(f["total_pago"]), competencia)
            if not f["estimativa"] and not f["pendente_conciliacao"]:
                self.assertEqual(c(f["total"]), c(f["detalhado"]) + c(f["nao_detalhado"]), competencia)
            if f["status"] == "pago":
                self.assertEqual(c(f["saldo_devedor"]), 0, competencia)
        for (serie_id,) in self.consultar("SELECT ls.serie_id FROM f1_lancamentos_series ls JOIN parcelamentos p ON p.serie_id = ls.serie_id"):
            valores = [v for (v,) in self.consultar("SELECT valor FROM contas WHERE serie_id = ?", (serie_id,))]
            total = supercontas.obter_lancamento(self.consultar(
                "SELECT id FROM contas WHERE serie_id = ? LIMIT 1", (serie_id,))[0][0])["valor_total"]
            self.assertEqual(sum(db.centavos_de(v) for v in valores), db.centavos_de(total))

    def conferir(self, esperado):
        """{competência: (total, detalhado, não detalhado) | None (sem fatura)} + invariantes."""
        for competencia, valores in esperado.items():
            if valores is None:
                self.assertFalse(self.fatura(competencia)["existe"], competencia)
            else:
                self.assertEqual(self.valores(competencia), valores, competencia)
        self.verificar_invariantes()


class TestMesTipicoNoCartao(Cenario):
    """Nova compra, compra já incluída, parcelada, assinatura, pagamento parcial,
    alteração e exclusão -- na ordem em que alguém usaria o cartão no mês."""

    def test_sequencia_completa(self):
        self.adicionar("Presente", 200.0)                                        # despesa nova
        self.conferir({"2026-09": (1100.0, 600.0, 500.0)})
        self.detalhar("Farmácia", 150.0)                                         # já estava no total
        self.conferir({"2026-09": (1100.0, 750.0, 350.0)})
        self.adicionar("Fone", 300.0, "parcelada", parcelas=3)                   # 100 por fatura
        self.conferir({"2026-09": (1200.0, 850.0, 350.0), "2026-10": (100.0, 100.0, 0.0),
                       "2026-11": (100.0, 100.0, 0.0), "2026-12": None})
        self.adicionar("Assinaturas", 40.0, "mensal", termino="2026-12")           # assinatura
        self.conferir({"2026-09": (1240.0, 890.0, 350.0), "2026-10": (140.0, 140.0, 0.0),
                       "2026-11": (140.0, 140.0, 0.0), "2026-12": (40.0, 40.0, 0.0), "2027-01": None})
        self.pagar_parcial("2026-09", 300.0)
        self.assertEqual(self.fatura()["saldo_devedor"], 940.0)
        self.verificar_invariantes()
        # Alterar o valor de uma compra única: o total informado fica, o não detalhado absorve.
        supercontas.editar_lancamento(self.ids("Farmácia")[0], "somente", "Farmácia", 100.0)
        self.conferir({"2026-09": (1240.0, 840.0, 400.0)})
        # D5 (8.1): setembro tem pagamento -- a compra única dessa fatura não pode ser excluída.
        with self.assertRaises(supercontas.HistoricoProtegidoError):
            supercontas.excluir_lancamento(self.ids("Presente")[0])
        self.conferir({"2026-09": (1240.0, 840.0, 400.0)})
        self.assertEqual(self.fatura()["total_pago"], 300.0)                     # pagamentos intactos
        # Excluir a assinatura de outubro em diante: as previsões caem; setembro fica.
        supercontas.excluir_lancamento(self.ids("Assinaturas")[1], "em_diante")
        self.conferir({"2026-09": (1240.0, 840.0, 400.0), "2026-10": (100.0, 100.0, 0.0),
                       "2026-11": (100.0, 100.0, 0.0), "2026-12": None})

    def test_planejar_e_o_que_a_gravacao_faz(self):
        """A prévia do formulário (planejar_compra) é exatamente o que a gravação faz, fatura a fatura."""
        supercontas.definir_total(self.nubank, "2026-10", 300.0)
        for modo, nome in (("adicionar", "Sofá"), ("detalhar", "Cadeira")):
            plano = supercontas.planejar_compra(self.nubank, 450.0, "parcelada", "2026-09", parcelas=3, modo=modo)
            self.assertEqual(plano["diferenca"], 0.0)  # D4: cabe (senão Detalhar recusaria)
            supercontas.criar_lancamento(self.nubank, nome, 450.0, "parcelada", "2026-09", parcelas=3, modo=modo)
            for item in plano["faturas"]:
                self.assertEqual(self.fatura(item["competencia"])["total"], item["total_depois"], (modo, item))
            self.verificar_invariantes()


class TestFaturaQuitada(Cenario):
    def test_quitar_adicionar_estornar(self):
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-09", "2026-09-15")
        f = self.fatura()
        self.assertEqual((f["status"], f["total_pago"], f["saldo_devedor"]), ("pago", 900.0, 0.0))
        # Detalhar dentro do não detalhado: a fatura continua quitada.
        self.detalhar("Padaria", 50.0)
        self.assertEqual((self.fatura()["status"], self.valores()), ("pago", (900.0, 450.0, 450.0)))
        # Adicionar uma despesa nova: volta a Pendente pelo saldo; o pagamento fica.
        self.adicionar("Livro", 80.0)
        f = self.fatura()
        self.assertEqual((f["status"], f["total"], f["total_pago"], f["saldo_devedor"]),
                         ("pendente", 980.0, 900.0, 80.0))
        self.verificar_invariantes()
        # Estornar o pagamento: tudo volta a ser saldo, e o registro fica no histórico.
        pid, valor, data = self.consultar("SELECT id, valor_centavos, data_pagamento FROM pp_pagamentos")[0]
        pagamentos.estornar_pagamento(pid, (valor, data))
        f = self.fatura()
        self.assertEqual((f["status"], f["total_pago"], f["saldo_devedor"]), ("pendente", 0.0, 980.0))
        self.assertEqual(self.registros_de_pagamento(), 1)
        self.verificar_invariantes()

    def test_assinatura_em_diante_que_alcanca_fatura_ja_paga_e_recusada(self):
        """D5 (8.5; substitui a F1-11): editar uma recorrência "em diante" que alcançaria a ocorrência de
        uma fatura com registros de pagamento é recusado por inteiro -- nem as livres mudam."""
        supercontas.definir_total(self.nubank, "2026-10", 500.0)
        self.adicionar("Assinaturas", 50.0, "mensal", termino="2026-11")
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-10", "2026-09-15")
        foto = self.foto()
        with self.assertRaises(supercontas.HistoricoProtegidoError) as erro:
            supercontas.editar_lancamento(self.ids("Assinaturas")[0], "em_diante", "Assinaturas", 80.0)
        self.assertIn("novembro de 2026", str(erro.exception))  # orienta: a partir da próxima livre
        self.assertEqual(self.foto(), foto)
        supercontas.editar_lancamento(self.ids("Assinaturas")[2], "em_diante", "Assinaturas", 80.0)
        f = self.fatura("2026-10")
        self.assertEqual((f["status"], f["total"], f["detalhado"], f["total_pago"]), ("pago", 550.0, 50.0, 550.0))
        self.assertEqual([self.consultar("SELECT valor FROM contas WHERE id = ?", (i,))[0][0]
                          for i in self.ids("Assinaturas")], [50.0, 50.0, 80.0])
        self.verificar_invariantes()


class TestParceladaNovoTotal(Cenario):
    """Caso da avaliação: R$ 500,00 em 2 parcelas alterado para R$ 600,00 (D6: todas as livres)."""

    def setUp(self):
        super().setUp()
        supercontas.definir_total(self.nubank, "2026-10", 300.0)
        self.adicionar("Sofá", 500.0, "parcelada", parcelas=2)
        self.p1, self.p2 = self.ids("Sofá")
        self.conferir({"2026-09": (1150.0, 650.0, 500.0), "2026-10": (550.0, 250.0, 300.0)})

    def parcelas(self):
        return [v for (v,) in self.consultar("SELECT valor FROM contas WHERE nome = 'Sofá' ORDER BY posicao")]

    def test_aberta_na_segunda_parcela_redivide_tambem_a_primeira(self):  # D6
        previa = supercontas.previa_das_parcelas(self.p2, 600.0)
        self.assertEqual([(p["situacao"], p["antes"], p["depois"]) for p in previa],
                         [("recalculada", 250.0, 300.0), ("recalculada", 250.0, 300.0)])
        supercontas.editar_lancamento(self.p2, "em_diante", "Sofá", 600.0)
        self.assertEqual(self.parcelas(), [300.0, 300.0])
        # Os totais informados ficam; o não detalhado absorve a diferença (regra de edição vigente).
        self.conferir({"2026-09": (1150.0, 700.0, 450.0), "2026-10": (550.0, 300.0, 250.0)})

    def test_aberta_na_primeira_parcela_redivide(self):
        supercontas.editar_lancamento(self.p1, "em_diante", "Sofá", 600.0)
        self.assertEqual(self.parcelas(), [300.0, 300.0])
        self.conferir({"2026-09": (1150.0, 700.0, 450.0), "2026-10": (550.0, 300.0, 250.0)})

    def test_fatura_com_pagamento_protege_a_parcela(self):
        self.pagar_parcial("2026-09", 100.0)
        previa = supercontas.previa_das_parcelas(self.p1, 600.0)
        self.assertEqual([(p["situacao"], p["depois"]) for p in previa],
                         [("com_pagamentos", 250.0), ("recalculada", 350.0)])
        supercontas.editar_lancamento(self.p1, "em_diante", "Sofá", 600.0)
        self.assertEqual(self.parcelas(), [250.0, 350.0])
        self.verificar_invariantes()

    def test_previa_e_gravacao_coincidem(self):
        for conta_id, total in ((self.p1, 777.77), (self.p2, 900.0), (self.p1, 500.01)):
            previa = supercontas.previa_das_parcelas(conta_id, total)
            supercontas.editar_lancamento(conta_id, "em_diante", "Sofá", total)
            self.assertEqual([p["depois"] for p in previa], self.parcelas())
            self.verificar_invariantes()

    def test_recusas_da_previa_nao_gravam(self):
        foto = self.foto()
        with self.assertRaises(supercontas.ValorInvalidoError):
            supercontas.previa_das_parcelas(self.p2, 0.01)   # D6: R$ 0,01 por parcela livre (2 livres)
        self.pagar_parcial("2026-09", 10.0)
        self.pagar_parcial("2026-10", 10.0)
        with self.assertRaises(supercontas.SemParcelasLivresError):
            supercontas.previa_das_parcelas(self.p1, 700.0)
        self.assertEqual(self.foto()[:4], foto[:4])


class TestCancelamentosNaoGravam(Cenario):
    def test_recusas_e_simulacoes_nao_mudam_nada(self):
        self.adicionar("Fone", 300.0, "parcelada", primeira="2026-10", parcelas=3)
        self.pagar_parcial("2026-10", 100.0)
        foto = self.foto()
        # Detalhar acima do disponível (D4: sem confirmação que aumente o total).
        with self.assertRaises(supercontas.DetalhamentoAcimaDoDisponivelError):
            supercontas.detalhar_compra(self.nubank, "Sofá", 800.0, "unica", "2026-09")
        # F1-14: parcela não se exclui sozinha. D5 (8.3): o cancelamento a partir de outubro (fatura
        # com pagamento) é recusado por inteiro -- nem na simulação nada é gravado.
        fone_outubro = self.ids("Fone")[0]
        with self.assertRaises(supercontas.ParcelaNaoExcluivelError):
            supercontas.excluir_lancamento(fone_outubro, "somente")
        self.assertEqual(supercontas.consequencias_cancelamento(fone_outubro),
                         {"canceladas": ["2026-10", "2026-11", "2026-12"], "protegidas": ["2026-10"], "valor": 300.0})
        with self.assertRaises(supercontas.HistoricoProtegidoError):
            supercontas.simular(self.nubank, lambda: supercontas.cancelar_parcelada(fone_outubro))
        efeitos = supercontas.simular(self.nubank, lambda: supercontas.cancelar_parcelada(self.ids("Fone")[1]))
        self.assertEqual([e["competencia"] for e in efeitos], ["2026-11", "2026-12"])
        # Simulações (diálogos de exclusão e de escopo) não gravam.
        supercontas.simular(self.nubank, lambda: supercontas.excluir_lancamento(self.mercado))
        supercontas.simular(self.nubank, lambda: supercontas.editar_lancamento(self.mercado, "somente", "M", 1.0))
        self.assertEqual(self.foto(), foto)
        self.verificar_invariantes()


class TestNavegacaoEntreMeses(Cenario):
    def test_assinatura_sem_termino_aparece_ao_navegar_e_nao_vai_ao_infinito(self):
        self.adicionar("Internet", 100.0, "mensal")
        self.assertEqual(self.competencias()[-1], "2027-09")                    # horizonte de 12 meses
        supercontas.gerar_e_sincronizar(self.usuario, "2028-03")                 # navegar até março/2028
        competencias = self.competencias()
        self.assertEqual((competencias[-1], len(competencias)), ("2028-03", 19))
        for competencia in competencias[1:]:
            self.assertEqual(self.valores(competencia), (100.0, 100.0, 0.0))     # previsões
        self.verificar_invariantes()
        # Fatura sem compra e sem total não existe: só as da assinatura.
        self.assertFalse(self.fatura("2028-04")["existe"])

    def test_meses_anteriores_nao_mudam_com_edicoes_futuras(self):
        self.adicionar("Academia", 90.0, "mensal", termino="2026-12")
        setembro = self.valores("2026-09")
        supercontas.editar_lancamento(self.ids("Academia")[1], "em_diante", "Academia", 120.0)
        self.assertEqual(self.valores("2026-09"), setembro)
        self.conferir({"2026-10": (120.0, 120.0, 0.0), "2026-12": (120.0, 120.0, 0.0)})
