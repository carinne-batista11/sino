"""
F1 EXPERIMENTAL — tabela 30/30/30/10 de "Compras relacionadas" (06/11/2026,
aprovada pela autora na prévia provas/previa_30_30_30_10).

Só apresentação (nenhuma função de dados, regra financeira, limite de
caracteres ou banco muda):
  * quatro colunas -- Nome da compra | Categoria | Valor | Ações -- com pesos
    3 : 3 : 3 : 1 e nenhum espaço entre elas: 30% | 30% | 30% | 10% da largura
    útil, as mesmas no cabeçalho e em todas as linhas;
  * o tipo de conta saiu só desta lista (continua no formulário da compra e nos
    cartões Parcelas futuras / Recorrências futuras);
  * conteúdo alinhado ao início de cada coluna; o bloco "R$ + número" mantém o
    "R$" fixo e os centavos alinhados; Ações (ícones e rótulo) centralizadas;
  * tabela larga a partir de 960 px (os 10% de Ações comportam os dois botões de
    ícone, 2 x 40 px); abaixo, a apresentação compacta;
  * 12 px abaixo dos botões até o cabeçalho das colunas (inalterado).
Substitui test_f1_compras_espacamento.py (distribuição de cinco colunas, 5 : 4 : 3).
As larguras reais medidas nas capturas estão em provas/compras_30_30_30_10.
"""

from test_f1_compras_refinamento import VALORES_DA_FAIXA, TesteRefinamento
from test_sessao_tema import CLARO, ESCURO, ft

import limites  # noqa: E402
import supercontas  # noqa: E402
from test_f1_supercontas import criar_lancamento_prototipo  # noqa: E402  (F1-07)

PESOS = [3, 3, 3, 1]
BOTAO_DE_ICONE = 40  # ft.IconButton padrão (ícone de 20 px + 10 px de cada lado)


def util_da_tabela(janela):
    """Largura útil da linha da tabela, medida nas capturas: janela - 126 px
    (874 px em 1000; 1174 em 1300; 834 em 960)."""
    return janela - 126


class Teste30(TesteRefinamento):
    def celulas(self, pagina, data):
        return self.linha(pagina, data).content.controls

    def todas(self, pagina):
        return [self.por_data(pagina, "f1_cabecalho_colunas"), *self.linhas(pagina)]


class TestQuatroColunas(Teste30):
    def test_pesos_3_3_3_1_sem_espaco_no_cabecalho_e_nas_linhas(self):
        pagina = self.abrir(escuro=False)
        for largura in (960, 1000, 1300):
            with self.subTest(largura=largura):
                self.em_largura(pagina, largura)
                for linha in self.todas(pagina):
                    conteudo = linha.content
                    self.assertEqual(conteudo.spacing, 0, linha.data)
                    self.assertEqual([(c.expand, c.width) for c in conteudo.controls],
                                     [(p, None) for p in PESOS], linha.data)
                    self.assertEqual((linha.padding.left, linha.padding.right), (4, 4))

    def test_proporcoes_sao_30_30_30_10(self):
        total = sum(PESOS)
        self.assertEqual([p / total for p in PESOS], [0.3, 0.3, 0.3, 0.1])

    def test_ordem_e_rotulos(self):
        pagina = self.abrir_em(1000)
        cab = self.por_data(pagina, "f1_cabecalho_colunas")
        self.assertEqual(self.textos(pagina, cab), ["Nome da compra", "Categoria", "Valor", "Ações"])
        self.assertEqual([c.data for c in cab.content.controls],
                         ["f1_rotulo_nome", "f1_rotulo_categoria", "f1_rotulo_valor", "f1_rotulo_acoes"])
        for linha in self.linhas(pagina):
            self.assertEqual([c.data for c in linha.content.controls],
                             ["f1_coluna_nome", "f1_coluna_categoria", "f1_coluna_valor", "f1_coluna_acoes"])

    def test_conteudo_no_inicio_das_colunas_e_acoes_centralizadas(self):
        pagina = self.abrir_em(1000)
        for linha in self.todas(pagina):
            nome, categoria, valor, acoes = linha.content.controls
            for c in (nome, categoria, valor):
                self.assertEqual(c.alignment, ft.Alignment.CENTER_LEFT, linha.data)
            self.assertEqual(acoes.alignment, ft.Alignment.CENTER, linha.data)
        rotulo = self.por_data(pagina, "f1_rotulo_acoes").content
        self.assertEqual(rotulo.text_align, ft.TextAlign.CENTER)


