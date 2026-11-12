"""
F1 EXPERIMENTAL — rodada de simplificação de compras e pagamentos (05/11/2026).

Camada de dados:
  * Adicionar compra soma o valor integral ao total; Detalhar compra nunca
    aumenta o total e só grava se a compra couber nas compras não detalhadas
    de TODAS as faturas com total informado que ela alcança (previsões
    continuam recebendo a compra, como antes -- pendência D8-2 intacta);
  * "Adicionar como nova" = Adicionar compra com os mesmos campos;
  * pagamentos (integral e parcial) só na fatura, com descrição opcional de 0
    a 30 caracteres, gravada na mesma transação do pagamento oficial.

Fatura de referência (exemplo da autora): setembro/2026, total R$ 900,00,
detalhado R$ 700,00, compras não detalhadas R$ 200,00. Hoje fixo: 15/09/2026.
"""

import sqlite3
from unittest import mock

from apoio_banco import db

import limites
import pagamentos
import supercontas
from test_f1_supercontas import TesteSupercontas


class TesteSimplificacao(TesteSupercontas):
    def setUp(self):
        super().setUp()
        supercontas.definir_total(self.nubank, "2026-09", 900.0)
        self.lancar("Mercado", 700.0)
        self.assertEqual(self.valores(), (900.0, 700.0, 200.0))

    def adicionar(self, nome, valor, tipo="unica", primeira="2026-09", **extra):
        return supercontas.adicionar_compra(self.nubank, nome, valor, tipo, primeira, **extra)

    def detalhar(self, nome, valor, tipo="unica", primeira="2026-09", **extra):
        return supercontas.detalhar_compra(self.nubank, nome, valor, tipo, primeira, **extra)

    def foto(self):
        """Tudo o que uma operação recusada não pode ter mudado."""
        return (self.consultar("SELECT id, nome, valor, status, data_vencimento, serie_id FROM contas ORDER BY id"),
                self.consultar("SELECT * FROM f1_faturas ORDER BY conta_id"),
                self.consultar("SELECT * FROM f1_lancamentos ORDER BY conta_id"),
                self.consultar("SELECT * FROM f1_lancamentos_series ORDER BY serie_id"),
                self.consultar("SELECT id FROM series_recorrencia ORDER BY id"),
                self.consultar("SELECT * FROM pp_pagamentos ORDER BY id"),
                self.consultar("SELECT * FROM f1_pagamentos_descricao ORDER BY pagamento_id"))

    def invariantes(self, competencia="2026-09"):
        """Total = detalhado + não detalhado; saldo = total - pago; quitada => saldo zero."""
        f = self.fatura(competencia)
        if not f["existe"]:
            return
        situacao = supercontas.situacao_da_fatura(self.nubank, competencia)
        total = db.centavos_de(f["total"])
        self.assertEqual(situacao["valor_centavos"], total)
        self.assertEqual(situacao["saldo_centavos"], total - situacao["pago_centavos"])
        self.assertGreaterEqual(situacao["saldo_centavos"], 0)
        if not f["estimativa"] and not f["pendente_conciliacao"]:
            self.assertEqual(total, db.centavos_de(f["detalhado"]) + db.centavos_de(f["nao_detalhado"]))
        if situacao["status"] == "pago":
            self.assertEqual(situacao["saldo_centavos"], 0)


