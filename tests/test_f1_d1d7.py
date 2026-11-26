"""
F1 sobre a Sino 6.13.1 -- decisões D1 a D7 (13/11/2026), aprovadas depois da validação manual da Etapa 1C.

  D1 quitação com compras de "Valor pendente": o total CONHECIDO pode ser pago ("Pagar total da fatura —
     R$ X" ou parciais até o saldo, inclusive igual); "Verificar valor pendente" não registra nada (uma
     pendente: abre a compra; várias: lista); total conhecido R$ 0,00: só "Verificar", nunca R$ 0,00.
  D2 paga com pendência: status Paga, sem ✓, aviso nos Detalhes e aviso discreto em Início (sem a lista).
  D3 recorrência variável: primeiro valor obrigatório, R$ 0,00 aceito (conhecido, nunca pendente).
  D4 nenhuma operação manual passa do total informado (sem "Acrescentar" nem "Adicionar como nova"); a
     ocorrência gerada depois fica, com aviso; com excedente, nenhuma quitação integral, parciais sim.
  D5 competência protegida (registros de pagamento, ativos ou estornados): exclusões, cancelamentos,
     encerramentos e edições "em diante" que a alcancem são recusados por inteiro.
  D6 novo total da parcelada: todas as parcelas livres, inclusive as anteriores vencidas sem pagamento.
  D7 gráfico: não detalhado de superconta sem categoria em "Sem categoria" (um item só).

Hoje fixo nos testes: 15/09/2026. Superconta de referência dos testes de dados: "Cartão do Nubank", vence
dia 20, setembro com total informado de R$ 800,00 (TesteSupercontas).
"""

import unittest

from test_f1_etapa1b import Base
from test_f1_etapa1c import percorrer_dialogo
from test_f1_supercontas import TesteSupercontas, preparar_excedente_gerado
from test_sessao_tema import CLARO, ESCURO, ft

import pagamentos  # noqa: E402
import supercontas  # noqa: E402
from apoio_banco import db  # noqa: E402


class Dados(TesteSupercontas):
    def foto(self):
        """Tudo o que uma operação recusada não pode ter mudado."""
        tabelas = ("contas", "f1_faturas", "f1_lancamentos", "f1_lancamentos_series", "series_recorrencia",
                   "parcelamentos", "ocorrencias_valor_pendente", "pp_pagamentos", "f1_pagamentos_descricao")
        return {t: self.consultar(f"SELECT * FROM {t} ORDER BY 1") for t in tabelas}

    def sem_mudar(self, operacao, erro):
        antes = self.foto()
        with self.assertRaises(erro) as contexto:
            operacao()
        self.assertEqual(self.foto(), antes)
        return contexto.exception

    def pendentes(self):
        return {c for (c,) in self.consultar("SELECT conta_id FROM ocorrencias_valor_pendente")}

    def ids(self, nome):
        return dict(self.consultar("SELECT substr(data_vencimento, 1, 7), id FROM contas WHERE nome = ?", (nome,)))

    def ativos(self, competencia):
        return self.consultar("SELECT valor_centavos FROM pp_pagamentos WHERE conta_id = ? AND estornado_em IS NULL "
                              "ORDER BY id", (self.conta_da_fatura(competencia),))

    def estornar_tudo(self, competencia):
        for pid, valor, data in self.consultar(
                "SELECT id, valor_centavos, data_pagamento FROM pp_pagamentos WHERE conta_id = ? "
                "AND estornado_em IS NULL", (self.conta_da_fatura(competencia),)):
            pagamentos.estornar_pagamento(pid, (valor, data))


