"""
F1 EXPERIMENTAL — cartão e janela "Compras futuras" (06/11/2026, autorizado pela autora).

Só apresentação (nenhuma regra financeira, schema ou dado muda):
  * Detalhes da superconta: Valor total | Vencimento; Total pago | Saldo devedor;
    Categoria | Compras futuras; Descrição (largura total). Os cartões Parcelas
    futuras e Recorrências futuras saíram;
  * cartão: "X compras futuras" -- compras distintas (séries) com parcela ou
    ocorrência depois da fatura visualizada; sem valores; lupa para a janela;
  * janela: uma linha por compra -- nome, tipo (com a próxima parcela, na
    parcelada; "sem término", quando for o caso), o mês/ano da próxima parcela ou
    ocorrência e o valor dela, nunca um total; referência = competência
    visualizada; introdução "Próximas parcelas e recorrências após <mês> de <ano>.";
  * janela somente de consulta (decisão de 06/11): linhas sem lupa, sem abrir
    detalhes e sem editar.
"""

from test_f1_compras_colunas import TesteColunas
from test_legibilidade_temas import percorrer_com_fundo
from test_sessao_tema import CLARO, ESCURO, ft

import supercontas  # noqa: E402
from test_f1_supercontas import criar_lancamento_prototipo  # noqa: E402  (F1-07)

MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho",
         "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")


class TesteComprasFuturas(TesteColunas):
    def cartoes(self, pagina):
        grade = next(c for c in self.todos(pagina) if isinstance(c, ft.ResponsiveRow)
                     and any(getattr(x, "data", None) == "f1_compras_futuras" for x in c.controls))
        return grade.controls

    def rotulo(self, pagina, cartao):
        return self.textos(pagina, cartao)[0]

    def abrir_janela(self, pagina):
        self.clicar(pagina, self.por_data(pagina, "f1_ver_compras_futuras"))
        dialogo = self.dialogo(pagina)
        self.assertEqual(dialogo.data, "f1_dialogo_compras_futuras")
        return dialogo

    def linhas_da_janela(self, pagina, dialogo):
        return [c for c, _ in percorrer_com_fundo(dialogo, "#000000")
                if isinstance(c, ft.Row) and isinstance(c.data, str) and c.data.startswith("f1_compra_futura_")]

    def quantidade(self, pagina):
        return self.textos(pagina, self.por_data(pagina, "f1_compras_futuras"))[1]


# 1 -----------------------------------------------------------------------------
class TestPosicaoDosCartoes(TesteComprasFuturas):
    def test_ordem_e_larguras(self):
        pagina = self.abrir_em(1000)
        cartoes = self.cartoes(pagina)
        self.assertEqual([self.rotulo(pagina, c) for c in cartoes],
                         # Sino 6.16 (grade aprovada): Valor | Saldo; Fechamento | Vencimento; Categoria |
                         # Compras futuras; Descrição. O "Total pago" fica no cabeçalho dos pagamentos.
                         ["Valor total da fatura", "Saldo devedor", "Fechamento", "Vencimento",
                          "Categoria", "Compras futuras", "Descrição"])
        metade, inteira = {"xs": 12, "lg": 6}, {"xs": 12}
        self.assertEqual([c.col for c in cartoes], [metade] * 6 + [inteira])
        self.assertIsNone(self.por_data(pagina, "f1_parcelas_futuras"))
        self.assertIsNone(self.por_data(pagina, "f1_recorrencias_futuras"))

    def test_categoria_preserva_conteudo(self):
        pagina = self.abrir_em(1000)
        categoria = self.por_data(pagina, "f1_cartao_categoria")
        self.assertEqual(self.textos(pagina, categoria), ["Categoria", "Cartão de crédito"])
        icone = next(c for c, _ in percorrer_com_fundo(categoria, "#000000")
                     if isinstance(c, ft.Icon))
        self.assertEqual(icone.icon, ft.Icons.FOLDER_OUTLINED)

    def test_cartao_sem_valores_e_com_lupa(self):
        pagina = self.abrir_em(1000)
        cartao = self.por_data(pagina, "f1_compras_futuras")
        self.assertEqual(self.textos(pagina, cartao), ["Compras futuras", "2 compras futuras"])
        self.assertFalse([t for t in self.textos(pagina, cartao) if "R$" in t])
        lupa = self.por_data(pagina, "f1_ver_compras_futuras", cartao)
        self.assertEqual(lupa.icon.semantics_label, "Ver compras futuras")
        self.assertEqual(lupa.tooltip, "Ver compras futuras")


