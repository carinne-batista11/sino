"""
test_f1_avista_av_ajustes.py — F1 À Vista, ajustes da conferência manual (27/11/2026), no app real sobre
página simulada e na camada de dados (banco temporário; hoje = 15/09/2026):

  * AV01 (final): Nova superconta à vista em grade 2 x 2 -- Nome | Categoria, Mês inicial | Ano inicial --,
    células iguais e um campo por linha abaixo de 768 px, também ao redimensionar;
  * AV02: "Cartão de crédito" e "Compras à vista" permanentes para todos os usuários (novos e existentes),
    reaproveitamento, ids/cores/vínculos preservados, sem exclusão com as supercontas, proteções, limite de 30
    personalizáveis + 2 padrão com cores distintas, rotina idempotente; ordem fixa na tela Categorias;
  * AV03: Categoria automática visível (nome, ícone, cadeado, somente leitura) na criação das duas modalidades,
    atualizada ao alternar, sem seletor;
  * AV04: toque na linha da compra à vista abre a edição (com a descrição); lápis e lixeira preservados;
  * AV05: edição da Superconta À Vista no padrão da edição em crédito (campos na largura toda, categoria fixa,
    acesso às compras, resumo verde-claro, Salvar só com alteração válida) e sem campos de crédito;
  * E3-3 revista: Editar no mês vazio da superconta em crédito (só nome e descrição, sem criar fatura);
  * 6.2: competência vazia em crédito depois de parcelas e recorrências programadas.
"""

import hashlib
import unittest

import flet as ft

from apoio_banco import TesteComBancoTemporario, db
from test_f1_avista_e3_permanencia import TesteTelasE3
from test_f1_avista_e5_telas import COMPRAS, BaseAvistaPronta, BaseE5
from test_f1_interface import Evento

import cores as modulo_cores  # noqa: F401
import pagamentos  # noqa: F401
import supercontas

CARTAO, AVISTA = "Cartão de crédito", "Compras à vista"


def textos_de(controle):
    return [c.value for c in percorrer(controle) if isinstance(c, ft.Text) and c.value]


def percorrer(c):
    yield c
    for nome in ("controls", "content", "actions", "title", "prefix_icon", "suffix_icon", "leading", "trailing",
                 "icon"):
        filho = getattr(c, nome, None)
        if isinstance(filho, list):
            for f in filho:
                if isinstance(f, ft.Control):
                    yield from percorrer(f)
        elif isinstance(filho, ft.Control):
            yield from percorrer(filho)


def tem_cadeado(controle):
    return any(isinstance(c, ft.Icon) and c.icon == ft.Icons.LOCK_OUTLINE for c in percorrer(controle))


