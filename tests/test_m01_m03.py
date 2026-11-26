"""
M01–M03 (25/11/2026) -- melhorias da F1 Supercontas, sobre páginas falsas e bancos temporários
("hoje" = 15/09/2026, DataFixa).

M01: o calendário de vencimento da criação (Conta comum nos quatro tipos e Superconta) abre na
     competência exibida em Início enquanto o campo está vazio; abrir não preenche nada, cancelar não
     muda o campo, uma data escolhida é preservada ao reabrir e é a que se grava. Entradas sem
     competência (tela Categorias) e os calendários com outra finalidade (Editar conta, data da compra)
     continuam como antes.
M02: as compras (contas descendentes) nos Detalhes da superconta usam o mesmo avatar_categoria das
     contas comuns de Início, com a categoria efetiva da compra (a própria; sem ela, a herdada da
     superconta, a mesma do chip); sem categoria nenhuma, o avatar padrão; "Compras não detalhadas"
     continua com o ícone de ação.
M03: a coluna de valor da linha de conta de Início tem a largura do próprio valor ("Valor pendente" e
     valores altos numa linha só), alinhada à direita na linha larga e à esquerda na empilhada.
"""
import unittest
from datetime import date, datetime

from apoio_banco import db
import supercontas  # noqa: E402  (pasta database/ entra no caminho por apoio_banco)
from test_f1_supercontas import criar_lancamento_prototipo
from test_legibilidade_temas import TesteDeLegibilidade, percorrer_com_fundo
from test_sessao_tema import CLARO, ESCURO, PaginaFalsa, ft, main
from test_tela_principal import Evento

HOJE = date(2026, 9, 15)


def todos_de(raiz):
    """Todos os controles sob `raiz`, inclusive os ícones dentro dos campos (suffix_icon) e os
    conteúdos de Semantics, que percorrer_com_fundo não visita."""
    saida = []
    for c, _ in percorrer_com_fundo(raiz, "#000000"):
        saida.append(c)
        extra = getattr(c, "suffix_icon", None)
        if isinstance(extra, ft.Control):
            saida.extend(todos_de(extra))
    return saida


def textos_sob(controle):
    pilha, saida = [controle], []
    while pilha:
        c = pilha.pop()
        if isinstance(c, ft.Text):
            saida.append(c.value)
        for a in ("content", "controls"):
            f = getattr(c, a, None)
            pilha.extend(f if isinstance(f, list) else [f] if isinstance(f, ft.Control) else [])
    return saida


# ============================================================================ M01 -- função pura
class TestM01DataInicial(unittest.TestCase):
    f = staticmethod(main.data_inicial_do_calendario)

    def test_sem_competencia_ou_no_mes_de_hoje_abre_em_hoje(self):
        hoje = date(2026, 11, 25)
        self.assertEqual(self.f(None, hoje), hoje)
        self.assertEqual(self.f((2026, 11), hoje), hoje)

    def test_competencia_anterior_futura_e_virada_de_ano(self):
        hoje = date(2026, 11, 25)
        self.assertEqual(self.f((2026, 10), hoje), date(2026, 10, 25))
        self.assertEqual(self.f((2026, 12), hoje), date(2026, 12, 25))
        self.assertEqual(self.f((2027, 1), hoje), date(2027, 1, 25))
        self.assertEqual(self.f((2025, 12), hoje), date(2025, 12, 25))

    def test_meses_curtos_fevereiro_e_bissexto(self):
        dia31 = date(2026, 1, 31)
        self.assertEqual(self.f((2026, 2), dia31), date(2026, 2, 28))
        self.assertEqual(self.f((2028, 2), dia31), date(2028, 2, 29))   # bissexto
        self.assertEqual(self.f((2026, 4), dia31), date(2026, 4, 30))
        self.assertEqual(self.f((2026, 3), dia31), date(2026, 3, 31))
        self.assertEqual(self.f((2027, 2), date(2028, 2, 29)), date(2027, 2, 28))

    def test_limites_do_calendario(self):
        hoje = date(2026, 11, 25)
        self.assertEqual(self.f((1999, 5), hoje), date(2000, 1, 1))
        self.assertEqual(self.f((2101, 5), hoje), date(2100, 12, 31))


