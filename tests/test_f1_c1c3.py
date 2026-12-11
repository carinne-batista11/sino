"""
F1 sobre a Sino 6.13.1 -- correções de apresentação C1 a C3 (13/11/2026), da validação final.
Só textos: status, saldo, pagamentos e bloqueios continuam os mesmos (D1, D2, D4 e F1-14).

  C1 fatura Paga com compra de valor pendente (ou com compras acima do total informado): no lugar de
     "Conta quitada" / "foi paga por completo" / "A conta ficou quitada", "Total conhecido pago. Existem
     compras com valor pendente." (ou "Total informado pago..."). Sem pendência nem excedente: o texto normal.
  C2 pendência + excedente juntos: o aviso das pendentes não oferece mais a quitação pelo total conhecido;
     orienta a revisar o total antes da quitação integral (que continua bloqueada, D4).
  C3 "somente este mês" com parcela: recusa definitiva com orientação (lixeira da compra parcelada ->
     "Excluir compra", desde a exclusão integral de 10/12/2026; antes, "Este mês em diante"), sem
     "Pendente de autorização".

Hoje fixo nos testes: 15/09/2026.
"""

import unittest

from test_f1_d1d7 import BaseTelas, Dados
from test_f1_etapa1c import percorrer_dialogo
from test_f1_supercontas import preparar_excedente_gerado
from test_sessao_tema import ft

import supercontas  # noqa: E402
from apoio_banco import db  # noqa: E402

TEXTO_C1 = "Total conhecido pago. Existem compras com valor pendente."


class BaseC1C3(BaseTelas):
    """BaseTelas: outubro (previsão) = TV 100 + Assinaturas 40 + Luz do sítio pendente -> R$ 140,00;
    setembro sem pendentes."""

    def texto(self, pagina, controle=None):
        return " ".join(self.textos(pagina, controle)) if controle is not None else " ".join(self.textos(pagina))

    def foto(self):
        conexao = db.conectar()
        try:
            return {t: conexao.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall() for t in
                    ("contas", "f1_faturas", "f1_lancamentos", "f1_lancamentos_series", "parcelamentos",
                     "ocorrencias_valor_pendente", "pp_pagamentos")}
        finally:
            conexao.close()

    def pagar_parcial_pela_tela(self, pagina, valor):
        self.clicar(pagina, self.por_data(pagina, "f1_pagamento_parcial"))
        dialogo = self.dialogo(pagina)
        campo = next(c for c, _ in percorrer_dialogo(dialogo)
                     if isinstance(c, ft.TextField) and c.label == "Valor a pagar")
        campo.value = valor
        self.clicar(pagina, self.botao(pagina, "Registrar pagamento", raiz=dialogo))
        return campo

    def rotulos_de_quitacao(self, pagina):
        return [c.value for c in self.todos(pagina) if getattr(c, "data", None) == "pp_quitou"]

    def excedente_com_pendente(self):
        """Novembro: Luz do sítio pendente + total informado R$ 150,00 e "Show" gerado acima (D4, 7.2)."""
        supercontas.definir_total(self.sc, "2026-11", 150.0)
        preparar_excedente_gerado(self.sc, "Show", 50.0, "unica", "2026-11")
        f = supercontas.obter_fatura(self.sc, "2026-11")
        self.assertEqual((f["pendente_conciliacao"], [p["nome"] for p in f["compras_com_valor_pendente"]]),
                         (True, ["Luz do sítio"]))
        return f


