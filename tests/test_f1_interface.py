"""
F1 EXPERIMENTAL (B5) — interfaces das supercontas sobre a Sino 6.11.

Telas reais (página falsa sobre banco temporário): Nova conta com Conta comum /
Superconta, Detalhes da superconta (navegação entre faturas, cartões, compras
relacionadas, resumo, parcelas futuras, pagamentos), Editar superconta,
Registrar compra (tipo, primeira fatura, prévia das parcelas, excedente),
Editar compra (novo total da parcelada, escopo), exclusões com os escopos
aprovados, integração com Início e legibilidade das telas novas nos dois temas
(mesmo verificador da Sino 6.11). Pagamentos da fatura: só pelas funções da
F1 (B3).
"""

import unittest
from datetime import datetime
from unittest import mock

from apoio_banco import db
from test_legibilidade_temas import TesteDeLegibilidade, percorrer_com_fundo
from test_sessao_tema import CLARO, ESCURO, ft
from test_tela_principal import Evento

import pagamentos
import supercontas
from test_f1_supercontas import criar_lancamento_prototipo  # noqa: E402  (F1-07)


def normalizar(texto):
    # U+2060 (Compras futuras, 06/11): mantém mês/ano juntos na quebra de linha; invisível.
    return (texto or "").replace(" ", " ").replace("\u2060", "")


class TesteF1Interface(TesteDeLegibilidade):
    def popular_f1(self, usuario):
        db.inicializar_categorias_padrao(usuario)
        self.cat = {c["nome"]: c["id"] for c in db.listar_categorias(usuario)}
        supercontas.garantir_tabelas()
        self.sc = supercontas.criar_superconta(usuario, "Cartão do Nubank", 800.0, "2026-09-20",
                                               descricao="Gastos do cartão.")  # E2: "Cartão de crédito" automática
        self.mercado = criar_lancamento_prototipo(self.sc, "Mercado", 400.0, "unica", "2026-09",
                                                    categoria_id=self.cat["Moradia"], data_compra="2026-09-05")
        self.tv = criar_lancamento_prototipo(self.sc, "TV", 300.0, "parcelada", "2026-09",
                                               categoria_id=self.cat["Lazer"], parcelas=3)
        self.streaming = criar_lancamento_prototipo(self.sc, "Assinaturas", 40.0, "mensal", "2026-09",
                                                      categoria_id=self.cat["Assinaturas"])
        db.criar_conta_unica(usuario, "Luz", 120.0, "2026-09-25", categoria_id=self.cat["Moradia"])

    def abrir(self, escuro=False):
        usuario, email, senha = (self.ana, "ana@sino.com", "senha1234") if escuro else (self.bia, "bia@sino.com", "senha5678")
        self.usuario = usuario
        self.popular_f1(usuario)
        pagina, _ = self.abrir_app()
        self.entrar(pagina, email, senha)
        return pagina

    # ---------------------------------------------------------------- auxiliares
    def por_data(self, pagina, data, raiz=None):
        controles = self.todos(pagina) if raiz is None else [c for c, _ in percorrer_com_fundo(raiz, "#000000")]
        return next((c for c in controles if getattr(c, "data", None) == data), None)

    def textos(self, pagina, raiz=None):
        raizes = list(pagina.controls) if raiz is None else [raiz]
        saida = []
        for r in raizes:
            for c, _ in percorrer_com_fundo(r, "#000000"):
                if isinstance(c, ft.Text):
                    saida.append(normalizar(c.value) if c.value else
                                 "".join(normalizar(s.text) for s in (c.spans or [])))
                elif isinstance(c, ft.TextField):
                    saida.append(normalizar(c.value))
        return saida

    def dialogo(self, pagina):
        return next(d for d in reversed(pagina.dialogos) if d.open)

    def botao_no_dialogo(self, pagina, rotulo):
        return self.botao(pagina, rotulo, raiz=self.dialogo(pagina))

    def campo(self, pagina, rotulo):
        return next(c for c in self.todos(pagina) if isinstance(c, (ft.TextField, ft.Dropdown)) and c.label == rotulo)

    def escolher(self, pagina, dropdown, valor):
        dropdown.value = valor
        dropdown.on_select(Evento(pagina, dropdown))

    def digitar(self, pagina, campo, valor):
        campo.value = valor
        if campo.on_change:
            campo.on_change(Evento(pagina, campo))

    def escolher_data(self, pagina, data, indice=-1):
        seletor = [o for o in pagina.overlay if isinstance(o, ft.DatePicker)][indice]
        seletor.value = datetime(*data)
        seletor.on_change(Evento(pagina, seletor))

    def abrir_detalhes(self, pagina):
        # 6.13: em janela estreita a linha de Início fica empilhada (conteúdo em coluna); procura as duas.
        linha = next(c for c in self.todos(pagina) if isinstance(c, ft.Container)
                     and c.data in ("linha_conta", "linha_conta_empilhada")
                     and any(isinstance(t, ft.Text) and t.value == "Cartão do Nubank" for t, _ in
                             percorrer_com_fundo(c, "#000000")))
        self.clicar(pagina, linha)
        self.assertIsNotNone(self.por_data(pagina, "f1_tela_detalhes_superconta"))

    def item_de_menu(self, pagina, data, rotulo):
        menu = self.por_data(pagina, data)
        return next(i for i in menu.items if i.content == rotulo)

    def registros_de_pagamento(self):
        return self.consultar("SELECT COUNT(*) FROM pp_pagamentos")[0][0]

    def configurar_tipo(self, pagina, tipo, parcelas=None):
        # Etapa 1 sobre a 6.13.1: Adicionar/Detalhar compra no padrão da Nova conta da 6.13 -- o tipo
        # é um cartão do formulário e a quantidade de parcelas é digitada (sem o diálogo do protótipo).
        self.clicar(pagina, self.por_data(pagina, f"f1_tipo_compra_{tipo}"))
        if parcelas:
            self.digitar(pagina, self.por_data(pagina, "f1_numero_de_parcelas"), str(parcelas))


class TestInicioEDetalhes(TesteF1Interface):
    def test_inicio_mostra_a_fatura_como_superconta_e_abre_os_detalhes(self):
        pagina = self.abrir()
        linhas = [c for c in self.todos(pagina) if isinstance(c, ft.Container) and c.data == "linha_conta"]
        textos = [" ".join(self.textos(pagina, l)) for l in linhas]
        self.assertTrue(any("Cartão do Nubank" in t and "Superconta" in t for t in textos))
        self.assertFalse(any(t.startswith("Mercado") or t.startswith("TV ") for t in textos))  # compras não aparecem
        self.abrir_detalhes(pagina)
        self.assertEqual(self.por_data(pagina, "f1_competencia").value, "Fatura de setembro de 2026")

    def test_cartoes_resumo_e_compras(self):
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        textos = self.textos(pagina)
        # Sino 6.16: o card "Total pago" deu lugar ao "Fechamento"; o total pago continua no cabeçalho
        # de "Pagamentos registrados".
        for rotulo in ("Valor total da fatura", "Saldo devedor", "Fechamento", "Vencimento", "Categoria",
                       "Compras futuras", "Descrição", "Compras relacionadas", "Pagamentos registrados",
                       "Total pago: R$ 0,00", "Valor detalhado das compras", "Total da fatura"):
            self.assertIn(rotulo, textos)
        self.assertNotIn("Total pago", textos)
        # 06/11 (Compras futuras): um cartão só, com a quantidade de compras distintas
        # (TV parcelada + Streaming recorrente) e sem valores.
        self.assertNotIn("Parcelas futuras", textos)
        self.assertNotIn("Recorrências futuras", textos)
        self.assertEqual(self.textos(pagina, self.por_data(pagina, "f1_compras_futuras")),
                         ["Compras futuras", "2 compras futuras"])
        # 06/11 (30/30/30/10): o tipo saiu da lista.
        self.assertNotIn("Recorrente mensal", textos)
        self.assertIn("3 compras detalhadas", textos)  # 06/11: contador "N compras detalhadas"
        resumo = self.textos(pagina, self.por_data(pagina, "f1_resumo_fatura"))
        self.assertEqual([t for t in resumo if t.startswith("R$")], ["R$ 540,00", "R$ 260,00", "R$ 800,00"])
        for data in (f"f1_compra_{self.mercado}", f"f1_compra_{self.tv}", "f1_linha_nao_detalhado"):
            self.assertIsNotNone(self.por_data(pagina, data), data)
        self.assertIn("Compras não detalhadas", textos)  # antes "+ Cartão do Nubank" (05/11)
        self.assertNotIn("+ Cartão do Nubank (não detalhado)", textos)
        # 05/11: a coluna "Tipo de conta" mostra só o tipo (a data da compra não aparece na lista).
        self.assertEqual(self.textos(pagina, self.por_data(pagina, f"f1_compra_{self.mercado}")),
                         ["🏠", "Mercado", "Moradia", "R$", "400,00"])  # 6.13 (E1): ícone de Moradia  # 06/11: 30/30/30/10, sem a coluna Tipo
        self.assertNotIn("Parcelada · 1/3", self.textos(pagina, self.por_data(pagina, f"f1_compra_{self.tv}")))

    def test_compras_futuras_visivel_com_zero(self):
        pagina = self.abrir()
        supercontas.criar_superconta(self.usuario, "Cartão Inter", 50.0, "2026-09-10")
        self.ir_para_inicio(pagina)
        self.abrir_linha(pagina, "Cartão Inter")
        self.assertIn("0 compras futuras", self.textos(pagina))
        self.clicar(pagina, self.por_data(pagina, "f1_ver_compras_futuras"))
        self.assertIn("Não há compras futuras depois desta fatura.", self.textos(pagina, self.dialogo(pagina)))

    def test_lupa_das_compras_futuras(self):
        # 06/11: uma linha por compra, com a PRÓXIMA parcela/ocorrência (não todas).
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_ver_compras_futuras"))
        dialogo = self.dialogo(pagina)
        self.assertEqual(dialogo.data, "f1_dialogo_compras_futuras")
        textos = self.textos(pagina, dialogo)
        self.assertIn("Parcelada · 2/3 · outubro/2026", textos)
        self.assertFalse([t for t in textos if t.startswith("Parcelada · 3/3")])
        self.assertEqual(textos.count("TV"), 1)
        self.assertIn("Recorrente mensal · sem término · outubro/2026", textos)

    def test_navegacao_entre_faturas(self):
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
        self.assertEqual(self.por_data(pagina, "f1_competencia").value, "Fatura de outubro de 2026")
        self.assertIn("Estimativa: soma das compras previstas", self.textos(pagina))
        self.assertEqual(self.por_data(pagina, "f1_total_da_fatura").value, "R$ 140,00")
        self.clicar(pagina, self.por_data(pagina, "f1_fatura_anterior"))
        self.assertEqual(self.por_data(pagina, "f1_competencia").value, "Fatura de setembro de 2026")
        # F1 À Vista, E3 (D08): a navegação começa na competência inicial (antes: ia a agosto, sem fatura).
        self.assertTrue(self.por_data(pagina, "f1_fatura_anterior").disabled)
        self.clicar(pagina, self.por_data(pagina, "f1_fatura_anterior"))
        self.assertEqual(self.por_data(pagina, "f1_competencia").value, "Fatura de setembro de 2026")
        self.assertIsNotNone(self.por_data(pagina, "f1_adicionar_compra"))

    def test_navegar_em_inicio_gera_as_compras_recorrentes(self):
        pagina = self.abrir()
        proximo = self.por_data(pagina, "proximo_mes")
        for _ in range(16):   # setembro/2026 -> janeiro/2028, além do horizonte inicial das séries
            self.clicar(pagina, self.por_data(pagina, "proximo_mes"))
        self.assertIsNotNone(proximo)
        self.assertIn("2028-01", supercontas.competencias_com_fatura(self.sc))
        self.abrir_linha(pagina, "Cartão do Nubank")
        self.assertEqual(self.por_data(pagina, "f1_competencia").value, "Fatura de janeiro de 2028")
        self.assertEqual(self.por_data(pagina, "f1_total_da_fatura").value, "R$ 40,00")

    def test_janela_estreita(self):
        pagina = self.abrir()
        pagina.width = 380
        self.abrir_detalhes(pagina)
        self.assertIsNotNone(self.por_data(pagina, f"f1_compra_{self.mercado}"))
        self.assertIn("Compras relacionadas", self.textos(pagina))


