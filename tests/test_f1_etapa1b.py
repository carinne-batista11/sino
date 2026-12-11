"""
F1 sobre a Sino 6.13.1 -- Etapa 1B (12/11/2026): segunda rodada de melhorias após os testes manuais.

08 contadores dentro dos campos e explicações no "i" em todas as telas da F1 (Adicionar/Detalhar
compra, Editar compra, Editar superconta, descrição do pagamento da fatura); 10 a data da compra não
pode ser posterior a hoje (calendário e salvamento; não se compara com o mês da fatura); 11 Editar
compra em Nome | Categoria, Valor | Tipo, Data | Fatura e Descrição; 12 o avatar da superconta nos
Detalhes é o mesmo de Início. Nenhuma regra financeira muda.
"""

import unittest
from datetime import date, datetime, timedelta

from test_f1_interface import TesteF1Interface  # prepara o caminho de backend/ e database/
from test_legibilidade_temas import percorrer_com_fundo
from test_sessao_tema import ft

import main  # noqa: E402
import supercontas  # noqa: E402
from apoio_banco import db  # noqa: E402

MEIA = {"xs": 12, "sm": 6}


def todos_de(raiz):
    """Controles de `raiz`, incluindo os que ficam no suffix_icon dos campos (contador, "i", lápis)."""
    for c, _ in percorrer_com_fundo(raiz, "#000000"):
        yield c
        sufixo = getattr(c, "suffix_icon", None)
        if isinstance(sufixo, ft.Control):
            yield from todos_de(sufixo)


class Base(TesteF1Interface):
    def ir_para_detalhes(self, pagina):
        if self.por_data(pagina, "f1_tela_detalhes_superconta") is None:
            self.abrir_detalhes(pagina)

    def abrir_formulario(self, pagina, modo="adicionar"):
        self.ir_para_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_adicionar_compra" if modo == "adicionar" else "f1_detalhar_compra"))

    def abrir_edicao(self, pagina, conta_id):
        self.ir_para_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, f"f1_editar_compra_{conta_id}"))
        self.assertIsNotNone(self.por_data(pagina, "f1_editar_compra"))

    def com_data(self, pagina, data):
        return next((c for r in pagina.controls for c in todos_de(r) if getattr(c, "data", None) == data), None)

    def campos_de_texto(self, pagina):
        return [c for r in pagina.controls for c in todos_de(r) if isinstance(c, ft.TextField)]

    def sem_ajuda_nem_contador_embaixo(self, campos, tela):
        for c in campos:
            self.assertIsNone(c.counter, (tela, c.label))
            self.assertIsNone(c.helper, (tela, c.label))

    def escolher_data_da_compra(self, pagina, dia):
        seletor = [o for o in pagina.overlay if isinstance(o, ft.DatePicker)][-1]
        seletor.value = datetime(dia.year, dia.month, dia.day)
        seletor.on_change(main_evento(pagina, seletor))


def main_evento(pagina, controle):
    from test_tela_principal import Evento
    return Evento(pagina, controle)