# ============================================================================================ D1 / D2
class TestD1Pagamentos(Dados):
    """Outubro: Padaria 50 (conhecida) + Luz variável pendente -> total conhecido R$ 50,00.
    Novembro: só a Luz pendente -> total conhecido R$ 0,00."""

    def setUp(self):
        super().setUp()
        supercontas.adicionar_compra(self.nubank, "Luz", 100.0, "mensal", "2026-09", termino="2026-12", variavel=True)
        supercontas.adicionar_compra(self.nubank, "Padaria", 50.0, "unica", "2026-10")

    def test_pagar_o_total_conhecido_mantem_a_pendencia(self):  # 4.1 / D2
        self.assertTrue(supercontas.marcar_fatura_como_paga(self.nubank, "2026-10"))
        f = self.fatura("2026-10")
        self.assertEqual((f["status"], f["total"], f["total_pago"], f["saldo_devedor"], f["quitada"]),
                         ("pago", 50.0, 50.0, 0.0, False))
        self.assertEqual([p["nome"] for p in f["compras_com_valor_pendente"]], ["Luz"])
        self.assertEqual({l["quitada"] for l in f["lancamentos"]}, {False})  # sem ✓
        self.assertEqual(self.ativos("2026-10"), [(5000,)])

    def test_parcial_igual_ao_saldo_conhecido(self):  # 4.3
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-10", 3000)
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-10", 2000)  # = saldo
        f = self.fatura("2026-10")
        self.assertEqual((f["status"], f["total_pago"], f["quitada"]), ("pago", 50.0, False))
        with self.assertRaises(pagamentos.PagamentoError):  # nada além do saldo conhecido
            supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-10", 1)

    def test_sem_pagamentos_duplicados(self):  # 4.1
        self.assertTrue(supercontas.marcar_fatura_como_paga(self.nubank, "2026-10"))
        self.assertFalse(supercontas.marcar_fatura_como_paga(self.nubank, "2026-10"))
        self.assertEqual(self.ativos("2026-10"), [(5000,)])

    def test_total_conhecido_zero_nada_e_pago(self):  # 4.4
        f = self.fatura("2026-11")
        self.assertEqual((f["total"], f["saldo_devedor"], len(f["compras_com_valor_pendente"])), (0.0, 0.0, 1))
        erro = self.sem_mudar(lambda: supercontas.marcar_fatura_como_paga(self.nubank, "2026-11"),
                              supercontas.FaturaComValorPendenteError)
        self.assertIn("ainda não tem valor conhecido a pagar", str(erro))
        for centavos in (0, 1, 100):
            self.sem_mudar(lambda: supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-11", centavos),
                           ValueError)
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM pp_pagamentos WHERE valor_centavos <= 0"), [(0,)])

    def test_valor_informado_depois_reabre_pelo_saldo_e_preserva_os_pagamentos(self):  # 4.5
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-10")
        supercontas.editar_lancamento(self.ids("Luz")["2026-10"], "somente", "Luz", 70.0)
        f = self.fatura("2026-10")
        self.assertEqual((f["status"], f["total"], f["total_pago"], f["saldo_devedor"], f["compras_com_valor_pendente"]),
                         ("pendente", 120.0, 50.0, 70.0, []))
        self.assertEqual(self.ativos("2026-10"), [(5000,)])
        self.assertTrue(supercontas.marcar_fatura_como_paga(self.nubank, "2026-10"))
        f = self.fatura("2026-10")
        self.assertEqual((f["status"], f["quitada"]), ("pago", True))  # sem pendência: ✓
        self.assertEqual(self.ativos("2026-10"), [(5000,), (7000,)])

    def test_valor_zero_informado_depois_mantem_paga_e_libera_o_check(self):  # D2 + D3
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-10")
        supercontas.editar_lancamento(self.ids("Luz")["2026-10"], "somente", "Luz", 0.0)
        f = self.fatura("2026-10")
        self.assertEqual((f["status"], f["total"], f["quitada"], f["compras_com_valor_pendente"]),
                         ("pago", 50.0, True, []))

    def test_estorno_recalcula_o_saldo(self):
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-10")
        self.estornar_tudo("2026-10")
        f = self.fatura("2026-10")
        self.assertEqual((f["status"], f["total_pago"], f["saldo_devedor"]), ("pendente", 0.0, 50.0))
        self.assertEqual(self.registros_de_pagamento(self.conta_da_fatura("2026-10")), 1)  # histórico fica
        self.assertTrue(supercontas.marcar_fatura_como_paga(self.nubank, "2026-10"))

    def test_pendencia_e_excedente_juntos(self):  # 7.5: a D1 não contorna o bloqueio da D4
        supercontas.definir_total(self.nubank, "2026-11", 30.0)                        # Luz pendente ali
        preparar_excedente_gerado(self.nubank, "Show", 50.0, "unica", "2026-11")        # 50 > 30 (geração)
        f = self.fatura("2026-11")
        self.assertEqual((f["pendente_conciliacao"], len(f["compras_com_valor_pendente"]), f["saldo_devedor"]),
                         (True, 1, 30.0))
        self.sem_mudar(lambda: supercontas.marcar_fatura_como_paga(self.nubank, "2026-11"),
                       supercontas.FaturaPendenteDeConciliacaoError)
        erro = self.sem_mudar(lambda: supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-11", 3000),
                              supercontas.FaturaPendenteDeConciliacaoError)
        self.assertTrue(erro.parcial)
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-11", 2999)
        f = self.fatura("2026-11")
        self.assertEqual((f["status"], f["saldo_devedor"], f["quitada"]), ("pendente", 0.01, False))

    def test_inicio_conta_as_pendentes_da_fatura(self):  # D2: o número, nunca a lista
        self.assertEqual(supercontas.quantidade_com_valor_pendente(self.nubank, "2026-10"), 1)
        self.assertEqual(supercontas.quantidade_com_valor_pendente(self.nubank, "2026-09"), 0)