class TestPagamentosNosDetalhes(TesteF1Interface):
    def test_pagamento_parcial_passa_pela_f1(self):
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        with mock.patch.object(supercontas, "registrar_pagamento_da_fatura",
                               wraps=supercontas.registrar_pagamento_da_fatura) as f1:
            self.clicar(pagina, self.por_data(pagina, "f1_pagamento_parcial"))
            campo = next(c for c, _ in percorrer_com_fundo(self.dialogo(pagina), "#000000")
                         if isinstance(c, ft.TextField) and c.label == "Valor a pagar")
            campo.value = "300,00"
            self.clicar(pagina, self.botao_no_dialogo(pagina, "Registrar pagamento"))
        f1.assert_called_once()
        self.assertEqual(self.registros_de_pagamento(), 1)
        self.assertEqual(supercontas.obter_fatura(self.sc, "2026-09")["saldo_devedor"], 500.0)

    def test_marcar_como_paga_com_parcial_confirma_o_saldo_e_mostra_o_check(self):
        pagina = self.abrir()
        supercontas.registrar_pagamento_da_fatura(self.sc, "2026-09", 30000)
        self.abrir_detalhes(pagina)
        self.assertIsNone(next((c for c in self.todos(pagina) if isinstance(c, ft.Icon)
                                and c.semantics_label == "Quitada nesta fatura"), None))
        self.clicar(pagina, self.por_data(pagina, "f1_marcar_como_paga"))
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Pagar R$ 500,00"))
        f = supercontas.obter_fatura(self.sc, "2026-09")
        self.assertEqual((f["status"], f["total_pago"]), ("pago", 800.0))
        marcas = [c for c in self.todos(pagina) if isinstance(c, ft.Icon) and c.semantics_label == "Quitada nesta fatura"]
        self.assertEqual(len(marcas), 3)  # as três compras; "+ superconta" não leva ✓
        self.assertIsNotNone(self.botao(pagina, "Desmarcar como paga"))

    def test_compras_acima_do_total_bloqueiam_a_quitacao_e_o_total_se_revisa_em_editar_superconta(self):
        # D4 (7.2/7.3; substitui "Acrescentar a diferença ao total").
        pagina = self.abrir()
        criar_lancamento_prototipo(self.sc, "Show", 300.0, "unica", "2026-09")  # 840 > 800 (só por geração)
        self.abrir_detalhes(pagina)
        aviso = self.por_data(pagina, "f1_aviso_conciliacao")
        self.assertIn("pagamentos parciais menores que o saldo continuam possíveis", " ".join(self.textos(pagina, aviso)))
        self.assertIsNone(self.botao(pagina, "Acrescentar a diferença ao total"))
        self.clicar(pagina, self.por_data(pagina, "f1_marcar_como_paga"))
        self.assertEqual(self.dialogo(pagina).title.value, "Compras acima do total")
        self.fechar_dialogos(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_pagamento_parcial"))  # parcial: até o saldo - R$ 0,01
        campo = next(c for c, _ in percorrer_com_fundo(self.dialogo(pagina), "#000000")
                     if isinstance(c, ft.TextField) and c.label == "Valor a pagar")
        self.assertEqual(campo.helper, "Valor máximo: R$ 799,99 (há compras acima do total informado)")
        self.fechar_dialogos(pagina)
        self.assertEqual(self.registros_de_pagamento(), 0)
        self.clicar(pagina, self.por_data(pagina, "f1_editar_total_excedente"))
        self.assertIsNotNone(self.por_data(pagina, "f1_valor_edicao_superconta"))  # Editar superconta
        self.assertEqual(supercontas.obter_fatura(self.sc, "2026-09")["total"], 800.0)  # nada mudou sozinho

    def test_acao_rapida_de_inicio_usa_a_f1(self):
        pagina = self.abrir()
        botao = next(c for c in self.todos(pagina) if isinstance(c, ft.IconButton)
                     and getattr(c.icon, "semantics_label", "").startswith("Marcar Cartão do Nubank"))
        with mock.patch.object(supercontas, "marcar_fatura_como_paga",
                               wraps=supercontas.marcar_fatura_como_paga) as f1:
            self.clicar(pagina, botao)
            # 05/11: o formulário "Marcar fatura como paga" (com a descrição opcional) antes de gravar.
            self.assertEqual(self.dialogo(pagina).data, "f1_dialogo_pagamento_integral")
            f1.assert_not_called()
            self.clicar(pagina, self.botao_no_dialogo(pagina, "Pagar R$ 800,00"))
        f1.assert_called_once_with(self.sc, "2026-09", descricao="")
        self.assertEqual(supercontas.obter_fatura(self.sc, "2026-09")["status"], "pago")

    def test_acao_rapida_com_conciliacao_pendente_so_avisa(self):
        pagina = self.abrir()
        criar_lancamento_prototipo(self.sc, "Show", 300.0, "unica", "2026-09")
        self.ir_para_inicio(pagina)
        botao = next(c for c in self.todos(pagina) if isinstance(c, ft.IconButton)
                     and getattr(c.icon, "semantics_label", "").startswith("Marcar Cartão do Nubank"))
        self.clicar(pagina, botao)
        self.assertEqual(self.dialogo(pagina).title.value, "Compras acima do total")  # D4 (7.3)
        self.assertEqual(self.registros_de_pagamento(), 0)


class TestNovaContaSuperconta(TesteF1Interface):
    """F1 sobre a 6.13.1: a Nova conta da 6.13 já tinha os cartões Conta comum | Superconta e os campos
    da Superconta (só visual); agora "Salvar superconta" e "Salvar e adicionar compra" gravam."""

    def abrir_nova_conta(self, pagina):
        self.clicar(pagina, next(c for c in self.todos(pagina) if getattr(c, "data", None) == "nova_conta"))

    def rodape(self, pagina):
        return [b.content for b in self.por_data(pagina, "rodape_nova_conta").content.controls[1].controls]

    def preencher(self, pagina):
        self.clicar(pagina, self.por_data(pagina, "modo_superconta"))
        self.clicar(pagina, self.por_data(pagina, "modalidade_credito"))  # F1 À Vista, E5: na Nova superconta, À vista vem escolhida
        self.campo(pagina, "Nome da superconta").value = "Cartão Inter"
        self.campo(pagina, "Valor total da fatura").value = "500,00"
        self.escolher_data(pagina, (2026, 10, 10))  # o calendário da Superconta é o último do overlay
        # E2 (D03): sem seletor de categoria; a "Cartão de crédito" é atribuída ao salvar.
        self.campo(pagina, "Descrição (opcional)").value = "Cartão PJ"

    def test_conta_comum_e_o_padrao_e_nada_muda(self):
        pagina = self.abrir()
        self.abrir_nova_conta(pagina)
        rotulos = {c.label for c in self.todos(pagina) if isinstance(c, (ft.TextField, ft.Dropdown))}
        self.assertTrue({"Nome da conta", "Valor da conta", "Data de vencimento", "Categoria",
                         "Descrição (opcional)"} <= rotulos)
        self.assertNotIn("Detalhamento da fatura", rotulos)
        self.assertEqual(self.rodape(pagina), ["Cancelar", "Salvar conta"])

    def test_superconta_troca_campos_e_rodape(self):
        pagina = self.abrir()
        self.abrir_nova_conta(pagina)
        self.clicar(pagina, self.por_data(pagina, "modo_superconta"))
        self.clicar(pagina, self.por_data(pagina, "modalidade_credito"))  # F1 À Vista, E5: na Nova superconta, À vista vem escolhida
        rotulos = {c.label for c in self.todos(pagina) if isinstance(c, (ft.TextField, ft.Dropdown))}
        self.assertTrue({"Nome da superconta", "Valor total da fatura", "Vencimento da fatura",
                         "Detalhamento da fatura", "Descrição (opcional)"} <= rotulos)
        # E2 (D03): a categoria vem da modalidade; AV03 (27/11/2026): visível só como campo fixo, nunca seletor.
        self.assertTrue(self.campo(pagina, "Categoria").read_only)
        self.assertFalse(any(isinstance(c, ft.Dropdown) and c.label == "Categoria" for c in self.todos(pagina)))
        self.assertEqual(self.campo(pagina, "Detalhamento da fatura").value, "Adicione suas compras depois de salvar.")
        self.assertIsNone(self.por_data(pagina, "superconta_em_desenvolvimento"))  # a faixa da 6.13 saiu
        self.assertEqual(self.rodape(pagina), ["Cancelar", "Salvar e adicionar compra", "Salvar superconta"])
        self.assertFalse(any(b.disabled for b in self.por_data(pagina, "rodape_nova_conta").content.controls[1].controls))
        self.clicar(pagina, self.por_data(pagina, "voltar_nova_superconta"))  # E5: Voltar da Nova superconta
        self.assertEqual(self.rodape(pagina), ["Cancelar", "Salvar conta"])

    def test_salvar_superconta_abre_os_detalhes(self):
        pagina = self.abrir()
        self.abrir_nova_conta(pagina)
        self.preencher(pagina)
        self.clicar(pagina, self.por_data(pagina, "salvar_superconta"))
        self.assertIsNotNone(self.por_data(pagina, "f1_tela_detalhes_superconta"))
        sc = self.consultar("SELECT id, nome, dia_vencimento, categoria_id, descricao FROM f1_supercontas "
                            "WHERE nome = 'Cartão Inter'")[0]
        self.assertEqual(sc[1:], ("Cartão Inter", 10, self.cat["Cartão de crédito"], "Cartão PJ"))
        self.assertEqual(self.por_data(pagina, "f1_competencia").value, "Fatura de outubro de 2026")
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM series_recorrencia WHERE nome = 'Cartão Inter'")[0][0], 0)

    def test_salvar_e_adicionar_compra_abre_o_formulario(self):
        pagina = self.abrir()
        self.abrir_nova_conta(pagina)
        self.preencher(pagina)
        self.clicar(pagina, self.por_data(pagina, "salvar_e_adicionar_compra"))
        self.assertIsNotNone(self.por_data(pagina, "f1_registrar_compra"))
        # O total acabou de ser informado: as compras o detalham (refinamento de 03/11).
        self.assertIn("Detalhar compra", self.textos(pagina))
        self.assertIsNotNone(self.por_data(pagina, "f1_aviso_detalhar"))

    def test_validacoes(self):
        pagina = self.abrir()
        self.abrir_nova_conta(pagina)
        self.clicar(pagina, self.por_data(pagina, "modo_superconta"))
        self.clicar(pagina, self.por_data(pagina, "modalidade_credito"))  # F1 À Vista, E5: na Nova superconta, À vista vem escolhida
        self.clicar(pagina, self.por_data(pagina, "salvar_superconta"))
        self.assertIn("Digite um nome para a superconta.", self.textos(pagina))
        self.campo(pagina, "Nome da superconta").value = "Inter"
        self.clicar(pagina, self.por_data(pagina, "salvar_superconta"))
        self.assertIn("Informe o valor total da fatura.", self.textos(pagina))
        self.campo(pagina, "Valor total da fatura").value = "10"
        self.clicar(pagina, self.por_data(pagina, "salvar_superconta"))
        self.assertIn("Escolha o vencimento da fatura.", self.textos(pagina))
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_supercontas")[0][0], 1)

class TestRegistrarCompra(TesteF1Interface):
    def abrir_formulario(self, pagina):
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_adicionar_compra"))
        self.assertIsNotNone(self.por_data(pagina, "f1_registrar_compra"))

    def test_campos_e_contexto(self):
        pagina = self.abrir()
        self.abrir_formulario(pagina)
        rotulos = {c.label for c in self.todos(pagina) if isinstance(c, (ft.TextField, ft.Dropdown))}
        self.assertTrue({"Nome da compra", "Valor da compra", "Data da compra (opcional)", "Categoria",
                         "Descrição (opcional)", "Fatura de destino"} <= rotulos)  # Etapa 1A: Única na abertura
        self.assertIsNotNone(self.por_data(pagina, "f1_tipo_compra"))  # 6.13.1: cartões de tipo no formulário
        self.assertNotIn("Data de vencimento", rotulos)  # sem vencimento próprio
        contexto = self.textos(pagina, self.por_data(pagina, "f1_contexto_compra"))
        self.assertTrue({"Cartão do Nubank", "20/09/2026", "R$ 800,00", "R$ 540,00"} <= set(contexto))
        # Etapa 1A (Observação 05): Única vem escolhida, então a fatura aparece desde a abertura (antes,
        # sem tipo, só a orientação do pedido de 03/11).
        self.assertIsNone(self.por_data(pagina, "f1_orientacao_primeira"))
        self.assertEqual(self.campo(pagina, "Fatura de destino").value, "Setembro de 2026")

    def test_parcelada_mostra_a_previa_e_grava_pelo_total(self):
        pagina = self.abrir()
        self.abrir_formulario(pagina)
        self.campo(pagina, "Nome da compra").value = "Notebook"
        self.configurar_tipo(pagina, "parcelada", 3)
        self.assertTrue(any(isinstance(c, ft.Icon) and c.semantics_label == "Selecionado" for c, _ in
                            percorrer_com_fundo(self.por_data(pagina, "f1_tipo_compra_parcelada"), "#000000")))
        self.assertEqual(self.por_data(pagina, "f1_numero_de_parcelas").value, "3")
        campo_valor = self.campo(pagina, "Valor total da compra")
        self.digitar(pagina, campo_valor, "100,00")
        previa = self.textos(pagina, self.por_data(pagina, "f1_previa_parcelas"))
        self.assertEqual([t for t in previa if t.startswith("R$")], ["R$ 33,34", "R$ 33,33", "R$ 33,33"])
        self.assertIn("Fatura de setembro de 2026", previa)
        self.assertIn("vence 20/09/2026", previa)
        self.assertIn("Fatura de novembro de 2026", previa)
        self.assertIn("vence 20/11/2026", previa)
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        # Adicionar compra: grava direto; cada parcela soma na sua fatura.
        self.assertIsNotNone(self.por_data(pagina, "f1_tela_detalhes_superconta"))
        self.assertEqual(supercontas.obter_fatura(self.sc, "2026-09")["total"], 833.34)
        valores = [v for (v,) in self.consultar(
            "SELECT valor FROM contas WHERE nome = 'Notebook' ORDER BY posicao")]
        self.assertEqual(valores, [33.34, 33.33, 33.33])

    def test_primeira_fatura_escolhida_pela_usuaria(self):
        pagina = self.abrir()
        self.abrir_formulario(pagina)
        self.campo(pagina, "Nome da compra").value = "Presente"
        self.campo(pagina, "Valor da compra").value = "60,00"
        self.configurar_tipo(pagina, "unica")
        campo = self.campo(pagina, "Fatura de destino")
        campo.on_click(Evento(pagina, campo))
        dialogo = self.dialogo(pagina)
        mes, ano = [c for c, _ in percorrer_com_fundo(dialogo, "#000000") if isinstance(c, ft.Dropdown)]
        mes.value, ano.value = "12", "2026"
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Confirmar"))
        self.assertEqual(self.campo(pagina, "Fatura de destino").value, "Dezembro de 2026")
        self.escolher_data(pagina, (2026, 9, 2))   # data da compra: só informativa
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        compra = [l for l in supercontas.obter_fatura(self.sc, "2026-12")["lancamentos"] if l["nome"] == "Presente"]
        self.assertEqual((compra[0]["valor"], compra[0]["data_compra"]), (60.0, "2026-09-02"))
        self.assertEqual(self.por_data(pagina, "f1_competencia").value, "Fatura de dezembro de 2026")

    def test_adicionar_soma_ao_total_sem_perguntar(self):
        pagina = self.abrir()
        self.abrir_formulario(pagina)
        self.assertIn("Adicionar compra", self.textos(pagina))
        self.assertIsNotNone(self.por_data(pagina, "f1_aviso_adicionar"))
        self.campo(pagina, "Nome da compra").value = "Viagem"
        self.campo(pagina, "Valor da compra").value = "300,00"
        self.configurar_tipo(pagina, "unica")
        self.assertIn("Compra nova: o total da fatura de setembro de 2026 passa de R$ 800,00 para R$ 1.100,00. "
                      "As compras não detalhadas continuam R$ 260,00.",
                      self.textos(pagina, self.por_data(pagina, "f1_efeito_na_fatura")))
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        self.assertFalse(any(d.open for d in pagina.dialogos))  # válida e inequívoca: sem pergunta
        self.assertIsNotNone(self.por_data(pagina, "f1_tela_detalhes_superconta"))
        f = supercontas.obter_fatura(self.sc, "2026-09")
        self.assertEqual((f["total"], f["detalhado"], f["nao_detalhado"], f["pendente_conciliacao"]),
                         (1100.0, 840.0, 260.0, False))

    def test_validacoes_nao_gravam(self):
        pagina = self.abrir()
        self.abrir_formulario(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        self.assertIn("Digite um nome para a compra.", self.textos(pagina))
        self.campo(pagina, "Nome da compra").value = "Chiclete"
        self.configurar_tipo(pagina, "parcelada", 3)
        self.campo(pagina, "Valor total da compra").value = "0,02"
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        self.assertIn("O valor total é pequeno demais para essa quantidade de parcelas.", self.textos(pagina))
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM contas WHERE nome = 'Chiclete'")[0][0], 0)


class TestEditarSupercontaECompra(TesteF1Interface):
    def test_editar_superconta(self):
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_editar_superconta"))
        self.assertIn("Editar superconta", self.textos(pagina))
        salvar = self.por_data(pagina, "f1_salvar_superconta")
        self.assertTrue(salvar.disabled)
        self.assertEqual(normalizar(self.campo(pagina, "Detalhamento da fatura").value),
                         "3 compras  •  Valor detalhado: R$ 540,00")
        seletor = [o for o in pagina.overlay if isinstance(o, ft.DatePicker)][-1]
        self.assertEqual((seletor.first_date.month, seletor.last_date.month, seletor.last_date.day), (9, 9, 30))
        campo_nome = self.campo(pagina, "Nome da superconta")
        self.digitar(pagina, campo_nome, "Nubank")
        self.digitar(pagina, self.campo(pagina, "Valor total da fatura"), "900,00")
        self.escolher_data(pagina, (2026, 9, 10))
        self.assertFalse(salvar.disabled)
        resumo = self.textos(pagina, self.por_data(pagina, "f1_resumo_edicao_superconta"))
        self.assertIn("R$ 360,00", resumo)    # não detalhado previsto: 900 - 540
        self.clicar(pagina, salvar)
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Entendi"))
        sc = supercontas.obter_superconta(self.sc)
        self.assertEqual((sc["nome"], sc["dia_vencimento"]), ("Nubank", 10))
        f = supercontas.obter_fatura(self.sc, "2026-09")
        self.assertEqual((f["total"], f["data_vencimento"]), (900.0, "2026-09-10"))
        self.assertEqual(supercontas.obter_fatura(self.sc, "2026-10")["total"], 140.0)   # total só da competência

    def test_editar_superconta_total_abaixo_das_compras_mostra_erro(self):
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_editar_superconta"))
        self.digitar(pagina, self.campo(pagina, "Valor total da fatura"), "500,00")
        self.assertIn("O total não pode ser menor que as compras desta fatura (R$ 540,00).",
                      self.textos(pagina, self.por_data(pagina, "f1_resumo_edicao_superconta")))
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_superconta"))
        self.assertIn("O total não pode ser menor que as compras desta fatura (R$ 540,00).", self.textos(pagina))
        self.assertEqual(supercontas.obter_fatura(self.sc, "2026-09")["total"], 800.0)

    def test_gerenciar_compras_volta_aos_detalhes(self):
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_editar_superconta"))
        self.clicar(pagina, self.por_data(pagina, "f1_gerenciar_compras"))
        self.assertIsNotNone(self.por_data(pagina, "f1_tela_detalhes_superconta"))

    def test_editar_compra_parcelada_novo_total_alternativa_a(self):
        pagina = self.abrir()
        supercontas.registrar_pagamento_da_fatura(self.sc, "2026-09", 10000)  # setembro protegido
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, f"f1_compra_{self.tv}"))
        self.assertIn("Editar compra", self.textos(pagina))
        campo = self.campo(pagina, "Valor total da compra")
        self.assertEqual(campo.value, "300,00")
        self.assertEqual(self.campo(pagina, "Tipo da compra").value, "Parcelada · Parcela 1 de 3")
        self.digitar(pagina, campo, "450,00")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_edicao_compra"))   # só o total: sem escopo
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Entendi"))
        serie = self.conta(self.tv)["serie_id"]
        valores = [v for (v,) in self.consultar("SELECT valor FROM contas WHERE serie_id = ? ORDER BY posicao", (serie,))]
        self.assertEqual(valores, [100.0, 175.0, 175.0])

    def test_editar_compra_recorrente_pergunta_o_escopo(self):
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, f"f1_compra_{self.streaming}"))
        self.digitar(pagina, self.campo(pagina, "Nome da compra"), "Streaming+")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_edicao_compra"))
        self.assertEqual(self.dialogo(pagina).data, "f1_dialogo_escopo_compra")
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Este mês em diante"))
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Entendi"))
        nomes = {l["nome"] for c in ("2026-09", "2026-10") for l in supercontas.obter_fatura(self.sc, c)["lancamentos"]
                 if l["serie_id"] == self.conta(self.streaming)["serie_id"]}
        self.assertEqual(nomes, {"Streaming+"})

    def test_editar_compra_sem_vencimento_proprio_e_sem_conversao(self):
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, f"f1_compra_{self.mercado}"))
        rotulos = {c.label for c in self.todos(pagina) if isinstance(c, (ft.TextField, ft.Dropdown))}
        self.assertNotIn("Data de vencimento", rotulos)
        self.assertNotIn("Recorrência", rotulos)
        self.assertTrue(self.campo(pagina, "Tipo da compra").read_only)
        self.assertFalse(any(isinstance(c, (ft.Button, ft.TextButton)) and "superconta" in str(c.content).lower()
                             for c in self.todos(pagina)))