class TestObservacao08Padronizacao(Base):
    def test_adicionar_detalhar_sem_textos_embaixo_e_com_os_is(self):
        for modo in ("adicionar", "detalhar"):
            with self.subTest(modo=modo):
                pagina = self.abrir()
                self.abrir_formulario(pagina, modo)
                for tipo in ("unica", "parcelada", "mensal", "anual"):
                    self.configurar_tipo(pagina, tipo)
                    self.sem_ajuda_nem_contador_embaixo(self.campos_de_texto(pagina), (modo, tipo))
                    for data in ("f1_info_categoria", "f1_info_fatura", "f1_info_data_da_compra"):
                        self.assertIsNotNone(self.com_data(pagina, data), (modo, tipo, data))
                self.assertIsNone(self.com_data(pagina, "f1_linha_nota_categoria"))  # a linha da nota saiu
                self.tearDown()
                self.setUp()

    def test_editar_compra_contadores_dentro_e_is(self):
        pagina = self.abrir()
        self.abrir_edicao(pagina, self.tv)  # parcelada: o valor tem explicação
        self.sem_ajuda_nem_contador_embaixo(self.campos_de_texto(pagina), "editar compra")
        self.assertEqual(self.com_data(pagina, "f1_contador_nome_edicao").value, "2/30")      # "TV"
        self.assertEqual(self.com_data(pagina, "f1_contador_descricao_edicao").value, "0/250")
        nome = self.com_data(pagina, "f1_nome_edicao_compra")
        self.assertEqual([type(c) for c in nome.suffix_icon.controls], [ft.Container, ft.IconButton])  # contador + lápis
        self.digitar(pagina, nome, "TV da sala")
        self.assertEqual(self.com_data(pagina, "f1_contador_nome_edicao").value, "10/30")
        for data, trecho in (("f1_info_tipo_edicao", "O tipo não muda depois de registrada."),
                             # P02 (10/12/2026): na parcelada, o texto da primeira fatura alterável.
                             ("f1_info_fatura_edicao", "A primeira fatura determina o início do parcelamento. Sua "
                                                       "alteração redistribui todas as parcelas, sem modificar a "
                                                       "data da compra."),
                             ("f1_info_valor_edicao", "nesta fatura"),
                             ("f1_info_data_da_compra", "não pode ser posterior a hoje"),
                             ("f1_info_categoria", "categoria da superconta")):
            self.assertIn(trecho, self.com_data(pagina, data).tooltip, data)
        primeira = self.com_data(pagina, "f1_primeira_fatura_edicao")  # P02: "i" + lápis, como o valor
        self.assertEqual([c.data for c in primeira.suffix_icon.controls],
                         ["f1_info_fatura_edicao", "f1_alterar_primeira_fatura"])

    def test_editar_superconta_contadores_dentro_e_is(self):
        pagina = self.abrir()
        self.ir_para_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_editar_superconta"))
        self.sem_ajuda_nem_contador_embaixo(self.campos_de_texto(pagina), "editar superconta")
        self.assertEqual(self.com_data(pagina, "f1_contador_nome_superconta").value, "16/30")  # "Cartão do Nubank"
        self.assertEqual(self.com_data(pagina, "f1_contador_descricao_superconta").value, "17/250")
        self.assertEqual(self.com_data(pagina, "f1_info_valor_superconta").tooltip, "Só a fatura de setembro de 2026.")
        self.assertEqual(self.com_data(pagina, "f1_info_vencimento_superconta").tooltip,
                         "Vale para esta fatura e as seguintes sem pagamentos registrados.")
        # O aviso do total (validação/prévia financeira) continua visível no resumo.
        self.digitar(pagina, self.com_data(pagina, "f1_valor_edicao_superconta"), "10,00")
        self.assertTrue(self.por_data(pagina, "f1_nota_resumo_edicao").visible)

    def test_descricao_do_pagamento_com_contador_dentro(self):
        pagina = self.abrir()
        self.ir_para_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_pagamento_parcial"))
        campo = self.por_data(pagina, "f1_descricao_pagamento", raiz=self.dialogo(pagina))
        self.assertIsNone(campo.counter)
        self.assertEqual(campo.suffix_icon.content.data, "f1_contador_descricao_pagamento")
        self.assertEqual(campo.suffix_icon.content.value, "0/30")

    def test_o_i_tem_nome_acessivel_mostra_o_texto_e_nao_mexe_no_campo(self):
        pagina = self.abrir()
        self.abrir_formulario(pagina)
        fatura = self.por_data(pagina, "f1_primeira_fatura")
        antes = fatura.value
        for data in ("f1_info_fatura", "f1_info_categoria", "f1_info_data_da_compra"):
            botao = self.com_data(pagina, data)
            self.assertIsInstance(botao, ft.IconButton)          # focável por Tab; Enter/Espaço acionam
            self.assertTrue(botao.icon.semantics_label.startswith("Sobre "))  # nome para leitor de tela
            abertos = len(pagina.dialogos)
            self.clicar(pagina, botao)
            aviso = pagina.dialogos[-1]
            self.assertIsInstance(aviso, ft.SnackBar, data)      # o aviso curto, não o seletor do campo
            self.assertEqual(aviso.content.value, botao.tooltip)
            self.assertEqual(len(pagina.dialogos), abertos + 1)
        self.assertEqual(fatura.value, antes)
        self.assertEqual(self.por_data(pagina, "f1_categoria_compra").value, "")


