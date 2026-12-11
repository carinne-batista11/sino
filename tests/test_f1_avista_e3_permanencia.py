"""
test_f1_avista_e3_permanencia.py — F1 À Vista, E3 (26/11/2026): permanência das supercontas, exclusões e
reativações (D01, D02, D08, D09, D10).

  * permanência: a superconta existe da competência inicial até antes da final, menos as excluídas; num mês
    do período sem fatura, aparece com R$ 0,00 e "Sem compras" (linha montada na hora, sem gravar nada e
    sem efeito em totais, indicadores e gráficos);
  * "Somente este mês" (D01): apaga os registros do mês e o tira de Início (f1_competencias_excluidas);
    vale também para mês vazio; D5 e C3 preservadas; a superconta nunca some por ficar vazia;
  * reativação (D09): qualquer fatura ou lançamento novo numa competência excluída a reativa;
  * "Este mês em diante" (D01/D10): apaga dali em diante, interrompe as séries, grava a competência final e
    recusa lançamentos que a ultrapassem; a partir da competência inicial, a superconta sai inteira;
  * cenário das parcelas (8 de 10 pagas, confirmado em 25/11);
  * decisão complementar: em crédito, um lançamento anterior recua a competência inicial;
  * telas: Início (linha "Sem compras"; ausente no mês excluído), Detalhes (cartão do mês vazio, aviso do
    mês excluído, navegação limitada ao período) e o diálogo de exclusão.
"""

import hashlib
import unittest

import flet as ft

from apoio_banco import db
from test_f1_interface import TesteF1Interface
from test_f1_supercontas import TesteSupercontas

import pagamentos  # noqa: F401  (registro de pagamentos usado pela camada das supercontas)
import supercontas


class BaseE3(TesteSupercontas):
    """Nubank (do TesteSupercontas): fatura de setembro/2026 com total 800, sem compras."""

    def sha(self):
        with open(db.NOME_DO_BANCO, "rb") as arquivo:
            return hashlib.sha256(arquivo.read()).hexdigest()

    def virtuais(self, competencia):
        return [l["superconta_id"] for l in supercontas.linhas_sem_fatura(self.usuario, competencia)]

    def excluidas(self, superconta_id=None):
        return [c for (c,) in self.consultar("SELECT competencia FROM f1_competencias_excluidas WHERE superconta_id = ? "
                                             "ORDER BY 1", (superconta_id or self.nubank,))]

    def periodo(self, superconta_id=None):
        return self.consultar("SELECT competencia_inicial, competencia_final FROM f1_supercontas WHERE id = ?",
                              (superconta_id or self.nubank,))[0]

    def totais(self, competencias):
        return {c: db.resumo_do_periodo(self.usuario, f"{c}-01", f"{c}-31") for c in competencias}

    def tudo(self):
        return {t: self.consultar(f"SELECT * FROM {t} ORDER BY 1") for t in (
            "contas", "f1_faturas", "f1_lancamentos", "f1_lancamentos_series", "f1_supercontas",
            "f1_competencias_excluidas", "series_recorrencia", "pp_pagamentos")}