class TestExclusoes(TesteF1Interface):
    def test_excluir_superconta_so_com_os_escopos_aprovados(self):
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))   # outubro
        self.clicar(pagina, self.por_data(pagina, "f1_excluir_superconta"))
        dialogo = self.dialogo(pagina)
        # F1 sobre a 6.13.1: outubro tem parcela da TV -- "Somente este mês" excluiria uma parcela sozinha
        # (F1-14): indisponível, com o motivo e a orientação (C3: recusa definitiva).
        self.assertEqual([a.content for a in dialogo.actions], ["Cancelar", "Este mês em diante"])
        self.assertIsNotNone(self.por_data(pagina, "f1_aviso_exclusao_pendente", raiz=dialogo))
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Este mês em diante"))
        self.assertEqual(supercontas.competencias_com_fatura(self.sc), ["2026-09"])

    def test_aviso_de_pagamentos_na_exclusao(self):
        pagina = self.abrir()
        supercontas.registrar_pagamento_da_fatura(self.sc, "2026-09", 1000)
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_excluir_superconta"))
        # D5 (13/11/2026): fatura com registros de pagamento no alcance -- recusa definitiva, com o motivo
        # e sem botão (antes: "pendente de autorização").
        dialogo = self.dialogo(pagina)
        for escopo in ("somente", "em_diante"):
            aviso = self.por_data(pagina, f"f1_aviso_exclusao_protegida_{escopo}", raiz=dialogo)
            self.assertIn("pagamentos registrados", " ".join(self.textos(pagina, aviso)))
        self.assertIsNone(self.por_data(pagina, "f1_aviso_exclusao_pendente", raiz=dialogo))
        self.assertEqual([a.content for a in dialogo.actions], ["Cancelar"])

    def test_excluir_compra_parcelada_pela_lixeira(self):
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, f"f1_excluir_compra_{self.tv}"))
        dialogo = self.dialogo(pagina)
        # Exclusão integral (10/12/2026). F1-14 continua: não há exclusão de uma parcela só.
        self.assertEqual(dialogo.data, "f1_dialogo_excluir_parcelada")
        self.assertEqual([a.content for a in dialogo.actions], ["Cancelar", "Excluir compra"])
        excluir = self.botao_no_dialogo(pagina, "Excluir compra")
        self.assertTrue(excluir.disabled)  # nenhuma opção pré-selecionada
        self.clicar(pagina, self.por_data(pagina, "f1_opcao_manter", raiz=dialogo))
        self.assertFalse(excluir.disabled)
        self.clicar(pagina, excluir)
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM contas WHERE nome = 'TV'")[0][0], 0)

    def test_linha_compras_nao_detalhadas_abre_direto_o_detalhamento(self):  # 05/11: sem diálogo intermediário
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_linha_nao_detalhado"))
        self.assertFalse(any(d.open for d in pagina.dialogos))
        self.assertIsNotNone(self.por_data(pagina, "f1_aviso_detalhar"))
        self.assertEqual(supercontas.obter_fatura(self.sc, "2026-09")["total"], 800.0)

    def test_detalhar_compra_nao_muda_o_total(self):
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_linha_nao_detalhado"))
        self.assertIsNotNone(self.por_data(pagina, "f1_aviso_detalhar"))
        # Sino 6.16 (AC06): painel com Fechamento | Vencimento e Valor total | Valor detalhado; as compras não
        # detalhadas que o Detalhar usa aparecem no efeito na fatura.
        contexto = self.textos(pagina, self.por_data(pagina, "f1_contexto_compra"))
        detalhado = f"R$ {supercontas.obter_fatura(self.sc, '2026-09')['detalhado']:.2f}".replace(".", ",")
        self.assertTrue({"Valor total", "R$ 800,00", "Valor detalhado", detalhado} <= set(contexto))
        self.campo(pagina, "Nome da compra").value = "Feira"
        self.digitar(pagina, self.campo(pagina, "Valor da compra"), "200,00")
        self.configurar_tipo(pagina, "unica")
        self.assertIn("Usa R$ 200,00 das compras não detalhadas (R$ 260,00). O total da fatura continua R$ 800,00.",
                      self.textos(pagina, self.por_data(pagina, "f1_efeito_na_fatura")))
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        self.assertFalse(any(d.open for d in pagina.dialogos))
        self.assertIsNotNone(self.por_data(pagina, "f1_tela_detalhes_superconta"))  # direto aos Detalhes
        f = supercontas.obter_fatura(self.sc, "2026-09")
        self.assertEqual((f["total"], f["detalhado"], f["nao_detalhado"]), (800.0, 740.0, 60.0))

    def test_sem_valor_nao_detalhado_nao_oferece_detalhar(self):
        pagina = self.abrir()
        criar_lancamento_prototipo(self.sc, "Show", 260.0, "unica", "2026-09")  # 800 / 800 / 0
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_acoes_nao_detalhado"))
        dialogo = self.dialogo(pagina)
        self.assertEqual(dialogo.data, "f1_dialogo_sem_nao_detalhado")
        self.assertEqual([a.content for a in dialogo.actions], ["Fechar", "Adicionar compra"])
        self.assertIn("Para registrar uma despesa nova, use Adicionar compra.", self.textos(pagina, dialogo))
        self.assertIsNone(self.por_data(pagina, "f1_aviso_detalhar"))  # o formulário de detalhar não abre