# ============================================================================================ D3
class TestD3PrimeiraOcorrencia(Dados):
    def test_primeira_vazia_e_recusada(self):
        for valor in (None, ""):
            self.sem_mudar(lambda: supercontas.adicionar_compra(self.nubank, "Água", valor, "mensal", "2026-09",
                                                                variavel=True), supercontas.ValorInvalidoError)

    def test_zero_informado_e_valor_conhecido(self):
        agua = supercontas.adicionar_compra(self.nubank, "Água", 0.0, "mensal", "2026-09", termino="2026-12",
                                            variavel=True)
        ids = self.ids("Água")
        self.assertNotIn(agua, self.pendentes())                                       # conhecido
        self.assertEqual({ids[c] in self.pendentes() for c in ("2026-10", "2026-11", "2026-12")}, {True})
        f = self.fatura("2026-09")
        agua_l = next(l for l in f["lancamentos"] if l["id"] == agua)
        self.assertEqual((agua_l["valor"], agua_l["valor_pendente"], f["compras_com_valor_pendente"]), (0.0, False, []))
        self.assertEqual(f["total"], 800.0)                                            # soma 0 ao total
        self.assertEqual([p["id"] for p in self.fatura("2026-10")["compras_com_valor_pendente"]], [ids["2026-10"]])

    def test_zero_so_vale_para_a_recorrencia_variavel(self):
        for tipo, extra in (("unica", {}), ("mensal", {}), ("anual", {}), ("parcelada", {"parcelas": 2})):
            self.sem_mudar(lambda: supercontas.adicionar_compra(self.nubank, "X", 0.0, tipo, "2026-09", **extra),
                           supercontas.ValorInvalidoError)

    def test_independencia_e_persistencia_entre_competencias(self):
        supercontas.adicionar_compra(self.nubank, "Água", 0.0, "mensal", "2026-09", termino="2026-12", variavel=True)
        ids = self.ids("Água")
        supercontas.editar_lancamento(ids["2026-10"], "somente", "Água", 30.0)
        supercontas.editar_lancamento(ids["2026-11"], "somente", "Água", 0.0)
        # Lido de novo do banco (outra conexão): cada competência com o próprio valor.
        valores = {c: (v, i in self.pendentes()) for c, i, v in self.consultar(
            "SELECT substr(data_vencimento, 1, 7), id, valor FROM contas WHERE nome = 'Água'")}
        self.assertEqual(valores, {"2026-09": (0.0, False), "2026-10": (30.0, False), "2026-11": (0.0, False),
                                   "2026-12": (0.0, True)})
        self.assertEqual([self.fatura(c)["total"] for c in ("2026-10", "2026-11", "2026-12")], [30.0, 0.0, 0.0])
        self.assertEqual(len(self.fatura("2026-12")["compras_com_valor_pendente"]), 1)
        self.assertEqual(self.fatura("2026-11")["compras_com_valor_pendente"], [])

    def test_geracao_automatica_sem_duplicidade(self):
        supercontas.adicionar_compra(self.nubank, "Água", 0.0, "mensal", "2026-09", variavel=True)  # sem término
        for _ in range(2):
            supercontas.gerar_e_sincronizar(self.usuario, "2028-01")
        linhas = self.consultar("SELECT substr(data_vencimento, 1, 7), COUNT(*) FROM contas WHERE nome = 'Água' "
                                "GROUP BY 1")
        self.assertEqual(len(linhas), 17)                                 # 09/2026 .. 01/2028
        self.assertEqual({n for _, n in linhas}, {1})                     # uma por competência
        ids = self.ids("Água")
        self.assertNotIn(ids["2026-09"], self.pendentes())
        self.assertTrue(all(ids[c] in self.pendentes() for c in ids if c != "2026-09"))

    def test_grafico_distingue_zero_de_pendente(self):
        saude = self.cat["Saúde"]
        supercontas.adicionar_compra(self.nubank, "Água", 0.0, "mensal", "2026-09", termino="2026-10", variavel=True,
                                     categoria_id=saude)
        self.assertEqual(db.pendentes_por_categoria(self.usuario, "2026-09-01", "2026-09-30"), {})
        self.assertEqual(db.pendentes_por_categoria(self.usuario, "2026-10-01", "2026-10-31"), {saude: 1})
        total = sum(g["total"] for g in db.gastos_por_categoria(self.usuario, "2026-09-01", "2026-09-30"))
        self.assertEqual(total, 800.0)


# ============================================================================================ D4
class TestD4Excedentes(Dados):
    def gerar_excedente(self, total=60.0, valor=100.0):
        """Caminho REAL (7.2): a compra sem término só existe até 09/2027; a fatura de 10/2027 tem total
        informado; a geração cria a ocorrência acima do total."""
        supercontas.adicionar_compra(self.nubank, "Internet", valor, "mensal", "2026-09")
        supercontas.definir_total(self.nubank, "2027-10", total)
        supercontas.gerar_e_sincronizar(self.usuario, "2027-10")

    def test_ocorrencia_gerada_fica_e_o_total_nao_sobe(self):
        self.gerar_excedente()
        f = self.fatura("2027-10")
        self.assertEqual([l["nome"] for l in f["lancamentos"]], ["Internet"])
        self.assertEqual((f["total"], f["total_lancamentos"], f["excedente"], f["nao_detalhado"],
                          f["pendente_conciliacao"]), (60.0, 100.0, 40.0, 0.0, True))  # nunca negativo
        foto = self.foto()
        supercontas.gerar_e_sincronizar(self.usuario, "2027-10")
        self.assertEqual(self.foto(), foto)                                                # sem duplicar

    def test_operacoes_manuais_recusadas_sem_gravar(self):  # 7.1
        self.gerar_excedente()
        internet_out = self.ids("Internet")["2027-10"]
        self.sem_mudar(lambda: supercontas.detalhar_compra(self.nubank, "Pão", 10.0, "unica", "2027-10"),
                       supercontas.DetalhamentoAcimaDoDisponivelError)
        self.sem_mudar(lambda: supercontas.editar_lancamento(internet_out, "somente", "Internet", 120.0),
                       supercontas.CompraAcimaDoTotalError)
        mercado = supercontas.detalhar_compra(self.nubank, "Mercado", 790.0, "unica", "2026-09")
        erro = self.sem_mudar(lambda: supercontas.editar_lancamento(mercado, "somente", "Mercado", 810.0),
                              supercontas.CompraAcimaDoTotalError)
        self.assertIn("Editar superconta", str(erro))

    def test_valor_pendente_informado_acima_do_total_informado(self):  # 7.1
        supercontas.adicionar_compra(self.nubank, "Luz", 5.0, "mensal", "2026-09", termino="2026-11", variavel=True)
        supercontas.definir_total(self.nubank, "2026-11", 50.0)
        self.sem_mudar(lambda: supercontas.editar_lancamento(self.ids("Luz")["2026-11"], "somente", "Luz", 80.0),
                       supercontas.CompraAcimaDoTotalError)
        supercontas.editar_lancamento(self.ids("Luz")["2026-11"], "somente", "Luz", 40.0)  # cabe: grava
        self.assertEqual(self.valores("2026-11"), (50.0, 40.0, 10.0))

    def test_quitacao_bloqueada_e_parcial_permitido(self):  # 7.3
        self.gerar_excedente()
        self.sem_mudar(lambda: supercontas.marcar_fatura_como_paga(self.nubank, "2027-10"),
                       supercontas.FaturaPendenteDeConciliacaoError)
        self.sem_mudar(lambda: supercontas.registrar_pagamento_da_fatura(self.nubank, "2027-10", 6000),
                       supercontas.FaturaPendenteDeConciliacaoError)
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2027-10", 5999)
        f = self.fatura("2027-10")
        self.assertEqual((f["status"], f["total_pago"], f["saldo_devedor"]), ("pendente", 59.99, 0.01))
        self.estornar_tudo("2027-10")                                                       # estornos ficam
        self.assertEqual(self.registros_de_pagamento(self.conta_da_fatura("2027-10")), 1)

    def test_fatura_ja_paga_recebe_excedente_e_regulariza_pela_edicao_do_total(self):  # 7.4 (exemplo)
        supercontas.adicionar_compra(self.nubank, "Internet", 600.0, "mensal", "2026-09")
        supercontas.definir_total(self.nubank, "2027-10", 500.0)
        self.assertTrue(supercontas.marcar_fatura_como_paga(self.nubank, "2027-10"))
        supercontas.gerar_e_sincronizar(self.usuario, "2027-10")
        f = self.fatura("2027-10")
        self.assertEqual((f["status"], f["total"], f["total_lancamentos"], f["total_pago"], f["quitada"],
                          f["pendente_conciliacao"]), ("pago", 500.0, 600.0, 500.0, False, True))
        supercontas.editar_superconta(self.nubank, "2027-10", "Cartão do Nubank", total=600.0)
        f = self.fatura("2027-10")
        self.assertEqual((f["status"], f["total"], f["saldo_devedor"], f["pendente_conciliacao"]),
                         ("pendente", 600.0, 100.0, False))
        self.assertEqual(self.ativos("2027-10"), [(50000,)])                               # preservado

    def test_atalhos_que_aumentavam_o_total_nao_existem(self):
        import inspect
        self.assertFalse(hasattr(supercontas, "acrescentar_excedente"))
        self.assertFalse(hasattr(supercontas, "DiferencaAlteradaError"))
        for funcao in (supercontas.criar_lancamento, supercontas.editar_lancamento):
            self.assertNotIn("acrescentar_diferenca", inspect.signature(funcao).parameters)


