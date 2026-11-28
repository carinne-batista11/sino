"""
test_f1_avista_e5_telas.py — F1 À Vista, E5 (26/11/2026): interfaces da Superconta À Vista e o novo fluxo de
criação, no app real sobre página simulada (banco temporário; hoje = 15/09/2026).

  * Nova conta -> "Superconta" abre Nova superconta (título, Voltar para a Nova conta, cartões À vista | Em
    crédito com À vista escolhida); À vista: nome, competência inicial (mês de Início), descrição; Salvar
    superconta abre os Detalhes, "Salvar e adicionar compra" abre o formulário da compra; Em crédito: o
    formulário validado da F1;
  * Nova conta aberta pelo "+" de uma categoria: só Conta comum;
  * Detalhes à vista: Pago / Sem compras, total e quantidade, categoria "Compras à vista", lista com data,
    forma de pagamento e categoria, editar e excluir; mês futuro sem "Adicionar compra" (D06);
  * Adicionar/Editar compra: Débito já escolhido, data limitada ao mês e a hoje, categoria opcional;
  * Editar superconta à vista: só nome e descrição; Início: linha paga sem botão de pagamento.
"""

import unittest

import flet as ft

from apoio_banco import db
from test_f1_interface import TesteF1Interface
from test_legibilidade_temas import percorrer_com_fundo

import pagamentos  # noqa: F401
import supercontas


class BaseE5(TesteF1Interface):
    def nova_conta(self, pagina):
        self.clicar(pagina, next(c for c in self.todos(pagina) if getattr(c, "data", None) == "nova_conta"))

    def criar_avista_pela_tela(self, pagina, nome="Compras do mês", adicionar=False):
        self.nova_conta(pagina)
        self.clicar(pagina, self.por_data(pagina, "modo_superconta"))
        self.campo(pagina, "Nome da superconta").value = nome
        self.campo(pagina, "Descrição (opcional)").value = "Despesas pagas no mês."
        self.clicar(pagina, self.por_data(pagina, "salvar_e_adicionar_compra" if adicionar else "salvar_superconta"))
        return self.consultar("SELECT id FROM f1_supercontas WHERE nome = ?", (nome,))[0][0]

    def dentro(self, raiz):
        return [c for c, _ in percorrer_com_fundo(raiz, "#000000")]

    def preencher_compra(self, pagina, nome="Supermercado", valor="350,00"):
        self.campo(pagina, "Nome da compra").value = nome
        self.campo(pagina, "Valor da compra").value = valor


