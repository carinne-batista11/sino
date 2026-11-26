"""
F1 EXPERIMENTAL (B4) — consultas de Início, Próximas, Contas em atraso, Ver
status e Gráfico com supercontas, sobre a Sino 6.11.

Porte dos 12 testes do protótipo de 26/10/2026 reservados para esta etapa e
testes novos: equivalência (contas comuns exatamente como na 6.11, com ou sem
as tabelas da F1) e ausência de contagem dupla em todas as visões, inclusive
com pagamentos parciais oficiais.

Regra de categoria (decisão da autora, 26/10/2026, alternativa b): compras
pela categoria delas; o não detalhado ("+ <superconta>") na categoria da
superconta; sem categoria, em "Sem categoria" (D7, 13/11/2026: antes era uma fatia
"<superconta> (sem detalhamento)"). Fatura
pendente de conciliação (situação 9): o gráfico mostra as compras pelo valor
real e o total não sobe sozinho.
"""

import unittest

from apoio_banco import TesteComBancoTemporario, db
from test_f1_supercontas import TesteSupercontas

import pagamentos
import supercontas

SEM_CATEGORIA = "Sem categoria"  # D7: o não detalhado de superconta sem categoria
# E2 (D03, 25/11/2026): toda superconta em crédito tem a "Cartão de crédito"; o que ia para "Sem categoria"
# pela superconta sem categoria (D7) passa a ir para ela.
CARTAO = "Cartão de crédito"


class TesteConsultas(TesteSupercontas):
    def periodo(self, competencia):
        ano, mes = map(int, competencia.split("-"))
        fim = 31 if mes in (1, 3, 5, 7, 8, 10, 12) else 30 if mes != 2 else 28
        return f"{competencia}-01", f"{competencia}-{fim:02d}"

    def grafico(self, competencia="2026-09"):
        return {i["nome"]: i["total"] for i in db.gastos_por_categoria(self.usuario, *self.periodo(competencia))}

    def conferir_sem_contagem_dupla(self, competencia="2026-09"):
        """Total do mês = soma das linhas de Início = soma do gráfico = total do mês no comparativo."""
        inicio, fim = self.periodo(competencia)
        total, _ = db.resumo_do_periodo(self.usuario, inicio, fim)
        inicio_linhas = round(sum(c["valor"] for c in db.listar_contas(self.usuario, competencia)), 2)
        grafico = round(sum(i["total"] for i in db.gastos_por_categoria(self.usuario, inicio, fim)), 2)
        mes = db.totais_por_mes(self.usuario, competencia, competencia).get(competencia, 0)
        self.assertEqual((total, total, total), (inicio_linhas, grafico, mes), competencia)
        return total


# ======================================================================
#  Porte dos 12 testes do protótipo reservados para a B4
# ======================================================================
class TestSemContagemDupla(TesteConsultas):
    def montar(self):
        db.criar_conta_unica(self.usuario, "Dentista", 250.0, "2026-09-22", categoria_id=self.cat["Saúde"])
        db.criar_serie_recorrente(self.usuario, "Aluguel", 1000.0, "2026-09-10", "mensal", data_termino="2026-12",
                                  categoria_id=self.cat["Moradia"])
        self.lancar("Mercado", 400.0, categoria="Moradia")
        self.lancar("Geladeira", 600.0, "parcelada", "2026-09", categoria="Moradia", parcelas=3)
        self.lancar("Assinaturas", 40.0, "mensal", "2026-09", categoria="Assinaturas", termino="2026-12")
        self.lancar("Loja", 60.0, "parcelada", "2026-10", parcelas=2, nao_detalhado=True)
        inter = supercontas.criar_superconta(self.usuario, "Cartão Inter", 300.0, "2026-10-05")
        supercontas.criar_lancamento(inter, "Farmácia", 100.0, "unica", "2026-10", categoria_id=self.cat["Saúde"])

    def test_totais_iguais_em_todas_as_visoes_mes_a_mes(self):
        self.montar()
        esperado = {"2026-09": 2050.0, "2026-10": 1570.0, "2026-11": 1270.0, "2026-12": 1040.0}
        for competencia, total in esperado.items():
            self.assertEqual(self.conferir_sem_contagem_dupla(competencia), total, competencia)
        anual = dict(db.totais_por_ano(self.usuario))[2026]
        self.assertEqual(anual, sum(esperado.values()))
        grafico_anual = round(sum(i["total"] for i in db.gastos_por_categoria(self.usuario, "2026-01-01", "2026-12-31")), 2)
        self.assertEqual(grafico_anual, anual)

    def test_inicio_mostra_uma_linha_por_superconta(self):
        self.montar()
        contas = db.listar_contas(self.usuario, "2026-10")
        self.assertEqual(sorted((c["nome"], c["superconta"]) for c in contas),
                         [("Aluguel", False), ("Cartão Inter", True), ("Cartão do Nubank", True)])

    def test_grafico_de_outubro_por_categoria_real(self):
        self.montar()
        self.assertEqual(self.grafico("2026-10"), {
            "Moradia": 1200.0,       # Aluguel + parcela da geladeira
            "Assinaturas": 40.0,
            "Saúde": 100.0,       # Farmácia (Inter)
            CARTAO: 230.0,   # E2: Nubank (estimativa: só a despesa não detalhada, 30) + Inter (200)
        })