# ======================================================================
#  Adicionar × Detalhar (itens 1 a 3, 5, 7, 9, 10 e 16)
# ======================================================================
class TestAdicionarEDetalhar(TesteSimplificacao):
    def test_adicionar_aumenta_o_total_e_preserva_o_nao_detalhado(self):  # item 1
        self.adicionar("Presente", 150.0)
        self.assertEqual(self.valores(), (1050.0, 850.0, 200.0))
        self.invariantes()

    def test_detalhar_nao_aumenta_o_total(self):  # itens 2 e 3
        self.detalhar("Farmácia", 120.0)
        self.assertEqual(self.valores(), (900.0, 820.0, 80.0))
        self.detalhar("Padaria", 80.0)  # exatamente o que falta
        self.assertEqual(self.valores(), (900.0, 900.0, 0.0))
        self.assertFalse(self.fatura()["pendente_conciliacao"])
        self.invariantes()

    def test_detalhar_acima_do_disponivel_nao_grava_nada(self):  # itens 5 e 10
        antes = self.foto()
        with self.assertRaises(supercontas.DetalhamentoAcimaDoDisponivelError) as erro:
            self.detalhar("Sofá", 350.0)
        self.assertEqual(self.foto(), antes)
        self.assertEqual(erro.exception.faturas, [{"competencia": "2026-09", "valor": 350.0, "livre": 200.0}])
        self.assertEqual(str(erro.exception),
                         "Esta fatura possui R$ 200,00 em compras não detalhadas, mas a compra informada é de "
                         "R$ 350,00. Corrija o valor ou registre a despesa como uma nova compra.")

    def test_um_centavo_acima_tambem_e_recusado(self):
        with self.assertRaises(supercontas.DetalhamentoAcimaDoDisponivelError):
            self.detalhar("Sofá", 200.01)
        self.assertEqual(self.valores(), (900.0, 700.0, 200.0))

    def test_sem_nao_detalhado_detalhar_e_recusado(self):
        self.detalhar("Resto", 200.0)
        antes = self.foto()
        with self.assertRaises(supercontas.DetalhamentoAcimaDoDisponivelError) as erro:
            self.detalhar("Outra", 0.01)
        self.assertEqual(erro.exception.faturas[0]["livre"], 0.0)
        self.assertEqual(self.foto(), antes)

    def test_fatura_ja_pendente_de_conciliacao_nao_aceita_detalhar(self):
        self.lancar("Antiga", 300.0)  # regra antiga (sem exigir): 1000 > 900, pendente
        self.assertTrue(self.fatura()["pendente_conciliacao"])
        with self.assertRaises(supercontas.DetalhamentoAcimaDoDisponivelError):
            self.detalhar("Nova", 10.0)
        self.assertEqual(self.fatura()["excedente"], 100.0)  # nada mudou

    def test_adicionar_como_nova_usa_o_valor_integral(self):  # item 7 (exemplo da autora)
        with self.assertRaises(supercontas.DetalhamentoAcimaDoDisponivelError):
            self.detalhar("Sofá", 350.0)
        self.adicionar("Sofá", 350.0)  # a conversão: mesmos campos, modo adicionar
        self.assertEqual(self.valores(), (1250.0, 1050.0, 200.0))  # não 1.050 (só a diferença)
        self.invariantes()

    def test_adicionar_como_nova_preserva_os_campos(self):
        campos = dict(categoria_id=self.cat["Moradia"], descricao="Sala nova", data_compra="2026-09-10")
        self.adicionar("Sofá", 350.0, **campos)
        l = next(l for l in self.fatura()["lancamentos"] if l["nome"] == "Sofá")
        self.assertEqual((l["valor"], l["categoria_id"], l["descricao"], l["data_compra"]),
                         (350.0, self.cat["Moradia"], "Sala nova", "2026-09-10"))

    def test_detalhar_nao_aceita_acrescentar_a_diferenca(self):
        with self.assertRaises(supercontas.ValorInvalidoError):
            criar_lancamento_prototipo(self.nubank, "X", 10.0, "unica", "2026-09", modo="detalhar",
                                         acrescentar_diferenca=True, exigir_que_caiba=True)

    def test_recusa_tambem_dentro_da_transacao(self):  # item 10: valores mudaram entre o plano e a gravação
        antes = self.foto()
        with mock.patch.object(supercontas, "_faturas_sem_espaco", return_value=[]):
            with self.assertRaises(supercontas.DetalhamentoAcimaDoDisponivelError):
                self.detalhar("Sofá", 350.0)
            with self.assertRaises(supercontas.DetalhamentoAcimaDoDisponivelError):
                self.detalhar("TV", 900.0, "parcelada", parcelas=3)
        self.assertEqual(self.foto(), antes)  # nem compra, nem série solta, nem total


class TestParceladasERecorrentes(TesteSimplificacao):
    """Outubro: total 300, sem compras (300 livres). Novembro: total 100 (100 livres)."""

    def setUp(self):
        super().setUp()
        supercontas.definir_total(self.nubank, "2026-10", 300.0)
        supercontas.definir_total(self.nubank, "2026-11", 100.0)

    def test_parcelada_que_cabe_em_todas_nao_muda_nenhum_total(self):  # item 9
        self.detalhar("Fone", 300.0, "parcelada", parcelas=3)  # 100 + 100 + 100
        self.assertEqual(self.valores("2026-09"), (900.0, 800.0, 100.0))
        self.assertEqual(self.valores("2026-10"), (300.0, 100.0, 200.0))
        self.assertEqual(self.valores("2026-11"), (300.0 - 200.0, 100.0, 0.0))
        for c in ("2026-09", "2026-10", "2026-11"):
            self.invariantes(c)

    def test_parcelada_que_nao_cabe_numa_fatura_nao_grava_nenhuma(self):  # itens 9 e 10
        antes = self.foto()
        with self.assertRaises(supercontas.DetalhamentoAcimaDoDisponivelError) as erro:
            self.detalhar("TV", 450.0, "parcelada", parcelas=3)  # 150 por fatura; novembro só tem 100
        self.assertEqual(erro.exception.faturas, [{"competencia": "2026-11", "valor": 150.0, "livre": 100.0}])
        self.assertEqual(self.foto(), antes)

    def test_parcelada_acima_em_varias_faturas_lista_cada_uma(self):
        with self.assertRaises(supercontas.DetalhamentoAcimaDoDisponivelError) as erro:
            self.detalhar("TV", 960.0, "parcelada", parcelas=3)  # 320 por fatura
        self.assertEqual([f["competencia"] for f in erro.exception.faturas], ["2026-09", "2026-10", "2026-11"])
        self.assertEqual(str(erro.exception), "A compra não cabe nas compras não detalhadas de 3 faturas. Corrija o "
                                              "valor ou registre a despesa como uma nova compra.")

    def test_parcelada_como_nova_soma_cada_parcela_na_sua_competencia(self):  # itens 7 e 9
        self.adicionar("TV", 450.0, "parcelada", parcelas=3)
        self.assertEqual(self.valores("2026-09"), (1050.0, 850.0, 200.0))
        self.assertEqual(self.valores("2026-10"), (450.0, 150.0, 300.0))
        self.assertEqual(self.valores("2026-11"), (250.0, 150.0, 100.0))
        self.assertEqual(self.fatura("2026-12")["existe"], False)

    def test_recorrente_com_termino_respeita_as_competencias(self):  # item 9
        antes = self.foto()
        with self.assertRaises(supercontas.DetalhamentoAcimaDoDisponivelError) as erro:
            self.detalhar("Academia", 150.0, "mensal", termino="2026-11")
        self.assertEqual([f["competencia"] for f in erro.exception.faturas], ["2026-11"])
        self.assertEqual(self.foto(), antes)
        self.adicionar("Academia", 150.0, "mensal", termino="2026-11")
        self.assertEqual([self.valores(c)[0] for c in ("2026-09", "2026-10", "2026-11")], [1050.0, 450.0, 250.0])

    def test_recorrente_que_cabe(self):
        self.detalhar("Assinaturas", 50.0, "mensal", termino="2026-11")
        self.assertEqual([self.valores(c) for c in ("2026-09", "2026-10", "2026-11")],
                         [(900.0, 750.0, 150.0), (300.0, 50.0, 250.0), (100.0, 50.0, 50.0)])

    def test_previsoes_continuam_recebendo_a_compra(self):  # D8-2 inalterada
        self.detalhar("Curso", 300.0, "parcelada", "2026-11", parcelas=3)  # nov 100 livres; dez e jan sem fatura
        self.assertEqual(self.valores("2026-11"), (100.0, 100.0, 0.0))
        for c in ("2026-12", "2027-01"):
            f = self.fatura(c)
            self.assertEqual((f["estimativa"], f["total"]), (True, 100.0))

    def test_plano_mostra_o_que_falta_em_cada_fatura(self):
        plano = supercontas.planejar_compra(self.nubank, 450.0, "parcelada", "2026-09", parcelas=3)
        self.assertEqual([(f["competencia"], f["valor"], f["livre"], f["diferenca"]) for f in plano["faturas"]],
                         [("2026-09", 150.0, 200.0, 0.0), ("2026-10", 150.0, 300.0, 0.0),
                          ("2026-11", 150.0, 100.0, 50.0)])
        nova = supercontas.planejar_compra(self.nubank, 450.0, "parcelada", "2026-09", parcelas=3, modo="adicionar")
        self.assertEqual([(f["total_antes"], f["total_depois"]) for f in nova["faturas"]],
                         [(900.0, 1050.0), (300.0, 450.0), (100.0, 250.0)])