# ============================================================================================ C1
class TestC1QuitacaoComPendencia(BaseC1C3):
    def test_paga_sem_pendencias_mantem_a_mensagem_normal(self):
        pagina = self.abrir()
        self.ir_para_detalhes(pagina)                                                  # setembro
        f = supercontas.obter_fatura(self.sc, "2026-09")
        self.assertEqual(f["compras_com_valor_pendente"], [])
        saldo = f"{f['saldo_devedor']:.2f}".replace(".", ",")
        self.pagar_parcial_pela_tela(pagina, saldo)
        mensagem = self.texto(pagina, self.dialogo(pagina))
        self.assertIn("foi paga por completo", mensagem)
        self.assertNotIn("Total conhecido pago", mensagem)
        self.clicar(pagina, self.botao(pagina, "Entendi", raiz=self.dialogo(pagina)))
        self.assertEqual(self.rotulos_de_quitacao(pagina), ["Conta quitada"])
        f = supercontas.obter_fatura(self.sc, "2026-09")
        self.assertEqual((f["status"], f["quitada"]), ("pago", True))

    def test_parcial_que_paga_o_total_conhecido(self):
        pagina = self.abrir()
        self.ir_para(pagina, "2026-10")
        self.pagar_parcial_pela_tela(pagina, "140,00")
        mensagem = self.texto(pagina, self.dialogo(pagina))
        self.assertIn(f"Pagamento de R$ 140,00 registrado. {TEXTO_C1}", mensagem)
        self.assertNotIn("por completo", mensagem)
        self.clicar(pagina, self.botao(pagina, "Entendi", raiz=self.dialogo(pagina)))
        # Status, saldo, pagamento e avisos: os mesmos de antes (D1/D2).
        f = supercontas.obter_fatura(self.sc, "2026-10")
        self.assertEqual((f["status"], f["total_pago"], f["saldo_devedor"], f["quitada"]), ("pago", 140.0, 0.0, False))
        self.assertEqual([v for _, v in self.pagamentos()], [14000])
        self.assertEqual(self.rotulos_de_quitacao(pagina), ["Total conhecido pago"])
        self.assertNotIn("Conta quitada", self.texto(pagina))
        self.assertIn("Os pagamentos cobrem o total conhecido",
                      self.texto(pagina, self.por_data(pagina, "f1_aviso_valores_pendentes")))

    def test_marcar_como_paga_e_historico(self):
        pagina = self.abrir()
        self.ir_para(pagina, "2026-10")
        self.clicar(pagina, self.por_data(pagina, "f1_marcar_como_paga"))
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Pagar total da fatura — R$ 140,00"))
        self.assertEqual(self.rotulos_de_quitacao(pagina), ["Total conhecido pago"])
        self.assertNotIn("Conta quitada", self.texto(pagina))
        f = supercontas.obter_fatura(self.sc, "2026-10")
        self.assertEqual((f["status"], f["quitada"]), ("pago", False))

    def test_edicao_do_pagamento_nao_diz_quitada_e_preserva_o_historico(self):
        pagina = self.abrir()
        supercontas.marcar_fatura_como_paga(self.sc, "2026-10")
        self.ir_para(pagina, "2026-10")
        (pid, valor, data_antes), = db.conectar().execute(
            "SELECT id, valor_centavos, data_pagamento FROM pp_pagamentos").fetchall()
        self.clicar(pagina, self.por_data(pagina, f"pp_editar_{pid}"))
        dialogo = self.dialogo(pagina)
        campo_data = next(c for c, _ in percorrer_dialogo(dialogo)
                          if isinstance(c, ft.TextField) and c.label == "Data do pagamento")
        campo_data.value = "14/09/2026"
        self.clicar(pagina, self.botao(pagina, "Salvar", raiz=dialogo))
        mensagem = self.texto(pagina, self.dialogo(pagina))
        self.assertIn("Total conhecido pago, com R$ 140,00 pagos. Existem compras com valor pendente.", mensagem)
        self.assertNotIn("ficou quitada", mensagem)
        # Só a data mudou (o que foi pedido); nenhum pagamento novo, nenhum estorno.
        self.assertEqual(db.conectar().execute("SELECT id, valor_centavos, data_pagamento, estornado_em "
                                               "FROM pp_pagamentos").fetchall(), [(pid, valor, "2026-09-14", None)])
        self.assertNotEqual(data_antes, "2026-09-14")

    def test_paga_com_excedente_gerado_nao_diz_quitada(self):  # D4 (7.4): paga em relação ao total informado
        pagina = self.abrir()
        supercontas.marcar_fatura_como_paga(self.sc, "2026-09")
        preparar_excedente_gerado(self.sc, "Show", 400.0, "unica", "2026-09")
        self.ir_para_detalhes(pagina)
        self.assertEqual(self.rotulos_de_quitacao(pagina), ["Total informado pago"])
        f = supercontas.obter_fatura(self.sc, "2026-09")
        self.assertEqual((f["status"], f["quitada"], f["pendente_conciliacao"]), ("pago", False, True))

    def test_valor_informado_depois_volta_a_mensagem_normal(self):  # D3: 0,00 é valor conhecido
        pagina = self.abrir()
        supercontas.marcar_fatura_como_paga(self.sc, "2026-10")
        supercontas.editar_lancamento(self.luz["2026-10"], "somente", "Luz do sítio", 0.0)
        self.ir_para(pagina, "2026-10")
        self.assertEqual(self.rotulos_de_quitacao(pagina), ["Conta quitada"])
        self.assertTrue(supercontas.obter_fatura(self.sc, "2026-10")["quitada"])


