"""
F1 EXPERIMENTAL (B2) — supercontas: camada de dados sobre a Sino 6.11.

Porte dos testes de dados do protótipo de 26/10/2026 (os que dependem das
consultas de Início, Ver status e Gráfico ficam para a B4; os do pagamento
próprio da fatura deixam de existir) e testes novos para as decisões da
autora de 02/11/2026: parcelamento pelo valor total, descrição da superconta,
coerência com os pagamentos parciais oficiais (decisão 4), edição por
competência (decisão 5), exclusão por competência (decisão 6) e hierarquia /
conversões garantidas no banco.

Hoje fixo: 15/09/2026. Superconta de referência: "Cartão do Nubank", vence
dia 20, fatura de setembro com valor inicial de R$ 800,00.
"""

import os
import sqlite3
import tempfile
import unittest

from apoio_banco import TesteComBancoTemporario, db

import pagamentos
import supercontas


def criar_lancamento_prototipo(superconta_id, nome, valor, tipo, primeira, **extra):
    """Criação como os cenários do protótipo a montavam: "detalhar" sem confirmação podia deixar
    compras acima do total. Pela F1-07/D4 (13/11/2026) nenhuma operação manual produz mais esse estado
    (Detalhar recusa, sem gravar nada; ver test_f1_d1d7). Ele só nasce de uma ocorrência GERADA depois
    (D4, 7.2) -- testada pelo caminho real em test_f1_d1d7. Os cenários antigos que precisam do estado
    o recebem aqui como PREPARAÇÃO: a compra entra e os totais informados de antes são restaurados,
    exatamente o que a geração automática deixa (compras acima do total, total intacto).
    `exigir_que_caiba=True` (cenários que testam a recusa): sem a preparação, a recusa chega ao teste."""
    exigir = extra.pop("exigir_que_caiba", None)
    if extra.get("modo", "detalhar") != "detalhar" or exigir:
        return supercontas.criar_lancamento(superconta_id, nome, valor, tipo, primeira, **extra)
    try:
        return supercontas.criar_lancamento(superconta_id, nome, valor, tipo, primeira, **extra)
    except supercontas.DetalhamentoAcimaDoDisponivelError:
        return preparar_excedente_gerado(superconta_id, nome, valor, tipo, primeira, **extra)


def preparar_excedente_gerado(superconta_id, nome, valor, tipo, primeira, **extra):
    """PREPARAÇÃO de teste (não é operação do Sino): o estado de uma ocorrência gerada depois acima do
    total informado (D4, 7.2) -- a compra fica na competência e o total informado não muda."""
    conexao = db.conectar()
    totais = conexao.execute("SELECT competencia, total_informado FROM f1_faturas WHERE superconta_id = ? "
                             "AND total_informado IS NOT NULL", (superconta_id,)).fetchall()
    conexao.close()
    extra["modo"] = "adicionar"
    primeira_id = supercontas.criar_lancamento(superconta_id, nome, valor, tipo, primeira, **extra)
    conexao = db.conectar()
    with conexao:
        for competencia, total in totais:
            conexao.execute("UPDATE f1_faturas SET total_informado = ? WHERE superconta_id = ? AND competencia = ?",
                            (total, superconta_id, competencia))
    conexao.close()
    supercontas.sincronizar(superconta_id)
    return primeira_id


class TesteSupercontas(TesteComBancoTemporario):
    def setUp(self):
        super().setUp()
        supercontas.garantir_tabelas()
        self.usuario = self.criar_usuario()
        db.inicializar_categorias_padrao(self.usuario)
        self.cat = {c["nome"]: c["id"] for c in db.listar_categorias(self.usuario)}
        self.nubank = supercontas.criar_superconta(self.usuario, "Cartão do Nubank", 800.0, "2026-09-20")

    # ------------------------------------------------------------------
    def fatura(self, competencia="2026-09", superconta_id=None):
        return supercontas.obter_fatura(superconta_id or self.nubank, competencia)

    def conta_da_fatura(self, competencia="2026-09"):
        return self.fatura(competencia)["conta_id"]

    def valores(self, competencia="2026-09"):
        f = self.fatura(competencia)
        return f["total"], f["detalhado"], f["nao_detalhado"]

    def lancar(self, nome, valor, tipo="unica", primeira="2026-09", categoria=None, **extra):
        # F1-07/D4: "detalhar" que não cabe é recusado sem gravar nada. Estes testes do protótipo montam
        # de propósito faturas com compras acima do total -- o estado que só uma ocorrência gerada depois
        # produz (D4, 7.2) --, recebido por preparação (criar_lancamento_prototipo).
        return criar_lancamento_prototipo(self.nubank, nome, valor, tipo, primeira,
                                          categoria_id=self.cat[categoria] if categoria else None, **extra)

    def competencias(self):
        return supercontas.competencias_com_fatura(self.nubank)

    def vencimentos(self):
        return dict(self.consultar(
            "SELECT ff.competencia, c.data_vencimento FROM f1_faturas ff JOIN contas c ON c.id = ff.conta_id "
            "WHERE ff.superconta_id = ? ORDER BY 1", (self.nubank,)))

    def registros_de_pagamento(self, conta_id=None):
        if conta_id is None:
            return self.consultar("SELECT COUNT(*) FROM pp_pagamentos")[0][0]
        return self.consultar("SELECT COUNT(*) FROM pp_pagamentos WHERE conta_id = ?", (conta_id,))[0][0]

    def pagar_parcial(self, competencia, reais):
        pagamentos.registrar_pagamento_parcial(self.conta_da_fatura(competencia), int(round(reais * 100)))


# ======================================================================
#  Porte do protótipo de 26/10
# ======================================================================
class TestFaturasEValores(TesteSupercontas):
    def test_superconta_nova_tem_so_a_fatura_informada(self):
        self.assertEqual(self.valores(), (800.0, 0.0, 800.0))
        self.assertEqual(self.competencias(), ["2026-09"])
        f = self.fatura()
        self.assertFalse(f["estimativa"])
        self.assertEqual((f["data_vencimento"], f["status"], f["total_pago"], f["saldo_devedor"]),
                         ("2026-09-20", "pendente", 0.0, 800.0))

    def test_superconta_nao_cria_cobrancas_so_por_existir(self):
        supercontas.gerar_e_sincronizar(self.usuario, "2027-12")
        self.assertEqual(self.competencias(), ["2026-09"])
        self.assertFalse(self.fatura("2026-10")["existe"])

    def test_exemplo_da_especificacao(self):
        self.lancar("Mercado", 400.0, categoria="Moradia")
        self.lancar("Roupas", 200.0, categoria="Beleza")
        self.assertEqual(self.valores(), (800.0, 600.0, 200.0))  # detalhar não aumenta o total

    def test_despesa_nao_detalhada_e_residuo(self):
        self.lancar("Mercado", 400.0, categoria="Moradia")
        self.lancar("Compra não detalhada", 100.0, nao_detalhado=True)
        f = self.fatura()
        self.assertEqual((f["total"], f["detalhado"], f["nao_detalhado"], f["despesas_nao_detalhadas"], f["residuo"]),
                         (800.0, 400.0, 400.0, 100.0, 300.0))

    def test_nao_detalhado_continua_com_saldo_zero(self):
        self.lancar("Mercado", 800.0)
        f = self.fatura()
        self.assertEqual((f["total"], f["nao_detalhado"], f["pendente_conciliacao"]), (800.0, 0.0, False))

    def test_definir_total_nunca_abaixo_dos_lancamentos(self):
        self.lancar("Mercado", 400.0)
        self.lancar("Outra", 100.0, nao_detalhado=True)
        with self.assertRaises(supercontas.TotalMenorQueLancamentosError) as erro:
            supercontas.definir_total(self.nubank, "2026-09", 450.0)
        self.assertEqual(erro.exception.lancamentos, 500.0)
        supercontas.definir_total(self.nubank, "2026-09", 500.0)
        self.assertEqual(self.valores(), (500.0, 400.0, 100.0))

    def test_definir_total_em_mes_sem_fatura_cria_a_fatura(self):
        supercontas.definir_total(self.nubank, "2026-11", 300.0)
        f = self.fatura("2026-11")
        self.assertTrue(f["existe"])
        self.assertEqual((f["total"], f["estimativa"], f["data_vencimento"]), (300.0, False, "2026-11-20"))

    def test_nao_detalhado_editavel_mas_nao_abaixo_das_despesas(self):
        self.lancar("Mercado", 400.0)
        self.lancar("Compra", 100.0, nao_detalhado=True)
        with self.assertRaises(supercontas.NaoDetalhadoMenorQueDespesasError):
            supercontas.definir_nao_detalhado(self.nubank, "2026-09", 50.0)
        self.assertEqual(supercontas.definir_nao_detalhado(self.nubank, "2026-09", 100.0), 500.0)
        self.assertEqual(self.fatura()["residuo"], 0.0)

    def test_centavos_sem_erro_de_arredondamento(self):
        supercontas.definir_total(self.nubank, "2026-09", 0.3)
        self.lancar("a", 0.1)
        self.lancar("b", 0.2)
        f = self.fatura()
        self.assertEqual((f["total"], f["detalhado"], f["nao_detalhado"], f["excedente"]), (0.3, 0.3, 0.0, 0.0))

    def test_vencimento_herdado_e_ajustado_ao_fim_do_mes(self):
        sc = supercontas.criar_superconta(self.usuario, "Cartão 31", 100.0, "2026-08-31")
        conta = supercontas.criar_lancamento(sc, "Assinatura", 10.0, "mensal", "2026-09")
        self.assertEqual(self.conta(conta)["data_vencimento"], "2026-09-30")
        self.assertEqual(supercontas.obter_fatura(sc, "2027-02")["data_vencimento"], "2027-02-28")

    def test_nome_vale_para_todas_as_faturas(self):
        self.lancar("Parcelado", 300.0, "parcelada", "2026-10", parcelas=3)
        supercontas.editar_superconta(self.nubank, "2026-09", "Nubank")
        nomes = {n for (n,) in self.consultar(
            "SELECT c.nome FROM f1_faturas ff JOIN contas c ON c.id = ff.conta_id")}
        self.assertEqual(nomes, {"Nubank"})