# ======================================================================
#  Pagamentos só da fatura e descrição opcional (itens 11 a 16)
# ======================================================================
class TestPagamentosDaFatura(TesteSimplificacao):
    def setUp(self):
        super().setUp()
        self.conta = self.conta_da_fatura()
        self.compras = [l["id"] for l in self.fatura()["lancamentos"]]

    def pagamentos_por_conta(self):
        return self.consultar("SELECT conta_id, valor_centavos FROM pp_pagamentos ORDER BY id")

    def test_parcial_pertence_a_fatura(self):  # item 11
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 30000)
        self.assertEqual(self.pagamentos_por_conta(), [(self.conta, 30000)])
        situacao = supercontas.situacao_da_fatura(self.nubank, "2026-09")
        self.assertEqual((situacao["pago_centavos"], situacao["saldo_centavos"], situacao["status"]),
                         (30000, 60000, "pendente"))
        for compra in self.compras:  # nenhuma compra recebe pagamento nem muda de status
            self.assertEqual(self.consultar("SELECT status FROM contas WHERE id = ?", (compra,))[0][0], "pendente")
        self.invariantes()

    def test_integral_pertence_a_fatura(self):  # item 12
        self.assertTrue(supercontas.marcar_fatura_como_paga(self.nubank, "2026-09"))
        self.assertEqual(self.pagamentos_por_conta(), [(self.conta, 90000)])
        situacao = supercontas.situacao_da_fatura(self.nubank, "2026-09")
        self.assertEqual((situacao["status"], situacao["saldo_centavos"]), ("pago", 0))
        self.assertTrue(self.fatura()["quitada"])
        self.invariantes()

    def test_nenhuma_funcao_de_pagamento_pede_compra(self):
        import inspect
        for funcao in (supercontas.registrar_pagamento_da_fatura, supercontas.marcar_fatura_como_paga):
            self.assertEqual([p for p in inspect.signature(funcao).parameters if "compra" in p or "lancamento" in p], [])

    def test_descricao_de_0_a_30_caracteres(self):  # item 13
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 100)
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 100, descricao="   ")
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 100, descricao="A" * 30)
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 100, descricao="👩‍💻" * 30)  # grafemas
        descricoes = [p["descricao"] for p in supercontas.situacao_da_fatura(self.nubank, "2026-09")["pagamentos"]]
        self.assertEqual(descricoes, [None, None, "A" * 30, "👩‍💻" * 30])

    def test_descricao_com_31_e_recusada_sem_gravar(self):  # itens 10 e 13
        antes = self.foto()
        with self.assertRaises(limites.LimiteDeCaracteresError):
            supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 100, descricao="A" * 31)
        with self.assertRaises(limites.LimiteDeCaracteresError):
            supercontas.marcar_fatura_como_paga(self.nubank, "2026-09", descricao="B" * 31)
        self.assertEqual(self.foto(), antes)

    def test_descricao_persiste_e_nao_muda_valores(self):  # item 14
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 20000, descricao="  Adiantamento ")
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-09", descricao="Pagamento antecipado")
        situacao = supercontas.situacao_da_fatura(self.nubank, "2026-09")
        self.assertEqual([(p["valor_centavos"], p["tipo"], p["descricao"]) for p in situacao["pagamentos"]],
                         [(20000, "parcial", "Adiantamento"), (70000, "saldo", "Pagamento antecipado")])
        self.assertEqual((situacao["status"], situacao["pago_centavos"]), ("pago", 90000))
        # Persistência: outra conexão lê o mesmo.
        self.assertEqual(self.consultar("SELECT descricao FROM f1_pagamentos_descricao ORDER BY pagamento_id"),
                         [("Adiantamento",), ("Pagamento antecipado",)])

    def test_falha_ao_gravar_a_descricao_desfaz_o_pagamento(self):  # item 10
        antes = self.foto()
        with mock.patch.object(supercontas, "_gravar_descricao",
                               return_value=lambda cursor, pid: cursor.execute("SELECT * FROM tabela_inexistente")):
            with self.assertRaises(sqlite3.OperationalError):
                supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 100, descricao="X")
            with self.assertRaises(sqlite3.OperationalError):
                supercontas.marcar_fatura_como_paga(self.nubank, "2026-09", descricao="X")
        self.assertEqual(self.foto(), antes)

    def test_estorno_mantem_a_descricao_e_exclusao_definitiva_a_remove(self):  # item 15
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 20000, descricao="Supermercado")
        p = supercontas.situacao_da_fatura(self.nubank, "2026-09")["pagamentos"][0]
        pagamentos.estornar_pagamento(p["id"], (20000, p["data_pagamento"]))
        situacao = supercontas.situacao_da_fatura(self.nubank, "2026-09")
        self.assertEqual((situacao["pago_centavos"], situacao["saldo_centavos"]), (0, 90000))
        self.assertEqual((situacao["pagamentos"][0]["ativo"], situacao["pagamentos"][0]["descricao"]),
                         (False, "Supermercado"))
        pagamentos.excluir_estornado(p["id"], self.conta)
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_pagamentos_descricao")[0][0], 0)
        self.invariantes()

    def test_quitada_desfeita_e_paga_de_novo(self):  # item 15
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-09", descricao="Fatura")
        situacao = supercontas.situacao_da_fatura(self.nubank, "2026-09")
        pagamentos.desfazer_pagamentos(self.conta, "todos", [p["id"] for p in situacao["ativos"]])
        self.assertEqual(supercontas.situacao_da_fatura(self.nubank, "2026-09")["status"], "pendente")
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-09")
        situacao = supercontas.situacao_da_fatura(self.nubank, "2026-09")
        self.assertEqual([(p["ativo"], p["descricao"]) for p in situacao["pagamentos"]],
                         [(False, "Fatura"), (True, None)])
        self.invariantes()

    def test_protecoes_continuam(self):  # pagamentos já aprovados (B3) e regras de proteção
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 50000, descricao="Metade")
        with self.assertRaises(supercontas.FaturaComPagamentosError):
            supercontas.remover_total(self.nubank, "2026-09")
        supercontas.excluir_lancamento(self.fatura()["lancamentos"][0]["id"])  # total informado fica
        with self.assertRaises(db.ValorMenorQuePagoError):
            supercontas.definir_total(self.nubank, "2026-09", 400.0)  # nunca abaixo do pago
        with self.assertRaises(pagamentos.PagamentoAcimaDoSaldoError):
            supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 50000, descricao="Demais")
        self.lancar("Antiga", 1000.0)  # conciliação pendente (regra antiga): pagamento continua bloqueado
        with self.assertRaises(supercontas.FaturaPendenteDeConciliacaoError):
            supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 100, descricao="Bloqueado")
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_pagamentos_descricao")[0][0], 1)

    def test_detalhar_e_adicionar_com_pagamentos(self):  # item 16
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 90000, descricao="Tudo")
        self.assertTrue(self.fatura()["quitada"])
        self.detalhar("Farmácia", 200.0)  # cabe: o total e a quitação não mudam
        self.assertTrue(self.fatura()["quitada"])
        self.invariantes()
        self.adicionar("Presente", 50.0)  # decisão 4: volta a Pendente pelo saldo, pagamentos preservados
        situacao = supercontas.situacao_da_fatura(self.nubank, "2026-09")
        self.assertEqual((situacao["status"], situacao["saldo_centavos"], situacao["pagamentos"][0]["descricao"]),
                         ("pendente", 5000, "Tudo"))
        self.invariantes()

    def test_schema_oficial_continua_valido(self):
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 100, descricao="Teste")
        self.assertTrue(db.validar_schema_atual(db.NOME_DO_BANCO)["ok"])
        self.assertEqual(self.consultar("PRAGMA user_version")[0][0], 12)  # F1-01: v12