# ============================================================================ permanência
class TestPermanencia(BaseE3):
    def test_mes_do_periodo_sem_fatura_aparece_sem_gravar_nem_somar(self):
        antes, sha = self.tudo(), self.sha()
        totais = self.totais(["2026-10", "2026-11"])
        for competencia in ("2026-10", "2026-11", "2030-01"):
            self.assertEqual(self.virtuais(competencia), [self.nubank], competencia)
        self.assertEqual(self.virtuais("2026-09"), [])   # tem fatura: a linha é a real
        self.assertEqual(self.virtuais("2026-08"), [])   # antes da competência inicial
        linha = supercontas.linhas_sem_fatura(self.usuario, "2026-10")[0]
        self.assertEqual((linha["valor"], linha["status"], linha["virtual"], linha["id"]), (0.0, "sem_compras", True, None))
        f = supercontas.obter_fatura(self.nubank, "2026-10")
        self.assertEqual((f["existe"], f["sem_compras"], f["status"], f["total"]), (False, True, "sem_compras", 0.0))
        # nada foi gravado e nada entra em totais, listas, próximas, atrasadas e gráficos
        self.assertEqual((self.tudo(), self.sha()), (antes, sha))
        self.assertEqual(self.totais(["2026-10", "2026-11"]), totais)
        self.assertEqual(db.listar_contas(self.usuario, "2026-10"), [])
        self.assertEqual(db.gastos_por_categoria(self.usuario, "2026-10-01", "2026-10-31"), [])
        self.definir_hoje(db.date(2026, 12, 15))
        self.assertEqual([c["nome"] for c in db.listar_contas_atrasadas(self.usuario)], ["Cartão do Nubank"])  # só setembro

    def test_excluir_compras_nao_tira_a_superconta(self):  # D07/D01
        conta = self.lancar("Mercado", 50.0, "unica", "2026-10")
        supercontas.excluir_lancamento(conta)
        self.assertEqual(supercontas.competencias_com_fatura(self.nubank), ["2026-09"])
        self.assertEqual(self.virtuais("2026-10"), [self.nubank])
        supercontas.editar_superconta(self.nubank, "2026-09", "Cartão do Nubank", total=800.0)
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_supercontas")[0][0], 1)

    def test_superconta_de_cada_usuario(self):
        outro = self.criar_usuario(email="outro@sino.com")
        db.inicializar_categorias_padrao(outro)
        sc = supercontas.criar_superconta(outro, "Inter", 10.0, "2026-09-10")
        self.assertEqual(self.virtuais("2026-10"), [self.nubank])
        self.assertEqual([l["superconta_id"] for l in supercontas.linhas_sem_fatura(outro, "2026-10")], [sc])


# ============================================================================ "Somente este mês"
class TestSomenteEsteMes(BaseE3):
    def test_mes_vazio(self):
        supercontas.excluir_superconta(self.nubank, "2026-11", "somente")
        self.assertEqual(self.excluidas(), ["2026-11"])
        self.assertEqual(self.virtuais("2026-11"), [])
        self.assertEqual(self.virtuais("2026-10"), [self.nubank])
        self.assertEqual(supercontas.situacao_da_competencia(self.nubank, "2026-11"), "excluida")
        f = supercontas.obter_fatura(self.nubank, "2026-11")  # D08: a navegação mostra o mês, vazio
        self.assertEqual((f["status"], f["total"]), ("sem_compras", 0.0))
        supercontas.excluir_superconta(self.nubank, "2026-11", "somente")  # repetir não muda nada
        self.assertEqual(self.excluidas(), ["2026-11"])
        self.assertTrue(db.validar_schema_atual()["ok"])

    def test_mes_com_fatura_e_compras_so_ele_muda(self):
        outubro = self.lancar("Mercado", 50.0, "unica", "2026-10")
        novembro = self.lancar("Farmácia", 30.0, "unica", "2026-11")
        setembro = self.totais(["2026-09"])
        supercontas.excluir_superconta(self.nubank, "2026-10", "somente")
        self.assertEqual(supercontas.competencias_com_fatura(self.nubank), ["2026-09", "2026-11"])
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM contas WHERE id = ?", (outubro,))[0][0], 0)
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM contas WHERE id = ?", (novembro,))[0][0], 1)
        self.assertEqual(self.totais(["2026-09"]), setembro)  # independência entre os meses
        self.assertEqual(self.excluidas(), ["2026-10"])
        self.assertEqual(self.periodo(), ("2026-09", None))

    def test_d5_fatura_com_pagamento_recusa_sem_marcar(self):
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 100_00, "2026-09-10")
        antes = self.tudo()
        with self.assertRaises(supercontas.HistoricoProtegidoError):
            supercontas.excluir_superconta(self.nubank, "2026-09", "somente")
        self.assertEqual(self.tudo(), antes)

    def test_c3_parcela_recusa(self):
        self.lancar("TV", 300.0, "parcelada", "2026-10", parcelas=3)
        antes = self.tudo()
        with self.assertRaises(supercontas.ExclusaoPendenteDeAutorizacaoError):
            supercontas.excluir_superconta(self.nubank, "2026-11", "somente")
        self.assertEqual(self.tudo(), antes)

    def test_superconta_toda_excluida_mes_a_mes_continua(self):
        supercontas.excluir_superconta(self.nubank, "2026-09", "somente")
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_supercontas")[0][0], 1)
        self.assertEqual(self.virtuais("2026-09"), [])
        self.assertEqual(self.virtuais("2026-10"), [self.nubank])  # permanente: os meses seguintes continuam

    def test_fora_do_periodo(self):
        with self.assertRaises(supercontas.ForaDoPeriodoError):
            supercontas.excluir_superconta(self.nubank, "2026-08", "somente")
        supercontas.excluir_superconta(self.nubank, "2026-12", "em_diante")
        with self.assertRaises(supercontas.ForaDoPeriodoError):
            supercontas.excluir_superconta(self.nubank, "2027-01", "somente")


