"""
test_f1_avista_e4_dados.py — F1 À Vista, E4 (26/11/2026): Superconta À Vista, camada de dados.

  * criação (nome, competência inicial, descrição), categoria "Compras à vista" automática (D03), sem fatura
    até a primeira compra (mês "Sem compras", E3);
  * compras: nome, valor, data dentro da competência e nunca futura (D06), forma de pagamento obrigatória
    (D05), categoria própria opcional (herança da M02), descrição; total = soma das compras; fatura e compras
    pagas sem nenhum registro de pagamento (P09); edição e exclusão definitiva (D07);
  * recusas de tudo o que é da modalidade em crédito (pagamentos, desfazer, total informado, vencimento, não
    detalhado, parceladas e recorrentes), na camada de dados;
  * indicadores, gráficos e totais sem duplicação, junto com contas comuns e supercontas em crédito;
  * exclusão da agrupadora (D01/D10), período (E3), exclusão do usuário e validação do banco.
"""

import hashlib
import unittest

from apoio_banco import db
from test_f1_supercontas import TesteSupercontas

import pagamentos
import supercontas


class BaseE4(TesteSupercontas):
    """Hoje: 15/09/2026. Nubank (crédito, do TesteSupercontas) + "Dia a dia" (à vista desde 2026-09)."""

    def setUp(self):
        super().setUp()
        self.avista = supercontas.criar_superconta_avista(self.usuario, "Dia a dia", "2026-09", descricao="Débito")
        self.cat = {c["nome"]: c["id"] for c in db.listar_categorias(self.usuario)}

    def compra(self, nome="Padaria", valor=12.5, data="2026-09-10", forma="debito", competencia="2026-09", **extra):
        return supercontas.adicionar_compra_avista(self.avista, competencia, nome, valor, data, forma, **extra)

    def fatura(self, competencia="2026-09", superconta_id=None):
        return supercontas.obter_fatura(superconta_id or self.avista, competencia)

    def sha(self):
        with open(db.NOME_DO_BANCO, "rb") as arquivo:
            return hashlib.sha256(arquivo.read()).hexdigest()

    def tudo(self):
        return {t: self.consultar(f"SELECT * FROM {t} ORDER BY 1") for t in (
            "contas", "f1_faturas", "f1_lancamentos", "f1_supercontas", "f1_competencias_excluidas",
            "pp_pagamentos", "categorias")}


class TestCriacao(BaseE4):
    def test_superconta_a_vista_sem_fatura_com_a_categoria_padrao(self):
        sc = supercontas.obter_superconta(self.avista)
        self.assertEqual((sc["modalidade"], sc["competencia_inicial"], sc["competencia_final"], sc["dia_vencimento"],
                          sc["descricao"]), ("avista", "2026-09", None, 31, "Débito"))
        categoria = self.consultar("SELECT nome, icone, chave FROM categorias WHERE id = ?", (sc["categoria_id"],))
        self.assertEqual(categoria, [("Compras à vista", "\U0001F4B5", "compras_avista")])
        self.assertEqual(supercontas.competencias_com_fatura(self.avista), [])
        self.assertIn(self.avista, [l["superconta_id"] for l in supercontas.linhas_sem_fatura(self.usuario, "2026-09")])
        f = self.fatura()
        self.assertEqual((f["modalidade"], f["status"], f["total"]), ("avista", "sem_compras", 0.0))
        self.assertEqual(db.resumo_do_periodo(self.usuario, "2026-10-01", "2026-10-31"), (0, 0))

    def test_reaproveita_a_compras_a_vista_e_nao_duplica(self):
        outra = supercontas.criar_superconta_avista(self.usuario, "Feira", "2026-10")
        self.assertEqual(supercontas.obter_superconta(outra)["categoria_id"],
                         supercontas.obter_superconta(self.avista)["categoria_id"])
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM categorias WHERE nome = 'Compras à vista'")[0][0], 1)

    def test_validacoes_sem_gravar(self):
        antes = self.tudo()
        for argumentos in (("", "2026-09"), ("Nome", "2026-13"), ("Nome", None), ("x" * 31, "2026-09")):
            with self.subTest(argumentos=argumentos), self.assertRaises(ValueError):
                supercontas.criar_superconta_avista(self.usuario, *argumentos)
        self.assertEqual(self.tudo(), antes)

    def test_modalidade_fixa(self):
        import sqlite3
        with self.assertRaises(sqlite3.IntegrityError):
            self.executar("UPDATE f1_supercontas SET modalidade = 'credito' WHERE id = ?", (self.avista,))


