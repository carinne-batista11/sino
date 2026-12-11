"""
Sino 6.16 -- fechamento das faturas de crédito nas telas: Nova superconta, Editar superconta, Detalhes,
sugestão da fatura em Adicionar/Detalhar compra, aviso em Editar compra e sugestão na P02.

Superconta dos testes de interface da F1 (TesteF1Interface): "Cartão do Nubank", vence dia 20, setembro com total
informado de R$ 800,00, sem fechamento; TV parcelada 3 × R$ 100,00 de setembro a novembro. Hoje: 15/09/2026.
"""

import unittest
from datetime import datetime

from test_primeira_fatura_interface import Base as BaseP02
from test_sessao_tema import CLARO, ESCURO, ft
from test_tela_principal import Evento

import supercontas  # noqa: E402


class Base(BaseP02):
    def configurar_fechamento(self, data="2026-09-13", competencia="2026-09"):
        supercontas.alterar_fechamento(self.sc, competencia, data, "em_diante")

    def ordem_da_grade(self, grade):
        """`data` do primeiro controle com data em cada célula da grade, na ordem."""
        ordem = []
        for celula in grade.controls:
            alvo = next((c for c in self.todos_do(celula) if getattr(c, "data", None)), None)
            ordem.append(getattr(alvo, "data", None))
        return ordem

    def escolher_no_seletor(self, pagina, data_do_seletor, data):
        seletor = next(o for o in pagina.overlay if getattr(o, "data", None) == data_do_seletor)
        seletor.value = datetime(*data)
        seletor.on_change(Evento(pagina, seletor))

    def abrir_editar_superconta(self, pagina):
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_editar_superconta"))
        self.assertIsNotNone(self.por_data(pagina, "f1_fechamento_edicao_superconta"))

    def abrir_formulario_de_compra(self, pagina):
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_adicionar_compra"))
        self.assertIsNotNone(self.por_data(pagina, "f1_registrar_compra"))

    def escolher_data_da_compra(self, pagina, data):
        seletor = [o for o in pagina.overlay if isinstance(o, ft.DatePicker)][-1]
        seletor.value = datetime(*data)
        seletor.on_change(Evento(pagina, seletor))


# ============================================================================== Nova superconta
class TestNovaSuperconta(Base):
    def abrir_nova_superconta(self, pagina):
        self.clicar(pagina, next(c for c in self.todos(pagina) if getattr(c, "data", None) == "nova_conta"))
        self.clicar(pagina, self.por_data(pagina, "modo_superconta"))
        self.clicar(pagina, self.por_data(pagina, "modalidade_credito"))

    def test_grade_aprovada_e_ordem_numa_coluna(self):
        pagina = self.abrir()
        self.abrir_nova_superconta(pagina)
        rotulos = [c.label for c in self.todos(pagina) if isinstance(c, ft.TextField) and c.label]
        indice = {r: i for i, r in enumerate(rotulos)}
        ordem = ["Nome da superconta", "Valor total da fatura", "Detalhamento da fatura", "Fechamento da fatura",
                 "Vencimento da fatura", "Descrição (opcional)"]
        self.assertEqual(sorted(ordem, key=indice.get), ordem)
        self.assertEqual(self.por_data(pagina, "fechamento_superconta").hint_text, "dd/mm/aaaa (opcional)")

    def test_salvar_com_fechamento_e_sem_fechamento(self):
        pagina = self.abrir()
        self.abrir_nova_superconta(pagina)
        self.campo(pagina, "Nome da superconta").value = "Cartão Inter"
        self.campo(pagina, "Valor total da fatura").value = "500,00"
        self.escolher_data(pagina, (2026, 10, 10))  # o vencimento continua o último calendário
        self.escolher_no_seletor(pagina, "seletor_fechamento_superconta", (2026, 10, 3))
        self.assertEqual(self.por_data(pagina, "fechamento_superconta").value, "03/10/2026")
        self.clicar(pagina, self.por_data(pagina, "salvar_superconta"))
        sc = self.consultar("SELECT id FROM f1_supercontas WHERE nome = 'Cartão Inter'")[0][0]
        self.assertEqual(supercontas.obter_superconta(sc)["fechamento_padrao"],
                         {"dia": 3, "mes_anterior": False, "desde": "2026-10"})

    def test_fechamento_fora_do_periodo_mostra_o_motivo(self):
        pagina = self.abrir()
        self.abrir_nova_superconta(pagina)
        self.campo(pagina, "Nome da superconta").value = "Cartão Inter"
        self.campo(pagina, "Valor total da fatura").value = "500,00"
        self.escolher_data(pagina, (2026, 10, 10))
        self.escolher_no_seletor(pagina, "seletor_fechamento_superconta", (2026, 10, 12))
        self.clicar(pagina, self.por_data(pagina, "salvar_superconta"))
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_supercontas WHERE nome = 'Cartão Inter'"), [(0,)])
        self.assertIn("O fechamento precisa ser antes do vencimento", " ".join(self.textos(pagina)))

    def test_limpar_fechamento(self):
        pagina = self.abrir()
        self.abrir_nova_superconta(pagina)
        self.escolher_no_seletor(pagina, "seletor_fechamento_superconta", (2026, 10, 3))
        limpar = self.por_data(pagina, "fechamento_superconta").suffix_icon.controls[0]
        self.assertEqual(limpar.data, "limpar_fechamento_superconta")
        self.assertTrue(limpar.visible)
        self.clicar(pagina, limpar)
        self.assertEqual((self.por_data(pagina, "fechamento_superconta").value, limpar.visible), ("", False))


