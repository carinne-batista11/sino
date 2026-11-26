"""
F1 sobre a Sino 6.13.1 -- Etapa 1C (13/11/2026), Parte A: Observações 13, 14 e 15.

13 o "i" da Categoria fica DENTRO da borda do seletor (botão próprio sobreposto; a lista não abre ao
tocá-lo); 14 o calendário da data da compra vai até HOJE no momento em que abre (dias, meses e anos
futuros indisponíveis); 15 compras recorrentes variáveis com "Valor pendente": pendente não é R$ 0,00
(R8 da 6.12), a fatura com pendentes não pode ser quitada por inteiro nem receber R$ 0,00, as listas
mostram "Valor pendente", a digitação do valor substitui o anterior e informar/mudar SÓ o valor numa
série variável vale só para a fatura selecionada, sem o diálogo de escopo (ajuste C / D2 da 6.12).

Hoje fixo nos testes: 15/09/2026 (db e main). A data da compra usa a data real (supercontas).
"""

import unittest
from datetime import date, timedelta
from unittest import mock

from test_f1_etapa1b import Base, todos_de
from test_legibilidade_temas import percorrer_com_fundo


def percorrer_dialogo(dialogo):
    return percorrer_com_fundo(dialogo, "#000000")
from test_f1_supercontas import TesteSupercontas
from test_sessao_tema import ft

import main  # noqa: E402
import pagamentos  # noqa: E402
import supercontas  # noqa: E402
from apoio_banco import db  # noqa: E402


def pendentes(conta_ids=None):
    linhas = db.conectar().execute("SELECT conta_id FROM ocorrencias_valor_pendente").fetchall()
    return {c for (c,) in linhas}