class TestGraficoEMarcas(TesteConsultas):
    def test_descendente_sem_categoria_vai_para_a_categoria_da_modalidade(self):  # E2: era "Sem categoria"
        self.lancar("Avulso", 300.0)
        self.assertEqual(self.grafico(), {CARTAO: 800.0})

    def test_exemplo_da_especificacao(self):
        self.lancar("Mercado", 400.0, categoria="Moradia")
        self.lancar("Roupas", 200.0, categoria="Beleza")
        self.assertEqual(self.grafico(), {"Moradia": 400.0, "Beleza": 200.0, CARTAO: 200.0})  # E2
        self.assertEqual(self.conferir_sem_contagem_dupla(), 800.0)

    def test_despesa_nao_detalhada_entra_no_nome_da_superconta(self):
        self.lancar("Mercado", 400.0, categoria="Moradia")
        self.lancar("Compra não detalhada", 100.0, nao_detalhado=True)
        self.assertEqual(self.grafico(), {"Moradia": 400.0, CARTAO: 400.0})  # E2
        self.conferir_sem_contagem_dupla()

    def test_inicio_marca_a_fatura(self):
        supercontas.definir_total(self.nubank, "2026-11", 100.0)
        self.lancar("Show", 150.0, "unica", "2026-11", categoria="Lazer")
        contas = db.listar_contas(self.usuario, "2026-11")
        self.assertEqual([(c["valor"], c["conciliacao_pendente"], c["estimativa"]) for c in contas],
                         [(100.0, True, False)])
        self.assertFalse(db.listar_contas(self.usuario, "2026-09")[0]["conciliacao_pendente"])
        self.lancar("Assinaturas", 40.0, "unica", "2026-12")
        self.assertEqual([(c["estimativa"], c["superconta"]) for c in db.listar_contas(self.usuario, "2026-12")],
                         [(True, True)])
        self.definir_hoje(db.date(2026, 11, 25))
        self.assertTrue(db.listar_contas_atrasadas(self.usuario)[-1]["conciliacao_pendente"])

    def test_conciliacao_pendente_grafico_nao_oculta_e_total_nao_aumenta(self):
        supercontas.definir_total(self.nubank, "2026-11", 100.0)
        self.lancar("Show", 150.0, "unica", "2026-11", categoria="Lazer")
        self.assertEqual(self.grafico("2026-11"), {"Lazer": 150.0})
        self.assertEqual(db.resumo_do_periodo(self.usuario, "2026-11-01", "2026-11-30"), (100.0, 0))


