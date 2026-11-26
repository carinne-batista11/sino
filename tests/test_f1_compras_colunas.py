"""
F1 EXPERIMENTAL — ajuste visual da seção "Compras relacionadas" (05/11/2026).

Só apresentação:
  * título à esquerda e os botões Adicionar compra / Detalhar compra à direita,
    na mesma linha (em 380 px, descem para a linha de baixo, à direita); a
    frase explicativa saiu;
  * colunas Nome da compra | Categoria | Tipo de conta | Valor | Ações;
  * Tipo: Única, Parcelada · X/Y, Recorrente mensal, Recorrente anual; "—" na
    linha Compras não detalhadas; nunca "categoria da superconta";
  * em 380 px: nome e valor na primeira linha, categoria e tipo embaixo, com
    as ações à direita.
Nenhum valor, regra ou dado muda (conferido pela foto do banco).

Refinamento final (06/11/2026; testes novos em test_f1_compras_refinamento.py):
botões centralizados no cartão, contador "N compras detalhadas", colunas Nome |
Categoria | Valor | Tipo de conta | Ações e valor em duas áreas ("R$" e número).
Os testes daqui foram ajustados a essa apresentação.

Tabela 30/30/30/10 (06/11/2026, aprovada pela autora; testes novos em
test_f1_compras_30_30_30_10.py): Nome da compra | Categoria | Valor | Ações, sem
a coluna Tipo de conta (o tipo continua nos formulários e nos cartões de parcelas
e recorrências); tabela larga a partir de 960 px, compacta abaixo.
"""

from test_f1_interface import TesteF1Interface  # prepara o caminho dos módulos (apoio_banco)
from test_sessao_tema import CLARO, ESCURO, ft

import supercontas  # noqa: E402
from test_f1_supercontas import criar_lancamento_prototipo  # noqa: E402  (F1-07)

COLUNAS = ["f1_coluna_nome", "f1_coluna_categoria", "f1_coluna_valor", "f1_coluna_acoes"]


class TesteColunas(TesteF1Interface):
    def abrir_em(self, largura, escuro=False):
        pagina = self.abrir(escuro=escuro)
        pagina.width = largura
        self.abrir_detalhes(pagina)
        return pagina

    def em_largura(self, pagina, largura):
        """Mesma página (sem popular de novo), reaberta noutra largura."""
        self.fechar_dialogos(pagina)
        self.ir_para_inicio(pagina)
        pagina.width = largura
        self.abrir_detalhes(pagina)

    def reabrir(self, pagina):
        self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
        self.clicar(pagina, self.por_data(pagina, "f1_fatura_anterior"))

    def linha(self, pagina, data):
        return self.por_data(pagina, data)

    def celula(self, pagina, linha, coluna):
        return self.por_data(pagina, coluna, self.linha(pagina, linha))

    def texto_da_celula(self, pagina, linha, coluna):
        return self.textos(pagina, self.celula(pagina, linha, coluna))

    def chip(self, pagina, linha):
        """Chip da categoria: na tabela larga, dentro do respiro da coluna (06/11)."""
        conteudo = self.celula(pagina, linha, "f1_coluna_categoria").content
        return conteudo if conteudo.bgcolor is not None else conteudo.content  # o chip é o que tem fundo

    def linhas_da_lista(self, pagina):
        return [f"f1_compra_{self.mercado}", f"f1_compra_{self.tv}", f"f1_compra_{self.streaming}",
                "f1_linha_nao_detalhado"]

    def foto(self):
        return (self.consultar("SELECT * FROM contas ORDER BY id"),
                self.consultar("SELECT * FROM f1_faturas ORDER BY conta_id"),
                self.consultar("SELECT * FROM f1_lancamentos ORDER BY conta_id"),
                self.consultar("SELECT * FROM f1_lancamentos_series ORDER BY serie_id"),
                self.consultar("SELECT * FROM pp_pagamentos ORDER BY id"),
                self.consultar("SELECT * FROM f1_pagamentos_descricao ORDER BY pagamento_id"),
                self.consultar("PRAGMA user_version"))


