"""
Tela Gráfico (ERS v6.0, Etapa 5): RF21-RF23, RF34, 5.24-5.30,
CT63-CT80 e CT114.

Funções puras, consultas somente leitura (todas as contas registradas, pelo
vencimento real e pela categoria de cada ocorrência, sem gerar recorrências)
e o fluxo real da tela com uma página falsa sobre um banco temporário v7.
Hoje fixo em 15/09/2026. Nenhuma janela é aberta.
"""

import os
import sys
import unittest
from unittest import mock

import apoio_banco
from apoio_banco import DataFixa, TesteComBancoTemporario, db
from test_tela_principal import Evento
from test_tela_principal import percorrer as percorrer_tudo

sys.path.insert(0, os.path.join(apoio_banco.RAIZ_PROJETO, "backend"))

import cores  # noqa: E402
import flet as ft  # noqa: E402
import flet_charts as fch  # noqa: E402
import main  # noqa: E402


def percorrer(controle):
    """
    Controles VISÍVEIS da árvore: como test_tela_principal.percorrer, sem a faixa
    de medição invisível do antigo comparativo (Sino 6.9, F6). GR01 (27/11/2026):
    o comparativo saiu da tela; a exclusão fica como proteção (nenhuma faixa deve
    aparecer -- conferido em test_gr01_um_painel_sem_comparativo_separado).
    """
    if isinstance(controle, ft.Container) and controle.data == main.MARCA_MEDICAO_INVISIVEL:
        return
    yield controle
    for atributo in ("controls", "content", "actions"):
        filho = getattr(controle, atributo, None)
        if isinstance(filho, list):
            for item in filho:
                yield from percorrer(item)
        elif isinstance(filho, ft.Control):
            yield from percorrer(filho)


class TestFuncoesDoGrafico(unittest.TestCase):
    def test_percentual_com_casa_decimal_so_quando_necessaria(self):
        self.assertEqual(main.formatar_percentual(490 / 2000 * 100), "24,5%")  # CT73
        self.assertEqual(main.formatar_percentual(840 / 2000 * 100), "42%")    # CT74
        self.assertEqual(main.formatar_percentual(8.33), "8,3%")
        self.assertEqual(main.formatar_percentual(0), "0%")

    def test_ct66_total_pago(self):
        self.assertEqual(main.texto_total_pago(2000.0, 2340.0), "R$ 2.000,00 de R$ 2.340,00 pagos — 85,5%")
        self.assertEqual(main.texto_total_pago(0.0, 0.0), "R$ 0,00 de R$ 0,00 pagos — 0%")

    def test_ct77_a_ct80_comparacao(self):
        self.assertEqual(main.comparacao_com_anterior(2340.0, 2090.0),
                         {"tipo": "aumento", "destaque": "▲ 12%", "complemento": "R$ 250,00 a mais"})
        self.assertEqual(main.comparacao_com_anterior(1500.0, 1500.0)["destaque"], "0% — Sem alteração")
        self.assertEqual(main.comparacao_com_anterior(500.0, 0.0),
                         {"tipo": "sem_base", "destaque": "Não há base de comparação",
                          "complemento": "R$ 500,00 a mais"})
        self.assertEqual(main.comparacao_com_anterior(0.0, 0.0)["destaque"], "Sem gastos nos dois períodos.")
        self.assertEqual(main.comparacao_com_anterior(1800.0, 2000.0),
                         {"tipo": "reducao", "destaque": "▼ 10%", "complemento": "R$ 200,00 a menos"})

    def test_janela_de_seis_meses_cruza_o_ano(self):
        self.assertEqual(main.janela_seis_meses(2026, 9), [(2026, m) for m in range(4, 10)])  # CT68
        self.assertEqual(main.janela_seis_meses(2026, 2),
                         [(2025, 9), (2025, 10), (2025, 11), (2025, 12), (2026, 1), (2026, 2)])

    def test_periodos_e_ano_inicial(self):
        self.assertEqual(main.intervalo_do_periodo("mensal", 2028, 2), ("2028-02-01", "2028-02-29"))
        self.assertEqual(main.intervalo_do_periodo("anual", 2026), ("2026-01-01", "2026-12-31"))
        self.assertEqual(main.rotulo_periodo("mensal", 2026, 9), "Setembro de 2026")
        self.assertEqual(main.rotulo_periodo("anual", 2026), "2026")
        self.assertEqual(main.ano_inicial_anual([2024, 2026], 2026), 2026)
        self.assertEqual(main.ano_inicial_anual([2024, 2025], 2026), 2025)
        self.assertEqual(main.ano_inicial_anual([], 2026), 2026)

    def test_sem_categoria_sempre_por_ultimo(self):
        itens = [{"categoria_id": None, "nome": "Sem categoria", "total": 900.0},
                 {"categoria_id": 2, "nome": "Lazer", "total": 100.0},
                 {"categoria_id": 1, "nome": "Casa", "total": 500.0}]
        self.assertEqual([i["nome"] for i in main.ordenar_distribuicao(itens)], ["Casa", "Lazer", "Sem categoria"])


