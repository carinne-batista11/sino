"""
P02 -- alteração da primeira fatura do parcelamento na superconta de crédito (10/12/2026), camada de dados.

Regra aprovada (versão simplificada): todas as parcelas mudam de competência juntas, numa transação; os
TOTAIS INFORMADOS NÃO MUDAM (na origem, a parcela vira compra não detalhada; no destino, consome as
compras não detalhadas -- sem espaço, nada é gravado); estimadas seguem o cálculo automático (criadas e
removidas como na P01); estimada com pagamento ativo que perde valor fica com o total que tinha (P01);
pagamentos nunca mudam de fatura; competência inicial recua/avança; encerramento respeitado.

Hoje fixo: 15/09/2026 (o caso de 10/12/2026, com valores fictícios: 10/12/2026). Superconta "Cartão do Nubank", vencimento
dia 20, setembro com total informado de R$ 800,00 (TesteSupercontas).
"""

import unittest
from datetime import date
from unittest import mock

from test_exclusao_parcelada import Base

import pagamentos  # noqa: E402
import supercontas  # noqa: E402
from apoio_banco import db  # noqa: E402


class BaseP02(Base):
    def parcelas(self, conta_id):
        """[(id, posição, valor, competência, data_prevista)] da compra, em ordem."""
        return self.consultar("SELECT id, posicao, valor, substr(data_vencimento, 1, 7), data_prevista FROM contas "
                              "WHERE serie_id = (SELECT serie_id FROM contas WHERE id = ?) ORDER BY posicao",
                              (conta_id,))

    def identidade(self, conta_id):
        serie = self.consultar("SELECT serie_id FROM contas WHERE id = ?", (conta_id,))[0][0]
        return {
            "parcelas": [(i, pos, valor) for i, pos, valor, _, _ in self.parcelas(conta_id)],
            "nomes": self.consultar("SELECT nome, categoria_id, descricao, editado_individualmente FROM contas "
                                    "WHERE serie_id = ? ORDER BY posicao", (serie,)),
            "parcelamento": self.consultar("SELECT * FROM parcelamentos WHERE serie_id = ?", (serie,)),
            "vinculo": self.consultar("SELECT * FROM f1_lancamentos_series WHERE serie_id = ?", (serie,)),
        }

    def competencias_da_compra(self, conta_id):
        return [c for _, _, _, c, _ in self.parcelas(conta_id)]

    def sem_mudar(self, operacao, erro):
        antes = self.foto()
        with self.assertRaises(erro) as contexto:
            operacao()
        self.assertEqual(self.foto(), antes)
        return contexto.exception


