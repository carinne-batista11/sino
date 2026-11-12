"""
F1 EXPERIMENTAL — refinamento final da seção "Compras relacionadas" (06/11/2026).

Só apresentação (nenhuma função de dados, regra financeira ou banco muda):
  * botões Adicionar compra / Detalhar compra centralizados na largura total
    do cartão (na linha do título quando ele cabe à esquerda; senão, na linha
    de baixo, centralizados);
  * contador "N compras detalhadas" (singular/plural; sem a linha Compras
    não detalhadas);
  * colunas Nome da compra | Categoria | Valor | Tipo de conta | Ações, com as
    mesmas posições e larguras no cabeçalho e em todas as linhas;
  * Valor em duas áreas: "R$" fixo até R$ 9.999,99 e número alinhado à
    direita (centavos alinhados); acima disso o "R$" recua só naquela linha,
    sem alargar a coluna (folga até 999.999,99); valores ainda maiores
    alargam a coluna da lista inteira, nunca cortam nem invadem a vizinha.
"""

from apoio_banco import db
from test_f1_compras_colunas import COLUNAS, TesteColunas
from test_legibilidade_temas import percorrer_com_fundo
from test_sessao_tema import CLARO, ESCURO, ft

import supercontas  # noqa: E402
from test_f1_supercontas import criar_lancamento_prototipo  # noqa: E402  (F1-07)

VALORES_DA_FAIXA = [9.90, 100.0, 250.0, 2100.0, 9999.99]


class TesteRefinamento(TesteColunas):
    def popular_valores(self, valores, competencia="2026-09", modo="adicionar"):
        """Compras únicas com os valores dados (Adicionar compra: o total da
        fatura sobe junto, as compras não detalhadas não mudam)."""
        ids = []
        for i, valor in enumerate(valores):
            ids.append(supercontas.adicionar_compra(self.sc, f"Compra {i + 1}", valor, "unica", competencia))
        return ids

    def celula_valor(self, pagina, data):
        """Bloco "R$ + número" (largura LARGURA_VALOR, alinhado à direita). Na tabela
        30/30/30/10 (06/11) ele fica dentro da coluna de 30%; na compacta, é a célula."""
        celula = self.celula(pagina, data, "f1_coluna_valor")
        return celula.content if celula.width is None else celula

    def area(self, pagina, data, nome):
        return self.por_data(pagina, nome, self.celula_valor(pagina, data))

    def inicio_do_simbolo(self, pagina, data):
        """Distância do início do "R$" à borda direita da coluna Valor: a
        coluna é alinhada à direita e as áreas têm largura fixa, então essa
        distância define a posição horizontal do símbolo."""
        celula = self.celula_valor(pagina, data)
        areas = celula.content.controls
        simbolo = areas[0].content
        return sum(a.width if not isinstance(a, ft.Semantics) else a.content.width for a in areas), simbolo.width

    def fim_dos_centavos(self, pagina, data):
        """Distância do fim do número à borda direita da coluna: só a área
        da marca (✓), que tem a mesma largura em todas as linhas."""
        celula = self.celula_valor(pagina, data)
        areas = celula.content.controls
        return sum(a.width for a in areas[2:])

    def linhas(self, pagina):
        tela = self.por_data(pagina, "f1_compras_relacionadas")
        return [c for c, _ in percorrer_com_fundo(tela, "#000000")
                if isinstance(c, ft.Container) and isinstance(c.data, str)
                and (c.data.startswith("f1_compra_") or c.data == "f1_linha_nao_detalhado")]