# ============================================================================== Editar superconta
class TestEditarSuperconta(Base):
    def test_grade_aprovada(self):
        pagina = self.abrir()
        self.abrir_editar_superconta(pagina)
        grade = self.por_data(pagina, "f1_grade_editar_superconta")
        conteudos = [self.todos_do(c) for c in grade.controls]
        dados = [next((x.data for x in itens if getattr(x, "data", None)), None) for itens in conteudos]
        self.assertEqual(dados[:7], ["f1_nome_edicao_superconta", "f1_categoria_edicao_superconta",
                                     "f1_valor_edicao_superconta", "f1_detalhamento_edicao",
                                     "f1_fechamento_edicao_superconta", "f1_data_edicao_superconta",
                                     "f1_descricao_edicao_superconta"])
        self.assertEqual([c.col for c in grade.controls[:6]], [{"xs": 12, "md": 6}] * 6)
        self.assertEqual(self.por_data(pagina, "f1_fechamento_edicao_superconta").value, "")  # não informado

    def test_configurar_daqui_em_diante_pergunta_o_escopo(self):
        pagina = self.abrir()
        self.abrir_editar_superconta(pagina)
        self.escolher_no_seletor(pagina, "f1_seletor_fechamento_superconta", (2026, 9, 13))
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_superconta"))
        dialogo = self.dialogo(pagina)
        self.assertEqual(dialogo.data, "f1_dialogo_escopo_fechamento")
        self.assertEqual([a.content for a in dialogo.actions],
                         ["Cancelar", "Somente esta fatura", "Esta fatura e as seguintes"])
        self.clicar(pagina, self.por_data(pagina, "f1_fechamento_em_diante", raiz=dialogo))
        self.assertEqual(supercontas.obter_superconta(self.sc)["fechamento_padrao"],
                         {"dia": 13, "mes_anterior": False, "desde": "2026-09"})
        self.assertIn("as próximas faturas seguem o novo padrão", " ".join(self.textos(pagina, self.dialogo(pagina))))

    def test_somente_esta_fatura(self):
        pagina = self.abrir()
        self.configurar_fechamento()
        self.abrir_editar_superconta(pagina)
        self.assertEqual(self.por_data(pagina, "f1_fechamento_edicao_superconta").value, "13/09/2026")
        self.escolher_no_seletor(pagina, "f1_seletor_fechamento_superconta", (2026, 9, 12))
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_superconta"))
        self.clicar(pagina, self.por_data(pagina, "f1_fechamento_somente", raiz=self.dialogo(pagina)))
        self.assertEqual(supercontas.fechamento_da_competencia(self.sc, "2026-09")["origem"], "ajuste")
        self.assertEqual(supercontas.fechamento_da_competencia(self.sc, "2026-10")["data"], "2026-10-13")

    def test_cancelar_o_escopo_nao_grava(self):
        pagina = self.abrir()
        self.abrir_editar_superconta(pagina)
        self.escolher_no_seletor(pagina, "f1_seletor_fechamento_superconta", (2026, 9, 13))
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_superconta"))
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Cancelar"))
        self.assertIsNone(supercontas.obter_superconta(self.sc)["fechamento_padrao"])