# ============================================================================ M01 -- telas
class TestM01Calendario(TesteDeLegibilidade):
    def setUp(self):
        super().setUp()
        db.inicializar_categorias_padrao(self.bia)
        self.cat = {c["nome"]: c["id"] for c in db.listar_categorias(self.bia)}
        self.conta_luz = db.criar_conta_unica(self.bia, "Luz", 120.0, "2026-09-25", categoria_id=self.cat["Moradia"])

    def abrir(self, delta_meses=0):
        pagina, _ = self.abrir_app()
        self.entrar(pagina, "bia@sino.com", "senha5678")
        seta = "proximo_mes" if delta_meses > 0 else "mes_anterior"
        for _ in range(abs(delta_meses)):
            self.clicar(pagina, self.por_data(pagina, seta))
        return pagina

    def todos(self, pagina):
        return [c for r in pagina.controls for c in todos_de(r)]

    def por_data(self, pagina, data):
        return next(c for c in self.todos(pagina) if getattr(c, "data", None) == data)

    def nova_conta(self, pagina):
        self.clicar(pagina, self.por_data(pagina, "nova_conta"))

    def abrir_calendario(self, pagina, data_botao="escolher_data_nova_conta"):
        antes = len(pagina.dialogos)
        self.clicar(pagina, self.por_data(pagina, data_botao))
        self.assertEqual(len(pagina.dialogos), antes + 1)
        seletor = pagina.dialogos[-1]
        self.assertIsInstance(seletor, ft.DatePicker)
        self.assertTrue(seletor.open)
        return seletor

    @staticmethod
    def valor_de(seletor):
        v = seletor.value
        return v.date() if isinstance(v, datetime) else v

    def confirmar(self, pagina, seletor, ano=None, mes=None, dia=None):
        """OK do calendário: com (ano, mes, dia) a pessoa escolheu outro dia; sem, confirmou o marcado."""
        if ano:
            seletor.value = datetime(ano, mes, dia)
        elif not isinstance(seletor.value, datetime):
            # O Flutter devolve sempre um datetime, gravado direto em _values (patch_dataclass). Pelo Python,
            # o Flet ignoraria um datetime "igual" ao date marcado, por isso o None antes.
            v = seletor.value
            seletor.value = None
            seletor.value = datetime(v.year, v.month, v.day)
        seletor.on_change(Evento(pagina, seletor))
        pagina.pop_dialog()

    def campo_data(self, pagina):
        return self.por_data(pagina, "data_nova_conta")

    def campo(self, pagina, rotulo_inicio):
        return next(c for c in self.todos(pagina) if isinstance(c, ft.TextField) and (c.label or "").startswith(rotulo_inicio))

    def test_abre_na_competencia_de_inicio(self):
        for delta, esperado in ((-1, date(2026, 8, 15)), (0, HOJE), (1, date(2026, 10, 15)),
                                (3, date(2026, 12, 15)), (4, date(2027, 1, 15))):
            with self.subTest(delta=delta):
                pagina = self.abrir(delta)
                self.nova_conta(pagina)
                seletor = self.abrir_calendario(pagina)
                self.assertEqual(self.valor_de(seletor), esperado)
                self.assertEqual((seletor.first_date.date() if isinstance(seletor.first_date, datetime)
                                  else seletor.first_date), date(2000, 1, 1))   # navegação livre
                self.assertFalse(self.campo_data(pagina).value)                  # abrir não preenche

    def test_quatro_tipos_da_conta_comum(self):
        for tipo in ("unica", "parcelada", "mensal", "anual"):
            with self.subTest(tipo=tipo):
                pagina = self.abrir(1)                                           # outubro/2026
                self.nova_conta(pagina)
                self.clicar(pagina, self.por_data(pagina, f"tipo_conta_{tipo}"))
                seletor = self.abrir_calendario(pagina)
                self.assertEqual(self.valor_de(seletor), date(2026, 10, 15))
                self.assertFalse(self.campo_data(pagina).value)

    def test_cancelar_navegar_e_reabrir(self):
        pagina = self.abrir(-1)                                                  # agosto/2026
        self.nova_conta(pagina)
        self.clicar(pagina, self.por_data(pagina, "tipo_conta_mensal"))
        seletor = self.abrir_calendario(pagina)
        pagina.pop_dialog()                                                      # Cancelar
        self.assertFalse(self.campo_data(pagina).value)
        seletor = self.abrir_calendario(pagina)
        self.assertEqual(self.valor_de(seletor), date(2026, 8, 15))              # continua na competência
        self.confirmar(pagina, seletor, 2027, 2, 3)                              # navegou para outro ano
        self.assertEqual(self.campo_data(pagina).value, "03/02/2027")
        seletor = self.abrir_calendario(pagina)
        self.assertEqual(self.valor_de(seletor), date(2027, 2, 3))               # reabre na escolhida
        pagina.pop_dialog()                                                      # Cancelar de novo
        self.assertEqual(self.campo_data(pagina).value, "03/02/2027")

    def salvar_conta(self, pagina, nome, valor="75,50"):
        self.campo(pagina, "Nome").value = nome
        valor_campo = self.campo(pagina, "Valor")
        valor_campo.value = valor
        if valor_campo.on_change:
            valor_campo.on_change(Evento(pagina, valor_campo))
        self.clicar(pagina, self.por_data(pagina, "salvar_nova_conta"))

    def test_persistencia_mensal_e_unica(self):
        # O teste interrompido pela queda de energia: Outubro -> Mensal -> 10/12/2026 -> Salvar.
        pagina = self.abrir(1)
        self.nova_conta(pagina)
        self.clicar(pagina, self.por_data(pagina, "tipo_conta_mensal"))
        self.confirmar(pagina, self.abrir_calendario(pagina), 2026, 12, 10)
        self.salvar_conta(pagina, "M01 mensal")
        datas = [r[0] for r in self.consultar(
            "SELECT data_vencimento FROM contas WHERE nome = 'M01 mensal' ORDER BY data_vencimento")]
        self.assertEqual(datas[0], "2026-12-10")
        self.assertTrue(all(d.endswith("-10") for d in datas))
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM series_recorrencia WHERE nome = 'M01 mensal'")[0][0], 1)
        # Única em janeiro/2027 confirmando o dia já marcado (OK sem trocar o dia).
        pagina = self.abrir(4)
        self.nova_conta(pagina)
        self.confirmar(pagina, self.abrir_calendario(pagina))
        self.assertEqual(self.campo_data(pagina).value, "15/01/2027")
        self.salvar_conta(pagina, "M01 unica", "10,00")
        self.assertEqual(self.consultar("SELECT data_vencimento FROM contas WHERE nome = 'M01 unica'"),
                         [("2027-01-15",)])

    def test_superconta(self):
        pagina = self.abrir(2)                                                   # novembro/2026
        self.nova_conta(pagina)
        self.clicar(pagina, self.por_data(pagina, "modo_superconta"))
        self.clicar(pagina, self.por_data(pagina, "modalidade_credito"))  # F1 À Vista, E5: na Nova superconta, À vista vem escolhida
        campo = self.campo(pagina, "Vencimento da fatura")
        seletor = self.abrir_calendario(pagina, "escolher_data_superconta")
        self.assertEqual(self.valor_de(seletor), date(2026, 11, 15))
        pagina.pop_dialog()
        self.assertFalse(campo.value)
        self.confirmar(pagina, self.abrir_calendario(pagina, "escolher_data_superconta"), 2026, 11, 10)
        self.assertEqual(campo.value, "10/11/2026")
        seletor = self.abrir_calendario(pagina, "escolher_data_superconta")
        self.assertEqual(self.valor_de(seletor), date(2026, 11, 10))
        pagina.pop_dialog()
        self.campo(pagina, "Nome da superconta").value = "M01 Cartão"
        self.campo(pagina, "Valor total da fatura").value = "500,00"
        self.clicar(pagina, self.por_data(pagina, "salvar_superconta"))
        self.assertEqual(self.consultar("SELECT dia_vencimento FROM f1_supercontas WHERE nome = 'M01 Cartão'"),
                         [(10,)])
        self.assertEqual(self.por_data(pagina, "f1_competencia").value, "Fatura de novembro de 2026")

    def test_entrada_pela_tela_categorias_continua_em_hoje(self):
        pagina = self.abrir(3)
        self.clicar(pagina, self.por_data(pagina, ("aba", "categorias")))
        botao = next(c for c in self.todos(pagina) if isinstance(c, ft.IconButton)
                     and c.tooltip == "Nova conta nesta categoria")
        self.clicar(pagina, botao)
        self.assertEqual(self.valor_de(self.abrir_calendario(pagina)), HOJE)

    def test_calendario_de_editar_conta_nao_muda(self):
        pagina = self.abrir(1)                                                   # outubro; a Luz é de setembro
        self.clicar(pagina, self.por_data(pagina, "mes_anterior"))
        editar = next(c for c in self.todos(pagina) if isinstance(c, ft.IconButton) and c.tooltip == "Editar conta")
        self.clicar(pagina, editar)
        raizes = [d for d in pagina.dialogos if d.open] + list(pagina.controls)
        lapis = next(c for r in raizes for c in todos_de(r) if isinstance(c, ft.IconButton)
                     and getattr(c.icon, "semantics_label", None) == "Editar data de vencimento")
        lapis.on_click(Evento(pagina, lapis))
        seletor = pagina.dialogos[-1]
        self.assertIsInstance(seletor, ft.DatePicker)
        self.assertIsNone(seletor.value)          # como antes de M01: nada é imposto ao calendário de edição

    def consultar(self, sql, args=()):
        con = db.conectar()
        try:
            return con.execute(sql, args).fetchall()
        finally:
            con.close()