# ============================================================================================ D5
class TestD5ProtecaoHistorica(Dados):
    """Academia mensal 90 (09 a 12/2026), TV 300 em 3 (10 a 12/2026) e Presente 50 (10/2026).
    Outubro protegido por pagamento ESTORNADO; novembro por pagamento ATIVO."""

    def setUp(self):
        super().setUp()
        supercontas.adicionar_compra(self.nubank, "Academia", 90.0, "mensal", "2026-09", termino="2026-12")
        supercontas.adicionar_compra(self.nubank, "TV", 300.0, "parcelada", "2026-10", parcelas=3)
        supercontas.adicionar_compra(self.nubank, "Presente", 50.0, "unica", "2026-10")
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-10", 1000)
        self.estornar_tudo("2026-10")
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-11", 1000)
        self.academia, self.tv = self.ids("Academia"), self.ids("TV")

    def test_exclusao_individual_em_competencia_protegida(self):  # 8.1 (ativo e estornado)
        self.sem_mudar(lambda: supercontas.excluir_lancamento(self.ids("Presente")["2026-10"]),
                       supercontas.HistoricoProtegidoError)
        self.sem_mudar(lambda: supercontas.excluir_lancamento(self.academia["2026-11"], "somente"),
                       supercontas.HistoricoProtegidoError)

    def test_exclusao_coletiva_recusada_inteira(self):  # 8.2
        erro = self.sem_mudar(lambda: supercontas.excluir_lancamento(self.academia["2026-09"], "em_diante"),
                              supercontas.HistoricoProtegidoError)
        self.assertEqual(erro.competencias, ["2026-10", "2026-11"])
        self.assertIn("a partir da fatura de dezembro de 2026", str(erro))
        supercontas.excluir_lancamento(self.academia["2026-12"], "em_diante")
        self.assertEqual(sorted(self.ids("Academia")), ["2026-09", "2026-10", "2026-11"])

    def test_cancelamento_recusado_inteiro_com_orientacao(self):  # 8.3
        erro = self.sem_mudar(lambda: supercontas.cancelar_parcelada(self.tv["2026-10"]),
                              supercontas.HistoricoProtegidoError)
        self.assertIn("Comece o cancelamento na parcela 3 de 3 (fatura de dezembro de 2026)", str(erro))
        self.sem_mudar(lambda: supercontas.excluir_lancamento(self.tv["2026-11"], "em_diante"),
                       supercontas.HistoricoProtegidoError)
        supercontas.cancelar_parcelada(self.tv["2026-12"])
        self.assertEqual(sorted(self.ids("TV")), ["2026-10", "2026-11"])

    def test_encerramento_recusado_inteiro(self):  # 8.4
        erro = self.sem_mudar(lambda: supercontas.encerrar_lancamento(self.academia["2026-09"]),
                              supercontas.HistoricoProtegidoError)
        self.assertIn("novembro de 2026", str(erro))
        anual = supercontas.adicionar_compra(self.nubank, "Domínio", 60.0, "anual", "2026-09", termino="2028-09")
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2027-09", 100)
        self.sem_mudar(lambda: supercontas.encerrar_lancamento(anual), supercontas.HistoricoProtegidoError)
        self.assertEqual(supercontas.encerrar_lancamento(self.academia["2026-11"]), 1)  # sai só dezembro
        self.assertEqual(sorted(self.ids("Academia")), ["2026-09", "2026-10", "2026-11"])

    def test_edicao_coletiva_recusada_inteira(self):  # 8.5
        for nome, valor in (("Academia+", 90.0), ("Academia", 95.0)):
            self.sem_mudar(lambda: supercontas.editar_lancamento(self.academia["2026-09"], "em_diante", nome, valor),
                           supercontas.HistoricoProtegidoError)
        supercontas.editar_lancamento(self.academia["2026-11"], "somente", "Academia (nov)", 90.0)  # individual: sim
        supercontas.editar_lancamento(self.academia["2026-12"], "em_diante", "Academia+", 95.0)
        nomes = dict(self.consultar("SELECT substr(data_vencimento, 1, 7), nome || ' ' || valor FROM contas "
                                    "WHERE nome LIKE 'Academia%'"))
        self.assertEqual(nomes, {"2026-09": "Academia 90.0", "2026-10": "Academia 90.0",
                                 "2026-11": "Academia (nov) 90.0", "2026-12": "Academia+ 95.0"})

    def test_exclusoes_livres_mantem_o_total_informado_ou_reduzem_a_previsao(self):  # 8.6
        self.assertEqual(self.valores("2026-09"), (890.0, 90.0, 800.0))
        supercontas.excluir_lancamento(self.academia["2026-09"], "somente")                  # total informado
        self.assertEqual(self.valores("2026-09"), (890.0, 0.0, 890.0))
        self.assertEqual(self.fatura("2026-12")["total"], 190.0)                             # previsão
        supercontas.excluir_lancamento(self.academia["2026-12"], "somente")
        self.assertEqual(self.fatura("2026-12")["total"], 100.0)

    def test_exclusao_da_superconta_com_historico(self):
        for competencia, escopo in (("2026-10", "somente"), ("2026-11", "somente"), ("2026-09", "em_diante")):
            self.sem_mudar(lambda: supercontas.excluir_superconta(self.nubank, competencia, escopo),
                           supercontas.HistoricoProtegidoError)
        c = supercontas.consequencias_exclusao(self.nubank, "2026-09", "em_diante")
        self.assertEqual((c["protegidas"], c["pendente"]), (["2026-10", "2026-11"], None))
        supercontas.excluir_superconta(self.nubank, "2026-12", "em_diante")                 # livre: sim
        self.assertEqual(self.competencias(), ["2026-09", "2026-10", "2026-11"])


