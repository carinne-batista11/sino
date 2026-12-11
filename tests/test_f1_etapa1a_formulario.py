"""
F1 sobre a Sino 6.13.1 -- Etapa 1A (12/11/2026): correções após a primeira avaliação manual de
Adicionar compra / Detalhar compra (e dos contadores da Superconta em Nova conta).

Observações: 01 contadores da Superconta dentro dos campos (ver test_613_nova_conta_prototipo);
02 "+ Nova categoria" no seletor, o mesmo da Nova conta; 03 contadores 0/30 e 0/250 dentro dos
campos; 04 digitação contínua no valor (o campo não é recriado a cada dígito); 05 Única escolhida na
abertura; 06 organização em duas colunas sem campos desalinhados; 07 as peças do formulário são as
da Nova conta. Nenhuma regra financeira muda: os valores gravados e as prévias são os de antes.
"""

import unittest

from test_f1_interface import TesteF1Interface  # prepara o caminho de backend/ e database/
from test_legibilidade_temas import percorrer_com_fundo
from test_sessao_tema import ft
from test_tela_principal import Evento

import main  # noqa: E402
import supercontas  # noqa: E402

TIPOS = ("unica", "parcelada", "mensal", "anual")


class Base(TesteF1Interface):
    def abrir_formulario(self, pagina, modo="adicionar"):
        if self.por_data(pagina, "f1_tela_detalhes_superconta") is None:
            self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_adicionar_compra" if modo == "adicionar" else "f1_detalhar_compra"))
        self.assertIsNotNone(self.por_data(pagina, "f1_registrar_compra"))

    def contador(self, pagina, data_do_campo):
        """O contador interno fica no suffix_icon do campo (fora do percurso dos testes de legibilidade)."""
        return self.por_data(pagina, data_do_campo).suffix_icon.content

    def grade(self, pagina):
        return self.por_data(pagina, "f1_grade_registrar_compra")

    def celula_de(self, pagina, controle):
        """A célula (filho direto da grade) que contém `controle`."""
        for celula in self.grade(pagina).controls:
            if any(c is controle for c, _ in percorrer_com_fundo(celula, "#000000")):
                return celula
        return None

    def campos_da_grade(self, pagina):
        """[(rótulo, col)] na ordem da grade (campo de texto/seletor ou o Tipo de valor)."""
        saida = []
        for celula in self.grade(pagina).controls:
            for c, _ in percorrer_com_fundo(celula, "#000000"):
                if isinstance(c, (ft.TextField, ft.Dropdown)) and c.label:
                    saida.append((c.label, celula.col))
                    break
                if getattr(c, "data", None) == "f1_linha_comportamento_valor":
                    saida.append(("Tipo de valor", celula.col))
                    break
        return saida


class TestObservacao04DigitacaoContinua(Base):
    """O campo em edição continua o MESMO controle, na MESMA célula, a cada dígito: antes, cada
    dígito remontava a grade inteira (células novas) e o Flutter recriava o campo, que perdia o foco."""

    def conferir_digitacao(self, pagina, campo, textos):
        grade = self.grade(pagina)
        celulas = list(grade.controls)
        celula = self.celula_de(pagina, campo)
        self.assertIsNotNone(celula)
        for texto in textos:
            self.digitar(pagina, campo, texto)
            self.assertEqual([id(c) for c in grade.controls], [id(c) for c in celulas], texto)
            self.assertIs(self.celula_de(pagina, campo), celula, texto)
            self.assertEqual(campo.value, texto)

    def test_valor_nos_quatro_tipos_e_nos_dois_modos(self):
        for modo in ("adicionar", "detalhar"):
            for tipo in TIPOS:
                with self.subTest(modo=modo, tipo=tipo):
                    pagina = self.abrir()
                    self.abrir_formulario(pagina, modo)
                    self.configurar_tipo(pagina, tipo)
                    campo = self.por_data(pagina, "f1_valor_compra")
                    self.conferir_digitacao(pagina, campo, ["1", "12", "120", "120,", "120,5", "120,50"])
                    self.assertTrue(self.por_data(pagina, "f1_efeito_na_fatura").visible)  # prévia segue o valor
                    self.tearDown()
                    self.setUp()

    def test_valor_e_quantidade_da_parcelada_atualizam_a_estimativa_sem_recriar_campos(self):
        pagina = self.abrir()
        self.abrir_formulario(pagina)
        self.configurar_tipo(pagina, "parcelada")
        valor = self.por_data(pagina, "f1_valor_compra")
        self.conferir_digitacao(pagina, valor, ["1", "10", "100", "100,0", "100,00"])
        quantidade = self.por_data(pagina, "f1_numero_de_parcelas")
        self.conferir_digitacao(pagina, quantidade, ["", "3"])
        self.assertEqual(self.por_data(pagina, "f1_valor_por_parcela").value, "R$ 33,33 (1ª: R$ 33,34)")
        previa = self.textos(pagina, self.por_data(pagina, "f1_previa_parcelas"))
        self.assertEqual([t for t in previa if t.startswith("R$")], ["R$ 33,34", "R$ 33,33", "R$ 33,33"])

    def test_valor_variavel_da_recorrente(self):
        pagina = self.abrir()
        self.abrir_formulario(pagina)
        self.configurar_tipo(pagina, "mensal")
        self.clicar(pagina, self.por_data(pagina, "f1_comportamento_variavel"))
        campo = self.campo(pagina, "Valor do primeiro mês")
        self.conferir_digitacao(pagina, campo, ["9", "90", "90,0", "90,00"])

    def test_nome_e_descricao_tambem_nao_remontam_a_grade(self):
        pagina = self.abrir()
        self.abrir_formulario(pagina)
        self.conferir_digitacao(pagina, self.por_data(pagina, "f1_nome_compra"), ["M", "Me", "Mercado"])
        self.conferir_digitacao(pagina, self.por_data(pagina, "f1_descricao_compra"), ["a", "ab"])