# 1 ---------------------------------------------------------------------------
class TestCentralizacaoDosBotoes(TesteRefinamento):
    def test_1000_botoes_entre_duas_areas_iguais(self):
        pagina = self.abrir_em(1000)
        cabecalho = self.por_data(pagina, "f1_cabecalho_compras")
        self.assertIsInstance(cabecalho, ft.Row)
        self.assertEqual(cabecalho.spacing, 0)  # nenhum espaço extra de um lado só
        titulo, botoes, simetrica = cabecalho.controls
        self.assertEqual((titulo.data, botoes.data, simetrica.data),
                         ("f1_area_titulo", "f1_botoes_compras", "f1_area_simetrica"))
        # Mesma proporção dos dois lados: o centro dos botões é o centro do cartão.
        self.assertEqual(titulo.expand, 1)
        self.assertEqual(simetrica.expand, 1)
        self.assertIsNone(simetrica.content)
        self.assertIsNone(getattr(simetrica, "padding", None))
        self.assertIsNone(getattr(titulo, "padding", None))
        # Botões com o tamanho natural, sem quebra nem expansão.
        self.assertFalse(botoes.wrap)
        self.assertTrue(botoes.tight)
        for b in botoes.controls:
            self.assertIsNone(b.width)
            self.assertFalse(getattr(b, "expand", None))

    def test_ordem_icones_e_estilo_preservados(self):
        pagina = self.abrir(escuro=False)
        for largura in (380, 800, 1000):
            with self.subTest(largura=largura):
                self.em_largura(pagina, largura)
                botoes = self.por_data(pagina, "f1_botoes_compras")
                self.assertEqual([b.content for b in botoes.controls], ["Adicionar compra", "Detalhar compra"])
                self.assertEqual([b.icon for b in botoes.controls], [ft.Icons.ADD, ft.Icons.PLAYLIST_ADD])
                for b in botoes.controls:
                    self.assertIsInstance(b, ft.OutlinedButton)

    def test_sem_espaco_ao_lado_do_titulo_os_botoes_descem_centralizados(self):
        pagina = self.abrir(escuro=False)
        # 06/11 (30/30/30/10): abaixo de 960 px a lista é compacta, com os botões de 190 px.
        for largura, botao in ((380, 190), (720, 190), (800, 190), (959, 190)):
            with self.subTest(largura=largura):
                self.em_largura(pagina, largura)
                cabecalho = self.por_data(pagina, "f1_cabecalho_compras")
                self.assertIsInstance(cabecalho, ft.Column)
                area = self.por_data(pagina, "f1_area_botoes")
                self.assertIs(cabecalho.controls[1], area)
                self.assertEqual(area.alignment, ft.Alignment.CENTER)
                self.assertEqual(area.content.alignment, ft.MainAxisAlignment.CENTER)
                self.assertTrue(area.content.wrap)  # 380 px: empilham sem cortar
                self.assertEqual({b.width for b in area.content.controls}, {botao})

    def test_a_partir_de_960_na_linha_do_titulo(self):
        pagina = self.abrir(escuro=False)
        for largura in (960, 1000, 1400):
            with self.subTest(largura=largura):
                self.em_largura(pagina, largura)
                self.assertIsInstance(self.por_data(pagina, "f1_cabecalho_compras"), ft.Row)


# 3 ---------------------------------------------------------------------------
class TestContador(TesteRefinamento):
    def quantidade(self, pagina):
        return self.por_data(pagina, "f1_quantidade_compras").value

    def test_plural_singular_e_zero(self):
        pagina = self.abrir_em(1000)
        self.assertEqual(self.quantidade(pagina), "3 compras detalhadas")   # setembro
        self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
        self.assertEqual(self.quantidade(pagina), "2 compras detalhadas")   # outubro: TV 2/3 + Streaming
        self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
        self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
        self.assertEqual(self.quantidade(pagina), "1 compra detalhada")     # dezembro: só Streaming

    def test_zero_compras(self):
        pagina = self.abrir(escuro=False)
        supercontas.criar_superconta(self.usuario, "Conta vazia", 90.0, "2026-09-22")
        pagina.width = 1000
        self.ir_para_inicio(pagina)
        self.abrir_linha(pagina, "Conta vazia")
        self.assertEqual(self.quantidade(pagina), "0 compras detalhadas")
        # A linha Compras não detalhadas existe, mas não entra na contagem.
        self.assertIsNotNone(self.por_data(pagina, "f1_linha_nao_detalhado"))

    def test_nao_conta_a_linha_compras_nao_detalhadas(self):
        pagina = self.abrir_em(1000)
        self.assertEqual(len(self.linhas(pagina)), 4)  # 3 compras + Compras não detalhadas
        self.assertEqual(self.quantidade(pagina), "3 compras detalhadas")

    def test_acompanha_inclusao_e_exclusao(self):
        pagina = self.abrir_em(1000)
        self.popular_valores([10.0])
        self.reabrir(pagina)
        self.assertEqual(self.quantidade(pagina), "4 compras detalhadas")


