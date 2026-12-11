"""
F1 sobre a Sino 6.13.1 (Etapa 1, 12/11/2026) -- decisões F1-01 a F1-16 aplicadas no
porte do protótipo: migração v12, parcelamento oficial, valor variável e "Valor
pendente", excedente sem estado permanente nas operações manuais, proteção das
competências com histórico, numeração original, cancelamento, exclusão definitiva,
simulação sem cópia do banco e integridade com as exclusões oficiais.

Hoje fixo: 15/09/2026. Superconta de referência: "Cartão do Nubank", vence dia 20,
fatura de setembro com total informado de R$ 800,00 (test_f1_supercontas.TesteSupercontas).
"""

import os
import sqlite3
import tempfile
import unittest

from apoio_banco import db
from test_f1_supercontas import TesteSupercontas

import pagamentos
import supercontas


def _criar(self, nome, valor, tipo="unica", primeira="2026-09", **extra):
    """Criação pelas regras de agora (F1-07: detalhar exige caber)."""
    return supercontas.criar_lancamento(self.nubank, nome, valor, tipo, primeira, **extra)


class TestMigracaoV12(TesteSupercontas):
    """F1-01: as tabelas vêm da migração formal v12."""

    def test_banco_novo_nasce_v12_e_valido(self):
        # F1 À Vista: o banco novo nasce no schema atual -- a v14 desde a Sino 6.16 (que contém a v12).
        self.assertEqual(self.consultar("PRAGMA user_version")[0][0], 14)
        self.assertEqual(db.VERSAO_SCHEMA_ATUAL, db.VERSAO_SCHEMA_V14)
        self.assertTrue(db.validar_schema_atual(self.caminho_banco)["ok"])

    def test_v11_com_dados_recebe_a_v12_com_backup_e_dados_preservados(self):
        db.criar_conta_unica(self.usuario, "Luz", 100.0, "2026-09-10")
        serie, ids = db.criar_conta_parcelada(self.usuario, "Sofá", 600.0, 3, "2026-09-05")
        pagamentos.registrar_pagamento_parcial(ids[0], 50_00, "2026-09-05")
        # Monta um banco da Sino 6.13.1 (v11): sem nenhum objeto da F1.
        for tabela in ("f1_pagamentos_descricao", "f1_lancamentos_series", "f1_lancamentos", "f1_faturas"):
            self.executar(f"DELETE FROM {tabela}")
        self.executar("DELETE FROM contas WHERE id NOT IN (SELECT id FROM contas WHERE usuario_id = ? AND nome IN "
                      "('Luz', 'Sofá'))", (self.usuario,))
        self.executar("DELETE FROM f1_supercontas")
        import apoio_banco
        apoio_banco.remover_objetos_v12(self.executar)
        self.executar("PRAGMA user_version = 11")
        antes = {t: self.consultar(f"SELECT * FROM {t} ORDER BY 1") for t in
                 ("contas", "series_recorrencia", "parcelamentos", "pp_pagamentos", "usuarios", "categorias")}
        resultado = db.migrar_schema_v12(self.caminho_banco)
        self.assertTrue(resultado["executado"])
        self.assertIn("sino_pre_migracao_v12_", resultado["backup"])
        self.assertTrue(db._verificar_integridade_backup(resultado["backup"]))
        self.assertEqual(self.consultar("PRAGMA user_version")[0][0], 12)
        self.assertEqual({t: self.consultar(f"SELECT * FROM {t} ORDER BY 1") for t in antes}, antes)
        # F1 À Vista: o schema atual é a v13; o banco que acabou de receber a v12 é conferido pela
        # validação da própria v12 e segue para a v13.
        conexao = sqlite3.connect(self.caminho_banco)
        try:
            self.assertTrue(db._verificar_schema_v12(conexao.cursor())["ok"])
        finally:
            conexao.close()
        self.assertEqual(db.migrar_schema_v12(self.caminho_banco),
                         {"executado": False, "motivo": "já migrado", "backup": None})
        self.assertTrue(db.migrar_schema_v13(self.caminho_banco)["executado"])
        self.assertTrue(db.migrar_schema_v14(self.caminho_banco)["executado"])  # Sino 6.16
        self.assertEqual({t: self.consultar(f"SELECT * FROM {t} ORDER BY 1") for t in antes if t != "categorias"},
                         {t: v for t, v in antes.items() if t != "categorias"})
        self.assertEqual(self.consultar("SELECT id, usuario_id, nome, icone, cor FROM categorias ORDER BY 1"),
                         antes["categorias"])  # + a coluna `chave`, vazia
        self.assertTrue(db.validar_schema_atual(self.caminho_banco)["ok"])

    def test_versao_anterior_a_v11_e_recusada(self):
        self.executar("PRAGMA user_version = 10")
        with self.assertRaises(db.SchemaV12IncompativelError):
            db.migrar_schema_v12(self.caminho_banco)