class TestObservacao10DataDaCompra(Base):
    def test_calendario_vai_ate_hoje(self):
        pagina = self.abrir()
        self.abrir_formulario(pagina)
        seletor = [o for o in pagina.overlay if isinstance(o, ft.DatePicker)][-1]
        self.assertEqual(seletor.last_date.date() if isinstance(seletor.last_date, datetime) else seletor.last_date,
                         main.date.today())  # a data do app (fixa nos testes de tela)

    def salvar_com_data(self, modo, dia, nome):
        pagina = self.abrir()
        self.abrir_formulario(pagina, modo)
        self.campo(pagina, "Nome da compra").value = nome
        self.digitar(pagina, self.por_data(pagina, "f1_valor_compra"), "20,00")
        self.escolher_data_da_compra(pagina, dia)
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        return pagina

    def test_futura_recusada_e_hoje_ou_antes_aceitas_nos_dois_modos(self):
        hoje = main.date.today()  # a data do app (fixa nos testes de tela)
        for modo in ("adicionar", "detalhar"):
            for dia, aceita in ((hoje + timedelta(days=1), False), (hoje + timedelta(days=40), False),
                                (hoje, True), (hoje - timedelta(days=1), True), (date(2026, 8, 15), True)):
                with self.subTest(modo=modo, dia=dia):
                    nome = f"Compra {modo[:3]} {dia.isoformat()}"
                    pagina = self.salvar_com_data(modo, dia, nome)
                    gravadas = self.consultar("SELECT COUNT(*) FROM contas WHERE nome = ?", (nome,))[0][0]
                    self.assertEqual(gravadas, 1 if aceita else 0)
                    if not aceita:
                        self.assertIn(f"A data da compra não pode ser posterior a hoje ({hoje:%d/%m/%Y}).",
                                      self.textos(pagina))
                    self.tearDown()
                    self.setUp()

    def test_compra_de_um_mes_na_fatura_de_outro(self):
        """Agosto na fatura de setembro: a data não é comparada com o mês da fatura."""
        self.salvar_com_data("adicionar", date(2026, 8, 15), "Compra de agosto")
        compra = [l for l in supercontas.obter_fatura(self.sc, "2026-09")["lancamentos"]
                  if l["nome"] == "Compra de agosto"][0]
        self.assertEqual(compra["data_compra"], "2026-08-15")

    def test_editar_compra(self):
        hoje = main.date.today()
        pagina = self.abrir()
        self.abrir_edicao(pagina, self.mercado)
        self.escolher_data_da_compra(pagina, hoje + timedelta(days=3))
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_edicao_compra"))
        self.assertIn(f"A data da compra não pode ser posterior a hoje ({hoje:%d/%m/%Y}).", self.textos(pagina))
        self.assertEqual(supercontas.obter_lancamento(self.mercado)["data_compra"], "2026-09-05")
        self.escolher_data_da_compra(pagina, hoje)
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_edicao_compra"))
        self.assertEqual(supercontas.obter_lancamento(self.mercado)["data_compra"], hoje.isoformat())

    def test_registro_antigo_com_data_futura_e_preservado(self):
        """Um registro já gravado depois de hoje (ex.: antes desta regra) não é alterado; a edição de
        outro campo salva; trocar para outra data futura é recusado."""
        self.abrir()
        futura = (date.today() + timedelta(days=20)).isoformat()
        conexao = db.conectar()
        try:
            conexao.execute("UPDATE f1_lancamentos SET data_compra = ? WHERE conta_id = ?", (futura, self.mercado))
            conexao.commit()
        finally:
            conexao.close()
        supercontas.editar_lancamento(self.mercado, "somente", "Mercado", 400.0, self.cat["Moradia"], None,
                                      data_compra=futura)  # a mesma data: aceita, nada muda
        with self.assertRaises(supercontas.DataDaCompraFuturaError):
            supercontas.editar_lancamento(self.mercado, "somente", "Mercado", 400.0, self.cat["Moradia"], None,
                                          data_compra=(date.today() + timedelta(days=21)).isoformat())
        self.assertEqual(supercontas.obter_lancamento(self.mercado)["data_compra"], futura)

    def test_registro_antigo_na_tela(self):
        pagina = self.abrir()
        futura = (date.today() + timedelta(days=20)).isoformat()
        conexao = db.conectar()
        try:
            conexao.execute("UPDATE f1_lancamentos SET data_compra = ? WHERE conta_id = ?", (futura, self.mercado))
            conexao.commit()
        finally:
            conexao.close()
        self.abrir_edicao(pagina, self.mercado)
        self.digitar(pagina, self.com_data(pagina, "f1_nome_edicao_compra"), "Mercado do mês")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_edicao_compra"))
        l = supercontas.obter_lancamento(self.mercado)
        self.assertEqual((l["nome"], l["data_compra"]), ("Mercado do mês", futura))

    def test_banco_recusa_data_futura_na_criacao(self):
        self.abrir()
        # F1 À Vista (E4): a regra usa o relógio do app (db.date, o mesmo de obter_fatura) -- o "hoje" do teste.
        hoje = db.date.today()
        with self.assertRaises(supercontas.DataDaCompraFuturaError):
            supercontas.adicionar_compra(self.sc, "Futura", 10.0, "unica", "2026-09",
                                         data_compra=(hoje + timedelta(days=1)).isoformat())
        supercontas.adicionar_compra(self.sc, "Hoje", 10.0, "unica", "2026-09", data_compra=hoje.isoformat())