# 2, 4 --------------------------------------------------------------------------
class TestAlinhamentoDasColunas(TesteRefinamento):
    def test_ordem_e_mesmas_larguras_em_todas_as_linhas(self):
        pagina = self.abrir_em(1000)
        self.popular_valores(VALORES_DA_FAIXA)
        self.reabrir(pagina)
        rotulos = self.por_data(pagina, "f1_cabecalho_colunas").content.controls
        self.assertEqual(self.textos(pagina, self.por_data(pagina, "f1_cabecalho_colunas")),
                         ["Nome da compra", "Categoria", "Valor", "Ações"])
        geometria = [(r.expand, r.width) for r in rotulos]
        self.assertEqual(geometria, [(3, None), (3, None), (3, None), (1, None)])  # 06/11: 30/30/30/10
        linhas = self.linhas(pagina)
        self.assertEqual(len(linhas), 9)
        for linha in linhas:
            celulas = linha.content.controls
            self.assertEqual([c.data for c in celulas], COLUNAS, linha.data)
            self.assertEqual([(c.expand, c.width) for c in celulas], geometria, linha.data)
            self.assertEqual((linha.padding.left, linha.padding.right), (4, 4), linha.data)
        # Cabeçalho e linhas com o mesmo recuo horizontal e o mesmo espaço entre colunas.
        cab = self.por_data(pagina, "f1_cabecalho_colunas")
        self.assertEqual((cab.padding.left, cab.padding.right), (4, 4))
        self.assertEqual({l.content.spacing for l in linhas} | {cab.content.spacing}, {0})  # 06/11: 30/30/30/10 exatos

    def test_nome_icone_e_texto_na_mesma_posicao(self):
        pagina = self.abrir_em(1000)
        for linha in self.linhas(pagina):
            nome = linha.content.controls[0].content
            avatar, texto = nome.controls
            self.assertEqual((avatar.width, avatar.height), (36, 36), linha.data)
            self.assertEqual(nome.spacing, 12)
            self.assertTrue(texto.expand)

    def test_categoria_inicia_a_esquerda(self):
        pagina = self.abrir_em(1000)
        for linha in self.linhas(pagina):
            categoria = self.por_data(pagina, "f1_coluna_categoria", linha)
            self.assertEqual(categoria.alignment, ft.Alignment.CENTER_LEFT, linha.data)
            self.assertIsNone(getattr(categoria, "padding", None))
            # 06/11 (30/30/30/10): só um respiro à direita (o chip quebra antes da borda)
            self.assertEqual((categoria.content.padding.left, categoria.content.padding.right), (0, 12))
        self.assertIsNone(self.por_data(pagina, "f1_coluna_tipo"))

    def test_acoes_em_posicoes_fixas(self):
        # 06/11 (30/30/30/10): coluna de 10% (peso 1) com os ícones centralizados.
        pagina = self.abrir_em(1000)
        for linha in self.linhas(pagina):
            acoes = self.por_data(pagina, "f1_coluna_acoes", linha)
            self.assertEqual((acoes.expand, acoes.width), (1, None))
            self.assertEqual(acoes.alignment, ft.Alignment.CENTER)
            botoes = acoes.content.controls
            esperado = 1 if linha.data == "f1_linha_nao_detalhado" else 2  # detalhar / lápis + lixeira
            self.assertEqual(len(botoes), esperado, linha.data)
        detalhar = self.por_data(pagina, "f1_acoes_nao_detalhado")
        self.assertIs(self.por_data(pagina, "f1_acoes_nao_detalhado",
                                    self.por_data(pagina, "f1_linha_nao_detalhado")), detalhar)

    def test_sem_espacos_manuais(self):
        pagina = self.abrir_em(1000)
        self.popular_valores(VALORES_DA_FAIXA)
        self.reabrir(pagina)
        for texto in self.textos(pagina, self.por_data(pagina, "f1_compras_relacionadas")):
            self.assertEqual(texto, texto.strip(), repr(texto))
            self.assertNotIn("  ", texto)
            self.assertNotIn(" ", texto)