# ============================================================================ AV01 / AV03 -- criação
class TestCriacaoAV01AV03(BaseE5):
    def abrir_nova_superconta(self, largura=1000):
        pagina = self.abrir()
        pagina.width = largura
        self.nova_conta(pagina)
        self.clicar(pagina, self.por_data(pagina, "modo_superconta"))
        return pagina

    def celula_de(self, pagina, controle):
        grade = self.por_data(pagina, "grade_nova_conta")
        return next(c for c in grade.controls if any(x is controle for x in percorrer(c)))

    # AV01 final (27/11/2026): a grade 2 x 2 (Nome | Categoria / Mês inicial | Ano inicial) substitui, por
    # decisão da autora, a linha Nome | Mês | Ano conferida antes; os testes abaixo verificam a nova grade.
    def test_av01_grade_simetrica_dois_por_dois(self):
        pagina = self.abrir_nova_superconta()
        nome, categoria, mes, ano, descricao = (self.campo(pagina, r) for r in (
            "Nome da superconta", "Categoria", "Mês inicial", "Ano inicial", "Descrição (opcional)"))
        self.assertNotIn("Competência inicial", self.textos(pagina))
        grade = self.por_data(pagina, "grade_nova_conta")
        celulas = [self.celula_de(pagina, c) for c in (nome, categoria, mes, ano, descricao)]
        indices = [grade.controls.index(c) for c in celulas]
        self.assertEqual(indices, list(range(indices[0], indices[0] + 5)))  # nessa ordem, vizinhos
        # As quatro células com a mesma coluna (metade a partir de 768 px, linha toda abaixo); Descrição na
        # linha toda.
        self.assertEqual([c.col for c in celulas[:4]], [{"xs": 12, "md": 6}] * 4)
        self.assertEqual(celulas[4].col, 12)
        self.assertEqual((grade.spacing, grade.run_spacing, grade.vertical_alignment),
                         (12, 12, ft.CrossAxisAlignment.START))
        # Mesmo padrão de campo (borda, raio, texto, sem altura própria): a mesma altura na tela; todos com
        # ícone à esquerda (o texto começa na mesma coluna).
        for campo in (categoria, mes, ano):
            self.assertEqual((campo.text_size, campo.border_radius, campo.border_width),
                             (nome.text_size, nome.border_radius, nome.border_width))
        for campo in (nome, categoria, mes, ano):
            self.assertIsNone(getattr(campo, "height", None))
        self.assertIsNotNone(nome.prefix_icon)
        self.assertIsNotNone(categoria.prefix_icon)
        self.assertIsNotNone(mes.leading_icon)
        self.assertIsNotNone(ano.leading_icon)
        self.assertTrue(mes.expand and ano.expand)  # ocupam a célula inteira
        self.assertEqual(mes.tooltip, "Competência inicial da superconta")
        # Categoria preservada: somente leitura, com cadeado.
        self.assertTrue(categoria.read_only)
        self.assertTrue(tem_cadeado(categoria.suffix_icon))
        # Demais elementos preservados: faixa antes, botões.
        self.assertEqual(indices[0], 1)
        self.assertIn("Superconta à vista", self.textos(pagina))
        for dado in ("salvar_e_adicionar_compra", "salvar_superconta"):
            self.assertIsNotNone(self.por_data(pagina, dado), dado)
        self.assertTrue(any(isinstance(c, ft.Button) and c.content == "Cancelar" for c in self.todos(pagina)))

    def test_av01_responsivo(self):
        for largura in (1000, 600, 380, 320):
            pagina = self.abrir_nova_superconta(largura=largura)
            colunas = [self.celula_de(pagina, self.campo(pagina, r)).col for r in (
                "Nome da superconta", "Categoria", "Mês inicial", "Ano inicial")]
            self.assertEqual(colunas, [{"xs": 12, "md": 6}] * 4, largura)
            pagina.width = 320 if largura != 320 else 1000  # ao redimensionar, a grade se mantém
            pagina.on_resize(Evento(pagina, None))
            colunas = [self.celula_de(pagina, self.campo(pagina, r)).col for r in (
                "Nome da superconta", "Categoria", "Mês inicial", "Ano inicial")]
            self.assertEqual(colunas, [{"xs": 12, "md": 6}] * 4, largura)

    def test_av03_categoria_visivel_fixa_e_alternada(self):
        pagina = self.abrir_nova_superconta()
        self.assertFalse(any(isinstance(c, ft.Dropdown) and c.label == "Categoria" for c in self.todos(pagina)))
        campo = self.campo(pagina, "Categoria")
        self.assertEqual((campo.value, campo.read_only, campo.can_request_focus), (AVISTA, True, False))
        self.assertTrue(tem_cadeado(campo.suffix_icon))
        self.assertIn("\U0001F4B5", textos_de(campo.prefix_icon))  # ícone da categoria
        self.assertIn("Não pode ser alterada", campo.tooltip)
        self.clicar(pagina, self.por_data(pagina, "modalidade_credito"))
        self.assertEqual([c.value for c in self.todos(pagina) if isinstance(c, ft.TextField) and c.label == "Categoria"],
                         [CARTAO])
        self.assertIn("\U0001F4B3", textos_de(self.campo(pagina, "Categoria").prefix_icon))
        self.assertFalse(any(isinstance(c, ft.Dropdown) and c.label == "Categoria" for c in self.todos(pagina)))
        self.clicar(pagina, self.por_data(pagina, "modalidade_avista"))
        self.assertEqual(self.campo(pagina, "Categoria").value, AVISTA)

    def test_av03_credito_categoria_ao_lado_do_detalhamento_e_regras_de_criacao(self):
        pagina = self.abrir_nova_superconta()
        self.clicar(pagina, self.por_data(pagina, "modalidade_credito"))
        categoria = self.celula_de(pagina, self.campo(pagina, "Categoria"))
        detalhamento = self.celula_de(pagina, self.campo(pagina, "Detalhamento da fatura"))
        self.assertEqual((categoria.col, detalhamento.col), ({"xs": 12, "md": 6}, {"xs": 12, "md": 6}))
        # Regras de criação preservadas: sem valor, recusa; com tudo, grava com a categoria automática.
        self.campo(pagina, "Nome da superconta").value = "Cartão Inter"
        self.clicar(pagina, self.por_data(pagina, "salvar_superconta"))
        self.assertIn("Informe o valor total da fatura.", self.textos(pagina))
        self.campo(pagina, "Valor total da fatura").value = "500,00"
        self.escolher_data(pagina, (2026, 10, 10))
        self.clicar(pagina, self.por_data(pagina, "salvar_superconta"))
        self.assertEqual(self.consultar("SELECT modalidade, categoria_id FROM f1_supercontas WHERE nome = ?",
                                        ("Cartão Inter",)), [("credito", self.cat[CARTAO])])

    def test_av03_a_vista_grava_a_categoria_mostrada(self):
        pagina = self.abrir_nova_superconta()
        mostrada = self.campo(pagina, "Categoria").value
        self.campo(pagina, "Nome da superconta").value = "Feira"
        self.clicar(pagina, self.por_data(pagina, "salvar_superconta"))
        categoria_id = self.consultar("SELECT categoria_id FROM f1_supercontas WHERE nome = 'Feira'")[0][0]
        self.assertEqual(self.consultar("SELECT nome FROM categorias WHERE id = ?", (categoria_id,)), [(mostrada,)])