# ======================================================================
#  Refinamento da B5 (03/11/2026)
# ======================================================================
class TestRefinamentoTipoDaCompra(TesteF1Interface):
    def abrir_formulario(self, pagina):
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_adicionar_compra"))

    def test_parcelada_no_formulario_com_estimativa_e_previa(self):
        """6.13.1: o diálogo de tipo do protótipo virou cartões + campos (padrão da Nova conta da 6.13);
        valor, quantidade, valor por parcela estimado e prévia continuam sincronizados."""
        pagina = self.abrir()
        self.abrir_formulario(pagina)
        self.digitar(pagina, self.campo(pagina, "Valor da compra"), "400,00")
        self.clicar(pagina, self.por_data(pagina, "f1_tipo_compra_parcelada"))
        valor = self.campo(pagina, "Valor total da compra")
        self.assertEqual(valor.value, "400,00")
        quantidade = self.por_data(pagina, "f1_numero_de_parcelas")
        self.assertEqual(quantidade.label, "Quantidade de parcelas")
        self.digitar(pagina, quantidade, "2")
        self.assertEqual(self.por_data(pagina, "f1_valor_por_parcela").value, "R$ 200,00")
        previa = self.textos(pagina, self.por_data(pagina, "f1_previa_parcelas"))
        self.assertEqual([t for t in previa if t.startswith("R$")], ["R$ 200,00", "R$ 200,00"])
        for texto in ("Fatura de setembro de 2026", "vence 20/09/2026", "Fatura de outubro de 2026", "vence 20/10/2026"):
            self.assertIn(texto, previa)
        self.digitar(pagina, valor, "100,00")
        self.digitar(pagina, quantidade, "3")
        self.assertEqual(self.por_data(pagina, "f1_valor_por_parcela").value, "R$ 33,33 (1ª: R$ 33,34)")
        previa = self.textos(pagina, self.por_data(pagina, "f1_previa_parcelas"))
        self.assertEqual([t for t in previa if t.startswith("R$")], ["R$ 33,34", "R$ 33,33", "R$ 33,33"])
        self.assertEqual(self.campo(pagina, "Primeira fatura do parcelamento").value, "Setembro de 2026")

    def test_explicacao_e_exemplo_de_cada_tipo(self):
        pagina = self.abrir()
        self.abrir_formulario(pagina)
        # Etapa 1A (Observação 05): Única vem escolhida, com a faixa dela.
        self.assertEqual(self.textos(pagina, self.por_data(pagina, "f1_explicacao_tipo"))[0], "Compra única")
        esperado = {"unica": "Compra única", "parcelada": "Compra parcelada", "mensal": "Recorrência mensal",
                    "anual": "Recorrência anual"}
        for tipo, titulo in esperado.items():
            self.clicar(pagina, self.por_data(pagina, f"f1_tipo_compra_{tipo}"))
            textos = self.textos(pagina, self.por_data(pagina, "f1_explicacao_tipo"))
            self.assertEqual(textos[0], titulo)
            self.assertTrue(textos[2].startswith("Ex.:"), textos)
            cartao = self.por_data(pagina, f"f1_tipo_compra_{tipo}")
            self.assertIsInstance(cartao, ft.Button)                     # focável, como na Nova conta
            self.assertTrue(any(isinstance(c, ft.Icon) and c.semantics_label == "Selecionado"
                                for c, _ in percorrer_com_fundo(cartao, "#000000")))

    def test_recorrencia_com_termino_nao_vira_parcelamento(self):
        pagina = self.abrir()
        self.abrir_formulario(pagina)
        self.campo(pagina, "Nome da compra").value = "Academia"
        self.digitar(pagina, self.campo(pagina, "Valor da compra"), "100,00")
        self.clicar(pagina, self.por_data(pagina, "f1_tipo_compra_mensal"))
        self.assertEqual(self.por_data(pagina, "f1_termino_compra").value, "Sem data de término")
        self.clicar(pagina, self.por_data(pagina, "f1_termino_compra"))  # o campo abre o diálogo, como a seta
        dialogo = self.dialogo(pagina)
        self.assertEqual(dialogo.data, "f1_dialogo_termino_compra")
        switch = next(c for c, _ in percorrer_com_fundo(dialogo, "#000000") if isinstance(c, ft.Switch))
        switch.value = False
        switch.on_change(Evento(pagina, switch))
        mes, ano = [c for c, _ in percorrer_com_fundo(dialogo, "#000000")
                    if isinstance(c, ft.Dropdown) and c.label in ("Mês", "Ano")]
        self.escolher(pagina, mes, "12")
        self.escolher(pagina, ano, "2026")
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Confirmar"))
        self.assertEqual(self.por_data(pagina, "f1_termino_compra").value, "Até dezembro de 2026")
        previa = " ".join(self.textos(pagina, self.por_data(pagina, "f1_previa_parcelas")))
        self.assertIn("4 ocorrências", previa)
        self.assertIn("Soma no período: R$ 400,00", previa)
        self.assertIn("não um parcelamento", previa)
        self.assertIsNotNone(self.campo(pagina, "Valor por mês"))
        self.assertIsNotNone(self.campo(pagina, "Primeira fatura da recorrência"))
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        f = supercontas.obter_fatura(self.sc, "2026-09")
        academia = [l for l in f["lancamentos"] if l["nome"] == "Academia"][0]
        self.assertEqual((academia["tipo"], academia["data_termino"]), ("mensal", "2026-12"))
        linha = self.textos(pagina, self.por_data(pagina, f"f1_compra_{academia['id']}"))
        # 06/11 (30/30/30/10): o tipo saiu da lista; continua no formulário da compra.
        self.assertFalse([t for t in linha if t.startswith(("Parcelada", "Recorrente"))])
        self.clicar(pagina, self.por_data(pagina, f"f1_editar_compra_{academia['id']}"))
        self.assertTrue(self.campo(pagina, "Tipo da compra").value.startswith("Recorrência mensal"))
        self.assertEqual(f["parcelas_futuras"], 2)  # só as da TV: a academia não é parcela

    def test_valor_variavel_na_compra_recorrente(self):
        """F1-03 na tela: Tipo de valor (Fixo | Variável) nas recorrentes; a primeira com valor, as
        seguintes com "Valor pendente"."""
        pagina = self.abrir()
        self.abrir_formulario(pagina)
        self.campo(pagina, "Nome da compra").value = "Luz do sítio"
        self.clicar(pagina, self.por_data(pagina, "f1_tipo_compra_mensal"))
        self.clicar(pagina, self.por_data(pagina, "f1_comportamento_variavel"))  # Etapa 1A: peça da Nova conta
        self.digitar(pagina, self.campo(pagina, "Valor do primeiro mês"), "90,00")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        luz = [l for l in supercontas.obter_fatura(self.sc, "2026-10")["lancamentos"] if l["nome"] == "Luz do sítio"][0]
        self.assertTrue(luz["valor_pendente"])
        self.assertTrue(luz["variavel"])

    def test_unica_ja_vem_escolhida_e_salva_sem_tocar_no_cartao(self):
        """Etapa 1A (Observação 05): antes, sem tipo, o Salvar pedia "Escolha o tipo da compra"; agora a
        compra abre como Única, com os campos dela, e grava como única."""
        pagina = self.abrir()
        self.abrir_formulario(pagina)
        self.assertTrue(any(isinstance(c, ft.Icon) and c.semantics_label == "Selecionado" for c, _ in
                            percorrer_com_fundo(self.por_data(pagina, "f1_tipo_compra_unica"), "#000000")))
        self.assertEqual(self.campo(pagina, "Fatura de destino").value, "Setembro de 2026")
        self.campo(pagina, "Nome da compra").value = "Pão"
        self.campo(pagina, "Valor da compra").value = "10,00"
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        self.assertNotIn("Escolha o tipo da compra (única, parcelada, mensal ou anual).", self.textos(pagina))
        self.assertEqual(self.consultar("SELECT COUNT(*), MAX(serie_id) FROM contas WHERE nome = 'Pão'")[0], (1, None))