# ============================================================================================ D6
class TestD6Parcelas(Dados):
    """Geladeira: R$ 600,00 em 6 parcelas de 07/2026 a 12/2026 (julho e agosto já vencidas)."""

    def setUp(self):
        super().setUp()
        supercontas.adicionar_compra(self.nubank, "Geladeira", 600.0, "parcelada", "2026-07", parcelas=6)
        self.g = self.ids("Geladeira")

    def parcelas(self):
        return [v for (v,) in self.consultar("SELECT valor FROM contas WHERE nome = 'Geladeira' ORDER BY posicao")]

    def test_todas_as_livres_inclusive_as_vencidas_sem_pagamento(self):
        supercontas.editar_lancamento(self.g["2026-10"], "em_diante", "Geladeira", 900.0)
        self.assertEqual(self.parcelas(), [150.0] * 6)
        self.assertEqual([self.fatura(c)["total"] for c in ("2026-07", "2026-08")], [150.0, 150.0])

    def test_protegidas_por_pagamento_ativo_ou_estornado_nao_mudam(self):
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-08", 5000)
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-11", 5000)
        self.estornar_tudo("2026-11")
        previa = supercontas.previa_das_parcelas(self.g["2026-10"], 900.0)
        self.assertEqual([p["situacao"] for p in previa], ["recalculada", "com_pagamentos", "recalculada",
                                                            "recalculada", "com_pagamentos", "recalculada"])
        supercontas.editar_lancamento(self.g["2026-10"], "em_diante", "Geladeira", 900.0)
        self.assertEqual(self.parcelas(), [175.0, 100.0, 175.0, 175.0, 100.0, 175.0])
        self.assertEqual([p["depois"] for p in previa], self.parcelas())

    def test_centavos_e_soma_exata(self):
        supercontas.editar_lancamento(self.g["2026-12"], "somente", "Geladeira", 1000.01)
        self.assertEqual(self.parcelas(), [166.71, 166.66, 166.66, 166.66, 166.66, 166.66])
        self.assertEqual(sum(db.centavos_de(v) for v in self.parcelas()), 100001)

    def test_minimo_de_um_centavo_por_livre(self):
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 100)
        self.sem_mudar(lambda: supercontas.editar_lancamento(self.g["2026-10"], "em_diante", "Geladeira", 100.04),
                       supercontas.ValorInvalidoError)                   # 100 protegida + 5 livres x 0,01
        supercontas.editar_lancamento(self.g["2026-10"], "em_diante", "Geladeira", 100.05)
        self.assertEqual(self.parcelas(), [0.01, 0.01, 100.0, 0.01, 0.01, 0.01])

    def test_sem_parcela_livre(self):
        for c in self.g:
            supercontas.registrar_pagamento_da_fatura(self.nubank, c, 100)
        self.sem_mudar(lambda: supercontas.editar_lancamento(self.g["2026-10"], "em_diante", "Geladeira", 900.0),
                       supercontas.SemParcelasLivresError)

    def test_compatibilidade_com_o_total_informado(self):  # D4 vale também para o recálculo
        # Setembro: total 900 (800 + a parcela de 100 adicionada); com o Mercado, 200 livres.
        supercontas.detalhar_compra(self.nubank, "Mercado", 600.0, "unica", "2026-09")
        self.assertEqual(self.valores("2026-09"), (900.0, 700.0, 200.0))
        self.sem_mudar(lambda: supercontas.editar_lancamento(self.g["2026-10"], "em_diante", "Geladeira", 1806.0),
                       supercontas.CompraAcimaDoTotalError)              # 301 em setembro: 901 > 900
        supercontas.editar_lancamento(self.g["2026-10"], "em_diante", "Geladeira", 1800.0)  # 300: cabe
        self.assertEqual(self.valores("2026-09"), (900.0, 900.0, 0.0))


