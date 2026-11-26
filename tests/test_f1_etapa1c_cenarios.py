"""
F1 sobre a Sino 6.13.1 -- Etapa 1C (13/11/2026), Parte B: cenários de uso combinados e situações
extremas (seção 8 do pedido), com as conferências das invariantes do teste aleatório depois de cada
sequência. Hoje fixo: 15/09/2026.
"""

import unittest

from apoio_banco import TesteComBancoTemporario, db
from test_f1_etapa1c_invariantes import Auditoria

import pagamentos
import supercontas


class Base(TesteComBancoTemporario):
    def setUp(self):
        super().setUp()
        supercontas.garantir_tabelas()
        self.auditoria = Auditoria(self, 0)
        self.u = self.auditoria.u
        self.cat = {x["nome"]: x["id"] for x in db.listar_categorias(self.u)}
        self.sc = supercontas.criar_superconta(self.u, "Cartão", 1000.0, "2026-09-20")  # E2: "Cartão de crédito" automática
        self.auditoria.supercontas.append(self.sc)

    def conferir(self, contexto="fim"):
        self.auditoria.conferir(contexto)

    def f(self, comp="2026-09"):
        return supercontas.obter_fatura(self.sc, comp)

    def ultimo_pagamento(self):
        return self.consultar("SELECT id, valor_centavos, data_pagamento FROM pp_pagamentos ORDER BY id DESC LIMIT 1")[0]

    def sem_mudar(self, operacao, erro):
        antes = self.auditoria.foto()
        with self.assertRaises(erro):
            operacao()
        self.assertEqual(self.auditoria.foto(), antes)