class TestRecorrenciasEParcelas(TesteSupercontas):
    def test_parcelada_distribui_nas_faturas_seguintes(self):
        conta = self.lancar("Geladeira", 600.0, "parcelada", "2026-10", categoria="Moradia",
                            data_compra="2026-09-02", parcelas=3)
        self.assertEqual(self.competencias(), ["2026-09", "2026-10", "2026-11", "2026-12"])
        for comp, parcela in (("2026-10", (1, 3)), ("2026-11", (2, 3)), ("2026-12", (3, 3))):
            f = self.fatura(comp)
            self.assertEqual((f["total"], f["estimativa"]), (200.0, True), comp)
            self.assertEqual(f["lancamentos"][0]["parcela"], parcela)
            self.assertEqual(f["data_vencimento"], f"{comp}-20")  # vencimento herdado
        self.assertEqual(self.fatura("2026-09")["detalhado"], 0.0)  # a data da compra não decide a fatura
        l = supercontas.obter_lancamento(conta)
        self.assertEqual((l["tipo"], l["data_compra"], l["primeira_competencia"]), ("parcelada", "2026-09-02", "2026-10"))
        self.assertFalse(self.fatura("2027-01")["existe"])

    def test_mensal_sem_termino_e_gerada_sob_demanda(self):
        self.lancar("Assinaturas", 40.0, "mensal", "2026-09", categoria="Assinaturas")
        self.assertEqual(len(self.competencias()), 13)  # horizonte inicial do Sino: âncora + 12 meses
        supercontas.gerar_e_sincronizar(self.usuario, "2027-12")
        self.assertIn("2027-12", self.competencias())
        self.assertEqual(self.fatura("2027-12")["total"], 40.0)
        self.assertEqual(self.valores(), (800.0, 40.0, 760.0))

    def test_anual_so_no_mes_da_ancora(self):
        self.lancar("Anuidade", 120.0, "anual", "2026-11", termino="2028-11", nao_detalhado=True)
        self.assertEqual(self.competencias(), ["2026-09", "2026-11", "2027-11", "2028-11"])
        f = self.fatura("2027-11")
        self.assertEqual((f["nao_detalhado"], f["despesas_nao_detalhadas"]), (120.0, 120.0))

    def test_faturas_futuras_com_valores_diferentes(self):
        self.lancar("Assinaturas", 40.0, "mensal", "2026-10", termino="2026-12")
        self.lancar("Geladeira", 400.0, "parcelada", "2026-11", parcelas=2)
        self.lancar("Presente", 75.0, "unica", "2026-12")
        totais = [self.fatura(c)["total"] for c in ("2026-10", "2026-11", "2026-12", "2027-01")]
        self.assertEqual(totais, [40.0, 240.0, 315.0, 0])

    def test_estimativa_nunca_copia_o_total_anterior(self):
        self.lancar("Assinaturas", 40.0, "mensal", "2026-09", termino="2026-10")
        self.assertEqual(self.fatura("2026-10")["total"], 40.0)  # não 800 da fatura anterior
        self.assertTrue(self.fatura("2026-10")["estimativa"])

    def test_editar_somente_este_mes(self):
        primeira = self.lancar("Assinaturas", 40.0, "mensal", "2026-10", termino="2026-12")
        id_nov = self.fatura("2026-11")["lancamentos"][0]["id"]
        supercontas.editar_lancamento(id_nov, "somente", "Assinaturas", 45.0)
        self.assertEqual([self.fatura(c)["total"] for c in ("2026-10", "2026-11", "2026-12")], [40.0, 45.0, 40.0])
        self.assertEqual(self.conta(primeira)["valor"], 40.0)

    def test_editar_este_mes_em_diante_nao_muda_o_passado(self):
        self.lancar("Assinaturas", 40.0, "mensal", "2026-09", termino="2026-12", categoria="Assinaturas")
        id_nov = self.fatura("2026-11")["lancamentos"][0]["id"]
        supercontas.editar_lancamento(id_nov, "em_diante", "Streaming+", 55.0, self.cat["Lazer"])
        valores = [(self.fatura(c)["lancamentos"][0]["nome"], self.fatura(c)["lancamentos"][0]["valor"],
                    self.fatura(c)["lancamentos"][0]["categoria_id"])
                   for c in ("2026-09", "2026-10", "2026-11", "2026-12")]
        self.assertEqual(valores, [("Assinaturas", 40.0, self.cat["Assinaturas"]), ("Assinaturas", 40.0, self.cat["Assinaturas"]),
                                   ("Streaming+", 55.0, self.cat["Lazer"]), ("Streaming+", 55.0, self.cat["Lazer"])])

    def test_editar_uma_despesa_nao_detalhada_nao_mexe_nas_outras(self):
        a = self.lancar("Loja A", 50.0, nao_detalhado=True)
        b = self.lancar("Loja B", 60.0, "parcelada", "2026-09", parcelas=2, nao_detalhado=True)
        supercontas.editar_lancamento(a, "somente", "Loja A", 60.0)
        self.assertEqual(self.conta(b)["valor"], 30.0)
        self.assertEqual(self.fatura()["despesas_nao_detalhadas"], 90.0)

    def test_excluir_em_diante_remove_as_parcelas_futuras(self):
        self.lancar("Geladeira", 600.0, "parcelada", "2026-10", parcelas=3)
        id_nov = self.fatura("2026-11")["lancamentos"][0]["id"]
        supercontas.excluir_lancamento(id_nov, "em_diante")
        self.assertEqual(self.competencias(), ["2026-09", "2026-10"])  # estimativas vazias somem
        self.assertEqual(self.fatura("2026-10")["total"], 200.0)

    def test_excluir_somente_este_mes(self):
        """F1-14: parcela não se exclui sozinha (no protótipo, 3/3 virava 2/2)."""
        self.lancar("Geladeira", 600.0, "parcelada", "2026-10", parcelas=3)
        id_nov = self.fatura("2026-11")["lancamentos"][0]["id"]
        antes = self.consultar("SELECT * FROM contas ORDER BY id")
        with self.assertRaises(supercontas.ParcelaNaoExcluivelError):
            supercontas.excluir_lancamento(id_nov, "somente")
        self.assertEqual(self.consultar("SELECT * FROM contas ORDER BY id"), antes)
        self.assertEqual(self.fatura("2026-12")["lancamentos"][0]["parcela"], (3, 3))

    def test_excluir_em_fatura_informada_mantem_a_fatura(self):
        supercontas.definir_total(self.nubank, "2026-11", 500.0)
        conta = self.lancar("Única", 100.0, "unica", "2026-11")
        supercontas.excluir_lancamento(conta)
        self.assertEqual(self.fatura("2026-11")["total"], 500.0)
        self.assertEqual(self.fatura("2026-11")["nao_detalhado"], 500.0)

    def test_encerrar_recorrencia(self):
        self.lancar("Assinaturas", 40.0, "mensal", "2026-09")
        id_out = self.fatura("2026-10")["lancamentos"][0]["id"]
        supercontas.encerrar_lancamento(id_out)
        self.assertEqual(self.competencias(), ["2026-09", "2026-10"])
        supercontas.gerar_e_sincronizar(self.usuario, "2027-12")
        self.assertEqual(self.competencias(), ["2026-09", "2026-10"])

    def test_validacoes(self):
        for argumentos in (("x", 0, "unica"), ("x", -1, "unica"), ("x", 10.0, "semanal"),
                           ("x", 10.0, "parcelada"), ("x", 10.0, "parcelada", {"parcelas": 1}),
                           ("x", 10.0, "parcelada", {"parcelas": 37}), ("x", 10.0, "parcelada", {"parcelas": True}),
                           ("x", 10.0, "unica", {"parcelas": 3}), ("x", 10.0, "unica", {"termino": "2026-12"}),
                           ("x", 10.0, "mensal", {"termino": "2026-08"}), ("x", 10.0, "mensal", {"termino": "2026-13"}),
                           ("x", 10.0, "unica", {"data_compra": "02/09/2026"}),
                           ("x", 10.0, "unica", {"data_compra": "2026-02-30"})):
            extra = argumentos[3] if len(argumentos) > 3 else {}
            with self.subTest(argumentos=argumentos), self.assertRaises(supercontas.ValorInvalidoError):
                self.lancar(*argumentos[:3], **extra)
        with self.assertRaises(supercontas.ValorInvalidoError):
            self.lancar("x", 10.0, primeira="2026-9")
        with self.assertRaises(db.LimiteDeCaracteresError):
            self.lancar("x" * 31, 10.0)
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM series_recorrencia")[0][0], 0)
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_lancamentos")[0][0], 0)


class TestSimulacaoEExcedente(TesteSupercontas):
    def estado(self):
        return self.consultar("SELECT id, valor, status FROM contas ORDER BY id")

    def test_simulacao_nao_grava_e_mostra_o_excedente(self):
        self.lancar("Roupas", 500.0)
        self.lancar("Farmácia", 200.0)
        antes = self.estado()
        with self.assertRaises(supercontas.DetalhamentoAcimaDoDisponivelError):  # D4: não grava nem na simulação
            supercontas.simular(self.nubank, lambda: supercontas.detalhar_compra(self.nubank, "Mercado", 150.0,
                                                                                 "unica", "2026-09"))
        self.assertEqual(self.estado(), antes)
        efeitos = supercontas.simular(self.nubank, lambda: supercontas.detalhar_compra(self.nubank, "Mercado", 100.0,
                                                                                       "unica", "2026-09"))
        self.assertEqual(self.estado(), antes)
        self.assertEqual(len(efeitos), 1)
        e = efeitos[0]
        self.assertEqual((e["competencia"], e["antes"], e["depois"], e["informado"], e["excedente_depois"], e["novas"]),
                         ("2026-09", 700.0, 800.0, 800.0, 0, 1))

    def test_simulacao_restaura_o_banco_e_apaga_a_copia(self):
        origem = db.NOME_DO_BANCO
        pastas = set(os.listdir(tempfile.gettempdir()))
        with self.assertRaises(supercontas.ValorInvalidoError):
            supercontas.simular(self.nubank, lambda: self.lancar("x", 0))
        self.assertEqual(db.NOME_DO_BANCO, origem)
        self.assertFalse([p for p in set(os.listdir(tempfile.gettempdir())) - pastas
                          if p.startswith("sino_f1_simulacao_")])

    def test_simulacao_de_parcelas_aponta_a_fatura_sem_espaco(self):
        # D4: detalhar que não cabe é recusado também na simulação, com a fatura que não comporta.
        supercontas.definir_total(self.nubank, "2026-11", 100.0)
        antes = self.estado()
        with self.assertRaises(supercontas.DetalhamentoAcimaDoDisponivelError) as erro:
            supercontas.simular(self.nubank, lambda: supercontas.detalhar_compra(
                self.nubank, "TV", 450.0, "parcelada", "2026-10", parcelas=3))
        self.assertEqual([f["competencia"] for f in erro.exception.faturas], ["2026-11"])
        self.assertEqual(self.estado(), antes)
        efeitos = supercontas.simular(self.nubank, lambda: supercontas.adicionar_compra(
            self.nubank, "TV", 450.0, "parcelada", "2026-10", parcelas=3))
        self.assertEqual([e["competencia"] for e in efeitos], ["2026-10", "2026-11", "2026-12"])
        self.assertEqual([e["excedente_depois"] for e in efeitos], [0, 0, 0])

    def test_acrescentar_a_diferenca(self):
        self.lancar("Roupas", 500.0)
        self.lancar("Farmácia", 200.0)
        self.lancar("Mercado", 150.0)  # gravado sem confirmação: a fatura fica com excedente visível
        f = self.fatura()
        self.assertEqual((f["total"], f["excedente"], f["nao_detalhado"], f["residuo"]), (800.0, 50.0, 0.0, 0.0))
        supercontas.editar_superconta(self.nubank, "2026-09", "Cartão do Nubank", total=850.0)  # D4: total revisado explicitamente
        f = self.fatura()
        self.assertEqual((f["total"], f["excedente"], f["nao_detalhado"]), (850.0, 0.0, 0.0))

    def test_simulacao_da_exclusao_conta_as_cobrancas_removidas(self):
        self.lancar("Geladeira", 800.0, "parcelada", "2026-10", parcelas=4)
        id_out = self.fatura("2026-10")["lancamentos"][0]["id"]
        efeitos = supercontas.simular(self.nubank, lambda: supercontas.excluir_lancamento(id_out, "em_diante"))
        self.assertEqual(sum(e["removidas"] for e in efeitos), 4)
        self.assertEqual(len(self.competencias()), 5)  # nada mudou de verdade


