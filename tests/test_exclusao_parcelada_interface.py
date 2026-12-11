"""
Exclusão integral da compra parcelada (10/12/2026) -- diálogo "Excluir compra parcelada?" e Detalhes.

Superconta dos testes de interface da F1 (TesteF1Interface): "Cartão do Nubank", setembro com total
informado de R$ 800,00 (Mercado 400 + TV 1/3 100 + Assinaturas 40); outubro e novembro estimados
(TV 100 + Assinaturas 40 = R$ 140,00). Hoje fixo: 15/09/2026.
"""

import unittest

from test_f1_interface import TesteF1Interface
from test_f1_supercontas import preparar_excedente_gerado
from test_sessao_tema import CLARO, ESCURO, ft
from test_tela_principal import Evento

import supercontas  # noqa: E402

TABELAS = ("contas", "f1_faturas", "f1_lancamentos", "f1_lancamentos_series", "f1_supercontas",
           "series_recorrencia", "parcelamentos", "pp_pagamentos")


class Base(TesteF1Interface):
    def foto(self):
        return {t: self.consultar(f"SELECT * FROM {t} ORDER BY 1") for t in TABELAS}

    def abrir_exclusao(self, pagina, conta_id, competencia="2026-09"):
        self.abrir_detalhes(pagina)
        atual = "2026-09"
        while atual < competencia:
            self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
            atual = supercontas.somar_meses(atual, 1)
        self.clicar(pagina, self.por_data(pagina, f"f1_excluir_compra_{conta_id}"))
        dialogo = self.dialogo(pagina)
        self.assertEqual(dialogo.data, "f1_dialogo_excluir_parcelada")
        return dialogo

    def escolher_opcao(self, pagina, dialogo, chave):
        self.clicar(pagina, self.por_data(pagina, f"f1_opcao_{chave}", raiz=dialogo))

    def texto_da_fatura(self, pagina, dialogo, competencia):
        return " ".join(self.textos(pagina, self.por_data(pagina, f"f1_fatura_afetada_{competencia}", raiz=dialogo)))

    def parcela(self, nome, competencia):
        return self.consultar("SELECT id FROM contas WHERE nome = ? AND data_vencimento LIKE ?",
                              (nome, competencia + "%"))[0][0]