class TestCabecalhoEBotoes(TesteColunas):
    def test_titulo_a_esquerda_e_botoes_na_mesma_linha(self):
        pagina = self.abrir_em(1000)
        cabecalho = self.por_data(pagina, "f1_cabecalho_compras")
        self.assertIsInstance(cabecalho, ft.Row)
        titulo, botoes, simetrica = cabecalho.controls  # 06/11: botões entre duas áreas iguais
        self.assertTrue(titulo.expand)  # o título ocupa o espaço da esquerda
        self.assertIn("Compras relacionadas", self.textos(pagina, titulo))
        self.assertIs(botoes, self.por_data(pagina, "f1_botoes_compras"))
        self.assertEqual(simetrica.expand, titulo.expand)
        self.assertEqual([b.content for b in botoes.controls], ["Adicionar compra", "Detalhar compra"])
        self.assertEqual({b.width for b in botoes.controls}, {None})  # tamanho natural na janela larga

    def test_em_380_os_botoes_descem_centralizados(self):
        pagina = self.abrir_em(380)
        cabecalho = self.por_data(pagina, "f1_cabecalho_compras")
        self.assertIsInstance(cabecalho, ft.Column)
        titulo, area = cabecalho.controls
        self.assertIn("Compras relacionadas", self.textos(pagina, titulo))
        botoes = area.content  # 06/11: centralizados (antes, à direita)
        self.assertEqual(area.alignment, ft.Alignment.CENTER)
        self.assertTrue(botoes.wrap)  # quebram sem cortar, se não couberem lado a lado
        self.assertEqual(botoes.alignment, ft.MainAxisAlignment.CENTER)
        self.assertEqual([b.content for b in botoes.controls], ["Adicionar compra", "Detalhar compra"])
        for b in botoes.controls:
            self.assertFalse(getattr(b, "expand", None))
        # mesma largura: empilhados, ficam alinhados
        self.assertEqual({b.width for b in botoes.controls}, {190})

    def test_frase_explicativa_removida_e_dicas_mantidas(self):
        pagina = self.abrir(escuro=False)
        for largura in (380, 1000):
            with self.subTest(largura=largura):
                self.em_largura(pagina, largura)
                self.assertIsNone(self.por_data(pagina, "f1_diferenca_dos_botoes"))
                self.assertFalse([t for t in self.textos(pagina) if t.startswith("Adicionar: despesa nova")])
                adicionar = self.por_data(pagina, "f1_adicionar_compra")
                detalhar = self.por_data(pagina, "f1_detalhar_compra")
                self.assertEqual((adicionar.icon, detalhar.icon), (ft.Icons.ADD, ft.Icons.PLAYLIST_ADD))
                self.assertEqual(adicionar.tooltip, "Despesa nova: o valor é somado ao total da fatura.")
                self.assertEqual(detalhar.tooltip, "Compra que já está no total: usa as compras não detalhadas.")

    def test_quantidade_de_compras_continua_junto_do_titulo(self):
        pagina = self.abrir_em(1000)
        titulo = self.por_data(pagina, "f1_cabecalho_compras").controls[0]
        self.assertIn("3 compras detalhadas", self.textos(pagina, titulo))

    def test_botoes_mantem_o_comportamento(self):
        pagina = self.abrir_em(1000)
        self.clicar(pagina, self.por_data(pagina, "f1_adicionar_compra"))
        self.assertIsNone(self.por_data(pagina, "f1_aviso_detalhar"))
        self.assertIsNotNone(self.por_data(pagina, "f1_salvar_compra"))
        self.clicar(pagina, self.botao(pagina, "Cancelar"))
        self.clicar(pagina, self.por_data(pagina, "f1_detalhar_compra"))
        self.assertIsNotNone(self.por_data(pagina, "f1_aviso_detalhar"))

    def test_recolher_continua_escondendo_a_lista(self):
        pagina = self.abrir_em(1000)
        self.clicar(pagina, self.por_data(pagina, "f1_recolher_compras"))
        self.assertIsNone(self.por_data(pagina, "f1_cabecalho_colunas"))
        self.assertIsNone(self.por_data(pagina, "f1_linha_nao_detalhado"))
        self.assertIsNotNone(self.por_data(pagina, "f1_botoes_compras"))