class TestSequenciasReais(Base):
    def test_compras_pagamento_parcial_edicao_e_estorno(self):
        mercado = supercontas.detalhar_compra(self.sc, "Mercado", 300.0, "unica", "2026-09")
        supercontas.detalhar_compra(self.sc, "TV", 600.0, "parcelada", "2026-09", parcelas=3)
        self.assertEqual((self.f()["detalhado"], self.f()["nao_detalhado"]), (500.0, 500.0))
        supercontas.registrar_pagamento_da_fatura(self.sc, "2026-09", 40000)
        supercontas.editar_lancamento(mercado, "somente", "Mercado", 350.0)
        f = self.f()
        self.assertEqual((f["total"], f["detalhado"], f["total_pago"], f["saldo_devedor"]), (1000.0, 550.0, 400.0, 600.0))
        pagamentos.estornar_pagamento(*[self.ultimo_pagamento()[0], self.ultimo_pagamento()[1:]])
        f = self.f()
        self.assertEqual((f["total_pago"], f["saldo_devedor"], f["status"]), (0.0, 1000.0, "pendente"))
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM pp_pagamentos")[0][0], 1)  # o estornado fica
        self.conferir()

    def test_detalhar_parcial_parcelada_e_total(self):
        supercontas.detalhar_compra(self.sc, "Farmácia", 200.0, "unica", "2026-09")
        supercontas.adicionar_compra(self.sc, "Sofá", 1200.0, "parcelada", "2026-09", parcelas=4)
        self.assertEqual(self.f()["total"], 1300.0)  # 1000 + 300 da 1ª parcela (Adicionar)
        self.assertEqual(self.f("2026-10")["total"], 300.0)  # estimativa
        self.sem_mudar(lambda: supercontas.definir_total(self.sc, "2026-09", 400.0), supercontas.SupercontaError)
        supercontas.definir_total(self.sc, "2026-09", 1500.0)
        self.assertEqual((self.f()["detalhado"], self.f()["nao_detalhado"]), (500.0, 1000.0))
        self.conferir()

    def test_recorrencia_variavel_varios_meses_e_encerramento(self):
        supercontas.adicionar_compra(self.sc, "Gás", 50.0, "mensal", "2026-10", variavel=True)
        ids = dict(self.consultar("SELECT substr(data_vencimento, 1, 7), id FROM contas WHERE nome = 'Gás'"))
        supercontas.editar_lancamento(ids["2026-11"], "somente", "Gás", 55.0)
        supercontas.editar_lancamento(ids["2027-01"], "somente", "Gás", 60.0)
        supercontas.encerrar_lancamento(ids["2026-10"])
        # 5.8 oficial: saem as seguintes não editadas (as pendentes); ficam as que receberam valor.
        restantes = self.consultar("SELECT substr(data_vencimento, 1, 7), valor FROM contas WHERE nome = 'Gás' ORDER BY 1")
        self.assertEqual(restantes, [("2026-10", 50.0), ("2026-11", 55.0), ("2027-01", 60.0)])
        self.assertFalse(self.f("2026-12")["existe"])  # a estimativa só com a pendente saiu junto
        self.conferir()

    def test_edicao_em_diante_que_alcanca_competencia_protegida_e_recusada(self):
        # D5 (8.5; substitui a preservação parcial da F1-11).
        supercontas.adicionar_compra(self.sc, "Academia", 100.0, "mensal", "2026-09", termino="2027-02")
        ids = dict(self.consultar("SELECT substr(data_vencimento, 1, 7), id FROM contas WHERE nome = 'Academia'"))
        supercontas.registrar_pagamento_da_fatura(self.sc, "2026-11", 1000)
        self.sem_mudar(lambda: supercontas.editar_lancamento(ids["2026-10"], "em_diante", "Academia+", 120.0),
                       supercontas.HistoricoProtegidoError)
        supercontas.editar_lancamento(ids["2026-10"], "somente", "Academia+", 120.0)   # só outubro: permitido
        supercontas.editar_lancamento(ids["2026-12"], "em_diante", "Academia+", 120.0)  # depois da protegida
        linhas = dict(self.consultar("SELECT substr(data_vencimento, 1, 7), nome || ' ' || valor FROM contas "
                                     "WHERE serie_id = (SELECT serie_id FROM contas WHERE id = ?)", (ids["2026-10"],)))
        self.assertEqual(linhas["2026-09"], "Academia 100.0")
        self.assertEqual(linhas["2026-10"], "Academia+ 120.0")
        self.assertEqual(linhas["2026-11"], "Academia 100.0")  # fatura com pagamento: intacta
        self.assertEqual(linhas["2026-12"], "Academia+ 120.0")
        self.conferir()

    def test_exclusoes_com_pagamentos(self):
        supercontas.registrar_pagamento_da_fatura(self.sc, "2026-09", 10000)
        self.sem_mudar(lambda: supercontas.excluir_superconta(self.sc, "2026-09", "somente"),
                       supercontas.HistoricoProtegidoError)  # D5
        self.sem_mudar(lambda: supercontas.excluir_superconta(self.sc, "2026-09", "em_diante"),
                       supercontas.HistoricoProtegidoError)  # D5
        self.sem_mudar(lambda: supercontas.remover_total(self.sc, "2026-09"), supercontas.FaturaComPagamentosError)
        self.sem_mudar(lambda: supercontas.definir_total(self.sc, "2026-09", 50.0), db.ValorMenorQuePagoError)
        self.conferir()

    def test_parcela_individual_nao_se_exclui(self):
        tv = supercontas.adicionar_compra(self.sc, "TV", 300.0, "parcelada", "2026-09", parcelas=3)
        self.sem_mudar(lambda: supercontas.excluir_lancamento(tv, "somente"), supercontas.SupercontaError)

    def test_alternar_faturas_nao_grava(self):
        supercontas.adicionar_compra(self.sc, "Streaming", 30.0, "mensal", "2026-09")
        antes = self.auditoria.foto()
        for comp in ("2020-01", "2026-08", "2026-09", "2026-12", "2027-08", "2031-12", "2026-09"):
            supercontas.obter_fatura(self.sc, comp)
            supercontas.compras_futuras(self.sc, comp)
        self.assertEqual(self.auditoria.foto(), antes)

    def test_repeticoes_sem_duplicidade(self):
        self.assertTrue(supercontas.marcar_fatura_como_paga(self.sc, "2026-09"))
        self.assertFalse(supercontas.marcar_fatura_como_paga(self.sc, "2026-09"))
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM pp_pagamentos")[0][0], 1)
        pid, v, d = self.ultimo_pagamento()
        pagamentos.estornar_pagamento(pid, (v, d))
        self.sem_mudar(lambda: pagamentos.estornar_pagamento(pid, (v, d)), pagamentos.PagamentoError)
        supercontas.gerar_e_sincronizar(self.u, "2027-12")
        foto = self.auditoria.foto()
        supercontas.gerar_e_sincronizar(self.u, "2027-12")
        self.assertEqual(self.auditoria.foto(), foto)
        self.conferir()

    def test_mudanca_de_ano_e_anual(self):
        supercontas.adicionar_compra(self.sc, "Seguro", 1200.0, "anual", "2026-12", termino="2028-12")
        supercontas.adicionar_compra(self.sc, "Revista", 20.0, "mensal", "2026-11", termino="2027-02")
        self.assertEqual(sorted(c for (c,) in self.consultar(
            "SELECT substr(data_vencimento, 1, 7) FROM contas WHERE nome = 'Seguro'")), ["2026-12", "2027-12", "2028-12"])
        self.assertEqual(sorted(c for (c,) in self.consultar(
            "SELECT substr(data_vencimento, 1, 7) FROM contas WHERE nome = 'Revista'")),
            ["2026-11", "2026-12", "2027-01", "2027-02"])
        self.assertEqual(self.f("2027-12")["total"], 1200.0)
        self.conferir()