# ============================================================================ reativação (D09)
class TestReativacao(BaseE3):
    def setUp(self):
        super().setUp()
        supercontas.excluir_superconta(self.nubank, "2026-10", "somente")

    def test_compra_reativa(self):
        self.lancar("Mercado", 50.0, "unica", "2026-10")
        self.assertEqual(self.excluidas(), [])
        self.assertEqual([c["nome"] for c in db.listar_contas(self.usuario, "2026-10")], ["Cartão do Nubank"])

    def test_total_informado_reativa(self):
        supercontas.definir_total(self.nubank, "2026-10", 120.0)
        self.assertEqual(self.excluidas(), [])

    def test_parcela_e_recorrencia_que_atravessam_reativam_sem_pular(self):
        supercontas.excluir_superconta(self.nubank, "2026-12", "somente")
        self.lancar("TV", 300.0, "parcelada", "2026-09", parcelas=3)  # set, out, nov: nenhuma parcela pulada
        self.assertEqual(self.excluidas(), ["2026-12"])
        self.assertEqual(supercontas.competencias_com_fatura(self.nubank), ["2026-09", "2026-10", "2026-11"])
        self.lancar("Streaming", 40.0, "mensal", "2026-11", termino="2027-01")
        self.assertEqual(self.excluidas(), [])

    def test_geracao_sob_demanda_reativa(self):
        supercontas.excluir_superconta(self.nubank, "2028-03", "somente")  # além do horizonte gerado
        self.lancar("Streaming", 40.0, "mensal", "2026-09")  # sem término: gera 12 meses
        self.assertIn("2028-03", self.excluidas())
        supercontas.gerar_e_sincronizar(self.usuario, "2028-04")
        self.assertNotIn("2028-03", self.excluidas())

    def test_registro_desfeito_volta_a_aparecer_como_mes_vazio(self):
        conta = self.lancar("Mercado", 50.0, "unica", "2026-10")
        supercontas.excluir_lancamento(conta)
        self.assertEqual(self.excluidas(), [])  # a reativação não volta atrás
        self.assertEqual(self.virtuais("2026-10"), [self.nubank])