class TestRefinamentoDetalhes(TesteF1Interface):
    def test_lapis_abre_editar_compra(self):
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.assertIsNone(self.por_data(pagina, f"f1_menu_compra_{self.mercado}"))  # sem o menu ⋮
        self.clicar(pagina, self.por_data(pagina, f"f1_editar_compra_{self.mercado}"))
        self.assertIsNotNone(self.por_data(pagina, "f1_editar_compra"))

    def test_botoes_da_linha_tem_nome_acessivel(self):
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        for data, nome in ((f"f1_editar_compra_{self.mercado}", "Editar compra Mercado"),
                           (f"f1_excluir_compra_{self.mercado}", "Excluir compra Mercado")):
            botao = self.por_data(pagina, data)
            self.assertEqual(botao.icon.semantics_label, nome)

    def test_compra_sem_categoria_mostra_a_da_superconta(self):
        pagina = self.abrir()
        feira = criar_lancamento_prototipo(self.sc, "Feira", 50.0, "unica", "2026-09")
        self.abrir_detalhes(pagina)
        linha = self.textos(pagina, self.por_data(pagina, f"f1_compra_{feira}"))
        self.assertIn("Cartão de crédito", linha)
        # 05/11: a coluna Tipo não diz "categoria da superconta"; a dica do chip continua.
        self.assertNotIn("categoria da superconta", " ".join(linha))
        chip = self.por_data(pagina, "f1_coluna_categoria",
                             self.por_data(pagina, f"f1_compra_{feira}")).content.content  # 06/11: chip com respiro à direita
        self.assertEqual(chip.tooltip, "Categoria herdada da superconta")
        self.clicar(pagina, self.por_data(pagina, f"f1_editar_compra_{feira}"))
        # Etapa 1B (Observação 08): o texto da herança fica no "i" ao lado da Categoria.
        self.assertEqual(self.por_data(pagina, "f1_info_categoria").tooltip,
                         "Sem categoria própria: nos gráficos, a compra entra em \"Cartão de crédito\", a categoria "
                         "da superconta.")

    def test_recorrencias_futuras(self):
        pagina = self.abrir()
        criar_lancamento_prototipo(self.sc, "Academia", 100.0, "mensal", "2026-09", termino="2026-12")
        self.abrir_detalhes(pagina)
        # 06/11 (Compras futuras): o cartão conta compras (TV, Streaming, Academia),
        # sem valores; a janela mostra o valor da PRÓXIMA ocorrência, nunca o total.
        cartao = self.textos(pagina, self.por_data(pagina, "f1_compras_futuras"))
        self.assertEqual(cartao, ["Compras futuras", "3 compras futuras"])
        self.clicar(pagina, self.por_data(pagina, "f1_ver_compras_futuras"))
        textos = self.textos(pagina, self.dialogo(pagina))
        self.assertIn("Academia", textos)
        self.assertIn("Recorrente mensal · outubro/2026", textos)  # com término: sem "sem término"
        self.assertIn("R$ 100,00", textos)
        self.assertNotIn("R$ 300,00", textos)               # nunca o total das 3 ocorrências
        self.assertIn("Recorrente mensal · sem término · outubro/2026", textos)
        self.assertIn("R$ 40,00", textos)

    def test_dialogo_curto_sem_rolagem(self):
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_ver_compras_futuras"))
        self.assertFalse(self.dialogo(pagina).scrollable)   # altura pelo conteúdo

    def test_mes_sem_fatura_oferece_a_mais_proxima(self):
        # F1 À Vista, E3 (D02/D08): substitui "Não há fatura ... Ir para <mês>". Antes da competência inicial a
        # navegação não vai; num mês do período sem fatura, o cartão "Sem compras" (R$ 0,00) com Adicionar compra.
        pagina = self.abrir()
        supercontas.excluir_lancamento(self.streaming, "em_diante")  # outubro passa a ter só a parcela da TV
        supercontas.cancelar_parcelada(supercontas.obter_fatura(self.sc, "2026-10")["lancamentos"][0]["id"])
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
        self.assertEqual(self.por_data(pagina, "f1_competencia").value, "Fatura de outubro de 2026")
        self.assertEqual(self.textos(pagina, self.por_data(pagina, "f1_sem_fatura")), ["Nenhuma compra em outubro de 2026."])
        self.assertIn("Sem compras", self.textos(pagina, self.por_data(pagina, "f1_status_sem_compras")))
        self.assertIsNone(self.por_data(pagina, "f1_ir_para_fatura_proxima"))
        self.assertIsNotNone(self.por_data(pagina, "f1_adicionar_compra"))

    def test_revisar_as_compras_abre_a_lista(self):
        pagina = self.abrir()
        criar_lancamento_prototipo(self.sc, "Show", 300.0, "unica", "2026-09")
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_recolher_compras"))
        self.assertIsNone(self.por_data(pagina, f"f1_compra_{self.mercado}"))
        self.clicar(pagina, self.botao(pagina, "Revisar as compras"))
        self.assertIsNotNone(self.por_data(pagina, f"f1_compra_{self.mercado}"))
        self.assertEqual(self.dialogo(pagina).title.value, "Revisar as compras")
        self.assertEqual(supercontas.obter_fatura(self.sc, "2026-09")["total"], 800.0)  # nada mudou