# ======================================================================== regras financeiras
class TestInformadasEEstimadas(BaseP02):
    """Outubro informado 500 e novembro informado 400; "Celular" 3 × 100 detalhado de outubro a dezembro."""

    def setUp(self):
        super().setUp()
        supercontas.definir_total(self.nubank, "2026-10", 500.0)
        supercontas.definir_total(self.nubank, "2026-11", 400.0)
        self.compra = self.parcelada(300.0, 3, "2026-10", nome="Celular", categoria_id=self.cat["Lazer"],
                                     descricao="presente", data_compra="2026-09-01")

    def test_para_frente_mantem_os_totais_informados(self):
        identidade = self.identidade(self.compra)
        supercontas.alterar_primeira_fatura(self.compra, "2026-11")
        self.assertEqual(self.competencias_da_compra(self.compra), ["2026-11", "2026-12", "2027-01"])
        out, nov = self.resumo("2026-10"), self.resumo("2026-11")
        self.assertEqual((out["total"], out["nao_detalhado"]), (500.0, 500.0))   # a parcela virou não detalhado
        self.assertEqual((nov["total"], nov["nao_detalhado"]), (400.0, 300.0))   # continua com uma parcela
        self.assertEqual(self.resumo("2026-12")["total"], 100.0)                   # estimada, continua
        self.assertEqual((self.resumo("2027-01")["total"], self.resumo("2027-01")["estimativa"]), (100.0, True))
        self.assertEqual(self.identidade(self.compra), identidade)
        self.assertEqual(supercontas.obter_lancamento(self.compra)["data_compra"], "2026-09-01")
        self.assertEqual(supercontas.obter_lancamento(self.compra)["primeira_competencia"], "2026-11")

    def test_para_tras_consome_o_nao_detalhado_e_remove_a_estimada_vazia(self):
        supercontas.alterar_primeira_fatura(self.compra, "2026-09")
        self.assertEqual(self.competencias_da_compra(self.compra), ["2026-09", "2026-10", "2026-11"])
        self.assertEqual((self.resumo("2026-09")["total"], self.resumo("2026-09")["nao_detalhado"]), (800.0, 700.0))
        self.assertEqual(self.resumo("2026-10")["total"], 500.0)
        self.assertFalse(self.existe("2026-12"))  # estimada vazia e sem registros

    def test_destino_sem_espaco_recusa_tudo(self):
        supercontas.detalhar_compra(self.nubank, "Mercado", 750.0, "unica", "2026-09")  # setembro: só 50 livres
        erro = self.sem_mudar(lambda: supercontas.alterar_primeira_fatura(self.compra, "2026-09"),
                              supercontas.FaturaSemEspacoError)
        self.assertIn("setembro de 2026", str(erro))
        self.assertIn("faltam R$ 50,00", str(erro))
        self.assertIn("revise-o em Editar superconta", str(erro))
        previa = supercontas.previa_alteracao_primeira_fatura(self.compra, "2026-09")
        self.assertIn("não tem compras não detalhadas suficientes", previa["recusa"])

    def test_ida_e_volta_restaura_o_estado(self):
        antes = self.foto()
        supercontas.alterar_primeira_fatura(self.compra, "2027-02")
        supercontas.alterar_primeira_fatura(self.compra, "2026-10")
        depois = self.foto()
        for tabela in ("pp_pagamentos", "parcelamentos", "f1_lancamentos_series"):
            self.assertEqual(depois[tabela], antes[tabela], tabela)
        # A estimada de dezembro sai (vazia) e volta a ser criada: outra linha, mesma competência e mesmo total.
        sem_id = lambda foto: [linha[1:] for linha in foto["f1_faturas"]]  # noqa: E731
        self.assertEqual(sem_id(depois), sem_id(antes))
        self.assertEqual({c: self.resumo(c)["total"] for c in ("2026-10", "2026-11", "2026-12")},
                         {"2026-10": 500.0, "2026-11": 400.0, "2026-12": 100.0})
        self.assertEqual(self.competencias_da_compra(self.compra), ["2026-10", "2026-11", "2026-12"])