# ======================================================================================== dados
class TestPendenteNaoEZeroNosPagamentos(TesteSupercontas):
    """Obs. 15.3: fatura com compra recorrente variável sem valor."""

    def setUp(self):
        super().setUp()
        # Fatura de setembro: total informado 800 (setUp). Luz variável a partir de setembro (100 informado);
        # outubro e novembro nascem pendentes -> faturas ESTIMADAS só com a pendente (total 0).
        self.luz = supercontas.adicionar_compra(self.nubank, "Luz", 100.0, "mensal", "2026-09", termino="2026-12",
                                                variavel=True)

    def ids_da_luz(self):
        return dict(self.consultar("SELECT substr(data_vencimento, 1, 7), id FROM contas WHERE nome = 'Luz'"))

    def test_fatura_so_com_pendente_mostra_a_pendencia(self):
        f = self.fatura("2026-10")
        self.assertTrue(f["existe"])
        self.assertEqual((f["total"], f["saldo_devedor"], f["status"]), (0.0, 0.0, "pendente"))
        self.assertEqual(f["compras_com_valor_pendente"], [{"id": self.ids_da_luz()["2026-10"], "nome": "Luz"}])
        self.assertTrue([l for l in f["lancamentos"] if l["valor_pendente"]])  # não some dos Detalhes
        self.assertFalse(f["quitada"])

    def test_nao_quita_nem_registra_zero(self):  # D1 (4.4): total conhecido R$ 0,00
        antes = self.consultar("SELECT * FROM pp_pagamentos")
        with self.assertRaises(supercontas.FaturaComValorPendenteError) as ctx:
            supercontas.marcar_fatura_como_paga(self.nubank, "2026-10")
        self.assertIn("“Luz”", str(ctx.exception))
        self.assertIn("ainda não tem valor conhecido a pagar", str(ctx.exception))
        self.assertIn("Nada foi registrado", str(ctx.exception))
        for centavos in (0, 1, 100):
            with self.assertRaises((supercontas.FaturaComValorPendenteError, pagamentos.PagamentoError)):
                supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-10", centavos)
        self.assertEqual(self.consultar("SELECT * FROM pp_pagamentos"), antes)
        self.assertEqual(self.fatura("2026-10")["status"], "pendente")

    def test_fatura_com_conhecidos_e_pendentes(self):
        """D1 (13/11/2026; substitui o bloqueio da Etapa 1C): com valor pendente, o saldo CONHECIDO pode ser
        pago, em partes até o saldo (inclusive igual); a fatura fica Paga, sem ✓, e a pendência continua."""
        supercontas.adicionar_compra(self.nubank, "Padaria", 50.0, "unica", "2026-10")
        f = self.fatura("2026-10")
        self.assertEqual((f["total"], f["saldo_devedor"]), (50.0, 50.0))
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-10", 3000)
        self.assertEqual(self.fatura("2026-10")["status"], "pendente")
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-10", 2000)  # = saldo: completa o conhecido
        f = self.fatura("2026-10")
        self.assertEqual((f["status"], f["total_pago"], f["quitada"], len(f["compras_com_valor_pendente"])),
                         ("pago", 50.0, False, 1))
        self.assertFalse(supercontas.marcar_fatura_como_paga(self.nubank, "2026-10"))  # nada a duplicar
        self.assertEqual(self.registros_de_pagamento(self.conta_da_fatura("2026-10")), 2)
        # Informado o valor (F1-06/D1 4.5), a fatura sobe, os pagamentos ficam e ela pode ser quitada.
        supercontas.editar_lancamento(self.ids_da_luz()["2026-10"], "somente", "Luz", 120.0)
        f = self.fatura("2026-10")
        self.assertEqual((f["total"], f["total_pago"], f["saldo_devedor"], f["compras_com_valor_pendente"], f["status"]),
                         (170.0, 50.0, 120.0, [], "pendente"))
        self.assertTrue(supercontas.marcar_fatura_como_paga(self.nubank, "2026-10"))
        f = self.fatura("2026-10")
        self.assertEqual((f["status"], f["total_pago"], f["quitada"]), ("pago", 170.0, True))

    def test_total_informado_com_pendente_quita_o_total_informado(self):  # D1 (4.1)
        supercontas.definir_total(self.nubank, "2026-11", 300.0)
        self.assertTrue(supercontas.marcar_fatura_como_paga(self.nubank, "2026-11"))
        f = self.fatura("2026-11")
        self.assertEqual((f["status"], f["total_pago"], f["saldo_devedor"], f["quitada"]), ("pago", 300.0, 0.0, False))
        self.assertEqual(len(f["compras_com_valor_pendente"]), 1)
        # Informado um valor que cabe no total informado: a fatura continua paga; o ✓ volta.
        supercontas.editar_lancamento(self.ids_da_luz()["2026-11"], "somente", "Luz", 90.0)
        f = self.fatura("2026-11")
        self.assertEqual((f["status"], f["total"], f["quitada"]), ("pago", 300.0, True))

    def test_situacao_e_a_fatura_sem_pendente_nao_mudam(self):
        self.assertEqual(self.fatura()["compras_com_valor_pendente"], [])
        self.assertTrue(supercontas.marcar_fatura_como_paga(self.nubank, "2026-09"))
        self.assertTrue(self.fatura()["quitada"])
        self.assertEqual(supercontas.situacao_da_fatura(self.nubank, "2026-10")["compras_com_valor_pendente"][0]["nome"],
                         "Luz")

    def test_fatura_paga_antes_de_chegar_a_pendente_nao_aparece_quitada(self):
        """Estado que só surge quando a variável chega DEPOIS do pagamento: o status oficial fica
        "pago", mas o ✓ (quitada integralmente) não aparece enquanto houver a pendente."""
        supercontas.adicionar_compra(self.nubank, "Feira", 30.0, "unica", "2027-02")
        supercontas.marcar_fatura_como_paga(self.nubank, "2027-02", "2026-09-15")
        supercontas.adicionar_compra(self.nubank, "Gás", 60.0, "mensal", "2027-01", termino="2027-03", variavel=True)
        f = self.fatura("2027-02")
        self.assertEqual(f["status"], "pago")
        self.assertFalse(f["quitada"])
        self.assertEqual([p["nome"] for p in f["compras_com_valor_pendente"]], ["Gás"])