# ============================================================================ "Este mês em diante" (D01/D10)
class TestEncerramento(BaseE3):
    def test_encerra_e_preserva_o_anterior(self):
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-09", 100_00, "2026-09-10")
        serie = self.lancar("Streaming", 40.0, "mensal", "2026-09")  # sem término
        self.lancar("Mercado", 50.0, "unica", "2026-12")
        pagamentos_antes = self.consultar("SELECT * FROM pp_pagamentos")
        setembro = self.consultar("SELECT * FROM contas WHERE substr(data_vencimento, 1, 7) = '2026-09' ORDER BY id")
        supercontas.excluir_superconta(self.nubank, "2026-11", "em_diante")
        self.assertEqual(self.periodo(), ("2026-09", "2026-11"))
        self.assertEqual(supercontas.competencias_com_fatura(self.nubank), ["2026-09", "2026-10"])
        self.assertEqual(self.consultar("SELECT * FROM pp_pagamentos"), pagamentos_antes)
        self.assertEqual(self.consultar("SELECT * FROM contas WHERE substr(data_vencimento, 1, 7) = '2026-09' "
                                        "ORDER BY id"), setembro)
        self.assertEqual(self.virtuais("2026-11"), [])
        self.assertEqual(supercontas.situacao_da_competencia(self.nubank, "2026-11"), "encerrada")
        self.assertEqual(supercontas.periodo_da_superconta(self.nubank)["ultima"], "2026-10")
        # as séries param antes do encerramento, e a geração nunca passa dele
        supercontas.gerar_e_sincronizar(self.usuario, "2028-01")
        self.assertEqual(supercontas.competencias_com_fatura(self.nubank), ["2026-09", "2026-10"])
        self.assertIsNotNone(serie)
        self.assertTrue(db.validar_schema_atual()["ok"])

    def test_series_sem_ocorrencia_no_alcance_tambem_param(self):
        conta = self.lancar("Streaming", 40.0, "mensal", "2026-09")  # sem término; horizonte inicial até 2027-08
        supercontas.excluir_superconta(self.nubank, "2027-12", "em_diante")  # depois do horizonte gerado
        serie = self.conta(conta)["serie_id"]
        self.assertEqual(self.consultar("SELECT data_termino FROM series_recorrencia WHERE id = ?", (serie,)),
                         [("2027-11",)])
        for ate in ("2027-11", "2028-06", "2030-01"):
            supercontas.gerar_e_sincronizar(self.usuario, ate)
            self.assertLess(max(supercontas.competencias_com_fatura(self.nubank)), "2027-12", ate)

    def test_lancamentos_alem_do_encerramento_sao_recusados(self):
        supercontas.excluir_superconta(self.nubank, "2026-12", "em_diante")
        antes = self.tudo()
        casos = (("unica", "2026-12", {}), ("parcelada", "2026-10", {"parcelas": 3}),
                 ("mensal", "2026-10", {}), ("anual", "2026-10", {}), ("mensal", "2026-10", {"termino": "2027-02"}))
        for tipo, primeira, extra in casos:
            with self.subTest(tipo=tipo, extra=extra):
                with self.assertRaises(supercontas.ForaDoPeriodoError) as recusa:
                    supercontas.adicionar_compra(self.nubank, "X", 300.0, tipo, primeira, **extra)
                self.assertIn("encerrada a partir de dezembro de 2026", str(recusa.exception))
                with self.assertRaises(supercontas.ForaDoPeriodoError):
                    supercontas.planejar_compra(self.nubank, 300.0, tipo, primeira, modo="adicionar", **extra)
        with self.assertRaises(supercontas.ForaDoPeriodoError) as recusa:
            supercontas.adicionar_compra(self.nubank, "X", 30.0, "mensal", "2026-10")
        self.assertIn("Escolha um término até novembro de 2026", str(recusa.exception))
        with self.assertRaises(supercontas.ForaDoPeriodoError):
            supercontas.definir_total(self.nubank, "2027-01", 10.0)
        self.assertEqual(self.tudo(), antes)
        supercontas.adicionar_compra(self.nubank, "Dentro", 30.0, "mensal", "2026-10", termino="2026-11")
        self.assertEqual(supercontas.competencias_com_fatura(self.nubank), ["2026-09", "2026-10", "2026-11"])

    def test_a_partir_da_inicial_exclui_a_superconta_inteira(self):
        self.lancar("Mercado", 50.0, "unica", "2026-10")
        supercontas.excluir_superconta(self.nubank, "2026-10", "somente")
        supercontas.excluir_superconta(self.nubank, "2026-09", "em_diante")
        for tabela in ("f1_supercontas", "f1_faturas", "f1_lancamentos", "f1_competencias_excluidas"):
            self.assertEqual(self.consultar(f"SELECT COUNT(*) FROM {tabela}")[0][0], 0, tabela)
        self.assertEqual(self.consultar("PRAGMA foreign_key_check"), [])

    def test_d5_no_alcance_recusa_tudo(self):
        supercontas.definir_total(self.nubank, "2026-11", 100.0)
        supercontas.registrar_pagamento_da_fatura(self.nubank, "2026-11", 10_00, "2026-09-10")
        antes = self.tudo()
        with self.assertRaises(supercontas.HistoricoProtegidoError):
            supercontas.excluir_superconta(self.nubank, "2026-10", "em_diante")
        self.assertEqual(self.tudo(), antes)

    def test_cenario_8_de_10_pagas(self):
        """Confirmado em 25/11: "Este mês em diante" a partir da 9ª de 10, com as 8 primeiras faturas pagas."""
        conta = self.lancar("Notebook", 1000.0, "parcelada", "2026-09", parcelas=10)
        serie = self.conta(conta)["serie_id"]
        competencias = [supercontas.somar_meses("2026-09", n) for n in range(10)]
        for competencia in competencias[:8]:
            supercontas.marcar_fatura_como_paga(self.nubank, competencia, "2026-09-15")
        pagos = self.consultar("SELECT * FROM pp_pagamentos ORDER BY id")
        supercontas.excluir_superconta(self.nubank, competencias[8], "em_diante")
        self.assertEqual(supercontas.competencias_com_fatura(self.nubank), competencias[:8])
        self.assertEqual(self.consultar("SELECT * FROM pp_pagamentos ORDER BY id"), pagos)
        self.assertIsNotNone(serie)
        oitava = self.fatura(competencias[7])["lancamentos"][0]
        self.assertEqual(oitava["parcela"], (8, 10))  # numeração original (F1-13), como Detalhes mostra: "8 de 10"
        self.assertEqual(self.periodo(), ("2026-09", competencias[8]))