# 5, 6 ------------------------------------------------------------------------
class TestValorEmDuasAreas(TesteRefinamento):
    def test_estrutura_simbolo_e_numero(self):
        pagina = self.abrir_em(1000)
        celula = self.celula_valor(pagina, f"f1_compra_{self.mercado}")
        self.assertEqual(celula.alignment, ft.Alignment.CENTER_RIGHT)
        linha = celula.content
        self.assertTrue(linha.tight)
        self.assertEqual(linha.spacing, 0)
        self.assertEqual(linha.alignment, ft.MainAxisAlignment.END)
        simbolo, numero = linha.controls  # sem fatura quitada: sem área da marca
        self.assertEqual(simbolo.content.data, "f1_valor_simbolo")
        self.assertEqual(simbolo.content.content.value, "R$")
        self.assertEqual(simbolo.content.alignment, ft.Alignment.CENTER_LEFT)
        self.assertEqual(numero.data, "f1_valor_numero")
        self.assertEqual(numero.content.value, "400,00")  # só a parte numérica, formato brasileiro
        self.assertEqual(numero.alignment, ft.Alignment.CENTER_RIGHT)
        self.assertEqual(numero.content.text_align, ft.TextAlign.RIGHT)
        self.assertTrue(numero.content.no_wrap)

    def test_simbolo_fixo_de_0_a_9999_99(self):
        pagina = self.abrir_em(1000)
        ids = self.popular_valores([0.01, *VALORES_DA_FAIXA])
        self.reabrir(pagina)
        textos = [self.texto_da_celula(pagina, f"f1_compra_{i}", "f1_coluna_valor") for i in ids]
        self.assertEqual(textos, [["R$", "0,01"], ["R$", "9,90"], ["R$", "100,00"], ["R$", "250,00"],
                                  ["R$", "2.100,00"], ["R$", "9.999,99"]])
        datas = [f"f1_compra_{i}" for i in ids] + [f"f1_compra_{self.mercado}", "f1_linha_nao_detalhado"]
        posicoes = {self.inicio_do_simbolo(pagina, d) for d in datas}
        self.assertEqual(len(posicoes), 1, posicoes)  # mesma posição do "R$" em todas
        # o rótulo "Valor" fica sobre o "R$"
        coluna_valor = self.por_data(pagina, "f1_cabecalho_colunas").content.controls[2]
        rotulo = coluna_valor.content  # 06/11: bloco do rótulo dentro da coluna de 30%
        largura = self.celula_valor(pagina, datas[0]).width
        (distancia, _), = posicoes
        self.assertEqual(rotulo.width, largura)
        self.assertEqual(rotulo.padding.left, largura - distancia)
        self.assertEqual(coluna_valor.alignment, ft.Alignment.CENTER_LEFT)

    def test_centavos_terminam_na_mesma_posicao(self):
        pagina = self.abrir_em(1000)
        ids = self.popular_valores([*VALORES_DA_FAIXA, 12345.67])
        self.reabrir(pagina)
        datas = [f"f1_compra_{i}" for i in ids] + ["f1_linha_nao_detalhado"]
        self.assertEqual({self.fim_dos_centavos(pagina, d) for d in datas}, {0})
        self.assertEqual({self.celula_valor(pagina, d).width for d in datas}, {self.celula_valor(pagina, datas[0]).width})

    def test_centavos_alinhados_com_a_marca_de_quitada(self):
        pagina = self.abrir(escuro=False)
        supercontas.registrar_pagamento_da_fatura(self.sc, "2026-09", 80000, "2026-09-10")
        pagina.width = 1000
        self.abrir_detalhes(pagina)
        datas = [f"f1_compra_{self.mercado}", f"f1_compra_{self.tv}", "f1_linha_nao_detalhado"]
        self.assertEqual({self.fim_dos_centavos(pagina, d) for d in datas}, {24})  # a mesma área em todas
        self.assertEqual(len({self.inicio_do_simbolo(pagina, d) for d in datas}), 1)
        marca = self.area(pagina, f"f1_compra_{self.mercado}", "f1_valor_marca").content
        self.assertEqual(marca.semantics_label, "Quitada nesta fatura")
        self.assertIsNone(self.area(pagina, "f1_linha_nao_detalhado", "f1_valor_marca").content)

    def test_formato_brasileiro_preservado(self):
        pagina = self.abrir_em(1000)
        ids = self.popular_valores([1234567.89])
        self.reabrir(pagina)
        self.assertEqual(self.texto_da_celula(pagina, f"f1_compra_{ids[0]}", "f1_coluna_valor"),
                         ["R$", "1.234.567,89"])