# ============================================================================ AV02 -- dados
class TestCategoriasPermanentesAV02(TesteComBancoTemporario):
    def setUp(self):
        super().setUp()
        supercontas.garantir_tabelas()
        self.usuario = self.criar_usuario()
        db.inicializar_categorias_padrao(self.usuario)

    def chaves(self, usuario_id=None):
        return dict(self.consultar("SELECT chave, id FROM categorias WHERE usuario_id = ? AND chave IS NOT NULL",
                                   (usuario_id or self.usuario,)))

    def sha(self):
        with open(db.NOME_DO_BANCO, "rb") as arquivo:
            return hashlib.sha256(arquivo.read()).hexdigest()

    def test_usuario_novo_tem_as_duas_sem_superconta(self):
        self.assertEqual(set(self.chaves()), {"cartao_credito", "compras_avista"})
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_supercontas"), [(0,)])

    def test_usuario_existente_recebe_a_que_falta_e_preserva_o_resto(self):
        avista = self.chaves()["compras_avista"]
        self.executar("DELETE FROM categorias WHERE id = ?", (avista,))  # usuário de antes da AV02
        conta = db.criar_conta_unica(self.usuario, "Luz", 120.0, "2026-09-25",
                                     categoria_id=self.chaves()["cartao_credito"])
        antes = self.consultar("SELECT id, nome, icone, cor, chave FROM categorias ORDER BY id")
        vinculo = self.consultar("SELECT categoria_id FROM contas WHERE id = ?", (conta,))
        self.assertEqual(db.garantir_categorias_padrao(), {"marcadas": 0, "criadas": 1, "supercontas": 0})
        depois = self.consultar("SELECT id, nome, icone, cor, chave FROM categorias ORDER BY id")
        self.assertEqual(depois[:-1], antes)  # ids, nomes, ícones, cores e chaves intactos
        self.assertEqual(depois[-1][1:], (AVISTA, "\U0001F4B5", "#1976D2", "compras_avista"))
        self.assertEqual(self.consultar("SELECT categoria_id FROM contas WHERE id = ?", (conta,)), vinculo)
        sha = self.sha()
        self.assertEqual(db.garantir_categorias_padrao(), {"marcadas": 0, "criadas": 0, "supercontas": 0})
        self.assertEqual(self.sha(), sha)  # idempotente: nada gravado na segunda vez

    def test_excluir_todas_as_supercontas_nao_exclui_as_padrao(self):
        sc = supercontas.criar_superconta(self.usuario, "Nubank", 100.0, "2026-09-20")
        av = supercontas.criar_superconta_avista(self.usuario, "Feira", "2026-09")
        padrao = self.chaves()
        supercontas.excluir_superconta(sc, "2026-09", "em_diante")
        supercontas.excluir_superconta(av, "2026-09", "em_diante")
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_supercontas"), [(0,)])
        db.garantir_categorias_padrao()
        self.assertEqual(self.chaves(), padrao)

    def test_protecoes_valem_sem_superconta(self):
        avista = self.chaves()["compras_avista"]
        with self.assertRaises(db.CategoriaProtegidaError):
            db.editar_categoria(self.usuario, avista, nome="Outra")
        with self.assertRaises(db.CategoriaProtegidaError):
            db.excluir_categoria(self.usuario, avista)
        with self.assertRaises(db.NomeReservadoError):
            db.criar_categoria(self.usuario, " compras à VISTA")

    def test_limite_30_personalizaveis_mais_2_padrao_com_cores_distintas(self):
        for indice in range(15):  # 15 do catálogo + 15 = 30 personalizáveis
            db.criar_categoria(self.usuario, f"Extra {indice}")
        self.assertEqual(db.contar_categorias_personalizaveis(self.usuario), 30)
        with self.assertRaises(ValueError):
            db.criar_categoria(self.usuario, "Trigésima primeira")
        cores_gravadas = [c["cor"] for c in db.listar_categorias(self.usuario)]
        self.assertEqual(len(cores_gravadas), 32)
        self.assertNotIn(None, cores_gravadas)
        self.assertEqual(len(set(cores_gravadas)), 32)  # 32 cores distintas da paleta ampliada
        self.assertTrue(set(cores_gravadas) <= set(db.PALETA_CORES_CATEGORIAS))

    def test_ordem_da_tela(self):
        db.criar_categoria(self.usuario, "Água")
        db.criar_categoria(self.usuario, "academia")
        nomes = [c["nome"] for c in db.ordenar_categorias_da_tela(db.listar_categorias(self.usuario))]
        self.assertEqual(nomes[:2], [CARTAO, AVISTA])
        restantes = nomes[2:]
        self.assertEqual(restantes[:3], ["academia", "Água", "Animais"])  # sem distinguir maiúsculas e acentos
        self.assertEqual(restantes, sorted(restantes, key=db._chave_alfabetica))
        self.assertNotIn(CARTAO, restantes)

    def test_categoria_padrao_da_modalidade_so_le(self):
        sha = self.sha()
        self.assertEqual(db.categoria_padrao_da_modalidade(self.usuario, "avista")["nome"], AVISTA)
        self.assertEqual(db.categoria_padrao_da_modalidade(self.usuario, "credito")["nome"], CARTAO)
        self.assertEqual(self.sha(), sha)