class TestTipoForaDaLista(Teste30):
    def test_sem_tipo_na_tabela_e_no_layout_compacto(self):
        pagina = self.abrir(escuro=False)
        criar_lancamento_prototipo(self.sc, "Seguro", 60.0, "anual", "2026-09")
        for largura in (380, 800, 1000):
            with self.subTest(largura=largura):
                self.em_largura(pagina, largura)
                self.assertIsNone(self.por_data(pagina, "f1_coluna_tipo"))
                self.assertIsNone(self.por_data(pagina, "f1_tipo_da_linha"))
                textos = self.textos(pagina, self.por_data(pagina, "f1_compras_relacionadas"))
                self.assertFalse([t for t in textos if t.startswith(("Única", "Parcelada", "Recorrente"))])
                self.assertNotIn("Tipo de conta", textos)

    def test_tipo_continua_fora_da_tabela(self):
        pagina = self.abrir_em(1000)
        textos = self.textos(pagina)
        self.assertIn("2 compras futuras", textos)  # 06/11: cartão Compras futuras (TV + Streaming)
        for lid, inicio in ((self.tv, "Parcelada"), (self.streaming, "Recorrência mensal"), (self.mercado, "Única")):
            with self.subTest(compra=lid):
                self.fechar_dialogos(pagina)
                self.ir_para_inicio(pagina)
                self.abrir_detalhes(pagina)
                self.clicar(pagina, self.por_data(pagina, f"f1_editar_compra_{lid}"))
                self.assertTrue(self.campo(pagina, "Tipo da compra").value.startswith(inicio))
        self.assertEqual({l["tipo"] for l in supercontas.obter_fatura(self.sc, "2026-09")["lancamentos"]
                          if not l["nao_detalhado"]}, {"unica", "parcelada", "mensal"})


class TestAcoesNos10Porcento(Teste30):
    def test_dois_icones_cabem_a_partir_de_960(self):
        for janela in (960, 1000, 1300):
            with self.subTest(janela=janela):
                acoes = util_da_tabela(janela) * PESOS[3] / sum(PESOS)
                self.assertGreaterEqual(acoes, 2 * BOTAO_DE_ICONE)

    def test_lapis_e_lixeira_e_detalhar_centralizados(self):
        pagina = self.abrir_em(1000)
        acoes = self.celula(pagina, f"f1_compra_{self.mercado}", "f1_coluna_acoes").content
        self.assertTrue(acoes.tight)
        self.assertEqual([b.data for b in acoes.controls],
                         [f"f1_editar_compra_{self.mercado}", f"f1_excluir_compra_{self.mercado}"])
        detalhar = self.celula(pagina, "f1_linha_nao_detalhado", "f1_coluna_acoes").content
        self.assertTrue(detalhar.tight)
        self.assertEqual([b.data for b in detalhar.controls], ["f1_acoes_nao_detalhado"])  # sem o espaço do lápis

    def test_na_compacta_detalhar_continua_na_posicao_do_lapis(self):
        pagina = self.abrir_em(800)
        detalhar = self.celula(pagina, "f1_linha_nao_detalhado", "f1_coluna_acoes").content
        self.assertEqual(len(detalhar.controls), 2)
        self.assertEqual(detalhar.controls[1].width, BOTAO_DE_ICONE)

    def test_acoes_preservadas(self):
        pagina = self.abrir_em(1000)
        antes = self.foto()
        self.clicar(pagina, self.por_data(pagina, f"f1_excluir_compra_{self.mercado}"))
        self.assertTrue(self.dialogo(pagina).open)
        self.assertEqual(self.foto(), antes)
        self.fechar_dialogos(pagina)
        self.clicar(pagina, self.por_data(pagina, f"f1_editar_compra_{self.mercado}"))
        self.assertIsNotNone(self.por_data(pagina, "f1_editar_compra"))
        self.fechar_dialogos(pagina)
        self.ir_para_inicio(pagina)
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_acoes_nao_detalhado"))
        self.assertIsNotNone(self.por_data(pagina, "f1_aviso_detalhar"))