class TestCompras(BaseE4):
    def test_total_e_soma_das_compras_paga_sem_registros_de_pagamento(self):
        self.compra("Padaria", 12.5, "2026-09-10", "debito")
        self.compra("Mercado", 87.5, "2026-09-14", "pix")
        f = self.fatura()
        self.assertEqual((f["existe"], f["status"], f["total"], f["estimativa"], f["nao_detalhado"]),
                         (True, "pago", 100.0, True, 0.0))
        self.assertEqual(f["data_pagamento"], "2026-09-14")  # a compra mais recente
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM pp_pagamentos")[0][0], 0)
        self.assertEqual(self.consultar("SELECT DISTINCT status FROM contas WHERE id IN "
                                        "(SELECT conta_id FROM f1_lancamentos WHERE superconta_id = ?)", (self.avista,)),
                         [("pago",)])
        self.assertEqual(sorted(l["forma_pagamento"] for l in f["lancamentos"]), ["debito", "pix"])
        linha = [c for c in db.listar_contas(self.usuario, "2026-09") if c["nome"] == "Dia a dia"][0]
        self.assertEqual((linha["valor"], linha["status"], linha["superconta"]), (100.0, "pago", True))
        self.assertEqual(linha["data_vencimento"], "2026-09-30")  # dia técnico: último dia do mês

    def test_categoria_propria_e_herdada_e_graficos_sem_duplicar(self):
        self.compra("Padaria", 20.0)
        self.compra("Remédio", 30.0, categoria_id=self.cat["Saúde"])
        db.criar_conta_unica(self.usuario, "Luz", 120.0, "2026-09-25", categoria_id=self.cat["Moradia"])
        f = self.fatura()
        herdada = [l for l in f["lancamentos"] if l["nome"] == "Padaria"][0]
        self.assertEqual((herdada["categoria_id"], herdada["categoria_herdada"]), (None, True))
        grafico = {i["nome"]: i["total"] for i in db.gastos_por_categoria(self.usuario, "2026-09-01", "2026-09-30")}
        self.assertEqual(grafico, {"Compras à vista": 20.0, "Saúde": 30.0, "Moradia": 120.0,
                                   "Cartão de crédito": 800.0})
        total, pago = db.resumo_do_periodo(self.usuario, "2026-09-01", "2026-09-30")
        self.assertEqual(total, 970.0)
        self.assertEqual(round(sum(grafico.values()), 2), total)
        self.assertEqual(round(sum(c["valor"] for c in db.listar_contas(self.usuario, "2026-09")), 2), total)

    def test_indicadores_a_vista_conta_como_paga_e_nunca_atrasa(self):
        self.compra("Padaria", 50.0, "2026-09-01")
        self.definir_hoje(db.date(2026, 11, 1))
        self.assertNotIn("Dia a dia", [c["nome"] for c in db.listar_contas_atrasadas(self.usuario)])
        self.definir_hoje(db.date(2026, 9, 28))
        self.assertNotIn("Dia a dia", [c["nome"] for c in db.listar_contas_proximas(self.usuario)])

    def test_data_da_compra_d06(self):
        antes = self.tudo()
        for data, competencia in (("2026-08-31", "2026-09"), ("2026-09-16", "2026-09"), (None, "2026-09"),
                                  ("2026-10-01", "2026-10")):
            with self.subTest(data=data, competencia=competencia), self.assertRaises(ValueError):
                self.compra(data=data, competencia=competencia)
        self.assertEqual(self.tudo(), antes)
        self.compra(data="2026-09-15")  # hoje: permitido

    def test_forma_de_pagamento_d05(self):
        for forma in (None, "", "credito", "Pix"):
            with self.subTest(forma=forma), self.assertRaises(supercontas.ValorInvalidoError):
                self.compra(forma=forma)
        for forma in ("debito", "pix", "dinheiro"):
            self.compra(nome=forma, forma=forma)
        self.assertEqual(supercontas.FORMA_PAGAMENTO_INICIAL, "debito")
        self.assertEqual(list(supercontas.NOMES_FORMAS_PAGAMENTO.values()), ["Débito", "Pix", "Dinheiro"])

    def test_editar_compra(self):
        conta = self.compra("Padaria", 10.0, "2026-09-10", "debito")
        self.compra("Mercado", 40.0, "2026-09-12")
        supercontas.editar_compra_avista(conta, "Padaria Central", 25.0, "2026-09-14", "dinheiro",
                                         categoria_id=self.cat["Lanches"], descricao="Café")
        l = supercontas.obter_lancamento(conta)
        self.assertEqual((l["nome"], l["valor"], l["data_compra"], l["forma_pagamento"], l["categoria_id"],
                          l["descricao"]), ("Padaria Central", 25.0, "2026-09-14", "dinheiro", self.cat["Lanches"], "Café"))
        f = self.fatura()
        self.assertEqual((f["total"], f["status"], f["data_pagamento"]), (65.0, "pago", "2026-09-14"))
        antes = self.tudo()
        for data in ("2026-10-01", "2026-09-30"):  # outra competência / futura
            with self.subTest(data=data), self.assertRaises(ValueError):
                supercontas.editar_compra_avista(conta, "Padaria", 25.0, data, "pix")
        with self.assertRaises(supercontas.ValorInvalidoError):
            supercontas.editar_compra_avista(conta, "Padaria", 25.0, "2026-09-14", "boleto")
        self.assertEqual(self.tudo(), antes)

    def test_excluir_compra_d07(self):
        uma = self.compra("Padaria", 10.0)
        outra = self.compra("Mercado", 40.0)
        supercontas.excluir_lancamento(uma)
        self.assertEqual(self.fatura()["total"], 40.0)
        supercontas.excluir_lancamento(outra)
        f = self.fatura()
        self.assertEqual((f["existe"], f["status"], f["total"]), (False, "sem_compras", 0.0))
        self.assertIn(self.avista, [l["superconta_id"] for l in supercontas.linhas_sem_fatura(self.usuario, "2026-09")])
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM pp_pagamentos")[0][0], 0)  # sem estorno
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_supercontas WHERE id = ?", (self.avista,))[0][0], 1)

    def test_meses_independentes(self):
        self.compra("Setembro", 10.0, "2026-09-10")
        self.definir_hoje(db.date(2026, 10, 20))
        self.compra("Outubro", 30.0, "2026-10-05", competencia="2026-10")
        self.assertEqual((self.fatura("2026-09")["total"], self.fatura("2026-10")["total"]), (10.0, 30.0))
        self.assertEqual(db.resumo_do_periodo(self.usuario, "2026-10-01", "2026-10-31"), (30.0, 30.0))