# ============================================================================================ C2
class TestC2AvisosSemContradicao(BaseC1C3):
    def test_somente_pendente(self):
        pagina = self.abrir()
        self.ir_para(pagina, "2026-10")
        self.assertIsNone(self.por_data(pagina, "f1_aviso_conciliacao"))
        aviso = self.texto(pagina, self.por_data(pagina, "f1_aviso_valores_pendentes"))
        self.assertIn("A fatura pode ser paga pelo total conhecido", aviso)              # D1, sem mudança

    def test_somente_excedente(self):
        pagina = self.abrir()
        supercontas.definir_total(self.sc, "2027-01", 40.0)                     # Assinaturas 40; sem pendentes
        preparar_excedente_gerado(self.sc, "Show", 30.0, "unica", "2027-01")
        self.ir_para(pagina, "2027-01")
        self.assertIsNone(self.por_data(pagina, "f1_aviso_valores_pendentes"))
        self.assertIn("não pode ser quitada por inteiro",
                      self.texto(pagina, self.por_data(pagina, "f1_aviso_conciliacao")))

    def test_pendencia_e_excedente_juntos(self):
        pagina = self.abrir()
        self.excedente_com_pendente()
        self.ir_para(pagina, "2026-11")
        conciliacao = self.texto(pagina, self.por_data(pagina, "f1_aviso_conciliacao"))
        pendentes = self.texto(pagina, self.por_data(pagina, "f1_aviso_valores_pendentes"))
        # As duas situações continuam identificadas...
        self.assertIn("Compras acima do total", conciliacao)
        self.assertIn("não pode ser quitada por inteiro", conciliacao)
        self.assertIn("“Luz do sítio”", pendentes)
        # ... e nenhuma mensagem oferece a quitação integral.
        self.assertIn("Esta fatura também tem valores detalhados acima do total informado: revise o total da "
                      "fatura antes de realizar a quitação integral.", pendentes)
        self.assertNotIn("pode ser paga pelo total conhecido", self.texto(pagina))

    def test_quitacao_bloqueada_e_parciais_pelas_regras_atuais(self):
        pagina = self.abrir()
        f = self.excedente_com_pendente()
        self.ir_para(pagina, "2026-11")
        antes = self.foto()
        self.clicar(pagina, self.por_data(pagina, "f1_marcar_como_paga"))
        dialogo = self.dialogo(pagina)
        self.assertIn("Compras acima do total", self.texto(pagina, dialogo))         # só o aviso (D4)
        self.assertEqual(self.foto(), antes)
        self.clicar(pagina, self.botao(pagina, "Entendi", raiz=dialogo))
        saldo = f"{f['saldo_devedor']:.2f}".replace(".", ",")
        campo = self.pagar_parcial_pela_tela(pagina, saldo)                       # igual ao saldo: recusado
        self.assertIn("O valor máximo agora é", campo.error or self.texto(pagina, self.dialogo(pagina)))
        self.assertEqual(self.foto(), antes)
        self.clicar(pagina, self.botao(pagina, "Cancelar", raiz=self.dialogo(pagina)))
        self.pagar_parcial_pela_tela(pagina, "10,00")                             # menor que o saldo: aceito
        self.assertEqual([v for _, v in self.pagamentos()], [1000])
        f = supercontas.obter_fatura(self.sc, "2026-11")
        self.assertEqual((f["status"], f["pendente_conciliacao"]), ("pendente", True))