class TestParcelamentoOficial(TesteSupercontas):
    """F1-02 e F1-13: a compra parcelada usa `parcelamentos` e guarda a numeração original."""

    def test_compra_parcelada_tem_o_parcelamento_oficial(self):
        conta = _criar(self, "Notebook", 1000.0, "parcelada", "2026-10", parcelas=3, modo="adicionar")
        serie = self.conta(conta)["serie_id"]
        self.assertTrue(db.serie_parcelada(serie))
        self.assertEqual(self.consultar("SELECT quantidade_original, valor_total_original_centavos FROM parcelamentos "
                                        "WHERE serie_id = ?", (serie,)), [(3, 100000)])
        self.assertEqual([l["parcela"] for c in ("2026-10", "2026-11", "2026-12")
                          for l in self.fatura(c)["lancamentos"]], [(1, 3), (2, 3), (3, 3)])
        self.assertEqual(supercontas.obter_lancamento(conta)["tipo"], "parcelada")

    def test_cancelar_preserva_a_numeracao_original(self):
        conta = _criar(self, "TV", 600.0, "parcelada", "2026-10", parcelas=6, modo="adicionar")
        terceira = self.fatura("2026-12")["lancamentos"][0]["id"]
        self.assertEqual(supercontas.cancelar_parcelada(terceira), [])
        self.assertEqual([l["parcela"] for c in ("2026-10", "2026-11") for l in self.fatura(c)["lancamentos"]],
                         [(1, 6), (2, 6)])  # não vira "1 de 2"
        self.assertNotIn("2026-12", self.competencias())
        self.assertEqual(supercontas.obter_lancamento(conta)["parcelas"], 6)
        self.assertEqual(supercontas.obter_lancamento(conta)["parcelas_restantes"], 2)

    def test_cancelar_com_parcela_em_fatura_com_historico_e_recusado(self):
        # D5 (8.3; substitui a F1-15, que cancelava as livres e preservava as protegidas).
        _criar(self, "TV", 300.0, "parcelada", "2026-10", parcelas=3, modo="adicionar")
        self.pagar_parcial("2026-11", 10.0)
        outubro = self.fatura("2026-10")["lancamentos"][0]["id"]
        antes = self.consultar("SELECT * FROM contas ORDER BY id")
        with self.assertRaises(supercontas.HistoricoProtegidoError) as erro:
            supercontas.cancelar_parcelada(outubro)
        self.assertEqual(erro.exception.competencias, ["2026-11"])
        self.assertIn("parcela 3 de 3", str(erro.exception))  # orienta a parcela permitida
        self.assertEqual(self.consultar("SELECT * FROM contas ORDER BY id"), antes)
        # Começando na parcela permitida, o cancelamento acontece; a numeração original continua.
        dezembro = self.fatura("2026-12")["lancamentos"][0]["id"]
        self.assertEqual(supercontas.cancelar_parcelada(dezembro), [])
        self.assertEqual(self.competencias(), ["2026-09", "2026-10", "2026-11"])
        self.assertEqual(self.fatura("2026-11")["lancamentos"][0]["parcela"], (2, 3))

    def test_sem_parcela_livre_depois_das_protegidas_nada_e_cancelado(self):
        _criar(self, "TV", 200.0, "parcelada", "2026-10", parcelas=2, modo="adicionar")
        self.pagar_parcial("2026-10", 10.0)
        self.pagar_parcial("2026-11", 10.0)
        antes = self.consultar("SELECT * FROM contas ORDER BY id")
        with self.assertRaises(supercontas.HistoricoProtegidoError) as erro:
            supercontas.cancelar_parcelada(self.fatura("2026-10")["lancamentos"][0]["id"])
        self.assertIsNone(erro.exception.sugestao)
        self.assertEqual(self.consultar("SELECT * FROM contas ORDER BY id"), antes)

    def test_cancelar_tudo_exclui_a_compra_inteira(self):
        conta = _criar(self, "TV", 200.0, "parcelada", "2026-10", parcelas=2, modo="adicionar")
        serie = self.conta(conta)["serie_id"]
        supercontas.excluir_lancamento(conta, "em_diante")  # "em diante" de parcelada = cancelar
        for tabela, coluna in (("contas", "serie_id"), ("parcelamentos", "serie_id"),
                               ("f1_lancamentos_series", "serie_id"), ("series_recorrencia", "id")):
            self.assertEqual(self.consultar(f"SELECT COUNT(*) FROM {tabela} WHERE {coluna} = ?", (serie,)), [(0,)])
        self.assertEqual(self.consultar("PRAGMA foreign_key_check"), [])