class TestCategoriaDaSuperconta(TesteConsultas):
    """Decisão da autora (26/10/2026, alternativa b)."""

    def setUp(self):
        super().setUp()
        # E2 (D03): a "Cartão de crédito" é atribuída na criação (antes, por Editar superconta).
        self.assertEqual(supercontas.obter_superconta(self.nubank)["categoria_id"], self.cat["Cartão de crédito"])

    def test_exemplo_da_autora(self):
        self.lancar("Mercado", 400.0, categoria="Moradia")
        self.lancar("Roupas", 200.0, categoria="Beleza")
        self.assertEqual(self.grafico(), {"Moradia": 400.0, "Beleza": 200.0, "Cartão de crédito": 200.0})
        self.assertEqual(self.conferir_sem_contagem_dupla(), 800.0)

    def test_despesa_nao_detalhada_e_residuo_na_categoria_herdada(self):
        self.lancar("Mercado", 400.0, categoria="Moradia")
        self.lancar("Loja", 100.0, nao_detalhado=True)
        self.assertEqual(self.grafico(), {"Moradia": 400.0, "Cartão de crédito": 400.0})

    def test_soma_com_contas_comuns_da_mesma_categoria(self):
        db.criar_conta_unica(self.usuario, "Anuidade", 50.0, "2026-09-05", categoria_id=self.cat["Cartão de crédito"])
        self.lancar("Mercado", 400.0, categoria="Moradia")
        self.assertEqual(self.grafico(), {"Moradia": 400.0, "Cartão de crédito": 450.0})
        self.assertEqual(self.conferir_sem_contagem_dupla(), 850.0)

    # Regra substituída em 03/11/2026: até a B5, a compra sem categoria própria
    # ia para "Sem categoria" (teste test_descendente_sem_categoria_nao_herda);
    # a autora pediu a herança da categoria da superconta.
    def test_descendente_sem_categoria_herda_a_da_superconta(self):
        self.lancar("Avulso", 300.0)
        self.assertEqual(self.grafico(), {"Cartão de crédito": 800.0})
        self.assertEqual(self.conferir_sem_contagem_dupla(), 800.0)

    def test_exemplo_da_autora_com_heranca(self):
        # Faculdade (categoria Faculdade), Açaí (Lazer), Feira (sem categoria própria).
        self.lancar("Estudos", 300.0, categoria="Estudos")
        self.lancar("Açaí", 50.0, categoria="Lazer")
        self.lancar("Feira", 150.0)
        self.assertEqual(self.grafico(), {"Estudos": 300.0, "Lazer": 50.0, "Cartão de crédito": 450.0})
        self.assertEqual(self.conferir_sem_contagem_dupla(), 800.0)

    def test_heranca_nao_grava_categoria_na_compra(self):
        feira = self.lancar("Feira", 150.0)
        self.assertIsNone(self.consultar("SELECT categoria_id FROM contas WHERE id = ?", (feira,))[0][0])
        l = supercontas.obter_lancamento(feira)
        self.assertEqual((l["categoria_id"], l["categoria_efetiva_id"], l["categoria_herdada"]),
                         (None, self.cat["Cartão de crédito"], True))

    def test_heranca_acompanha_a_categoria_atual_da_superconta(self):
        # E2 (D03): a categoria não se edita mais pela tela; a herança continua dinâmica (lida na hora) e a
        # rotina das categorias padrão devolve a superconta à categoria da modalidade.
        self.lancar("Feira", 150.0)
        self.executar("UPDATE f1_supercontas SET categoria_id = ? WHERE id = ?", (self.cat["Moradia"], self.nubank))
        self.assertEqual(self.grafico(), {"Moradia": 800.0})
        self.assertEqual(db.garantir_categorias_padrao(), {"marcadas": 0, "criadas": 0, "supercontas": 1})
        self.assertEqual(self.grafico(), {CARTAO: 800.0})

    def test_heranca_vale_para_recorrente_e_parcelada(self):
        self.lancar("Assinaturas", 40.0, "mensal", "2026-09")
        self.lancar("Celular", 600.0, "parcelada", "2026-09", parcelas=3)
        self.assertEqual(self.grafico(), {"Cartão de crédito": 800.0})
        self.assertEqual(self.grafico("2026-10"), {"Cartão de crédito": 240.0})

    def test_categoria_propria_nunca_e_trocada_pela_herdada(self):
        self.lancar("Estudos", 300.0, categoria="Estudos")
        l = supercontas.obter_fatura(self.nubank, "2026-09")["lancamentos"][0]
        self.assertEqual((l["categoria_efetiva_id"], l["categoria_herdada"]), (self.cat["Estudos"], False))

    def test_categoria_da_superconta_nao_pode_ser_excluida(self):  # E2 (D03): antes a compra ia a "Sem categoria"
        self.lancar("Feira", 150.0)
        with self.assertRaises(db.CategoriaProtegidaError):
            db.excluir_categoria(self.usuario, self.cat["Cartão de crédito"])
        self.assertEqual(self.grafico(), {CARTAO: 800.0})

    def test_contas_comuns_sem_categoria_nao_herdam_nada(self):
        db.criar_conta_unica(self.usuario, "Avulsa", 70.0, "2026-09-05")
        self.lancar("Feira", 150.0)
        self.assertEqual(self.grafico(), {"Sem categoria": 70.0, "Cartão de crédito": 800.0})

    def test_estimativa_so_com_despesa_nao_detalhada(self):
        self.lancar("Anuidade", 120.0, "anual", "2026-11", nao_detalhado=True)
        self.assertEqual(self.grafico("2026-11"), {"Cartão de crédito": 120.0})
        self.conferir_sem_contagem_dupla("2026-11")

    def test_varias_faturas_no_ano(self):
        self.lancar("Mercado", 400.0, categoria="Moradia")
        self.lancar("Assinaturas", 40.0, "mensal", "2026-10", termino="2026-12", categoria="Assinaturas")
        anual = {i["nome"]: i["total"] for i in db.gastos_por_categoria(self.usuario, "2026-01-01", "2026-12-31")}
        self.assertEqual(anual, {"Moradia": 400.0, "Assinaturas": 120.0, "Cartão de crédito": 400.0})
        self.assertEqual(round(sum(anual.values()), 2), dict(db.totais_por_ano(self.usuario))[2026])

    def test_conciliacao_pendente_nao_cria_valor_negativo(self):
        supercontas.definir_total(self.nubank, "2026-11", 100.0)
        self.lancar("Show", 150.0, "unica", "2026-11", categoria="Lazer")
        self.assertEqual(self.grafico("2026-11"), {"Lazer": 150.0})

    def test_categoria_da_modalidade_nao_vai_para_sem_categoria(self):  # E2 (D03): a exclusão é recusada
        with self.assertRaises(db.CategoriaProtegidaError):
            db.excluir_categoria(self.usuario, self.cat["Cartão de crédito"])
        self.assertEqual(self.grafico(), {CARTAO: 800.0})
        item = [i for i in db.gastos_por_categoria(self.usuario, *self.periodo("2026-09"))][0]
        self.assertEqual((item["categoria_id"], item["nome"]), (self.cat["Cartão de crédito"], CARTAO))

    def test_criar_com_categoria_e_editar(self):
        # E2 (D03): a categoria vem da modalidade na criação e Editar superconta não a muda.
        inter = supercontas.criar_superconta(self.usuario, "Inter", 300.0, "2026-09-10")
        self.assertEqual(self.grafico(), {"Cartão de crédito": 1100.0})
        supercontas.editar_superconta(inter, "2026-09", "Inter PJ")
        self.assertEqual(sorted(c["nome"] for c in db.listar_contas(self.usuario, "2026-09")),
                         ["Cartão do Nubank", "Inter PJ"])
        self.assertEqual(self.grafico(), {"Cartão de crédito": 1100.0})
        with self.assertRaises(TypeError):  # não há mais parâmetro de categoria
            supercontas.editar_superconta(inter, "2026-09", "Inter PJ", self.cat["Moradia"])