class TestTelaCategoriasAV02(BaseE5):
    def test_ordem_fixa_na_tela(self):
        pagina = self.abrir()
        db.criar_categoria(self.usuario, "Água")
        self.clicar(pagina, self.clicavel_com_texto(pagina, "Categorias"))
        linhas = [c for c in self.todos(pagina) if isinstance(c, ft.Container)
                  and c.data in ("linha_categoria", "linha_categoria_empilhada")]
        nomes = [next(t.value for t in percorrer(l) if isinstance(t, ft.Text) and t.size == 16) for l in linhas]
        self.assertEqual(nomes[:2], [CARTAO, AVISTA])
        self.assertEqual(nomes[2:], sorted(nomes[2:], key=db._chave_alfabetica))
        self.assertEqual(nomes[2], "Água")
        self.assertTrue(all(tem_cadeado(l) for l in linhas[:2]))
        self.assertFalse(any(tem_cadeado(l) for l in linhas[2:]))


# ============================================================================ AV04 -- toque na compra
class TestToqueNaCompraAV04(BaseAvistaPronta):
    def test_toque_na_linha_abre_a_edicao_com_tudo(self):
        pagina = self.abrir_avista(COMPRAS)
        supercontas.editar_compra_avista(self.ids["Farmácia"], "Farmácia", 85.0, "2026-09-12", "pix",
                                         descricao="Remédios do mês.")
        self.ir_para_inicio(pagina)  # reabre os Detalhes com a descrição gravada
        self.clicar(pagina, next(c for c in self.todos(pagina) if isinstance(c, ft.Container)
                                 and c.data in ("linha_conta", "linha_conta_empilhada")
                                 and "Compras do mês" in " ".join(self.textos(pagina, c))))
        linha = self.por_data(pagina, f"f1_compra_{self.ids['Farmácia']}")
        self.assertIsNotNone(linha.on_click)
        self.clicar(pagina, linha)
        self.assertIn("Editar compra", self.textos(pagina))
        self.assertEqual(self.campo(pagina, "Nome da compra").value, "Farmácia")
        self.assertEqual(self.campo(pagina, "Valor da compra").value, "85,00")
        self.assertEqual(self.campo(pagina, "Data da compra").value, "12/09/2026")
        self.assertEqual(self.campo(pagina, "Forma de pagamento").value, "pix")
        self.assertEqual(self.campo(pagina, "Descrição (opcional)").value, "Remédios do mês.")

    def test_lapis_continua_e_lixeira_independente(self):
        pagina = self.abrir_avista(COMPRAS)
        self.clicar(pagina, self.por_data(pagina, f"f1_editar_compra_{self.ids['Cinema']}"))
        self.assertEqual(self.campo(pagina, "Nome da compra").value, "Cinema")
        self.clicar(pagina, next(b for b in self.todos(pagina) if isinstance(b, ft.Button) and b.content == "Cancelar"))
        self.clicar(pagina, self.por_data(pagina, f"f1_excluir_compra_{self.ids['Cinema']}"))
        self.assertIsNotNone(self.dialogo(pagina))  # a confirmação da exclusão, sem abrir a edição
        self.assertNotIn("Editar compra", self.textos(pagina))
        self.assertIsNotNone(self.por_data(pagina, "f1_tela_detalhes_superconta"))

    def test_sem_colunas_nem_textos_novos_na_lista(self):
        pagina = self.abrir_avista(COMPRAS)
        cabecalho = self.textos(pagina, self.por_data(pagina, "f1_cabecalho_colunas_avista"))
        self.assertEqual(cabecalho, ["Nome da compra", "Data", "Forma de pagamento", "Categoria", "Valor", "Ações"])