class TestObservacao03Contadores(Base):
    def test_contadores_dentro_dos_campos_e_nenhum_embaixo(self):
        for modo in ("adicionar", "detalhar"):
            with self.subTest(modo=modo):
                pagina = self.abrir()
                self.abrir_formulario(pagina, modo)
                for tipo in TIPOS:
                    self.configurar_tipo(pagina, tipo)
                    campos = [c for c in self.todos(pagina) if isinstance(c, ft.TextField)]
                    self.assertEqual([c.label for c in campos if c.counter], [], tipo)  # nenhum contador externo
                nome = self.por_data(pagina, "f1_nome_compra")
                descricao = self.por_data(pagina, "f1_descricao_compra")
                self.assertEqual(self.contador(pagina, "f1_nome_compra").value, "0/30")
                self.assertEqual(self.contador(pagina, "f1_descricao_compra").value, "0/250")
                self.assertEqual(self.contador(pagina, "f1_nome_compra").data, "f1_contador_nome_compra")
                self.assertEqual(self.contador(pagina, "f1_descricao_compra").data, "f1_contador_descricao_compra")
                self.digitar(pagina, nome, "Farmácia")
                self.assertEqual(self.contador(pagina, "f1_nome_compra").value, "8/30")
                self.digitar(pagina, descricao, "x" * 120)
                self.assertEqual(self.contador(pagina, "f1_descricao_compra").value, "120/250")
                self.tearDown()
                self.setUp()

    def test_limites_e_recusa_continuam(self):
        pagina = self.abrir()
        self.abrir_formulario(pagina)
        nome = self.por_data(pagina, "f1_nome_compra")
        self.digitar(pagina, nome, "N" * 30)
        self.assertEqual(self.contador(pagina, "f1_nome_compra").value, "30/30")
        self.digitar(pagina, nome, "N" * 31)
        self.assertEqual(nome.value, "N" * 30)  # recusado inteiro, como na Nova conta
        self.assertEqual(nome.helper, "Limite atingido")
        self.assertEqual(self.contador(pagina, "f1_nome_compra").value, "30/30")
        descricao = self.por_data(pagina, "f1_descricao_compra")
        self.digitar(pagina, descricao, "d" * 250)
        self.digitar(pagina, descricao, "d" * 251)
        self.assertEqual(descricao.value, "d" * 250)
        self.assertEqual(self.contador(pagina, "f1_descricao_compra").value, "250/250")


