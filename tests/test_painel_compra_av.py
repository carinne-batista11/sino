"""
Sino 6.16 -- refinamentos pós-conferência (25/12/2026):
  * AV01.1: painel do Adicionar compra -- cabeçalho (ícone, nome, competência em destaque) e Fechamento,
    Vencimento, Valor total e Valor detalhado lado a lado (4), em 2 × 2 ou uma por linha, pela largura;
  * AV02.1: o mesmo painel no Detalhar compra, com "Disponível para detalhar" pela regra do próprio Detalhar
    (supercontas.disponivel_para_detalhar = `livre` da prévia) e "Não se aplica" em fatura estimada;
  * AV06: a remoção abrangente do fechamento lista antes os ajustes individuais removidos, inclusive o da
    própria competência.

Superconta dos testes de interface da F1: "Cartão do Nubank", vence dia 20, setembro com total informado de
R$ 800,00; outubro estimada. Hoje: 15/09/2026.
"""

import unittest

from test_fechamento_faturas_interface import Base
from test_sessao_tema import CLARO, ESCURO
from test_tela_principal import Evento

import supercontas  # noqa: E402


def moeda(valor):
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


class BasePainel(Base):
    def abrir_largura(self, largura, escuro=False):
        pagina = self.abrir(escuro=escuro)
        pagina.width = largura
        return pagina

    def abrir_detalhar(self, pagina):
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_detalhar_compra"))
        self.assertIsNotNone(self.por_data(pagina, "f1_registrar_compra"))

    def painel(self, pagina):
        return self.por_data(pagina, "f1_contexto_compra")

    def informacoes(self, pagina):
        """As linhas de informação do painel (sem o cabeçalho)."""
        return self.painel(pagina).content.controls[1:]

    def valor(self, pagina, data):
        controle = self.por_data(pagina, data, raiz=self.painel(pagina))
        return None if controle is None else controle.value

    def competencia(self, pagina):
        return self.textos(pagina, self.por_data(pagina, "f1_competencia_contexto_compra"))