# 7 ---------------------------------------------------------------------------
class TestValoresSuperiores(TesteRefinamento):
    def test_simbolo_recua_so_na_linha_e_a_coluna_nao_alarga(self):
        pagina = self.abrir_em(1000)
        largura_padrao = self.celula_valor(pagina, f"f1_compra_{self.mercado}").width
        ids = self.popular_valores([9999.99, 12345.67, 123456.78])
        self.reabrir(pagina)
        normal, maior, bem_maior = (f"f1_compra_{i}" for i in ids)
        self.assertEqual(self.celula_valor(pagina, maior).width, largura_padrao)  # não alarga
        self.assertEqual(self.celula_valor(pagina, bem_maior).width, largura_padrao)
        p_normal = self.inicio_do_simbolo(pagina, normal)[0]
        p_maior = self.inicio_do_simbolo(pagina, maior)[0]
        p_bem_maior = self.inicio_do_simbolo(pagina, bem_maior)[0]
        self.assertLess(p_normal, p_maior)          # "R$" mais à esquerda
        self.assertLess(p_maior, p_bem_maior)
        self.assertLessEqual(p_bem_maior, largura_padrao)  # dentro da própria coluna: não invade a vizinha
        self.assertEqual(self.inicio_do_simbolo(pagina, f"f1_compra_{self.mercado}")[0], p_normal)  # demais iguais

    def test_valor_excepcional_alarga_a_coluna_da_lista_toda(self):
        pagina = self.abrir_em(1000)
        largura_padrao = self.celula_valor(pagina, f"f1_compra_{self.mercado}").width
        ids = self.popular_valores([1234567.89])
        self.reabrir(pagina)
        rotulo = self.por_data(pagina, "f1_cabecalho_colunas").content.controls[2].content
        larguras = {self.celula_valor(pagina, l.data).width for l in self.linhas(pagina)} | {rotulo.width}
        self.assertEqual(len(larguras), 1)  # cabeçalho e linhas continuam alinhados
        (largura,) = larguras
        self.assertGreater(largura, largura_padrao)
        # nunca cortado: a área do número comporta a estimativa (por excesso) do texto
        area = self.area(pagina, f"f1_compra_{ids[0]}", "f1_valor_numero")
        self.assertGreaterEqual(area.width, 6 + 9.5 * 9 + 5 * 3)
        self.assertLessEqual(self.inicio_do_simbolo(pagina, f"f1_compra_{ids[0]}")[0], largura)

    def test_numero_nunca_quebra(self):
        pagina = self.abrir_em(1000)
        ids = self.popular_valores([99999999.99])
        self.reabrir(pagina)
        numero = self.area(pagina, f"f1_compra_{ids[0]}", "f1_valor_numero").content
        self.assertTrue(numero.no_wrap)
        self.assertIsNone(numero.max_lines)
        self.assertNotIn(numero.overflow, (ft.TextOverflow.ELLIPSIS, ft.TextOverflow.FADE))