class TestConsultasDoGrafico(TesteComBancoTemporario):
    def setUp(self):
        super().setUp()
        self.uid = self.criar_usuario()
        self.casa = db.criar_categoria(self.uid, "Casa", "🏡")
        self.lazer = db.criar_categoria(self.uid, "Lazer", "🎭")

    def resumo(self, ano, mes):
        return db.resumo_do_periodo(self.uid, *main.intervalo_do_periodo("mensal", ano, mes))

    def distribuicao(self, ano, mes):
        return {i["nome"]: i["total"] for i in db.gastos_por_categoria(self.uid, *main.intervalo_do_periodo("mensal", ano, mes))}

    def test_ct63_ct65_total_com_todos_os_status_e_pagar_nao_muda_o_total(self):
        pago = db.criar_conta_unica(self.uid, "A", 100.0, "2026-09-05")
        db.criar_conta_unica(self.uid, "B", 50.0, "2026-09-10")   # atrasada
        pendente = db.criar_conta_unica(self.uid, "C", 25.5, "2026-09-20")
        db.marcar_conta_como_paga(pago, "2026-09-05")
        self.assertEqual(self.resumo(2026, 9), (175.5, 100.0))
        db.marcar_conta_como_paga(pendente, "2026-09-12")
        self.assertEqual(self.resumo(2026, 9), (175.5, 125.5))

    def test_ct64_contas_futuras_entram_no_ano(self):
        db.criar_conta_unica(self.uid, "Hoje", 10.0, "2026-09-15")
        db.criar_conta_unica(self.uid, "Dezembro", 90.0, "2026-12-20")
        db.criar_conta_unica(self.uid, "Outro ano", 1000.0, "2027-01-02")
        self.assertEqual(db.resumo_do_periodo(self.uid, *main.intervalo_do_periodo("anual", 2026)), (100.0, 0.0))

    def test_ct69_anos_sem_contas_nao_aparecem(self):
        db.criar_conta_unica(self.uid, "A", 10.0, "2024-03-01")
        db.criar_conta_unica(self.uid, "B", 20.0, "2026-03-01")
        self.assertEqual(db.totais_por_ano(self.uid), [(2024, 10.0), (2026, 20.0)])
        self.assertEqual(db.anos_com_contas(self.uid), [2024, 2026])

    def test_totais_por_mes_so_meses_com_contas(self):
        db.criar_conta_unica(self.uid, "A", 10.0, "2026-04-01")
        db.criar_conta_unica(self.uid, "B", 20.0, "2026-04-30")
        db.criar_conta_unica(self.uid, "C", 5.0, "2026-10-01")
        self.assertEqual(db.totais_por_mes(self.uid, "2026-04", "2026-09"), {"2026-04": 30.0})

    def test_vencimento_real_de_ocorrencia_movida(self):
        serie_id, ids = db.criar_serie_recorrente(self.uid, "Escola", 700.0, "2026-10-10", "mensal")
        db.editar_conta_ocorrencia(ids[0], data_vencimento="2026-11-20")
        self.assertEqual(self.resumo(2026, 10), (0, 0))
        self.assertEqual(self.resumo(2026, 11), (1400.0, 0))

    def test_ct103_ct104_categoria_efetiva_da_ocorrencia(self):
        serie_id, ids = db.criar_serie_recorrente(self.uid, "Clube", 100.0, "2026-10-10", "mensal",
                                                  categoria_id=self.casa)
        db.editar_conta_ocorrencia(ids[0], categoria_id=self.lazer)          # Somente este mês (outubro)
        self.assertEqual(self.distribuicao(2026, 10), {"Lazer": 100.0})
        self.assertEqual(self.distribuicao(2026, 11), {"Casa": 100.0})
        db.editar_conta_serie(ids[2], remover_categoria=True)               # dezembro em diante
        self.assertEqual(self.distribuicao(2026, 11), {"Casa": 100.0})
        self.assertEqual(self.distribuicao(2026, 12), {"Sem categoria": 100.0})

    def test_ct70_ct72_so_categorias_do_periodo_e_sem_categoria_so_quando_existe(self):
        db.criar_conta_unica(self.uid, "A", 10.0, "2026-09-01", categoria_id=self.casa)
        self.assertEqual(self.distribuicao(2026, 9), {"Casa": 10.0})
        db.criar_conta_unica(self.uid, "B", 5.0, "2026-09-02")
        itens = db.gastos_por_categoria(self.uid, *main.intervalo_do_periodo("mensal", 2026, 9))
        sem = [i for i in itens if i["categoria_id"] is None]
        self.assertEqual((sem[0]["nome"], sem[0]["icone"], sem[0]["total"]), ("Sem categoria", None, 5.0))

    def test_sem_categoria_em_cada_tema(self):
        # A cor armazenada/reservada é uma só; só a de exibição muda no escuro (5.36).
        self.assertEqual(db.COR_RESERVADA_SEM_CATEGORIA, "#888780")
        with self.subTest(tema="claro"):
            self.assertEqual(cores.Paleta("claro").sem_categoria, db.COR_RESERVADA_SEM_CATEGORIA)
            self.assertEqual(cores.sem_categoria, db.COR_RESERVADA_SEM_CATEGORIA)
        with self.subTest(tema="escuro"):
            cinza_escuro = cores.Paleta("escuro").sem_categoria
            self.assertNotEqual(cinza_escuro, db.COR_RESERVADA_SEM_CATEGORIA)
            self.assertNotIn(cinza_escuro, db.PALETA_CORES_CATEGORIAS)
            self.assertNotIn(cinza_escuro, db.CORES_CATEGORIAS_PRE_CRIADAS)

    def test_ct76_cinza_reservado_recusado_na_gravacao(self):
        self.assertNotIn(db.COR_RESERVADA_SEM_CATEGORIA, db.PALETA_CORES_CATEGORIAS)
        with self.assertRaises(db.CorReservadaError):
            db.criar_categoria(self.uid, "Cinza", None, "#888780")
        with self.assertRaises(db.CorReservadaError):
            db.editar_categoria(self.uid, self.casa, cor="#888780")
        self.assertNotEqual(self.consultar("SELECT cor FROM categorias WHERE id = ?", (self.casa,))[0][0], "#888780")

    def test_cores_de_exibicao_estaveis_e_sem_cinza(self):
        sem_cor_1 = self.executar("INSERT INTO categorias (usuario_id, nome, icone, cor) VALUES (?, 'X', '🧺', NULL)",
                                  (self.uid,))
        sem_cor_2 = self.executar("INSERT INTO categorias (usuario_id, nome, icone, cor) VALUES (?, 'Y', NULL, NULL)",
                                  (self.uid,))
        categorias = db.listar_categorias(self.uid)
        exibicao = db.cores_de_exibicao(categorias)
        usadas = {c["cor"] for c in categorias if c["cor"]}
        self.assertNotIn(exibicao[sem_cor_1], usadas)
        self.assertNotIn(exibicao[sem_cor_2], usadas | {exibicao[sem_cor_1]})
        self.assertNotIn(db.COR_RESERVADA_SEM_CATEGORIA, exibicao.values())
        self.assertEqual(db.cores_de_exibicao(list(reversed(categorias))), exibicao)  # estável
        self.assertEqual(self.consultar("SELECT cor FROM categorias WHERE id = ?", (sem_cor_1,))[0][0], None)

    def test_cores_de_exibicao_sem_cor_livre_reaproveita_a_paleta(self):
        categorias = [{"id": i, "cor": cor} for i, cor in enumerate(db.PALETA_CORES_CATEGORIAS)]
        categorias.append({"id": 99, "cor": None})
        cor = db.cores_de_exibicao(categorias)[99]
        self.assertIn(cor, db.PALETA_CORES_CATEGORIAS)
        self.assertNotEqual(cor, db.COR_RESERVADA_SEM_CATEGORIA)

    def test_ct114_consultas_nao_geram_recorrencias(self):
        serie_id, _ = db.criar_serie_recorrente(self.uid, "Luz", 50.0, "2026-09-10", "mensal")
        antes = (self.consultar("SELECT COUNT(*) FROM contas"), self.serie(serie_id)["horizonte_gerado_ate"])
        for ano in (2026, 2027, 2028, 2030):
            db.resumo_do_periodo(self.uid, *main.intervalo_do_periodo("anual", ano))
            db.gastos_por_categoria(self.uid, *main.intervalo_do_periodo("anual", ano))
            db.totais_por_mes(self.uid, f"{ano}-01", f"{ano}-12")
        db.totais_por_ano(self.uid)
        self.assertEqual((self.consultar("SELECT COUNT(*) FROM contas"), self.serie(serie_id)["horizonte_gerado_ate"]),
                         antes)