class TestPendenteNasListas(TesteSupercontas):
    """Obs. 15.2/15.3 + R8/V5: a fatura com total zero e só pendentes é "Valor pendente" nas listas e
    não some de "Em atraso" / "Próximos dias" (antes: a regra F1-10 a tirava por ter total 0)."""

    def setUp(self):
        super().setUp()
        self.agua = supercontas.criar_superconta(self.usuario, "Conta de água", 50.0, "2026-07-10")
        supercontas.adicionar_compra(self.agua, "Água", 80.0, "mensal", "2026-08", termino="2026-12", variavel=True)
        self.setembro = supercontas.conta_da_fatura(self.agua, "2026-09")  # só a pendente; venceu dia 10

    def linha(self, contas):
        return next((c for c in contas if c["id"] == self.setembro), None)

    def test_listar_contas_marca_a_fatura_como_pendente(self):
        c = self.linha(db.listar_contas(self.usuario, "2026-09"))
        self.assertIsNotNone(c)
        self.assertTrue(c["valor_pendente"])
        self.assertTrue(c["superconta"])
        # a fatura de agosto (valor conhecido) continua com o valor
        agosto = supercontas.conta_da_fatura(self.agua, "2026-08")
        self.assertFalse(next(c for c in db.listar_contas(self.usuario, "2026-08") if c["id"] == agosto)["valor_pendente"])

    def test_aparece_em_atraso_como_pendente(self):
        c = self.linha(db.listar_contas_atrasadas(self.usuario))
        self.assertIsNotNone(c)
        self.assertTrue(c["valor_pendente"])

    def test_aparece_nos_proximos_dias(self):
        supercontas.adicionar_compra(self.agua, "Esgoto", 20.0, "mensal", "2026-09", termino="2026-12", variavel=True)
        outubro = supercontas.conta_da_fatura(self.agua, "2026-10")
        with mock.patch.object(db.date, "hoje", date(2026, 10, 5)):
            c = next((c for c in db.listar_contas_proximas(self.usuario) if c["id"] == outubro), None)
        self.assertIsNotNone(c)
        self.assertTrue(c["valor_pendente"])

    def test_fatura_estimada_vazia_com_estorno_continua_fora(self):
        """F1-10 preservada: total 0 SEM pendentes (vazia com histórico) continua fora das listas de dívida."""
        supercontas.adicionar_compra(self.nubank, "Brinde", 10.0, "unica", "2026-10")
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-10", "2026-09-15")
        pid, valor, data = self.consultar(
            "SELECT id, valor_centavos, data_pagamento FROM pp_pagamentos ORDER BY id DESC LIMIT 1")[0]
        pagamentos.estornar_pagamento(pid, (valor, data))
        brinde = self.consultar("SELECT id FROM contas WHERE nome = 'Brinde'")[0][0]
        with self.assertRaises(supercontas.HistoricoProtegidoError):  # D5: o estorno também protege
            supercontas.excluir_lancamento(brinde)
        # PREPARAÇÃO (dados gravados antes da D5): a compra já tinha saído dessa fatura.
        conexao = db.conectar()
        with conexao:
            conexao.execute("DELETE FROM f1_lancamentos WHERE conta_id = ?", (brinde,))
            conexao.execute("DELETE FROM contas WHERE id = ?", (brinde,))
        conexao.close()
        supercontas.sincronizar(self.nubank)
        fatura = supercontas.conta_da_fatura(self.nubank, "2026-10")
        with mock.patch.object(db.date, "hoje", date(2026, 10, 25)):
            self.assertNotIn(fatura, [c["id"] for c in db.listar_contas_atrasadas(self.usuario)])