# ============================================================================ M02
class TestM02Avatares(TesteDeLegibilidade):
    def setUp(self):
        super().setUp()
        self.dados = {u: self.popular(u) for u in (self.bia, self.ana)}

    def popular(self, usuario):
        db.inicializar_categorias_padrao(usuario)
        self.cats = {c["nome"]: c for c in db.listar_categorias(usuario)}
        cat = {n: c["id"] for n, c in self.cats.items()}
        self.presentes = db.criar_categoria(usuario, "Presentes", None, "#A3410B")   # personalizada sem emoji
        self.viagem = db.criar_categoria(usuario, "Viagem", "🧳", "#0B6E4F")         # personalizada com emoji
        supercontas.garantir_tabelas()
        self.sc = supercontas.criar_superconta(usuario, "Cartão", 900.0, "2026-09-20")  # E2: "Cartão de crédito" automática
        self.compras = {
            "Mercado": criar_lancamento_prototipo(self.sc, "Mercado", 100.0, "unica", "2026-09", categoria_id=cat["Moradia"]),
            "TV": criar_lancamento_prototipo(self.sc, "TV", 300.0, "parcelada", "2026-09", categoria_id=cat["Lazer"], parcelas=3),
            "Streaming": criar_lancamento_prototipo(self.sc, "Streaming", 40.0, "mensal", "2026-09",
                                                    categoria_id=cat["Assinaturas"]),
            "Seguro": criar_lancamento_prototipo(self.sc, "Seguro", 60.0, "anual", "2026-09", categoria_id=self.viagem),
            "Lembrança": criar_lancamento_prototipo(self.sc, "Lembrança", 30.0, "unica", "2026-09",
                                                    categoria_id=self.presentes),
            "Herdada": criar_lancamento_prototipo(self.sc, "Herdada", 20.0, "unica", "2026-09"),
        }
        self.sc2 = supercontas.criar_superconta(usuario, "Sem cat", 100.0, "2026-09-22")
        self.sem = criar_lancamento_prototipo(self.sc2, "Avulsa", 50.0, "unica", "2026-09")
        db.criar_conta_unica(usuario, "Aluguel", 900.0, "2026-09-25", categoria_id=cat["Moradia"])
        db.criar_conta_unica(usuario, "Comum sem categoria", 10.0, "2026-09-26")
        return self.compras, self.sem

    def abrir(self, escuro=False, largura=1000):
        usuario, email, senha = (self.ana, "ana@sino.com", "senha1234") if escuro else (self.bia, "bia@sino.com", "senha5678")
        self.compras, self.sem = self.dados[usuario]
        pagina = PaginaFalsa().configurar()
        pagina.width = largura
        main.main(pagina)
        self.entrar(pagina, email, senha)
        return pagina

    def linha_inicio(self, pagina, nome):
        return next(c for c in self.todos(pagina) if isinstance(c, ft.Container)
                    and c.data in ("linha_conta", "linha_conta_empilhada")
                    and any(isinstance(t, ft.Text) and t.value == nome for t in todos_de(c)))

    def detalhes(self, pagina, nome):
        self.clicar(pagina, self.linha_inicio(pagina, nome))
        self.assertTrue(any(getattr(c, "data", None) == "f1_tela_detalhes_superconta" for c in self.todos(pagina)))

    def avatar(self, raiz):
        return next(c for c in todos_de(raiz) if getattr(c, "data", None) in ("avatar_categoria", "avatar_sem_categoria"))

    def linha_compra(self, pagina, conta_id):
        return next(c for c in self.todos(pagina) if getattr(c, "data", None) == f"f1_compra_{conta_id}")

    @staticmethod
    def assinatura(avatar):
        conteudo = avatar.content
        texto = tuple(textos_sob(avatar)) or getattr(conteudo, "icon", None)
        grad = tuple(avatar.gradient.colors) if avatar.gradient else None
        return (avatar.data, avatar.bgcolor, grad, texto, avatar.width)

    def test_cada_compra_com_a_sua_categoria_e_o_mesmo_avatar_das_contas_comuns(self):
        pagina = self.abrir()
        avatar_aluguel = self.assinatura(self.avatar(self.linha_inicio(pagina, "Aluguel")))
        self.detalhes(pagina, "Cartão")
        av = {n: self.avatar(self.linha_compra(pagina, i)) for n, i in self.compras.items()}
        # Mesma categoria (Moradia) => avatar idêntico ao da conta comum de Início (mesmo componente).
        self.assertEqual(self.assinatura(av["Mercado"]), avatar_aluguel)
        esperados = {"Mercado": "Moradia", "TV": "Lazer", "Streaming": "Assinaturas", "Seguro": "Viagem",
                     "Lembrança": "Presentes"}
        cats = {c["nome"]: c for c in db.listar_categorias(self.bia)}
        for nome, categoria in esperados.items():
            with self.subTest(compra=nome):
                self.assertEqual(av[nome].data, "avatar_categoria")
                self.assertEqual(av[nome].bgcolor, cats[categoria]["cor"])
        self.assertEqual(len({a.bgcolor for n, a in av.items() if n in esperados}), 5)  # categorias diferentes
        self.assertEqual(textos_sob(av["Seguro"]), ["🧳"])
        self.assertEqual(textos_sob(av["Lembrança"]), ["P"])     # sem emoji: inicial, como em Início
        self.assertIsNone(av["Lembrança"].gradient)
        # Sem categoria própria: a herdada da superconta (a mesma do chip), nunca a de outra compra.
        self.assertEqual(av["Herdada"].bgcolor, cats["Cartão de crédito"]["cor"])
        chip = next(c for c in todos_de(self.linha_compra(pagina, self.compras["Herdada"]))
                    if getattr(c, "data", None) == "f1_texto_categoria")
        self.assertEqual(chip.value, "Cartão de crédito")
        # "Compras não detalhadas" não é compra: continua com o ícone de ação no círculo neutro.
        linha_mais = next(c for c in self.todos(pagina) if getattr(c, "data", None) == "f1_linha_nao_detalhado")
        self.assertFalse(any(getattr(c, "data", None) in ("avatar_categoria", "avatar_sem_categoria")
                             for c in todos_de(linha_mais)))
        self.assertTrue(any(isinstance(c, ft.Icon) and c.icon == ft.Icons.ADD_CIRCLE_OUTLINE for c in todos_de(linha_mais)))

    def test_sem_categoria_usa_o_avatar_padrao(self):
        # F1 À Vista, E2 (D03): toda superconta tem a "Cartão de crédito"; a compra sem categoria própria
        # herda-a e mostra o avatar dela. O avatar padrão fica para a conta comum sem categoria.
        pagina = self.abrir()
        avatar_comum = self.avatar(self.linha_inicio(pagina, "Comum sem categoria"))
        self.assertEqual(avatar_comum.data, "avatar_sem_categoria")
        cartao = next(c for c in db.listar_categorias(self.bia) if c["nome"] == "Cartão de crédito")
        self.detalhes(pagina, "Sem cat")
        avatar = self.avatar(self.linha_compra(pagina, self.sem))
        self.assertEqual((avatar.data, avatar.bgcolor), ("avatar_categoria", cartao["cor"]))
        self.assertNotEqual(self.assinatura(avatar), self.assinatura(avatar_comum))

    def test_alterar_a_categoria_da_compra_troca_o_avatar(self):
        pagina = self.abrir()
        cats = {c["nome"]: c for c in db.listar_categorias(self.bia)}
        supercontas.editar_lancamento(self.compras["Mercado"], "somente", "Mercado", 100.0,
                                      categoria_id=cats["Saúde"]["id"])
        self.detalhes(pagina, "Cartão")
        self.assertEqual(self.avatar(self.linha_compra(pagina, self.compras["Mercado"])).bgcolor, cats["Saúde"]["cor"])

    def test_tema_escuro_e_larguras(self):
        for escuro, largura in ((False, 1360), (False, 380), (False, 320), (True, 1000), (True, 360)):
            with self.subTest(escuro=escuro, largura=largura):
                pagina = self.abrir(escuro, largura)
                usuario = self.ana if escuro else self.bia
                cats = {c["nome"]: c for c in db.listar_categorias(usuario)}
                self.detalhes(pagina, "Cartão")
                for nome, conta_id in self.compras.items():
                    self.assertIn(self.avatar(self.linha_compra(pagina, conta_id)).data, ("avatar_categoria",))
                self.assertEqual(self.avatar(self.linha_compra(pagina, self.compras["TV"])).bgcolor, cats["Lazer"]["cor"])
                self.voltar(pagina)
                self.detalhes(pagina, "Sem cat")
                # E2 (D03): a compra sem categoria própria herda a "Cartão de crédito" da superconta.
                self.assertEqual(self.avatar(self.linha_compra(pagina, self.sem)).bgcolor, cats["Cartão de crédito"]["cor"])

    def voltar(self, pagina):
        botao = next(c for c in self.todos(pagina) if getattr(c, "on_click", None) and (
            getattr(c, "tooltip", None) == "Voltar" or getattr(c, "content", None) == "Voltar"
            or any(isinstance(t, ft.Text) and t.value == "Voltar" for t in todos_de(c))))
        self.clicar(pagina, botao)


