"""
P02 -- "Alterar primeira fatura" (10/12/2026): o lápis em Editar compra, o diálogo e a prévia.

Superconta dos testes de interface da F1 (TesteF1Interface): "Cartão do Nubank", setembro informado em
R$ 800,00 (Mercado 400 + TV 1/3 100 + Assinaturas 40: R$ 260,00 não detalhados); outubro e novembro
estimados (TV 100 + Assinaturas 40 = R$ 140,00); dezembro estimado (Assinaturas 40). Hoje: 15/09/2026.
"""

import unittest

from test_exclusao_parcelada_interface import Base as BaseExclusao
from test_sessao_tema import CLARO, ESCURO, ft
from test_tela_principal import Evento

import supercontas  # noqa: E402


class Base(BaseExclusao):
    def abrir_edicao_da_tv(self, pagina, conta_id=None):
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, f"f1_compra_{conta_id or self.tv}"))
        self.assertIsNotNone(self.por_data(pagina, "f1_primeira_fatura_edicao"))

    @staticmethod
    def todos_do(raiz):
        from test_legibilidade_temas import percorrer_com_fundo
        return [c for c, _ in percorrer_com_fundo(raiz, "#000000")]

    def no_sufixo(self, pagina, data):
        """Controle do sufixo do campo "Primeira fatura" (o "i" e o lápis ficam no suffix_icon)."""
        sufixo = self.por_data(pagina, "f1_primeira_fatura_edicao").suffix_icon
        controles = sufixo.controls if isinstance(sufixo, ft.Row) else [sufixo]
        return next((c for c in controles if c.data == data), None)

    def abrir_alteracao(self, pagina, conta_id=None):
        self.abrir_edicao_da_tv(pagina, conta_id)
        self.clicar(pagina, self.no_sufixo(pagina, "f1_alterar_primeira_fatura"))
        dialogo = self.dialogo(pagina)
        self.assertEqual(dialogo.data, "f1_dialogo_alterar_primeira_fatura")
        return dialogo

    def escolher_competencia(self, pagina, dialogo, competencia):
        ano, mes = competencia.split("-")
        campos = {c.label: c for c in self.todos_do(dialogo) if isinstance(c, ft.Dropdown)}
        campos["Ano"].value = str(int(ano))
        campos["Mês"].value = str(int(mes))
        campos["Mês"].on_select(Evento(pagina, campos["Mês"]))

    def confirmar(self, pagina):
        return self.botao_no_dialogo(pagina, "Confirmar alteração")


class TestEditarCompra(Base):
    def test_lapis_e_informacao_so_na_parcelada(self):
        pagina = self.abrir()
        self.abrir_edicao_da_tv(pagina)
        campo = self.por_data(pagina, "f1_primeira_fatura_edicao")
        self.assertEqual(campo.label, "Primeira fatura do parcelamento")
        self.assertEqual([c.data for c in campo.suffix_icon.controls], ["f1_info_fatura_edicao",
                                                                        "f1_alterar_primeira_fatura"])
        self.assertEqual(self.no_sufixo(pagina, "f1_info_fatura_edicao").tooltip,
                         "A primeira fatura determina o início do parcelamento. Sua alteração redistribui todas "
                         "as parcelas, sem modificar a data da compra.")
        self.assertEqual(self.no_sufixo(pagina, "f1_alterar_primeira_fatura").tooltip, "Alterar primeira fatura")
        self.assertTrue(campo.read_only)

    def test_compra_unica_continua_sem_lapis(self):
        pagina = self.abrir()
        self.abrir_edicao_da_tv(pagina, self.mercado)
        self.assertIsNone(self.no_sufixo(pagina, "f1_alterar_primeira_fatura"))
        self.assertIn("A fatura não muda depois de registrada.", self.no_sufixo(pagina, "f1_info_fatura_edicao").tooltip)