class TestConciliacaoPendente(TesteSupercontas):
    """Situação 9 (decisão 9): fatura com total informado (R$ 100,00) e
    lançamentos acima dele (R$ 150,00). Valores originais ficam; a fatura fica
    pendente de conciliação até acrescentar a diferença ou rever as compras."""

    def setUp(self):
        super().setUp()
        supercontas.definir_total(self.nubank, "2026-11", 100.0)
        self.show = self.lancar("Show", 150.0, "unica", "2026-11", categoria="Lazer")

    def test_valores_originais_preservados_e_identificados(self):
        f = self.fatura("2026-11")
        self.assertEqual((f["total_informado"], f["total_lancamentos"], f["excedente"], f["pendente_conciliacao"]),
                         (100.0, 150.0, 50.0, True))
        self.assertEqual(self.conta(f["conta_id"])["valor"], 100.0)  # o total não aumentou sozinho
        self.assertFalse(self.fatura("2026-09")["pendente_conciliacao"])

    def test_faturas_pendentes_no_periodo(self):
        pendentes = supercontas.faturas_pendentes_de_conciliacao(self.usuario, "2026-11-01", "2026-11-30")
        self.assertEqual(pendentes, [{"superconta_id": self.nubank, "nome": "Cartão do Nubank",
                                      "competencia": "2026-11", "total_informado": 100.0, "lancamentos": 150.0,
                                      "excedente": 50.0}])
        self.assertEqual(len(supercontas.faturas_pendentes_de_conciliacao(self.usuario, "2026-01-01", "2026-12-31")), 1)
        self.assertEqual(supercontas.faturas_pendentes_de_conciliacao(self.usuario, "2026-09-01", "2026-10-31"), [])

    def test_usar_estimativa_e_recusado(self):
        with self.assertRaises(supercontas.FaturaPendenteDeConciliacaoError):
            supercontas.remover_total(self.nubank, "2026-11")
        self.assertEqual(self.fatura("2026-11")["total_informado"], 100.0)

    def test_consulta_e_correcao_continuam(self):
        self.assertEqual(supercontas.obter_lancamento(self.show)["valor"], 150.0)
        supercontas.editar_lancamento(self.show, "somente", "Show", 90.0, self.cat["Lazer"])
        f = self.fatura("2026-11")
        self.assertEqual((f["pendente_conciliacao"], f["total"], f["nao_detalhado"]), (False, 100.0, 10.0))

    def test_revisar_o_total_resolve(self):  # D4: sem "Acrescentar"; o total é revisado em Editar superconta
        supercontas.editar_superconta(self.nubank, "2026-11", "Cartão do Nubank", total=150.0)  # D4: total revisado explicitamente
        f = self.fatura("2026-11")
        self.assertEqual((f["pendente_conciliacao"], f["total"]), (False, 150.0))

    def test_informar_total_suficiente_resolve(self):
        supercontas.definir_total(self.nubank, "2026-11", 200.0)
        f = self.fatura("2026-11")
        self.assertEqual((f["pendente_conciliacao"], f["nao_detalhado"]), (False, 50.0))

    def test_excluir_o_lancamento_resolve(self):
        supercontas.excluir_lancamento(self.show)
        self.assertFalse(self.fatura("2026-11")["pendente_conciliacao"])


class TestExclusaoEIntegridade(TesteSupercontas):
    def test_excluir_usuario_apaga_tudo(self):
        self.lancar("Assinaturas", 40.0, "mensal", "2026-09")
        self.lancar("Compra", 10.0, nao_detalhado=True)
        self.pagar_parcial("2026-09", 100.0)
        db.excluir_usuario(db.conferir_senha_para_exclusao(self.usuario, "senha123"))
        for tabela in ("contas", "pp_pagamentos", "f1_supercontas", "f1_faturas", "f1_lancamentos",
                       "f1_lancamentos_series"):
            self.assertEqual(self.consultar(f"SELECT COUNT(*) FROM {tabela}")[0][0], 0, tabela)

    def test_excluir_categoria(self):
        # E2 (D03): a superconta só tem a categoria da modalidade; uma superconta legada com outra categoria
        # (gravada direto, como antes da E2) fica sem ela, e a rotina das categorias padrão a corrige.
        self.executar("UPDATE f1_supercontas SET categoria_id = ? WHERE id = ?", (self.cat["Moradia"], self.nubank))
        conta = self.lancar("Mercado", 400.0, categoria="Moradia")
        db.excluir_categoria(self.usuario, self.cat["Moradia"])
        self.assertIsNone(self.conta(conta)["categoria_id"])
        self.assertIsNone(supercontas.obter_superconta(self.nubank)["categoria_id"])
        self.assertEqual(self.valores(), (800.0, 400.0, 400.0))
        db.garantir_categorias_padrao()
        self.assertEqual(supercontas.obter_superconta(self.nubank)["categoria_id"], self.cat["Cartão de crédito"])

    def test_integridade_e_schema_oficial(self):
        self.lancar("Geladeira", 600.0, "parcelada", "2026-10", parcelas=3)
        self.lancar("Compra", 10.0, nao_detalhado=True)
        self.pagar_parcial("2026-09", 50.0)
        self.assertEqual(self.consultar("PRAGMA foreign_key_check"), [])
        self.assertEqual(self.consultar("PRAGMA integrity_check"), [("ok",)])
        self.assertEqual(self.consultar("PRAGMA user_version")[0][0], 14)  # F1-01: v12; F1 À Vista: v13; 6.16: v14
        self.assertTrue(db.validar_schema_atual(self.caminho_banco)["ok"])

    def test_garantir_tabelas_e_idempotente(self):
        supercontas.garantir_tabelas()
        self.assertEqual(self.valores(), (800.0, 0.0, 800.0))

    def test_banco_do_prototipo_anterior_e_recusado(self):
        """F1-01: tabelas f1_* de protótipos (fora da migração formal) num banco v11 são recusadas pela
        migração v12, sem gravar nada; um banco v12 com f1_faturas alterada não passa na validação."""
        conexao = sqlite3.connect(self.caminho_banco)
        conexao.executescript("PRAGMA foreign_keys = OFF; ALTER TABLE f1_faturas ADD COLUMN valor_pago REAL;")
        conexao.close()
        self.assertFalse(db.validar_schema_atual(self.caminho_banco)["ok"])
        with self.assertRaises(db.SchemaV12IncompativelError):
            db.migrar_schema_v12(self.caminho_banco)

    def test_lancamento_inexistente(self):
        comum = db.criar_conta_unica(self.usuario, "Luz", 100.0, "2026-09-10")
        with self.assertRaises(supercontas.LancamentoNaoEncontradoError):
            supercontas.obter_lancamento(comum)
        self.assertIsNone(supercontas.fatura_da_conta(comum))
        self.assertEqual(supercontas.fatura_da_conta(self.conta_da_fatura()), (self.nubank, "2026-09"))

    def test_superconta_inexistente(self):
        with self.assertRaises(supercontas.SupercontaNaoEncontradaError):
            supercontas.criar_lancamento(9999, "x", 10.0, "unica", "2026-09")
        with self.assertRaises(supercontas.SupercontaNaoEncontradaError):
            supercontas.obter_superconta(9999)


class TestParcelasFuturas(TesteSupercontas):
    def test_parcelas_futuras_e_proximas_faturas(self):
        self.lancar("TV", 600.0, "parcelada", "2026-09", categoria="Moradia", parcelas=4)
        self.lancar("Assinaturas", 40.0, "mensal", "2026-10", termino="2026-10")
        f = self.fatura()
        self.assertEqual((f["parcelas_futuras"], f["valor_parcelas_futuras"], f["compras_com_parcelas_futuras"]),
                         (3, 450.0, 1))
        self.assertEqual([(p["competencia"], p["parcela"], p["valor"])
                          for p in supercontas.parcelas_futuras(self.nubank, "2026-09")],
                         [("2026-10", (2, 4), 150.0), ("2026-11", (3, 4), 150.0), ("2026-12", (4, 4), 150.0)])
        proximas = supercontas.proximas_faturas(self.nubank, "2026-09")
        self.assertEqual([(p["competencia"], p["total"], p["estimativa"]) for p in proximas],
                         [("2026-10", 190.0, True), ("2026-11", 150.0, True), ("2026-12", 150.0, True)])

    def test_sem_parcelas_futuras_os_valores_sao_zero(self):
        f = self.fatura()
        self.assertEqual((f["parcelas_futuras"], f["valor_parcelas_futuras"], f["compras_com_parcelas_futuras"]),
                         (0, 0.0, 0))
        self.lancar("TV", 300.0, "parcelada", "2026-09", parcelas=3)
        self.assertEqual(self.fatura("2026-11")["parcelas_futuras"], 0)