# 8 ---------------------------------------------------------------------------
class TestTextosLongos(TesteRefinamento):
    def test_nome_e_categoria_longos_quebram_sem_deslocar_colunas(self):
        pagina = self.abrir(escuro=False)
        longa = db.criar_categoria(self.usuario, "Cuidados pessoais e bem-estar")
        nome = "Assinatura app de exercícios"
        lid = supercontas.adicionar_compra(self.sc, nome, 30.0, "unica", "2026-09", categoria_id=longa)
        for largura in (380, 1000):
            with self.subTest(largura=largura):
                self.em_largura(pagina, largura)
                data = f"f1_compra_{lid}"
                self.assertEqual(self.texto_da_celula(pagina, data, "f1_coluna_nome")[-1], nome)
                self.assertEqual(self.texto_da_celula(pagina, data, "f1_coluna_categoria"),
                                 ["Cuidados pessoais e bem-estar"])  # completo, sem reticências
                texto_nome = self.celula(pagina, data, "f1_coluna_nome")
                texto_nome = texto_nome.content.controls[1].content if largura == 1000 else texto_nome.content
                chip = self.chip(pagina, data)
                for texto in (texto_nome, chip.content):
                    self.assertFalse(texto.no_wrap)
                    self.assertIsNone(texto.max_lines)
                    self.assertNotIn(texto.overflow, (ft.TextOverflow.ELLIPSIS, ft.TextOverflow.FADE))  # sem reticências
                if largura == 1000:
                    curta = self.linha(pagina, f"f1_compra_{self.mercado}").content.controls
                    comprida = self.linha(pagina, data).content.controls
                    self.assertEqual([(c.expand, c.width) for c in curta], [(c.expand, c.width) for c in comprida])

    def test_proporcoes_das_colunas(self):
        pagina = self.abrir_em(1000)
        celulas = self.linha(pagina, f"f1_compra_{self.mercado}").content.controls
        self.assertEqual([c.expand for c in celulas], [3, 3, 3, 1])  # 06/11: 30/30/30/10 (antes 5:4:—:3:—)


# 9 ---------------------------------------------------------------------------
class TestLinhaComprasNaoDetalhadas(TesteRefinamento):
    def test_mesma_regra_do_valor(self):
        pagina = self.abrir_em(1000)
        self.popular_valores([2100.0])
        self.reabrir(pagina)
        nao = "f1_linha_nao_detalhado"
        self.assertEqual(self.texto_da_celula(pagina, nao, "f1_coluna_valor"), ["R$", "260,00"])
        self.assertEqual(self.inicio_do_simbolo(pagina, nao), self.inicio_do_simbolo(pagina, f"f1_compra_{self.mercado}"))
        self.assertEqual(self.fim_dos_centavos(pagina, nao), self.fim_dos_centavos(pagina, f"f1_compra_{self.mercado}"))
        self.assertEqual([c.data for c in self.linha(pagina, nao).content.controls], COLUNAS)
        self.assertIsNone(self.por_data(pagina, "f1_coluna_tipo"))  # 06/11: sem a coluna Tipo

    def test_saldo_grande_segue_a_regra(self):
        pagina = self.abrir(escuro=False)
        supercontas.editar_superconta(self.sc, "2026-09", "Cartão do Nubank", categoria_id=self.cat["Cartão de crédito"],
                                      descricao="Gastos do cartão.", total=20800.0)
        pagina.width = 1000
        self.abrir_detalhes(pagina)
        nao = "f1_linha_nao_detalhado"
        self.assertEqual(self.texto_da_celula(pagina, nao, "f1_coluna_valor"), ["R$", "20.260,00"])
        self.assertGreater(self.inicio_do_simbolo(pagina, nao)[0],
                           self.inicio_do_simbolo(pagina, f"f1_compra_{self.mercado}")[0])
        self.assertEqual(self.celula_valor(pagina, nao).width,
                         self.celula_valor(pagina, f"f1_compra_{self.mercado}").width)