class TestValorVariavelEPendente(TesteSupercontas):
    """F1-03 a F1-06: recorrência variável; pendente conta 0; definir o valor recalcula."""

    def test_variavel_primeira_com_valor_e_demais_pendentes_contam_zero(self):
        _criar(self, "Luz", 150.0, "mensal", "2026-10", termino="2026-12", variavel=True, modo="adicionar")
        self.assertEqual([self.fatura(c)["total"] for c in ("2026-10", "2026-11", "2026-12")], [150.0, 0.0, 0.0])
        novembro = self.fatura("2026-11")["lancamentos"][0]
        self.assertTrue(novembro["valor_pendente"])
        self.assertTrue(db.conta_com_valor_pendente(novembro["id"]))
        self.assertTrue(self.fatura("2026-11")["existe"])  # a fatura estimada continua existindo

    def test_definir_o_pendente_recalcula_a_fatura_estimada(self):
        _criar(self, "Luz", 150.0, "mensal", "2026-10", termino="2026-12", variavel=True, modo="adicionar")
        novembro = self.fatura("2026-11")["lancamentos"][0]["id"]
        supercontas.editar_lancamento(novembro, "somente", "Luz", 170.0)
        self.assertEqual(self.fatura("2026-11")["total"], 170.0)
        self.assertFalse(db.conta_com_valor_pendente(novembro))
        self.assertEqual(self.fatura("2026-12")["total"], 0.0)  # as outras pendências não mudam

    def test_definir_o_pendente_em_fatura_com_pagamento_reabre_e_preserva(self):
        # Etapa 1C (Obs. 15): uma fatura com compra pendente não pode mais ser quitada; o estado "fatura paga
        # com uma pendente" só surge quando a compra variável chega DEPOIS do pagamento (como aqui).
        _criar(self, "Mercado", 50.0, "unica", "2026-11", modo="adicionar")
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-11", "2026-09-15")
        _criar(self, "Luz", 150.0, "mensal", "2026-10", termino="2026-12", variavel=True, modo="adicionar")
        self.assertEqual(self.fatura("2026-11")["status"], "pago")
        self.assertFalse(self.fatura("2026-11")["quitada"])  # pago, mas não integralmente: há uma pendente
        pago = self.consultar("SELECT * FROM pp_pagamentos ORDER BY id")
        luz = [l for l in self.fatura("2026-11")["lancamentos"] if l["nome"] == "Luz"][0]["id"]
        supercontas.editar_lancamento(luz, "somente", "Luz", 120.0)
        f = self.fatura("2026-11")
        self.assertEqual((f["total"], f["total_pago"], f["saldo_devedor"], f["status"]), (170.0, 50.0, 120.0, "pendente"))
        self.assertEqual(self.consultar("SELECT * FROM pp_pagamentos ORDER BY id"), pago)