class TestColunasLargas(TesteColunas):
    def test_cabecalho_das_colunas_na_ordem(self):
        pagina = self.abrir_em(1000)
        cabecalho = self.por_data(pagina, "f1_cabecalho_colunas")
        self.assertEqual(self.textos(pagina, cabecalho),
                         ["Nome da compra", "Categoria", "Valor", "Ações"])

    def test_cada_linha_tem_as_cinco_colunas_na_ordem_e_alinhadas(self):
        pagina = self.abrir_em(1000)
        rotulos = self.por_data(pagina, "f1_cabecalho_colunas").content.controls
        for data in self.linhas_da_lista(pagina):
            celulas = self.linha(pagina, data).content.controls
            self.assertEqual([c.data for c in celulas], COLUNAS, data)
            # mesmas larguras/proporções do cabeçalho: colunas alinhadas
            self.assertEqual([(c.expand, c.width) for c in celulas], [(r.expand, r.width) for r in rotulos], data)

    def test_conteudo_das_linhas(self):
        pagina = self.abrir_em(1000)
        esperado = {
            f"f1_compra_{self.mercado}": (["🏠", "Mercado"], ["Moradia"], ["R$", "400,00"]),
            f"f1_compra_{self.tv}": (["🎡", "TV"], ["Lazer"], ["R$", "100,00"]),
            f"f1_compra_{self.streaming}": (["📺", "Assinaturas"], ["Assinaturas"], ["R$", "40,00"]),
            "f1_linha_nao_detalhado": (["Compras não detalhadas"], ["Cartão de crédito"], ["R$", "260,00"]),
        }
        for data, (nome, categoria, valor) in esperado.items():
            for coluna, textos in zip(COLUNAS, (nome, categoria, valor)):
                self.assertEqual(self.texto_da_celula(pagina, data, coluna), textos, (data, coluna))

    def test_valor_alinhado_a_direita(self):
        pagina = self.abrir(escuro=False)
        for largura in (380, 1000):
            with self.subTest(largura=largura):
                self.em_largura(pagina, largura)
                for data in self.linhas_da_lista(pagina):
                    celula = self.celula(pagina, data, "f1_coluna_valor")
                    bloco = celula.content if celula.width is None else celula  # 06/11: bloco dentro da coluna de 30%
                    linha_valor = bloco.content
                    self.assertEqual(linha_valor.alignment, ft.MainAxisAlignment.END)
                    area = self.por_data(pagina, "f1_valor_numero", celula)  # 06/11: área do número
                    self.assertEqual(area.alignment, ft.Alignment.CENTER_RIGHT)
                    texto = area.content
                    self.assertEqual(texto.text_align, ft.TextAlign.RIGHT)
                    self.assertTrue(texto.no_wrap)  # o valor nunca quebra nem é cortado no meio
                    if largura == 1000:
                        # 06/11 (30/30/30/10): o bloco "R$ + número" fica no início da coluna;
                        # dentro dele, alinhado à direita (centavos juntos).
                        self.assertEqual(celula.alignment, ft.Alignment.CENTER_LEFT)
                        self.assertEqual(celula.content.alignment, ft.Alignment.CENTER_RIGHT)

    def test_quitada_continua_marcada_junto_do_valor(self):
        pagina = self.abrir(escuro=False)
        supercontas.registrar_pagamento_da_fatura(self.sc, "2026-09", 80000, "2026-09-10")
        pagina.width = 1000
        self.abrir_detalhes(pagina)
        celula = self.celula(pagina, f"f1_compra_{self.mercado}", "f1_coluna_valor")
        self.assertEqual(self.por_data(pagina, "f1_valor_marca", celula).content.semantics_label,
                         "Quitada nesta fatura")