# 2, 3, 9 ------------------------------------------------------------------------
class TestContagem(TesteComprasFuturas):
    def test_singular_plural_e_zero(self):
        pagina = self.abrir_em(1000)
        self.assertEqual(self.quantidade(pagina), "2 compras futuras")      # setembro: TV + Streaming
        self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
        self.assertEqual(self.quantidade(pagina), "2 compras futuras")      # outubro: TV (3/3) + Streaming
        self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
        self.assertEqual(self.quantidade(pagina), "1 compra futura")        # novembro: só Streaming
        supercontas.criar_superconta(self.usuario, "Cartão Inter", 50.0, "2026-09-10")
        self.ir_para_inicio(pagina)
        self.abrir_linha(pagina, "Cartão Inter")
        self.assertEqual(self.quantidade(pagina), "0 compras futuras")

    def test_compra_de_36_parcelas_conta_uma_vez(self):
        pagina = self.abrir_em(1000)
        criar_lancamento_prototipo(self.sc, "Curso", 3600.0, "parcelada", "2026-09", parcelas=36)
        self.reabrir(pagina)
        self.assertEqual(self.quantidade(pagina), "3 compras futuras")
        f = supercontas.obter_fatura(self.sc, "2026-09")
        self.assertEqual(f["parcelas_futuras"], 2 + 35)  # as parcelas continuam todas lá
        self.assertEqual(len(supercontas.compras_futuras(self.sc, "2026-09")), 3)

    def test_quantidade_igual_a_lista(self):
        self.abrir()
        criar_lancamento_prototipo(self.sc, "Academia", 100.0, "mensal", "2026-09", termino="2026-12")
        criar_lancamento_prototipo(self.sc, "Seguro", 600.0, "anual", "2026-09")
        criar_lancamento_prototipo(self.sc, "Fone", 200.0, "parcelada", "2026-08", parcelas=2)  # termina em setembro
        for competencia in ("2026-09", "2026-10", "2026-11", "2026-12"):
            f = supercontas.obter_fatura(self.sc, competencia)
            soma = f["compras_com_parcelas_futuras"] + f["recorrencias_com_termino"] + f["recorrencias_sem_termino"]
            self.assertEqual(len(supercontas.compras_futuras(self.sc, competencia)), soma, competencia)

    def test_sem_ocorrencias_futuras_nao_aparece(self):
        pagina = self.abrir_em(1000)
        criar_lancamento_prototipo(self.sc, "Fone", 200.0, "parcelada", "2026-08", parcelas=2)  # 2/2 em setembro
        criar_lancamento_prototipo(self.sc, "Show", 80.0, "unica", "2026-09")
        criar_lancamento_prototipo(self.sc, "Revista", 30.0, "mensal", "2026-09", termino="2026-09")
        self.reabrir(pagina)
        self.assertEqual(self.quantidade(pagina), "2 compras futuras")
        textos = self.textos(pagina, self.abrir_janela(pagina))
        for nome in ("Fone", "Show", "Revista", "Mercado"):
            self.assertNotIn(nome, textos)