# 10 --------------------------------------------------------------------------
class TestResponsividade(TesteRefinamento):
    def test_380_layout_compacto_com_as_duas_areas(self):
        pagina = self.abrir_em(380)
        self.popular_valores(VALORES_DA_FAIXA)
        self.reabrir(pagina)
        self.assertIsNone(self.por_data(pagina, "f1_cabecalho_colunas"))
        linhas = self.linhas(pagina)
        larguras = set()
        for linha in linhas:
            avatar, corpo = linha.content.controls
            primeira, segunda = corpo.controls
            self.assertEqual([c.data for c in primeira.controls], ["f1_coluna_nome", "f1_coluna_valor"])
            self.assertEqual([c.data for c in segunda.controls[0].content.controls],
                             ["f1_coluna_categoria"])  # 06/11: sem o tipo
            self.assertEqual(segunda.controls[-1].data, "f1_coluna_acoes")
            larguras.add(primeira.controls[1].width)
        self.assertEqual(len(larguras), 1)
        (largura,) = larguras
        self.assertLessEqual(largura, 100)  # compacta: sem a folga da janela larga
        self.assertEqual(len({self.inicio_do_simbolo(pagina, l.data) for l in linhas}), 1)
        self.assertEqual({self.fim_dos_centavos(pagina, l.data) for l in linhas}, {0})

    def test_380_valor_excepcional_cresce_so_na_propria_linha(self):
        pagina = self.abrir_em(380)
        padrao = self.celula_valor(pagina, f"f1_compra_{self.mercado}").width
        ids = self.popular_valores([9999.99, 1234567.89])
        self.reabrir(pagina)
        normal, excepcional = (f"f1_compra_{i}" for i in ids)
        self.assertEqual(self.celula_valor(pagina, normal).width, padrao)
        self.assertGreater(self.celula_valor(pagina, excepcional).width, padrao)
        # as outras linhas (inclusive Compras não detalhadas) não perdem espaço do nome
        self.assertEqual(self.celula_valor(pagina, "f1_linha_nao_detalhado").width, padrao)
        self.assertEqual(self.celula_valor(pagina, f"f1_compra_{self.mercado}").width, padrao)
        # centavos continuam terminando juntos (todas alinhadas à direita, mesma área final)
        self.assertEqual({self.fim_dos_centavos(pagina, l.data) for l in self.linhas(pagina)}, {0})
        for l in self.linhas(pagina):
            self.assertEqual(self.celula_valor(pagina, l.data).alignment, ft.Alignment.CENTER_RIGHT)

    def test_1000_cinco_colunas_e_largura_padrao_compacta(self):
        pagina = self.abrir_em(1000)
        self.assertIsNotNone(self.por_data(pagina, "f1_cabecalho_colunas"))
        largura = self.celula_valor(pagina, f"f1_compra_{self.mercado}").width
        self.assertLessEqual(largura, 130)  # sem espaço excessivo (antes: 130 px)

    def test_redesenha_ao_cruzar_960(self):
        pagina = self.abrir_em(1000)
        self.assertIsInstance(self.por_data(pagina, "f1_cabecalho_compras"), ft.Row)
        pagina.width = 900
        pagina.on_resize(None)
        self.assertIsInstance(self.por_data(pagina, "f1_cabecalho_compras"), ft.Column)
        pagina.width = 1000
        pagina.on_resize(None)
        self.assertIsInstance(self.por_data(pagina, "f1_cabecalho_compras"), ft.Row)