class TestTipoForaDaLista(TesteColunas):
    """06/11 (30/30/30/10): o tipo de conta saiu só desta lista."""

    TIPOS = ("Única", "Parcelada", "Recorrente", "—")

    def test_lista_sem_tipo_nas_duas_larguras(self):
        pagina = self.abrir(escuro=False)
        criar_lancamento_prototipo(self.sc, "Seguro", 60.0, "anual", "2026-09")
        for largura in (380, 1000):
            with self.subTest(largura=largura):
                self.em_largura(pagina, largura)
                self.assertIsNone(self.por_data(pagina, "f1_coluna_tipo"))
                textos = self.textos(pagina, self.por_data(pagina, "f1_compras_relacionadas"))
                self.assertFalse([t for t in textos if t.startswith(self.TIPOS)], textos)
                self.assertNotIn("Tipo de conta", textos)
                self.assertNotIn("categoria da superconta", " ".join(textos))

    def test_tipo_continua_no_formulario_e_nos_cartoes(self):
        pagina = self.abrir_em(1000)
        textos = self.textos(pagina)
        self.assertIn("2 compras futuras", textos)  # 06/11: cartão Compras futuras (TV + Streaming)
        self.clicar(pagina, self.por_data(pagina, f"f1_editar_compra_{self.tv}"))
        self.assertTrue(self.campo(pagina, "Tipo da compra").value.startswith("Parcelada"))


class TestCategoria(TesteColunas):
    def categoria(self, pagina, data):
        return self.texto_da_celula(pagina, data, "f1_coluna_categoria")

    def test_propria_e_herdada(self):
        pagina = self.abrir_em(1000)
        feira = criar_lancamento_prototipo(self.sc, "Feira", 50.0, "unica", "2026-09")
        self.reabrir(pagina)
        self.assertEqual(self.categoria(pagina, f"f1_compra_{self.mercado}"), ["Moradia"])
        self.assertEqual(self.categoria(pagina, f"f1_compra_{feira}"), ["Cartão de crédito"])
        self.assertEqual(self.categoria(pagina, "f1_linha_nao_detalhado"), ["Cartão de crédito"])
        self.assertEqual(self.chip(pagina, f"f1_compra_{feira}").tooltip, "Categoria herdada da superconta")
        self.assertIsNone(self.chip(pagina, f"f1_compra_{self.mercado}").tooltip)

    def test_heranca_dinamica(self):
        pagina = self.abrir_em(1000)
        feira = criar_lancamento_prototipo(self.sc, "Feira", 50.0, "unica", "2026-09")
        # E2 (D03): a categoria da superconta não se edita mais; gravada direto, só para provar que a
        # herança é lida na hora.
        self.executar("UPDATE f1_supercontas SET categoria_id = ? WHERE id = ?", (self.cat["Lazer"], self.sc))
        self.reabrir(pagina)
        self.assertEqual(self.categoria(pagina, f"f1_compra_{feira}"), ["Lazer"])
        self.assertEqual(self.categoria(pagina, "f1_linha_nao_detalhado"), ["Lazer"])
        self.assertEqual(self.categoria(pagina, f"f1_compra_{self.mercado}"), ["Moradia"])  # própria não muda