# ============================================================================================ C3
class TestC3ParcelaSemExclusaoIsolada(Dados):
    def setUp(self):
        super().setUp()
        self.lancar("Geladeira", 300.0, "parcelada", "2026-10", parcelas=3)

    def test_recusa_definitiva_com_orientacao_e_sem_gravar(self):
        erro = self.sem_mudar(lambda: supercontas.excluir_superconta(self.nubank, "2026-11", "somente"),
                              supercontas.ExclusaoPendenteDeAutorizacaoError)
        texto = str(erro)
        self.assertTrue(texto.startswith("Não é possível excluir somente este mês. A fatura tem parcela de compra "
                                         "parcelada, e uma parcela não pode ser excluída sozinha."), texto)
        self.assertIn("use a lixeira da compra parcelada em “Compras relacionadas” e escolha “Excluir compra”",
                      texto)
        self.assertTrue(texto.endswith("Nada foi excluído."))
        self.assertNotIn("autoriza", texto.lower())
        self.assertNotIn("decisão", texto.lower())

    def test_caminho_indicado_existe(self):  # 10/12/2026: "Excluir compra" (exclusão integral da parcelada)
        supercontas.excluir_parcelada(self.ids("Geladeira")["2026-11"], "manter")
        self.assertEqual(sorted(self.ids("Geladeira")), [])


class TestC3Tela(BaseC1C3):
    def test_dialogo_sem_pendente_de_autorizacao(self):
        pagina = self.abrir()
        self.ir_para(pagina, "2026-10")                                           # outubro tem parcela da TV
        antes = self.foto()
        self.clicar(pagina, self.por_data(pagina, "f1_excluir_superconta"))
        dialogo = self.dialogo(pagina)
        aviso = self.texto(pagina, self.por_data(pagina, "f1_aviso_exclusao_pendente", raiz=dialogo))
        self.assertEqual(aviso, "Somente este mês: não é possível. A fatura tem parcela de compra parcelada, e uma "
                                "parcela não pode ser excluída sozinha. Para corrigir um lançamento, use a "
                                "lixeira da compra parcelada em “Compras relacionadas” e escolha “Excluir "
                                "compra”.")
        self.assertNotIn("autoriza", self.texto(pagina, dialogo).lower())
        self.assertEqual([a.content for a in dialogo.actions], ["Cancelar", "Este mês em diante"])  # bloqueio mantido
        self.clicar(pagina, self.botao_no_dialogo(pagina, "Cancelar"))
        self.assertEqual(self.foto(), antes)
        # O caminho indicado: lixeira da compra parcelada -> "Excluir compra" (10/12/2026).
        tv_out = db.conectar().execute("SELECT id FROM contas WHERE nome = 'TV' AND data_vencimento LIKE "
                                       "'2026-10%'").fetchone()[0]
        self.clicar(pagina, self.por_data(pagina, f"f1_excluir_compra_{tv_out}"))
        self.assertIn("Excluir compra", [a.content for a in self.dialogo(pagina).actions])
        self.assertEqual(self.foto(), antes)


if __name__ == "__main__":
    unittest.main()