# 4, 5, 6, 7, 8 ----------------------------------------------------------------
class TestJanela(TesteComprasFuturas):
    def test_uma_linha_por_compra_com_tipo_e_proximo_valor(self):
        pagina = self.abrir_em(1000)
        academia = criar_lancamento_prototipo(self.sc, "Academia", 100.0, "mensal", "2026-09", termino="2026-12")
        criar_lancamento_prototipo(self.sc, "Seguro", 600.0, "anual", "2026-09")
        criar_lancamento_prototipo(self.sc, "Anuidade", 50.0, "anual", "2026-09", termino="2028-09")
        self.reabrir(pagina)
        dialogo = self.abrir_janela(pagina)
        linhas = self.linhas_da_janela(pagina, dialogo)
        conteudo = {tuple(self.textos(pagina, l))[0]: tuple(self.textos(pagina, l))[1:] for l in linhas}
        self.assertEqual(conteudo, {
            "Academia": ("Recorrente mensal · outubro/2026", "R$ 100,00"),  # com término; não R$ 300,00
            "TV": ("Parcelada · 2/3 · outubro/2026", "R$ 100,00"),
            "Assinaturas": ("Recorrente mensal · sem término · outubro/2026", "R$ 40,00"),
            "Anuidade": ("Recorrente anual · setembro/2027", "R$ 50,00"),
            "Seguro": ("Recorrente anual · sem término · setembro/2027", "R$ 600,00"),
        })
        self.assertEqual(len(linhas), 5)
        self.assertIsNotNone(academia)
        self.assertFalse([t for t in self.textos(pagina, dialogo) if t in ("R$ 300,00", "R$ 200,00")])  # sem totais

    def test_anual_proxima_ocorrencia_em_outro_ano(self):
        self.abrir()
        criar_lancamento_prototipo(self.sc, "Seguro", 600.0, "anual", "2026-09")
        seguro = next(c for c in supercontas.compras_futuras(self.sc, "2026-09") if c["nome"] == "Seguro")
        self.assertEqual((seguro["tipo"], seguro["termino"], seguro["proxima_competencia"], seguro["valor_proximo"]),
                         ("anual", None, "2027-09", 600.0))

    def test_referencia_e_a_fatura_visualizada(self):
        pagina = self.abrir_em(1000)
        textos = self.textos(pagina, self.abrir_janela(pagina))
        self.assertIn("Parcelada · 2/3 · outubro/2026", textos)               # setembro -> outubro
        self.assertIn("Próximas parcelas e recorrências após setembro de 2026.", textos)
        self.fechar_dialogos(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
        textos = self.textos(pagina, self.abrir_janela(pagina))
        self.assertIn("Parcelada · 3/3 · novembro/2026", textos)              # outubro -> novembro
        self.assertIn("Próximas parcelas e recorrências após outubro de 2026.", textos)
        self.fechar_dialogos(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
        textos = self.textos(pagina, self.abrir_janela(pagina))
        self.assertNotIn("TV", textos)                                        # novembro: sem parcelas depois

    def test_valor_da_proxima_parcela_e_o_do_banco(self):
        self.abrir()
        criar_lancamento_prototipo(self.sc, "Notebook", 1000.0, "parcelada", "2026-09", parcelas=3)  # 333,34 + 2 x 333,33
        primeira = {}
        for p in supercontas.parcelas_futuras(self.sc, "2026-09"):
            primeira.setdefault(p["serie_id"], p)
        for c in supercontas.compras_futuras(self.sc, "2026-09"):
            if c["tipo"] == "parcelada":
                p = primeira[c["serie_id"]]
                self.assertEqual((c["valor_proximo"], c["parcela"], c["proxima_competencia"]),
                                 (p["valor"], p["parcela"], p["competencia"]))

    def test_ordem_pela_proxima_competencia_e_nome_sem_acento(self):
        self.abrir()
        for nome in ("Zebra", "Água", "Bola"):
            criar_lancamento_prototipo(self.sc, nome, 10.0, "mensal", "2026-09")
        nomes = [c["nome"] for c in supercontas.compras_futuras(self.sc, "2026-09")]
        self.assertEqual(nomes, ["Água", "Assinaturas", "Bola", "TV", "Zebra"])  # "Streaming" virou "Assinaturas" (6.13)


# 2 (06/11, segunda rodada): competência da próxima parcela ou ocorrência ----------
class TestCompetenciaDaProxima(TesteComprasFuturas):
    def apoio(self, pagina, dialogo):
        return {self.textos(pagina, l)[0]: self.textos(pagina, l)[1] for l in self.linhas_da_janela(pagina, dialogo)}

    def ir_para(self, pagina, vezes):
        for _ in range(vezes):
            self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))

    def test_mensal_anual_e_sem_termino(self):
        pagina = self.abrir_em(1000)
        criar_lancamento_prototipo(self.sc, "Academia", 100.0, "mensal", "2026-09", termino="2027-03")
        criar_lancamento_prototipo(self.sc, "Seguro", 600.0, "anual", "2026-09")
        criar_lancamento_prototipo(self.sc, "Anuidade", 50.0, "anual", "2026-03", termino="2028-03")
        self.reabrir(pagina)
        apoio = self.apoio(pagina, self.abrir_janela(pagina))
        self.assertEqual(apoio["Academia"], "Recorrente mensal · outubro/2026")
        self.assertEqual(apoio["Assinaturas"], "Recorrente mensal · sem término · outubro/2026")
        self.assertEqual(apoio["Seguro"], "Recorrente anual · sem término · setembro/2027")
        self.assertEqual(apoio["Anuidade"], "Recorrente anual · março/2027")
        self.assertEqual(apoio["TV"], "Parcelada · 2/3 · outubro/2026")

    def test_data_e_a_proxima_competencia_registrada(self):
        # O mês/ano vem da competência que o Sino já registra (nenhum cálculo novo).
        pagina = self.abrir_em(1000)
        criar_lancamento_prototipo(self.sc, "Seguro", 600.0, "anual", "2026-09")
        self.reabrir(pagina)
        apoio = self.apoio(pagina, self.abrir_janela(pagina))
        for c in supercontas.compras_futuras(self.sc, "2026-09"):
            ano, mes = c["proxima_competencia"].split("-")
            self.assertTrue(apoio[c["nome"]].endswith(f" · {MESES[int(mes) - 1]}/{ano}"), c["nome"])

    def test_transicao_de_dezembro_para_janeiro(self):
        pagina = self.abrir_em(1000)
        criar_lancamento_prototipo(self.sc, "Notebook", 400.0, "parcelada", "2026-11", parcelas=4)
        criar_lancamento_prototipo(self.sc, "Academia", 100.0, "mensal", "2026-09", termino="2027-03")
        criar_lancamento_prototipo(self.sc, "Licença", 90.0, "anual", "2027-01")
        self.reabrir(pagina)
        self.ir_para(pagina, 3)
        self.assertEqual(self.por_data(pagina, "f1_competencia").value, "Fatura de dezembro de 2026")
        dialogo = self.abrir_janela(pagina)
        self.assertIn("Próximas parcelas e recorrências após dezembro de 2026.", self.textos(pagina, dialogo))
        apoio = self.apoio(pagina, dialogo)
        self.assertEqual(apoio, {
            "Academia": "Recorrente mensal · janeiro/2027",
            "Licença": "Recorrente anual · sem término · janeiro/2027",
            "Notebook": "Parcelada · 3/4 · janeiro/2027",
            "Assinaturas": "Recorrente mensal · sem término · janeiro/2027",
        })
        self.fechar_dialogos(pagina)
        self.ir_para(pagina, 1)
        self.assertEqual(self.por_data(pagina, "f1_competencia").value, "Fatura de janeiro de 2027")
        dialogo = self.abrir_janela(pagina)
        self.assertIn("Próximas parcelas e recorrências após janeiro de 2027.", self.textos(pagina, dialogo))
        apoio = self.apoio(pagina, dialogo)
        self.assertEqual(apoio["Academia"], "Recorrente mensal · fevereiro/2027")
        self.assertEqual(apoio["Licença"], "Recorrente anual · sem término · janeiro/2028")
        self.assertEqual(apoio["Notebook"], "Parcelada · 4/4 · fevereiro/2027")

    def test_mes_e_ano_nao_se_separam_na_quebra(self):
        # 380 px: "fevereiro/2027" não pode quebrar na barra (separadores invisíveis U+2060).
        pagina = self.abrir_em(380)
        dialogo = self.abrir_janela(pagina)
        apoio = [c for c, _ in percorrer_com_fundo(dialogo, "#000000")
                 if isinstance(c, ft.Text) and isinstance(c.value, str) and c.value.startswith(("Parcelada", "Recorrente"))]
        self.assertTrue(apoio)
        for texto in apoio:
            self.assertIn("outubro\u2060/\u20602026", texto.value)

    def test_valor_continua_o_da_proxima(self):
        pagina = self.abrir_em(1000)
        criar_lancamento_prototipo(self.sc, "Academia", 100.0, "mensal", "2026-09", termino="2026-12")
        self.reabrir(pagina)
        dialogo = self.abrir_janela(pagina)
        linha = next(l for l in self.linhas_da_janela(pagina, dialogo) if self.textos(pagina, l)[0] == "Academia")
        self.assertEqual(self.textos(pagina, linha), ["Academia", "Recorrente mensal · outubro/2026", "R$ 100,00"])
        self.assertNotIn("R$ 300,00", self.textos(pagina, dialogo))