class TestPagamentos(BaseP02):
    def setUp(self):
        super().setUp()
        supercontas.definir_total(self.nubank, "2026-10", 500.0)
        supercontas.definir_total(self.nubank, "2026-11", 400.0)
        self.compra = self.parcelada(300.0, 3, "2026-10")

    def test_faturas_pagas_continuam_pagas_e_os_pagamentos_ficam(self):
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-10", "2026-09-10")
        self.pagar("2026-11", 200.0, "2026-09-11")
        registros = self.pagamentos_gravados()
        supercontas.alterar_primeira_fatura(self.compra, "2026-11")
        out, nov = self.resumo("2026-10"), self.resumo("2026-11")
        self.assertEqual((out["total"], out["status"], out["saldo"]), (500.0, "pago", 0.0))
        self.assertEqual(self.fatura("2026-10")["data_pagamento"], "2026-09-10")
        self.assertEqual((nov["total"], nov["saldo"], nov["status"]), (400.0, 200.0, "pendente"))
        self.assertEqual(self.pagamentos_gravados(), registros)

    def test_estimada_com_pagamento_ativo_que_perde_a_parcela_fica_com_o_total(self):
        self.pagar("2026-12", 100.0)  # dezembro: estimada só com a parcela 3, paga
        previa = supercontas.previa_alteracao_primeira_fatura(self.compra, "2026-09")
        dezembro = [f for f in previa["faturas"] if f["competencia"] == "2026-12"][0]
        self.assertTrue(dezembro["fixada"])
        self.assertEqual(dezembro["grupo"], "deixa")
        supercontas.alterar_primeira_fatura(self.compra, "2026-09")
        r = self.resumo("2026-12")
        self.assertEqual((r["total"], r["estimativa"], r["status"], r["nao_detalhado"]), (100.0, False, "pago", 100.0))

    def test_estimada_so_com_estorno_segue_o_calculo_automatico(self):
        situacao = self.pagar("2026-12", 100.0)
        p = situacao["pagamentos"][0]
        pagamentos.estornar_pagamento(p["id"], (p["valor_centavos"], p["data_pagamento"]))
        supercontas.alterar_primeira_fatura(self.compra, "2026-09")
        r = self.resumo("2026-12")  # fica (tem registro), com total zero
        self.assertEqual((r["total"], r["estimativa"]), (0.0, True))
        self.assertEqual(self.registros_de_pagamento(self.conta_da_fatura("2026-12")), 1)

    def test_estimada_paga_que_recebe_parcela_reabre_pelo_saldo(self):
        supercontas.detalhar_compra(self.nubank, "Livro", 50.0, "unica", "2027-01")
        self.pagar("2027-01", 50.0)
        supercontas.alterar_primeira_fatura(self.compra, "2026-11")
        r = self.resumo("2027-01")
        self.assertEqual((r["total"], r["pago"], r["saldo"], r["status"]), (150.0, 50.0, 100.0, "pendente"))

    def test_fatura_com_valor_pago_excedente(self):
        """Depois de uma exclusão integral com "Descontar" (P01), outubro tem total 400 e pago 500."""
        outra = self.parcelada(100.0, 2, "2026-10", nome="Fone")
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-10", "2026-09-10")
        supercontas.excluir_parcelada(outra, "descontar")
        self.assertEqual((self.resumo("2026-10")["total"], self.resumo("2026-10")["excedente"]), (450.0, 50.0))
        supercontas.alterar_primeira_fatura(self.compra, "2026-11")  # outubro perde a parcela 1
        r = self.resumo("2026-10")
        self.assertEqual((r["total"], r["pago"], r["saldo"], r["excedente"], r["status"]), (450.0, 500.0, 0.0, 50.0, "pago"))
        supercontas.alterar_primeira_fatura(self.compra, "2026-10")  # volta: consome o não detalhado
        self.assertEqual((self.resumo("2026-10")["total"], self.resumo("2026-10")["status"]), (450.0, "pago"))