class TestRecusas(BaseE4):
    def setUp(self):
        super().setUp()
        self.conta = self.compra("Padaria", 20.0)
        self.fatura_id = supercontas.conta_da_fatura(self.avista, "2026-09")

    def test_tudo_o_que_e_do_credito_e_recusado_sem_gravar(self):
        antes = self.tudo()
        recusas = {
            "pagamento parcial": lambda: supercontas.registrar_pagamento_da_fatura(self.avista, "2026-09", 100),
            "marcar como paga": lambda: supercontas.marcar_fatura_como_paga(self.avista, "2026-09"),
            "total informado": lambda: supercontas.definir_total(self.avista, "2026-09", 100.0),
            "voltar à estimativa": lambda: supercontas.remover_total(self.avista, "2026-09"),
            "não detalhado": lambda: supercontas.definir_nao_detalhado(self.avista, "2026-09", 10.0),
            "compra única de crédito": lambda: supercontas.adicionar_compra(self.avista, "X", 10.0, "unica", "2026-09"),
            "parcelada": lambda: supercontas.adicionar_compra(self.avista, "X", 100.0, "parcelada", "2026-09",
                                                              parcelas=2),
            "recorrente": lambda: supercontas.adicionar_compra(self.avista, "X", 10.0, "mensal", "2026-09"),
            "detalhar": lambda: supercontas.detalhar_compra(self.avista, "X", 10.0, "unica", "2026-09"),
            "despesa não detalhada": lambda: supercontas.criar_lancamento(self.avista, "X", 10.0, "unica", "2026-09",
                                                                          nao_detalhado=True),
            "prévia de crédito": lambda: supercontas.planejar_compra(self.avista, 10.0, "unica", "2026-09"),
            "total em Editar": lambda: supercontas.editar_superconta(self.avista, "2026-09", "Dia a dia", total=50.0),
            "vencimento": lambda: supercontas.editar_superconta(self.avista, "2026-09", "Dia a dia",
                                                                data_vencimento="2026-09-10"),
            "edição de crédito da compra": lambda: supercontas.editar_lancamento(self.conta, "somente", "X", 10.0),
        }
        for nome, acao in recusas.items():
            with self.subTest(acao=nome), self.assertRaises(supercontas.OperacaoNaoDisponivelNaAvistaError):
                acao()
        for conta_id in (self.fatura_id, self.conta):
            with self.subTest(conta=conta_id):
                with self.assertRaises(db.OperacaoDaAvistaError):
                    db.marcar_conta_como_pendente(conta_id)  # "Desfazer pagamento"
                with self.assertRaises(db.OperacaoDaAvistaError):
                    db.editar_data_pagamento(conta_id, "2026-09-01")
        with self.assertRaises(pagamentos.ContaJaPagaError):
            pagamentos.registrar_pagamento_parcial(self.fatura_id, 100, "2026-09-10")
        self.assertFalse(db.marcar_conta_como_paga(self.fatura_id))
        self.assertEqual(self.tudo(), antes)

    def test_compra_a_vista_numa_superconta_em_credito_e_recusada(self):
        with self.assertRaises(supercontas.OperacaoNaoDisponivelNaAvistaError):
            supercontas.adicionar_compra_avista(self.nubank, "2026-09", "X", 10.0, "2026-09-10", "pix")

    def test_editar_nome_e_descricao_continua(self):
        supercontas.editar_superconta(self.avista, "2026-09", "Gastos do dia", descricao="Pix e débito")
        sc = supercontas.obter_superconta(self.avista)
        self.assertEqual((sc["nome"], sc["descricao"]), ("Gastos do dia", "Pix e débito"))
        self.assertIn("Gastos do dia", [c["nome"] for c in db.listar_contas(self.usuario, "2026-09")])