class TestDialogo(Base):
    def test_botao_so_habilita_com_uma_opcao_e_cancelar_nao_grava(self):
        pagina = self.abrir()
        antes = self.foto()
        dialogo = self.abrir_exclusao(pagina, self.tv)
        excluir = self.botao_no_dialogo(pagina, "Excluir compra")
        self.assertTrue(excluir.disabled)
        for acao in dialogo.actions:
            self.assertTrue(isinstance(acao.content, str) and acao.content)  # nome acessível
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Cancelar"))
        self.assertEqual(self.foto(), antes)

    def test_escolha_pelo_teclado(self):
        """O RadioGroup (Tab + Espaço) seleciona a opção como o clique no cartão."""
        pagina = self.abrir()
        dialogo = self.abrir_exclusao(pagina, self.tv)
        grupo = self.por_data(pagina, "f1_opcoes_excluir_parcelada", raiz=dialogo)
        grupo.value = "descontar"
        grupo.on_change(Evento(pagina, grupo))
        self.assertFalse(self.botao_no_dialogo(pagina, "Excluir compra").disabled)
        radio = self.por_data(pagina, "f1_radio_descontar", raiz=dialogo)
        self.assertIsInstance(radio, ft.Radio)

    def test_previa_muda_com_a_opcao(self):
        pagina = self.abrir()
        supercontas.marcar_fatura_como_paga(self.sc, "2026-09", "2026-09-10")
        dialogo = self.abrir_exclusao(pagina, self.tv)
        self.assertIn("Com registros de pagamento", self.texto_da_fatura(pagina, dialogo, "2026-09"))
        self.assertNotIn("Total atual", self.texto_da_fatura(pagina, dialogo, "2026-09"))  # antes da escolha
        self.escolher_opcao(pagina, dialogo, "descontar")
        setembro = self.texto_da_fatura(pagina, dialogo, "2026-09")
        for trecho in ("Setembro de 2026", "Parcela 1 de 3 (R$ 100,00)", "Total atual R$ 800,00",
                       "Total após a exclusão R$ 700,00", "Total pago R$ 800,00", "Saldo devedor R$ 0,00",
                       "Valor pago excedente R$ 100,00", "Situação após a exclusão Paga"):
            self.assertIn(trecho, setembro)
        self.assertIn("Previsão: R$ 140,00 → R$ 40,00.", self.texto_da_fatura(pagina, dialogo, "2026-10"))
        self.escolher_opcao(pagina, dialogo, "manter")
        setembro = self.texto_da_fatura(pagina, dialogo, "2026-09")
        self.assertIn("Total após a exclusão R$ 800,00", setembro)
        self.assertNotIn("Valor pago excedente", setembro)
        self.assertIn("R$ 100,00 passam para compras não detalhadas.", setembro)
        self.assertIn("Previsão: R$ 140,00 → R$ 40,00.", self.texto_da_fatura(pagina, dialogo, "2026-10"))

    def test_excluir_com_descontar_e_detalhes_mostram_o_excedente(self):
        pagina = self.abrir()
        supercontas.marcar_fatura_como_paga(self.sc, "2026-09", "2026-09-10")
        registros = self.consultar("SELECT * FROM pp_pagamentos ORDER BY id")
        dialogo = self.abrir_exclusao(pagina, self.tv)
        self.escolher_opcao(pagina, dialogo, "descontar")
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Excluir compra"))
        self.assertFalse(any(d.open for d in pagina.dialogos))
        f = supercontas.obter_fatura(self.sc, "2026-09")
        self.assertEqual((f["total"], f["status"], f["pago_acima_do_total"]), (700.0, "pago", 100.0))
        self.assertEqual(self.consultar("SELECT * FROM pp_pagamentos ORDER BY id"), registros)
        excedente = self.por_data(pagina, "pp_valor_pago_excedente")
        self.assertIsNotNone(excedente)  # os Detalhes foram redesenhados
        self.assertEqual(excedente.value.replace(" ", " "), "Valor pago excedente: R$ 100,00")
        self.assertIn("Pagamento integral", " ".join(self.textos(pagina)))

    def test_fatura_estimada_removida_e_competencia_inicial(self):
        pagina = self.abrir()
        sofa = supercontas.adicionar_compra(self.sc, "Sofá", 200.0, "parcelada", "2026-07", parcelas=2)
        self.assertEqual(supercontas.obter_superconta(self.sc)["competencia_inicial"], "2026-07")
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_fatura_anterior"))
        self.clicar(pagina, self.por_data(pagina, "f1_fatura_anterior"))
        self.clicar(pagina, self.por_data(pagina, f"f1_excluir_compra_{sofa}"))
        dialogo = self.dialogo(pagina)
        self.escolher_opcao(pagina, dialogo, "descontar")
        self.assertIn("A fatura estimada fica vazia e é removida.", self.texto_da_fatura(pagina, dialogo, "2026-07"))
        self.assertEqual(self.por_data(pagina, "f1_competencia_inicial_exclusao", raiz=dialogo).value,
                         "A superconta passa a começar em setembro de 2026.")
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Excluir compra"))
        self.assertEqual(supercontas.obter_superconta(self.sc)["competencia_inicial"], "2026-09")
        self.assertEqual(supercontas.competencias_com_fatura(self.sc)[0], "2026-09")

    def test_opcao_recusada_aparece_com_o_motivo(self):
        pagina = self.abrir()
        supercontas.definir_total(self.sc, "2026-10", 140.0)
        preparar_excedente_gerado(self.sc, "Sofá", 600.0, "parcelada", "2026-10", parcelas=2)
        dialogo = self.abrir_exclusao(pagina, self.parcela("Sofá", "2026-10"), "2026-10")
        recusa = self.por_data(pagina, "f1_recusa_descontar", raiz=dialogo)
        self.assertIn("total negativo", recusa.value)
        self.assertTrue(self.por_data(pagina, "f1_radio_descontar", raiz=dialogo).disabled)
        self.assertIsNone(self.por_data(pagina, "f1_opcao_descontar", raiz=dialogo).on_click)
        grupo = self.por_data(pagina, "f1_opcoes_excluir_parcelada", raiz=dialogo)
        grupo.value = "descontar"
        grupo.on_change(Evento(pagina, grupo))  # mesmo forçado, não seleciona
        self.assertTrue(self.botao_no_dialogo(pagina, "Excluir compra").disabled)
        self.escolher_opcao(pagina, dialogo, "manter")
        self.assertFalse(self.botao_no_dialogo(pagina, "Excluir compra").disabled)

    def test_parcelamento_extenso_usa_so_a_rolagem_do_dialogo(self):
        """AV01: sem rolagem interna em "Faturas afetadas"; a lista cresce e o diálogo inteiro rola, com
        Cancelar e Excluir compra no rodapé (actions)."""
        pagina = self.abrir()
        carro = supercontas.adicionar_compra(self.sc, "Carro", 1000.0, "parcelada", "2026-09", parcelas=36)
        dialogo = self.abrir_exclusao(pagina, carro)
        self.assertIn("36 parcelas: R$ 28,05 + 35 × R$ 27,77", self.textos(pagina, dialogo))
        lista = self.por_data(pagina, "f1_faturas_afetadas", raiz=dialogo)
        for momento in ("antes da escolha", "depois da escolha"):
            with self.subTest(momento=momento):
                self.assertIsNone(lista.scroll)
                self.assertEqual(len([c for c in lista.controls if str(getattr(c, "data", "")).startswith(
                    "f1_fatura_afetada_")]), 36)
                self.assertIn(lista, dialogo.content.controls)  # sem contêiner de altura fixa
                self.assertTrue(dialogo.scrollable)
                self.assertEqual([a.content for a in dialogo.actions], ["Cancelar", "Excluir compra"])
                self.assertFalse(any(getattr(c, "scroll", None) for c in self.todos_do(dialogo)))
            self.escolher_opcao(pagina, dialogo, "descontar")

    def todos_do(self, dialogo):
        from test_legibilidade_temas import percorrer_com_fundo
        return [c for c, _ in percorrer_com_fundo(dialogo, "#000000")]

    def test_poucas_faturas_sem_rolagem_interna(self):
        pagina = self.abrir()
        dialogo = self.abrir_exclusao(pagina, self.tv)
        self.assertIsNone(self.por_data(pagina, "f1_faturas_afetadas", raiz=dialogo).scroll)