class TestValorSoDaCompetencia(TesteSupercontas):
    """Obs. 15.5 / ajuste C (D2) da 6.12: informar ou mudar SÓ o valor numa série variável vale só para a
    ocorrência selecionada; as outras mantêm o próprio valor ou continuam pendentes."""

    def setUp(self):
        super().setUp()
        supercontas.adicionar_compra(self.nubank, "Luz", 500.0, "mensal", "2026-09", termino="2026-12", variavel=True)
        self.ids = dict(self.consultar("SELECT substr(data_vencimento, 1, 7), id FROM contas WHERE nome = 'Luz'"))

    def valores(self):
        p = pendentes()
        ids = list(self.ids.values())
        return {comp: ("pendente" if cid in p else v) for comp, cid, v in self.consultar(
            f"SELECT substr(data_vencimento, 1, 7), id, valor FROM contas WHERE id IN ({','.join('?' * len(ids))}) "
            "ORDER BY 1", ids)}

    def test_informar_uma_nao_preenche_as_seguintes(self):
        supercontas.editar_lancamento(self.ids["2026-10"], "somente", "Luz", 500.0)
        self.assertEqual(self.valores(), {"2026-09": 500.0, "2026-10": 500.0, "2026-11": "pendente",
                                          "2026-12": "pendente"})

    def test_zero_informado_e_conhecido(self):
        supercontas.editar_lancamento(self.ids["2026-11"], "somente", "Luz", 0.0)
        v = self.valores()
        self.assertEqual((v["2026-11"], v["2026-12"]), (0.0, "pendente"))
        self.assertEqual(self.fatura("2026-11")["compras_com_valor_pendente"], [])

    def test_em_diante_numa_variavel_nao_preenche_as_pendentes(self):
        """R5 da 6.12 (diálogo aparece quando outro campo muda junto): o valor vai só para a selecionada."""
        supercontas.editar_lancamento(self.ids["2026-10"], "em_diante", "Luz da casa", 300.0)
        v = self.valores()
        self.assertEqual((v["2026-10"], v["2026-11"], v["2026-12"]), (300.0, "pendente", "pendente"))
        self.assertEqual({n for (n,) in self.consultar("SELECT DISTINCT nome FROM contas WHERE id IN (?, ?, ?)",
                                                       (self.ids["2026-10"], self.ids["2026-11"], self.ids["2026-12"]))},
                         {"Luz da casa"})

    def test_mudar_valor_anterior_nao_mexe_nas_outras(self):
        supercontas.editar_lancamento(self.ids["2026-10"], "somente", "Luz", 410.0)
        supercontas.editar_lancamento(self.ids["2026-09"], "somente", "Luz", 520.0)
        self.assertEqual(self.valores(), {"2026-09": 520.0, "2026-10": 410.0, "2026-11": "pendente",
                                          "2026-12": "pendente"})

    def test_anual_variavel(self):
        supercontas.adicionar_compra(self.nubank, "IPVA", 900.0, "anual", "2026-09", termino="2028-09", variavel=True)
        ids = dict(self.consultar("SELECT substr(data_vencimento, 1, 7), id FROM contas WHERE nome = 'IPVA'"))
        self.assertEqual(sorted(ids), ["2026-09", "2027-09", "2028-09"])
        self.assertEqual({ids["2027-09"], ids["2028-09"]} <= pendentes(), True)
        with self.assertRaises(supercontas.FaturaComValorPendenteError):
            supercontas.marcar_fatura_como_paga(self.nubank, "2027-09")
        supercontas.editar_lancamento(ids["2027-09"], "somente", "IPVA", 950.0)
        self.assertIn(ids["2028-09"], pendentes())
        self.assertEqual(self.fatura("2027-09")["total"], 950.0)

    def test_pendente_em_fatura_com_pagamento_parcial_e_estorno(self):
        """F1-06: definir a pendente numa fatura com pagamentos (inclusive estornados) preserva os registros."""
        supercontas.adicionar_compra(self.nubank, "Pão", 40.0, "unica", "2026-11")
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-11", 1000)
        pid, valor, data = self.consultar(
            "SELECT id, valor_centavos, data_pagamento FROM pp_pagamentos ORDER BY id DESC LIMIT 1")[0]
        pagamentos.estornar_pagamento(pid, (valor, data))
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-11", 1500)
        antes = self.consultar("SELECT * FROM pp_pagamentos ORDER BY id")
        supercontas.editar_lancamento(self.ids["2026-11"], "somente", "Luz", 60.0)
        f = self.fatura("2026-11")
        self.assertEqual((f["total"], f["total_pago"], f["saldo_devedor"]), (100.0, 15.0, 85.0))
        self.assertEqual(self.consultar("SELECT * FROM pp_pagamentos ORDER BY id"), antes)

    def test_excluir_e_encerrar_com_pendentes(self):
        supercontas.excluir_lancamento(self.ids["2026-12"], "somente")
        self.assertNotIn("2026-12", self.valores())
        self.assertNotIn(self.ids["2026-12"], pendentes())  # o complemento da pendente sai junto
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM ocorrencias_valor_pendente WHERE conta_id NOT IN "
                                        "(SELECT id FROM contas)")[0][0], 0)

    def test_pendente_conta_na_categoria_herdada_no_grafico(self):
        sc = supercontas.criar_superconta(self.usuario, "Loja", 10.0, "2026-09-05")
        supercontas.adicionar_compra(sc, "Energia", 70.0, "mensal", "2026-09", termino="2026-11", variavel=True)
        supercontas.adicionar_compra(sc, "Gás", 30.0, "mensal", "2026-09", termino="2026-11", variavel=True,
                                     categoria_id=self.cat["Lazer"])
        contagem = db.pendentes_por_categoria(self.usuario, "2026-10-01", "2026-10-31")
        # E2 (D03): as duas supercontas têm a "Cartão de crédito" (antes: Loja = Moradia; Nubank sem categoria).
        self.assertEqual(contagem.get(self.cat["Cartão de crédito"]), 2)  # herdadas: Energia (Loja) e Luz (Nubank)
        self.assertEqual(contagem.get(self.cat["Lazer"]), 1)     # própria
        self.assertNotIn(None, contagem)  # nenhuma superconta fica sem categoria
        self.assertNotIn(self.cat["Moradia"], contagem)

    def test_grafico_nao_conta_a_pendente_como_valor(self):
        supercontas.adicionar_compra(self.nubank, "Pão", 40.0, "unica", "2026-10")
        total = sum(v for _, v in [(c["nome"], c["total"]) for c in db.gastos_por_categoria(
            self.usuario, "2026-10-01", "2026-10-31")])
        self.assertEqual(round(total, 2), self.fatura("2026-10")["total"])  # 40 (pendente fora; sem dupla contagem)
        self.assertEqual(db.pendentes_do_periodo(self.usuario, "2026-10-01", "2026-10-31"), 1)