class TestDialogo(Base):
    def test_conteudo_inicial(self):
        pagina = self.abrir()
        dialogo = self.abrir_alteracao(pagina)
        self.assertEqual(dialogo.title.value, "Alterar primeira fatura")
        textos = self.textos(pagina, dialogo)
        for trecho in ("TV", "3 parcelas de R$ 100,00", "Valor total: R$ 300,00", "Primeira fatura atual",
                       "Setembro de 2026", "Nova primeira fatura", "Faturas afetadas",
                       "Escolha a nova primeira fatura para ver o efeito em cada fatura."):
            self.assertIn(trecho, textos)
        self.assertIn("Os totais informados não mudam", " ".join(textos))
        self.assertEqual([a.content for a in dialogo.actions], ["Cancelar", "Confirmar alteração"])
        self.assertTrue(self.confirmar(pagina).disabled)
        self.assertTrue(dialogo.scrollable)

    def test_identificacao_sem_redundancia(self):
        """P02-AV01: valores iguais -- "N parcelas de R$ X" (também na exclusão integral); restantes de um
        cancelamento antigo indicam a quantidade original; diferença de centavos mostra os valores."""
        pagina = self.abrir()
        terceira = self.consultar("SELECT id FROM contas WHERE nome = 'TV' AND data_vencimento LIKE '2026-11%'")[0][0]
        supercontas.cancelar_parcelada(terceira)  # fica só com as parcelas 1 e 2
        dialogo = self.abrir_alteracao(pagina)
        self.assertEqual(self.por_data(pagina, "f1_parcelas_da_compra", raiz=dialogo).value.replace("\u00a0", " "),
                         "2 parcelas de R$ 100,00 (restantes de 3)")
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Cancelar"))

    def test_previa_para_frente(self):
        pagina = self.abrir()
        dialogo = self.abrir_alteracao(pagina)
        self.escolher_competencia(pagina, dialogo, "2026-10")
        setembro = self.texto_da_fatura(pagina, dialogo, "2026-09")
        for trecho in ("Deixa de receber parcela", "Parcela 1 de 3 (R$ 100,00) → sem parcela",
                       "Total da fatura R$ 800,00 (não muda)", "Valor detalhado R$ 540,00 → R$ 440,00",
                       "Compras não detalhadas R$ 260,00 → R$ 360,00"):
            self.assertIn(trecho, setembro)
        outubro = self.texto_da_fatura(pagina, dialogo, "2026-10")
        self.assertIn("Continua com parcela", outubro)
        self.assertIn("Parcela 2 de 3 (R$ 100,00) → Parcela 1 de 3 (R$ 100,00)", outubro)
        self.assertIn("Sem alteração financeira: total R$ 140,00, pendente.", outubro)
        dezembro = self.texto_da_fatura(pagina, dialogo, "2026-12")
        self.assertIn("Passa a receber parcela", dezembro)
        self.assertIn("Previsão: R$ 40,00 → R$ 140,00.", dezembro)
        confirmar = self.confirmar(pagina)
        self.assertFalse(confirmar.disabled)
        self.assertEqual(confirmar.bgcolor, CLARO["acao_primaria"])  # verde do Sino

    def test_voltar_a_competencia_atual_desabilita(self):
        pagina = self.abrir()
        dialogo = self.abrir_alteracao(pagina)
        self.escolher_competencia(pagina, dialogo, "2026-10")
        self.escolher_competencia(pagina, dialogo, "2026-09")
        self.assertTrue(self.confirmar(pagina).disabled)
        self.assertIsNotNone(self.por_data(pagina, "f1_escolha_para_ver_efeito", raiz=dialogo))

    def test_cancelar_nao_grava(self):
        pagina = self.abrir()
        antes = self.foto()
        dialogo = self.abrir_alteracao(pagina)
        self.escolher_competencia(pagina, dialogo, "2027-01")
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Cancelar"))
        self.assertEqual(self.foto(), antes)

    def test_destino_sem_espaco_mostra_o_motivo(self):
        pagina = self.abrir()
        supercontas.definir_total(self.sc, "2026-12", 40.0)  # dezembro informado, sem não detalhado
        dialogo = self.abrir_alteracao(pagina)
        self.escolher_competencia(pagina, dialogo, "2026-10")
        recusa = self.por_data(pagina, "f1_recusa_alteracao", raiz=dialogo)
        self.assertTrue(recusa.visible)
        self.assertIn("dezembro de 2026", recusa.value)
        self.assertIn("faltam R$ 100,00", recusa.value)
        self.assertTrue(self.confirmar(pagina).disabled)

    def test_fatura_paga_mostra_a_previa_financeira(self):
        pagina = self.abrir()
        supercontas.marcar_fatura_como_paga(self.sc, "2026-09", "2026-09-10")
        dialogo = self.abrir_alteracao(pagina)
        self.escolher_competencia(pagina, dialogo, "2026-10")
        setembro = self.texto_da_fatura(pagina, dialogo, "2026-09")
        for trecho in ("Com registros de pagamento", "Total atual R$ 800,00", "Total após a alteração R$ 800,00",
                       "Compras não detalhadas R$ 260,00 → R$ 360,00", "Total pago R$ 800,00",
                       "Saldo devedor R$ 0,00", "Situação após a alteração Paga"):
            self.assertIn(trecho, setembro)

    def test_competencia_inicial_e_fatura_criada(self):
        pagina = self.abrir()
        dialogo = self.abrir_alteracao(pagina)
        self.escolher_competencia(pagina, dialogo, "2026-07")
        self.assertIn("Uma fatura estimada é criada: R$ 100,00.", self.texto_da_fatura(pagina, dialogo, "2026-07"))
        self.assertEqual(self.por_data(pagina, "f1_competencia_inicial_alteracao", raiz=dialogo).value,
                         "A superconta passa a começar em julho de 2026.")

    def test_parcelamento_longo_uma_so_rolagem(self):
        pagina = self.abrir()
        carro = supercontas.adicionar_compra(self.sc, "Carro", 1000.0, "parcelada", "2026-09", parcelas=36)
        dialogo = self.abrir_alteracao(pagina, carro)
        self.escolher_competencia(pagina, dialogo, "2026-11")
        lista = self.por_data(pagina, "f1_faturas_afetadas", raiz=dialogo)
        self.assertIsNone(lista.scroll)
        self.assertFalse(any(getattr(c, "scroll", None) for c in self.todos_do(dialogo)))
        self.assertEqual(len(lista.controls), 38)  # 36 meses + os 2 que passam a receber
        self.assertIn("36 parcelas: R$ 28,05 + 35 × R$ 27,77", self.textos(pagina, dialogo))