class TestExcedenteManualF107(TesteSupercontas):
    """F1-07/D4: operação manual nunca deixa compras acima do total informado (sem "Acrescentar")."""

    def test_detalhar_que_nao_cabe_nao_grava(self):
        antes = self.consultar("SELECT * FROM contas ORDER BY id")
        with self.assertRaises(supercontas.DetalhamentoAcimaDoDisponivelError):
            _criar(self, "Sofá", 900.0)  # detalhar é o padrão
        self.assertEqual(self.consultar("SELECT * FROM contas ORDER BY id"), antes)
        self.assertFalse(self.fatura()["pendente_conciliacao"])

    def test_detalhar_nao_tem_mais_o_acrescentar(self):  # D4 (substitui "acrescentar sobe só o que falta")
        with self.assertRaises(TypeError):
            _criar(self, "Sofá", 900.0, acrescentar_diferenca=True, diferenca_esperada=100.0)
        self.assertEqual(self.valores(), (800.0, 0.0, 800.0))

    def test_adicionar_nunca_cria_excedente(self):
        _criar(self, "Sofá", 900.0, modo="adicionar")
        f = self.fatura()
        self.assertEqual((f["total"], f["excedente"], f["pendente_conciliacao"]), (1700.0, 0.0, False))

    def test_editar_acima_do_total_recusa_e_o_total_so_muda_em_editar_superconta(self):  # D4
        compra = _criar(self, "Mercado", 700.0)
        with self.assertRaises(supercontas.CompraAcimaDoTotalError) as erro:
            supercontas.editar_lancamento(compra, "somente", "Mercado", 850.0)
        self.assertIn("Editar superconta", str(erro.exception))
        self.assertEqual(self.valores(), (800.0, 700.0, 100.0))
        supercontas.editar_superconta(self.nubank, "2026-09", "Cartão do Nubank", total=850.0)
        supercontas.editar_lancamento(compra, "somente", "Mercado", 850.0)
        self.assertEqual(self.valores(), (850.0, 850.0, 0.0))