# 10, 11 --------------------------------------------------------------------------
class TestSemLupaIndividualENavegacao(TesteComprasFuturas):
    def test_linhas_sem_lupa_individual(self):
        # Decisão de 06/11: janela somente de consulta -- nenhuma ação por compra.
        pagina = self.abrir_em(1000)
        dialogo = self.abrir_janela(pagina)
        for linha in self.linhas_da_janela(pagina, dialogo):
            controles = [c for c, _ in percorrer_com_fundo(linha, "#000000")]
            self.assertFalse([c for c in controles if isinstance(c, ft.IconButton)], linha.data)
            self.assertFalse([c for c in controles if getattr(c, "on_click", None)], linha.data)
        self.assertEqual([b.content for b in dialogo.actions], ["Fechar"])

    def test_fechar_volta_a_mesma_fatura(self):
        pagina = self.abrir_em(1000)
        self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
        dialogo = self.abrir_janela(pagina)
        self.clicar(pagina, dialogo.actions[0])
        self.assertFalse(dialogo.open)
        self.assertEqual(self.por_data(pagina, "f1_competencia").value, "Fatura de outubro de 2026")
        self.assertIsNotNone(self.por_data(pagina, "f1_tela_detalhes_superconta"))

    def test_edicao_de_compras_continua_igual(self):
        pagina = self.abrir_em(1000)
        self.clicar(pagina, self.por_data(pagina, f"f1_editar_compra_{self.tv}"))
        self.assertIsNotNone(self.por_data(pagina, "f1_editar_compra"))