# ============================================================================ M03
class TestM03LarguraDoValor(unittest.TestCase):
    def test_minimo_e_valores_maiores(self):
        base = main._LARGURA_VALOR_STATUS
        self.assertEqual(main.largura_do_valor_na_linha("R$ 1.500,00"), base)
        self.assertEqual(main.largura_do_valor_na_linha("R$ 99.999,99"), base)
        self.assertEqual(main.largura_do_valor_na_linha("R$ 0,00"), base)
        self.assertEqual(main.largura_do_valor_na_linha(None), base)
        self.assertGreater(main.largura_do_valor_na_linha(main.TEXTO_VALOR_PENDENTE), base)
        self.assertGreater(main.largura_do_valor_na_linha("R$ 123.456,78"), base)

    def test_empilhar_considera_a_largura_do_valor(self):
        pendente = main.largura_do_valor_na_linha(main.TEXTO_VALOR_PENDENTE)
        limite = 418 + (pendente - main._LARGURA_VALOR_STATUS)
        self.assertFalse(main.linha_de_conta_empilhada(418, 2))                  # padrão inalterado
        self.assertTrue(main.linha_de_conta_empilhada(limite - 1, 2, pendente))
        self.assertFalse(main.linha_de_conta_empilhada(limite, 2, pendente))
        self.assertFalse(main.linha_de_conta_empilhada(None, 2, pendente))