# ======================================================================
#  Decisões de 02/11/2026
# ======================================================================
class TestParcelamentoPeloValorTotal(TesteSupercontas):
    """Decisão 2: valor total da compra; diferença de centavos na primeira parcela; 2 a 36 parcelas."""

    def valores_das_parcelas(self, conta_id):
        serie = self.conta(conta_id)["serie_id"]
        return [v for (v,) in self.consultar("SELECT valor FROM contas WHERE serie_id = ? ORDER BY posicao", (serie,))]

    def test_divisao_com_diferenca_na_primeira(self):
        self.assertEqual(supercontas.dividir_em_parcelas(100.0, 3), [33.34, 33.33, 33.33])
        self.assertEqual(supercontas.dividir_em_parcelas(300.0, 3), [100.0, 100.0, 100.0])
        self.assertEqual(supercontas.dividir_em_parcelas(0.05, 2), [0.03, 0.02])
        self.assertEqual(supercontas.dividir_em_parcelas(1000.0, 36), [28.05] + [27.77] * 35)

    def test_exemplo_r_300_em_3_vezes_vencimento_10(self):
        sc = supercontas.criar_superconta(self.usuario, "Inter", 50.0, "2026-11-10")
        conta = supercontas.adicionar_compra(sc, "Fone", 300.0, "parcelada", "2026-11", parcelas=3)
        serie = self.conta(conta)["serie_id"]
        self.assertEqual(self.consultar("SELECT data_vencimento, valor FROM contas WHERE serie_id = ? ORDER BY posicao",
                                        (serie,)),
                         [("2026-11-10", 100.0), ("2026-12-10", 100.0), ("2027-01-10", 100.0)])

    def test_soma_das_parcelas_e_o_total_e_cada_uma_vai_para_a_sua_fatura(self):
        conta = self.lancar("Notebook", 1000.0, "parcelada", "2026-10", parcelas=3)
        self.assertEqual(self.valores_das_parcelas(conta), [333.34, 333.33, 333.33])
        self.assertEqual(round(sum(self.valores_das_parcelas(conta)), 2), 1000.0)
        self.assertEqual([self.fatura(c)["total"] for c in ("2026-10", "2026-11", "2026-12")],
                         [333.34, 333.33, 333.33])
        self.assertEqual(self.fatura("2026-09")["total"], 800.0)

    def test_primeira_parcela_nao_fica_editada_individualmente(self):
        conta = self.lancar("Notebook", 100.0, "parcelada", "2026-10", parcelas=3)
        self.assertEqual(self.consultar("SELECT editado_individualmente FROM contas WHERE id = ?", (conta,))[0][0], 0)
        self.assertEqual(self.consultar("SELECT valor FROM series_recorrencia")[0][0], 33.33)

    def test_limites_2_e_36(self):
        duas = self.lancar("A", 10.0, "parcelada", "2026-10", parcelas=2)
        trinta_e_seis = self.lancar("B", 360.0, "parcelada", "2026-10", parcelas=36)
        self.assertEqual(len(self.valores_das_parcelas(duas)), 2)
        self.assertEqual(len(self.valores_das_parcelas(trinta_e_seis)), 36)
        self.assertEqual(supercontas.obter_lancamento(trinta_e_seis)["parcela"], (1, 36))
        for parcelas in (0, 1, 37, 2.0):
            with self.subTest(parcelas=parcelas), self.assertRaises(supercontas.ValorInvalidoError):
                self.lancar("C", 100.0, "parcelada", "2026-10", parcelas=parcelas)

    def test_valor_total_insuficiente_para_as_parcelas(self):
        with self.assertRaises(supercontas.ValorInvalidoError):
            self.lancar("Chiclete", 0.02, "parcelada", "2026-10", parcelas=3)
        self.lancar("Chiclete", 0.03, "parcelada", "2026-10", parcelas=3)

    def test_editar_nome_sem_mudar_o_total(self):
        conta = self.lancar("TV", 300.0, "parcelada", "2026-10", parcelas=3)
        supercontas.editar_lancamento(conta, "em_diante", "TV 50\"", 300.0, self.cat["Moradia"])
        self.assertEqual(self.valores_das_parcelas(conta), [100.0, 100.0, 100.0])
        self.assertEqual({self.conta(c["id"])["nome"] for comp in ("2026-10", "2026-11", "2026-12")
                          for c in self.fatura(comp)["lancamentos"]}, {"TV 50\""})


class TestDescricaoEDataDaCompra(TesteSupercontas):
    def test_descricao_da_superconta(self):
        sc = supercontas.criar_superconta(self.usuario, "Inter", 100.0, "2026-09-10", descricao="  Gastos do Inter.  ")
        self.assertEqual(supercontas.obter_superconta(sc)["descricao"], "Gastos do Inter.")
        self.assertEqual(supercontas.obter_fatura(sc, "2026-09")["descricao"], "Gastos do Inter.")
        supercontas.editar_superconta(sc, "2026-09", "Inter", descricao="Outra")
        self.assertEqual(supercontas.obter_superconta(sc)["descricao"], "Outra")
        supercontas.editar_superconta(sc, "2026-09", "Inter", descricao="   ")
        self.assertIsNone(supercontas.obter_superconta(sc)["descricao"])

    def test_limite_da_descricao(self):
        with self.assertRaises(db.LimiteDeCaracteresError):
            supercontas.criar_superconta(self.usuario, "Inter", 100.0, "2026-09-10", descricao="x" * 251)
        supercontas.criar_superconta(self.usuario, "Inter", 100.0, "2026-09-10", descricao="x" * 250)  # 6.12: 250
        with self.assertRaises(db.LimiteDeCaracteresError):
            supercontas.editar_superconta(self.nubank, "2026-09", "Nubank", descricao="x" * 251)
        self.assertEqual(supercontas.obter_superconta(self.nubank)["nome"], "Cartão do Nubank")

    def test_criar_superconta_valida(self):
        for argumentos in (("Inter", 0, "2026-09-10"), ("Inter", 10.0, "2026-09-31"), ("Inter", 10.0, "10/09/2026")):
            with self.subTest(argumentos=argumentos), self.assertRaises(supercontas.ValorInvalidoError):
                supercontas.criar_superconta(self.usuario, *argumentos)
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_supercontas")[0][0], 1)

    def test_data_da_compra_opcional_e_editavel(self):
        unica = self.lancar("Mercado", 100.0)
        self.assertIsNone(supercontas.obter_lancamento(unica)["data_compra"])
        supercontas.editar_lancamento(unica, "somente", "Mercado", 100.0, data_compra="2026-09-03")
        self.assertEqual(supercontas.obter_lancamento(unica)["data_compra"], "2026-09-03")
        serie = self.lancar("TV", 300.0, "parcelada", "2026-10", parcelas=3, data_compra="2026-09-01")
        id_dez = self.fatura("2026-12")["lancamentos"][0]["id"]
        supercontas.editar_lancamento(id_dez, "somente", "TV", 300.0, data_compra=None)  # vale para a compra toda
        self.assertIsNone(supercontas.obter_lancamento(serie)["data_compra"])
        with self.assertRaises(supercontas.ValorInvalidoError):
            supercontas.editar_lancamento(unica, "somente", "Mercado", 100.0, data_compra="2026-09-31")
        self.assertEqual(supercontas.obter_lancamento(unica)["data_compra"], "2026-09-03")


class TestCoerenciaComPagamentosOficiais(TesteSupercontas):
    """Decisão 4 e "nunca abaixo do pago": a camada de dados não paga nada;
    só mantém total e status coerentes com os pagamentos parciais oficiais."""

    def test_pagar_uma_fatura_nao_paga_as_futuras(self):
        self.lancar("Assinaturas", 40.0, "mensal", "2026-09", termino="2026-11")
        self.assertTrue(db.marcar_conta_como_paga(self.conta_da_fatura()))
        self.assertEqual(self.fatura()["status"], "pago")
        self.assertEqual({self.fatura(c)["status"] for c in ("2026-10", "2026-11")}, {"pendente"})
        self.assertEqual(self.registros_de_pagamento(), 1)

    def test_compra_detalhada_em_fatura_quitada_nao_muda_o_total(self):
        db.marcar_conta_como_paga(self.conta_da_fatura())
        self.lancar("Mercado", 300.0)
        f = self.fatura()
        self.assertEqual((f["total"], f["status"], f["total_pago"], f["saldo_devedor"]), (800.0, "pago", 800.0, 0.0))

    def test_acrescimo_em_fatura_quitada_volta_a_pendente_com_pagamentos_preservados(self):
        self.lancar("Mercado", 800.0)
        db.marcar_conta_como_paga(self.conta_da_fatura())
        self.lancar("Extra", 50.0)
        self.assertTrue(self.fatura()["pendente_conciliacao"])
        self.assertEqual(self.fatura()["status"], "pago")  # nada muda sozinho
        supercontas.editar_superconta(self.nubank, "2026-09", "Cartão do Nubank", total=850.0)  # D4: total revisado explicitamente
        f = self.fatura()
        self.assertEqual((f["total"], f["status"], f["total_pago"], f["saldo_devedor"], f["data_pagamento"]),
                         (850.0, "pendente", 800.0, 50.0, None))
        situacao = pagamentos.obter_situacao(self.conta_da_fatura())
        self.assertEqual([(p["valor_centavos"], p["ativo"]) for p in situacao["pagamentos"]], [(80000, True)])

    def test_aumentar_o_total_de_fatura_quitada_volta_a_pendente(self):
        db.marcar_conta_como_paga(self.conta_da_fatura())
        supercontas.definir_total(self.nubank, "2026-09", 900.0)
        f = self.fatura()
        self.assertEqual((f["status"], f["total_pago"], f["saldo_devedor"]), ("pendente", 800.0, 100.0))

    def test_total_nunca_abaixo_do_pago(self):
        self.pagar_parcial("2026-09", 500.0)
        with self.assertRaises(db.ValorMenorQuePagoError):
            supercontas.definir_total(self.nubank, "2026-09", 400.0)
        with self.assertRaises(db.ValorMenorQuePagoError):
            supercontas.definir_nao_detalhado(self.nubank, "2026-09", 300.0)
        with self.assertRaises(db.ValorMenorQuePagoError):
            supercontas.editar_superconta(self.nubank, "2026-09", "Outro nome", total=499.99)
        f = self.fatura()
        self.assertEqual((f["total"], f["status"], f["total_pago"], f["nome"]), (800.0, "pendente", 500.0, "Cartão do Nubank"))

    def test_total_igual_ao_pago_quita_pela_regra_oficial(self):
        self.pagar_parcial("2026-09", 500.0)
        supercontas.definir_total(self.nubank, "2026-09", 500.0)
        f = self.fatura()
        self.assertEqual((f["status"], f["data_pagamento"], f["saldo_devedor"]), ("pago", "2026-09-15", 0.0))

    def test_estimativa_com_pagamento_nao_cai_abaixo_do_pago(self):
        streaming = self.lancar("Assinaturas", 40.0, "unica", "2026-10")
        mercado = self.lancar("Mercado", 60.0, "unica", "2026-10")
        self.pagar_parcial("2026-10", 70.0)
        with self.assertRaises(db.ValorMenorQuePagoError):
            supercontas.editar_lancamento(mercado, "somente", "Mercado", 20.0)
        for compra in (mercado, streaming):  # D5 (8.1): competência com pagamentos -- exclusão recusada
            with self.assertRaises(supercontas.HistoricoProtegidoError):
                supercontas.excluir_lancamento(compra)
        self.assertEqual(self.conta(mercado)["valor"], 60.0)  # nada foi gravado
        self.assertEqual(self.fatura("2026-10")["total"], 100.0)
        supercontas.editar_lancamento(mercado, "somente", "Mercado", 30.0)  # 40 + 30 = 70: aceito
        self.assertEqual(self.fatura("2026-10")["total"], 70.0)

    def test_estimativa_vazia_com_registros_de_pagamento_nao_some(self):
        conta = self.lancar("Assinaturas", 40.0, "unica", "2026-10")
        self.pagar_parcial("2026-10", 40.0)
        fatura = self.conta_da_fatura("2026-10")
        situacao = pagamentos.obter_situacao(fatura)
        pagamentos.desfazer_pagamentos(fatura, "todos", [p["id"] for p in situacao["ativos"]])
        with self.assertRaises(supercontas.HistoricoProtegidoError):  # D5: estornado também protege
            supercontas.excluir_lancamento(conta)
        f = self.fatura("2026-10")
        self.assertTrue(f["existe"])  # o histórico de pagamento (estornado) não é apagado em silêncio
        self.assertEqual((f["total"], self.registros_de_pagamento(fatura)), (40.0, 1))

    def test_voltar_para_estimativa_com_pagamentos_e_recusado(self):
        self.pagar_parcial("2026-09", 10.0)
        with self.assertRaises(supercontas.FaturaComPagamentosError):
            supercontas.remover_total(self.nubank, "2026-09")
        self.assertFalse(self.fatura()["estimativa"])

    def test_remover_total_volta_para_estimativa(self):
        self.lancar("Mercado", 300.0)
        supercontas.remover_total(self.nubank, "2026-09")
        f = self.fatura()
        self.assertEqual((f["total"], f["estimativa"]), (300.0, True))

    def test_status_atrasado(self):
        self.definir_hoje(db.date(2026, 9, 25))
        self.assertEqual(self.fatura()["status"], "atrasado")