# ============================================================================== Detalhes
class TestDetalhes(Base):
    def cartoes(self, pagina):
        return [t for t in self.textos(pagina)]

    def test_cartoes_sem_total_pago_e_com_fechamento(self):
        pagina = self.abrir()
        self.configurar_fechamento("2026-09-17")  # hoje é 15/09: aberta
        supercontas.registrar_pagamento_da_fatura(self.sc, "2026-09", 10000)
        self.abrir_detalhes(pagina)
        cartao = self.por_data(pagina, "f1_cartao_fechamento")
        self.assertIn("17/09/2026", self.textos(pagina, cartao))
        self.assertIn("Fatura aberta", self.textos(pagina, cartao))
        textos = self.textos(pagina)
        # O "Total pago" saiu dos cards, mas continua no cabeçalho dos pagamentos registrados.
        self.assertNotIn("Total pago", textos)
        self.assertIn("Total pago: R$ 100,00", textos)
        indice = {t: i for i, t in enumerate(textos)}
        self.assertLess(indice["Saldo devedor"], indice["Fechamento"])
        self.assertLess(indice["Fechamento"], indice["Vencimento"])

    def test_fatura_fechada_a_partir_do_dia_do_fechamento(self):
        pagina = self.abrir()
        self.configurar_fechamento("2026-09-15")  # hoje
        self.abrir_detalhes(pagina)
        self.assertIn("Fatura fechada", self.textos(pagina, self.por_data(pagina, "f1_cartao_fechamento")))

    def test_sem_fechamento(self):
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        textos = self.textos(pagina, self.por_data(pagina, "f1_cartao_fechamento"))
        self.assertIn("Não informado", textos)
        self.assertIn("Configure em Editar superconta", textos)