class TestObservacao02Categoria(Base):
    def test_mesmo_mecanismo_da_nova_conta(self):
        pagina = self.abrir()
        self.abrir_formulario(pagina)
        seletor = self.por_data(pagina, "f1_categoria_compra")
        ultima = seletor.options[-1]
        self.assertEqual((ultima.key, ultima.text), (main.SENTINELA_NOVA_CATEGORIA, "+ Nova categoria"))
        self.assertEqual(seletor.options[0].text, "Sem categoria")

    def test_criar_categoria_pelo_formulario_seleciona_e_grava(self):
        for modo in ("adicionar", "detalhar"):
            with self.subTest(modo=modo):
                pagina = self.abrir()
                self.abrir_formulario(pagina, modo)
                self.assertIsNotNone(self.por_data(pagina, "f1_info_categoria"))  # Etapa 1B: herança no "i"
                seletor = self.por_data(pagina, "f1_categoria_compra")
                self.escolher(pagina, seletor, main.SENTINELA_NOVA_CATEGORIA)
                self.assertEqual(seletor.value, "")  # a seleção anterior volta enquanto o diálogo está aberto
                dialogo = self.dialogo(pagina)
                self.assertEqual(dialogo.title.value, "Nova categoria")  # o formulário de Categorias
                nome = next(c for c, _ in percorrer_com_fundo(dialogo, "#000000")
                            if isinstance(c, ft.TextField) and c.label == "Nome da categoria")
                self.digitar(pagina, nome, "Viagens")
                self.clicar(pagina, self.botao_no_dialogo(pagina, "Salvar"))
                criada = next(c for c in main.database.listar_categorias(self.usuario) if c["nome"] == "Viagens")
                self.assertEqual(seletor.value, str(criada["id"]))
                self.assertIn(str(criada["id"]), [o.key for o in seletor.options])
                self.assertEqual(seletor.options[-1].key, main.SENTINELA_NOVA_CATEGORIA)
                self.campo(pagina, "Nome da compra").value = "Passagem"
                self.digitar(pagina, self.por_data(pagina, "f1_valor_compra"), "50,00")
                self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
                compra = [l for l in supercontas.obter_fatura(self.sc, "2026-09")["lancamentos"]
                          if l["nome"] == "Passagem"][0]
                self.assertEqual(compra["categoria_id"], criada["id"])
                self.tearDown()
                self.setUp()

    def test_sem_categoria_propria_continua_herdando_da_superconta(self):
        pagina = self.abrir()
        self.abrir_formulario(pagina)
        nota = self.por_data(pagina, "f1_info_categoria").tooltip  # Etapa 1B: no "i"
        self.assertIn("Cartão de crédito", nota)
        self.campo(pagina, "Nome da compra").value = "Livro"
        self.digitar(pagina, self.por_data(pagina, "f1_valor_compra"), "30,00")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        compra = [l for l in supercontas.obter_fatura(self.sc, "2026-09")["lancamentos"] if l["nome"] == "Livro"][0]
        self.assertIsNone(compra["categoria_id"])  # herança dinâmica: sem categoria própria gravada


class TestObservacao05TipoInicial(Base):
    def test_unica_na_abertura_nos_dois_modos(self):
        for modo in ("adicionar", "detalhar"):
            with self.subTest(modo=modo):
                pagina = self.abrir()
                self.abrir_formulario(pagina, modo)
                marcados = [t for t in TIPOS if any(
                    isinstance(c, ft.Icon) and c.semantics_label == "Selecionado"
                    for c, _ in percorrer_com_fundo(self.por_data(pagina, f"f1_tipo_compra_{t}"), "#000000"))]
                self.assertEqual(marcados, ["unica"])
                self.assertEqual([r for r, _ in self.campos_da_grade(pagina)],
                                 ["Nome da compra", "Categoria", "Valor da compra", "Data da compra (opcional)",
                                  "Fatura de destino", "Descrição (opcional)"])
                self.tearDown()
                self.setUp()

    def test_alternar_entre_os_quatro_tipos_preserva_o_que_foi_digitado(self):
        pagina = self.abrir()
        self.abrir_formulario(pagina)
        self.digitar(pagina, self.por_data(pagina, "f1_nome_compra"), "Notebook")
        self.digitar(pagina, self.por_data(pagina, "f1_valor_compra"), "600,00")
        self.digitar(pagina, self.por_data(pagina, "f1_descricao_compra"), "presente")
        rotulos_valor = {"unica": "Valor da compra", "parcelada": "Valor total da compra", "mensal": "Valor por mês",
                         "anual": "Valor por ano"}
        for tipo in ("parcelada", "mensal", "anual", "unica", "anual", "parcelada"):
            self.configurar_tipo(pagina, tipo)
            self.assertEqual(self.por_data(pagina, "f1_valor_compra").label, rotulos_valor[tipo])
            self.assertEqual(self.por_data(pagina, "f1_valor_compra").value, "600,00")
            self.assertEqual(self.por_data(pagina, "f1_nome_compra").value, "Notebook")
            self.assertEqual(self.por_data(pagina, "f1_descricao_compra").value, "presente")
            self.assertEqual(self.contador(pagina, "f1_nome_compra").value, "8/30")
        self.digitar(pagina, self.por_data(pagina, "f1_numero_de_parcelas"), "6")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        valores = [v for (v,) in self.consultar("SELECT valor FROM contas WHERE nome = 'Notebook' ORDER BY posicao")]
        self.assertEqual(valores, [100.0] * 6)

    def test_validacoes_do_tipo_continuam(self):
        pagina = self.abrir()
        self.abrir_formulario(pagina)
        self.campo(pagina, "Nome da compra").value = "Curso"
        self.digitar(pagina, self.por_data(pagina, "f1_valor_compra"), "0,01")
        self.configurar_tipo(pagina, "parcelada", 3)
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        self.assertIn("O valor total é pequeno demais para essa quantidade de parcelas.", self.textos(pagina))
        self.digitar(pagina, self.por_data(pagina, "f1_numero_de_parcelas"), "40")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        self.assertIn(main.database.MENSAGEM_QUANTIDADE_DE_PARCELAS, self.textos(pagina))
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM contas WHERE nome = 'Curso'")[0][0], 0)