# ======================================================================
#  Telas (itens 4, 6 a 9, 13, 14, 17 e 18)
# ======================================================================
from test_f1_interface import TesteF1Interface  # noqa: E402
from test_legibilidade_temas import percorrer_com_fundo  # noqa: E402
from test_sessao_tema import CLARO, ESCURO, ft  # noqa: E402
from test_f1_supercontas import criar_lancamento_prototipo  # noqa: E402  (F1-07)


class TesteTelasSimplificacao(TesteF1Interface):
    """popular_f1: setembro com total 800, compras 540 e 260 em compras não detalhadas."""

    def preencher(self, pagina, nome, valor, tipo="unica", parcelas=None, categoria=None, descricao=None):
        self.campo(pagina, "Nome da compra").value = nome
        self.configurar_tipo(pagina, tipo, parcelas)
        rotulo = {"unica": "Valor da compra", "parcelada": "Valor total da compra", "mensal": "Valor por mês",
                  "anual": "Valor por ano"}[tipo]
        self.digitar(pagina, self.campo(pagina, rotulo), valor)
        if categoria:
            self.escolher(pagina, self.campo(pagina, "Categoria"), str(self.cat[categoria]))
        if descricao:
            self.campo(pagina, "Descrição (opcional)").value = descricao

    def contar(self, nome):
        return self.consultar("SELECT COUNT(*) FROM contas WHERE nome = ?", (nome,))[0][0]

    def valores(self, competencia="2026-09"):
        f = supercontas.obter_fatura(self.sc, competencia)
        return f["total"], f["detalhado"], f["nao_detalhado"]