# ======================================================================================== telas
class BaseVariavel(Base):
    def popular_f1(self, usuario):
        super().popular_f1(usuario)
        self.luz = supercontas.adicionar_compra(self.sc, "Luz do sítio", 100.0, "mensal", "2026-09",
                                                termino="2026-12", variavel=True)
        self.luz_ids = dict(db.conectar().execute(
            "SELECT substr(data_vencimento, 1, 7), id FROM contas WHERE nome = 'Luz do sítio'").fetchall())

    def ir_para(self, pagina, competencia):
        self.ir_para_detalhes(pagina)
        atual = "2026-09"
        while atual < competencia:
            self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
            atual = supercontas.somar_meses(atual, 1)

    def valores_da_luz(self):
        p = pendentes()
        return {comp: ("pendente" if cid in p else v) for comp, cid, v in db.conectar().execute(
            "SELECT substr(data_vencimento, 1, 7), id, valor FROM contas WHERE nome LIKE 'Luz do s%' ORDER BY 1")}


class TestObservacao15Telas(BaseVariavel):
    def test_detalhes_avisam_e_mostram_valor_pendente(self):
        pagina = self.abrir()
        self.ir_para(pagina, "2026-10")
        aviso = self.por_data(pagina, "f1_aviso_valores_pendentes")
        self.assertIsNotNone(aviso)
        texto = " ".join(self.textos(pagina, aviso))
        self.assertIn("“Luz do sítio”", texto)
        self.assertIn("A fatura pode ser paga pelo total conhecido; a pendência continua", texto)  # D1
        linha = self.por_data(pagina, f"f1_compra_{self.luz_ids['2026-10']}")
        self.assertIsNotNone(self.por_data(pagina, "f1_valor_pendente", raiz=linha))
        self.assertIn("Valor pendente", self.textos(pagina, linha))
        self.assertNotIn("R$ 0,00", " ".join(self.textos(pagina, linha)))
        self.assertIn("+1 compra com valor pendente", " ".join(self.textos(pagina, self.por_data(pagina, "f1_cartao_total"))))

    def test_marcar_como_paga_oferece_pagar_o_total_conhecido_ou_verificar(self):  # D1 (4.1)
        pagina = self.abrir()
        self.ir_para(pagina, "2026-10")
        antes = db.conectar().execute("SELECT COUNT(*) FROM pp_pagamentos").fetchone()[0]
        self.clicar(pagina, self.por_data(pagina, "f1_marcar_como_paga"))
        dialogo = self.dialogo(pagina)
        self.assertEqual(dialogo.data, "f1_dialogo_pagamento_integral")
        self.assertIsNotNone(self.por_data(pagina, "f1_aviso_pagamento_com_pendente", raiz=dialogo))
        self.assertEqual([a.content for a in dialogo.actions],
                         ["Cancelar", "Verificar valor pendente", "Pagar total da fatura — R$\u00a0140,00"])
        self.assertEqual(db.conectar().execute("SELECT COUNT(*) FROM pp_pagamentos").fetchone()[0], antes)

    def test_parcial_com_conhecidos_e_pendente_vai_ate_o_saldo(self):
        pagina = self.abrir()
        self.ir_para(pagina, "2026-10")  # estimativa: TV 100 + Assinaturas 40 (conhecidas) + Luz pendente
        saldo = supercontas.situacao_da_fatura(self.sc, "2026-10")["saldo_centavos"]
        self.clicar(pagina, self.por_data(pagina, "f1_pagamento_parcial"))
        dialogo = self.dialogo(pagina)
        campo = next(c for c, _ in percorrer_dialogo(dialogo) if isinstance(c, ft.TextField) and c.label == "Valor a pagar")
        # D1 (4.3): o máximo é o saldo conhecido (o oficial), inclusive igual; sem o motivo da Etapa 1C.
        self.assertNotIn("há compras com valor pendente", campo.helper or "")
        self.assertIn(main.formatar_moeda(saldo / 100), campo.helper)
        campo.value = main.formatar_moeda(saldo / 100)[3:]
        self.clicar(pagina, self.botao(pagina, "Registrar pagamento", raiz=dialogo))
        f = supercontas.obter_fatura(self.sc, "2026-10")
        self.assertEqual((f["total_pago"], f["status"], f["quitada"]), (saldo / 100, "pago", False))

    def test_fatura_so_com_pendente_nao_abre_pagamento_de_zero(self):
        pagina = self.abrir()
        self.ir_para(pagina, "2026-12")  # dezembro: Assinaturas (40) + Luz pendente; zera a assinatura
        supercontas.excluir_lancamento(db.conectar().execute(
            "SELECT id FROM contas WHERE nome = 'Assinaturas' AND data_vencimento LIKE '2026-12%'").fetchone()[0])
        self.ir_para_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))  # redesenha
        self.clicar(pagina, self.por_data(pagina, "f1_fatura_anterior"))
        cartao = " ".join(self.textos(pagina, self.por_data(pagina, "f1_cartao_total")))
        self.assertIn("Valor pendente", cartao)
        self.clicar(pagina, self.por_data(pagina, "f1_pagamento_parcial"))
        self.assertIn("Compras com valor pendente", self.textos(pagina, self.dialogo(pagina)))

    def test_editar_pendente_campo_vazio_e_salva_so_a_competencia_sem_dialogo(self):
        pagina = self.abrir()
        self.ir_para(pagina, "2026-10")
        self.clicar(pagina, self.por_data(pagina, f"f1_editar_compra_{self.luz_ids['2026-10']}"))
        campo = self.com_data(pagina, "f1_valor_edicao_compra")
        self.assertEqual((campo.value, campo.hint_text), ("", "Valor pendente"))
        resumo = " ".join(self.textos(pagina, self.por_data(pagina, "f1_resumo_edicao_compra")))
        self.assertIn("Valor pendente", resumo)
        self.assertTrue(self.por_data(pagina, "f1_salvar_edicao_compra").disabled)  # nada alterado ainda
        self.digitar(pagina, campo, "500")
        self.assertIn("Vale só para esta fatura", " ".join(self.textos(pagina)))
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_edicao_compra"))
        self.assertIsNone(self.por_data(pagina, "f1_dialogo_escopo_compra"))
        self.assertTrue(any("Vale só para a fatura de outubro de 2026" in t for t in self.textos(pagina, self.dialogo(pagina))))
        self.assertEqual(self.valores_da_luz(), {"2026-09": 100.0, "2026-10": 500.0, "2026-11": "pendente",
                                                 "2026-12": "pendente"})

    def test_editar_variavel_com_valor_so_valor_sem_dialogo(self):
        pagina = self.abrir()
        self.abrir_edicao(pagina, self.luz_ids["2026-09"])
        self.digitar(pagina, self.com_data(pagina, "f1_valor_edicao_compra"), "130,00")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_edicao_compra"))
        self.assertIsNone(self.por_data(pagina, "f1_dialogo_escopo_compra"))
        self.assertEqual(self.valores_da_luz()["2026-09"], 130.0)
        self.assertEqual(self.valores_da_luz()["2026-10"], "pendente")

    def test_variavel_com_outro_campo_continua_com_o_dialogo(self):
        pagina = self.abrir()
        self.abrir_edicao(pagina, self.luz_ids["2026-09"])
        self.digitar(pagina, self.com_data(pagina, "f1_valor_edicao_compra"), "130,00")
        self.digitar(pagina, self.com_data(pagina, "f1_nome_edicao_compra"), "Luz do sítio novo")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_edicao_compra"))
        self.assertIsNotNone(self.por_data(pagina, "f1_dialogo_escopo_compra", raiz=self.dialogo(pagina)))

    def test_serie_fixa_continua_com_o_dialogo(self):
        pagina = self.abrir()
        self.abrir_edicao(pagina, self.streaming)
        self.digitar(pagina, self.com_data(pagina, "f1_valor_edicao_compra"), "45,00")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_edicao_compra"))
        self.assertIsNotNone(self.por_data(pagina, "f1_dialogo_escopo_compra", raiz=self.dialogo(pagina)))

    def test_compras_futuras_e_exclusao_mostram_valor_pendente(self):
        pagina = self.abrir()
        luz = next(c for c in supercontas.compras_futuras(self.sc, "2026-09") if c["nome"] == "Luz do sítio")
        self.assertTrue(luz["pendente"])
        self.assertFalse(next(c for c in supercontas.compras_futuras(self.sc, "2026-09")
                              if c["nome"] == "Assinaturas")["pendente"])
        self.ir_para_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_ver_compras_futuras"))
        linha = self.por_data(pagina, f"f1_compra_futura_{luz['serie_id']}", raiz=self.dialogo(pagina))
        self.assertIn("Valor pendente", self.textos(pagina, linha))
        pagina.pop_dialog()
        self.ir_para(pagina, "2026-10")
        self.clicar(pagina, self.por_data(pagina, f"f1_excluir_compra_{self.luz_ids['2026-10']}"))
        texto = " ".join(self.textos(pagina, self.dialogo(pagina)))
        self.assertIn("Luz do sítio: Valor pendente na fatura de", texto)

    def test_inicio_mostra_valor_pendente_e_sem_pagamento_rapido(self):
        usuario = self.bia
        self.usuario = usuario
        self.popular_f1(usuario)
        agua = supercontas.criar_superconta(usuario, "Conta de água", 50.0, "2026-07-10")
        supercontas.adicionar_compra(agua, "Água", 80.0, "mensal", "2026-08", termino="2026-12", variavel=True)
        pagina, _ = self.abrir_app()
        self.entrar(pagina, "bia@sino.com", "senha5678")
        linhas = [c for c in self.todos(pagina) if isinstance(c, ft.Container)
                  and c.data in ("linha_conta", "linha_conta_empilhada")
                  and "Conta de água" in self.textos(pagina, c)]
        self.assertTrue(linhas)
        antes = self.consultar("SELECT COUNT(*) FROM pp_pagamentos")[0][0]
        for linha in linhas:
            self.assertIn("Valor pendente", self.textos(pagina, linha))
            # D1 (4.4): o botão abre só "Verificar valor pendente" -- nunca um pagamento de R$ 0,00.
            self.assertIsNone(self.por_data(pagina, "pagamento_bloqueado_valor_pendente", raiz=linha))
        botao = next(c for c, _ in percorrer_dialogo(linhas[0]) if isinstance(c, ft.IconButton)
                     and getattr(c.icon, "semantics_label", "").startswith("Marcar Conta de água"))
        self.clicar(pagina, botao)
        dialogo = self.dialogo(pagina)
        self.assertEqual(dialogo.data, "f1_dialogo_so_verificar")
        self.assertEqual([a.content for a in dialogo.actions], ["Cancelar", "Verificar valor pendente"])
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM pp_pagamentos")[0][0], antes)