class TestComprasNaoDetalhadas(TesteColunas):
    def test_linha_segue_as_colunas(self):
        pagina = self.abrir_em(1000)
        self.assertEqual(self.texto_da_celula(pagina, "f1_linha_nao_detalhado", "f1_coluna_nome"),
                         ["Compras não detalhadas"])
        self.assertEqual([c.data for c in self.linha(pagina, "f1_linha_nao_detalhado").content.controls], COLUNAS)
        acao = self.por_data(pagina, "f1_acoes_nao_detalhado")
        self.assertEqual(acao.icon.semantics_label, "Detalhar compras não detalhadas")
        self.assertIs(self.por_data(pagina, "f1_acoes_nao_detalhado",
                                    self.celula(pagina, "f1_linha_nao_detalhado", "f1_coluna_acoes")), acao)
        self.assertEqual(self.por_data(pagina, "f1_linha_nao_detalhado").tooltip, "Toque para detalhar")

    def test_linha_e_icone_abrem_detalhar_compra(self):
        pagina = self.abrir(escuro=False)
        for origem in ("f1_linha_nao_detalhado", "f1_acoes_nao_detalhado"):
            with self.subTest(origem=origem):
                self.em_largura(pagina, 1000)
                self.clicar(pagina, self.por_data(pagina, origem))
                self.assertIsNotNone(self.por_data(pagina, "f1_aviso_detalhar"))

    def test_saldo_zero_continua_orientando(self):
        pagina = self.abrir_em(1000)
        supercontas.detalhar_compra(self.sc, "Resto", 260.0, "unica", "2026-09")
        self.reabrir(pagina)
        self.assertEqual(self.texto_da_celula(pagina, "f1_linha_nao_detalhado", "f1_coluna_valor"), ["R$", "0,00"])
        self.clicar(pagina, self.por_data(pagina, "f1_linha_nao_detalhado"))
        self.assertEqual(self.dialogo(pagina).data, "f1_dialogo_sem_nao_detalhado")


class TestAcoes(TesteColunas):
    def test_icones_com_nome_acessivel_e_acoes_preservadas(self):
        pagina = self.abrir(escuro=False)
        for largura in (380, 1000):
            with self.subTest(largura=largura):
                self.em_largura(pagina, largura)
                acoes = self.celula(pagina, f"f1_compra_{self.mercado}", "f1_coluna_acoes")
                editar = self.por_data(pagina, f"f1_editar_compra_{self.mercado}", acoes)
                excluir = self.por_data(pagina, f"f1_excluir_compra_{self.mercado}", acoes)
                self.assertEqual(editar.icon.semantics_label, "Editar compra Mercado")
                self.assertEqual(excluir.icon.semantics_label, "Excluir compra Mercado")
                self.assertEqual((editar.tooltip, excluir.tooltip), ("Editar compra", "Excluir compra"))
                antes = self.foto()
                self.clicar(pagina, excluir)
                self.assertTrue(self.dialogo(pagina).open)  # confirmação antes de excluir
                self.assertEqual(self.foto(), antes)
                self.fechar_dialogos(pagina)
                self.clicar(pagina, editar)
                self.assertIsNotNone(self.por_data(pagina, "f1_editar_compra"))

    def test_clicar_na_linha_continua_abrindo_editar(self):
        pagina = self.abrir_em(1000)
        self.clicar(pagina, self.linha(pagina, f"f1_compra_{self.tv}"))
        self.assertIsNotNone(self.por_data(pagina, "f1_editar_compra"))


class TestJanelaEstreita(TesteColunas):
    def test_nome_e_valor_em_destaque_categoria_embaixo(self):
        pagina = self.abrir_em(380)
        self.assertIsNone(self.por_data(pagina, "f1_cabecalho_colunas"))
        for data in self.linhas_da_lista(pagina):
            avatar, corpo = self.linha(pagina, data).content.controls
            primeira, segunda = corpo.controls
            self.assertEqual([c.data for c in primeira.controls], ["f1_coluna_nome", "f1_coluna_valor"], data)
            self.assertTrue(primeira.controls[0].expand)  # o nome usa o espaço e quebra, sem cortar
            secundarias = segunda.controls[0].content
            self.assertTrue(secundarias.wrap)
            self.assertEqual([c.data for c in secundarias.controls], ["f1_coluna_categoria"], data)  # 06/11: sem o tipo
            self.assertEqual(segunda.controls[-1].data, "f1_coluna_acoes")
        nome = self.celula(pagina, f"f1_compra_{self.mercado}", "f1_coluna_nome").content
        self.assertFalse(nome.no_wrap)
        self.assertIsNone(nome.max_lines)
        self.assertIsNone(self.por_data(pagina, "f1_coluna_tipo"))

    def test_nome_longo_nao_e_cortado(self):
        pagina = self.abrir_em(380)
        longa = criar_lancamento_prototipo(self.sc, "Assinatura app de exercícios", 30.0,
                                             "unica", "2026-09")
        self.reabrir(pagina)
        self.assertEqual(self.texto_da_celula(pagina, f"f1_compra_{longa}", "f1_coluna_nome"),
                         ["Assinatura app de exercícios"])