class TestDatasEParcelas(Base):
    def test_dia_31_fevereiro_e_bissexto(self):
        sc = supercontas.criar_superconta(self.u, "C31", 100.0, "2026-08-31")
        supercontas.adicionar_compra(sc, "TV", 100.0, "parcelada", "2027-11", parcelas=5)
        vencimentos = dict(self.consultar(
            "SELECT competencia, c.data_vencimento FROM f1_faturas ff JOIN contas c ON c.id = ff.conta_id "
            "WHERE ff.superconta_id = ?", (sc,)))
        self.assertEqual(vencimentos["2028-02"], "2028-02-29")
        self.assertEqual(vencimentos["2027-11"], "2027-11-30")
        self.assertEqual(vencimentos["2027-12"], "2027-12-31")
        self.assertEqual(supercontas.data_da_fatura(31, "2027-02"), "2027-02-28")
        self.assertEqual(supercontas.data_da_fatura(30, "2026-02"), "2026-02-28")
        supercontas.adicionar_compra(sc, "Anuidade", 10.0, "anual", "2028-02", termino="2032-02")
        self.assertEqual([c for (c,) in self.consultar(
            "SELECT substr(data_vencimento, 1, 7) FROM contas WHERE nome = 'Anuidade' ORDER BY 1")],
            ["2028-02", "2029-02", "2030-02", "2031-02", "2032-02"])

    def test_centavos_na_primeira_e_soma_exata(self):
        for total, n in ((100.0, 3), (0.36, 36), (999999.99, 36), (10.01, 2), (1234.57, 7)):
            with self.subTest(total=total, n=n):
                cid = supercontas.adicionar_compra(self.sc, f"P{n}", total, "parcelada", "2026-10", parcelas=n)
                serie = self.consultar("SELECT serie_id FROM contas WHERE id = ?", (cid,))[0][0]
                valores = [round(v * 100) for (v,) in self.consultar(
                    "SELECT valor FROM contas WHERE serie_id = ? ORDER BY posicao", (serie,))]
                self.assertEqual(len(valores), n)
                self.assertEqual(sum(valores), round(total * 100))
                self.assertTrue(all(v == valores[1] for v in valores[1:]))
                self.assertGreaterEqual(valores[0], valores[1])
                self.assertLess(valores[0] - valores[1], n)

    def test_cancelamento_com_protegida_recusado_e_numeracao_original(self):
        # D5 (8.3; substitui a preservação parcial da F1-15).
        tv = supercontas.adicionar_compra(self.sc, "TV", 500.0, "parcelada", "2026-10", parcelas=5)
        supercontas.registrar_pagamento_da_fatura(self.sc, "2026-11", 1000)
        self.assertEqual(supercontas.consequencias_cancelamento(tv)["protegidas"], ["2026-11"])
        self.sem_mudar(lambda: supercontas.cancelar_parcelada(tv), supercontas.HistoricoProtegidoError)
        dezembro = self.f("2026-12")["lancamentos"][0]["id"]
        supercontas.cancelar_parcelada(dezembro)  # a partir da parcela permitida (3 de 5)
        restantes = [l for comp in ("2026-10", "2026-11", "2026-12") for l in self.f(comp)["lancamentos"]]
        self.assertEqual([(l["valor"], l["parcela"]) for l in restantes], [(100.0, (1, 5)), (100.0, (2, 5))])
        self.conferir()