class TestAlinhamentoMonetario(Teste30):
    def test_simbolo_fixo_e_centavos_alinhados(self):
        pagina = self.abrir_em(1000)
        ids = self.popular_valores([0.01, *VALORES_DA_FAIXA, 12345.67, 123456.78])
        self.reabrir(pagina)
        faixa = [f"f1_compra_{i}" for i in ids[:6]]
        self.assertEqual(len({self.inicio_do_simbolo(pagina, d) for d in faixa}), 1)
        datas = [f"f1_compra_{i}" for i in ids] + ["f1_linha_nao_detalhado"]
        self.assertEqual({self.fim_dos_centavos(pagina, d) for d in datas}, {0})
        self.assertEqual(len({self.celula_valor(pagina, d).width for d in datas}), 1)
        maiores = [self.inicio_do_simbolo(pagina, f"f1_compra_{i}")[0] for i in ids[5:]]
        self.assertEqual(maiores, sorted(maiores))  # "R$" recua conforme o número cresce

    def test_bloco_de_valor_cabe_na_coluna_de_30(self):
        pagina = self.abrir_em(960)
        bloco = self.celula_valor(pagina, f"f1_compra_{self.mercado}").width
        self.assertLessEqual(bloco, util_da_tabela(960) * 0.3)
        self.assertEqual(self.celula_valor(pagina, f"f1_compra_{self.mercado}").alignment, ft.Alignment.CENTER_RIGHT)

    def test_rotulo_valor_sobre_o_simbolo(self):
        pagina = self.abrir_em(1000)
        rotulo = self.por_data(pagina, "f1_rotulo_valor").content
        bloco = self.celula_valor(pagina, f"f1_compra_{self.mercado}")
        distancia, _ = self.inicio_do_simbolo(pagina, f"f1_compra_{self.mercado}")
        self.assertEqual(rotulo.width, bloco.width)
        self.assertEqual(rotulo.padding.left, bloco.width - distancia)


class TestResponsividade(Teste30):
    def test_tabela_a_partir_de_960_compacta_abaixo(self):
        pagina = self.abrir(escuro=False)
        for largura, tabela in ((380, False), (720, False), (800, False), (959, False),
                                (960, True), (1000, True), (1300, True)):
            with self.subTest(largura=largura):
                self.em_largura(pagina, largura)
                self.assertEqual(self.por_data(pagina, "f1_cabecalho_colunas") is not None, tabela)

    def test_compacta_nome_e_valor_em_cima_categoria_e_acoes_embaixo(self):
        pagina = self.abrir(escuro=False)
        for largura in (380, 800):
            with self.subTest(largura=largura):
                self.em_largura(pagina, largura)
                for linha in self.linhas(pagina):
                    avatar, corpo = linha.content.controls
                    primeira, segunda = corpo.controls
                    self.assertEqual([c.data for c in primeira.controls], ["f1_coluna_nome", "f1_coluna_valor"])
                    self.assertEqual([c.data for c in segunda.controls[0].content.controls], ["f1_coluna_categoria"])
                    self.assertEqual(segunda.controls[-1].data, "f1_coluna_acoes")

    def test_redesenha_ao_cruzar_960(self):
        pagina = self.abrir_em(1000)
        self.assertIsNotNone(self.por_data(pagina, "f1_cabecalho_colunas"))
        pagina.width = 900
        pagina.on_resize(None)
        self.assertIsNone(self.por_data(pagina, "f1_cabecalho_colunas"))
        pagina.width = 1000
        pagina.on_resize(None)
        self.assertIsNotNone(self.por_data(pagina, "f1_cabecalho_colunas"))


class TestEspacoVertical(Teste30):
    def test_12_px_abaixo_dos_botoes(self):
        pagina = self.abrir(escuro=False)
        for largura in (380, 800, 1000):
            with self.subTest(largura=largura):
                self.em_largura(pagina, largura)
                area = self.por_data(pagina, "f1_area_cabecalho_compras")
                self.assertEqual((area.padding.top, area.padding.bottom), (0, 12))
                if largura >= 960:
                    self.assertEqual(self.por_data(pagina, "f1_cabecalho_colunas").padding.top, 6)

    def test_recolhida_continua_compacta(self):
        pagina = self.abrir_em(1000)
        self.clicar(pagina, self.por_data(pagina, "f1_recolher_compras"))
        self.assertEqual(self.por_data(pagina, "f1_area_cabecalho_compras").padding.bottom, 8)
        self.assertIsNone(self.por_data(pagina, "f1_cabecalho_colunas"))