class TestPreviaDaCompraVariavel(Base):
    """Obs. 15 / F1-03: a prévia de Adicionar/Detalhar não trata a variável como cobranças de mesmo valor."""

    def test_previa_e_efeito(self):
        for modo in ("adicionar", "detalhar"):
            with self.subTest(modo=modo):
                pagina = self.abrir()
                self.abrir_formulario(pagina, modo)
                self.configurar_tipo(pagina, "mensal")
                self.clicar(pagina, self.por_data(pagina, "f1_comportamento_variavel"))
                self.digitar(pagina, self.por_data(pagina, "f1_valor_compra"), "80,00")
                previa = " ".join(self.textos(pagina, self.por_data(pagina, "f1_previa_parcelas")))
                efeito = " ".join(self.textos(pagina, self.por_data(pagina, "f1_efeito_na_fatura")))
                self.assertIn("Valor variável", previa)
                self.assertIn("“Valor pendente”", previa)
                self.assertNotIn("Soma no período", previa)
                self.assertNotIn("R$ 80,00 por mês", previa)
                self.assertIn("a compra entra com “Valor pendente”", efeito)
                self.assertNotIn("entra na previsão", efeito)
                self.configurar_tipo(pagina, "mensal")
                self.clicar(pagina, self.por_data(pagina, "f1_comportamento_fixo"))  # fixo: como antes
                previa = " ".join(self.textos(pagina, self.por_data(pagina, "f1_previa_parcelas")))
                self.assertIn("R$ 80,00 por mês", previa)
                self.tearDown()
                self.setUp()