class TestTelaGrafico(TesteComBancoTemporario):
    def setUp(self):
        super().setUp()
        patcher = mock.patch.object(main, "date", DataFixa)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.uid = self.criar_usuario(email="grafico@sino.com", senha="senha1234")
        self.casa = db.criar_categoria(self.uid, "Casa", "🏡")
        self.lazer = db.criar_categoria(self.uid, "Lazer", "🎭")
        aluguel = db.criar_conta_unica(self.uid, "Aluguel", 1000.0, "2026-09-05", categoria_id=self.casa)
        db.marcar_conta_como_paga(aluguel, "2026-09-05")
        db.criar_conta_unica(self.uid, "Cinema", 490.0, "2026-09-20", categoria_id=self.lazer)
        db.criar_conta_unica(self.uid, "Presente", 60.0, "2026-09-25")       # sem categoria, 3,9%
        db.criar_conta_unica(self.uid, "Agosto", 1000.0, "2026-08-10", categoria_id=self.casa)
        db.criar_conta_unica(self.uid, "Dois anos atrás", 300.0, "2024-12-10")   # sem contas em 2025
        self.serie_id, _ = db.criar_serie_recorrente(self.uid, "Luz", 0.01, "2022-01-10", "mensal",
                                                     data_termino="2022-01")    # sem contas em 2023
        self.pagina = mock.MagicMock()
        self.pagina.controls = []
        self.pagina.width = 1200
        self.pagina.add.side_effect = lambda *controles: self.pagina.controls.extend(controles)

    # ---------------------------------------------------------------- auxiliares
    def controles(self, tipo=None):
        todos = [c for raiz in self.pagina.controls for c in percorrer(raiz)]
        return [c for c in todos if tipo is None or isinstance(c, tipo)]

    def textos(self):
        return [c.value for c in self.controles(ft.Text)]

    def clicar(self, controle):
        controle.on_click(Evento(self.pagina, controle))

    def clicavel_com_texto(self, texto):
        return next(c for c in self.controles((ft.Container, ft.TextButton))
                    if c.on_click is not None and any(isinstance(t, ft.Text) and t.value == texto for t in percorrer(c)))

    def entrar_e_abrir_grafico(self):
        main.main(self.pagina)
        campos = {c.label: c for c in self.controles(ft.TextField)}
        campos["E-mail"].value = "grafico@sino.com"
        campos["Senha"].value = "senha1234"
        self.clicar(next(b for b in self.controles(ft.Button) if b.content == "Entrar"))
        self.clicar(self.clicavel_com_texto("Gráfico"))
        self.assertTrue(any(getattr(c, "data", None) == "tela_grafico" for c in self.controles()))

    def seta(self, icone):
        return next(b for b in self.controles(ft.IconButton) if getattr(b.icon, "icon", None) == icone)

    def barras(self):
        grafico = self.controles(fch.BarChart)[0]
        rotulos = [l.label.value for l in grafico.bottom_axis.labels]
        valores = [g.rods[0].tooltip.text for g in grafico.groups]
        destaque = [g.rods[0].color == cores.grafico_barra_destaque for g in grafico.groups]
        return rotulos, valores, destaque

    # ---------------------------------------------------------------- mensal
    def test_mes_atual_totais_barras_rosca_legenda_e_comparacao(self):
        self.entrar_e_abrir_grafico()
        textos = self.textos()
        self.assertIn("Setembro de 2026", textos)
        self.assertIn("Total do mês", textos)
        self.assertIn("R$ 1.550,00", textos)
        self.assertIn("R$ 1.000,00 de R$ 1.550,00 pagos", textos)
        self.assertIn("64,5%", textos)

        rotulos, valores, destaque = self.barras()
        self.assertEqual(rotulos, ["Abr", "Mai", "Jun", "Jul", "Ago", "Set"])  # CT68
        self.assertEqual(valores, ["R$ 0,00", "R$ 0,00", "R$ 0,00", "R$ 0,00", "R$ 1.000,00", "R$ 1.550,00"])
        self.assertEqual(destaque, [False] * 5 + [True])
        self.assertTrue(all(g.rods[0].selected for g in self.controles(fch.BarChart)[0].groups))  # rótulo fixo

        rosca = self.controles(fch.PieChart)[0]
        self.assertEqual([s.title for s in rosca.sections], ["", "", ""])  # percentuais só na legenda
        self.assertEqual(rosca.sections[-1].color, cores.sem_categoria)
        self.assertIn("R$ 1.550,00", [t.value for t in self.controles(ft.Text)])  # total no centro
        for percentual in ("64,5%", "31,6%"):
            self.assertIn(percentual, textos)
        nomes = [t for t in textos if t in ("Casa", "Lazer", "Sem categoria")]
        self.assertEqual(nomes, ["Casa", "Lazer", "Sem categoria"])  # CT71
        self.assertIn("3,9%", textos)  # continua na legenda
        sem_categoria = next(c for c in self.controles(ft.Text) if c.value == "Sem categoria")
        self.assertEqual(sem_categoria.color, cores.texto_sem_categoria)   # rótulo legível (Etapa 10); a fatia segue #888780

        self.assertIn("Comparado a agosto", textos)
        self.assertIn("▲ 55%", textos)
        self.assertIn("(R$ 550,00 a mais)", textos)

    def test_cartoes_de_totais_com_a_mesma_altura_e_comparacao_em_largura_total(self):
        # 6.13 (E4): os dois cartões de totais viraram UM cartão de resumo em degradê (Total do mês,
        # Total pago, Pendente e a barra); a comparação continua em largura total, agora numa faixa
        # compacta. Mesmos textos e números de antes.
        self.entrar_e_abrir_grafico()
        resumo = next(c for c in self.controles(ft.Container) if c.data == "resumo_do_grafico")
        textos = [t.value for t in percorrer(resumo) if isinstance(t, ft.Text)]
        for rotulo in ("Total do mês", "Total pago", "Pendente"):
            self.assertIn(rotulo, textos)
        self.assertIsInstance(resumo.gradient, ft.LinearGradient)

        corpo = next(c for c in self.controles(ft.Column)
                     if c.horizontal_alignment == ft.CrossAxisAlignment.STRETCH and any(
                         isinstance(filho, ft.Container) and filho.bgcolor == cores.grafico_comparacao_fundo
                         for filho in c.controls))
        comparacao = next(c for c in corpo.controls if isinstance(c, ft.Container)
                          and c.bgcolor == cores.grafico_comparacao_fundo)
        self.assertIs(corpo.controls[-1], comparacao)                         # largura total, por último
        textos = [t.value for t in percorrer(comparacao) if isinstance(t, ft.Text)]
        self.assertIn("Comparado a agosto", textos)
        self.assertIn("▲ 55%", textos)
        self.assertIn("(R$ 550,00 a mais)", textos)
    # ------------------------------------------- lista comparativa (GR01, 27/11/2026)
    # A legenda compacta (6.13, E4: seis maiores + "Outras" + "Ver todas") e o "Comparativo por categoria"
    # (5.48) foram unificados, por decisão da autora, em "Gastos por categoria": rosca + lista de TODAS as
    # categorias com barras horizontais. Os testes abaixo verificam, na nova lista, o que os da legenda
    # verificavam (nome inteiro, valor e percentual alinhados, rosca maior em janela larga, disposição
    # estreita).
    def linhas_da_lista(self):
        return [c for c in self.controles(ft.Container)
                if isinstance(c.data, tuple) and c.data[0] == "linha_categoria"]

    @staticmethod
    def partes(linha):
        """(nome, valor, percentual, barra, marcador) de uma linha da lista."""
        textos = [t for t in percorrer(linha) if isinstance(t, ft.Text)]
        barra = next(c for c in percorrer(linha) if isinstance(c, ft.ProgressBar))
        marcador = next(c for c in percorrer(linha) if isinstance(c, ft.Container) and c is not linha
                        and c.width is not None and c.width == c.height)
        return (*textos[-3:], barra, marcador)

    def legenda(self, nome):
        """(nome, valor, percentual) da linha da lista com esse nome."""
        linha = next(l for l in self.linhas_da_lista() if self.partes(l)[0].value == nome)
        return self.partes(linha)[:3]

    def test_legenda_em_colunas_proximas_e_rosca_maior_em_janela_larga(self):
        # GR01: em janela larga, a lista fica à direita da rosca, com o nome ocupando o espaço livre. Nome
        # nunca cortado, valor e percentual alinhados à direita (percentual em coluna de largura fixa).
        nome_longo = "Assinaturas e serviços online"[:30].ljust(30, "x")
        self.assertEqual(len(nome_longo), 30)
        categoria = db.criar_categoria(self.uid, nome_longo, "📺")
        db.criar_conta_unica(self.uid, "Streaming", 45.0, "2026-09-12", categoria_id=categoria)
        self.entrar_e_abrir_grafico()

        rosca = self.controles(fch.PieChart)[0]
        tamanho = main.layout_do_grafico(self.pagina.width)["tamanho_rosca"]
        self.assertEqual((rosca.width, rosca.height), (tamanho, tamanho))
        self.assertEqual(tamanho, main.GRAFICO_ROSCA_AO_LADO)
        self.assertTrue(main.layout_do_grafico(self.pagina.width)["legenda_ao_lado"])
        linhas = [self.legenda(nome) for nome in ("Casa", "Lazer", nome_longo, "Sem categoria")]
        for nome, valor, percentual in linhas:
            self.assertEqual(percentual.width, 56)                       # coluna alinhada
            self.assertEqual((valor.text_align, percentual.text_align), (ft.TextAlign.RIGHT, ft.TextAlign.RIGHT))
            self.assertTrue(nome.expand)
            self.assertIsNone(nome.max_lines)  # nunca cortado: sem limite de linhas
            self.assertFalse(nome.no_wrap)     # e com quebra de linha permitida
        self.assertEqual(linhas[2][0].value, nome_longo)  # nome completo
        cartao = next(c for c in self.controles(ft.Column) if c.data == "gastos_por_categoria")
        disposicao = next(c for c in percorrer(cartao) if isinstance(c, ft.Row) and rosca in list(percorrer_tudo(c)))
        self.assertEqual(disposicao.vertical_alignment, ft.CrossAxisAlignment.CENTER)   # rosca centrada na vertical
        self.assertTrue(disposicao.controls[1].expand)                                 # a lista ocupa o resto

    def test_janela_estreita_legenda_embaixo_com_quebra_de_linha(self):
        # GR01: em janela estreita a lista fica embaixo da rosca (Column). Cartão estreito: ícone e nome numa
        # linha (o nome com a largura livre), valor e percentual embaixo e a barra na largura toda.
        self.pagina.width = 560
        self.entrar_e_abrir_grafico()
        rosca = self.controles(fch.PieChart)[0]
        self.assertEqual(rosca.width, main.layout_do_grafico(560)["tamanho_rosca"])
        self.assertFalse(main.layout_do_grafico(560)["legenda_ao_lado"])
        nome, valor, percentual = self.legenda("Casa")
        self.assertTrue(nome.expand)          # ocupa o espaço e quebra linha
        self.assertIsNone(nome.width)
        self.assertEqual(percentual.width, 56)
        cartao = next(c for c in self.controles(ft.Column) if c.data == "gastos_por_categoria")
        camada = next(c for c in percorrer(cartao) if isinstance(c, ft.Stack) and c.data == "camada_da_dica")
        corpo = camada.controls[0]
        self.assertIsInstance(corpo, ft.Column)   # rosca em cima, lista embaixo
        self.assertIn(rosca, list(percorrer_tudo(corpo.controls[0])))
        self.assertEqual(corpo.controls[1].data, "area_da_lista_de_categorias")
        # Cartão estreito (320 px): três linhas por categoria; a barra é filha direta (largura toda).
        self.pagina.width = 320
        self.pagina.on_resize(Evento(self.pagina))
        linha = self.linhas_da_lista()[0]
        nome, valor, percentual, barra, _ = self.partes(linha)
        self.assertEqual((nome.value, valor.value, percentual.value), ("Casa", "R$ 1.000,00", "64,5%"))
        self.assertIn(barra, linha.content.controls)
        segunda = linha.content.controls[1]
        self.assertEqual(segunda.controls, [valor, percentual])
        self.assertTrue(valor.expand)

    def test_redimensionar_redesenha_so_quando_o_layout_muda(self):
        # 6.13 (E4): redesenha só quando muda a disposição (layout_do_grafico); a rosca segue o
        # tamanho da disposição.
        self.entrar_e_abrir_grafico()
        largo = main.layout_do_grafico(self.pagina.width)
        self.assertEqual(self.controles(fch.PieChart)[0].width, largo["tamanho_rosca"])
        self.pagina.width = 1000
        self.pagina.on_resize(Evento(self.pagina))
        rosca_1000 = self.controles(fch.PieChart)[0]
        self.assertEqual(rosca_1000.width, main.layout_do_grafico(1000)["tamanho_rosca"])
        self.pagina.width = 1001                      # mesma disposição: nada é refeito
        self.pagina.on_resize(Evento(self.pagina))
        self.assertIs(self.controles(fch.PieChart)[0], rosca_1000)
        self.pagina.width = 400
        self.pagina.on_resize(Evento(self.pagina))
        self.assertEqual(self.controles(fch.PieChart)[0].width, main.layout_do_grafico(400)["tamanho_rosca"])
    def test_layout_de_gastos_por_categoria(self):
        self.assertEqual(main.layout_gastos_por_categoria(1200)["largura_nome"], 240)
        self.assertEqual(main.layout_gastos_por_categoria(700)["tamanho_rosca"], 320)
        self.assertEqual(main.layout_gastos_por_categoria(699)["largura_nome"], None)
        self.assertEqual(main.layout_gastos_por_categoria(250)["tamanho_rosca"], 200)
        self.assertEqual(main.layout_gastos_por_categoria(None)["estreita"], False)

    def test_ct67_mes_vazio(self):
        self.entrar_e_abrir_grafico()
        self.clicar(self.seta(ft.Icons.CHEVRON_RIGHT))
        textos = self.textos()
        self.assertIn("Outubro de 2026", textos)
        self.assertIn("R$ 0,00", textos)
        self.assertIn("0%", textos)
        self.assertIn("Ainda não há dados para exibir neste período.", textos)
        self.assertEqual(self.controles(fch.PieChart), [])  # sem dados artificiais
        self.assertIn("▼ 100%", textos)

    def rosca_e_legenda(self):
        """[(valor da fatia, cor)] da rosca e nomes da legenda, na ordem da tela."""
        rosca = self.controles(fch.PieChart)[0]
        nomes = [t for t in self.textos() if t in ("Casa", "Lazer", "Sem categoria")]
        return [(s.value, s.color) for s in rosca.sections], nomes

    def distribuicao_esperada(self, modo, ano, mes=None):
        itens = db.gastos_por_categoria(self.uid, *main.intervalo_do_periodo(modo, ano, mes))
        return main.distribuicao_por_categoria(
            itens, db.cores_de_exibicao(db.listar_categorias(self.uid)), cores.sem_categoria)

    def test_rosca_usa_a_base_comum_no_mensal_e_no_anual(self):  # Sino 6.9, F3-A
        self.entrar_e_abrir_grafico()
        for modo, ano, mes in (("mensal", 2026, 9), ("anual", 2026, None)):
            with self.subTest(modo=modo):
                if modo == "anual":
                    self.clicar(self.clicavel_com_texto("Anual"))
                esperada = self.distribuicao_esperada(modo, ano, mes)
                secoes, nomes = self.rosca_e_legenda()
                self.assertEqual(secoes, [(i["total"], i["cor_exibicao"]) for i in esperada])
                self.assertEqual(nomes, [i["nome"] for i in esperada])
                self.assertEqual(nomes[-1], "Sem categoria")
                self.assertEqual(secoes[-1][1], cores.sem_categoria)

    # ------------------------------------------- Gastos por categoria unificado (GR01-GR04, 27/11/2026)
    # O "Comparativo por categoria" (5.48; Sino 6.9, F3-F7: colunas, rótulos-botão, medição invisível e
    # rolagem horizontal) foi eliminado por decisão da autora: as informações dele (valor de cada categoria
    # na escala comum, com os dados, a ordem e as cores da rosca) estão agora na lista de "Gastos por
    # categoria". Os testes desta seção verificam o painel unificado.
    def cartao_de_gastos(self):
        return next(c for c in self.controles(ft.Column) if c.data == "gastos_por_categoria")

    def lista_completa(self):
        """[(nome, valor, percentual, fração da barra, cor da barra, cor do marcador)] na ordem da tela."""
        resultado = []
        for linha in self.linhas_da_lista():
            nome, valor, percentual, barra, marcador = self.partes(linha)
            resultado.append((nome.value, valor.value, percentual.value, barra.value, barra.color, marcador.bgcolor))
        return resultado

    def caixa_da_dica(self):
        return next(c for c in self.controles(ft.TransparentPointer)
                    if c.data == "dica_da_fatia" or (isinstance(c.data, tuple) and c.data[0] == "dica_da_fatia"))

    def evento_da_rosca(self, tipo, indice, x=100.0, y=50.0):
        rosca = self.controles(fch.PieChart)[0]
        rosca.on_event(mock.Mock(type=tipo, section_index=indice, local_x=x, local_y=y))

    def test_gr01_um_painel_sem_comparativo_separado(self):
        self.entrar_e_abrir_grafico()
        textos = self.textos()
        self.assertIn("Gastos por categoria", textos)
        self.assertNotIn("Comparativo por categoria", textos)
        self.assertFalse([c for c in self.controles() if getattr(c, "data", None) in (
            "comparativo_por_categoria", "rolagem_do_comparativo", "ver_todas_as_categorias",
            main.MARCA_MEDICAO_INVISIVEL)])
        self.assertFalse([c for c in self.controles() if isinstance(getattr(c, "data", None), tuple)
                          and c.data[0] in ("rotulo_do_comparativo", "linha_legenda")])
        self.assertEqual(len(self.controles(fch.BarChart)), 1)           # só a evolução
        self.assertEqual(len(self.controles(fch.PieChart)), 1)
        self.assertNotIn("Outras", " ".join(t for t in textos if t))     # sem agrupamento artificial

    def test_gr01_dados_ordem_e_cores_da_rosca_no_mensal_e_no_anual(self):
        self.entrar_e_abrir_grafico()
        for modo, ano, mes in (("mensal", 2026, 9), ("anual", 2026, None)):
            with self.subTest(modo=modo):
                if modo == "anual":
                    self.clicar(self.clicavel_com_texto("Anual"))
                esperada = self.distribuicao_esperada(modo, ano, mes)
                rosca = self.controles(fch.PieChart)[0]
                self.assertEqual([(s.value, s.color) for s in rosca.sections],
                                 [(i["total"], i["cor_exibicao"]) for i in esperada])
                lista = self.lista_completa()
                self.assertEqual([l[0] for l in lista], [i["nome"] for i in esperada])        # mesma ordem
                self.assertEqual([l[4] for l in lista], [i["cor_exibicao"] for i in esperada])  # barras
                self.assertEqual([l[5] for l in lista], [i["cor_exibicao"] for i in esperada])  # ícones
                self.assertEqual(lista[-1][0], "Sem categoria")
                self.assertEqual(lista[-1][4], cores.sem_categoria)
        # Totais esperados do ano (Casa 2000, Lazer 490, Sem 60), sem nada recalculado.
        self.assertEqual([l[1] for l in self.lista_completa()], ["R$ 2.000,00", "R$ 490,00", "R$ 60,00"])
        self.assertIn("Distribuição e comparação do total do ano", self.textos())

    def test_gr01_valores_percentuais_sobre_o_total_e_barras_na_escala_comum(self):
        self.entrar_e_abrir_grafico()
        lista = self.lista_completa()
        self.assertEqual([(n, v, p) for n, v, p, *_ in lista],
                         [("Casa", "R$ 1.000,00", "64,5%"), ("Lazer", "R$ 490,00", "31,6%"),
                          ("Sem categoria", "R$ 60,00", "3,9%")])
        # Barra: fração do MAIOR valor (Casa = cheia); percentual: fração do TOTAL (1.550).
        self.assertEqual([l[3] for l in lista], [1.0, 0.49, 0.06])
        self.assertEqual(lista[0][2], "64,5%")                       # não 100%: o percentual é sobre o total
        self.assertIn("Distribuição e comparação do total do mês", self.textos())

    def test_gr01_icones_cores_e_sem_categoria(self):
        self.entrar_e_abrir_grafico()
        casa, lazer, sem = self.linhas_da_lista()
        self.assertEqual(self.partes(casa)[4].content.value, "🏡")
        self.assertEqual(self.partes(lazer)[4].content.value, "🎭")
        nome, _, _, barra, marcador = self.partes(sem)
        self.assertIsNone(marcador.content)                          # sem emoji inventado
        self.assertEqual((marcador.bgcolor, barra.color), (cores.sem_categoria, cores.sem_categoria))
        self.assertEqual(nome.color, cores.texto_sem_categoria)
        self.assertEqual([l.data for l in (casa, lazer, sem)],
                         [("linha_categoria", self.casa), ("linha_categoria", self.lazer), ("linha_categoria", None)])

    def test_valores_pequenos_e_extremos_sem_alteracao(self):
        db.criar_conta_unica(self.uid, "Grande", 1234567890123.45, "2026-11-05", categoria_id=self.casa)
        db.criar_conta_unica(self.uid, "Pequena", 0.01, "2026-11-06", categoria_id=self.lazer)
        antes = self.consultar("SELECT COUNT(*) FROM contas")
        self.entrar_e_abrir_grafico()
        for _ in range(2):
            self.clicar(self.seta(ft.Icons.CHEVRON_RIGHT))                # novembro de 2026
        lista = self.lista_completa()
        self.assertEqual([(n, v, p) for n, v, p, *_ in lista],
                         [("Casa", "R$ 1.234.567.890.123,45", "100%"), ("Lazer", "R$ 0,01", "< 0,1%")])
        self.assertEqual(lista[0][3], 1.0)
        self.assertGreater(lista[1][3], 0)                                # barra mínima, mas proporcional
        self.assertAlmostEqual(lista[1][3], 0.01 / 1234567890123.45)
        rosca = self.controles(fch.PieChart)[0]
        self.assertEqual([s.value for s in rosca.sections], [1234567890123.45, 0.01])
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM contas"), antes)

    def test_funcoes_puras_do_painel(self):
        self.assertEqual(main.fracao_da_barra(490, 1000), 0.49)
        self.assertEqual((main.fracao_da_barra(0, 1000), main.fracao_da_barra(5, 0), main.fracao_da_barra(-1, 5)),
                         (0.0, 0.0, 0.0))
        self.assertEqual(main.fracao_da_barra(1000, 1000), 1.0)
        self.assertEqual(main.percentual_da_categoria(1, 3), "33,3%")
        self.assertEqual(main.percentual_da_categoria(1, 2000), "0,1%")       # 0,05% arredonda para 0,1%
        self.assertEqual(main.percentual_da_categoria(0.99, 2000), "< 0,1%")  # 0,0495%: nunca "0%"
        self.assertEqual(main.percentual_da_categoria(0.01, 1e12), "< 0,1%")
        self.assertEqual((main.percentual_da_categoria(0, 10), main.percentual_da_categoria(5, 0)), ("—", "—"))
        self.assertEqual(main.percentual_da_categoria(10, 10), "100%")
        # GR04: altura natural enquanto cabe; senão, a área fixa (largo: 7 linhas; estreito: 4).
        self.assertIsNone(main.altura_da_lista_de_categorias(7))
        self.assertEqual(main.altura_da_lista_de_categorias(8), main.ALTURA_LISTA_CATEGORIAS)
        self.assertEqual(main.altura_da_lista_de_categorias(33), main.ALTURA_LISTA_CATEGORIAS)
        self.assertIsNone(main.altura_da_lista_de_categorias(4, estreito=True))
        self.assertEqual(main.altura_da_lista_de_categorias(5, estreito=True), main.ALTURA_LISTA_CATEGORIAS)
        self.assertIsNone(main.altura_da_lista_de_categorias(0))

    # ---- GR04: rolagem independente da lista
    def criar_muitas_categorias(self, quantidade=12):
        for n in range(quantidade):
            categoria = db.criar_categoria(self.uid, f"Categoria fictícia {n:02d}")
            db.criar_conta_unica(self.uid, f"Conta {n}", 100.0 + n, "2026-09-10", categoria_id=categoria)

    def area_da_lista(self):
        return next(c for c in self.controles(ft.Container) if c.data == "area_da_lista_de_categorias")

    def test_gr04_muitas_categorias_numa_area_com_rolagem_propria(self):
        self.criar_muitas_categorias(28)                                  # Casa + Lazer + 28 = 30, + Sem categoria
        self.entrar_e_abrir_grafico()
        area = self.area_da_lista()
        self.assertEqual(area.height, main.ALTURA_LISTA_CATEGORIAS)       # o cartão não cresce
        lista = area.content
        self.assertEqual(lista.data, "lista_de_categorias")
        self.assertIsInstance(lista.scroll, ft.Scrollbar)
        self.assertTrue(lista.scroll.thumb_visibility and lista.scroll.interactive)   # visível e arrastável
        nomes = [l[0] for l in self.lista_completa()]
        self.assertEqual(len(nomes), 31)                                  # todas acessíveis, sem limite
        self.assertEqual((nomes[0], nomes[-1]), ("Casa", "Sem categoria"))
        self.assertIn("31 categorias", self.textos())
        # Só a lista rola: a rosca fica fora dela, com o tamanho de sempre; nenhuma outra rolagem no cartão.
        rosca = self.controles(fch.PieChart)[0]
        self.assertNotIn(rosca, list(percorrer_tudo(lista)))
        self.assertEqual(rosca.width, main.layout_do_grafico(self.pagina.width)["tamanho_rosca"])
        rolaveis = [c for c in percorrer(self.cartao_de_gastos()) if getattr(c, "scroll", None) is not None]
        self.assertEqual(rolaveis, [lista])
        # A barra de rolagem não cobre o percentual (folga à direita de cada linha).
        self.assertTrue(all(l.padding.right == main.GRAFICO_FOLGA_DA_BARRA_DE_ROLAGEM for l in self.linhas_da_lista()))
        # A rolagem geral da tela continua.
        self.assertTrue(any(isinstance(c, ft.Column) and c.scroll == ft.ScrollMode.AUTO and c.expand
                            for c in self.controles(ft.Column)))

    def test_gr04_poucas_categorias_com_a_altura_natural(self):
        self.entrar_e_abrir_grafico()
        self.assertIsNone(self.area_da_lista().height)
        self.assertEqual(len(self.linhas_da_lista()), 3)

    def test_gr04_limite_de_categorias_com_valores_muito_diferentes(self):
        # 30 personalizáveis (contando as do teste), as 2 padrão e Sem categoria; valores de 0,01 a milhões.
        db.garantir_categorias_padrao()                                   # "Cartão de crédito" e "Compras à vista"
        personalizaveis = [c for c in db.listar_categorias(self.uid) if not c.get("chave")]
        self.criar_muitas_categorias(30 - len(personalizaveis))
        self.assertEqual(len([c for c in db.listar_categorias(self.uid) if not c.get("chave")]), 30)
        for modalidade, valor in (("credito", 2_500_000.0), ("avista", 0.01)):
            categoria = db.categoria_padrao_da_modalidade(self.uid, modalidade)["id"]
            db.criar_conta_unica(self.uid, f"Conta {modalidade}", valor, "2026-09-11", categoria_id=categoria)
        self.entrar_e_abrir_grafico()
        self.assertEqual(len(self.linhas_da_lista()), 33)
        lista = self.lista_completa()
        esperada = self.distribuicao_esperada("mensal", 2026, 9)
        self.assertEqual([l[0] for l in lista], [i["nome"] for i in esperada])
        self.assertEqual(lista[0][3], 1.0)
        self.assertTrue(all(0 < l[3] <= 1 for l in lista))
        self.assertEqual(sum(i["total"] for i in esperada), db.resumo_do_periodo(
            self.uid, *main.intervalo_do_periodo("mensal", 2026, 9))[0])  # nenhuma duplicidade
        cores_ = [l[4] for l in lista if l[0] != "Sem categoria"]
        self.assertEqual(len(cores_), len(set(cores_)))                  # cores distintas por categoria

    # ---- GR03: dica das fatias
    def test_gr03_dica_mostra_cor_nome_valor_e_percentual(self):
        self.entrar_e_abrir_grafico()
        caixa = self.caixa_da_dica()
        self.assertFalse(caixa.visible)
        camada = next(c for c in self.controles(ft.Stack) if c.data == "camada_da_dica")
        self.assertIs(camada.controls[-1], caixa)                        # por cima da rosca e da lista
        self.assertIsInstance(caixa, ft.TransparentPointer)              # não intercepta o ponteiro
        camada.on_size_change(mock.Mock(width=900.0, height=344.0))      # medição real da camada
        self.pagina.update.reset_mock()
        self.evento_da_rosca(fch.ChartEventType.POINTER_HOVER, 1, 100.0, 50.0)
        caixa = self.caixa_da_dica()
        self.assertTrue(caixa.visible)
        self.assertEqual(caixa.data, ("dica_da_fatia", self.lazer))
        textos = [t.value for t in percorrer(caixa) if isinstance(t, ft.Text)]
        self.assertEqual(textos, ["Lazer", "R$ 490,00 · 31,6%"])
        bolinha = next(c for c in percorrer(caixa) if isinstance(c, ft.Container) and c.width == 12)
        esperada = self.distribuicao_esperada("mensal", 2026, 9)
        self.assertEqual(bolinha.bgcolor, esperada[1]["cor_exibicao"])
        # Rosca à esquerda, centrada na vertical da camada (344): (100, 50) -> (100, 102) na camada; a dica
        # fica à direita e abaixo do cursor, a 14 px.
        self.assertEqual((caixa.left, caixa.top), (114.0, 116.0))
        self.pagina.update.assert_called()
        # Outra fatia: atualiza; furo central / fora das fatias: esconde; sair da rosca: esconde.
        self.evento_da_rosca(fch.ChartEventType.POINTER_HOVER, 0, 30.0, 120.0)
        self.assertEqual([t.value for t in percorrer(self.caixa_da_dica()) if isinstance(t, ft.Text)],
                         ["Casa", "R$ 1.000,00 · 64,5%"])
        self.evento_da_rosca(fch.ChartEventType.POINTER_HOVER, -1)
        self.assertFalse(self.caixa_da_dica().visible)
        self.evento_da_rosca(fch.ChartEventType.POINTER_HOVER, 2)
        self.assertTrue(self.caixa_da_dica().visible)
        self.evento_da_rosca(fch.ChartEventType.POINTER_EXIT, 2)
        self.assertFalse(self.caixa_da_dica().visible)
        # Toque (dispositivo sensível ao toque): o toque na fatia mostra a dica.
        self.evento_da_rosca(fch.ChartEventType.TAP_DOWN, 2, 120.0, 120.0)
        self.assertEqual(self.caixa_da_dica().data, ("dica_da_fatia", None))
        self.assertIn("Sem categoria", [t.value for t in percorrer(self.caixa_da_dica()) if isinstance(t, ft.Text)])
        # Fora do intervalo de fatias (evento sem posição): esconde, sem erro.
        self.evento_da_rosca(fch.ChartEventType.POINTER_HOVER, 7)
        self.assertFalse(self.caixa_da_dica().visible)

    def test_gr03_dica_sem_atualizacao_desnecessaria_e_no_estreito(self):
        self.pagina.width = 380
        self.entrar_e_abrir_grafico()
        self.pagina.update.reset_mock()
        self.evento_da_rosca(fch.ChartEventType.POINTER_HOVER, -1)        # já escondida: nada a redesenhar
        self.pagina.update.assert_not_called()
        camada = next(c for c in self.controles(ft.Stack) if c.data == "camada_da_dica")
        tamanho = main.layout_do_grafico(380)["tamanho_rosca"]
        camada.on_size_change(mock.Mock(width=260.0, height=900.0))
        self.evento_da_rosca(fch.ChartEventType.POINTER_HOVER, 0, tamanho - 10.0, 20.0)
        caixa = self.caixa_da_dica()
        # Rosca centrada na largura da camada; sem espaço à direita do cursor, a dica fica à esquerda,
        # dentro da camada, abaixo da altura do cursor.
        self.assertGreaterEqual(caixa.left, 0)
        self.assertLessEqual(caixa.left + main.GRAFICO_DICA_LARGURA, 260.0)
        self.assertEqual(caixa.top, 20.0 + main.GRAFICO_DICA_DISTANCIA)

    def test_posicao_da_dica_dentro_da_area_e_fora_do_cursor(self):
        pos = main.posicao_da_dica
        self.assertEqual(pos(10, 10, 200, 60, (0, 0, 600, 300)), (24, 24))          # à direita e abaixo
        self.assertEqual(pos(500, 10, 200, 60, (0, 0, 600, 300)), (286, 24))        # à esquerda
        self.assertEqual(pos(500, 280, 200, 60, (0, 0, 600, 300)), (286, 240))      # em cima do limite inferior
        self.assertEqual(pos(130, 20, 200, 60, (0, 0, 260, 300)), (30, 34))         # abaixo, centrada
        self.assertEqual(pos(130, 280, 200, 60, (0, 0, 260, 300)), (30, 206))       # acima
        for area in ((0, 0, 600, 300), (0, 0, 260, 400), (0, 0, 240, 240)):
            for x in range(0, int(area[2]) + 1, 20):
                for y in range(0, int(area[3]) + 1, 20):
                    esquerda, topo = pos(x, y, 200, 78, area)
                    with self.subTest(area=area, x=x, y=y):
                        self.assertGreaterEqual(esquerda, area[0])
                        self.assertLessEqual(esquerda + 200, area[2])
                        self.assertGreaterEqual(topo, area[1])
                        self.assertLessEqual(topo + 78, area[3])
                        dentro = esquerda <= x <= esquerda + 200 and topo <= y <= topo + 78
                        self.assertFalse(dentro)                             # nunca sob o cursor
        self.assertEqual(main.altura_estimada_da_dica("Casa"), 60)
        self.assertEqual(main.altura_estimada_da_dica("Assinaturas e serviços online"), 78)

    # ---- GR02: evolução abaixo, em largura total
    def test_gr02_evolucao_logo_abaixo_em_largura_total(self):
        self.entrar_e_abrir_grafico()
        corpo = next(c for c in self.controles(ft.Column)
                     if any(getattr(f, "data", None) == "resumo_do_grafico" for f in c.controls))
        ordem = []
        for bloco in corpo.controls:
            internos = list(percorrer(bloco))
            if any(getattr(c, "data", None) == "resumo_do_grafico" for c in internos):
                ordem.append("resumo")
            elif any(getattr(c, "data", None) == "gastos_por_categoria" for c in internos):
                ordem.append("categorias")
            elif any(isinstance(c, fch.BarChart) for c in internos):
                ordem.append("evolucao")
            elif any(getattr(c, "data", None) == "comparacao_com_anterior" for c in internos):
                ordem.append("comparacao")
        self.assertEqual(ordem, ["resumo", "categorias", "evolucao", "comparacao"])
        self.assertFalse(any(isinstance(b, ft.Row) for b in corpo.controls))   # nada lado a lado
        evolucao = self.controles(fch.BarChart)[0]
        self.assertIsNone(evolucao.width)                                     # largura total
        self.assertEqual((evolucao.height, evolucao.groups[0].rods[0].width), (260, 56))   # janela larga
        self.assertEqual(evolucao.group_alignment, ft.MainAxisAlignment.SPACE_AROUND)
        for largura, esperado in ((800, (230, 46)), (380, (230, 26))):
            self.pagina.width = largura
            self.pagina.on_resize(Evento(self.pagina))
            evolucao = self.controles(fch.BarChart)[0]
            self.assertEqual((evolucao.height, evolucao.groups[0].rods[0].width), esperado, largura)
        self.assertTrue(main.layout_do_grafico(1200)["evolucao_larga"])
        self.assertFalse(main.layout_do_grafico(800)["evolucao_larga"])

    def test_evolucao_dos_gastos_inalterada(self):
        self.entrar_e_abrir_grafico()
        evolucao = self.controles(fch.BarChart)[0]
        self.assertIsNone(evolucao.tooltip.max_width)
        self.assertFalse(evolucao.tooltip.fit_inside_horizontally or evolucao.tooltip.fit_inside_vertically)
        self.assertEqual(evolucao.max_y, 1550.0 * 1.3)
        self.assertTrue(all(g.rods[0].border_side is None for g in evolucao.groups))

    def test_gastos_por_categoria_sem_contas_e_sem_gerar_ocorrencias(self):
        antes = self.consultar("SELECT COUNT(*) FROM contas")
        self.entrar_e_abrir_grafico()
        for _ in range(3):
            self.clicar(self.seta(ft.Icons.CHEVRON_RIGHT))             # outubro a dezembro, sem contas
            self.assertEqual(self.linhas_da_lista(), [])
            self.assertEqual(self.controles(fch.PieChart), [])
            self.assertEqual(len(self.controles(fch.BarChart)), 1)     # só a evolução
            self.assertIn("Gastos por categoria", self.textos())
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM contas"), antes)

    # ---------------------------------------------------------------- anual
    def test_modo_anual_e_navegacao_so_entre_anos_com_contas(self):
        self.entrar_e_abrir_grafico()
        self.clicar(self.clicavel_com_texto("Anual"))
        textos = self.textos()
        self.assertIn("2026", textos)
        self.assertIn("Total do ano", textos)
        self.assertIn("R$ 2.550,00", textos)
        rotulos, _, destaque = self.barras()
        self.assertEqual(rotulos, ["2022", "2024", "2026"])  # CT69; perspectiva anual acompanha o modo
        self.assertEqual(destaque, [False, False, True])
        self.assertIn("Comparado a 2025", textos)          # ano imediatamente anterior
        self.assertIn("Não há base de comparação", textos)  # 2025 sem contas (CT79)
        self.assertIn("(R$ 2.550,00 a mais)", textos)

        self.assertTrue(self.seta(ft.Icons.CHEVRON_RIGHT).disabled)
        self.clicar(self.seta(ft.Icons.CHEVRON_LEFT))
        self.assertIn("2024", self.textos())  # pula 2025, sem contas
        self.clicar(self.seta(ft.Icons.CHEVRON_LEFT))
        self.assertIn("2022", self.textos())
        self.assertTrue(self.seta(ft.Icons.CHEVRON_LEFT).disabled)

    def test_seis_meses_no_modo_anual_vai_de_julho_a_dezembro(self):
        self.entrar_e_abrir_grafico()
        self.clicar(self.clicavel_com_texto("Anual"))
        self.clicar(self.clicavel_com_texto("6 meses"))
        rotulos, valores, destaque = self.barras()
        self.assertEqual(rotulos, ["Jul", "Ago", "Set", "Out", "Nov", "Dez"])
        self.assertEqual(valores[1:3], ["R$ 1.000,00", "R$ 1.550,00"])
        self.assertNotIn(True, destaque)
        self.assertIn("2026", self.textos())  # o período geral não muda

    def test_ct114_abrir_e_navegar_nao_gera_recorrencias(self):
        serie_id, _ = db.criar_serie_recorrente(self.uid, "Internet", 99.0, "2026-09-12", "mensal")
        antes = (self.consultar("SELECT COUNT(*) FROM contas"), self.serie(serie_id)["horizonte_gerado_ate"])
        self.entrar_e_abrir_grafico()
        for _ in range(30):
            self.clicar(self.seta(ft.Icons.CHEVRON_RIGHT))
        self.assertIn("Março de 2029", self.textos())
        self.clicar(self.clicavel_com_texto("Anual"))
        self.assertEqual((self.consultar("SELECT COUNT(*) FROM contas"), self.serie(serie_id)["horizonte_gerado_ate"]),
                         antes)

    def test_ct75_sem_categoria_nao_aparece_em_categorias(self):
        self.entrar_e_abrir_grafico()
        self.clicar(self.clicavel_com_texto("Categorias"))
        self.assertNotIn("Sem categoria", self.textos())


if __name__ == "__main__":
    unittest.main()