class TestProtecaoDePagamentos(TesteSupercontas):
    """F1-08 a F1-12 e F1-16."""

    def test_total_nunca_abaixo_das_compras_nem_do_pago(self):
        _criar(self, "Mercado", 300.0)
        self.pagar_parcial("2026-09", 500.0)
        with self.assertRaises(supercontas.TotalMenorQueLancamentosError):
            supercontas.definir_total(self.nubank, "2026-09", 250.0)
        with self.assertRaises(db.ValorMenorQuePagoError):
            supercontas.definir_total(self.nubank, "2026-09", 400.0)
        supercontas.definir_total(self.nubank, "2026-09", 500.0)
        self.assertEqual(self.fatura()["status"], "pago")  # F1-09: pagamentos líquidos = total

    def test_estorno_reabre_e_preserva_o_historico(self):
        self.pagar_parcial("2026-09", 800.0)
        self.assertEqual(self.fatura()["status"], "pago")
        situacao = supercontas.situacao_da_fatura(self.nubank, "2026-09")
        p = situacao["ativos"][0]
        pagamentos.estornar_pagamento(p["id"], (p["valor_centavos"], p["data_pagamento"]))
        f = self.fatura()
        self.assertEqual((f["status"], f["total_pago"]), ("pendente", 0.0))
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM pp_pagamentos")[0][0], 1)

    def test_estimativa_vazia_com_historico_fica_e_nao_e_divida(self):
        compra = _criar(self, "Mercado", 50.0, "unica", "2026-10", modo="adicionar")
        self.pagar_parcial("2026-10", 50.0)
        p = supercontas.situacao_da_fatura(self.nubank, "2026-10")["ativos"][0]
        pagamentos.estornar_pagamento(p["id"], (p["valor_centavos"], p["data_pagamento"]))
        # D5 (8.1): com o estorno no histórico, a competência é protegida -- a compra não sai.
        with self.assertRaises(supercontas.HistoricoProtegidoError):
            supercontas.excluir_lancamento(compra)
        self.assertEqual(self.fatura("2026-10")["total"], 50.0)
        # F1-10 (dados anteriores à D5): a estimativa que ficou vazia com histórico continua fora das dívidas.
        # PREPARAÇÃO: o estado é montado direto no banco, como os dados gravados antes da D5.
        conexao = db.conectar()
        with conexao:
            conexao.execute("DELETE FROM f1_lancamentos WHERE conta_id = ?", (compra,))
            conexao.execute("DELETE FROM contas WHERE id = ?", (compra,))
        conexao.close()
        supercontas.sincronizar(self.nubank)
        f = self.fatura("2026-10")
        self.assertEqual((f["existe"], f["total"]), (True, 0.0))  # F1-10: preservada
        self.definir_hoje(db.date(2026, 10, 25))
        ids = {c["id"] for c in db.listar_contas_atrasadas(self.usuario)}
        ids |= {c["id"] for c in db.listar_contas_proximas(self.usuario, 30)}
        self.assertNotIn(f["conta_id"], ids)  # não aparece como dívida

    def test_excluir_recorrente_em_diante_com_competencia_protegida_e_recusado(self):
        # D5 (8.2; substitui a F1-12, que excluía as livres e preservava as protegidas).
        conta = _criar(self, "Academia", 90.0, "mensal", "2026-09", termino="2026-12", modo="adicionar")
        self.pagar_parcial("2026-11", 10.0)
        antes = self.consultar("SELECT * FROM contas ORDER BY id")
        with self.assertRaises(supercontas.HistoricoProtegidoError) as erro:
            supercontas.excluir_lancamento(conta, "em_diante")
        self.assertEqual(erro.exception.competencias, ["2026-11"])
        self.assertIn("dezembro de 2026", str(erro.exception))  # orienta outro intervalo
        self.assertEqual(self.consultar("SELECT * FROM contas ORDER BY id"), antes)
        dezembro = self.fatura("2026-12")["lancamentos"][0]["id"]
        self.assertEqual(supercontas.excluir_lancamento(dezembro, "em_diante"), [])
        nomes = {c: [l["nome"] for l in self.fatura(c)["lancamentos"]] for c in ("2026-10", "2026-11", "2026-12")}
        self.assertEqual(nomes, {"2026-10": ["Academia"], "2026-11": ["Academia"], "2026-12": []})
        self.assertEqual(self.consultar("PRAGMA foreign_key_check"), [])


class TestSimulacaoSemCopia(TesteSupercontas):
    """A simulação usa a mesma conexão e desfaz tudo: nada é gravado nem copiado."""

    def test_simular_nao_grava_nem_copia_o_banco(self):
        pastas = set(os.listdir(tempfile.gettempdir()))
        antes = self.consultar("SELECT * FROM contas ORDER BY id")
        efeitos = supercontas.simular(self.nubank, lambda: supercontas.adicionar_compra(
            self.nubank, "TV", 300.0, "parcelada", "2026-10", parcelas=3))
        self.assertEqual([e["competencia"] for e in efeitos], ["2026-10", "2026-11", "2026-12"])
        self.assertEqual(self.consultar("SELECT * FROM contas ORDER BY id"), antes)
        self.assertEqual(set(os.listdir(tempfile.gettempdir())) - pastas, set())
        self.assertFalse(hasattr(supercontas, "_simulando"))