class TestObservacao06Organizacao(Base):
    MEIA = {"xs": 12, "sm": 6}

    def test_ordem_e_colunas_de_cada_tipo_em_janela_larga(self):
        esperado = {
            "unica": [("Nome da compra", "m"), ("Categoria", "m"), ("Valor da compra", "m"),
                      ("Data da compra (opcional)", "m"), ("Fatura de destino", "l"), ("Descrição (opcional)", "l")],
            "parcelada": [("Nome da compra", "m"), ("Categoria", "m"), ("Valor total da compra", "m"),
                          ("Quantidade de parcelas", "m"), ("Data da compra (opcional)", "m"),
                          ("Valor por parcela (estimado)", "m"), ("Primeira fatura do parcelamento", "l"),
                          ("Descrição (opcional)", "l")],
            "mensal": [("Nome da compra", "m"), ("Categoria", "m"), ("Tipo de valor", "m"), ("Valor por mês", "m"),
                       ("Data da compra (opcional)", "m"), ("Término da recorrência", "m"),
                       ("Primeira fatura da recorrência", "l"), ("Descrição (opcional)", "l")],
        }
        esperado["anual"] = [(r.replace("por mês", "por ano"), c) for r, c in esperado["mensal"]]
        pagina = self.abrir()
        self.abrir_formulario(pagina)
        for tipo in TIPOS:
            self.configurar_tipo(pagina, tipo)
            obtido = [(r, "m" if col == self.MEIA else "l" if col == 12 else col)
                      for r, col in self.campos_da_grade(pagina)]
            self.assertEqual(obtido, esperado[tipo], tipo)
            # Duas colunas sem meia coluna vazia; nenhum campo lado a lado com texto de ajuda embaixo
            # (que o deixaria mais alto que o vizinho).
            self.assertEqual(sum(1 for _, c in obtido if c == "m") % 2, 0, tipo)
            for celula in self.grade(pagina).controls:
                if celula.col == self.MEIA:
                    for c, _ in percorrer_com_fundo(celula, "#000000"):
                        if isinstance(c, ft.TextField):
                            self.assertIsNone(c.helper, (tipo, c.label))
                            self.assertIsNone(c.counter, (tipo, c.label))

    def test_resumo_no_fim_e_regra_da_data_no_campo_da_fatura(self):
        pagina = self.abrir()
        self.abrir_formulario(pagina)
        self.digitar(pagina, self.por_data(pagina, "f1_valor_compra"), "10,00")
        dados = [getattr(c, "data", None) for c in self.grade(pagina).controls]
        self.assertEqual(dados[-2:], ["f1_efeito_na_fatura", "f1_previa_parcelas"])
        # Etapa 1B (Observação 08): a regra fica no "i" do campo da fatura; nenhum texto de ajuda embaixo.
        info = self.por_data(pagina, "f1_primeira_fatura").suffix_icon.controls[0]
        # Sino 6.16 (AC05.3): com o fechamento, a data da compra sugere a fatura; a escolha continua da pessoa.
        self.assertIn("É a fatura que decide a cobrança", info.tooltip)
        self.assertIn("você pode escolher outra", info.tooltip)
        self.assertIsNone(self.por_data(pagina, "f1_primeira_fatura").helper)
        self.assertIsNone(self.por_data(pagina, "f1_data_da_compra").helper)

    def test_janela_estreita_empilha_e_ajusta_ao_redimensionar(self):
        pagina = self.abrir()
        pagina.width = 380
        self.abrir_formulario(pagina)
        self.assertEqual(self.por_data(pagina, "f1_tipo_compra_unica").height, 72)  # ícone acima do nome
        self.configurar_tipo(pagina, "mensal")
        caixa = self.por_data(pagina, "f1_linha_comportamento_valor").controls[0]
        self.assertIsNone(caixa.height)  # Fixo e Variável um sobre o outro (forma "empilhada")
        valor = self.por_data(pagina, "f1_valor_compra")
        self.digitar(pagina, valor, "45,00")
        pagina.width = 1000
        pagina.on_resize(Evento(pagina, pagina))
        self.assertEqual(self.por_data(pagina, "f1_tipo_compra_unica").height, 56)
        self.assertEqual(self.por_data(pagina, "f1_linha_comportamento_valor").controls[0].height, 48)
        self.assertIs(self.por_data(pagina, "f1_valor_compra"), valor)
        self.assertEqual(valor.value, "45,00")