# 12 ------------------------------------------------------------------------------
class TestResponsividadeEAcessibilidade(TesteComprasFuturas):
    def test_larguras(self):
        pagina = self.abrir(escuro=False)
        for largura in (380, 1000, 1300):
            with self.subTest(largura=largura):
                self.em_largura(pagina, largura)
                self.assertEqual(self.quantidade(pagina), "2 compras futuras")
                dialogo = self.abrir_janela(pagina)
                self.assertEqual(len(self.linhas_da_janela(pagina, dialogo)), 2)
                self.fechar_dialogos(pagina)

    def test_lista_longa_rola_e_valor_nao_quebra(self):
        pagina = self.abrir_em(1000)
        for i in range(8):
            criar_lancamento_prototipo(self.sc, f"Assinatura {i}", 10.0 + i, "mensal", "2026-09")
        self.reabrir(pagina)
        dialogo = self.abrir_janela(pagina)
        self.assertTrue(dialogo.scrollable)   # mais de 6 compras: rolagem, altura limitada à tela
        for linha in self.linhas_da_janela(pagina, dialogo):
            valor = linha.controls[-1]
            self.assertTrue(valor.no_wrap)
            self.assertTrue(linha.controls[0].expand)  # o nome quebra; o valor fica à direita

    def test_lista_curta_sem_rolagem(self):
        pagina = self.abrir_em(1000)
        self.assertFalse(self.abrir_janela(pagina).scrollable)


class TestTemas(TesteComprasFuturas):
    """Verificador da Sino 6.11 (contraste e legibilidade): cartões e janela em 380 e 1300 px."""

    def percorrer(self, pagina, paleta, largura):
        pagina.width = largura
        criar_lancamento_prototipo(self.sc, "Seguro", 600.0, "anual", "2026-09")
        self.abrir_detalhes(pagina)
        self.registrar(pagina, f"Detalhes com Compras futuras ({largura})", paleta)
        self.abrir_janela(pagina)
        self.registrar(pagina, f"Janela Compras futuras ({largura})", paleta)

    def test_claro_380(self):
        self.percorrer(self.abrir(), CLARO, 380)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=1)

    def test_claro_1300(self):
        self.percorrer(self.abrir(), CLARO, 1300)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=1)

    def test_escuro_380(self):
        self.percorrer(self.abrir(escuro=True), ESCURO, 380)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=1)

    def test_escuro_1300(self):
        self.percorrer(self.abrir(escuro=True), ESCURO, 1300)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=1)


# 13, 14 ---------------------------------------------------------------------------
class TestPreservacao(TesteComprasFuturas):
    def test_compras_relacionadas_30_30_30_10_intacta(self):
        pagina = self.abrir_em(1000)
        cab = self.por_data(pagina, "f1_cabecalho_colunas")
        self.assertEqual([(c.expand, c.width) for c in cab.content.controls], [(3, None), (3, None), (3, None), (1, None)])
        self.assertEqual(self.textos(pagina, cab), ["Nome da compra", "Categoria", "Valor", "Ações"])

    def test_nada_gravado_e_fatura_igual(self):
        pagina = self.abrir(escuro=False)
        criar_lancamento_prototipo(self.sc, "Seguro", 600.0, "anual", "2026-09")
        antes = self.foto()
        faturas = {c: supercontas.obter_fatura(self.sc, c) for c in ("2026-09", "2026-10", "2026-11")}
        for largura in (380, 1000, 1300):
            pagina.width = largura
            self.abrir_detalhes(pagina)
            self.abrir_janela(pagina)
            self.fechar_dialogos(pagina)
            self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
            self.abrir_janela(pagina)
            self.fechar_dialogos(pagina)
            self.ir_para_inicio(pagina)
        self.assertEqual(self.foto(), antes)
        self.assertEqual({c: supercontas.obter_fatura(self.sc, c) for c in faturas}, faturas)