# ======================================================================
#  Novos (B4)
# ======================================================================
class TestTodasAsVisoes(TesteConsultas):
    def setUp(self):
        super().setUp()
        self.aluguel_serie, _ = db.criar_serie_recorrente(self.usuario, "Aluguel", 1000.0, "2026-09-10", "mensal",
                                                          categoria_id=self.cat["Moradia"])
        self.lancar("Mercado", 300.0, categoria="Moradia")
        self.lancar("TV", 300.0, "parcelada", "2026-09", categoria="Lazer", parcelas=3)
        self.lancar("Assinaturas", 40.0, "mensal", "2026-09", categoria="Assinaturas")

    def test_nenhuma_compra_aparece_sozinha(self):
        supercontas.gerar_e_sincronizar(self.usuario, "2027-12")
        ids_compras = {c for (c,) in self.consultar(
            "SELECT c.id FROM contas c LEFT JOIN f1_lancamentos l ON l.conta_id = c.id "
            "LEFT JOIN f1_lancamentos_series ls ON ls.serie_id = c.serie_id "
            "WHERE l.conta_id IS NOT NULL OR ls.serie_id IS NOT NULL")}
        self.assertTrue(ids_compras)
        self.definir_hoje(db.date(2027, 6, 1))
        visoes = (db.listar_contas(self.usuario), db.listar_contas_proximas(self.usuario, 400),
                  db.listar_contas_atrasadas(self.usuario))
        for visao in visoes:
            self.assertFalse(ids_compras & {c["id"] for c in visao})
        faturas = {c["id"] for c in db.listar_contas(self.usuario) if c["superconta"]}
        self.assertEqual(faturas, {c for (c,) in self.consultar("SELECT conta_id FROM f1_faturas")})

    def test_proximas_e_atrasadas_mostram_a_fatura(self):
        proximas = db.listar_contas_proximas(self.usuario, 7)  # hoje 15/09: vencem até 22/09
        self.assertEqual([(c["nome"], c["valor"], c["superconta"]) for c in proximas],
                         [("Cartão do Nubank", 800.0, True)])
        self.definir_hoje(db.date(2026, 10, 25))
        atrasadas = db.listar_contas_atrasadas(self.usuario)
        self.assertEqual([(c["nome"], c["data_vencimento"]) for c in atrasadas],
                         [("Aluguel", "2026-09-10"), ("Cartão do Nubank", "2026-09-20"),
                          ("Aluguel", "2026-10-10"), ("Cartão do Nubank", "2026-10-20")])

    def test_ver_status_do_mes(self):
        contas = db.listar_contas(self.usuario, "2026-10")
        self.assertEqual([(c["nome"], c["valor"], c["status"]) for c in contas],
                         [("Aluguel", 1000.0, "pendente"), ("Cartão do Nubank", 140.0, "pendente")])

    def test_pagamentos_parciais_da_fatura_nos_totais(self):
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 30000)
        db.marcar_conta_como_paga(db.listar_contas(self.usuario, "2026-09")[0]["id"])  # Aluguel
        fatura = [c for c in db.listar_contas(self.usuario, "2026-09") if c["superconta"]][0]
        self.assertEqual((fatura["total_pago"], fatura["saldo"], fatura["pago_parcialmente"], fatura["status"]),
                         (300.0, 500.0, True, "pendente"))
        self.assertEqual(db.resumo_do_periodo(self.usuario, *self.periodo("2026-09")), (1800.0, 1300.0))
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-09")
        self.assertEqual(db.resumo_do_periodo(self.usuario, *self.periodo("2026-09")), (1800.0, 1800.0))
        self.assertEqual(db.listar_contas_proximas(self.usuario, 7), [])

    def test_sem_contagem_dupla_em_varios_meses_e_no_ano(self):
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-10", 5000)
        supercontas.definir_total(self.nubank, "2026-11", 500.0)
        for competencia in ("2026-09", "2026-10", "2026-11", "2026-12", "2027-03"):
            self.conferir_sem_contagem_dupla(competencia)
        self.assertEqual(db.totais_por_mes(self.usuario, "2026-09", "2026-12"),
                         {"2026-09": 1800.0, "2026-10": 1140.0, "2026-11": 1500.0, "2026-12": 1040.0})
        anual = dict(db.totais_por_ano(self.usuario))[2026]
        grafico = round(sum(i["total"] for i in db.gastos_por_categoria(self.usuario, "2026-01-01", "2026-12-31")), 2)
        self.assertEqual((anual, grafico), (5480.0, 5480.0))

    def test_parcela_recalculada_reflete_em_todas_as_visoes(self):
        tv = [l for l in self.fatura("2026-10")["lancamentos"] if l["nome"] == "TV"][0]["id"]
        supercontas.editar_lancamento(tv, "em_diante", "TV", 400.0, self.cat["Lazer"])
        # D6: as três parcelas livres (inclusive a de setembro, anterior à aberta) dividem os 400.
        self.assertEqual(self.grafico("2026-11")["Lazer"], 133.33)
        self.assertEqual(self.conferir_sem_contagem_dupla("2026-11"), 1173.33)

    def test_exclusao_por_competencia_reflete_em_todas_as_visoes(self):
        supercontas.excluir_superconta(self.nubank, "2026-10", "em_diante")
        self.assertEqual(db.totais_por_mes(self.usuario, "2026-09", "2026-11"),
                         {"2026-09": 1800.0, "2026-10": 1000.0, "2026-11": 1000.0})
        self.assertEqual(self.grafico("2026-10"), {"Moradia": 1000.0})
        self.conferir_sem_contagem_dupla("2026-09")

    def test_usuario_tem_contas_e_resumo_do_usuario(self):
        outro = self.criar_usuario(email="outra@sino.com")
        self.assertFalse(db.usuario_tem_contas(outro))
        supercontas.criar_superconta(outro, "Cartão", 10.0, "2026-09-10")
        self.assertTrue(db.usuario_tem_contas(outro))
        self.assertEqual([c["nome"] for c in db.listar_contas(outro)], ["Cartão"])
        self.assertEqual(self.conferir_sem_contagem_dupla(), 1800.0)  # um usuário não vê o do outro