class TestCentavosEPeriodos(BaseP02):
    def test_diferenca_de_centavos_precisa_de_espaco(self):
        supercontas.definir_total(self.nubank, "2026-11", 100.0)
        compra = supercontas.detalhar_compra(self.nubank, "Geladeira", 400.01, "parcelada", "2026-10", parcelas=4)
        # Para frente: novembro (informada, livre 0) troca a parcela 2 (100,00) pela 1 (100,01).
        erro = self.sem_mudar(lambda: supercontas.alterar_primeira_fatura(compra, "2026-11"),
                              supercontas.FaturaSemEspacoError)
        self.assertIn("faltam R$ 0,01", str(erro))
        supercontas.definir_total(self.nubank, "2026-11", 100.01)
        supercontas.alterar_primeira_fatura(compra, "2026-11")
        self.assertEqual([v for _, _, v, _, _ in self.parcelas(compra)], [100.01, 100.0, 100.0, 100.0])
        self.assertEqual((self.resumo("2026-11")["total"], self.resumo("2026-11")["nao_detalhado"]), (100.01, 0.0))

    def test_parcelamento_longo_com_virada_de_ano(self):
        compra = supercontas.adicionar_compra(self.nubank, "Carro", 1000.0, "parcelada", "2026-09", parcelas=36)
        supercontas.alterar_primeira_fatura(compra, "2027-01")
        competencias = self.competencias_da_compra(compra)
        self.assertEqual((competencias[0], competencias[-1], len(set(competencias))), ("2027-01", "2029-12", 36))
        self.assertEqual(self.resumo("2026-09")["total"], 828.05)  # total informado não muda (Adicionar)
        self.assertEqual(supercontas.competencias_com_fatura(self.nubank)[:2], ["2026-09", "2027-01"])

    def test_vencimentos_nos_dias_29_30_e_31(self):
        for dia in (29, 30, 31):
            with self.subTest(dia=dia):
                sc = supercontas.criar_superconta(self.usuario, f"Cartão dia {dia}", 500.0, f"2026-10-{dia}")
                compra = supercontas.adicionar_compra(sc, "TV", 600.0, "parcelada", "2026-11", parcelas=6)
                supercontas.alterar_primeira_fatura(compra, "2027-01")  # passa por fevereiro
                parcelas = self.parcelas(compra)
                self.assertEqual([c for _, _, _, c, _ in parcelas],
                                 ["2027-01", "2027-02", "2027-03", "2027-04", "2027-05", "2027-06"])
                for _, _, _, competencia, prevista in parcelas:
                    self.assertEqual(prevista[:7], competencia)  # vaga coerente, sem mês pulado ou repetido
                fev = supercontas.obter_fatura(sc, "2027-02")
                self.assertEqual(fev["data_vencimento"], "2027-02-28")
                supercontas.alterar_primeira_fatura(compra, "2026-11")
                self.assertEqual(self.parcelas(compra)[0][3], "2026-11")

    def test_competencia_inicial_recua_e_avanca(self):
        compra = self.parcelada(200.0, 2, "2026-10")
        supercontas.alterar_primeira_fatura(compra, "2026-07")
        self.assertEqual(supercontas.obter_superconta(self.nubank)["competencia_inicial"], "2026-07")
        supercontas.alterar_primeira_fatura(compra, "2026-11")
        self.assertEqual(supercontas.obter_superconta(self.nubank)["competencia_inicial"], "2026-09")
        previa = supercontas.previa_alteracao_primeira_fatura(compra, "2026-06")
        self.assertEqual(previa["competencia_inicial"], ("2026-09", "2026-06"))

    def test_encerramento_respeitado(self):
        compra = self.parcelada(200.0, 2, "2026-10")
        supercontas.excluir_superconta(self.nubank, "2027-01", "em_diante")  # encerrada a partir de janeiro
        erro = self.sem_mudar(lambda: supercontas.alterar_primeira_fatura(compra, "2026-12"),
                              supercontas.ForaDoPeriodoError)
        self.assertIn("encerrada", str(erro))
        supercontas.alterar_primeira_fatura(compra, "2026-11")  # novembro e dezembro: dentro do período
        self.assertEqual(self.competencias_da_compra(compra), ["2026-11", "2026-12"])