# ============================================================================ competência inicial (decisão complementar)
class TestCompetenciaInicial(BaseE3):
    def test_credito_lancamento_anterior_recua_a_inicial(self):
        self.lancar("Antiga", 20.0, "unica", "2026-07")
        self.assertEqual(self.periodo(), ("2026-07", None))
        self.assertEqual(self.virtuais("2026-08"), [self.nubank])
        self.assertTrue(db.validar_schema_atual()["ok"])

    def test_validacao_acusa_fatura_fora_do_periodo(self):
        self.executar("UPDATE f1_supercontas SET competencia_inicial = '2026-10' WHERE id = ?", (self.nubank,))
        validacao = db.validar_schema_atual()
        self.assertFalse(validacao["ok"])
        self.assertEqual(validacao["dados_v13_invalidos"], 1)


# ============================================================================ telas
class TesteTelasE3(TesteF1Interface):
    def preparar(self, pagina):
        """Inter: fatura só em setembro (total 50, sem compras). Outubro em diante: meses sem fatura."""
        self.inter = supercontas.criar_superconta(self.usuario, "Cartão Inter", 50.0, "2026-09-10")
        self.ir_para_inicio(pagina)

    def proximo_mes(self, pagina, vezes=1):
        for _ in range(vezes):
            self.clicar(pagina, self.por_data(pagina, "proximo_mes"))

    def linhas(self, pagina, nome):
        return [c for c in self.todos(pagina) if isinstance(c, ft.Container)
                and c.data in ("linha_conta", "linha_conta_empilhada") and nome in " ".join(self.textos(pagina, c))]

    def abrir_linha(self, pagina, nome):
        self.clicar(pagina, self.linhas(pagina, nome)[0])


class TestInicioE3(TesteTelasE3):
    def test_linha_sem_compras_sem_botoes_e_sem_efeito_nos_totais(self):
        pagina = self.abrir()
        self.preparar(pagina)
        self.proximo_mes(pagina)  # outubro
        linhas = self.linhas(pagina, "Cartão Inter")
        self.assertEqual(len(linhas), 1)
        textos = self.textos(pagina, linhas[0])
        self.assertIn("Sem compras", textos)
        self.assertIn("R$ 0,00", textos)
        self.assertFalse(any("vence" in t.lower() or "venceu" in t.lower() for t in textos))
        self.assertEqual([c for c in self._dentro(linhas[0]) if isinstance(c, ft.IconButton)], [])  # sem pagar/editar
        total, _ = db.resumo_do_periodo(self.usuario, "2026-10-01", "2026-10-31")
        self.assertIn(main_moeda(total), self.textos(pagina))

    def _dentro(self, raiz):
        from test_legibilidade_temas import percorrer_com_fundo
        return [c for c, _ in percorrer_com_fundo(raiz, "#000000")]

    def test_mes_excluido_nao_aparece_e_toque_abre_os_detalhes(self):
        pagina = self.abrir()
        self.preparar(pagina)
        supercontas.excluir_superconta(self.inter, "2026-11", "somente")
        self.proximo_mes(pagina)  # outubro: aparece
        self.abrir_linha(pagina, "Cartão Inter")
        self.assertEqual(self.por_data(pagina, "f1_competencia").value, "Fatura de outubro de 2026")
        self.assertIsNotNone(self.por_data(pagina, "f1_status_sem_compras"))
        self.ir_para_inicio(pagina)
        self.proximo_mes(pagina, 2)  # novembro: excluído
        self.assertEqual(self.linhas(pagina, "Cartão Inter"), [])