class TestValidacoesDaCamadaDeDados(Base):
    def test_valores_invalidos_recusados_sem_gravar(self):
        for valor in (-5, 0, float("nan"), float("inf"), 0.001, 12.345, "10", None, True):
            with self.subTest(valor=valor):
                self.sem_mudar(lambda v=valor: supercontas.adicionar_compra(self.sc, "X", v, "unica", "2026-10"),
                               ValueError)

    def test_dois_decimais_e_extremos_razoaveis(self):
        for valor in (0.01, 99999999.99, 12.3):
            supercontas.adicionar_compra(self.sc, f"V{valor}", valor, "unica", "2026-10")
        self.assertEqual(self.f("2026-10")["total"], round(0.01 + 99999999.99 + 12.3, 2))
        self.conferir()

    def test_nome_em_branco_recusado(self):
        cid = supercontas.adicionar_compra(self.sc, "Pão", 5.0, "unica", "2026-10")
        for nome in ("", "   "):
            with self.subTest(nome=nome):
                self.sem_mudar(lambda n=nome: supercontas.adicionar_compra(self.sc, n, 5.0, "unica", "2026-10"),
                               ValueError)
                self.sem_mudar(lambda n=nome: supercontas.editar_lancamento(cid, "somente", n, 5.0), ValueError)
                self.sem_mudar(lambda n=nome: supercontas.criar_superconta(self.u, n, 5.0, "2026-10-05"), ValueError)
                self.sem_mudar(lambda n=nome: supercontas.editar_superconta(self.sc, "2026-09", n), ValueError)

    def test_datas_e_competencias_invalidas(self):
        for operacao in (
                lambda: supercontas.adicionar_compra(self.sc, "X", 1.0, "unica", "2026-13"),
                lambda: supercontas.adicionar_compra(self.sc, "X", 1.0, "unica", "26-10"),
                lambda: supercontas.adicionar_compra(self.sc, "X", 1.0, "unica", "2026-10", data_compra="2026-02-30"),
                lambda: supercontas.adicionar_compra(self.sc, "X", 1.0, "mensal", "2026-10", termino="2026-09"),
                lambda: supercontas.adicionar_compra(self.sc, "X", 1.0, "parcelada", "2026-10", parcelas=1),
                lambda: supercontas.adicionar_compra(self.sc, "X", 1.0, "parcelada", "2026-10", parcelas=37),
                lambda: supercontas.adicionar_compra(self.sc, "X", 1.0, "unica", "2026-10", variavel=True),
                lambda: supercontas.editar_superconta(self.sc, "2026-09", "Cartão", data_vencimento="2026-10-05"),
                lambda: supercontas.registrar_pagamento_da_fatura(self.sc, "2026-09", 100, "2026-12-01"),
                lambda: supercontas.registrar_pagamento_da_fatura(self.sc, "2026-09", 100, descricao="x" * 31)):
            self.sem_mudar(operacao, ValueError)


if __name__ == "__main__":
    unittest.main()