class TestRecusasPreviaEAtomicidade(BaseP02):
    def setUp(self):
        super().setUp()
        supercontas.definir_total(self.nubank, "2026-10", 500.0)
        self.compra = self.parcelada(300.0, 3, "2026-10")
        supercontas.marcar_fatura_como_paga(self.nubank, "2026-10", "2026-09-10")

    def test_mesma_competencia(self):
        self.sem_mudar(lambda: supercontas.alterar_primeira_fatura(self.compra, "2026-10"),
                       supercontas.PrimeiraFaturaIgualError)

    def test_so_parcelada(self):
        unica = supercontas.detalhar_compra(self.nubank, "Livro", 30.0, "unica", "2026-10")
        with self.assertRaises(supercontas.ValorInvalidoError):
            supercontas.alterar_primeira_fatura(unica, "2026-11")

    def test_competencia_invalida(self):
        self.sem_mudar(lambda: supercontas.alterar_primeira_fatura(self.compra, "2026-13"),
                       supercontas.ValorInvalidoError)

    def test_parcela_com_pagamento_proprio(self):
        self.executar("INSERT INTO pp_pagamentos (conta_id, valor_centavos, data_pagamento, tipo, registrado_em) "
                      "VALUES (?, 100, '2026-09-01', 'parcial', '2026-09-01T00:00:00')", (self.compra,))
        self.sem_mudar(lambda: supercontas.alterar_primeira_fatura(self.compra, "2026-11"),
                       supercontas.ParcelaComPagamentosError)

    def test_atomicidade(self):
        for alvo in ("_avancar_competencia_inicial", "_exigir_dentro_do_total"):
            with self.subTest(falha=alvo):
                antes = self.foto()
                with mock.patch.object(supercontas, alvo, side_effect=RuntimeError("falha")):
                    with self.assertRaises(RuntimeError):
                        supercontas.alterar_primeira_fatura(self.compra, "2026-11")
                self.assertEqual(self.foto(), antes)

    def test_previa_nao_grava_e_e_igual_ao_resultado(self):
        self.pagar("2026-11", 40.0)
        for nova in ("2026-08", "2026-11", "2027-03"):
            with self.subTest(nova=nova):
                antes = self.foto()
                previa = supercontas.previa_alteracao_primeira_fatura(self.compra, nova)
                self.assertEqual(self.foto(), antes)
                supercontas.alterar_primeira_fatura(self.compra, nova)
                for f in previa["faturas"]:
                    real = self.resumo(f["competencia"])
                    if f["depois"] is None:
                        self.assertIsNone(real, f["competencia"])
                        continue
                    d = f["depois"]
                    self.assertEqual((d["total"], d["pago"], d["saldo"], d["pago_acima_do_total"], d["estimativa"],
                                      d["status"]),
                                     (real["total"], real["pago"], real["saldo"], real["excedente"],
                                      real["estimativa"], real["status"]), f["competencia"])
                self.assertEqual(previa["competencia_inicial"][1],
                                 supercontas.obter_superconta(self.nubank)["competencia_inicial"])
                supercontas.alterar_primeira_fatura(self.compra, "2026-10")  # volta para a próxima rodada

    def test_grupos_e_numeracao_na_previa(self):
        previa = supercontas.previa_alteracao_primeira_fatura(self.compra, "2026-11")
        por_mes = {f["competencia"]: f for f in previa["faturas"]}
        self.assertEqual([(c, f["grupo"]) for c, f in por_mes.items()],
                         [("2026-10", "deixa"), ("2026-11", "continua"), ("2026-12", "continua"),
                          ("2027-01", "recebe")])
        self.assertEqual((por_mes["2026-11"]["antes_parcelas"], por_mes["2026-11"]["depois_parcelas"]),
                         ([(2, 100.0)], [(1, 100.0)]))
        self.assertTrue(por_mes["2026-11"]["sem_alteracao_financeira"])
        self.assertTrue(por_mes["2027-01"]["criada"])
        self.assertEqual(por_mes["2026-10"]["depois"]["status"], "pago")