class TestBotoesELinha(TesteTelasSimplificacao):
    def test_dois_botoes_lado_a_lado(self):  # itens 17 e 18 (05/11: frase removida, ver test_f1_compras_colunas)
        pagina = self.abrir()
        for largura in (380, 1000):
            self.ir_para_inicio(pagina)
            pagina.width = largura
            self.abrir_detalhes(pagina)
            linha = self.por_data(pagina, "f1_botoes_compras")
            self.assertIsInstance(linha, ft.Row)
            # 06/11: na linha do título (1000 px) os botões não quebram; em 380 px podem quebrar.
            self.assertEqual(linha.wrap, largura == 380)
            self.assertEqual([b.content for b in linha.controls], ["Adicionar compra", "Detalhar compra"])
            for b in linha.controls:
                self.assertIsInstance(b, ft.OutlinedButton)
                self.assertFalse(getattr(b, "expand", None))  # nada de expand dentro de Row(wrap=True)
                self.assertTrue(b.tooltip)
            self.fechar_dialogos(pagina)

    def test_linha_renomeada_com_o_mesmo_saldo(self):
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        linha = self.por_data(pagina, "f1_linha_nao_detalhado")  # identificador preservado
        textos = self.textos(pagina, linha)
        self.assertIn("Compras não detalhadas", textos)
        self.assertIn("260,00", textos)  # 06/11: "R$" e número em áreas separadas
        self.assertEqual(textos[textos.index("260,00") - 1], "R$")
        self.assertIn("Cartão de crédito", textos)  # categoria herdada da superconta continua
        self.assertFalse([t for t in self.textos(pagina) if t.startswith("+ Cartão do Nubank")])
        resumo = self.textos(pagina, self.por_data(pagina, "f1_resumo_fatura"))
        self.assertIn("Compras não detalhadas", resumo)

    def test_botao_e_linha_usam_a_mesma_funcionalidade(self):  # item 4
        telas = []
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        for origem in ("f1_detalhar_compra", "f1_linha_nao_detalhado", "f1_acoes_nao_detalhado"):
            self.clicar(pagina, self.por_data(pagina, origem))
            self.assertFalse(any(d.open for d in pagina.dialogos), origem)  # sem passo intermediário
            telas.append((self.textos(pagina, self.por_data(pagina, "f1_aviso_detalhar")),
                          self.textos(pagina, self.por_data(pagina, "f1_contexto_compra"))[:-1]))  # sem o valor
            self.preencher(pagina, f"Feira {len(telas)}", "10,00")
            with mock.patch.object(supercontas, "detalhar_compra", wraps=supercontas.detalhar_compra) as detalhar, \
                    mock.patch.object(supercontas, "adicionar_compra", wraps=supercontas.adicionar_compra) as adicionar:
                self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
            detalhar.assert_called_once()
            adicionar.assert_not_called()
        self.assertEqual(telas[0], telas[1])
        self.assertEqual(telas[0], telas[2])
        self.assertEqual(self.valores(), (800.0, 570.0, 230.0))  # três detalhamentos, total igual

    def test_saldo_zero_mantem_a_linha_e_impede_detalhar(self):
        pagina = self.abrir()
        supercontas.detalhar_compra(self.sc, "Resto", 260.0, "unica", "2026-09")
        self.abrir_detalhes(pagina)
        linha = self.textos(pagina, self.por_data(pagina, "f1_linha_nao_detalhado"))
        self.assertEqual(linha[linha.index("0,00") - 1], "R$")  # 06/11: "R$" e número separados
        # 05/11: a coluna Tipo mostra "—"; a orientação fica na dica da linha.
        self.assertEqual(self.por_data(pagina, "f1_linha_nao_detalhado").tooltip, "Nada a detalhar nesta fatura")
        for origem in ("f1_detalhar_compra", "f1_linha_nao_detalhado", "f1_acoes_nao_detalhado"):
            self.clicar(pagina, self.por_data(pagina, origem))
            dialogo = self.dialogo(pagina)
            self.assertEqual(dialogo.data, "f1_dialogo_sem_nao_detalhado")
            self.assertIn("A fatura de setembro de 2026 tem R$ 0,00 em compras não detalhadas: todo o total já está "
                          "identificado em compras.", self.textos(pagina, dialogo))
            self.assertIsNone(self.por_data(pagina, "f1_aviso_detalhar"))
            self.fechar_dialogos(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_detalhar_compra"))
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Adicionar compra"))
        self.assertIsNotNone(self.por_data(pagina, "f1_aviso_adicionar"))

    def test_previsao_sem_total_informado_orienta(self):
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))  # outubro: previsão
        self.clicar(pagina, self.por_data(pagina, "f1_detalhar_compra"))
        self.assertIn("A fatura de outubro de 2026 ainda não tem total informado: o total é a soma das compras "
                      "registradas, então não há compras não detalhadas.", self.textos(pagina, self.dialogo(pagina)))

    def test_adicionar_pelo_botao_soma_ao_total(self):  # item 1 na tela
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_adicionar_compra"))
        self.preencher(pagina, "Presente", "100,00")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        self.assertFalse(any(d.open for d in pagina.dialogos))
        self.assertEqual(self.valores(), (900.0, 640.0, 260.0))