# ============================================================================ AV05 -- edição à vista
class TestEdicaoAvistaAV05(BaseAvistaPronta):
    def abrir_edicao(self):
        pagina = self.abrir_avista(COMPRAS)
        self.clicar(pagina, self.por_data(pagina, "f1_editar_superconta"))
        return pagina

    def test_estrutura(self):
        pagina = self.abrir_edicao()
        grade = self.por_data(pagina, "f1_grade_editar_superconta")
        colunas = {c.content.label if isinstance(c.content, ft.TextField) else c.content.data: c.col
                   for c in grade.controls}
        self.assertEqual(colunas["Nome da superconta"], 12)       # largura toda, como no crédito
        self.assertEqual(colunas["Descrição (opcional)"], 12)
        self.assertEqual(colunas["Categoria"], {"xs": 12, "md": 6})
        self.assertEqual(colunas["Compras relacionadas"], {"xs": 12, "md": 6})
        categoria = self.campo(pagina, "Categoria")
        self.assertEqual((categoria.value, categoria.read_only), (AVISTA, True))
        self.assertTrue(tem_cadeado(categoria.suffix_icon))
        compras = self.campo(pagina, "Compras relacionadas")
        self.assertEqual(compras.value.replace(" ", " "), "3 compras  •  Total: R$ 495,00")
        # Lápis e contador nos campos editáveis, como no crédito.
        for rotulo, nome_lapis in (("Nome da superconta", "Editar nome da superconta"),
                                   ("Descrição (opcional)", "Editar descrição")):
            icones = [c for c in percorrer(self.campo(pagina, rotulo).suffix_icon) if isinstance(c, ft.Icon)]
            self.assertIn(nome_lapis, [i.semantics_label for i in icones])
        # Resumo no painel verde-claro, sem o aviso amarelo.
        resumo = self.por_data(pagina, "f1_resumo_edicao_superconta")
        self.assertEqual(resumo.bgcolor, self.cores_da_pagina()["grafico_total_fundo"])
        textos = self.textos(pagina, resumo)
        for esperado in ("Quantidade de compras", "3", "Total das compras", "R$ 495,00"):
            self.assertIn(esperado, textos)
        self.assertIsNone(self.por_data(pagina, "f1_nota_editar_avista"))
        self.assertFalse(any(isinstance(c, ft.Container) and c.bgcolor == self.cores_da_pagina()["aviso_fundo"]
                             for c in self.todos(pagina)))

    def test_sem_campos_de_credito(self):
        pagina = self.abrir_edicao()
        textos = " ".join(self.textos(pagina))
        rotulos = {c.label for c in self.todos(pagina) if isinstance(c, (ft.TextField, ft.Dropdown))}
        for ausente in ("Vencimento", "Valor total da fatura", "Saldo devedor", "Parcel", "Recorrência",
                        "não detalhadas", "Pagamento", "Marcar como paga"):
            self.assertNotIn(ausente, textos)
            self.assertFalse(any(ausente in (r or "") for r in rotulos))

    def test_botao_salvar_so_com_alteracao(self):
        pagina = self.abrir_edicao()
        salvar = self.por_data(pagina, "f1_salvar_superconta")
        cores_pagina = self.cores_da_pagina()
        self.assertTrue(salvar.disabled)
        self.assertEqual(salvar.bgcolor, cores_pagina["botao_desabilitado_fundo"])
        nome = self.campo(pagina, "Nome da superconta")
        self.digitar(pagina, nome, "Dia a dia")
        self.assertFalse(salvar.disabled)
        self.assertEqual(salvar.bgcolor, cores_pagina["acao_primaria"])
        self.digitar(pagina, nome, "Compras do mês")  # de volta ao original: desabilita
        self.assertTrue(salvar.disabled)
        self.digitar(pagina, nome, "  Compras do mês ")  # só espaços: não é alteração
        self.assertTrue(salvar.disabled)
        descricao = self.campo(pagina, "Descrição (opcional)")
        self.digitar(pagina, descricao, "Outra descrição")
        self.assertFalse(salvar.disabled)
        self.digitar(pagina, descricao, "Despesas do mês.")
        self.assertTrue(salvar.disabled)

    def test_sem_alteracao_nada_e_gravado(self):
        pagina = self.abrir_edicao()
        with open(db.NOME_DO_BANCO, "rb") as arquivo:
            antes = hashlib.sha256(arquivo.read()).hexdigest()
        salvar = self.por_data(pagina, "f1_salvar_superconta")
        salvar.on_click(Evento(pagina, salvar))  # mesmo forçando o clique no botão desabilitado
        with open(db.NOME_DO_BANCO, "rb") as arquivo:
            self.assertEqual(hashlib.sha256(arquivo.read()).hexdigest(), antes)
        self.assertFalse(any(d.open for d in pagina.dialogos))  # nem o "Alteração salva"

    def test_salvar_nome_vazio_recusa_e_alteracao_salva(self):
        pagina = self.abrir_edicao()
        self.digitar(pagina, self.campo(pagina, "Nome da superconta"), "   x")
        self.digitar(pagina, self.campo(pagina, "Nome da superconta"), "")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_superconta"))
        self.assertIn("Digite um nome para a superconta.", self.textos(pagina))
        self.assertEqual(supercontas.obter_superconta(self.avista)["nome"], "Compras do mês")
        self.digitar(pagina, self.campo(pagina, "Nome da superconta"), "Dia a dia")
        self.digitar(pagina, self.campo(pagina, "Descrição (opcional)"), "Mercado e farmácia.")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_superconta"))
        dialogo = " ".join(self.textos(pagina, self.dialogo(pagina)))
        self.assertIn("Nome e descrição valem para todas as competências.", dialogo)
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Entendi"))
        sc = supercontas.obter_superconta(self.avista)
        self.assertEqual((sc["nome"], sc["descricao"]), ("Dia a dia", "Mercado e farmácia."))
        self.assertEqual(supercontas.obter_fatura(self.avista, "2026-09")["total"], 495.0)  # valores intactos
        self.assertIsNotNone(self.por_data(pagina, "f1_tela_detalhes_superconta"))

    def verificar_volta_aos_detalhes(self, pagina):
        self.assertIsNotNone(self.por_data(pagina, "f1_tela_detalhes_superconta"))
        self.assertIsNotNone(self.por_data(pagina, f"f1_compra_{self.ids['Cinema']}"))

    def test_gerenciar_compras_do_rodape_volta_aos_detalhes(self):
        pagina = self.abrir_edicao()
        self.clicar(pagina, self.por_data(pagina, "f1_gerenciar_compras"))
        self.verificar_volta_aos_detalhes(pagina)

    def test_seta_do_campo_compras_volta_aos_detalhes(self):
        pagina = self.abrir_edicao()
        campo = self.campo(pagina, "Compras relacionadas")
        self.clicar(pagina, next(c for c in percorrer(campo) if getattr(c, "data", None) == "f1_gerenciar_compras_campo"))
        self.verificar_volta_aos_detalhes(pagina)

    def test_rodape_como_no_credito(self):
        pagina = self.abrir_edicao()
        rodape = self.por_data(pagina, "f1_rodape_editar_superconta")
        botoes = [b for b in percorrer(rodape) if isinstance(b, ft.Button)]
        self.assertEqual([b.content for b in botoes], ["Cancelar", "Gerenciar compras", "Salvar alterações"])
        self.assertEqual([b.col for b in botoes], [{"xs": 6, "sm": 3, "md": 2}, {"xs": 6, "sm": 5, "md": 3},
                                                   {"xs": 12, "sm": 4, "md": 3}])

    def test_mes_sem_compras(self):
        pagina = self.abrir_avista(())
        self.clicar(pagina, self.por_data(pagina, "f1_editar_superconta"))
        self.assertEqual(self.campo(pagina, "Compras relacionadas").value, "Nenhuma compra em setembro de 2026")
        self.assertIn("R$ 0,00", self.textos(pagina, self.por_data(pagina, "f1_resumo_edicao_superconta")))

    def cores_da_pagina(self):
        return {nome: getattr(modulo_cores, nome) for nome in
                ("grafico_total_fundo", "aviso_fundo", "botao_desabilitado_fundo", "acao_primaria")}