# ============================================================================== AV01.1
class TestPainelAdicionar(BasePainel):
    def test_cabecalho_e_quatro_informacoes_lado_a_lado(self):
        pagina = self.abrir_largura(1000)
        self.configurar_fechamento()
        self.abrir_formulario_de_compra(pagina)
        self.assertEqual(self.por_data(pagina, "f1_titulo_contexto_compra").value, "Cartão do Nubank")
        self.assertEqual(self.competencia(pagina), ["Setembro de 2026"])
        linhas = self.informacoes(pagina)
        self.assertEqual(len(linhas), 1)
        celulas = linhas[0].controls
        self.assertEqual(len(celulas), 4)
        # Divisórias verticais discretas entre as informações (nenhuma antes da primeira).
        self.assertEqual([c.border is not None for c in celulas], [False, True, True, True])
        f = supercontas.obter_fatura(self.sc, "2026-09")
        self.assertEqual(self.valor(pagina, "f1_painel_fechamento"), "13/09/2026")
        self.assertEqual(self.valor(pagina, "f1_painel_vencimento"), "20/09/2026")
        self.assertEqual(self.valor(pagina, "f1_painel_total"), "R$ 800,00")
        self.assertEqual(self.valor(pagina, "f1_painel_detalhado"), moeda(f["detalhado"]))
        self.assertIsNone(self.valor(pagina, "f1_painel_disponivel"))
        rotulos = [t for t in self.textos(pagina, self.painel(pagina))
                   if t in ("Fechamento", "Vencimento", "Valor total", "Valor detalhado")]
        self.assertEqual(rotulos, ["Fechamento", "Vencimento", "Valor total", "Valor detalhado"])

    def verificar_colunas(self, largura, esperado, modo="adicionar"):
        pagina = self.abrir_largura(largura)
        (self.abrir_formulario_de_compra if modo == "adicionar" else self.abrir_detalhar)(pagina)
        linhas = self.informacoes(pagina)
        if esperado is None:  # uma informação por linha, rótulo acima do valor
            self.assertEqual(len(linhas), 4)
            for linha in linhas:
                self.assertTrue(linha.controls[1].expand)
        else:
            self.assertEqual([len(l.controls) for l in linhas], esperado)
            for linha in linhas:
                self.assertEqual([c.border is not None for c in linha.controls],
                                 [False] + [True] * (len(linha.controls) - 1))
        # Nada cortado: nenhum texto do painel com limite de linhas.
        for controle in self.todos_do(self.painel(pagina)):
            self.assertFalse(getattr(controle, "max_lines", None))

    def test_redimensionar_refaz_so_o_painel(self):
        pagina = self.abrir_largura(1000)
        self.abrir_formulario_de_compra(pagina)
        nome = self.campo(pagina, "Nome da compra")
        self.digitar(pagina, nome, "Feira")
        pagina.width = 380
        pagina.on_resize(Evento(pagina, pagina))
        self.assertEqual(len(self.informacoes(pagina)), 4)
        self.assertIs(self.campo(pagina, "Nome da compra"), nome)  # a grade não foi remontada
        self.assertEqual(nome.value, "Feira")
        pagina.width = 1000
        pagina.on_resize(Evento(pagina, pagina))
        self.assertEqual([len(l.controls) for l in self.informacoes(pagina)], [4])

    def test_competencia_e_valores_acompanham_a_fatura(self):
        pagina = self.abrir_largura(1000)
        self.configurar_fechamento()
        self.abrir_formulario_de_compra(pagina)
        self.escolher_data_da_compra(pagina, (2026, 9, 14))  # Adicionar: a sugestão troca a fatura
        self.assertEqual(self.competencia(pagina), ["Outubro de 2026"])
        self.assertEqual(self.valor(pagina, "f1_painel_fechamento"), "13/10/2026")
        self.assertEqual(self.valor(pagina, "f1_painel_vencimento"), "20/10/2026")
        self.assertEqual(self.valor(pagina, "f1_painel_total"),
                         moeda(supercontas.obter_fatura(self.sc, "2026-10")["total"]))

    def test_sem_fechamento_e_mes_sem_fatura(self):
        pagina = self.abrir_largura(1000)
        self.abrir_formulario_de_compra(pagina)
        self.assertEqual(self.valor(pagina, "f1_painel_fechamento"), "Não informado")


# ============================================================================== AV02.1
class TestPainelDetalhar(BasePainel):
    def test_disponivel_para_detalhar_pela_regra_do_detalhar(self):
        pagina = self.abrir_largura(1000)
        self.configurar_fechamento()
        self.abrir_detalhar(pagina)
        disponivel = supercontas.disponivel_para_detalhar(self.sc, "2026-09")
        previa = supercontas.planejar_compra(self.sc, 1.0, "unica", "2026-09", modo="detalhar")
        self.assertEqual(disponivel, previa["faturas"][0]["livre"])
        self.assertEqual(disponivel, 260.0)
        self.assertEqual(self.valor(pagina, "f1_painel_disponivel"), "R$ 260,00")
        self.assertEqual(self.valor(pagina, "f1_painel_total"), "R$ 800,00")
        self.assertIsNone(self.valor(pagina, "f1_painel_detalhado"))
        textos = self.textos(pagina, self.painel(pagina))
        self.assertIn("Disponível para detalhar", textos)
        self.assertNotIn("Valor detalhado", textos)
        self.assertEqual([len(l.controls) for l in self.informacoes(pagina)], [4])

    def test_fatura_estimada_nao_se_aplica(self):
        pagina = self.abrir_largura(1000)
        self.configurar_fechamento()
        self.abrir_detalhar(pagina)
        self.escolher_data_da_compra(pagina, (2026, 9, 14))
        # AC04 preservado: a sugestão não troca a fatura em Detalhar.
        self.assertEqual(self.competencia(pagina), ["Setembro de 2026"])
        self.assertEqual(self.valor(pagina, "f1_painel_disponivel"), "R$ 260,00")
        self.clicar(pagina, self.por_data(pagina, "f1_usar_sugestao_fatura"))
        self.assertEqual(self.competencia(pagina), ["Outubro de 2026"])
        self.assertIsNone(supercontas.disponivel_para_detalhar(self.sc, "2026-10"))
        self.assertEqual(self.valor(pagina, "f1_painel_disponivel"), "Não se aplica")
        self.assertIn("ainda não tem total informado", " ".join(self.textos(
            pagina, self.por_data(pagina, "f1_nota_detalhar_estimada"))))

    def test_disponivel_acompanha_a_compra_detalhada(self):
        pagina = self.abrir_largura(1000)
        self.abrir_detalhar(pagina)
        supercontas.detalhar_compra(self.sc, "Feira", 60.0, "unica", "2026-09")
        self.assertEqual(supercontas.disponivel_para_detalhar(self.sc, "2026-09"), 200.0)

    def test_mes_ainda_sem_fatura(self):
        self.abrir_largura(1000)
        supercontas.gerar_e_sincronizar(self.usuario, "2026-12")
        supercontas.excluir_superconta(self.sc, "2026-12", "somente")  # dezembro do período fica sem fatura
        self.assertIsNone(supercontas.fatura_da_competencia(self.sc, "2026-12"))
        self.assertIsNone(supercontas.disponivel_para_detalhar(self.sc, "2026-12"))

    def test_lista_compacta_em_tela_estreita(self):
        pagina = self.abrir_largura(320)
        self.abrir_detalhar(pagina)
        self.assertEqual(len(self.informacoes(pagina)), 4)
        self.assertEqual(self.valor(pagina, "f1_painel_disponivel"), "R$ 260,00")