class TestLegibilidade(Base):
    """O diálogo (antes e depois da escolha) e os Detalhes com valor pago excedente, nos dois temas."""

    def percorrer(self, pagina, paleta, largura):
        pagina.width = largura
        supercontas.marcar_fatura_como_paga(self.sc, "2026-09", "2026-09-10")
        supercontas.registrar_pagamento_da_fatura(self.sc, "2026-10", 10000)
        dialogo = self.abrir_exclusao(pagina, self.tv)
        self.registrar(pagina, f"Excluir parcelada, sem escolha ({largura})", paleta)
        self.escolher_opcao(pagina, dialogo, "descontar")
        self.registrar(pagina, f"Excluir parcelada, Descontar ({largura})", paleta)
        self.escolher_opcao(pagina, dialogo, "manter")
        self.registrar(pagina, f"Excluir parcelada, Manter ({largura})", paleta)
        self.escolher_opcao(pagina, dialogo, "descontar")
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Excluir compra"))
        self.registrar(pagina, f"Detalhes com valor pago excedente ({largura})", paleta)
        self.assertIsNotNone(self.por_data(pagina, "pp_valor_pago_excedente"))

    def verificar(self, escuro, largura):
        self.percorrer(self.abrir(escuro=escuro), ESCURO if escuro else CLARO, largura)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=6)

    def test_claro_320(self):
        self.verificar(False, 320)

    def test_claro_380(self):
        self.verificar(False, 380)

    def test_claro_1000(self):
        self.verificar(False, 1000)

    def test_escuro_320(self):
        self.verificar(True, 320)

    def test_escuro_380(self):
        self.verificar(True, 380)

    def test_escuro_1000(self):
        self.verificar(True, 1000)


if __name__ == "__main__":
    unittest.main()