# ======================================================================
#  Refinamento do fluxo de compras (03/11/2026): Adicionar e Detalhar
# ======================================================================
class TestAdicionarEDetalharNaTela(TesteF1Interface):
    """Setembro: total 800, compras 540, não detalhado 260 (popular_f1)."""

    def abrir_detalhar(self, pagina, competencia_avancos=0):
        self.abrir_detalhes(pagina)
        for _ in range(competencia_avancos):
            self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
        self.clicar(pagina, self.por_data(pagina, "f1_detalhar_compra"))  # 05/11: direto ao formulário
        self.assertIn("Detalhar compra", self.textos(pagina))

    def preencher(self, pagina, nome, valor, tipo="unica", parcelas=None):
        self.campo(pagina, "Nome da compra").value = nome
        self.configurar_tipo(pagina, tipo, parcelas)
        rotulo = {"unica": "Valor da compra", "parcelada": "Valor total da compra", "mensal": "Valor por mês",
                  "anual": "Valor por ano"}[tipo]
        self.digitar(pagina, self.campo(pagina, rotulo), valor)

    def contar(self, nome):
        return self.consultar("SELECT COUNT(*) FROM contas WHERE nome = ?", (nome,))[0][0]

    def test_detalhar_acima_do_disponivel_so_oferece_revisar(self):  # 05/11; D4 (13/11): sem "Adicionar como nova"
        pagina = self.abrir()
        self.abrir_detalhar(pagina)
        self.preencher(pagina, "Feira", "350,00")
        self.assertIn("A compra é maior que as compras não detalhadas desta fatura (R$ 260,00). Detalhar não "
                      "aumenta o total: corrija o valor ou, se o total da fatura mudou, revise-o em Editar superconta.",
                      self.textos(pagina, self.por_data(pagina, "f1_efeito_na_fatura")))
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        dialogo = self.dialogo(pagina)
        self.assertEqual(dialogo.data, "f1_dialogo_valor_maior")
        self.assertEqual(dialogo.title.value, "Valor maior que o total da fatura")
        self.assertIn("Esta fatura possui R$ 260,00 em compras não detalhadas, mas a compra informada é de "
                      "R$ 350,00.", self.textos(pagina, dialogo))
        self.assertEqual([a.content for a in dialogo.actions], ["Revisar compra"])
        self.assertEqual(self.contar("Feira"), 0)  # nada gravado antes da escolha
        self.assertIsNone(self.botao(pagina, "Acrescentar R$ 90,00", raiz=dialogo))  # sem "só a diferença"

    def test_revisar_compra_volta_ao_formulario_sem_gravar(self):  # teste 7
        pagina = self.abrir()
        self.abrir_detalhar(pagina)
        self.preencher(pagina, "Feira", "350,00")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Revisar compra"))
        self.assertFalse(any(d.open for d in pagina.dialogos))
        self.assertIsNotNone(self.por_data(pagina, "f1_registrar_compra"))
        self.assertEqual((self.campo(pagina, "Nome da compra").value, self.campo(pagina, "Valor da compra").value),
                         ("Feira", "350,00"))  # dados preenchidos
        self.assertEqual(self.contar("Feira"), 0)
        self.assertEqual(supercontas.obter_fatura(self.sc, "2026-09")["total"], 800.0)
        # Revisada para caber no não detalhado, grava sem perguntar.
        self.digitar(pagina, self.campo(pagina, "Valor da compra"), "260,00")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        f = supercontas.obter_fatura(self.sc, "2026-09")
        self.assertEqual((f["total"], f["nao_detalhado"]), (800.0, 0.0))

    def test_cancelar_volta_aos_detalhes_sem_gravar(self):  # teste 8
        pagina = self.abrir()
        self.abrir_detalhar(pagina)
        for abrir in (lambda: None, lambda: self.clicar(pagina, self.por_data(pagina, "f1_adicionar_compra"))):
            abrir()
            self.preencher(pagina, "Cancelada", "50,00")
            self.clicar(pagina, self.botao(pagina, "Cancelar"))
            self.assertIsNotNone(self.por_data(pagina, "f1_tela_detalhes_superconta"))
            self.assertEqual(self.contar("Cancelada"), 0)
        self.assertEqual(supercontas.obter_fatura(self.sc, "2026-09")["total"], 800.0)

    def test_detalhar_parcelada_lista_as_faturas_sem_espaco(self):  # 05/11
        pagina = self.abrir()
        supercontas.definir_total(self.sc, "2026-10", 150.0)  # compras 140: sobram 10
        supercontas.definir_total(self.sc, "2026-11", 150.0)
        self.abrir_detalhar(pagina)
        self.preencher(pagina, "Sofá", "300,00", "parcelada", 3)
        self.assertIn("A compra não cabe nas compras não detalhadas de 2 faturas (outubro de 2026 e novembro de "
                      "2026). Detalhar não aumenta o total: corrija o valor ou, se o total mudou, revise-o em Editar "
                      "superconta.", self.textos(pagina, self.por_data(pagina, "f1_efeito_na_fatura")))
        antes = self.consultar("SELECT COUNT(*) FROM contas")[0][0]
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        dialogo = self.dialogo(pagina)
        self.assertEqual(len([d for d in pagina.dialogos if d.open]), 1)  # um diálogo só
        self.assertIn("A compra não cabe nas compras não detalhadas de 2 faturas:", self.textos(pagina, dialogo))
        for competencia in ("2026-10", "2026-11"):
            linha = self.textos(pagina, self.por_data(pagina, f"f1_fatura_sem_espaco_{competencia}", raiz=dialogo))
            self.assertIn("Compras não detalhadas: R$ 10,00", linha)
            self.assertIn("R$ 100,00", linha)
        self.assertIsNone(self.por_data(pagina, "f1_fatura_sem_espaco_2026-09", raiz=dialogo))  # cabe
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM contas")[0][0], antes)  # nenhuma parcela gravada

    def test_valores_mudaram_antes_de_gravar(self):
        """O plano cabia; outra janela gastou o não detalhado antes da gravação: nada é gravado e o diálogo aparece."""
        pagina = self.abrir()
        self.abrir_detalhar(pagina)
        self.preencher(pagina, "Feira", "200,00")
        original = supercontas.detalhar_compra

        def outra_janela_antes(*args, **kwargs):
            criar_lancamento_prototipo(self.sc, "Outra janela", 100.0, "unica", "2026-09")  # sobram 160
            return original(*args, **kwargs)

        with mock.patch.object(supercontas, "detalhar_compra", side_effect=outra_janela_antes):
            self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        self.assertEqual(self.dialogo(pagina).data, "f1_dialogo_valor_maior")
        self.assertEqual(self.contar("Feira"), 0)
        self.assertEqual(supercontas.obter_fatura(self.sc, "2026-09")["total"], 800.0)

    def test_adicionar_recorrencia_soma_em_cada_fatura(self):  # teste 11
        pagina = self.abrir()
        supercontas.definir_total(self.sc, "2026-10", 150.0)
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_adicionar_compra"))
        self.preencher(pagina, "Academia", "90,00", "mensal")
        efeito = " ".join(self.textos(pagina, self.por_data(pagina, "f1_efeito_na_fatura")))
        self.assertIn("Compra nova: soma R$ 180,00 ao total das faturas de setembro de 2026 e outubro de 2026.", efeito)
        self.assertIn("a compra entra na previsão", efeito)
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        self.assertEqual(supercontas.obter_fatura(self.sc, "2026-09")["total"], 890.0)
        self.assertEqual(supercontas.obter_fatura(self.sc, "2026-10")["total"], 240.0)

    def test_mes_sem_fatura_adiciona(self):
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_fatura_anterior"))  # agosto: sem fatura
        self.clicar(pagina, self.por_data(pagina, "f1_adicionar_compra"))
        self.assertIsNotNone(self.por_data(pagina, "f1_aviso_adicionar"))

    def test_nomes_acessiveis_e_teclado(self):  # teste 19
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        botao = self.por_data(pagina, "f1_acoes_nao_detalhado")
        self.assertEqual(botao.icon.semantics_label, "Detalhar compras não detalhadas")
        self.clicar(pagina, botao)
        self.assertIsNotNone(self.por_data(pagina, "f1_aviso_detalhar"))  # direto ao formulário
        self.preencher(pagina, "Feira", "350,00")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        for acao in self.dialogo(pagina).actions:
            self.assertTrue(isinstance(acao.content, str) and acao.content)