class TestConfirmacao(Base):
    def test_confirma_grava_remonta_a_tela_e_preserva_o_que_nao_foi_salvo(self):
        pagina = self.abrir()
        registros = self.consultar("SELECT * FROM pp_pagamentos ORDER BY id")
        self.abrir_edicao_da_tv(pagina)
        self.digitar(pagina, self.por_data(pagina, "f1_nome_edicao_compra"), "TV da sala")
        self.digitar(pagina, self.por_data(pagina, "f1_descricao_edicao_compra"), "presente")
        self.clicar(pagina, self.no_sufixo(pagina, "f1_alterar_primeira_fatura"))
        dialogo = self.dialogo(pagina)
        self.escolher_competencia(pagina, dialogo, "2026-10")
        self.clicar(pagina, self.confirmar(pagina))
        # Gravado: as parcelas mudaram; o nome ainda não (não foi salvo).
        self.assertEqual(self.consultar("SELECT nome, substr(data_vencimento, 1, 7) FROM contas WHERE serie_id = "
                                        "(SELECT serie_id FROM contas WHERE id = ?) ORDER BY posicao", (self.tv,)),
                         [("TV", "2026-10"), ("TV", "2026-11"), ("TV", "2026-12")])
        self.assertEqual(self.consultar("SELECT * FROM pp_pagamentos ORDER BY id"), registros)
        aviso = self.dialogo(pagina)
        self.assertEqual(aviso.data, "f1_dialogo_alteracao_salva")
        self.assertIn("A primeira fatura passou a ser outubro de 2026.", self.textos(pagina, aviso))
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Entendi"))
        # A tela continua em Editar compra, com a nova primeira fatura e o rascunho preservado.
        self.assertEqual(self.por_data(pagina, "f1_primeira_fatura_edicao").value, "Outubro de 2026")
        self.assertEqual(self.por_data(pagina, "f1_nome_edicao_compra").value, "TV da sala")
        self.assertEqual(self.por_data(pagina, "f1_descricao_edicao_compra").value, "presente")
        self.assertFalse(self.por_data(pagina, "f1_salvar_edicao_compra").disabled)


class TestLegibilidade(Base):
    def percorrer(self, pagina, paleta, largura):
        pagina.width = largura
        supercontas.marcar_fatura_como_paga(self.sc, "2026-09", "2026-09-10")
        self.abrir_edicao_da_tv(pagina)
        self.registrar(pagina, f"Editar compra com o lápis ({largura})", paleta)
        self.clicar(pagina, self.no_sufixo(pagina, "f1_alterar_primeira_fatura"))
        dialogo = self.dialogo(pagina)
        self.registrar(pagina, f"Alterar primeira fatura, sem escolha ({largura})", paleta)
        self.escolher_competencia(pagina, dialogo, "2026-10")
        self.registrar(pagina, f"Alterar primeira fatura, prévia ({largura})", paleta)
        supercontas.definir_total(self.sc, "2026-12", 40.0)
        self.escolher_competencia(pagina, dialogo, "2026-11")
        self.registrar(pagina, f"Alterar primeira fatura, recusa ({largura})", paleta)
        self.escolher_competencia(pagina, dialogo, "2026-08")
        self.clicar(pagina, self.confirmar(pagina))
        self.registrar(pagina, f"Alteração salva ({largura})", paleta)

    def verificar(self, escuro, largura):
        self.percorrer(self.abrir(escuro=escuro), ESCURO if escuro else CLARO, largura)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=8)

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