# 12 --------------------------------------------------------------------------
class TestAcessibilidade(TesteRefinamento):
    def test_valor_lido_inteiro_e_simbolo_nao_repetido(self):
        pagina = self.abrir(escuro=False)
        for largura in (380, 1000):
            with self.subTest(largura=largura):
                self.em_largura(pagina, largura)
                for linha in self.linhas(pagina):
                    simbolo = self.celula_valor(pagina, linha.data).content.controls[0]
                    self.assertIsInstance(simbolo, ft.Semantics)
                    self.assertTrue(simbolo.exclude_semantics)  # o leitor não lê "R$" duas vezes
                    numero = self.area(pagina, linha.data, "f1_valor_numero").content
                    self.assertEqual(numero.semantics_label, "R$ " + numero.value)

    def test_acoes_e_detalhar_com_nome(self):
        pagina = self.abrir_em(1000)
        self.assertEqual(self.por_data(pagina, f"f1_editar_compra_{self.tv}").icon.semantics_label, "Editar compra TV")
        self.assertEqual(self.por_data(pagina, f"f1_excluir_compra_{self.tv}").icon.semantics_label, "Excluir compra TV")
        self.assertEqual(self.por_data(pagina, "f1_acoes_nao_detalhado").icon.semantics_label,
                         "Detalhar compras não detalhadas")
        self.assertEqual(self.por_data(pagina, "f1_recolher_compras").icon.semantics_label, "Recolher compras")


# 11 --------------------------------------------------------------------------
class TestTemas(TesteRefinamento):
    """Verificador da Sino 6.11 (contraste e legibilidade) com a faixa de valores e valores superiores."""

    def percorrer(self, pagina, paleta, largura):
        pagina.width = largura
        self.popular_valores([*VALORES_DA_FAIXA, 12345.67])
        supercontas.adicionar_compra(self.sc, "Imóvel", 1234567.89, "unica", "2026-10")
        self.abrir_detalhes(pagina)
        self.registrar(pagina, f"Compras relacionadas, faixa até 9.999,99 ({largura})", paleta)
        self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
        self.registrar(pagina, f"Compras relacionadas, valor excepcional ({largura})", paleta)

    def test_claro_380(self):
        self.percorrer(self.abrir(), CLARO, 380)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=1)  # 2 vistas por largura e tema

    def test_claro_1000(self):
        self.percorrer(self.abrir(), CLARO, 1000)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=1)  # 2 vistas por largura e tema

    def test_escuro_380(self):
        self.percorrer(self.abrir(escuro=True), ESCURO, 380)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=1)  # 2 vistas por largura e tema

    def test_escuro_1000(self):
        self.percorrer(self.abrir(escuro=True), ESCURO, 1000)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=1)  # 2 vistas por largura e tema


# 13 --------------------------------------------------------------------------
class TestSemAlteracaoFinanceira(TesteRefinamento):
    def test_renderizar_em_todas_as_larguras_nao_grava(self):
        pagina = self.abrir(escuro=False)
        self.popular_valores([*VALORES_DA_FAIXA, 1234567.89])
        antes = self.foto()
        faturas = {c: supercontas.obter_fatura(self.sc, c) for c in ("2026-09", "2026-10")}
        for largura in (380, 800, 1000):
            pagina.width = largura
            self.abrir_detalhes(pagina)
            self.reabrir(pagina)
            self.ir_para_inicio(pagina)
        self.assertEqual(self.foto(), antes)
        self.assertEqual({c: supercontas.obter_fatura(self.sc, c) for c in faturas}, faturas)

    def test_valores_exibidos_sao_os_da_fatura(self):
        pagina = self.abrir_em(1000)
        self.popular_valores([*VALORES_DA_FAIXA, 12345.67])
        self.reabrir(pagina)
        f = supercontas.obter_fatura(self.sc, "2026-09")
        for l in f["lancamentos"]:
            data = "f1_linha_nao_detalhado" if l["nao_detalhado"] else f"f1_compra_{l['id']}"
            numero = self.area(pagina, data, "f1_valor_numero").content
            esperado = f"{l['valor']:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
            self.assertEqual(numero.value, esperado)
        resumo = self.textos(pagina, self.por_data(pagina, "f1_resumo_fatura"))
        self.assertIn(f"R$ {f['total']:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."), resumo)