class TestObservacao11EditarCompra(Base):
    def ordem(self, pagina):
        grade = self.por_data(pagina, "f1_grade_editar_compra")
        saida = []
        for celula in grade.controls:
            rotulo = next((c.label for c, _ in percorrer_com_fundo(celula, "#000000")
                           if isinstance(c, (ft.TextField, ft.Dropdown)) and c.label), None)
            saida.append((rotulo or celula.content.data, "m" if celula.col == MEIA else celula.col))
        return saida

    def test_disposicao_nos_tres_tipos(self):
        for conta, valor, primeira in (("mercado", "Valor da compra", "Fatura de destino"),
                                       ("tv", "Valor total da compra", "Primeira fatura do parcelamento"),
                                       ("streaming", "Valor por mês", "Primeira fatura da recorrência")):
            with self.subTest(conta=conta):
                pagina = self.abrir()
                self.abrir_edicao(pagina, getattr(self, conta))
                self.assertEqual(self.ordem(pagina), [
                    ("Nome da compra", "m"), ("Categoria", "m"), (valor, "m"), ("Tipo da compra", "m"),
                    ("Data da compra (opcional)", "m"), (primeira, "m"), ("Descrição (opcional)", 12),
                    ("f1_resumo_edicao_compra", 12)])
                self.assertTrue(self.por_data(pagina, "f1_tipo_compra_edicao").read_only)  # o tipo não muda
                self.tearDown()
                self.setUp()

    def test_edicao_continua_gravando_como_antes(self):
        pagina = self.abrir()
        self.abrir_edicao(pagina, self.mercado)
        self.digitar(pagina, self.com_data(pagina, "f1_valor_edicao_compra"), "450,00")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_edicao_compra"))
        self.assertEqual(supercontas.obter_lancamento(self.mercado)["valor"], 450.0)


class TestObservacao12Avatar(Base):
    def avatar_de_inicio(self, pagina):
        linha = next(c for c in self.todos(pagina) if isinstance(c, ft.Container)
                     and c.data in ("linha_conta", "linha_conta_empilhada")
                     and any(isinstance(t, ft.Text) and t.value == "Cartão do Nubank"
                             for t, _ in percorrer_com_fundo(c, "#000000")))
        return next(c for c, _ in percorrer_com_fundo(linha, "#000000")
                    if getattr(c, "data", None) in ("avatar_categoria", "avatar_sem_categoria"))

    @staticmethod
    def identidade(avatar):
        conteudo = avatar.content
        while isinstance(conteudo, ft.Semantics) or (isinstance(conteudo, ft.Container) and conteudo.content):
            conteudo = conteudo.content
        return (avatar.data, avatar.bgcolor,
                tuple(avatar.gradient.colors) if avatar.gradient else None,
                getattr(conteudo, "value", None), getattr(conteudo, "icon", None), getattr(conteudo, "color", None))

    def conferir(self, pagina):
        inicio = self.identidade(self.avatar_de_inicio(pagina))
        self.abrir_detalhes(pagina)
        detalhes = self.por_data(pagina, "f1_avatar_superconta").content
        self.assertEqual(detalhes.width, 64)
        self.assertEqual(self.identidade(detalhes), inicio)
        return inicio

    def test_mesmo_avatar_nos_dois_temas(self):
        for escuro in (False, True):
            with self.subTest(escuro=escuro):
                pagina = self.abrir(escuro=escuro)
                identidade = self.conferir(pagina)
                self.assertEqual(identidade[0], "avatar_categoria")
                self.tearDown()
                self.setUp()

    def test_outras_categorias_e_sem_categoria(self):
        # E2 (D03): a categoria da superconta não se escolhe mais. Uma superconta legada com outra
        # categoria ou sem nenhuma (gravada direto) volta à "Cartão de crédito" ao abrir o app, e Início
        # mostra o avatar dela.
        for categoria in ("Lazer", "Mercado", None):
            with self.subTest(categoria=categoria):
                self.abrir()  # popula a superconta (com a categoria Cartão de crédito)
                self.executar("UPDATE f1_supercontas SET categoria_id = ? WHERE id = ?",
                              (self.cat[categoria] if categoria else None, self.sc))
                pagina, _ = self.abrir_app()
                self.entrar(pagina, "bia@sino.com", "senha5678")
                identidade = self.conferir(pagina)
                self.assertEqual(identidade[0], "avatar_categoria")
                self.assertEqual(supercontas.obter_superconta(self.sc)["categoria_id"], self.cat["Cartão de crédito"])
                self.tearDown()
                self.setUp()


if __name__ == "__main__":
    unittest.main()