class TestDigitacaoDoValor(BaseVariavel):
    """Obs. 15.4: ao focar, o texto é selecionado (digitar substitui); ao sair, o formato do Sino."""

    def focar_e_sair(self, pagina, campo, texto):
        campo.on_focus(main_evento_(pagina, campo))
        selecao = campo.selection
        self.digitar(pagina, campo, texto)
        campo.on_blur(main_evento_(pagina, campo))
        return selecao

    def test_selecao_ao_focar_e_formato_ao_sair(self):
        pagina = self.abrir()
        self.abrir_edicao(pagina, self.mercado)
        campo = self.com_data(pagina, "f1_valor_edicao_compra")
        selecao = self.focar_e_sair(pagina, campo, "500")
        self.assertEqual((selecao.base_offset, selecao.extent_offset), (0, len("400,00")))
        self.assertEqual(campo.value, "500,00")
        for digitado, esperado in (("1234,5", "1.234,50"), ("0,99", "0,99"), ("1000000", "1.000.000,00"),
                                   ("R$ 75,10", "75,10"), ("abc", "abc"), ("", "")):
            with self.subTest(digitado=digitado):
                self.focar_e_sair(pagina, campo, digitado)
                self.assertEqual(campo.value, esperado)

    def test_salvar_e_reabrir(self):
        pagina = self.abrir()
        self.abrir_edicao(pagina, self.mercado)
        campo = self.com_data(pagina, "f1_valor_edicao_compra")
        self.focar_e_sair(pagina, campo, "650")  # cabe no total informado (800) da fatura
        self.assertEqual(campo.value, "650,00")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_edicao_compra"))
        self.assertEqual(supercontas.obter_lancamento(self.mercado)["valor"], 650.0)
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Entendi"))  # "Alteração salva" -> Detalhes
        self.abrir_edicao(pagina, self.mercado)
        self.assertEqual(self.com_data(pagina, "f1_valor_edicao_compra").value, "650,00")

    def test_campos_de_valor_da_f1_com_o_mesmo_comportamento(self):
        pagina = self.abrir()
        self.abrir_formulario(pagina)
        campo = self.por_data(pagina, "f1_valor_compra")
        self.assertIsNotNone(campo.on_focus)
        self.focar_e_sair(pagina, campo, "350")
        self.assertEqual(campo.value, "350,00")
        self.clicar(pagina, self.por_data(pagina, "f1_cancelar_compra"))
        self.clicar(pagina, self.por_data(pagina, "f1_editar_superconta"))
        sup = self.com_data(pagina, "f1_valor_edicao_superconta")
        self.focar_e_sair(pagina, sup, "900")
        self.assertEqual(sup.value, "900,00")

    def test_pendente_vazio_continua_pendente(self):
        pagina = self.abrir()
        self.ir_para(pagina, "2026-10")
        self.clicar(pagina, self.por_data(pagina, f"f1_editar_compra_{self.luz_ids['2026-10']}"))
        campo = self.com_data(pagina, "f1_valor_edicao_compra")
        self.focar_e_sair(pagina, campo, "")
        self.digitar(pagina, self.com_data(pagina, "f1_descricao_edicao_compra"), "medidor 2")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_edicao_compra"))
        dialogo = self.por_data(pagina, "f1_dialogo_escopo_compra", raiz=self.dialogo(pagina))
        self.clicar(pagina, self.botao(pagina, "Somente este mês", raiz=dialogo))
        self.assertEqual(self.valores_da_luz()["2026-10"], "pendente")

    def test_pendente_aceita_zero(self):
        pagina = self.abrir()
        self.ir_para(pagina, "2026-11")
        self.clicar(pagina, self.por_data(pagina, f"f1_editar_compra_{self.luz_ids['2026-11']}"))
        campo = self.com_data(pagina, "f1_valor_edicao_compra")
        self.focar_e_sair(pagina, campo, "0,00")
        self.assertEqual(campo.value, "0,00")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_edicao_compra"))
        self.assertEqual(self.valores_da_luz()["2026-11"], 0.0)