# ============================================================================== AV06
class TestAjustesNaRemocao(BasePainel):
    def remover(self, pagina, escopo="f1_fechamento_em_diante"):
        self.abrir_editar_superconta(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_fechamento_edicao_superconta").suffix_icon.controls[0])
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_superconta"))
        dialogo = self.dialogo(pagina)
        bloco = self.por_data(pagina, "f1_escopo_ajustes_removidos", raiz=dialogo)
        linhas = [] if bloco is None else self.textos(pagina, bloco)
        self.clicar(pagina, self.por_data(pagina, escopo, raiz=dialogo))
        return bloco, linhas

    def mensagem(self, pagina):
        """A mensagem mostrada depois de gravar."""
        return " ".join(self.textos(pagina, self.dialogo(pagina)))

    def test_ajuste_da_propria_competencia(self):
        """O caso da conferência: o ajuste individual está na competência em que se remove o fechamento."""
        pagina = self.abrir()
        self.configurar_fechamento()
        supercontas.alterar_fechamento(self.sc, "2026-09", "2026-09-12", "somente")
        bloco, linhas = self.remover(pagina)
        self.assertEqual(linhas, ["Ajustes individuais que serão removidos:", "• Setembro de 2026 — 12/09/2026"])
        self.assertIn("Também foram removidos os fechamentos individuais de: setembro de 2026 (12/09/2026).",
                      self.mensagem(pagina))
        for competencia in ("2026-09", "2026-10", "2026-11"):
            self.assertIsNone(supercontas.fechamento_da_competencia(self.sc, competencia)["data"])

    def test_propria_e_seguintes_em_ordem(self):
        pagina = self.abrir()
        self.configurar_fechamento()
        supercontas.alterar_fechamento(self.sc, "2026-09", "2026-09-12", "somente")
        supercontas.alterar_fechamento(self.sc, "2026-11", None, "somente")
        supercontas.alterar_fechamento(self.sc, "2026-10", "2026-10-11", "somente")
        _, linhas = self.remover(pagina)
        self.assertEqual(linhas, ["Ajustes individuais que serão removidos:", "• Setembro de 2026 — 12/09/2026",
                                  "• Outubro de 2026 — 11/10/2026", "• Novembro de 2026 — removido só nessa fatura"])
        self.assertIn("Também foram removidos os fechamentos individuais de: setembro de 2026 (12/09/2026), "
                      "outubro de 2026 (11/10/2026) e novembro de 2026 (removido só nessa fatura).",
                      self.mensagem(pagina))

    def test_sem_ajustes_nao_mostra_a_lista(self):
        pagina = self.abrir()
        self.configurar_fechamento()
        bloco, _ = self.remover(pagina)
        self.assertIsNone(bloco)
        self.assertIn("O fechamento foi removido a partir da fatura de setembro de 2026", self.mensagem(pagina))
        self.assertNotIn("Também foram removidos", self.mensagem(pagina))

    def test_somente_esta_fatura_preservada(self):
        pagina = self.abrir()
        self.configurar_fechamento()
        supercontas.alterar_fechamento(self.sc, "2026-10", "2026-10-12", "somente")
        bloco, _ = self.remover(pagina, "f1_fechamento_somente")
        self.assertIsNotNone(bloco)  # a lista explica a outra opção; "Somente esta fatura" não a aplica
        self.assertNotIn("Também foram removidos", self.mensagem(pagina))
        self.assertEqual(supercontas.fechamento_da_competencia(self.sc, "2026-09")["origem"], "removido")
        self.assertEqual(supercontas.fechamento_da_competencia(self.sc, "2026-10")["data"], "2026-10-12")

    def test_varios_ajustes_com_rolagem_interna(self):
        pagina = self.abrir()
        self.configurar_fechamento()
        supercontas.gerar_e_sincronizar(self.usuario, "2027-03")
        competencias = ["2026-09", "2026-10", "2026-11", "2026-12", "2027-01", "2027-02"]
        for competencia in competencias:
            self.assertIsNotNone(supercontas.fatura_da_competencia(self.sc, competencia), competencia)
            supercontas.alterar_fechamento(self.sc, competencia, f"{competencia}-12", "somente")
        self.abrir_editar_superconta(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_fechamento_edicao_superconta").suffix_icon.controls[0])
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_superconta"))
        lista = self.por_data(pagina, "f1_escopo_lista_ajustes", raiz=self.dialogo(pagina))
        self.assertEqual(len(lista.controls), 6)
        self.assertIsNotNone(lista.scroll)
        self.assertIsNotNone(lista.height)

    def test_novo_padrao_nao_mostra_a_lista(self):
        pagina = self.abrir()
        self.configurar_fechamento()
        supercontas.alterar_fechamento(self.sc, "2026-10", "2026-10-12", "somente")
        self.abrir_editar_superconta(pagina)
        self.escolher_no_seletor(pagina, "f1_seletor_fechamento_superconta", (2026, 9, 11))
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_superconta"))
        dialogo = self.dialogo(pagina)
        self.assertIsNone(self.por_data(pagina, "f1_escopo_ajustes_removidos", raiz=dialogo))
        self.assertIn("continuam como estão os fechamentos individuais de: outubro de 2026 (12/10/2026).",
                      " ".join(self.textos(pagina, dialogo)))


# ============================================================================== larguras e legibilidade
COLUNAS = ((1000, [4]), (900, [4]), (899, [2, 2]), (768, [2, 2]), (560, [2, 2]), (559, None), (420, None), (380, None),
           (320, None))
for _largura, _esperado in COLUNAS:
    for _modo in ("adicionar", "detalhar"):
        def _colunas(self, largura=_largura, esperado=_esperado, modo=_modo):
            self.verificar_colunas(largura, esperado, modo)
        setattr(TestPainelAdicionar, f"test_colunas_{_modo}_{_largura}", _colunas)


class TestLegibilidadeDosPaineis(BasePainel):
    def verificar(self, escuro, largura, modo):
        pagina = self.abrir_largura(largura, escuro=escuro)
        self.configurar_fechamento()
        supercontas.alterar_fechamento(self.sc, "2026-09", "2026-09-12", "somente")
        (self.abrir_formulario_de_compra if modo == "adicionar" else self.abrir_detalhar)(pagina)
        self.registrar(pagina, f"{modo} ({largura})", ESCURO if escuro else CLARO)
        self.verificar_vistas(verificar_contraste=True, minimo_de_vistas=0)


for _largura in (1000, 768, 420, 380, 320):
    for _escuro in (False, True):
        for _modo in ("adicionar", "detalhar"):
            def _teste(self, largura=_largura, escuro=_escuro, modo=_modo):
                self.verificar(escuro, largura, modo)
            setattr(TestLegibilidadeDosPaineis, f"test_{_modo}_{'escuro' if _escuro else 'claro'}_{_largura}", _teste)


if __name__ == "__main__":
    unittest.main()
