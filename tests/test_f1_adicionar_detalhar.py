"""
F1 EXPERIMENTAL (refinamento do fluxo de compras, 03/11/2026) — Adicionar e
Detalhar compra na camada de dados.

  adicionar  despesa nova: o total de cada fatura com total informado sobe pelo
             valor que a compra põe nela; o não detalhado fica;
  detalhar   despesa que já está no total: consome o não detalhado; o total
             NUNCA sobe (D4, 13/11/2026: sem a confirmação "Acrescentar R$ X" que
             existia até a Etapa 1C) -- se não couber, nada é gravado.

Fatura de referência (exemplo da autora): setembro/2026, total R$ 900,00,
detalhado R$ 400,00, não detalhado R$ 500,00. Hoje fixo: 15/09/2026.
"""

from apoio_banco import db

import pagamentos
import supercontas
from test_f1_supercontas import TesteSupercontas


class TesteModos(TesteSupercontas):
    def setUp(self):
        super().setUp()
        supercontas.definir_total(self.nubank, "2026-09", 900.0)
        self.lancar("Mercado", 400.0)
        self.assertEqual(self.valores(), (900.0, 400.0, 500.0))

    def adicionar(self, nome, valor, tipo="unica", primeira="2026-09", **extra):
        return self.lancar(nome, valor, tipo, primeira, modo="adicionar", **extra)

    def detalhar(self, nome, valor, tipo="unica", primeira="2026-09", categoria=None, **extra):
        """O Detalhar compra de verdade (recusa sem gravar quando não cabe; D4)."""
        return supercontas.detalhar_compra(self.nubank, nome, valor, tipo, primeira,
                                           categoria_id=self.cat[categoria] if categoria else None, **extra)

    def excedente_gerado(self, nome, valor, **extra):
        """PREPARAÇÃO: compras acima do total, o estado que só a geração automática produz (D4, 7.2)."""
        return self.lancar(nome, valor, modo="detalhar", **extra)

    def plano(self, valor, tipo="unica", primeira="2026-09", modo="detalhar", **extra):
        return supercontas.planejar_compra(self.nubank, valor, tipo, primeira, modo=modo, **extra)

    def foto(self):
        """Tudo o que uma operação recusada não pode ter mudado."""
        return (self.consultar("SELECT id, nome, valor, status, data_vencimento, serie_id FROM contas ORDER BY id"),
                self.consultar("SELECT * FROM f1_faturas ORDER BY conta_id"),
                self.consultar("SELECT * FROM f1_lancamentos ORDER BY conta_id"),
                self.consultar("SELECT * FROM f1_lancamentos_series ORDER BY serie_id"),
                self.consultar("SELECT id FROM series_recorrencia ORDER BY id"),
                self.consultar("SELECT * FROM pp_pagamentos ORDER BY id"))


class TestAdicionarCompra(TesteModos):
    def test_unica_soma_ao_total_e_preserva_o_nao_detalhado(self):  # testes 1 e 12
        self.adicionar("Presente", 200.0)
        self.assertEqual(self.valores(), (1100.0, 600.0, 500.0))
        self.assertFalse(self.fatura()["pendente_conciliacao"])

    def test_adicionar_maior_que_o_nao_detalhado_nao_cria_excedente(self):
        self.adicionar("Geladeira", 2000.0)
        self.assertEqual(self.valores(), (2900.0, 2400.0, 500.0))
        self.assertFalse(self.fatura()["pendente_conciliacao"])

    def test_parcelada_soma_cada_parcela_na_sua_fatura(self):  # teste 9
        supercontas.definir_total(self.nubank, "2026-10", 300.0)
        supercontas.definir_total(self.nubank, "2026-11", 300.0)
        self.adicionar("Fone", 100.0, "parcelada", parcelas=3)  # 33,34 + 33,33 + 33,33
        self.assertEqual(self.valores("2026-09"), (933.34, 433.34, 500.0))
        self.assertEqual(self.valores("2026-10"), (333.33, 33.33, 300.0))
        self.assertEqual(self.valores("2026-11"), (333.33, 33.33, 300.0))

    def test_parcelada_nao_poe_o_total_na_primeira_fatura(self):
        self.adicionar("TV", 600.0, "parcelada", parcelas=3)
        self.assertEqual(self.valores("2026-09"), (1100.0, 600.0, 500.0))
        # Outubro e novembro não tinham fatura: nascem como estimativa da parcela.
        for competencia in ("2026-10", "2026-11"):
            f = self.fatura(competencia)
            self.assertTrue(f["estimativa"])
            self.assertEqual(f["total"], 200.0)

    def test_recorrencias_mensal_e_anual(self):  # teste 11
        supercontas.definir_total(self.nubank, "2026-10", 300.0)
        self.adicionar("Academia", 90.0, "mensal", termino="2026-11")
        self.adicionar("Domínio", 60.0, "anual")
        self.assertEqual(self.valores("2026-09"), (1050.0, 550.0, 500.0))
        self.assertEqual(self.valores("2026-10"), (390.0, 90.0, 300.0))
        self.assertEqual(self.fatura("2026-11")["total"], 90.0)  # estimativa
        self.assertEqual(self.fatura("2027-09")["total"], 60.0)  # próxima anual, só no horizonte

    def test_recorrencia_sem_termino_nao_vai_alem_do_horizonte(self):
        self.adicionar("Internet", 100.0, "mensal")
        ultimas = self.competencias()
        self.assertEqual((ultimas[0], ultimas[-1], len(ultimas)), ("2026-09", "2027-09", 13))

    def test_fatura_pendente_de_conciliacao_continua_com_o_mesmo_excedente(self):
        self.excedente_gerado("Feira", 600.0)  # 1000 > 900: pendente (decisão 9; D4, 7.2)
        self.assertEqual(self.fatura()["excedente"], 100.0)
        self.adicionar("Presente", 50.0)
        f = self.fatura()
        self.assertEqual((f["total"], f["excedente"], f["pendente_conciliacao"]), (950.0, 100.0, True))