class TestNovaSuperconta(BaseE5):
    def test_superconta_abre_a_nova_superconta_com_a_vista_escolhida(self):
        pagina = self.abrir()
        self.nova_conta(pagina)
        self.clicar(pagina, self.por_data(pagina, "modo_superconta"))
        self.assertIn("Nova superconta", self.textos(pagina))
        self.assertIsNone(self.por_data(pagina, "modo_da_conta"))  # os cartões Conta comum | Superconta saem
        self.assertIsNotNone(self.por_data(pagina, "modalidade_da_superconta"))
        selecionados = {c.data: any(getattr(i, "semantics_label", None) == "Selecionado" for i in self.dentro(c))
                        for c in self.por_data(pagina, "modalidade_da_superconta").controls}
        self.assertEqual(selecionados, {"modalidade_avista": True, "modalidade_credito": False})
        rotulos = {c.label for c in self.todos(pagina) if isinstance(c, (ft.TextField, ft.Dropdown))}
        # AV01 (27/11/2026): "Competência inicial" passou para os rótulos de Mês e Ano (mesma linha do Nome).
        # AV03: a Categoria aparece como campo fixo (somente leitura), nunca como seletor.
        self.assertTrue({"Nome da superconta", "Mês inicial", "Ano inicial", "Categoria",
                         "Descrição (opcional)"} <= rotulos)
        self.assertFalse({"Valor total da fatura", "Vencimento da fatura"} & rotulos)
        self.assertTrue(self.campo(pagina, "Categoria").read_only)
        self.assertEqual((self.campo(pagina, "Mês inicial").value, self.campo(pagina, "Ano inicial").value),
                         ("9", "2026"))
        self.assertIn("Superconta à vista", self.textos(pagina))
        # Voltar: de volta à Nova conta (conta comum)
        self.clicar(pagina, self.por_data(pagina, "voltar_nova_superconta"))
        self.assertIn("Nova conta", self.textos(pagina))
        self.assertIsNotNone(self.por_data(pagina, "modo_da_conta"))

    def test_salvar_a_vista_abre_os_detalhes_sem_fatura(self):
        pagina = self.abrir()
        sc = self.criar_avista_pela_tela(pagina)
        s = supercontas.obter_superconta(sc)
        self.assertEqual((s["modalidade"], s["competencia_inicial"], s["descricao"]),
                         ("avista", "2026-09", "Despesas pagas no mês."))
        self.assertIsNotNone(self.por_data(pagina, "f1_tela_detalhes_superconta"))
        self.assertIn("Sem compras", self.textos(pagina))
        self.assertIn("Compras à vista", self.textos(pagina))
        self.assertEqual(supercontas.competencias_com_fatura(sc), [])

    def test_competencia_inicial_escolhida(self):
        pagina = self.abrir()
        self.nova_conta(pagina)
        self.clicar(pagina, self.por_data(pagina, "modo_superconta"))
        self.campo(pagina, "Nome da superconta").value = "Viagem"
        self.campo(pagina, "Mês inicial").value = "7"  # AV01: rótulo "Mês inicial"
        self.clicar(pagina, self.por_data(pagina, "salvar_superconta"))
        sc = self.consultar("SELECT id FROM f1_supercontas WHERE nome = 'Viagem'")[0][0]
        self.assertEqual(supercontas.obter_superconta(sc)["competencia_inicial"], "2026-07")
        self.assertEqual(self.por_data(pagina, "f1_competencia").value, "Julho de 2026")

    def test_salvar_e_adicionar_compra_abre_o_formulario(self):
        pagina = self.abrir()
        self.criar_avista_pela_tela(pagina, adicionar=True)
        self.assertIsNotNone(self.por_data(pagina, "f1_compra_avista"))
        self.assertIn("Adicionar compra", self.textos(pagina))

    def test_validacoes(self):
        pagina = self.abrir()
        self.nova_conta(pagina)
        self.clicar(pagina, self.por_data(pagina, "modo_superconta"))
        self.clicar(pagina, self.por_data(pagina, "salvar_superconta"))
        self.assertIn("Digite um nome para a superconta.", self.textos(pagina))
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_supercontas")[0][0], 1)  # só a do popular_f1

    def test_em_credito_mantem_o_formulario_validado(self):
        pagina = self.abrir()
        self.nova_conta(pagina)
        self.clicar(pagina, self.por_data(pagina, "modo_superconta"))
        self.clicar(pagina, self.por_data(pagina, "modalidade_credito"))
        rotulos = {c.label for c in self.todos(pagina) if isinstance(c, (ft.TextField, ft.Dropdown))}
        self.assertTrue({"Nome da superconta", "Valor total da fatura", "Vencimento da fatura",
                         "Detalhamento da fatura", "Descrição (opcional)"} <= rotulos)
        self.campo(pagina, "Nome da superconta").value = "Cartão Inter"
        self.campo(pagina, "Valor total da fatura").value = "500,00"
        self.escolher_data(pagina, (2026, 10, 10))
        self.clicar(pagina, self.por_data(pagina, "salvar_superconta"))
        sc = self.consultar("SELECT modalidade, categoria_id FROM f1_supercontas WHERE nome = 'Cartão Inter'")[0]
        self.assertEqual(sc, ("credito", self.cat["Cartão de crédito"]))

    def test_nova_conta_pelo_mais_da_categoria_so_conta_comum(self):
        pagina = self.abrir()
        self.clicar(pagina, next(c for c in self.todos(pagina) if getattr(c, "data", None) == ("aba", "categorias")))
        mais = next(c for c in self.todos(pagina) if isinstance(c, ft.IconButton)
                    and getattr(c.icon, "semantics_label", None) == "Nova conta na categoria Moradia")
        self.clicar(pagina, mais)
        self.assertIsNotNone(self.por_data(pagina, "modo_comum"))
        self.assertIsNone(self.por_data(pagina, "modo_superconta"))


class BaseAvistaPronta(BaseE5):
    def abrir_avista(self, compras=(), largura=1000):
        pagina = self.abrir()
        pagina.width = largura
        self.avista = supercontas.criar_superconta_avista(self.usuario, "Compras do mês", "2026-09",
                                                          descricao="Despesas do mês.")
        self.ids = {}
        for nome, valor, data, forma, categoria in compras:
            self.ids[nome] = supercontas.adicionar_compra_avista(
                self.avista, "2026-09", nome, valor, data, forma,
                categoria_id=self.cat[categoria] if categoria else None)
        self.ir_para_inicio(pagina)
        linha = next(c for c in self.todos(pagina) if isinstance(c, ft.Container)
                     and c.data in ("linha_conta", "linha_conta_empilhada")
                     and "Compras do mês" in " ".join(self.textos(pagina, c)))
        self.clicar(pagina, linha)
        return pagina