class TestEdicaoDaSuperconta(TesteSupercontas):
    """Decisão 5."""

    def setUp(self):
        super().setUp()
        self.lancar("Assinaturas", 40.0, "mensal", "2026-10", termino="2027-01")
        self.pagar_parcial("2026-11", 10.0)

    def test_nome_categoria_e_descricao_em_todas_as_competencias(self):
        # E2 (D03): a categoria não se edita; continua a da modalidade.
        supercontas.editar_superconta(self.nubank, "2026-12", "Nubank", descricao="Cartão")
        sc = supercontas.obter_superconta(self.nubank)
        self.assertEqual((sc["nome"], sc["categoria_id"], sc["descricao"]), ("Nubank", self.cat["Cartão de crédito"], "Cartão"))
        self.assertEqual({self.fatura(c)["nome"] for c in self.competencias()}, {"Nubank"})

    def test_total_so_na_competencia_escolhida(self):
        supercontas.editar_superconta(self.nubank, "2026-10", "Cartão do Nubank", total=500.0)
        self.assertEqual([(self.fatura(c)["total"], self.fatura(c)["estimativa"]) for c in self.competencias()],
                         [(800.0, False), (500.0, False), (40.0, True), (40.0, True), (40.0, True)])

    def test_vencimento_da_competencia_e_das_seguintes_sem_pagamentos(self):
        supercontas.editar_superconta(self.nubank, "2026-10", "Cartão do Nubank", data_vencimento="2026-10-05")
        self.assertEqual(self.vencimentos(), {
            "2026-09": "2026-09-20",   # anterior: mantém
            "2026-10": "2026-10-05",
            "2026-11": "2026-11-20",   # tem pagamento registrado: mantém
            "2026-12": "2026-12-05",
            "2027-01": "2027-01-05",
        })
        self.assertEqual(supercontas.obter_superconta(self.nubank)["dia_vencimento"], 5)
        supercontas.definir_total(self.nubank, "2027-03", 100.0)  # faturas novas já nascem no dia novo
        self.assertEqual(self.vencimentos()["2027-03"], "2027-03-05")
        self.assertEqual(self.fatura("2026-11")["data_vencimento"], "2026-11-20")

    def test_registro_estornado_tambem_preserva_o_vencimento(self):
        fatura = self.conta_da_fatura("2026-11")
        p = pagamentos.obter_situacao(fatura)["ativos"][0]
        pagamentos.estornar_pagamento(p["id"], (p["valor_centavos"], p["data_pagamento"]))
        self.assertEqual(pagamentos.obter_situacao(fatura)["pago_centavos"], 0)
        supercontas.editar_superconta(self.nubank, "2026-09", "Cartão do Nubank", data_vencimento="2026-09-28")
        self.assertEqual(self.vencimentos()["2026-11"], "2026-11-20")
        self.assertEqual(self.vencimentos()["2026-12"], "2026-12-28")

    def test_dia_31_ajustado_ao_fim_de_cada_mes(self):
        supercontas.editar_superconta(self.nubank, "2026-10", "Cartão do Nubank", data_vencimento="2026-10-31")
        self.assertEqual((self.vencimentos()["2026-12"], self.vencimentos()["2027-01"]), ("2026-12-31", "2027-01-31"))
        supercontas.definir_total(self.nubank, "2027-02", 10.0)
        self.assertEqual(self.vencimentos()["2027-02"], "2027-02-28")

    def test_vencimento_fora_do_mes_da_fatura_e_recusado_sem_gravar_nada(self):
        with self.assertRaises(supercontas.VencimentoForaDaCompetenciaError):
            supercontas.editar_superconta(self.nubank, "2026-10", "Outro nome", data_vencimento="2026-11-05")
        self.assertEqual(supercontas.obter_superconta(self.nubank)["nome"], "Cartão do Nubank")
        self.assertEqual(self.vencimentos()["2026-10"], "2026-10-20")

    def test_falha_no_total_nao_grava_nome_nem_vencimento(self):
        with self.assertRaises(supercontas.TotalMenorQueLancamentosError):
            supercontas.editar_superconta(self.nubank, "2026-10", "Outro", total=30.0, data_vencimento="2026-10-05")
        self.assertEqual(supercontas.obter_superconta(self.nubank)["nome"], "Cartão do Nubank")
        self.assertEqual(self.vencimentos()["2026-10"], "2026-10-20")


class TestExclusaoPorCompetencia(TesteSupercontas):
    """Decisão 6: só "Somente este mês" e "Este mês em diante"; anteriores preservadas.
    F1 sobre a 6.13.1: estes cenários não têm registros de pagamento no alcance (o que
    tem é recusado por inteiro -- D5 e C3: TestExclusaoPendenteDeAutorizacao)."""

    def setUp(self):
        super().setUp()
        self.lancar("Mercado", 400.0)
        self.lancar("Assinaturas", 40.0, "mensal", "2026-09")             # sem término
        self.lancar("Geladeira", 300.0, "parcelada", "2026-10", parcelas=3)  # out, nov, dez

    def nomes(self, competencia):
        return sorted(l["nome"] for l in self.fatura(competencia)["lancamentos"])

    def test_somente_este_mes(self):
        supercontas.excluir_superconta(self.nubank, "2027-01", "somente")   # só a assinatura
        self.assertNotIn("2027-01", self.competencias())
        self.assertEqual(self.nomes("2027-01"), [])
        self.assertEqual(self.nomes("2026-12"), ["Assinaturas", "Geladeira"])
        self.assertEqual(self.nomes("2027-02"), ["Assinaturas"])
        supercontas.gerar_e_sincronizar(self.usuario, "2027-12")
        self.assertNotIn("2027-01", self.competencias())  # não volta ao navegar

    def test_este_mes_em_diante_preserva_as_anteriores(self):
        supercontas.excluir_superconta(self.nubank, "2026-11", "em_diante")
        self.assertEqual(self.competencias(), ["2026-09", "2026-10"])
        self.assertEqual((self.fatura("2026-09")["total"], self.fatura("2026-10")["total"]), (800.0, 140.0))
        self.assertEqual(self.nomes("2026-10"), ["Assinaturas", "Geladeira"])
        geladeira = [l for l in self.fatura("2026-10")["lancamentos"] if l["nome"] == "Geladeira"][0]
        self.assertEqual(geladeira["parcela"], (1, 3))  # F1-13: numeração original
        supercontas.gerar_e_sincronizar(self.usuario, "2028-12")
        self.assertEqual(self.competencias(), ["2026-09", "2026-10"])  # séries encerradas antes de novembro
        self.assertEqual(self.consultar(
            "SELECT COUNT(*) FROM contas WHERE substr(data_vencimento, 1, 7) >= '2026-11'")[0][0], 0)

    def test_a_partir_da_primeira_fatura_nao_sobra_nada(self):
        c = supercontas.consequencias_exclusao(self.nubank, "2026-09", "em_diante")
        self.assertEqual(c["faturas_anteriores_preservadas"], 0)
        supercontas.excluir_superconta(self.nubank, "2026-09", "em_diante")
        for tabela in ("f1_supercontas", "f1_faturas", "f1_lancamentos", "f1_lancamentos_series", "contas",
                       "series_recorrencia", "pp_pagamentos", "parcelamentos"):
            self.assertEqual(self.consultar(f"SELECT COUNT(*) FROM {tabela}")[0][0], 0, tabela)
        self.assertEqual(self.consultar("PRAGMA foreign_key_check"), [])

    def test_superconta_continua_enquanto_restar_fatura(self):
        # E3 (D01, permanência): a superconta não some por ficar vazia. "Este mês em diante" encerra (competência
        # final); "Somente este mês" só tira o mês; a partir da competência inicial, ela sai inteira.
        supercontas.excluir_superconta(self.nubank, "2026-10", "em_diante")
        self.assertEqual(self.consultar("SELECT competencia_final FROM f1_supercontas"), [("2026-10",)])
        supercontas.excluir_superconta(self.nubank, "2026-09", "somente")
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_supercontas")[0][0], 1)  # antes: 0 (sumia)
        self.assertEqual(self.consultar("SELECT competencia FROM f1_competencias_excluidas"), [("2026-09",)])
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_faturas")[0][0], 0)
        supercontas.excluir_superconta(self.nubank, "2026-09", "em_diante")
        for tabela in ("f1_supercontas", "f1_competencias_excluidas", "f1_faturas", "f1_lancamentos"):
            self.assertEqual(self.consultar(f"SELECT COUNT(*) FROM {tabela}")[0][0], 0, tabela)

    def test_consequencias(self):
        self.assertEqual(supercontas.consequencias_exclusao(self.nubank, "2026-10", "somente"), {
            "faturas": 1, "faturas_com_pagamentos": 0, "valor_pago": 0.0, "lancamentos": 2, "parcelas": 1,
            "faturas_anteriores_preservadas": 1, "protegidas": [],
            # E3 (D01/D10)
            "encerra": False, "apaga_superconta": False, "ja_excluida": False, "no_periodo": True,
            "pendente": "a fatura tem parcela de compra parcelada."})
        c = supercontas.consequencias_exclusao(self.nubank, "2026-10", "em_diante")
        self.assertEqual((c["faturas"], c["faturas_com_pagamentos"], c["parcelas"], c["faturas_anteriores_preservadas"],
                          c["pendente"], c["encerra"], c["apaga_superconta"]), (12, 0, 3, 1, None, True, False))
        c = supercontas.consequencias_exclusao(self.nubank, "2026-09", "em_diante")
        self.assertEqual((c["encerra"], c["apaga_superconta"]), (False, True))

    def test_escopo_e_competencia_validos(self):
        for escopo in ("tudo", None):
            with self.subTest(escopo=escopo), self.assertRaises(supercontas.ValorInvalidoError):
                supercontas.excluir_superconta(self.nubank, "2026-10", escopo)
        # E3 (D01): mês do período sem fatura também se exclui (só sai de Início); fora do período, recusa.
        with self.assertRaises(supercontas.ForaDoPeriodoError):
            supercontas.excluir_superconta(self.nubank, "2026-08", "somente")  # antes da competência inicial
        self.assertFalse(hasattr(supercontas, "excluir_historico"))
        self.assertEqual(len(self.competencias()), 13)
        supercontas.excluir_superconta(self.nubank, "2030-01", "somente")
        self.assertEqual(len(self.competencias()), 13)
        self.assertEqual(supercontas.situacao_da_competencia(self.nubank, "2030-01"), "excluida")

    def test_contas_comuns_nao_sao_tocadas(self):
        comum = db.criar_conta_unica(self.usuario, "Luz", 100.0, "2026-11-10")
        serie, _ = db.criar_serie_recorrente(self.usuario, "Aluguel", 900.0, "2026-09-05", "mensal")
        supercontas.excluir_superconta(self.nubank, "2026-09", "em_diante")
        self.assertEqual(self.conta(comum)["valor"], 100.0)
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM contas WHERE serie_id = ?", (serie,))[0][0], 13)