class TestValorMaiorQueOTotal(TesteTelasSimplificacao):
    def abrir_detalhar(self, pagina):
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_detalhar_compra"))

    def test_revisar_compra_preserva_os_campos_e_nao_grava(self):  # itens 5 e 6
        pagina = self.abrir()
        self.abrir_detalhar(pagina)
        self.preencher(pagina, "Sofá", "350,00", categoria="Moradia", descricao="Sala")
        antes = self.consultar("SELECT COUNT(*) FROM contas")[0][0]
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        self.assertEqual(self.dialogo(pagina).data, "f1_dialogo_valor_maior")
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Revisar compra"))
        self.assertFalse(any(d.open for d in pagina.dialogos))
        self.assertEqual((self.campo(pagina, "Nome da compra").value, self.campo(pagina, "Valor da compra").value,
                          self.campo(pagina, "Categoria").value, self.campo(pagina, "Descrição (opcional)").value),
                         ("Sofá", "350,00", str(self.cat["Moradia"]), "Sala"))
        self.assertTrue(any(isinstance(c, ft.Icon) and c.semantics_label == "Selecionado" for c, _ in
                            percorrer_com_fundo(self.por_data(pagina, "f1_tipo_compra_unica"), "#000000")))  # 6.13.1: cartão de tipo
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM contas")[0][0], antes)
        self.assertEqual(self.valores(), (800.0, 540.0, 260.0))
        self.digitar(pagina, self.campo(pagina, "Valor da compra"), "260,00")  # corrigida: cabe
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        self.assertEqual(self.valores(), (800.0, 800.0, 0.0))

    def test_adicionar_como_nova_exige_confirmacao_e_usa_o_valor_integral(self):  # itens 7 e 8
        pagina = self.abrir()
        self.abrir_detalhar(pagina)
        self.preencher(pagina, "Sofá", "350,00", categoria="Moradia", descricao="Sala")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Adicionar como nova"))
        dialogo = self.dialogo(pagina)
        self.assertEqual(dialogo.data, "f1_dialogo_confirmar_como_nova")
        self.assertEqual(dialogo.title.value, "Adicionar como nova compra?")
        for data, esperado in (("f1_como_nova_atual", "R$ 800,00"), ("f1_como_nova_nao_detalhado", "R$ 260,00"),
                               ("f1_como_nova_compra", "+ R$ 350,00"), ("f1_como_nova_total", "R$ 1.150,00")):
            self.assertIn(esperado, self.textos(pagina, self.por_data(pagina, data, raiz=dialogo)))
        self.assertEqual(self.contar("Sofá"), 0)  # ainda nada gravado
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Voltar"))  # volta ao formulário, sem gravar
        self.assertEqual(self.campo(pagina, "Valor da compra").value, "350,00")
        self.assertEqual(self.contar("Sofá"), 0)
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Adicionar como nova"))
        with mock.patch.object(supercontas, "adicionar_compra", wraps=supercontas.adicionar_compra) as adicionar:
            self.clicar(pagina, self.botao_no_dialogo(pagina, "Confirmar e adicionar"))
        adicionar.assert_called_once()
        self.assertIsNotNone(self.por_data(pagina, "f1_tela_detalhes_superconta"))
        self.assertEqual(self.valores(), (1150.0, 890.0, 260.0))  # integral; não detalhado intacto
        sofa = next(l for l in supercontas.obter_fatura(self.sc, "2026-09")["lancamentos"] if l["nome"] == "Sofá")
        self.assertEqual((sofa["valor"], sofa["categoria_id"], sofa["descricao"]), (350.0, self.cat["Moradia"], "Sala"))

    def test_parcelada_como_nova_em_cada_competencia(self):  # item 9
        pagina = self.abrir()
        supercontas.definir_total(self.sc, "2026-10", 150.0)  # compras 140: sobram 10
        supercontas.definir_total(self.sc, "2026-11", 150.0)
        self.abrir_detalhar(pagina)
        self.preencher(pagina, "Sofá", "300,00", "parcelada", 3)
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Adicionar como nova"))
        dialogo = self.dialogo(pagina)
        for competencia, total in (("2026-09", "Total: R$ 800,00 → R$ 900,00"),
                                   ("2026-10", "Total: R$ 150,00 → R$ 250,00"),
                                   ("2026-11", "Total: R$ 150,00 → R$ 250,00")):
            self.assertIn(total, self.textos(pagina, self.por_data(pagina, f"f1_como_nova_{competencia}", raiz=dialogo)))
        self.assertIn("+ R$ 300,00", self.textos(pagina, self.por_data(pagina, "f1_como_nova_impacto", raiz=dialogo)))
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Confirmar e adicionar"))
        self.assertEqual([self.valores(c) for c in ("2026-09", "2026-10", "2026-11")],
                         [(900.0, 640.0, 260.0), (250.0, 240.0, 10.0), (250.0, 240.0, 10.0)])

    def test_recorrente_como_nova_com_previsao(self):  # item 9: a previsão recebe o valor integral
        pagina = self.abrir()
        self.abrir_detalhar(pagina)
        self.preencher(pagina, "Academia", "300,00", "mensal")  # setembro só tem 260
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        self.assertIn("A fatura de setembro de 2026 possui R$ 260,00 em compras não detalhadas, mas esta compra "
                      "põe R$ 300,00 nela.", self.textos(pagina, self.dialogo(pagina)))
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Adicionar como nova"))
        dialogo = self.dialogo(pagina)
        self.assertIn("Sem total informado: entra na previsão.",
                      self.textos(pagina, self.por_data(pagina, "f1_como_nova_2026-10", raiz=dialogo)))
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Confirmar e adicionar"))
        self.assertEqual(self.valores()[0], 1100.0)
        self.assertEqual(supercontas.obter_fatura(self.sc, "2026-10")["total"], 440.0)  # previsão: 140 + 300

    def test_acoes_com_texto_e_teclado(self):  # item 18
        pagina = self.abrir()
        self.abrir_detalhar(pagina)
        self.preencher(pagina, "Sofá", "350,00")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        for _ in range(2):
            for acao in self.dialogo(pagina).actions:
                self.assertTrue(isinstance(acao.content, str) and acao.content)
                self.assertIsNot(acao.disabled, True)
            if self.dialogo(pagina).data == "f1_dialogo_valor_maior":
                self.clicar(pagina, self.botao_no_dialogo(pagina, "Adicionar como nova"))