class TestEdicaoCreditoAV05(BaseE5):
    def test_categoria_fixa_na_edicao_em_credito(self):
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_editar_superconta"))
        campo = self.campo(pagina, "Categoria")
        self.assertEqual((campo.value, campo.read_only), (CARTAO, True))
        self.assertTrue(tem_cadeado(campo.suffix_icon))
        self.assertFalse(any(isinstance(c, ft.Dropdown) and c.label == "Categoria" for c in self.todos(pagina)))
        self.assertIsNotNone(self.campo(pagina, "Valor total da fatura"))  # crédito mantém os seus campos


# ============================================================================ E3-3 revista / 6.2
class TestMesVazioCredito(TesteTelasE3):
    def abrir_inter_em_outubro(self):
        pagina = self.abrir()
        self.preparar(pagina)
        self.proximo_mes(pagina)
        self.abrir_linha(pagina, "Cartão Inter")
        return pagina

    def faturas(self):
        return self.consultar("SELECT * FROM f1_faturas ORDER BY conta_id")

    def contas(self):
        return self.consultar("SELECT * FROM contas ORDER BY id")

    def test_editar_no_mes_vazio_so_nome_e_descricao_sem_criar_fatura(self):
        pagina = self.abrir_inter_em_outubro()
        antes_faturas, antes_contas = self.faturas(), self.contas()
        self.clicar(pagina, self.por_data(pagina, "f1_editar_superconta"))
        campos = [c for c in self.todos(pagina) if isinstance(c, (ft.TextField, ft.Dropdown))]
        self.assertEqual({c.label for c in campos if not getattr(c, "read_only", False)},
                         {"Nome da superconta", "Descrição (opcional)"})
        self.assertEqual(self.campo(pagina, "Categoria").value, CARTAO)
        self.assertEqual(self.campo(pagina, "Compras relacionadas").value, "Nenhuma compra em outubro de 2026")
        textos = " ".join(self.textos(pagina))
        self.assertNotIn("Vencimento", textos)
        self.assertIn("não há fatura, vencimento nem pagamento", textos)
        self.assertTrue(self.por_data(pagina, "f1_salvar_superconta").disabled)
        self.digitar(pagina, self.campo(pagina, "Nome da superconta"), "Inter Black")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_superconta"))
        self.assertIn("Nome e descrição valem para todas as faturas.",
                      " ".join(self.textos(pagina, self.dialogo(pagina))))
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Entendi"))
        self.assertEqual(supercontas.obter_superconta(self.inter)["nome"], "Inter Black")
        self.assertEqual(self.faturas(), antes_faturas)  # nenhuma fatura criada ou alterada
        self.assertEqual(len(self.contas()), len(antes_contas))  # nenhuma conta (fatura) criada
        self.assertEqual([c for c in self.contas() if c[0] not in self.ids_contas_das_faturas()],
                         [c for c in antes_contas if c[0] not in self.ids_contas_das_faturas()])
        self.assertFalse(supercontas.obter_fatura(self.inter, "2026-10")["existe"])
        self.assertEqual(supercontas.obter_fatura(self.inter, "2026-09")["total"], 50.0)
        self.assertEqual(self.por_data(pagina, "f1_competencia").value, "Fatura de outubro de 2026")
        self.assertIsNotNone(self.por_data(pagina, "f1_status_sem_compras"))

    def ids_contas_das_faturas(self):
        return {l[0] for l in self.consultar("SELECT conta_id FROM f1_faturas")}

    def test_fatura_da_superconta_renomeada_muda_so_o_nome(self):
        pagina = self.abrir_inter_em_outubro()
        antes = self.consultar("SELECT id, valor, data_vencimento, status, data_pagamento, categoria_id FROM contas "
                               "WHERE id IN (SELECT conta_id FROM f1_faturas) ORDER BY id")
        self.assertTrue(antes)
        self.clicar(pagina, self.por_data(pagina, "f1_editar_superconta"))
        self.digitar(pagina, self.campo(pagina, "Descrição (opcional)"), "Cartão novo.")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_superconta"))
        depois = self.consultar("SELECT id, valor, data_vencimento, status, data_pagamento, categoria_id FROM contas "
                                "WHERE id IN (SELECT conta_id FROM f1_faturas) ORDER BY id")
        self.assertEqual(depois, antes)  # valores, vencimentos, status e pagamentos intactos
        self.assertEqual(supercontas.obter_superconta(self.inter)["descricao"], "Cartão novo.")