class TestExclusaoPendenteDeAutorizacao(TesteSupercontas):
    """F1 sobre a 6.13.1: excluir fatura com registros de pagamento (o protótipo os
    apagava junto) e "somente este mês" com parcela (excluiria uma parcela sozinha,
    contra a F1-14) são recusados por inteiro (D5 e C3, 13/11/2026): nada é excluído."""

    def setUp(self):
        super().setUp()
        self.lancar("Mercado", 400.0)
        self.lancar("Geladeira", 300.0, "parcelada", "2026-10", parcelas=3)
        self.pagar_parcial("2026-09", 100.0)
        self.pagar_parcial("2026-10", 20.0)

    def foto(self):
        return [self.consultar(f"SELECT * FROM {t} ORDER BY 1") for t in
                ("contas", "pp_pagamentos", "f1_faturas", "f1_lancamentos", "f1_lancamentos_series", "parcelamentos")]

    def test_fatura_com_pagamentos_nao_e_excluida(self):
        antes = self.foto()
        for competencia, escopo in (("2026-10", "em_diante"), ("2026-09", "somente"), ("2026-09", "em_diante")):
            with self.subTest(competencia=competencia, escopo=escopo):
                with self.assertRaisesRegex(supercontas.HistoricoProtegidoError, "pagamentos registrados"):  # D5
                    supercontas.excluir_superconta(self.nubank, competencia, escopo)
                self.assertEqual(self.foto(), antes)

    def test_somente_este_mes_com_parcela_nao_e_excluida(self):
        antes = self.foto()
        with self.assertRaisesRegex(supercontas.ExclusaoPendenteDeAutorizacaoError, "parcela"):
            supercontas.excluir_superconta(self.nubank, "2026-11", "somente")
        self.assertEqual(self.foto(), antes)
        self.assertEqual(supercontas.consequencias_exclusao(self.nubank, "2026-11", "somente")["pendente"],
                         "a fatura tem parcela de compra parcelada.")


class TestHierarquiaEConversoes(TesteSupercontas):
    """Dois níveis no máximo e nenhuma conversão, garantidos também pelo banco."""

    def gravar(self, sql, parametros=()):
        conexao = sqlite3.connect(self.caminho_banco)
        conexao.execute("PRAGMA foreign_keys = ON")
        try:
            conexao.execute(sql, parametros)
            conexao.commit()
        finally:
            conexao.close()

    def test_compra_nao_vira_superconta(self):
        compra = self.lancar("Mercado", 100.0)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "compra não pode virar superconta"):
            self.gravar("INSERT INTO f1_faturas (conta_id, superconta_id, competencia) VALUES (?, ?, '2026-12')",
                        (compra, self.nubank))
        parcela = self.lancar("TV", 300.0, "parcelada", "2026-10", parcelas=3)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "compra não pode virar superconta"):
            self.gravar("INSERT INTO f1_faturas (conta_id, superconta_id, competencia) VALUES (?, ?, '2026-12')",
                        (parcela, self.nubank))

    def test_fatura_nao_vira_compra_de_outra_superconta(self):
        inter = supercontas.criar_superconta(self.usuario, "Inter", 100.0, "2026-09-10")
        with self.assertRaisesRegex(sqlite3.IntegrityError, "fatura ser compra de outra"):
            self.gravar("INSERT INTO f1_lancamentos (conta_id, superconta_id) VALUES (?, ?)",
                        (self.conta_da_fatura(), inter))

    def test_superconta_e_compra_nao_viram_conta_comum(self):
        """F1 sobre a 6.13.1: sem ON DELETE CASCADE (convenção oficial de exclusão explícita), os
        vínculos são apagados ANTES das contas; os gatilhos de exclusão do protótipo recusariam isso.
        A garantia passa a ser: (1) nenhuma função tira o vínculo de uma conta que continua existindo;
        (2) apagar a CONTA por qualquer exclusão oficial apaga o vínculo junto (nada fica órfão) e o
        banco recusa apagar a conta antes do vínculo."""
        compra = self.lancar("Mercado", 100.0)
        serie = self.conta(self.lancar("Assinaturas", 40.0, "mensal", "2026-09"))["serie_id"]
        with self.assertRaisesRegex(sqlite3.IntegrityError, "FOREIGN KEY"):
            self.gravar("DELETE FROM contas WHERE id = ?", (compra,))           # vínculo antes, sempre
        self.assertTrue(db.excluir_conta(compra))                              # exclusão oficial: vai junto
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_lancamentos WHERE conta_id = ?", (compra,)), [(0,)])
        primeira = self.consultar("SELECT id FROM contas WHERE serie_id = ? ORDER BY posicao LIMIT 1", (serie,))[0][0]
        db.excluir_conta_serie(primeira)
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_lancamentos_series WHERE serie_id = ?", (serie,)),
                         [(0,)])
        self.assertEqual(self.consultar("PRAGMA foreign_key_check"), [])
        self.assertTrue(db.validar_schema_atual(self.caminho_banco)["ok"])

    def test_nao_muda_de_superconta(self):
        inter = supercontas.criar_superconta(self.usuario, "Inter", 100.0, "2026-09-10")
        compra = self.lancar("Mercado", 100.0)
        for sql in ("UPDATE f1_lancamentos SET superconta_id = ?", "UPDATE f1_faturas SET superconta_id = ?"):
            with self.subTest(sql=sql), self.assertRaisesRegex(sqlite3.IntegrityError, "não muda de superconta"):
                self.gravar(sql, (inter,))
        self.assertEqual(supercontas.obter_lancamento(compra)["superconta_id"], self.nubank)

    def test_transformar_em_recorrente_recusado_para_fatura_e_compra_unica(self):
        compra = self.lancar("Mercado", 100.0)
        for conta_id in (self.conta_da_fatura(), compra):
            with self.subTest(conta_id=conta_id), self.assertRaisesRegex(sqlite3.IntegrityError, "não podem virar recorrentes"):
                db.transformar_em_recorrente(conta_id, "mensal")
            self.assertIsNone(self.conta(conta_id)["serie_id"])
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM series_recorrencia")[0][0], 0)
        self.assertEqual(self.competencias(), ["2026-09"])

    def test_exclusao_pelas_funcoes_oficiais_continua_funcionando(self):
        compra = self.lancar("Mercado", 100.0)
        self.assertTrue(db.excluir_conta(compra))
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_lancamentos")[0][0], 0)
        conta_comum = db.criar_conta_unica(self.usuario, "Luz", 100.0, "2026-09-10")
        self.assertTrue(db.transformar_em_recorrente(conta_comum, "mensal"))  # contas comuns: como sempre


# ======================================================================
#  B3 — pagamentos da fatura (só o mecanismo oficial) e compra parcelada
# ======================================================================
class TestPagamentosDaFatura(TesteSupercontas):
    def setUp(self):
        super().setUp()
        self.mercado = self.lancar("Mercado", 400.0, categoria="Moradia")
        self.lancar("Assinaturas", 40.0, "mensal", "2026-09", termino="2026-11")

    def pagamentos_registrados(self, competencia="2026-09"):
        return self.consultar("SELECT valor_centavos, tipo, estornado_em IS NOT NULL FROM pp_pagamentos "
                              "WHERE conta_id = ? ORDER BY id", (self.conta_da_fatura(competencia),))

    def test_sem_segundo_mecanismo_financeiro(self):
        colunas = {linha[1] for linha in self.consultar("PRAGMA table_info(f1_faturas)")}
        # Sino 6.16: + as datas de fechamento (só calendário; nenhum valor ou pagamento).
        self.assertEqual(colunas, {"conta_id", "superconta_id", "competencia", "total_informado",
                                   "data_fechamento", "fechamento_ajustado"})
        self.assertFalse(hasattr(supercontas, "pagar_fatura"))
        self.assertFalse(hasattr(supercontas, "desmarcar_pagamento"))

    def test_pagamento_parcial_e_depois_o_saldo(self):
        situacao = supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 30000)
        self.assertEqual((situacao["pago_centavos"], situacao["saldo_centavos"], situacao["status"]),
                         (30000, 50000, "pendente"))
        f = self.fatura()
        self.assertEqual((f["status"], f["pago_parcialmente"], f["total_pago"], f["saldo_devedor"], f["quitada"]),
                         ("pendente", True, 300.0, 500.0, False))
        self.assertTrue(supercontas.marcar_fatura_como_paga(self.nubank, "2026-09"))  # só o saldo
        self.assertEqual(self.pagamentos_registrados(), [(30000, "parcial", 0), (50000, "saldo", 0)])
        f = self.fatura()
        self.assertEqual((f["status"], f["total_pago"], f["saldo_devedor"], f["data_pagamento"], f["quitada"]),
                         ("pago", 800.0, 0.0, "2026-09-15", True))

    def test_marcar_como_paga_de_uma_vez(self):
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-09", "2026-09-10")
        self.assertEqual(self.pagamentos_registrados(), [(80000, "integral", 0)])
        self.assertEqual(self.fatura()["data_pagamento"], "2026-09-10")

    def test_pagar_uma_competencia_nao_quita_as_seguintes(self):
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-09")
        for competencia in ("2026-10", "2026-11"):
            f = self.fatura(competencia)
            self.assertEqual((f["status"], f["total_pago"], f["quitada"]), ("pendente", 0.0, False), competencia)
            self.assertEqual({l["quitada"] for l in f["lancamentos"]}, {False})
        self.assertEqual(self.registros_de_pagamento(), 1)

    def test_check_so_com_a_fatura_integralmente_quitada(self):
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 40000)  # = valor do Mercado
        self.assertEqual({l["quitada"] for l in self.fatura()["lancamentos"]}, {False})
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-09")
        self.assertEqual({(l["nome"], l["quitada"]) for l in self.fatura()["lancamentos"]},
                         {("Mercado", True), ("Assinaturas", True)})

    def test_recusas_oficiais_nao_gravam_nada(self):
        with self.assertRaises(pagamentos.DataDePagamentoFuturaError):
            supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 100, "2026-09-16")
        self.assertFalse(supercontas.marcar_fatura_como_paga(self.nubank, "2026-09", "2026-09-16"))
        with self.assertRaises(pagamentos.PagamentoAcimaDoSaldoError):
            supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 80001)
        with self.assertRaises(pagamentos.SaldoDesatualizadoError):
            supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 100, saldo_esperado_centavos=70000)
        with self.assertRaises(pagamentos.ValorDePagamentoInvalidoError):
            supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 0)
        self.assertEqual(self.registros_de_pagamento(), 0)
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-09")
        self.assertFalse(supercontas.marcar_fatura_como_paga(self.nubank, "2026-09"))  # sem duplicar
        with self.assertRaises(pagamentos.ContaJaPagaError):
            supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 100)
        self.assertEqual(self.registros_de_pagamento(), 1)

    def test_mes_sem_fatura(self):
        for operacao in (lambda: supercontas.registrar_pagamento_da_fatura(self.nubank, "2027-05", 100),
                         lambda: supercontas.marcar_fatura_como_paga(self.nubank, "2027-05"),
                         lambda: supercontas.situacao_da_fatura(self.nubank, "2027-05"),
                         lambda: supercontas.conta_da_fatura(self.nubank, "2027-05")):
            with self.assertRaises(supercontas.FaturaNaoEncontradaError):
                operacao()

    def test_pagar_estimativa_segue_as_regras_oficiais(self):
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-10")
        f = self.fatura("2026-10")
        self.assertEqual((f["status"], f["estimativa"], f["total"], f["quitada"]), ("pago", True, 40.0, True))
        self.lancar("Presente", 25.0, primeira="2026-10")  # estimativa sobe: volta a Pendente pelo saldo
        f = self.fatura("2026-10")
        self.assertEqual((f["status"], f["total"], f["total_pago"], f["saldo_devedor"], f["quitada"]),
                         ("pendente", 65.0, 40.0, 25.0, False))

    def test_atrasada_e_parcialmente_paga(self):
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 10000)
        self.definir_hoje(db.date(2026, 9, 25))
        f = self.fatura()
        self.assertEqual((f["status"], f["pago_parcialmente"], f["saldo_devedor"]), ("atrasado", True, 700.0))
        self.assertEqual(supercontas.situacao_da_fatura(self.nubank, "2026-09")["status"], "atrasado")

    def test_estorno_pelo_mecanismo_oficial(self):
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-09")
        conta = supercontas.conta_da_fatura(self.nubank, "2026-09")
        ativos = pagamentos.obter_situacao(conta)["ativos"]
        pagamentos.desfazer_pagamentos(conta, "todos", [p["id"] for p in ativos])
        f = self.fatura()
        self.assertEqual((f["status"], f["total_informado"], f["total_pago"], f["quitada"]),
                         ("pendente", 800.0, 0.0, False))
        self.assertEqual(self.pagamentos_registrados(), [(80000, "integral", 1)])  # fica no histórico

    def test_situacao_da_fatura(self):
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 12345)
        s = supercontas.situacao_da_fatura(self.nubank, "2026-09")
        self.assertEqual((s["valor_centavos"], s["pago_centavos"], s["saldo_centavos"], s["pago_parcialmente"],
                          s["pendente_conciliacao"], s["quitada"], len(s["pagamentos"])),
                         (80000, 12345, 67655, True, False, False, 1))