# ============================================================================== sugestão nas compras
class TestSugestaoNoCadastro(Base):
    def setUp(self):
        super().setUp()

    def primeira(self, pagina):
        return self.por_data(pagina, "f1_primeira_fatura").value

    def test_data_da_compra_sugere_a_fatura(self):
        pagina = self.abrir()
        self.configurar_fechamento()  # fecha dia 13, vence dia 20
        self.abrir_formulario_de_compra(pagina)
        self.assertEqual(self.primeira(pagina), "Setembro de 2026")
        self.escolher_data_da_compra(pagina, (2026, 9, 14))  # depois do fechamento de setembro
        self.assertEqual(self.primeira(pagina), "Outubro de 2026")
        nota = self.por_data(pagina, "f1_sugestao_fatura")
        self.assertTrue(nota.visible)
        self.assertIn("Sugerida pela data da compra (a fatura de outubro de 2026 fecha em 13/10/2026). A fatura "
                      "aberta era setembro de 2026.", " ".join(self.textos(pagina, nota)))
        self.escolher_data_da_compra(pagina, (2026, 9, 12))
        self.assertEqual(self.primeira(pagina), "Setembro de 2026")

    def test_escolha_manual_nao_e_substituida(self):
        pagina = self.abrir()
        self.configurar_fechamento()
        self.abrir_formulario_de_compra(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_primeira_fatura"))  # o campo abre o mesmo diálogo
        dialogo = self.dialogo(pagina)
        # O diálogo do cadastro lê Mês/Ano ao confirmar (sem evento de mudança).
        next(c for c in self.todos_do(dialogo) if isinstance(c, ft.Dropdown) and c.label == "Mês").value = "11"
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Confirmar"))
        self.assertEqual(self.primeira(pagina), "Novembro de 2026")
        self.escolher_data_da_compra(pagina, (2026, 9, 14))
        self.assertEqual(self.primeira(pagina), "Novembro de 2026")  # a escolha manual fica
        usar = self.por_data(pagina, "f1_usar_sugestao_fatura")
        self.assertTrue(usar.visible)
        self.assertIn("a fatura sugerida é outubro de 2026", " ".join(self.textos(pagina, self.por_data(
            pagina, "f1_sugestao_fatura"))))
        self.clicar(pagina, usar)
        self.assertEqual(self.primeira(pagina), "Outubro de 2026")
        self.assertFalse(usar.visible)

    def test_sem_fechamento_nao_ha_sugestao(self):
        pagina = self.abrir()
        self.abrir_formulario_de_compra(pagina)
        self.escolher_data_da_compra(pagina, (2026, 9, 14))
        self.assertEqual(self.primeira(pagina), "Setembro de 2026")
        self.assertFalse(self.por_data(pagina, "f1_sugestao_fatura").visible)

    def test_salvar_com_a_sugestao_usa_as_regras_de_sempre(self):
        pagina = self.abrir()
        self.configurar_fechamento()
        totais = {c: supercontas.obter_fatura(self.sc, c)["total"] for c in ("2026-09", "2026-10")}
        self.abrir_formulario_de_compra(pagina)
        self.campo(pagina, "Nome da compra").value = "Livro"
        self.digitar(pagina, self.campo(pagina, "Valor da compra"), "30,00")
        self.escolher_data_da_compra(pagina, (2026, 9, 14))
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        f = supercontas.obter_fatura(self.sc, "2026-10")
        self.assertIn("Livro", [l["nome"] for l in f["lancamentos"]])
        self.assertEqual(f["total"], totais["2026-10"] + 30.0)  # outubro é estimada: a previsão sobe
        self.assertEqual(supercontas.obter_fatura(self.sc, "2026-09")["total"], totais["2026-09"])


class TestEdicaoEP02(Base):
    def test_aviso_em_editar_compra_e_sugestao_na_p02(self):
        pagina = self.abrir()
        self.configurar_fechamento()
        # A TV foi lançada em setembro, com data de compra 14/09 (depois do fechamento de setembro).
        self.executar("UPDATE f1_lancamentos_series SET data_compra = '2026-09-14' WHERE serie_id = "
                      "(SELECT serie_id FROM contas WHERE id = ?)", (self.tv,))
        self.abrir_edicao_da_tv(pagina)
        aviso = self.por_data(pagina, "f1_aviso_sugestao_edicao")
        self.assertIn("A data da compra sugere a fatura de outubro de 2026 (fecha em 13/10/2026). Para mudar, use o "
                      "lápis.", " ".join(self.textos(pagina, aviso)))
        self.clicar(pagina, self.no_sufixo(pagina, "f1_alterar_primeira_fatura"))
        dialogo = self.dialogo(pagina)
        self.assertIn("Pela data da compra, a sugestão é outubro de 2026 (fecha em 13/10/2026).",
                      " ".join(self.textos(pagina, self.por_data(pagina, "f1_sugestao_p02", raiz=dialogo))))
        self.clicar(pagina, self.por_data(pagina, "f1_usar_sugestao_p02", raiz=dialogo))
        self.assertFalse(self.confirmar(pagina).disabled)
        self.clicar(pagina, self.confirmar(pagina))
        self.assertEqual(supercontas.obter_lancamento(self.tv)["primeira_competencia"], "2026-10")

    def test_sem_divergencia_sem_aviso(self):
        pagina = self.abrir()
        self.configurar_fechamento()
        self.executar("UPDATE f1_lancamentos_series SET data_compra = '2026-09-01' WHERE serie_id = "
                      "(SELECT serie_id FROM contas WHERE id = ?)", (self.tv,))
        self.abrir_edicao_da_tv(pagina)
        self.assertFalse(self.por_data(pagina, "f1_aviso_sugestao_edicao").visible)


# ============================================================================== legibilidade
class TestLegibilidade(Base):
    def percorrer(self, pagina, paleta, largura):
        pagina.width = largura
        self.configurar_fechamento()
        self.executar("UPDATE f1_lancamentos_series SET data_compra = '2026-09-14' WHERE serie_id = "
                      "(SELECT serie_id FROM contas WHERE id = ?)", (self.tv,))
        self.abrir_detalhes(pagina)
        self.registrar(pagina, f"Detalhes com fechamento ({largura})", paleta)
        self.clicar(pagina, self.por_data(pagina, "f1_editar_superconta"))
        self.registrar(pagina, f"Editar superconta com fechamento ({largura})", paleta)
        self.escolher_no_seletor(pagina, "f1_seletor_fechamento_superconta", (2026, 9, 12))
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_superconta"))
        self.registrar(pagina, f"Escopo do fechamento ({largura})", paleta)
        self.clicar(pagina, self.por_data(pagina, "f1_fechamento_em_diante", raiz=self.dialogo(pagina)))
        self.registrar(pagina, f"Fechamento salvo ({largura})", paleta)
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Entendi"))  # volta aos Detalhes
        self.clicar(pagina, self.por_data(pagina, "f1_adicionar_compra"))
        self.escolher_data_da_compra(pagina, (2026, 9, 14))
        self.registrar(pagina, f"Compra com sugestão ({largura})", paleta)

    def verificar(self, escuro, largura):
        self.percorrer(self.abrir(escuro=escuro), ESCURO if escuro else CLARO, largura)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=6)

    def test_claro_320(self):
        self.verificar(False, 320)

    def test_claro_420(self):
        self.verificar(False, 420)

    def test_claro_1000(self):
        self.verificar(False, 1000)

    def test_escuro_380(self):
        self.verificar(True, 380)

    def test_escuro_768(self):
        self.verificar(True, 768)

    def test_escuro_1000(self):
        self.verificar(True, 1000)


if __name__ == "__main__":
    unittest.main()