class TestDetalharCompra(TesteModos):
    def test_unica_menor_que_o_disponivel(self):  # testes 2, 4 e 13
        self.detalhar("Farmácia", 200.0)
        self.assertEqual(self.valores(), (900.0, 600.0, 300.0))

    def test_exatamente_o_disponivel(self):  # teste 3
        self.detalhar("Farmácia", 500.0)
        self.assertEqual(self.valores(), (900.0, 900.0, 0.0))
        self.assertFalse(self.fatura()["pendente_conciliacao"])

    def test_acima_do_disponivel_sem_confirmar_nao_grava(self):  # testes 5, 7 e 15
        self.lancar("Mercado 2", 300.0)  # 900 / 700 / 200 (exemplo do pedido)
        plano = self.plano(350.0)
        self.assertEqual((plano["diferenca"], plano["acrescimo"]), (150.0, 150.0))
        f = plano["faturas"][0]
        self.assertEqual((f["livre"], f["usa"], f["diferenca"], f["total_antes"], f["total_depois"]),
                         (200.0, 200.0, 150.0, 900.0, 1050.0))
        antes = self.foto()
        with self.assertRaises(supercontas.DetalhamentoAcimaDoDisponivelError) as erro:
            self.detalhar("Farmácia", 350.0)
        self.assertEqual(erro.exception.faturas, [{"competencia": "2026-09", "valor": 350.0, "livre": 200.0}])
        self.assertEqual(self.foto(), antes)

    def test_nao_existe_confirmacao_que_acrescente_o_total(self):  # D4 (substitui o antigo teste 6)
        import inspect
        for funcao in (supercontas.criar_lancamento, supercontas.detalhar_compra, supercontas.editar_lancamento):
            parametros = inspect.signature(funcao).parameters
            self.assertNotIn("acrescentar_diferenca", parametros)
            self.assertNotIn("diferenca_esperada", parametros)
        self.assertFalse(hasattr(supercontas, "acrescentar_excedente"))

    def test_detalhar_numa_fatura_com_excedente_gerado_e_recusado(self):
        self.excedente_gerado("Feira", 600.0)  # 1000 > 900 (só por geração: D4, 7.2)
        self.assertEqual(self.plano(80.0)["diferenca"], 80.0)  # não há não detalhado livre
        antes = self.foto()
        with self.assertRaises(supercontas.DetalhamentoAcimaDoDisponivelError):
            self.detalhar("Pão", 80.0)
        self.assertEqual(self.foto(), antes)
        f = self.fatura()
        self.assertEqual((f["total"], f["excedente"], f["pendente_conciliacao"]), (900.0, 100.0, True))

    def test_deixou_de_caber_entre_o_plano_e_a_gravacao(self):
        self.assertEqual(self.plano(300.0)["diferenca"], 0.0)
        self.lancar("Outra tela", 400.0)  # alguém detalhou no meio: sobram 100
        antes = self.foto()
        with self.assertRaises(supercontas.DetalhamentoAcimaDoDisponivelError):
            self.detalhar("Farmácia", 300.0)
        self.assertEqual(self.foto(), antes)

    def test_parcelada_consome_o_nao_detalhado_de_cada_fatura(self):  # teste 10
        supercontas.definir_total(self.nubank, "2026-10", 300.0)
        supercontas.definir_total(self.nubank, "2026-11", 100.0)
        plano = self.plano(600.0, "parcelada", parcelas=3)
        self.assertEqual([(f["competencia"], f["usa"], f["diferenca"]) for f in plano["faturas"]],
                         [("2026-09", 200.0, 0.0), ("2026-10", 200.0, 0.0), ("2026-11", 100.0, 100.0)])
        self.assertEqual(plano["diferenca"], 100.0)
        antes = self.foto()
        with self.assertRaises(supercontas.DetalhamentoAcimaDoDisponivelError):
            self.detalhar("TV", 600.0, "parcelada", parcelas=3)
        self.assertEqual(self.foto(), antes)  # nem a série fica solta
        # D4: a regularização é a revisão EXPLÍCITA do total (Editar superconta); depois, cabe.
        supercontas.editar_superconta(self.nubank, "2026-11", "Cartão do Nubank", total=200.0)
        self.detalhar("TV", 600.0, "parcelada", parcelas=3)
        self.assertEqual(self.valores("2026-09"), (900.0, 600.0, 300.0))
        self.assertEqual(self.valores("2026-10"), (300.0, 200.0, 100.0))
        self.assertEqual(self.valores("2026-11"), (200.0, 200.0, 0.0))

    def test_parcelada_em_faturas_ainda_nao_geradas_entra_na_previsao(self):
        plano = self.plano(600.0, "parcelada", parcelas=3)
        self.assertEqual(plano["diferenca"], 0.0)  # sem total informado, nada a confirmar
        self.assertEqual([(f["competencia"], f["existe"], f["estimativa"], f["acrescimo"]) for f in plano["faturas"]],
                         [("2026-09", True, False, 0.0), ("2026-10", False, True, 200.0),
                          ("2026-11", False, True, 200.0)])
        self.detalhar("TV", 600.0, "parcelada", parcelas=3)
        self.assertEqual(self.valores("2026-09"), (900.0, 600.0, 300.0))
        self.assertEqual(self.fatura("2026-10")["total"], 200.0)

    def test_recorrencias(self):  # teste 11
        supercontas.definir_total(self.nubank, "2026-10", 50.0)
        plano = self.plano(100.0, "mensal", termino="2026-10")
        self.assertEqual([(f["competencia"], f["diferenca"]) for f in plano["faturas"]],
                         [("2026-09", 0.0), ("2026-10", 50.0)])
        antes = self.foto()
        with self.assertRaises(supercontas.DetalhamentoAcimaDoDisponivelError):
            self.detalhar("Academia", 100.0, "mensal", termino="2026-10")
        self.assertEqual(self.foto(), antes)
        supercontas.editar_superconta(self.nubank, "2026-10", "Cartão do Nubank", total=100.0)  # D4: explícito
        self.detalhar("Academia", 100.0, "mensal", termino="2026-10")
        self.assertEqual(self.valores("2026-09"), (900.0, 500.0, 400.0))
        self.assertEqual(self.valores("2026-10"), (100.0, 100.0, 0.0))
        plano = self.plano(30.0, "anual")
        self.assertEqual([f["competencia"] for f in plano["faturas"]], ["2026-09", "2027-09"])
        plano = self.plano(30.0, "mensal")  # sem término: só o horizonte inicial, nunca infinito
        self.assertEqual(len(plano["faturas"]), 13)