class TestPagamentoComConciliacaoPendente(TesteSupercontas):
    """Decisão 9: enquanto houver conciliação pendente, a fatura não pode ser paga."""

    def setUp(self):
        super().setUp()
        self.lancar("Mercado", 600.0)
        self.lancar("Show", 250.0)  # 850 > 800 informados

    def test_quitar_e_recusado_sem_gravar_e_parcial_menor_e_aceito(self):  # D4 (7.3)
        self.definir_hoje(db.date(2026, 9, 25))
        for operacao in (lambda: supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 80000),
                         lambda: supercontas.marcar_fatura_como_paga(self.nubank, "2026-09")):
            with self.assertRaises(supercontas.FaturaPendenteDeConciliacaoError) as erro:
                operacao()
            self.assertEqual(erro.exception.excedente, 50.0)
        f = self.fatura()
        self.assertEqual((f["status"], f["total_pago"], f["total_informado"]), ("atrasado", 0.0, 800.0))
        self.assertEqual(self.registros_de_pagamento(), 0)
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 79999)  # até o saldo - R$ 0,01
        f = self.fatura()
        self.assertEqual((f["status"], f["total_pago"], f["saldo_devedor"]), ("atrasado", 799.99, 0.01))

    def test_resolver_libera_o_pagamento(self):
        supercontas.editar_superconta(self.nubank, "2026-09", "Cartão do Nubank", total=850.0)  # D4: total revisado explicitamente
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-09")
        f = self.fatura()
        self.assertEqual((f["status"], f["total_pago"], f["quitada"]), ("pago", 850.0, True))

    def test_fatura_quitada_que_passa_a_ter_excedente(self):
        supercontas.excluir_lancamento(self.fatura()["lancamentos"][1]["id"])  # tira o Show
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-09")
        self.assertTrue(self.fatura()["quitada"])
        self.lancar("Atrasado", 300.0)  # compra lançada depois do pagamento
        f = self.fatura()
        self.assertEqual((f["status"], f["pendente_conciliacao"], f["total_pago"], f["total"], f["quitada"]),
                         ("pago", True, 800.0, 800.0, False))
        self.assertEqual({l["quitada"] for l in f["lancamentos"]}, {False})  # o pago não cobre as compras
        situacao = supercontas.situacao_da_fatura(self.nubank, "2026-09")
        self.assertEqual((situacao["pendente_conciliacao"], situacao["quitada"]), (True, False))
        # desfazer pagamento não depende da conciliação
        pagamentos.desfazer_pagamentos(f["conta_id"], "todos", [p["id"] for p in situacao["ativos"]])
        with self.assertRaises(supercontas.FaturaPendenteDeConciliacaoError):
            supercontas.marcar_fatura_como_paga(self.nubank, "2026-09")
        supercontas.editar_superconta(self.nubank, "2026-09", "Cartão do Nubank", total=1100.0)  # D4: total revisado explicitamente
        self.assertEqual(self.fatura()["total"], 1100.0)


class TestNovoTotalDaCompraParcelada(TesteSupercontas):
    """D6 (13/11/2026; substitui a alternativa A de 03/11): o novo valor total recalcula TODAS as
    parcelas livres, qualquer que seja a parcela aberta; as em faturas com pagamentos (ativos ou
    estornados) ficam. D5: a edição "em diante" de nome/categoria/descrição que alcançaria uma parcela
    protegida é recusada por inteiro."""

    def setUp(self):
        super().setUp()
        self.tv = self.lancar("TV", 300.0, "parcelada", "2026-10", parcelas=3)  # out, nov, dez

    def parcelas(self):
        serie = self.conta(self.tv)["serie_id"]
        return [v for (v,) in self.consultar("SELECT valor FROM contas WHERE serie_id = ? ORDER BY posicao", (serie,))]

    def parcela_de(self, competencia):
        return [l for l in self.fatura(competencia)["lancamentos"] if l["nome"].startswith("TV")][0]["id"]

    def test_valor_total_e_parcelas_na_consulta(self):
        l = supercontas.obter_lancamento(self.parcela_de("2026-11"))
        self.assertEqual((l["valor"], l["valor_total"], l["parcelas"], l["parcela"]), (100.0, 300.0, 3, (2, 3)))

    def test_novo_total_a_partir_da_primeira(self):
        supercontas.editar_lancamento(self.tv, "em_diante", "TV", 400.0)
        self.assertEqual(self.parcelas(), [133.34, 133.33, 133.33])
        self.assertEqual([self.fatura(c)["total"] for c in ("2026-10", "2026-11", "2026-12")],
                         [133.34, 133.33, 133.33])
        self.assertEqual(supercontas.obter_lancamento(self.tv)["valor_total"], 400.0)

    def test_todas_as_livres_qualquer_que_seja_a_aberta(self):  # D6 (4)
        supercontas.editar_lancamento(self.parcela_de("2026-11"), "em_diante", "TV", 250.0)
        self.assertEqual(self.parcelas(), [83.34, 83.33, 83.33])  # outubro (anterior à aberta) também muda
        supercontas.editar_lancamento(self.parcela_de("2026-12"), "somente", "TV", 250.01)
        self.assertEqual(self.parcelas(), [83.35, 83.33, 83.33])  # centavos na primeira livre
        self.assertEqual(round(sum(self.parcelas()), 2), 250.01)

    def test_escopo_vale_so_para_nome_categoria_e_descricao(self):
        supercontas.editar_lancamento(self.parcela_de("2026-11"), "somente", "TV sala", 200.0)
        self.assertEqual(self.parcelas(), [66.68, 66.66, 66.66])
        self.assertEqual([self.conta(self.parcela_de(c))["nome"] for c in ("2026-10", "2026-11", "2026-12")],
                         ["TV", "TV sala", "TV"])

    def test_minimo_de_um_centavo_por_parcela_livre(self):  # D6 (6, 8)
        with self.assertRaises(supercontas.ValorInvalidoError) as erro:
            supercontas.editar_lancamento(self.parcela_de("2026-11"), "em_diante", "TV", 0.02)
        self.assertIn("R$ 0,03", str(erro.exception))
        self.assertEqual(self.parcelas(), [100.0, 100.0, 100.0])
        supercontas.editar_lancamento(self.parcela_de("2026-11"), "em_diante", "TV", 0.03)
        self.assertEqual(self.parcelas(), [0.01, 0.01, 0.01])

    def estornar_tudo(self, competencia):
        conta = supercontas.conta_da_fatura(self.nubank, competencia)
        pagamentos.desfazer_pagamentos(conta, "todos", [p["id"] for p in pagamentos.obter_situacao(conta)["ativos"]])

    def test_parcela_em_fatura_com_pagamento_fica(self):
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-11", 5000)
        # D5 (8.5): renomear "em diante" alcançaria a parcela de novembro (protegida) -- nada é gravado.
        antes = self.consultar("SELECT * FROM contas ORDER BY id")
        with self.assertRaises(supercontas.HistoricoProtegidoError):
            supercontas.editar_lancamento(self.tv, "em_diante", "TV nova", 450.0, data_compra="2026-09-01")
        self.assertEqual(self.consultar("SELECT * FROM contas ORDER BY id"), antes)
        # D6: só o novo total (e a data da compra, que é da compra inteira) -- a protegida fica.
        supercontas.editar_lancamento(self.tv, "em_diante", "TV", 450.0, data_compra="2026-09-01")
        self.assertEqual(self.parcelas(), [175.0, 100.0, 175.0])  # novembro protegido; soma = 450
        self.assertEqual(supercontas.obter_lancamento(self.tv)["valor_total"], 450.0)
        l = supercontas.obter_lancamento(self.tv)
        self.assertEqual((l["nome"], l["data_compra"]), ("TV", "2026-09-01"))
        self.assertEqual(self.fatura("2026-11")["total_pago"], 50.0)
        supercontas.editar_lancamento(self.tv, "somente", "TV nova", 450.0)  # só a de outubro (livre)
        self.assertEqual(self.conta(self.tv)["nome"], "TV nova")

    def test_alternativa_a_centavos_na_primeira_livre(self):
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-10", 100)
        supercontas.editar_lancamento(self.tv, "em_diante", "TV", 300.05)
        self.assertEqual(self.parcelas(), [100.0, 100.03, 100.02])

    def test_registro_estornado_tambem_protege(self):
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-10")
        self.estornar_tudo("2026-10")
        supercontas.editar_lancamento(self.tv, "em_diante", "TV", 450.0)
        self.assertEqual(self.parcelas(), [100.0, 175.0, 175.0])

    def test_sem_parcela_livre_recusa_sem_gravar(self):
        for competencia in ("2026-10", "2026-11", "2026-12"):
            supercontas.registrar_pagamento_da_fatura(self.nubank, competencia, 1000)
        with self.assertRaises(supercontas.SemParcelasLivresError) as erro:
            supercontas.editar_lancamento(self.tv, "em_diante", "TV nova", 450.0, data_compra="2026-09-01")
        self.assertEqual(erro.exception.competencias, ["2026-10", "2026-11", "2026-12"])
        self.assertEqual(self.parcelas(), [100.0, 100.0, 100.0])
        self.assertEqual((supercontas.obter_lancamento(self.tv)["nome"], supercontas.obter_lancamento(self.tv)["data_compra"]),
                         ("TV", None))
        with self.assertRaises(supercontas.HistoricoProtegidoError):  # D5: todas protegidas -- nem o nome
            supercontas.editar_lancamento(self.tv, "em_diante", "TV nova", 300.0)
        self.assertEqual(supercontas.obter_lancamento(self.tv)["nome"], "TV")

    def test_novo_total_menor_que_as_protegidas_recusa_sem_gravar(self):
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-10", 1000)
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-11", 1000)
        for total in (150.0, 200.0):  # a parcela livre ficaria com zero ou menos
            with self.subTest(total=total), self.assertRaises(supercontas.ValorInvalidoError):
                supercontas.editar_lancamento(self.tv, "em_diante", "TV nova", total)
        self.assertEqual(self.parcelas(), [100.0, 100.0, 100.0])
        self.assertEqual(supercontas.obter_lancamento(self.tv)["nome"], "TV")
        supercontas.editar_lancamento(self.tv, "em_diante", "TV", 200.01)
        self.assertEqual(self.parcelas(), [100.0, 100.0, 0.01])

    def test_anteriores_e_protegidas_juntas(self):
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-12", 1000)
        tv5 = self.lancar("Som", 500.0, "parcelada", "2026-10", parcelas=5)  # out a fev
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2027-01", 1000)
        dezembro = [l for l in self.fatura("2026-12")["lancamentos"] if l["nome"] == "Som"][0]["id"]
        supercontas.editar_lancamento(dezembro, "em_diante", "Som", 600.0)
        serie = self.conta(tv5)["serie_id"]
        valores = [v for (v,) in self.consultar("SELECT valor FROM contas WHERE serie_id = ? ORDER BY posicao", (serie,))]
        # D6: dez e jan protegidas (100 + 100); out, nov (anteriores à aberta) e fev dividem os 400 livres
        self.assertEqual(valores, [133.34, 133.33, 100.0, 100.0, 133.33])

    def test_aumento_em_fatura_informada_e_recusado_ate_revisar_o_total(self):
        """F1-07/D4: passar do total informado não grava nada; o total só sobe pela revisão explícita
        em Editar superconta. Nunca fica "pendente de conciliação" por operação manual."""
        supercontas.definir_total(self.nubank, "2026-11", 120.0)
        antes = self.consultar("SELECT * FROM contas ORDER BY id")
        with self.assertRaises(supercontas.CompraAcimaDoTotalError) as recusa:
            supercontas.editar_lancamento(self.tv, "em_diante", "TV", 450.0)
        self.assertEqual([(f["competencia"], f["excedente"]) for f in recusa.exception.faturas], [("2026-11", 30.0)])
        self.assertEqual(self.consultar("SELECT * FROM contas ORDER BY id"), antes)
        supercontas.editar_superconta(self.nubank, "2026-11", "Cartão do Nubank", total=150.0)  # D4: total revisado explicitamente
        supercontas.editar_lancamento(self.tv, "em_diante", "TV", 450.0)
        f = self.fatura("2026-11")
        self.assertEqual((f["total"], f["excedente"], f["pendente_conciliacao"]), (150.0, 0.0, False))