NOMES_M03 = {"Aluguel", "Conta de luz", "Zero", "Financiamento", "Nome bem longo de conta aqui", "Paga"}


class TestM03Inicio(TesteDeLegibilidade):
    def setUp(self):
        super().setUp()
        for usuario in (self.bia, self.ana):
            self.popular_m03(usuario)

    def popular_m03(self, u):
        db.inicializar_categorias_padrao(u)
        cat = {c["nome"]: c["id"] for c in db.listar_categorias(u)}
        db.criar_conta_unica(u, "Aluguel", 1500.0, "2026-09-28", categoria_id=cat["Moradia"])
        db.criar_serie_recorrente(u, "Conta de luz", 180.0, "2026-08-27", "mensal",
                                  categoria_id=cat["Moradia"], variavel=True)
        db.criar_conta_unica(u, "Zero", 0.0, "2026-09-29")
        db.criar_conta_unica(u, "Financiamento", 123456.78, "2026-09-30")
        db.criar_conta_unica(u, "Nome bem longo de conta aqui", 99999.99, "2026-09-30",
                             descricao="Descrição longa " * 10)
        paga = db.criar_conta_unica(u, "Paga", 250.0, "2026-09-26")
        db.marcar_conta_como_paga(paga, "2026-09-10")

    def abrir(self, largura, escuro=False):
        pagina = PaginaFalsa().configurar()
        pagina.width = largura
        main.main(pagina)
        if escuro:
            self.entrar(pagina, "ana@sino.com", "senha1234")
        else:
            self.entrar(pagina, "bia@sino.com", "senha5678")
        return pagina

    def linhas(self, pagina):
        saida = {}
        for c in self.todos(pagina):
            if isinstance(c, ft.Container) and c.data in ("linha_conta", "linha_conta_empilhada"):
                valor = next(t for t in todos_de(c) if getattr(t, "data", None) == "valor_da_linha")
                coluna = next(x for x in todos_de(c) if isinstance(x, ft.Column) and valor in x.controls)
                nome = next(t.value for t in todos_de(c) if isinstance(t, ft.Text) and t.value in NOMES_M03)
                saida[nome] = (c, valor, coluna)
        return saida

    def test_linha_larga(self):
        for largura in (1360, 1000, 768):
            with self.subTest(largura=largura):
                linhas = self.linhas(self.abrir(largura))
                self.assertEqual(len(linhas), 6)
                linha, valor, coluna = linhas["Conta de luz"]
                self.assertEqual(valor.value, main.TEXTO_VALOR_PENDENTE)
                self.assertEqual(linha.data, "linha_conta")
                self.assertEqual(coluna.width, main.largura_do_valor_na_linha(main.TEXTO_VALOR_PENDENTE))
                for nome, (linha, valor, coluna) in linhas.items():
                    self.assertEqual(linha.data, "linha_conta", nome)
                    self.assertEqual(valor.text_align, ft.TextAlign.RIGHT, nome)
                    self.assertEqual(coluna.horizontal_alignment, ft.CrossAxisAlignment.END, nome)
                    self.assertEqual(coluna.width, main.largura_do_valor_na_linha(valor.value), nome)
                    self.assertEqual(len(coluna.controls), 2)                    # status logo abaixo
                    self.assertEqual(valor.size, 15)
                    self.assertEqual(valor.weight, ft.FontWeight.BOLD)
                self.assertEqual(linhas["Aluguel"][2].width, main._LARGURA_VALOR_STATUS)   # conhecidos: como antes
                self.assertEqual(linhas["Zero"][1].value, "R$ 0,00")             # zero não vira "Valor pendente"
                self.assertEqual(linhas["Paga"][2].controls[1].value, "Pago")

    def test_linha_empilhada_mantem_o_padrao_responsivo(self):
        for largura, escuro in ((380, False), (360, False), (320, True)):
            with self.subTest(largura=largura):
                linhas = self.linhas(self.abrir(largura, escuro))
                for nome, (linha, valor, coluna) in linhas.items():
                    self.assertEqual(linha.data, "linha_conta_empilhada", nome)
                    self.assertEqual(valor.text_align, ft.TextAlign.LEFT, nome)
                    self.assertEqual(coluna.horizontal_alignment, ft.CrossAxisAlignment.START, nome)
                    self.assertIsNone(coluna.width)

    def test_botoes_preservados(self):
        for largura in (1360, 380):
            with self.subTest(largura=largura):
                linha = self.linhas(self.abrir(largura))["Conta de luz"][0]
                dicas = [c.tooltip for c in todos_de(linha) if isinstance(c, ft.IconButton)]
                self.assertIn("Editar conta", dicas)
                self.assertEqual(len(dicas), 2)


if __name__ == "__main__":
    unittest.main()
