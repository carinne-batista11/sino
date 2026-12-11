"""
Sino 6.15 -- verificação final (10/12/2026): compra parcelada lançada por "Adicionar compra" com uma parcela
numa fatura FUTURA já paga por inteiro. Esperado na fatura (março, R$ 500,00 pagos): total R$ 580,00, pago
R$ 500,00, saldo R$ 80,00, Pendente, pagamento parcial, pagamento original intacto. Comportamento existente da
F1 (regra provisória 10 do protótipo de 26/10: "Fatura paga: ... acrescentar muda o total"), conferido sem
alteração de código. Aviso: o formulário avisa a reabertura numa fatura paga com TOTAL INFORMADO; numa fatura
ESTIMADA paga, só diz que a compra entra na previsão (registrado, sem ampliar o escopo da 6.15).

Hoje fixo: 15/09/2026 (setembro é a competência aberta; março de 2027 é futura).
"""

import unittest

from test_exclusao_parcelada import Base
from test_f1_interface import TesteF1Interface

import supercontas  # noqa: E402


class TestDados(Base):
    def conferir_marco(self, registros):
        f = self.fatura("2027-03")
        self.assertEqual((f["total"], f["total_pago"], f["saldo_devedor"], f["status"], f["pago_parcialmente"]),
                         (580.0, 500.0, 80.0, "pendente", True))
        self.assertEqual(self.pagamentos_gravados(), registros)

    def test_fatura_informada_paga(self):
        supercontas.definir_total(self.nubank, "2027-03", 500.0)
        supercontas.marcar_fatura_como_paga(self.nubank, "2027-03")
        registros = self.pagamentos_gravados()
        self.assertEqual(self.fatura("2027-03")["status"], "pago")
        plano = supercontas.planejar_compra(self.nubank, 480.0, "parcelada", "2026-10", parcelas=6, modo="adicionar")
        marco = [f for f in plano["faturas"] if f["competencia"] == "2027-03"][0]
        self.assertEqual((marco["valor"], marco["paga"], marco["acrescimo"], marco["total_depois"]),
                         (80.0, True, 80.0, 580.0))
        supercontas.adicionar_compra(self.nubank, "Fone", 480.0, "parcelada", "2026-10", parcelas=6)
        self.conferir_marco(registros)

    def test_fatura_estimada_paga(self):
        supercontas.adicionar_compra(self.nubank, "Seguro", 500.0, "unica", "2027-03")
        supercontas.marcar_fatura_como_paga(self.nubank, "2027-03")
        registros = self.pagamentos_gravados()
        supercontas.adicionar_compra(self.nubank, "Fone", 480.0, "parcelada", "2026-10", parcelas=6)
        self.conferir_marco(registros)


class TestTela(TesteF1Interface):
    def preencher(self, pagina, nome, valor, parcelas):
        self.campo(pagina, "Nome da compra").value = nome
        self.configurar_tipo(pagina, "parcelada", parcelas)
        self.digitar(pagina, self.campo(pagina, "Valor total da compra"), valor)

    def lancar_e_ler_o_aviso(self, pagina):
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_adicionar_compra"))
        self.preencher(pagina, "Fone", "560,00", 7)  # setembro a março: 7 × R$ 80,00
        return " ".join(self.textos(pagina, self.por_data(pagina, "f1_efeito_na_fatura")))

    def test_informada_paga_tem_aviso_de_reabertura(self):
        pagina = self.abrir()
        supercontas.definir_total(self.sc, "2027-03", 500.0)
        supercontas.marcar_fatura_como_paga(self.sc, "2027-03")
        aviso = self.lancar_e_ler_o_aviso(pagina)
        self.assertIn("A fatura de março de 2027 já está paga: com o acréscimo, volta a ficar pendente pelo novo "
                      "saldo. Os pagamentos continuam.", aviso)
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_compra"))
        f = supercontas.obter_fatura(self.sc, "2027-03")
        self.assertEqual((f["total"], f["total_pago"], f["saldo_devedor"], f["status"]), (580.0, 500.0, 80.0,
                                                                                          "pendente"))

    def test_estimada_paga_sem_aviso_especifico(self):
        """Registrado para a autora: numa fatura ESTIMADA paga, não há aviso de reabertura."""
        pagina = self.abrir()
        supercontas.adicionar_compra(self.sc, "Seguro", 500.0, "unica", "2027-03")
        supercontas.marcar_fatura_como_paga(self.sc, "2027-03")
        aviso = self.lancar_e_ler_o_aviso(pagina)
        self.assertNotIn("já está paga", aviso)
        self.assertIn("entra na previsão", aviso)


if __name__ == "__main__":
    unittest.main()