class TestLegibilidadeDasTelasF1(TesteF1Interface):
    """Mesmo verificador da Sino 6.11: cor explícita, nada do outro tema e contraste (4,5:1 e 3:1)."""

    def percorrer_f1(self, pagina, paleta):
        criar_lancamento_prototipo(self.sc, "Show", 300.0, "unica", "2026-09")   # conciliação pendente visível
        supercontas.registrar_pagamento_da_fatura(self.sc, "2026-10", 1000, descricao="Adiantamento")
        self.ir_para_inicio(pagina)
        self.registrar(pagina, "Início com superconta", paleta)
        self.abrir_detalhes(pagina)
        self.registrar(pagina, "Detalhes da superconta", paleta)
        self.clicar(pagina, self.por_data(pagina, "f1_ver_compras_futuras"))
        self.registrar(pagina, "Compras futuras", paleta)
        self.fechar_dialogos(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_detalhar_compra"))  # conciliação pendente: nada a detalhar
        self.assertEqual(self.dialogo(pagina).data, "f1_dialogo_sem_nao_detalhado")
        self.registrar(pagina, "Não há compras para detalhar", paleta)
        self.fechar_dialogos(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_excluir_superconta"))
        self.registrar(pagina, "Excluir superconta", paleta)
        self.fechar_dialogos(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
        self.assertIsNotNone(self.por_data(pagina, "pp_descricao_1"))
        self.registrar(pagina, "Detalhes (outubro, pago parcialmente, com descrição)", paleta)
        self.clicar(pagina, self.por_data(pagina, "f1_pagamento_parcial"))
        self.digitar(pagina, self.por_data(pagina, "f1_descricao_pagamento", raiz=self.dialogo(pagina)), "Mercado")
        self.registrar(pagina, "Pagamento parcial da fatura (descrição)", paleta)
        self.fechar_dialogos(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_marcar_como_paga"))
        self.assertEqual(self.dialogo(pagina).data, "f1_dialogo_pagamento_integral")
        self.registrar(pagina, "Marcar fatura como paga (descrição)", paleta)
        self.fechar_dialogos(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_editar_superconta"))
        self.registrar(pagina, "Editar superconta", paleta)
        self.clicar(pagina, self.por_data(pagina, "f1_gerenciar_compras"))
        self.clicar(pagina, self.por_data(pagina, "f1_adicionar_compra"))
        self.registrar(pagina, "Registrar compra", paleta)
        # 6.13.1: o tipo é escolhido nos cartões do formulário (padrão da Nova conta da 6.13).
        self.clicar(pagina, self.por_data(pagina, "f1_tipo_compra_mensal"))
        self.registrar(pagina, "Registrar compra (mensal)", paleta)
        self.clicar(pagina, self.por_data(pagina, "f1_termino_compra"))  # o campo abre o diálogo, como a seta
        self.registrar(pagina, "Término da compra recorrente", paleta)
        self.fechar_dialogos(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_tipo_compra_parcelada"))
        self.digitar(pagina, self.campo(pagina, "Valor total da compra"), "900,00")
        self.registrar(pagina, "Registrar compra (prévia)", paleta)
        self.clicar(pagina, self.botao(pagina, "Cancelar"))                 # volta a outubro, sem gravar
        self.clicar(pagina, self.por_data(pagina, "f1_fatura_anterior"))    # setembro: total informado
        self.clicar(pagina, self.por_data(pagina, "f1_adicionar_compra"))
        self.campo(pagina, "Nome da compra").value = "Sofá"
        self.campo(pagina, "Valor da compra").value = "100,00"
        self.configurar_tipo(pagina, "unica")
        self.registrar(pagina, "Adicionar compra (efeito no total)", paleta)
        self.clicar(pagina, self.botao(pagina, "Cancelar"))                 # setembro, sem gravar
        supercontas.definir_total(self.sc, "2026-11", 200.0)                # compras 140: 60 não detalhados
        self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
        self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
        self.registrar(pagina, "Detalhes (novembro, compras não detalhadas)", paleta)
        self.clicar(pagina, self.por_data(pagina, "f1_detalhar_compra"))
        self.campo(pagina, "Nome da compra").value = "Sofá"
        self.campo(pagina, "Valor da compra").value = "100,00"
        self.configurar_tipo(pagina, "unica")
        self.registrar(pagina, "Detalhar compra (acima do disponível)", paleta)
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        self.assertEqual(self.dialogo(pagina).data, "f1_dialogo_valor_maior")
        self.registrar(pagina, "Valor maior que o total da fatura", paleta)
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Revisar compra"))  # D4: a única ação
        self.registrar(pagina, "Detalhar compra (depois de Revisar compra)", paleta)
        self.clicar(pagina, self.botao(pagina, "Cancelar"))
        self.clicar(pagina, self.por_data(pagina, "f1_fatura_anterior"))
        self.clicar(pagina, self.por_data(pagina, "f1_fatura_anterior"))
        self.clicar(pagina, self.por_data(pagina, f"f1_compra_{self.tv}"))
        self.registrar(pagina, "Editar compra", paleta)
        self.digitar(pagina, self.campo(pagina, "Valor total da compra"), "600,00")
        self.registrar(pagina, "Editar compra (prévia das parcelas)", paleta)
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_edicao_compra"))
        self.assertEqual(self.dialogo(pagina).data, "f1_dialogo_excedente")
        self.registrar(pagina, "A alteração passa do total da fatura", paleta)
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Revisar compra"))
        self.clicar(pagina, self.botao(pagina, "Cancelar"))
        self.clicar(pagina, self.por_data(pagina, f"f1_excluir_compra_{self.mercado}"))
        self.registrar(pagina, "Excluir compra (efeito na fatura)", paleta)
        self.fechar_dialogos(pagina)
        self.clicar(pagina, self.por_data(pagina, f"f1_compra_{self.streaming}"))
        # Setembro já tem compras acima do total (Show): só uma redução cabe (D4); "em diante" alcançaria
        # outubro, que tem pagamento -- aparece com o motivo e sem botão (D5).
        self.digitar(pagina, self.campo(pagina, "Valor por mês"), "30,00")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_edicao_compra"))
        self.assertEqual([a.content for a in self.dialogo(pagina).actions], ["Cancelar", "Somente este mês"])
        self.registrar(pagina, "Escopo da edição (efeito de cada opção)", paleta)
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Somente este mês"))
        self.registrar(pagina, "Alteração salva", paleta)
        self.fechar_dialogos(pagina)
        self.ir_para_inicio(pagina)
        self.clicar(pagina, next(c for c in self.todos(pagina) if getattr(c, "data", None) == "nova_conta"))
        self.clicar(pagina, self.por_data(pagina, "modo_superconta"))  # 6.13: cartões da Nova conta
        self.registrar(pagina, "Nova conta (Superconta)", paleta)

    def test_escuro(self):
        pagina = self.abrir(escuro=True)
        self.percorrer_f1(pagina, ESCURO)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=19)

    def test_claro(self):
        pagina = self.abrir()
        self.percorrer_f1(pagina, CLARO)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=19)


class TestRevisaoDeUsabilidade(TesteF1Interface):
    """Revisão de usabilidade (03/11): prévia antes de salvar e confirmação no padrão de
    Editar conta; efeito de cada opção nos diálogos de escopo e de exclusão.
    Setembro: total 800, compras 540 (Mercado 400, TV 1/3 100, Streaming 40), não detalhado 260."""

    def editar(self, pagina, conta_id, avancos=0):
        self.abrir_detalhes(pagina)
        for _ in range(avancos):
            self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
        self.clicar(pagina, self.por_data(pagina, f"f1_editar_compra_{conta_id}"))
        self.assertIn("Editar compra", self.textos(pagina))

    def previa(self, pagina):
        return self.textos(pagina, self.por_data(pagina, "f1_previa_edicao_compra"))

    def frases_salvas(self, pagina):
        dialogo = self.dialogo(pagina)
        self.assertEqual(dialogo.data, "f1_dialogo_alteracao_salva")
        return self.textos(pagina, dialogo.content)

    def tv_em(self, competencia):
        return next(l["id"] for l in supercontas.obter_fatura(self.sc, competencia)["lancamentos"] if l["nome"] == "TV")

    def parcelas_tv(self):
        serie = self.conta(self.tv_em("2026-09"))["serie_id"]
        return [v for (v,) in self.consultar("SELECT valor FROM contas WHERE serie_id = ? ORDER BY posicao", (serie,))]

    def test_parcelada_mostra_cada_parcela_antes_de_salvar(self):
        pagina = self.abrir()
        self.editar(pagina, self.tv_em("2026-10"), avancos=1)              # parcela 2 de 3
        self.assertFalse(self.por_data(pagina, "f1_previa_edicao_compra").visible)
        self.digitar(pagina, self.campo(pagina, "Valor total da compra"), "600,00")
        previa = self.previa(pagina)
        # D6: todas as livres, qualquer que seja a parcela aberta (setembro também muda).
        for esperado in ("Parcela 1 de 3 · setembro de 2026: R$ 100,00 → R$ 200,00",
                         "Parcela 2 de 3 · outubro de 2026: R$ 100,00 → R$ 200,00",
                         "Parcela 3 de 3 · novembro de 2026: R$ 100,00 → R$ 200,00",
                         "Prévia. Nenhuma alteração foi salva."):
            self.assertIn(esperado, previa)
        self.assertFalse(any("As parcelas antes desta não mudam" in t for t in previa))
        self.assertEqual(self.parcelas_tv(), [100.0, 100.0, 100.0])      # nada gravado pela prévia
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_edicao_compra"))
        frases = self.frases_salvas(pagina)
        self.assertEqual(frases[0], "Você alterou o valor total de R$ 300,00 para R$ 600,00.")
        self.assertIn("Fatura de outubro de 2026 (previsão): o total passou de R$ 140,00 para R$ 240,00.", frases)
        self.assertEqual(self.parcelas_tv(), [200.0, 200.0, 200.0])
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Entendi"))
        self.assertIsNotNone(self.por_data(pagina, "f1_tela_detalhes_superconta"))

    def test_parcela_em_fatura_com_pagamento_aparece_como_protegida(self):
        pagina = self.abrir()
        supercontas.registrar_pagamento_da_fatura(self.sc, "2026-09", 1000)
        self.editar(pagina, self.tv_em("2026-09"))
        self.digitar(pagina, self.campo(pagina, "Valor total da compra"), "500,00")
        previa = self.previa(pagina)
        self.assertIn("Parcela 1 de 3 · setembro de 2026: R$ 100,00 (fatura com pagamentos, não muda)", previa)
        self.assertIn("Parcela 2 de 3 · outubro de 2026: R$ 100,00 → R$ 200,00", previa)
        self.digitar(pagina, self.campo(pagina, "Valor total da compra"), "100,01")  # D6: 100 + 0,01 x 2
        self.assertIn("Não é possível salvar. O novo valor total precisa ser de pelo menos R$ 100,02: as parcelas "
                      "em faturas com pagamentos não mudam e cada parcela livre fica com pelo menos R$ 0,01. "
                      "Nada foi alterado.", self.previa(pagina))

    def test_unica_mostra_o_efeito_e_confirma_no_padrao_de_editar_conta(self):
        pagina = self.abrir()
        self.editar(pagina, self.mercado)
        self.digitar(pagina, self.campo(pagina, "Valor da compra"), "450,00")
        previa = self.previa(pagina)
        self.assertIn("Nesta fatura: R$ 400,00 → R$ 450,00", previa)
        self.assertIn("O total da fatura continua R$ 800,00; o valor não detalhado passa de R$ 260,00 para R$ 210,00.",
                      previa)
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_edicao_compra"))
        self.assertEqual(self.frases_salvas(pagina), [
            "Você alterou o valor de R$ 400,00 para R$ 450,00.",
            "Fatura de setembro de 2026: o total continua R$ 800,00; o valor não detalhado passou de R$ 260,00 "
            "para R$ 210,00."])

    def test_so_o_nome_nao_mostra_valores(self):
        pagina = self.abrir()
        self.editar(pagina, self.mercado)
        self.digitar(pagina, self.campo(pagina, "Nome da compra"), "Supermercado")
        self.assertFalse(self.por_data(pagina, "f1_previa_edicao_compra").visible)
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_edicao_compra"))
        self.assertEqual(self.frases_salvas(pagina), ["Você alterou o nome de 'Mercado' para 'Supermercado'."])

    def test_escopo_mostra_o_efeito_de_cada_opcao(self):
        pagina = self.abrir()
        self.editar(pagina, self.streaming)
        self.digitar(pagina, self.campo(pagina, "Valor por mês"), "60,00")
        self.assertIn("Ao salvar, você escolhe se vale só para este mês ou também para os próximos.",
                      self.previa(pagina))
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_edicao_compra"))
        dialogo = self.dialogo(pagina)
        self.assertEqual(dialogo.data, "f1_dialogo_escopo_compra")
        so_este = self.textos(pagina, self.por_data(pagina, "f1_efeito_escopo_somente", raiz=dialogo))
        self.assertEqual(so_este, ["Somente este mês", "Fatura de setembro de 2026: o total continua R$ 800,00; o "
                                   "valor não detalhado passa de R$ 260,00 para R$ 240,00."])
        em_diante = self.textos(pagina, self.por_data(pagina, "f1_efeito_escopo_em_diante", raiz=dialogo))
        self.assertIn("Fatura de outubro de 2026 (previsão): o total passa de R$ 140,00 para R$ 160,00.", em_diante)
        self.assertTrue(any(t.startswith("Mudam também") for t in em_diante))
        self.assertEqual(self.consultar("SELECT valor FROM contas WHERE id = ?", (self.streaming,))[0][0], 40.0)
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Somente este mês"))
        frases = self.frases_salvas(pagina)
        self.assertEqual(frases[:2], ["Você alterou o valor de R$ 40,00 para R$ 60,00.",
                                      "Vale só para a fatura de setembro de 2026."])

    def test_alteracao_acima_do_total_usa_as_mesmas_palavras_de_detalhar(self):
        pagina = self.abrir()
        self.editar(pagina, self.mercado)
        self.digitar(pagina, self.campo(pagina, "Valor da compra"), "700,00")
        self.assertIn("As compras passariam do total da fatura em R$ 40,00: não é possível salvar assim. Se o total "
                      "da fatura mudou, revise-o em Editar superconta.", self.previa(pagina))
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_edicao_compra"))
        dialogo = self.dialogo(pagina)
        self.assertEqual(dialogo.data, "f1_dialogo_excedente")
        self.assertEqual([a.content for a in dialogo.actions], ["Revisar compra"])  # D4: sem "Acrescentar R$ X"
        self.assertIn("revise-o em Editar superconta", " ".join(self.textos(pagina, self.por_data(
            pagina, "f1_orientacao_excedente", raiz=dialogo))))
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Revisar compra"))      # volta, sem gravar
        self.assertEqual(self.conta(self.mercado)["valor"], 400.0)
        self.assertEqual(self.campo(pagina, "Valor da compra").value, "700,00")
        f = supercontas.obter_fatura(self.sc, "2026-09")
        self.assertEqual((f["total"], f["pendente_conciliacao"]), (800.0, False))

    def test_salvar_sem_mudar_o_total_deixa_a_fatura_para_revisao(self):
        """F1-07/D4: não existe "Salvar sem mudar o total" nem "Acrescentar"; nada é gravado; a fatura
        nunca fica marcada para revisão por uma edição."""
        pagina = self.abrir()
        self.editar(pagina, self.mercado)
        self.digitar(pagina, self.campo(pagina, "Valor da compra"), "700,00")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_edicao_compra"))
        self.assertIsNone(self.por_data(pagina, "f1_salvar_sem_mudar_total", raiz=self.dialogo(pagina)))
        self.assertTrue(any(t.startswith("Nada foi salvo.") for t in self.textos(pagina, self.dialogo(pagina))))
        self.assertEqual(self.conta(self.mercado)["valor"], 400.0)
        f = supercontas.obter_fatura(self.sc, "2026-09")
        self.assertEqual((f["total"], f["pendente_conciliacao"]), (800.0, False))

    def test_excluir_compra_mostra_valor_e_efeito(self):
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, f"f1_excluir_compra_{self.mercado}"))
        dialogo = self.dialogo(pagina)
        textos = self.textos(pagina, dialogo)
        self.assertIn("Mercado: R$ 400,00 na fatura de setembro de 2026.", textos)
        self.assertIn("Fatura de setembro de 2026: o total continua R$ 800,00; o valor não detalhado passa de "
                      "R$ 260,00 para R$ 660,00.", textos)
        self.assertEqual([a.content for a in dialogo.actions], ["Cancelar", "Excluir"])
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Cancelar"))
        self.assertEqual(self.contar_compras("Mercado"), 1)

    def test_excluir_parcelada_mostra_a_exclusao_integral(self):
        """Exclusão integral (10/12/2026): identificação, mensagem, as duas opções sem pré-seleção e as
        faturas afetadas (antes da escolha, sem efeito)."""
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, f"f1_excluir_compra_{self.tv}"))
        dialogo = self.dialogo(pagina)
        self.assertEqual(dialogo.title.value, "Excluir compra parcelada?")
        textos = self.textos(pagina, dialogo)
        self.assertIn("TV", textos)
        self.assertIn("3 parcelas de R$ 100,00", textos)
        self.assertIn("Valor total: R$ 300,00", textos)
        self.assertIn("Uma parcela não pode ser excluída individualmente. Deseja excluir esta compra parcelada?",
                      textos)
        self.assertIn("Como deseja ajustar as faturas?", textos)
        for chave in ("descontar", "manter"):
            self.assertIsNotNone(self.por_data(pagina, f"f1_opcao_{chave}", raiz=dialogo))
        self.assertIsNone(self.por_data(pagina, "f1_opcoes_excluir_parcelada", raiz=dialogo).value)
        for competencia in ("2026-09", "2026-10", "2026-11"):
            self.assertIsNotNone(self.por_data(pagina, f"f1_fatura_afetada_{competencia}", raiz=dialogo))
        self.assertIsNotNone(self.por_data(pagina, "f1_escolha_para_ver_efeito", raiz=dialogo))
        self.assertIn("Todas as parcelas serão excluídas. Os pagamentos registrados nas faturas serão preservados. "
                      "As faturas estimadas que ficarem vazias e sem registros de pagamento serão removidas.", textos)
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Cancelar"))
        self.assertEqual(self.contar_compras("TV"), 3)

    def test_parcelada_com_pagamento_pode_ser_excluida_por_inteiro(self):
        """Antes (D5, 8.3) a exclusão era recusada sem botão; agora a fatura com pagamento é só indicada,
        com a prévia financeira da opção escolhida."""
        pagina = self.abrir()
        supercontas.registrar_pagamento_da_fatura(self.sc, "2026-10", 10000)   # previsão de outubro: 140
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_proxima_fatura"))
        self.clicar(pagina, self.por_data(pagina, f"f1_excluir_compra_{self.tv_em('2026-10')}"))
        dialogo = self.dialogo(pagina)
        outubro = self.por_data(pagina, "f1_fatura_afetada_2026-10", raiz=dialogo)
        self.assertIn("Com registros de pagamento", self.textos(pagina, outubro))
        self.clicar(pagina, self.por_data(pagina, "f1_opcao_descontar", raiz=dialogo))
        outubro = self.por_data(pagina, "f1_fatura_afetada_2026-10", raiz=dialogo)
        texto = " ".join(self.textos(pagina, outubro))
        for trecho in ("Total atual R$ 140,00", "Total após a exclusão R$ 40,00", "Total pago R$ 100,00",
                       "Saldo devedor R$ 0,00", "Valor pago excedente R$ 60,00", "Situação após a exclusão Paga"):
            self.assertIn(trecho, texto)
        self.clicar(pagina, self.por_data(pagina, "f1_opcao_manter", raiz=dialogo))
        texto = " ".join(self.textos(pagina, self.por_data(pagina, "f1_fatura_afetada_2026-10", raiz=dialogo)))
        for trecho in ("Total após a exclusão R$ 140,00", "Saldo devedor R$ 40,00", "Situação após a exclusão Pendente",
                       "o total fica fixado em R$ 140,00"):
            self.assertIn(trecho, texto)
        self.assertNotIn("Valor pago excedente", texto)
        registros = self.consultar("SELECT * FROM pp_pagamentos ORDER BY id")
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Excluir compra"))
        self.assertEqual(self.contar_compras("TV"), 0)
        self.assertEqual(self.consultar("SELECT * FROM pp_pagamentos ORDER BY id"), registros)
        self.assertEqual(supercontas.obter_fatura(self.sc, "2026-10")["total"], 140.0)

    def test_editar_superconta_confirma_no_padrao_de_editar_conta(self):
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_editar_superconta"))
        self.digitar(pagina, self.campo(pagina, "Valor total da fatura"), "900,00")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_superconta"))
        self.assertEqual(self.frases_salvas(pagina), [
            "Você alterou o total da fatura de setembro de 2026 de R$ 800,00 para R$ 900,00.",
            "O valor não detalhado passou de R$ 260,00 para R$ 360,00."])

    def contar_compras(self, nome):
        return self.consultar("SELECT COUNT(*) FROM contas WHERE nome = ?", (nome,))[0][0]


if __name__ == "__main__":
    unittest.main()