class TestProtecoes(TesteModos):
    def test_planejar_nao_grava(self):
        supercontas.definir_total(self.nubank, "2026-10", 300.0)
        antes = self.foto()
        for modo in supercontas.MODOS:
            self.plano(600.0, "parcelada", parcelas=3, modo=modo)
            self.plano(50.0, "mensal", modo=modo)
        self.assertEqual(self.foto(), antes)

    def test_modo_e_valores_invalidos(self):
        antes = self.foto()
        for chamada in (lambda: self.lancar("X", 10.0, modo="somar"),
                        lambda: self.plano(10.0, modo="somar"),
                        lambda: self.plano(0.0),
                        lambda: self.plano(0.02, "parcelada", parcelas=3)):
            with self.assertRaises(supercontas.ValorInvalidoError):
                chamada()
        self.assertEqual(self.foto(), antes)

    def test_pagamento_parcial_fica_intacto(self):  # teste 14
        self.pagar_parcial("2026-09", 300.0)
        registros = self.registros_de_pagamento()
        self.adicionar("Presente", 200.0)
        self.detalhar("Farmácia", 100.0)
        f = self.fatura()
        self.assertEqual((f["total"], f["total_pago"], f["saldo_devedor"], f["status"]),
                         (1100.0, 300.0, 800.0, "pendente"))
        self.assertEqual(self.registros_de_pagamento(), registros)

    def test_fatura_quitada(self):
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-09", "2026-09-10")
        registros = self.registros_de_pagamento()
        # Detalhar dentro do total: a fatura continua paga.
        self.detalhar("Farmácia", 100.0)
        self.assertEqual(self.fatura()["status"], "pago")
        # Adicionar: o total sobe e ela volta a Pendente pelo saldo (decisão 4).
        self.assertTrue(self.plano(200.0, modo="adicionar")["faturas"][0]["paga"])
        self.adicionar("Presente", 200.0)
        f = self.fatura()
        self.assertEqual((f["total"], f["total_pago"], f["saldo_devedor"], f["status"]),
                         (1100.0, 900.0, 200.0, "pendente"))
        self.assertEqual(self.registros_de_pagamento(), registros)

    def test_pagamento_estornado(self):
        self.pagar_parcial("2026-09", 300.0)
        p = pagamentos.obter_situacao(self.conta_da_fatura())["ativos"][0]
        pagamentos.estornar_pagamento(p["id"], (p["valor_centavos"], p["data_pagamento"]))
        self.assertEqual(self.plano(200.0, modo="adicionar")["faturas"][0]["pago"], 0.0)
        self.adicionar("Presente", 200.0)
        f = self.fatura()
        self.assertEqual((f["total"], f["total_pago"]), (1100.0, 0.0))
        self.assertEqual(self.registros_de_pagamento(), 1)  # o estornado continua no histórico

    def test_competencia_anterior_e_exclusao_posterior(self):
        supercontas.definir_total(self.nubank, "2026-08", 100.0)
        self.adicionar("Antiga", 40.0, primeira="2026-08")
        self.assertEqual(self.valores("2026-08"), (140.0, 40.0, 100.0))
        # Excluir depois não devolve o acréscimo em silêncio: o total informado
        # fica e a compra volta a ser não detalhado (regra vigente da exclusão).
        compra = self.fatura("2026-08")["lancamentos"][0]["id"]
        supercontas.excluir_lancamento(compra)
        self.assertEqual(self.valores("2026-08"), (140.0, 0.0, 140.0))
        self.assertEqual(self.valores("2026-09"), (900.0, 400.0, 500.0))

    def test_contas_comuns_nao_mudam(self):  # teste 16
        luz = db.criar_conta_unica(self.usuario, "Luz", 120.0, "2026-09-25", categoria_id=self.cat["Moradia"])
        comuns = lambda: self.consultar(  # noqa: E731
            "SELECT * FROM contas WHERE id NOT IN (SELECT conta_id FROM f1_faturas) "
            "AND id NOT IN (SELECT conta_id FROM f1_lancamentos) "
            "AND (serie_id IS NULL OR serie_id NOT IN (SELECT serie_id FROM f1_lancamentos_series))")
        antes = comuns()
        self.assertEqual([c[0] for c in antes], [luz])
        self.adicionar("Presente", 200.0)
        self.detalhar("TV", 600.0, "parcelada", parcelas=3)
        self.adicionar("Internet", 100.0, "mensal")
        self.assertEqual(comuns(), antes)

    def test_grafico_e_totais(self):  # teste 17
        supercontas.editar_superconta(self.nubank, "2026-09", "Cartão do Nubank", self.cat["Cartão de crédito"])
        self.adicionar("Presente", 200.0, categoria="Lazer")
        self.detalhar("Remédio", 100.0, categoria="Saúde")
        gastos = {g["nome"]: g["total"] for g in db.gastos_por_categoria(self.usuario, "2026-09-01", "2026-09-30")}
        # Mercado (sem categoria) e o não detalhado (400) somam na categoria da superconta.
        self.assertEqual(gastos, {"Lazer": 200.0, "Saúde": 100.0, "Cartão de crédito": 800.0})
        self.assertEqual(sum(gastos.values()), self.fatura()["total"])