# ============================================================================================ D7
class TestD7Graficos(Dados):
    def grafico(self, competencia="2026-09"):
        itens = db.gastos_por_categoria(self.usuario, f"{competencia}-01", f"{competencia}-31")
        return {(i["categoria_id"], i["nome"]): i["total"] for i in itens}

    def test_categoria_real_e_da_superconta(self):
        cartao = self.cat["Cartão de crédito"]
        self.assertEqual(supercontas.obter_superconta(self.nubank)["categoria_id"], cartao)  # E2: automática
        supercontas.detalhar_compra(self.nubank, "Farmácia", 100.0, "unica", "2026-09", categoria_id=self.cat["Saúde"])
        supercontas.detalhar_compra(self.nubank, "Feira", 50.0, "unica", "2026-09")      # herda
        self.assertEqual(self.grafico(), {(self.cat["Saúde"], "Saúde"): 100.0, (cartao, "Cartão de crédito"): 700.0})

    def test_sem_categoria_soma_num_unico_item(self):
        db.criar_conta_unica(self.usuario, "Avulsa", 70.0, "2026-09-05")
        supercontas.detalhar_compra(self.nubank, "Feira", 50.0, "unica", "2026-09")
        outra = supercontas.criar_superconta(self.usuario, "Inter", 300.0, "2026-09-10")
        supercontas.detalhar_compra(outra, "Farmácia", 100.0, "unica", "2026-09", categoria_id=self.cat["Saúde"])
        g = self.grafico()
        # E2 (D03): as supercontas têm a "Cartão de crédito"; em "Sem categoria" sobra só a conta comum.
        self.assertEqual(g, {(None, "Sem categoria"): 70.0, (self.cat["Saúde"], "Saúde"): 100.0,
                             (self.cat["Cartão de crédito"], "Cartão de crédito"): 1000.0})
        self.assertFalse(any(str(chave).startswith("f1-superconta") for chave, _ in g))
        self.assertEqual(round(sum(g.values()), 2), db.totais_por_mes(self.usuario, "2026-09", "2026-09")["2026-09"])

    def test_mesma_categoria_de_duas_supercontas_um_segmento(self):
        cartao = self.cat["Cartão de crédito"]
        supercontas.criar_superconta(self.usuario, "Inter", 300.0, "2026-09-10")  # E2: as duas com a "Cartão"
        self.assertEqual(self.grafico(), {(cartao, "Cartão de crédito"): 1100.0})

    def test_nao_detalhado_zero_nao_vira_fatia(self):
        supercontas.detalhar_compra(self.nubank, "Farmácia", 800.0, "unica", "2026-09", categoria_id=self.cat["Saúde"])
        self.assertEqual(self.grafico(), {(self.cat["Saúde"], "Saúde"): 800.0})
        self.assertEqual(self.fatura()["nao_detalhado"], 0.0)  # o saldo interno continua existindo (zero)

    def test_excedente_gerado_nao_duplica(self):
        supercontas.adicionar_compra(self.nubank, "Internet", 100.0, "mensal", "2026-09", categoria_id=self.cat["Lazer"])
        supercontas.definir_total(self.nubank, "2027-10", 60.0)
        supercontas.gerar_e_sincronizar(self.usuario, "2027-10")
        self.assertEqual(self.grafico("2027-10"), {(self.cat["Lazer"], "Lazer"): 100.0})  # nada a mais


# ============================================================================================ telas
class BaseTelas(Base):
    """Nubank (Cartão de crédito): setembro com total 800 -> 900 com a Luz do sítio (variável, 100 em setembro,
    pendente de outubro a dezembro). Outubro (previsão): TV 100 + Assinaturas 40 + Luz pendente = R$ 140,00."""

    def popular_f1(self, usuario):
        super().popular_f1(usuario)
        supercontas.adicionar_compra(self.sc, "Luz do sítio", 100.0, "mensal", "2026-09", termino="2026-12",
                                     variavel=True)
        self.luz = dict(db.conectar().execute(
            "SELECT substr(data_vencimento, 1, 7), id FROM contas WHERE nome = 'Luz do sítio'").fetchall())

    def ir_para(self, pagina, competencia):
        self.ir_para_detalhes(pagina)
        atual = "2026-09"
        while atual < competencia:
            self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
            atual = supercontas.somar_meses(atual, 1)

    def pagamentos(self):
        return db.conectar().execute("SELECT conta_id, valor_centavos FROM pp_pagamentos ORDER BY id").fetchall()

    def linhas_inicio(self, pagina, nome):
        return [c for c in self.todos(pagina) if isinstance(c, ft.Container)
                and c.data in ("linha_conta", "linha_conta_empilhada") and nome in " ".join(self.textos(pagina, c))]