class TestDescricaoDoPagamentoNaTela(TesteTelasSimplificacao):
    def campo_descricao(self, pagina):
        return self.por_data(pagina, "f1_descricao_pagamento", raiz=self.dialogo(pagina))

    def test_parcial_com_descricao_aparece_no_historico(self):  # itens 11, 13 e 14
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_pagamento_parcial"))
        campo = self.campo_descricao(pagina)
        self.assertEqual(campo.label, "Descrição (opcional)")
        self.assertEqual((campo.counter, campo.suffix_icon.content.value), (None, "0/30"))  # Etapa 1B: dentro
        valor = next(c for c, _ in percorrer_com_fundo(self.dialogo(pagina), "#000000")
                     if isinstance(c, ft.TextField) and c.label == "Valor a pagar")
        valor.value = "300,00"
        campo.value = "A" * 31  # colado sem passar pelo bloqueio da digitação
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Registrar pagamento"))
        self.assertIn("A descrição pode ter no máximo 30 caracteres (atual: 31).", self.textos(pagina, self.dialogo(pagina)))
        self.assertEqual(self.registros_de_pagamento(), 0)
        self.digitar(pagina, campo, "Compra de supermercado")
        self.assertEqual(campo.suffix_icon.content.value, "22/30")
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Registrar pagamento"))
        self.fechar_dialogos(pagina)
        situacao = supercontas.situacao_da_fatura(self.sc, "2026-09")
        p = situacao["pagamentos"][0]
        self.assertEqual((p["valor_centavos"], p["descricao"], situacao["saldo_centavos"]),
                         (30000, "Compra de supermercado", 50000))
        self.assertEqual(self.consultar("SELECT conta_id FROM pp_pagamentos")[0][0],
                         supercontas.obter_fatura(self.sc, "2026-09")["conta_id"])  # da fatura
        self.assertEqual(self.por_data(pagina, f"pp_descricao_{p['id']}").value, "Compra de supermercado")

    def test_bloqueio_da_digitacao_no_31o_caractere(self):  # item 13
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_pagamento_parcial"))
        campo = self.campo_descricao(pagina)
        self.digitar(pagina, campo, "B" * 30)
        self.assertEqual(campo.suffix_icon.content.value, "30/30")  # Etapa 1B: dentro do campo
        self.digitar(pagina, campo, "B" * 31)
        self.assertEqual(campo.value, "B" * 30)  # recusado inteiro, como nos outros campos do Sino
        self.assertEqual(campo.helper, "Limite atingido")

    def test_integral_com_descricao(self):  # itens 12 e 14
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_marcar_como_paga"))
        dialogo = self.dialogo(pagina)
        self.assertEqual(dialogo.title.value, "Marcar fatura como paga")
        self.assertIn("Será registrado o pagamento de R$ 800,00, com a data de hoje.", self.textos(pagina, dialogo))
        self.assertEqual(self.registros_de_pagamento(), 0)  # nada antes de confirmar
        self.digitar(pagina, self.campo_descricao(pagina), "Pagamento antecipado")
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Pagar R$ 800,00"))
        situacao = supercontas.situacao_da_fatura(self.sc, "2026-09")
        self.assertEqual((situacao["status"], situacao["pagamentos"][0]["descricao"]), ("pago", "Pagamento antecipado"))
        self.assertIsNotNone(self.por_data(pagina, f"pp_descricao_{situacao['pagamentos'][0]['id']}"))
        self.assertIsNotNone(self.botao(pagina, "Desmarcar como paga"))

    def test_integral_com_31_e_recusado(self):
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_marcar_como_paga"))
        self.campo_descricao(pagina).value = "C" * 31
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Pagar R$ 800,00"))
        self.assertIn("A descrição pode ter no máximo 30 caracteres (atual: 31).", self.textos(pagina, self.dialogo(pagina)))
        self.assertEqual(self.registros_de_pagamento(), 0)

    def test_sem_descricao_o_historico_fica_como_antes(self):  # item 14
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_marcar_como_paga"))
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Pagar R$ 800,00"))
        historico = self.por_data(pagina, "pp_historico")
        self.assertFalse([c for c, _ in percorrer_com_fundo(historico, "#000000")
                          if str(getattr(c, "data", "")).startswith("pp_descricao_")])
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_pagamentos_descricao")[0][0], 0)

    def test_estorno_pela_tela_mantem_a_descricao(self):  # item 15
        pagina = self.abrir()
        supercontas.registrar_pagamento_da_fatura(self.sc, "2026-09", 20000, descricao="Adiantamento")
        self.abrir_detalhes(pagina)
        pid = supercontas.situacao_da_fatura(self.sc, "2026-09")["pagamentos"][0]["id"]
        self.clicar(pagina, self.por_data(pagina, f"pp_desfazer_{pid}"))
        acao = next(a for a in self.dialogo(pagina).actions if isinstance(a, ft.Button))
        self.clicar(pagina, acao)
        self.fechar_dialogos(pagina)
        situacao = supercontas.situacao_da_fatura(self.sc, "2026-09")
        self.assertEqual((situacao["pago_centavos"], situacao["pagamentos"][0]["ativo"]), (0, False))
        self.assertEqual(self.por_data(pagina, f"pp_descricao_{pid}").value, "Adiantamento")

    def test_conta_comum_continua_sem_o_campo(self):
        pagina = self.abrir()
        self.ir_para_inicio(pagina)
        self.abrir_linha(pagina, "Luz")
        self.clicar(pagina, self.botao(pagina, "Registrar pagamento parcial"))
        self.assertIsNone(self.por_data(pagina, "f1_descricao_pagamento", raiz=self.dialogo(pagina)))
        self.assertFalse([c for c, _ in percorrer_com_fundo(self.dialogo(pagina), "#000000")
                          if isinstance(c, ft.TextField) and c.label == "Descrição (opcional)"])