class TestEquivalenciaContasComuns(TesteComBancoTemporario):
    """Contas comuns (únicas, séries, pagas, parciais, atrasadas) dão exatamente
    o mesmo resultado em todas as consultas, com ou sem as tabelas da F1 e com
    supercontas de OUTRO usuário no mesmo banco."""

    def montar(self):
        self.usuario = self.criar_usuario()
        db.inicializar_categorias_padrao(self.usuario)
        cat = {c["nome"]: c["id"] for c in db.listar_categorias(self.usuario)}
        db.criar_conta_unica(self.usuario, "Dentista", 250.0, "2026-09-22", categoria_id=cat["Saúde"])
        db.criar_conta_unica(self.usuario, "Avulsa", 33.33, "2026-08-02")
        _, ids = db.criar_serie_recorrente(self.usuario, "Aluguel", 1000.0, "2026-08-10", "mensal",
                                           categoria_id=cat["Moradia"])
        db.criar_serie_recorrente(self.usuario, "IPVA", 900.0, "2026-10-05", "anual", data_termino="2028-10")
        db.marcar_conta_como_paga(ids[0], "2026-08-10")
        pagamentos.registrar_pagamento_parcial(ids[1], 40000)

    def consultas(self):
        u = self.usuario
        tirar = ("superconta", "estimativa", "conciliacao_pendente")
        limpar = lambda contas: [{k: v for k, v in c.items() if k not in tirar} for c in contas]
        return {
            "listar_todas": limpar(db.listar_contas(u)),
            "listar_mes": [limpar(db.listar_contas(u, f"2026-{m:02d}")) for m in range(8, 13)],
            "proximas": limpar(db.listar_contas_proximas(u, 30)),
            "atrasadas": limpar(db.listar_contas_atrasadas(u)),
            "resumo": [db.resumo_do_periodo(u, f"2026-{m:02d}-01", f"2026-{m:02d}-28") for m in range(8, 13)],
            "por_mes": db.totais_por_mes(u, "2026-01", "2027-12"),
            "por_ano": db.totais_por_ano(u),
            "grafico_mes": db.gastos_por_categoria(u, "2026-09-01", "2026-09-30"),
            "grafico_ano": db.gastos_por_categoria(u, "2026-01-01", "2026-12-31"),
            "tem_contas": db.usuario_tem_contas(u),
        }

    def test_mesmos_resultados_com_e_sem_f1(self):
        self.montar()
        sem_f1 = self.consultas()
        supercontas.garantir_tabelas()
        outro = self.criar_usuario(email="outra@sino.com")
        sc = supercontas.criar_superconta(outro, "Cartão", 500.0, "2026-09-20")
        supercontas.criar_lancamento(sc, "Compra", 200.0, "parcelada", "2026-09", parcelas=4)
        supercontas.registrar_pagamento_da_fatura(sc, "2026-09", 1000)
        com_f1 = self.consultas()
        self.assertEqual(com_f1, sem_f1)
        self.assertFalse(any(c["superconta"] or c["estimativa"] or c["conciliacao_pendente"]
                             for c in db.listar_contas(self.usuario)))

    def test_sem_tabelas_da_f1_as_marcas_ficam_falsas(self):
        self.montar()
        self.assertEqual({(c["superconta"], c["estimativa"], c["conciliacao_pendente"])
                          for c in db.listar_contas(self.usuario)}, {(False, False, False)})


if __name__ == "__main__":
    unittest.main()