class TestImpactosP02(BaseP02):
    def test_grafico_totais_e_contas_comuns(self):
        supercontas.definir_total(self.nubank, "2026-10", 500.0)
        compra = self.parcelada(200.0, 2, "2026-10", categoria_id=self.cat["Lazer"])
        comum = db.criar_conta_parcelada(self.usuario, "Curso", 300.0, 3, "2026-10-12")
        comuns = self.consultar("SELECT * FROM contas WHERE serie_id = ?", (comum[0],))
        supercontas.alterar_primeira_fatura(compra, "2026-11")
        gastos = lambda ini, fim: {g["nome"]: g["total"] for g in db.gastos_por_categoria(self.usuario, ini, fim)}  # noqa
        self.assertNotIn("Lazer", gastos("2026-10-01", "2026-10-31"))
        self.assertEqual(round(sum(v for k, v in gastos("2026-10-01", "2026-10-31").items() if k != "Lazer"), 2),
                         500.0 + 100.0)  # a superconta (500) e a parcela do curso comum (100)
        self.assertEqual(gastos("2026-12-01", "2026-12-31")["Lazer"], 100.0)
        self.assertEqual(self.consultar("SELECT * FROM contas WHERE serie_id = ?", (comum[0],)), comuns)


# ======================================================= caso de 10/12/2026 (valores fictícios)
class TestCasoDaPrimeiraFaturaErradaP02(BaseP02):
    """O cenário de test_exclusao_parcelada.TestCasoDaPrimeiraFaturaErrada (valores fictícios), corrigido pela
    alteração da primeira fatura."""

    HOJE = date(2026, 12, 10)

    def setUp(self):  # o mesmo cenário de test_exclusao_parcelada.TestCasoDaPrimeiraFaturaErrada
        super().setUp()
        sc = self.sc = supercontas.criar_superconta(self.usuario, "Cartão Exemplo", 1200.0, "2026-12-10")
        supercontas.detalhar_compra(sc, "Assinaturas", 100.0, "mensal", "2026-12", termino="2027-12")
        supercontas.detalhar_compra(sc, "Mercado", 200.0, "unica", "2026-12")
        supercontas.detalhar_compra(sc, "Farmácia", 120.0, "parcelada", "2027-01", parcelas=2)
        supercontas.detalhar_compra(sc, "Livraria", 150.0, "unica", "2027-01")
        pagamentos.registrar_pagamento_parcial(supercontas.conta_da_fatura(sc, "2026-12"), 120000, "2026-12-05")
        self.registros = self.pagamentos_gravados()
        self.compra = supercontas.adicionar_compra(sc, "Loja Exemplo", 600.0, "parcelada", "2026-11",
                                                   parcelas=6, categoria_id=self.cat["Beleza"],
                                                   data_compra="2026-11-28")

    def total(self, competencia):
        f = supercontas.obter_fatura(self.sc, competencia)
        return f["total"] if f["existe"] else None

    def test_alterar_para_dezembro(self):
        identidade = self.identidade(self.compra)
        supercontas.alterar_primeira_fatura(self.compra, "2026-12")
        self.assertFalse(supercontas.obter_fatura(self.sc, "2026-11")["existe"])
        dez = supercontas.obter_fatura(self.sc, "2026-12")
        # O total informado não muda: o acréscimo do "Adicionar compra" continua (o segundo erro do cadastro).
        self.assertEqual((dez["total"], dez["saldo_devedor"], dez["status"]), (1300.0, 100.0, "pendente"))
        self.assertEqual([self.total(c) for c in ("2027-01", "2027-02", "2027-03", "2027-04", "2027-05")],
                         [410.0, 260.0, 200.0, 200.0, 200.0])
        self.assertEqual(supercontas.obter_superconta(self.sc)["competencia_inicial"], "2026-12")
        self.assertEqual(self.identidade(self.compra), identidade)
        self.assertEqual(supercontas.obter_lancamento(self.compra)["data_compra"], "2026-11-28")
        self.assertEqual(self.pagamentos_gravados(), self.registros)
        # Corrigido o total em Editar superconta, dezembro volta a ficar Paga em 05/12.
        supercontas.definir_total(self.sc, "2026-12", 1200.0)
        dez = supercontas.obter_fatura(self.sc, "2026-12")
        self.assertEqual((dez["total"], dez["status"], dez["data_pagamento"], dez["detalhado"]),
                         (1200.0, "pago", "2026-12-05", 400.0))


if __name__ == "__main__":
    unittest.main()