COMPRAS = (("Supermercado", 350.0, "2026-09-05", "debito", "Mercado"), ("Farmácia", 85.0, "2026-09-12", "pix", None),
           ("Cinema", 60.0, "2026-09-15", "dinheiro", "Lazer"))


class TestDetalhesAvista(BaseAvistaPronta):
    def test_detalhes_pago_total_quantidade_e_lista(self):
        pagina = self.abrir_avista(COMPRAS)
        textos = self.textos(pagina)
        for esperado in ("Compras do mês", "À vista", "Pago", "Total das compras", "R$ 495,00", "Quantidade de compras",
                         "3", "Compras à vista", "Despesas do mês.", "Compras relacionadas", "Setembro de 2026"):
            self.assertIn(esperado, textos)
        for ausente in ("Vencimento", "Total pago", "Saldo devedor", "Marcar como paga", "Registrar pagamento parcial",
                        "Pagamentos registrados", "Detalhar compra", "Compras não detalhadas"):
            self.assertNotIn(ausente, textos)
        linha = self.por_data(pagina, f"f1_compra_{self.ids['Farmácia']}")
        textos_linha = self.textos(pagina, linha)
        self.assertIn("12/09/2026", textos_linha)
        self.assertIn("Pix", textos_linha)
        self.assertIn("💵 Compras à vista", textos_linha)  # sem categoria própria: herda (M02)
        self.assertIn("R$ 85,00", textos_linha)
        nomes = [b.icon.semantics_label for b in self.dentro(linha) if isinstance(b, ft.IconButton)]
        self.assertIn("Editar compra Farmácia", nomes)
        self.assertIn("Excluir compra Farmácia", nomes)
        self.assertIsNotNone(self.por_data(pagina, "f1_cabecalho_colunas_avista"))  # tabela em janela larga

    def test_janela_estreita_compacta(self):
        pagina = self.abrir_avista(COMPRAS, largura=380)
        self.assertIsNone(self.por_data(pagina, "f1_cabecalho_colunas_avista"))
        self.assertIn("Débito", self.textos(pagina, self.por_data(pagina, f"f1_compra_{self.ids['Supermercado']}")))

    def test_mes_futuro_nao_oferece_adicionar(self):
        pagina = self.abrir_avista(COMPRAS)
        self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
        self.assertEqual(self.por_data(pagina, "f1_competencia").value, "Outubro de 2026")
        self.assertIn("Sem compras", self.textos(pagina))
        self.assertIsNone(self.por_data(pagina, "f1_adicionar_compra"))
        self.assertIsNotNone(self.por_data(pagina, "f1_avista_mes_futuro"))
        self.assertTrue(self.por_data(pagina, "f1_proxima_fatura").disabled is False)
        self.clicar(pagina, self.por_data(pagina, "f1_fatura_anterior"))
        self.assertTrue(self.por_data(pagina, "f1_fatura_anterior").disabled)  # competência inicial

    def test_inicio_linha_paga_sem_botao_de_pagamento(self):
        pagina = self.abrir_avista(COMPRAS)
        self.ir_para_inicio(pagina)
        linha = next(c for c in self.todos(pagina) if isinstance(c, ft.Container)
                     and c.data in ("linha_conta", "linha_conta_empilhada")
                     and "Compras do mês" in " ".join(self.textos(pagina, c)))
        textos = " ".join(self.textos(pagina, linha))
        self.assertIn("Pago", textos)
        self.assertIn("Superconta à vista", textos)
        self.assertNotIn("Estimativa", textos)
        nomes = [b.icon.semantics_label or "" for b in self.dentro(linha) if isinstance(b, ft.IconButton)]
        self.assertFalse(any("como pendente" in n or "como paga" in n for n in nomes))
        self.assertTrue(any(n.startswith("Editar conta Compras do mês") for n in nomes))