class TestCompetenciaVaziaCredito62(TesteComBancoTemporario):
    """6.2: superconta em crédito com parcelas e recorrência programadas; a competência depois do fim delas
    fica vazia: R$ 0,00, sem compras herdadas, sem saldo, atraso ou cobrança; compras podem ser adicionadas; as
    competências são independentes e as programadas ficam preservadas."""

    def setUp(self):
        super().setUp()
        supercontas.garantir_tabelas()
        self.usuario = self.criar_usuario()
        db.inicializar_categorias_padrao(self.usuario)
        self.sc = supercontas.criar_superconta(self.usuario, "Teste 6.2", 100.0, "2026-09-10")
        supercontas.adicionar_compra(self.sc, "TV", 300.0, "parcelada", "2026-09", parcelas=3)
        supercontas.adicionar_compra(self.sc, "Academia", 50.0, "mensal", "2026-09", termino="2026-12")

    def test_mes_vazio_depois_das_programadas(self):
        for competencia in ("2027-01", "2027-02"):
            supercontas.gerar_e_sincronizar(self.usuario, competencia)
            f = supercontas.obter_fatura(self.sc, competencia)
            self.assertFalse(f["existe"])
            self.assertEqual((f["total"], f["status"]), (0.0, "sem_compras"))
            self.assertEqual(f["lancamentos"], [])
            linhas = supercontas.linhas_sem_fatura(self.usuario, competencia)
            self.assertEqual([(l["valor"], l["status"]) for l in linhas if l["nome"] == "Teste 6.2"],
                             [(0.0, "sem_compras")])
            total, _ = db.resumo_do_periodo(self.usuario, f"{competencia}-01", f"{competencia}-28")
            self.assertEqual(total, 0.0)
        # As programadas continuam: 3 parcelas (set-nov) e a academia até dezembro.
        totais = {c: supercontas.obter_fatura(self.sc, c)["total"] for c in ("2026-10", "2026-11", "2026-12")}
        self.assertEqual(totais, {"2026-10": 150.0, "2026-11": 150.0, "2026-12": 50.0})

    def test_compra_no_mes_vazio_e_independente(self):
        supercontas.gerar_e_sincronizar(self.usuario, "2027-01")
        antes = {c: supercontas.obter_fatura(self.sc, c)["total"] for c in ("2026-11", "2026-12")}
        supercontas.adicionar_compra(self.sc, "Livro", 40.0, "unica", "2027-01")
        f = supercontas.obter_fatura(self.sc, "2027-01")
        self.assertEqual((f["existe"], f["total"], [l["nome"] for l in f["lancamentos"]]), (True, 40.0, ["Livro"]))
        self.assertEqual({c: supercontas.obter_fatura(self.sc, c)["total"] for c in ("2026-11", "2026-12")}, antes)
        self.assertFalse(supercontas.obter_fatura(self.sc, "2027-02")["existe"])

    def test_editar_nome_no_mes_vazio_nao_cria_fatura(self):
        supercontas.gerar_e_sincronizar(self.usuario, "2027-01")
        faturas = self.consultar("SELECT * FROM f1_faturas ORDER BY conta_id")
        sem_nome = "SELECT id, valor, data_vencimento, status, data_pagamento, categoria_id, serie_id FROM contas ORDER BY id"
        contas = self.consultar(sem_nome)
        nomes_faturas = self.consultar("SELECT DISTINCT nome FROM contas WHERE id IN (SELECT conta_id FROM f1_faturas)")
        self.assertEqual(nomes_faturas, [("Teste 6.2",)])
        supercontas.editar_superconta(self.sc, "2027-01", "Teste 6.2 renomeada", descricao="Nova.")
        self.assertEqual(self.consultar("SELECT * FROM f1_faturas ORDER BY conta_id"), faturas)
        self.assertEqual(self.consultar(sem_nome), contas)  # só o nome das faturas acompanha a superconta
        self.assertEqual(self.consultar("SELECT DISTINCT nome FROM contas WHERE id IN (SELECT conta_id FROM f1_faturas)"),
                         [("Teste 6.2 renomeada",)])
        self.assertFalse(supercontas.obter_fatura(self.sc, "2027-01")["existe"])
        self.assertEqual(supercontas.obter_superconta(self.sc)["nome"], "Teste 6.2 renomeada")

    def test_pagamento_no_mes_vazio_e_recusado(self):
        supercontas.gerar_e_sincronizar(self.usuario, "2027-01")
        with self.assertRaises(supercontas.SupercontaError):
            supercontas.registrar_pagamento_da_fatura(self.sc, "2027-01", 1000, "2027-01-10")
        self.assertFalse(supercontas.obter_fatura(self.sc, "2027-01")["existe"])


if __name__ == "__main__":
    unittest.main()