class TestPeriodoEExclusao(BaseE4):
    def test_antes_da_inicial_e_depois_do_encerramento(self):
        self.definir_hoje(db.date(2026, 12, 20))
        with self.assertRaises(supercontas.ForaDoPeriodoError):
            self.compra(data="2026-08-10", competencia="2026-08")  # À Vista: não recua a inicial
        supercontas.excluir_superconta(self.avista, "2026-11", "em_diante")
        with self.assertRaises(supercontas.ForaDoPeriodoError):
            self.compra(data="2026-11-10", competencia="2026-11")
        self.compra(data="2026-10-10", competencia="2026-10")
        self.assertEqual(supercontas.obter_superconta(self.avista)["competencia_final"], "2026-11")

    def test_somente_este_mes_sem_protecao_d5_e_reativacao(self):
        self.compra("Padaria", 20.0)
        supercontas.excluir_superconta(self.avista, "2026-09", "somente")  # sem pagamentos: nunca protegida
        self.assertEqual(supercontas.situacao_da_competencia(self.avista, "2026-09"), "excluida")
        self.assertEqual(self.fatura()["total"], 0.0)
        self.compra("Mercado", 30.0)
        self.assertEqual(supercontas.situacao_da_competencia(self.avista, "2026-09"), "ativa")

    def test_em_diante_desde_a_inicial_exclui_a_agrupadora_e_mantem_a_categoria(self):
        self.compra("Padaria", 20.0)
        categoria = supercontas.obter_superconta(self.avista)["categoria_id"]
        supercontas.excluir_superconta(self.avista, "2026-09", "em_diante")
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_supercontas WHERE id = ?", (self.avista,))[0][0], 0)
        self.assertEqual(self.consultar("SELECT chave FROM categorias WHERE id = ?", (categoria,)), [("compras_avista",)])
        self.assertTrue(db.validar_schema_atual()["ok"])

    def test_excluir_usuario_apaga_a_vista(self):
        self.compra("Padaria", 20.0)
        db.excluir_usuario(db.conferir_senha_para_exclusao(self.usuario, "senha123"))
        for tabela in ("f1_supercontas", "f1_faturas", "f1_lancamentos", "contas", "categorias"):
            self.assertEqual(self.consultar(f"SELECT COUNT(*) FROM {tabela}")[0][0], 0, tabela)

    def test_validacao_e_rotina_das_categorias(self):
        self.compra("Padaria", 20.0, forma="dinheiro")
        self.assertTrue(db.validar_schema_atual()["ok"])
        sha = self.sha()
        self.assertEqual(db.garantir_categorias_padrao(), {"marcadas": 0, "criadas": 0, "supercontas": 0})
        self.assertEqual(self.sha(), sha)


if __name__ == "__main__":
    unittest.main()