class TestCompraAvista(BaseAvistaPronta):
    def test_adicionar_compra_debito_ja_escolhido(self):
        pagina = self.abrir_avista()
        self.clicar(pagina, self.por_data(pagina, "f1_adicionar_compra"))
        self.assertEqual(self.campo(pagina, "Forma de pagamento").value, "debito")
        self.assertEqual([o.text for o in self.campo(pagina, "Forma de pagamento").options], ["Débito", "Pix", "Dinheiro"])
        self.assertEqual(self.campo(pagina, "Data da compra").value, "15/09/2026")  # hoje, dentro do mês
        self.assertFalse(any("Cartão de crédito" in o.text or "Compras à vista" in o.text
                             for o in self.campo(pagina, "Categoria").options))
        seletor = [o for o in pagina.overlay if isinstance(o, ft.DatePicker)][-1]
        self.assertEqual((seletor.first_date.isoformat()[:10], seletor.last_date.isoformat()[:10]),
                         ("2026-09-01", "2026-09-15"))
        self.preencher_compra(pagina)
        self.campo(pagina, "Forma de pagamento").value = "pix"
        self.escolher_data(pagina, (2026, 9, 5))
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra_avista"))
        l = supercontas.obter_fatura(self.avista, "2026-09")["lancamentos"][0]
        self.assertEqual((l["nome"], l["valor"], l["data_compra"], l["forma_pagamento"], l["categoria_id"]),
                         ("Supermercado", 350.0, "2026-09-05", "pix", None))
        self.assertIsNotNone(self.por_data(pagina, "f1_tela_detalhes_superconta"))
        self.assertIn("Pago", self.textos(pagina))

    def test_validacoes_do_formulario(self):
        pagina = self.abrir_avista()
        self.clicar(pagina, self.por_data(pagina, "f1_adicionar_compra"))
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra_avista"))
        self.assertEqual(self.por_data(pagina, "f1_erro_compra_avista").value, "Digite um nome para a compra.")
        self.campo(pagina, "Nome da compra").value = "X"
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra_avista"))
        self.assertEqual(self.por_data(pagina, "f1_erro_compra_avista").value, "Informe um valor válido.")
        self.assertEqual(supercontas.competencias_com_fatura(self.avista), [])

    def test_editar_compra(self):
        pagina = self.abrir_avista(COMPRAS)
        self.clicar(pagina, self.por_data(pagina, f"f1_editar_compra_{self.ids['Cinema']}"))
        self.assertIn("Editar compra", self.textos(pagina))
        self.assertEqual(self.campo(pagina, "Nome da compra").value, "Cinema")
        self.assertEqual(self.campo(pagina, "Forma de pagamento").value, "dinheiro")
        self.assertEqual(self.campo(pagina, "Categoria").value, str(self.cat["Lazer"]))
        self.campo(pagina, "Valor da compra").value = "70,00"
        self.campo(pagina, "Forma de pagamento").value = "debito"
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra_avista"))
        l = supercontas.obter_lancamento(self.ids["Cinema"])
        self.assertEqual((l["valor"], l["forma_pagamento"]), (70.0, "debito"))
        self.assertEqual(supercontas.obter_fatura(self.avista, "2026-09")["total"], 505.0)

    def test_excluir_compra(self):
        pagina = self.abrir_avista(COMPRAS)
        self.clicar(pagina, self.por_data(pagina, f"f1_excluir_compra_{self.ids['Cinema']}"))
        dialogo = self.dialogo(pagina)
        self.assertIn("Não há estorno", " ".join(self.textos(pagina, dialogo)))
        self.clicar(pagina, self.por_data(pagina, "f1_confirmar_excluir_compra_avista", raiz=dialogo))
        self.assertEqual(supercontas.obter_fatura(self.avista, "2026-09")["total"], 435.0)
        self.assertIsNone(self.por_data(pagina, f"f1_compra_{self.ids['Cinema']}"))


class TestEditarEExcluirAvista(BaseAvistaPronta):
    def test_editar_so_nome_e_descricao(self):
        pagina = self.abrir_avista(COMPRAS)
        self.clicar(pagina, self.por_data(pagina, "f1_editar_superconta"))
        # AV05 (27/11/2026): só nome e descrição se editam; Categoria e Compras relacionadas são somente
        # leitura; nenhum campo de vencimento, total, parcelas, recorrência ou pagamento.
        campos = [c for c in self.todos(pagina) if isinstance(c, (ft.TextField, ft.Dropdown))]
        self.assertEqual({c.label for c in campos if not getattr(c, "read_only", False)},
                         {"Nome da superconta", "Descrição (opcional)"})
        self.assertEqual({c.label for c in campos if getattr(c, "read_only", False)},
                         {"Categoria", "Compras relacionadas"})
        self.digitar(pagina, self.campo(pagina, "Nome da superconta"), "Dia a dia")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_superconta"))
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Entendi"))  # AV05: "Alteração salva", como no crédito
        self.assertEqual(supercontas.obter_superconta(self.avista)["nome"], "Dia a dia")
        self.assertIn("Dia a dia", self.textos(pagina))

    def test_excluir_fala_em_compras(self):
        pagina = self.abrir_avista(COMPRAS)
        self.clicar(pagina, self.por_data(pagina, "f1_excluir_superconta"))
        texto = " ".join(self.textos(pagina, self.dialogo(pagina)))
        self.assertIn("Somente este mês: 3 compras", texto)
        self.assertIn("Os meses anteriores a setembro de 2026", texto)
        self.assertNotIn("fatura", texto)


if __name__ == "__main__":
    unittest.main()