class TestTelasD1D2(BaseTelas):
    def test_pagar_total_da_fatura_com_pendente(self):
        pagina = self.abrir()
        self.ir_para(pagina, "2026-10")
        self.clicar(pagina, self.por_data(pagina, "f1_marcar_como_paga"))
        dialogo = self.dialogo(pagina)
        self.assertIn("Total conhecido", self.textos(pagina, dialogo))
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Pagar total da fatura — R$\u00a0140,00"))
        self.assertEqual([v for _, v in self.pagamentos()], [14000])
        f = supercontas.obter_fatura(self.sc, "2026-10")
        self.assertEqual((f["status"], f["quitada"]), ("pago", False))
        aviso = " ".join(self.textos(pagina, self.por_data(pagina, "f1_aviso_valores_pendentes")))
        self.assertIn("Os pagamentos cobrem o total conhecido", aviso)

    def test_verificar_com_uma_pendente_abre_a_compra_sem_pagar(self):
        pagina = self.abrir()
        self.ir_para(pagina, "2026-10")
        self.clicar(pagina, self.por_data(pagina, "f1_marcar_como_paga"))
        self.clicar(pagina, self.por_data(pagina, "f1_verificar_valor_pendente", raiz=self.dialogo(pagina)))
        self.assertIsNotNone(self.por_data(pagina, "f1_editar_compra"))
        self.assertEqual(self.campo(pagina, "Valor por mês").value, "")      # a pendente, com o campo vazio
        self.assertEqual(self.pagamentos(), [])

    def test_verificar_com_varias_pendentes_lista_para_escolher(self):
        pagina = self.abrir()
        supercontas.adicionar_compra(self.sc, "Gás", 30.0, "mensal", "2026-09", termino="2026-12", variavel=True)
        gas_out = db.conectar().execute("SELECT id FROM contas WHERE nome = 'Gás' AND data_vencimento LIKE '2026-10%'"
                                        ).fetchone()[0]
        self.ir_para(pagina, "2026-10")
        self.clicar(pagina, self.por_data(pagina, "f1_marcar_como_paga"))
        self.clicar(pagina, self.por_data(pagina, "f1_verificar_valor_pendente", raiz=self.dialogo(pagina)))
        dialogo = self.dialogo(pagina)
        self.assertEqual(dialogo.data, "f1_dialogo_escolher_pendente")
        escolhas = [c for c, _ in percorrer_dialogo(dialogo) if isinstance(c, ft.ListTile)]
        self.assertEqual(len(escolhas), 2)
        self.assertTrue(all(e.on_click is not None for e in escolhas))      # ativáveis pelo teclado (Enter)
        self.clicar(pagina, self.por_data(pagina, f"f1_escolher_pendente_{gas_out}", raiz=dialogo))
        self.assertIsNotNone(self.por_data(pagina, "f1_editar_compra"))
        self.assertEqual(self.campo(pagina, "Nome da compra").value, "Gás")
        self.assertEqual(self.pagamentos(), [])

    def test_parcial_igual_ao_saldo_conhecido_pela_tela(self):
        pagina = self.abrir()
        self.ir_para(pagina, "2026-10")
        self.clicar(pagina, self.por_data(pagina, "f1_pagamento_parcial"))
        dialogo = self.dialogo(pagina)
        campo = next(c for c, _ in percorrer_dialogo(dialogo) if isinstance(c, ft.TextField) and c.label == "Valor a pagar")
        self.assertEqual(campo.helper, "Valor máximo: R$ 140,00")
        campo.value = "140,00"
        self.clicar(pagina, self.botao(pagina, "Registrar pagamento", raiz=dialogo))
        self.assertEqual([v for _, v in self.pagamentos()], [14000])

    def test_inicio_aviso_discreto_some_quando_o_valor_e_informado(self):  # D2
        pagina = self.abrir()
        supercontas.adicionar_compra(self.sc, "Gás", 30.0, "mensal", "2026-08", termino="2026-12", variavel=True)
        supercontas.marcar_fatura_como_paga(self.sc, "2026-09")                         # setembro: Gás pendente
        self.ir_para_inicio(pagina)
        linha = " ".join(self.textos(pagina, self.linhas_inicio(pagina, "Cartão do Nubank")[0]))
        self.assertIn("1 compra com valor pendente", linha)
        self.assertIn("Pago", linha)
        self.assertNotIn("Gás", linha)                                                     # sem a lista
        gas_set = db.conectar().execute("SELECT id FROM contas WHERE nome = 'Gás' AND data_vencimento LIKE "
                                        "'2026-09%'").fetchone()[0]
        supercontas.editar_lancamento(gas_set, "somente", "Gás", 0.0)
        self.ir_para_inicio(pagina)
        linha = " ".join(self.textos(pagina, self.linhas_inicio(pagina, "Cartão do Nubank")[0]))
        self.assertNotIn("com valor pendente", linha)
        self.assertTrue(supercontas.obter_fatura(self.sc, "2026-09")["quitada"])

    def test_detalhes_de_fatura_paga_com_pendente(self):  # D2
        pagina = self.abrir()
        supercontas.marcar_fatura_como_paga(self.sc, "2026-10")
        self.ir_para(pagina, "2026-10")
        aviso = " ".join(self.textos(pagina, self.por_data(pagina, "f1_aviso_valores_pendentes")))
        self.assertIn("os pagamentos registrados são mantidos", aviso)
        self.assertIsNone(self.por_data(pagina, "f1_marcar_como_paga"))  # paga: só "Marcar como pendente"


class TestTelasD3(BaseTelas):
    def preencher_variavel(self, pagina, valor):
        self.abrir_formulario(pagina, "adicionar")
        self.digitar(pagina, self.campo(pagina, "Nome da compra"), "Água")
        self.configurar_tipo(pagina, "mensal")
        self.clicar(pagina, self.por_data(pagina, "f1_comportamento_variavel"))
        self.digitar(pagina, self.por_data(pagina, "f1_valor_compra"), valor)

    def test_campo_vazio_nao_salva(self):
        pagina = self.abrir()
        self.preencher_variavel(pagina, "")
        self.assertEqual(self.por_data(pagina, "f1_valor_compra").value, "")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        self.assertIn("Informe um valor válido.", self.textos(pagina))
        self.assertEqual(db.conectar().execute("SELECT COUNT(*) FROM contas WHERE nome = 'Água'").fetchone()[0], 0)

    def test_zero_informado_salva_como_valor_conhecido(self):
        pagina = self.abrir()
        self.preencher_variavel(pagina, "0,00")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        linhas = db.conectar().execute(
            "SELECT substr(data_vencimento, 1, 7), valor, id IN (SELECT conta_id FROM ocorrencias_valor_pendente) "
            "FROM contas WHERE nome = 'Água' ORDER BY 1").fetchall()
        self.assertEqual(linhas[0], ("2026-09", 0.0, 0))
        self.assertTrue(all(p == 1 for _, _, p in linhas[1:]))