class TestLegibilidadeDaSimplificacao(TesteTelasSimplificacao):
    """Mesmo verificador da Sino 6.11, em 380 e 1000 px, nos dois temas (item 17)."""

    def percorrer(self, pagina, paleta, largura):
        pagina.width = largura
        supercontas.registrar_pagamento_da_fatura(self.sc, "2026-09", 1000, descricao="Adiantamento")
        self.abrir_detalhes(pagina)
        self.registrar(pagina, f"Detalhes ({largura})", paleta)
        self.clicar(pagina, self.por_data(pagina, "f1_detalhar_compra"))
        self.registrar(pagina, f"Detalhar compra ({largura})", paleta)
        self.preencher(pagina, "Sofá", "350,00")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        self.registrar(pagina, f"Valor maior que o total da fatura ({largura})", paleta)
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Adicionar como nova"))
        self.registrar(pagina, f"Adicionar como nova compra? ({largura})", paleta)
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Voltar"))
        self.clicar(pagina, self.botao(pagina, "Cancelar"))
        self.clicar(pagina, self.por_data(pagina, "f1_pagamento_parcial"))
        self.registrar(pagina, f"Pagamento parcial ({largura})", paleta)
        self.fechar_dialogos(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_marcar_como_paga"))
        self.registrar(pagina, f"Marcar fatura como paga ({largura})", paleta)
        self.fechar_dialogos(pagina)
        supercontas.detalhar_compra(self.sc, "Resto", 260.0, "unica", "2026-09")
        self.abrir_detalhes_de_novo(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_detalhar_compra"))
        self.registrar(pagina, f"Não há compras para detalhar ({largura})", paleta)
        self.fechar_dialogos(pagina)

    def abrir_detalhes_de_novo(self, pagina):
        self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
        self.clicar(pagina, self.por_data(pagina, "f1_fatura_anterior"))

    def test_claro_380(self):
        self.percorrer(self.abrir(), CLARO, 380)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=6)

    def test_claro_1000(self):
        self.percorrer(self.abrir(), CLARO, 1000)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=6)

    def test_escuro_380(self):
        self.percorrer(self.abrir(escuro=True), ESCURO, 380)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=6)

    def test_escuro_1000(self):
        self.percorrer(self.abrir(escuro=True), ESCURO, 1000)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=6)