class TestDetalhesE3(TesteTelasE3):
    def abrir_inter_em_outubro(self):
        pagina = self.abrir()
        self.preparar(pagina)
        self.proximo_mes(pagina)
        self.abrir_linha(pagina, "Cartão Inter")
        return pagina

    def test_cartao_do_mes_vazio(self):
        pagina = self.abrir_inter_em_outubro()
        textos = self.textos(pagina)
        for esperado in ("Sem compras", "R$ 0,00", "Valor total da fatura", "Categoria", "Cartão de crédito",
                         "Compras relacionadas", "Nenhuma compra em outubro de 2026."):
            self.assertIn(esperado, textos)
        for ausente in ("Total pago", "Saldo devedor", "Marcar como paga", "Pagamentos registrados"):
            self.assertNotIn(ausente, textos)
        # Sino 6.16 (AC05.9): no crédito, Fechamento e Vencimento só PREVISTOS (sem fatura criada nem valores).
        self.assertIn("Previsto", self.textos(pagina, self.por_data(pagina, "f1_cartao_vencimento_previsto")))
        self.assertIn("Não informado", self.textos(pagina, self.por_data(pagina, "f1_cartao_fechamento")))
        self.assertIsNotNone(self.por_data(pagina, "f1_adicionar_compra"))
        self.assertIsNotNone(self.por_data(pagina, "f1_excluir_superconta"))
        self.assertIsNone(self.por_data(pagina, "f1_aviso_mes_excluido"))

    def test_mes_excluido_mostra_o_aviso_e_compra_reativa(self):
        pagina = self.abrir_inter_em_outubro()
        supercontas.excluir_superconta(self.inter, "2026-10", "somente")
        self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
        self.clicar(pagina, self.por_data(pagina, "f1_fatura_anterior"))
        self.assertIsNotNone(self.por_data(pagina, "f1_aviso_mes_excluido"))
        self.assertIsNotNone(self.por_data(pagina, "f1_adicionar_compra"))  # D08: navegação e compra normais

    def test_navegacao_limitada_ao_periodo(self):
        pagina = self.abrir_inter_em_outubro()
        self.clicar(pagina, self.por_data(pagina, "f1_fatura_anterior"))
        self.assertEqual(self.por_data(pagina, "f1_competencia").value, "Fatura de setembro de 2026")
        self.assertTrue(self.por_data(pagina, "f1_fatura_anterior").disabled)  # competência inicial
        self.assertFalse(self.por_data(pagina, "f1_proxima_fatura").disabled)  # sem encerramento: sem limite
        supercontas.excluir_superconta(self.inter, "2026-11", "em_diante")
        self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
        self.assertEqual(self.por_data(pagina, "f1_competencia").value, "Fatura de outubro de 2026")
        self.assertTrue(self.por_data(pagina, "f1_proxima_fatura").disabled)  # última competência ativa

    def test_dialogo_de_exclusao_explica_as_duas_opcoes(self):
        pagina = self.abrir_inter_em_outubro()
        self.clicar(pagina, self.por_data(pagina, "f1_excluir_superconta"))
        dialogo = self.textos(pagina, self.dialogo(pagina))
        texto = " ".join(dialogo)
        self.assertIn("deixa de aparecer em Início em outubro de 2026", texto)
        self.assertIn("encerra a superconta a partir de outubro de 2026", texto)
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Somente este mês"))
        self.assertEqual([c for (c,) in self.consultar("SELECT competencia FROM f1_competencias_excluidas")],
                         ["2026-10"])


def main_moeda(valor):
    import main
    return main.formatar_moeda(valor)


if __name__ == "__main__":
    unittest.main()