class TestSemMudancaFinanceira(TesteColunas):
    def test_renderizar_e_navegar_nao_grava_nada(self):
        pagina = self.abrir(escuro=False)
        antes = self.foto()
        fatura = supercontas.obter_fatura(self.sc, "2026-09")
        for largura in (380, 1000):
            pagina.width = largura
            self.abrir_detalhes(pagina)
            self.reabrir(pagina)
            self.clicar(pagina, self.por_data(pagina, "f1_recolher_compras"))
            self.clicar(pagina, self.por_data(pagina, "f1_recolher_compras"))
            self.ir_para_inicio(pagina)
        self.assertEqual(self.foto(), antes)
        self.assertEqual(supercontas.obter_fatura(self.sc, "2026-09"), fatura)

    def test_valores_da_lista_sao_os_da_fatura(self):
        pagina = self.abrir_em(1000)
        f = supercontas.obter_fatura(self.sc, "2026-09")
        for l in f["lancamentos"]:
            data = "f1_linha_nao_detalhado" if l["nao_detalhado"] else f"f1_compra_{l['id']}"
            if self.linha(pagina, data) is not None:
                self.assertEqual(self.texto_da_celula(pagina, data, "f1_coluna_valor"),
                                 ["R$", f"{l['valor']:.2f}".replace(".", ",")])
        resumo = self.textos(pagina, self.por_data(pagina, "f1_resumo_fatura"))
        self.assertEqual([t for t in resumo if t.startswith("R$")], ["R$ 540,00", "R$ 260,00", "R$ 800,00"])


class TestLegibilidadeDasColunas(TesteColunas):
    """Verificador da Sino 6.11 (contraste e legibilidade), 380 e 1000 px, nos dois temas."""

    def percorrer(self, pagina, paleta, largura):
        pagina.width = largura
        criar_lancamento_prototipo(self.sc, "Seguro", 60.0, "anual", "2026-09")
        self.abrir_detalhes(pagina)
        self.registrar(pagina, f"Compras relacionadas ({largura})", paleta)
        self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
        self.registrar(pagina, f"Compras relacionadas, outubro ({largura})", paleta)
        resto = supercontas.obter_fatura(self.sc, "2026-09")["nao_detalhado"]
        supercontas.detalhar_compra(self.sc, "Resto", resto, "unica", "2026-09")
        self.clicar(pagina, self.por_data(pagina, "f1_fatura_anterior"))
        self.registrar(pagina, f"Compras relacionadas, saldo zero ({largura})", paleta)

    def test_claro_380(self):
        self.percorrer(self.abrir(), CLARO, 380)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=2)  # 3 vistas por largura e tema

    def test_claro_1000(self):
        self.percorrer(self.abrir(), CLARO, 1000)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=2)  # 3 vistas por largura e tema

    def test_escuro_380(self):
        self.percorrer(self.abrir(escuro=True), ESCURO, 380)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=2)  # 3 vistas por largura e tema

    def test_escuro_1000(self):
        self.percorrer(self.abrir(escuro=True), ESCURO, 1000)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=2)  # 3 vistas por largura e tema