# ======================================================================
#  Refinamento da B5 (03/11/2026): valor não detalhado, conciliação e
#  recorrências futuras
# ======================================================================
class TestDetalharSemAumentarOTotal(TesteSupercontas):
    """Regra essencial da autora (03/11): detalhar parte do valor que já está
    na fatura não aumenta o total. Total 800 (ref.), compra de 250 já feita."""

    def setUp(self):
        super().setUp()
        supercontas.definir_total(self.nubank, "2026-09", 900.0)
        self.lancar("Compra A", 250.0)

    def test_exemplo_da_autora(self):
        self.assertEqual(self.valores(), (900.0, 250.0, 650.0))
        self.lancar("Compra B", 400.0)  # detalhar mais 400 do valor existente
        self.assertEqual(self.valores(), (900.0, 650.0, 250.0))

    def test_detalhar_tudo_e_zerar_o_nao_detalhado(self):
        self.lancar("Compra B", 650.0)
        self.assertEqual(self.valores(), (900.0, 900.0, 0.0))
        self.assertFalse(self.fatura()["pendente_conciliacao"])

    def test_detalhar_com_parcelada_e_recorrente(self):
        self.lancar("Celular", 1200.0, "parcelada", parcelas=12)  # 100 nesta fatura
        self.lancar("Academia", 100.0, "mensal", termino="2026-12")
        self.assertEqual(self.valores(), (900.0, 450.0, 450.0))

    def test_ajustar_nao_detalhado_altera_o_total(self):
        # "Ajustar o valor não detalhado" é uma alteração do total, não um detalhamento.
        supercontas.definir_nao_detalhado(self.nubank, "2026-09", 400.0)
        self.assertEqual(self.valores(), (650.0, 250.0, 400.0))

    def test_caso_dos_999_reproduzido(self):
        # Diagnóstico de 03/11: compra de 999 acima do total (D4: só por geração), total revisado
        # e, depois, "+" com 999 -- o total sobe de novo, por ser ajuste.
        supercontas.definir_total(self.nubank, "2026-09", 250.0)
        self.lancar("Feira", 999.0)
        supercontas.editar_superconta(self.nubank, "2026-09", "Cartão do Nubank", total=1249.0)  # D4: total revisado explicitamente
        self.assertEqual(self.valores(), (1249.0, 1249.0, 0.0))
        supercontas.definir_nao_detalhado(self.nubank, "2026-09", 999.0)
        self.assertEqual(self.valores(), (2248.0, 1249.0, 999.0))
        self.assertEqual(len(self.fatura()["lancamentos"]), 2)  # nada duplicado

    def test_ajuste_nao_resolve_conciliacao_em_silencio(self):
        self.lancar("Compra B", 800.0)  # 1050 > 900: pendente
        for valor in (0.0, 100.0):
            with self.subTest(valor=valor), self.assertRaises(supercontas.FaturaPendenteDeConciliacaoError):
                supercontas.definir_nao_detalhado(self.nubank, "2026-09", valor)
        f = self.fatura()
        self.assertEqual((f["total"], f["excedente"], f["pendente_conciliacao"]), (900.0, 150.0, True))

    def test_ajuste_respeita_o_ja_pago(self):
        self.pagar_parcial("2026-09", 700.0)
        with self.assertRaises(db.ValorMenorQuePagoError):
            supercontas.definir_nao_detalhado(self.nubank, "2026-09", 100.0)
        self.assertEqual(self.valores(), (900.0, 250.0, 650.0))
        self.assertEqual(self.fatura()["total_pago"], 700.0)

    def test_detalhar_com_pagamento_parcial_nao_muda_total_nem_pago(self):
        self.pagar_parcial("2026-09", 300.0)
        self.lancar("Compra B", 400.0)
        f = self.fatura()
        self.assertEqual((f["total"], f["detalhado"], f["total_pago"], f["saldo_devedor"]), (900.0, 650.0, 300.0, 600.0))


class TestRecorrenciasFuturas(TesteSupercontas):
    def test_sem_recorrencias(self):
        self.lancar("Celular", 300.0, "parcelada", parcelas=3)
        self.assertEqual(supercontas.recorrencias_futuras(self.nubank, "2026-09"), [])
        f = self.fatura()
        self.assertEqual((f["recorrencias_com_termino"], f["recorrencias_sem_termino"]), (0, 0))

    def test_com_termino_tem_total_definido(self):
        self.lancar("Academia", 100.0, "mensal", termino="2026-12")
        [r] = supercontas.recorrencias_futuras(self.nubank, "2026-09")
        self.assertEqual((r["tipo"], r["termino"], r["ocorrencias"], r["total"], r["proxima_competencia"]),
                         ("mensal", "2026-12", 3, 300.0, "2026-10"))
        f = self.fatura()
        self.assertEqual((f["recorrencias_com_termino"], f["ocorrencias_futuras_com_termino"],
                          f["valor_recorrencias_com_termino"]), (1, 3, 300.0))
        # Recorrência com término NÃO é parcelamento.
        self.assertEqual((f["parcelas_futuras"], f["compras_com_parcelas_futuras"]), (0, 0))

    def test_sem_termino_nunca_tem_total(self):
        self.lancar("Internet", 120.0, "mensal")
        self.lancar("Anuidade", 400.0, "anual")
        recorrentes = supercontas.recorrencias_futuras(self.nubank, "2026-09")
        self.assertEqual({r["nome"]: (r["ocorrencias"], r["total"], r["valor_proxima"]) for r in recorrentes},
                         {"Internet": (None, None, 120.0), "Anuidade": (None, None, 400.0)})
        f = self.fatura()
        self.assertEqual((f["recorrencias_sem_termino"], f["valor_mensal_sem_termino"], f["valor_anual_sem_termino"]),
                         (2, 120.0, 400.0))

    def test_ultima_ocorrencia_sai_da_lista(self):
        self.lancar("Academia", 100.0, "mensal", termino="2026-12")
        self.assertEqual(supercontas.recorrencias_futuras(self.nubank, "2026-12"), [])

    def test_valores_editados_entram_no_total(self):
        primeira = self.lancar("Academia", 100.0, "mensal", termino="2026-12")
        outubro = [l for l in self.fatura("2026-10")["lancamentos"] if l["nome"] == "Academia"][0]["id"]
        supercontas.editar_lancamento(outubro, "somente", "Academia", 150.0)
        [r] = supercontas.recorrencias_futuras(self.nubank, "2026-09")
        self.assertEqual((r["ocorrencias"], r["total"], r["valor_proxima"]), (3, 350.0, 150.0))
        self.assertIsNotNone(primeira)

    def test_consulta_nao_gera_nem_grava_nada(self):
        self.lancar("Internet", 120.0, "mensal")
        antes = self.consultar("SELECT COUNT(*), SUM(valor) FROM contas")[0]
        supercontas.recorrencias_futuras(self.nubank, "2026-09")
        supercontas.obter_fatura(self.nubank, "2026-09")
        self.assertEqual(self.consultar("SELECT COUNT(*), SUM(valor) FROM contas")[0], antes)


if __name__ == "__main__":
    unittest.main()