class TestObservacao07PecasDaNovaConta(Base):
    def test_mesmas_pecas_e_mesmo_rodape(self):
        pagina = self.abrir()
        self.abrir_formulario(pagina)
        cabecalho = self.por_data(pagina, "f1_cabecalho_registrar_compra")
        self.assertIsInstance(cabecalho, ft.ResponsiveRow)
        self.assertIsInstance(self.por_data(pagina, "f1_cabecalho_registrar_compra_voltar"), ft.TextButton)
        salvar = self.por_data(pagina, "f1_salvar_compra")
        cancelar = self.por_data(pagina, "f1_cancelar_compra")
        self.assertEqual((salvar.col, cancelar.col), ({"xs": 7, "sm": 6, "md": 4}, {"xs": 5, "sm": 4, "md": 3}))
        self.assertEqual(salvar.style.text_style.weight, ft.FontWeight.BOLD)
        self.configurar_tipo(pagina, "parcelada")
        self.assertEqual(self.por_data(pagina, "f1_valor_por_parcela").suffix_icon.data, "f1_info_parcelas")  # o "i"
        self.configurar_tipo(pagina, "mensal")
        for valor in ("fixo", "variavel"):
            self.assertIsNotNone(self.por_data(pagina, f"f1_info_comportamento_{valor}"))
        self.clicar(pagina, self.por_data(pagina, "f1_termino_compra").suffix_icon)  # a seta do campo
        self.assertEqual(self.dialogo(pagina).data, "f1_dialogo_termino_compra")

    def test_adicionar_e_detalhar_continuam_distintos(self):
        pagina = self.abrir()
        self.abrir_formulario(pagina, "detalhar")
        self.assertIn("Detalhar compra", self.textos(pagina))
        self.assertIsNotNone(self.por_data(pagina, "f1_aviso_detalhar"))
        self.campo(pagina, "Nome da compra").value = "Farmácia"
        self.digitar(pagina, self.por_data(pagina, "f1_valor_compra"), "60,00")
        antes = supercontas.obter_fatura(self.sc, "2026-09")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        depois = supercontas.obter_fatura(self.sc, "2026-09")
        self.assertEqual(depois["total"], antes["total"])  # detalhar não aumenta o total
        self.assertEqual(depois["nao_detalhado"], round(antes["nao_detalhado"] - 60.0, 2))
        self.abrir_formulario(pagina, "adicionar")
        self.assertIsNotNone(self.por_data(pagina, "f1_aviso_adicionar"))
        self.campo(pagina, "Nome da compra").value = "Cinema"
        self.digitar(pagina, self.por_data(pagina, "f1_valor_compra"), "40,00")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        self.assertEqual(supercontas.obter_fatura(self.sc, "2026-09")["total"], round(depois["total"] + 40.0, 2))


if __name__ == "__main__":
    unittest.main()