class TestIntegridadeComExclusoesOficiais(TesteSupercontas):
    def test_excluir_categoria_tira_a_categoria_da_superconta(self):
        # E2 (D03): só uma superconta legada pode ter outra categoria (gravada direto, como antes da E2).
        self.executar("UPDATE f1_supercontas SET categoria_id = ? WHERE id = ?", (self.cat["Mercado"], self.nubank))
        self.assertTrue(db.excluir_categoria(self.usuario, self.cat["Mercado"]))
        self.assertIsNone(supercontas.obter_superconta(self.nubank)["categoria_id"])
        self.assertEqual(self.consultar("PRAGMA foreign_key_check"), [])

    def test_excluir_usuario_apaga_tudo_da_f1(self):
        _criar(self, "TV", 300.0, "parcelada", "2026-10", parcelas=3, modo="adicionar")
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 100_00, "2026-09-15", descricao="Pix")
        db.excluir_usuario(db.conferir_senha_para_exclusao(self.usuario, "senha123"))
        for tabela in ("f1_supercontas", "f1_faturas", "f1_lancamentos", "f1_lancamentos_series",
                       "f1_pagamentos_descricao", "contas", "pp_pagamentos", "parcelamentos"):
            self.assertEqual(self.consultar(f"SELECT COUNT(*) FROM {tabela}")[0][0], 0, tabela)

    def test_validacao_acusa_vinculo_orfao(self):
        self.executar("PRAGMA foreign_keys = OFF")
        conexao = sqlite3.connect(self.caminho_banco)
        conexao.execute("INSERT INTO f1_lancamentos (conta_id, superconta_id) VALUES (999999, ?)", (self.nubank,))
        conexao.commit()
        conexao.close()
        self.assertFalse(db.validar_schema_atual(self.caminho_banco)["ok"])


class TestExcedenteGeradoDepoisPendente(TesteSupercontas):
    """D4 (7.2/7.3, 13/11/2026; decide a pendência da decisão 9): ocorrência gerada depois, numa fatura
    com total informado, fica na competência; o total não sobe sozinho; quitação integral bloqueada,
    parciais menores que o saldo permitidos; regularização pela edição explícita do total."""

    def test_geracao_tardia_nao_muda_o_total_e_bloqueia_so_a_quitacao(self):
        _criar(self, "Internet", 100.0, "mensal", "2026-09", modo="adicionar")   # sem término
        supercontas.definir_total(self.nubank, "2027-10", 50.0)                  # além do horizonte
        supercontas.gerar_e_sincronizar(self.usuario, "2027-12")
        f = self.fatura("2027-10")
        self.assertEqual((f["total"], f["excedente"], f["pendente_conciliacao"]), (50.0, 50.0, True))
        with self.assertRaises(supercontas.FaturaPendenteDeConciliacaoError):
            supercontas.registrar_pagamento_da_fatura(self.nubank, "2027-10", 50_00, "2026-09-15")
        with self.assertRaises(supercontas.FaturaPendenteDeConciliacaoError):
            supercontas.marcar_fatura_como_paga(self.nubank, "2027-10", "2026-09-15")
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2027-10", 10_00, "2026-09-15")
        supercontas.editar_superconta(self.nubank, "2027-10", "Cartão do Nubank", total=100.0)
        f = self.fatura("2027-10")
        self.assertEqual((f["total"], f["total_pago"], f["saldo_devedor"], f["pendente_conciliacao"]),
                         (100.0, 10.0, 90.0, False))


if __name__ == "__main__":
    unittest.main()