class TestTelasD4D5(BaseTelas):
    def test_fatura_paga_com_excedente_gerado_avisa_e_leva_a_editar_o_total(self):  # 7.4
        pagina = self.abrir()
        supercontas.marcar_fatura_como_paga(self.sc, "2026-09")
        preparar_excedente_gerado(self.sc, "Show", 400.0, "unica", "2026-09")
        self.ir_para_detalhes(pagina)
        aviso = " ".join(self.textos(pagina, self.por_data(pagina, "f1_aviso_conciliacao")))
        self.assertIn("A fatura continua paga em relação ao total informado", aviso)
        self.assertIsNone(self.botao(pagina, "Acrescentar a diferença ao total"))
        self.clicar(pagina, self.por_data(pagina, "f1_editar_total_excedente"))
        self.assertIsNotNone(self.por_data(pagina, "f1_valor_edicao_superconta"))

    def test_excluir_compra_de_fatura_com_pagamento_sem_botao(self):  # 8.1 / 8.7
        pagina = self.abrir()
        supercontas.registrar_pagamento_da_fatura(self.sc, "2026-09", 1000)
        self.ir_para_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, f"f1_excluir_compra_{self.mercado}"))
        dialogo = self.dialogo(pagina)
        motivo = " ".join(self.textos(pagina, self.por_data(pagina, "f1_efeito_excluir_somente", raiz=dialogo)))
        self.assertIn("pagamentos registrados", motivo)
        self.assertEqual([a.content for a in dialogo.actions], ["Cancelar"])

    def test_escopo_que_alcanca_protegida_aparece_sem_botao(self):  # 8.5 / 8.7
        pagina = self.abrir()
        supercontas.registrar_pagamento_da_fatura(self.sc, "2026-10", 1000)
        self.ir_para_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, f"f1_compra_{self.streaming}"))
        self.digitar(pagina, self.campo(pagina, "Nome da compra"), "Streaming")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_edicao_compra"))
        dialogo = self.dialogo(pagina)
        self.assertEqual([a.content for a in dialogo.actions], ["Cancelar", "Somente este mês"])
        motivo = " ".join(self.textos(pagina, self.por_data(pagina, "f1_efeito_escopo_em_diante", raiz=dialogo)))
        self.assertIn("Não é possível: A alteração alcançaria a fatura de outubro de 2026", motivo)
        self.assertIn("a partir da fatura de novembro de 2026", motivo)


class TestTelasD7(BaseTelas):
    def test_compras_nao_detalhadas_aparece_com_zero(self):
        pagina = self.abrir()
        supercontas.detalhar_compra(self.sc, "Resto", 260.0, "unica", "2026-09")  # setembro: 900 - 640
        self.ir_para_detalhes(pagina)
        linha = self.por_data(pagina, "f1_linha_nao_detalhado")
        self.assertIsNotNone(linha)
        self.assertIn("Compras não detalhadas", self.textos(pagina, linha))
        self.assertIn("0,00", " ".join(self.textos(pagina, linha)))


class TestLegibilidadeD1D7(BaseTelas):
    """Os diálogos e avisos novos nos dois temas, em 380 px e em 1000 px (contraste e textos)."""

    def percorrer(self, pagina, paleta, largura):
        pagina.width = largura
        supercontas.adicionar_compra(self.sc, "Gás", 30.0, "mensal", "2026-09", termino="2026-12", variavel=True)
        self.ir_para(pagina, "2026-10")
        self.registrar(pagina, f"Detalhes com pendentes ({largura})", paleta)
        self.clicar(pagina, self.por_data(pagina, "f1_marcar_como_paga"))
        self.registrar(pagina, f"Pagar total da fatura ({largura})", paleta)
        self.clicar(pagina, self.por_data(pagina, "f1_verificar_valor_pendente", raiz=self.dialogo(pagina)))
        self.registrar(pagina, f"Escolher compra pendente ({largura})", paleta)
        self.fechar_dialogos(pagina)
        supercontas.registrar_pagamento_da_fatura(self.sc, "2026-09", 1000)
        preparar_excedente_gerado(self.sc, "Show", 400.0, "unica", "2026-09")
        self.clicar(pagina, self.por_data(pagina, "f1_fatura_anterior"))
        self.registrar(pagina, f"Compras acima do total ({largura})", paleta)
        self.clicar(pagina, self.por_data(pagina, f"f1_excluir_compra_{self.mercado}"))
        self.registrar(pagina, f"Exclusão protegida ({largura})", paleta)
        self.fechar_dialogos(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_marcar_como_paga"))
        self.registrar(pagina, f"Quitação bloqueada ({largura})", paleta)
        self.fechar_dialogos(pagina)
        self.ir_para_inicio(pagina)
        self.registrar(pagina, f"Início ({largura})", paleta)

    def test_claro_380(self):
        self.percorrer(self.abrir(), CLARO, 380)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=7)

    def test_claro_1000(self):
        self.percorrer(self.abrir(), CLARO, 1000)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=7)

    def test_escuro_380(self):
        self.percorrer(self.abrir(escuro=True), ESCURO, 380)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=7)

    def test_escuro_1000(self):
        self.percorrer(self.abrir(escuro=True), ESCURO, 1000)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=7)

    def test_acoes_dos_dialogos_novos_tem_nome(self):
        pagina = self.abrir()
        self.ir_para(pagina, "2026-10")
        self.clicar(pagina, self.por_data(pagina, "f1_marcar_como_paga"))
        for acao in self.dialogo(pagina).actions:
            self.assertTrue(isinstance(acao.content, str) and acao.content)  # nome acessível e foco pelo Tab
            self.assertIsNot(acao.disabled, True)


if __name__ == "__main__":
    unittest.main()