class TestTextosLongos(Teste30):
    def test_limites_de_caracteres_inalterados(self):
        self.assertEqual((limites.LIMITE_NOME_CONTA, limites.LIMITE_NOME_CATEGORIA), (30, 30))

    def test_30_caracteres_quebram_sem_mudar_as_colunas(self):
        pagina = self.abrir(escuro=False)
        from apoio_banco import db
        categoria, nome = "Cuidados pessoais e bem-estar!", "Assinatura app de exercícios 2"
        self.assertEqual((len(categoria), len(nome)), (30, 30))
        cat = db.criar_categoria(self.usuario, categoria)
        lid = supercontas.adicionar_compra(self.sc, nome, 30.0, "unica", "2026-09", categoria_id=cat)
        for largura in (380, 800, 1000, 1300):
            with self.subTest(largura=largura):
                self.em_largura(pagina, largura)
                data = f"f1_compra_{lid}"
                self.assertEqual(self.texto_da_celula(pagina, data, "f1_coluna_nome")[-1], nome)
                self.assertEqual(self.texto_da_celula(pagina, data, "f1_coluna_categoria"), [categoria])
                chip = self.chip(pagina, data)
                self.assertFalse(chip.content.no_wrap)
                self.assertIsNone(chip.content.max_lines)
                if largura >= 960:
                    self.assertEqual([(c.expand, c.width) for c in self.celulas(pagina, data)],
                                     [(p, None) for p in PESOS])
                    # respiro de 12 px à direita do nome e do chip: quebram antes da borda
                    nome_area = self.celula(pagina, data, "f1_coluna_nome").content.controls[1]
                    self.assertEqual(nome_area.padding.right, 12)
                    self.assertEqual(self.celula(pagina, data, "f1_coluna_categoria").content.padding.right, 12)


class TestComprasNaoDetalhadas(Teste30):
    def test_mesma_estrutura_das_compras(self):
        pagina = self.abrir_em(1000)
        nao = self.celulas(pagina, "f1_linha_nao_detalhado")
        compra = self.celulas(pagina, f"f1_compra_{self.mercado}")
        self.assertEqual([(c.expand, c.width, c.alignment) for c in nao],
                         [(c.expand, c.width, c.alignment) for c in compra])
        self.assertEqual(self.texto_da_celula(pagina, "f1_linha_nao_detalhado", "f1_coluna_valor"), ["R$", "260,00"])
        self.assertEqual(self.por_data(pagina, "f1_linha_nao_detalhado").tooltip, "Toque para detalhar")


class TestAcessibilidade(Teste30):
    def test_nomes_acessiveis_preservados(self):
        pagina = self.abrir(escuro=False)
        for largura in (380, 1000):
            with self.subTest(largura=largura):
                self.em_largura(pagina, largura)
                self.assertEqual(self.por_data(pagina, f"f1_editar_compra_{self.mercado}").icon.semantics_label,
                                 "Editar compra Mercado")
                self.assertEqual(self.por_data(pagina, f"f1_excluir_compra_{self.mercado}").icon.semantics_label,
                                 "Excluir compra Mercado")
                self.assertEqual(self.por_data(pagina, "f1_acoes_nao_detalhado").icon.semantics_label,
                                 "Detalhar compras não detalhadas")
                numero = self.area(pagina, f"f1_compra_{self.mercado}", "f1_valor_numero").content
                self.assertEqual(numero.semantics_label, "R$ 400,00")


class TestTemas(Teste30):
    """Verificador da Sino 6.11 (contraste e legibilidade) em 960 e 1300 px (380/1000 já cobertas)."""

    def percorrer(self, pagina, paleta, largura):
        pagina.width = largura
        self.popular_valores([*VALORES_DA_FAIXA, 12345.67])
        self.abrir_detalhes(pagina)
        self.registrar(pagina, f"Compras relacionadas ({largura})", paleta)
        self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
        self.registrar(pagina, f"Compras relacionadas, outubro ({largura})", paleta)

    def test_claro_960(self):
        self.percorrer(self.abrir(), CLARO, 960)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=1)

    def test_escuro_960(self):
        self.percorrer(self.abrir(escuro=True), ESCURO, 960)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=1)

    def test_claro_1300(self):
        self.percorrer(self.abrir(), CLARO, 1300)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=1)

    def test_escuro_1300(self):
        self.percorrer(self.abrir(escuro=True), ESCURO, 1300)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=1)


class TestSemAlteracaoFinanceira(Teste30):
    def test_nada_gravado(self):
        pagina = self.abrir(escuro=False)
        antes = self.foto()
        fatura = supercontas.obter_fatura(self.sc, "2026-09")
        for largura in (380, 800, 960, 1000, 1300):
            pagina.width = largura
            self.abrir_detalhes(pagina)
            self.reabrir(pagina)
            self.ir_para_inicio(pagina)
        self.assertEqual(self.foto(), antes)
        self.assertEqual(supercontas.obter_fatura(self.sc, "2026-09"), fatura)