def main_evento_(pagina, controle):
    from test_tela_principal import Evento
    return Evento(pagina, controle)


class TestObservacao13InfoDentroDaCategoria(Base):
    def conferir(self, pagina, recuo):
        pilha = self.com_data(pagina, "f1_categoria_com_info")
        self.assertIsInstance(pilha, ft.Stack)
        seletor, camada = pilha.controls
        self.assertIsInstance(seletor.controls[0], ft.Dropdown)
        self.assertTrue(seletor.controls[0].expand)          # o seletor ocupa a largura toda
        self.assertEqual((camada.right, camada.top, camada.bottom), (recuo, 0, 0))
        botao = camada.content
        self.assertEqual(botao.data, "f1_info_categoria")
        self.assertTrue(botao.icon.semantics_label.startswith("Sobre "))
        abertos = len(pagina.dialogos)
        self.clicar(pagina, botao)
        self.assertIsInstance(pagina.dialogos[-1], ft.SnackBar)
        self.assertEqual(len(pagina.dialogos), abertos + 1)

    def test_adicionar_e_detalhar(self):
        for modo in ("adicionar", "detalhar"):
            with self.subTest(modo=modo):
                pagina = self.abrir()
                self.abrir_formulario(pagina, modo)
                self.conferir(pagina, 40)
                self.assertEqual(self.por_data(pagina, "f1_categoria_compra").value, "")  # não mudou
                self.tearDown()
                self.setUp()

    def test_editar_compra(self):
        pagina = self.abrir()
        self.abrir_edicao(pagina, self.mercado)
        self.conferir(pagina, 80)


class TestObservacao14Calendario(Base):
    def test_limite_e_hoje_quando_o_calendario_abre(self):
        pagina = self.abrir()
        self.abrir_formulario(pagina)
        seletor = [o for o in pagina.overlay if isinstance(o, ft.DatePicker)][-1]
        amanha = main.date.today() + timedelta(days=1)
        with mock.patch.object(main.date, "hoje", amanha):
            self.clicar(pagina, self.com_data(pagina, "f1_escolher_data_da_compra"))
        ultimo = seletor.last_date.date() if hasattr(seletor.last_date, "date") else seletor.last_date
        self.assertEqual(ultimo, amanha)
        self.assertLess(seletor.first_date.year if seletor.first_date else 0, amanha.year)  # anteriores disponíveis


if __name__ == "__main__":
    unittest.main()
