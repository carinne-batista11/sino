"""
Sino 6.16, UX01 (29/12/2026) -- "Informar valor" (Detalhes de uma conta com valor pendente) abre Editar conta
já com o foco no campo Valor, como no lápis dele. Só nessa entrada e só naquela abertura: Editar pelos Detalhes
ou pelo lápis de Início continua sem foco inicial. Nada é gravado ao abrir. Hoje fixo: 15/09/2026.
O foco real (tela, teclado) foi conferido no aplicativo aberto; aqui, o pedido de foco e o campo que o recebe.
"""

import asyncio
import unittest
from unittest import mock

from test_612_variavel_edicao_telas import BaseEdicaoTelas
from test_tela_principal import percorrer

import flet as ft  # noqa: E402

CAMPOS = ("label", "value", "hint_text", "helper", "read_only", "disabled", "data", "autofocus")


class TestInformarValorComFoco(BaseEdicaoTelas):
    def setUp(self):
        super().setUp()
        self.entrar()
        self.pagina.run_task.reset_mock()

    def banco(self):
        return list(self.consultar("SELECT * FROM contas ORDER BY id")) + list(
            self.consultar("SELECT * FROM ocorrencias_valor_pendente ORDER BY 1")) + list(
            self.consultar("SELECT * FROM series_recorrencia ORDER BY id"))

    def detalhes(self):
        self.clicar(self.linha("Luz"))

    def informar(self):
        self.clicar(next(c for c in self.controles(ft.TextButton) if c.data == "informar_valor"))

    def pedidos(self):
        return [c.args[0] for c in self.pagina.run_task.call_args_list]

    def focados(self, tarefas):
        """Roda as tarefas de foco e devolve os campos que receberam focus()."""
        campos = []

        async def focus(campo):
            campos.append(campo)

        async def rodar():
            for tarefa in tarefas:
                await tarefa()
        with mock.patch.object(ft.TextField, "focus", focus):
            asyncio.run(rodar())
        return campos

    def estado(self):
        return [[getattr(c, a, None) for a in CAMPOS] for c in self.controles(ft.TextField)]

    def test_foco_vai_para_o_valor_e_nada_e_gravado(self):
        antes = self.banco()
        self.detalhes()
        self.assertEqual(self.pedidos(), [])
        self.informar()
        self.assertEqual(len(self.pedidos()), 1)
        focados = self.focados(self.pedidos())
        self.assertEqual([id(c) for c in focados], [id(self.campo("Valor"))])
        self.assertFalse(self.campo("Valor").read_only)
        self.assertTrue(self.salvar().disabled)
        self.assertEqual(self.banco(), antes)

    def test_mesmo_campo_do_lapis(self):
        self.detalhes()
        self.informar()
        lapis = next(c for c in percorrer(self.campo("Valor").suffix_icon) if isinstance(c, ft.IconButton))
        self.assertEqual([id(c) for c in self.focados([lambda: lapis.on_click(None)])],
                         [id(c) for c in self.focados(self.pedidos())])

    def test_edicao_convencional_sem_foco_e_com_os_mesmos_campos(self):
        self.detalhes()
        self.informar()
        pelo_informar = self.estado()
        self.clicar(self.botao("Cancelar"))
        self.pagina.run_task.reset_mock()
        self.clicar(self.botao("Editar"))
        self.assertEqual(self.pedidos(), [])                                # não herda o foco
        self.assertEqual(self.estado(), pelo_informar)                      # só o foco é diferente

    def test_lapis_de_inicio_sem_foco(self):
        self.clicar(next(b for b in percorrer(self.linha("Luz"))
                         if isinstance(b, ft.IconButton) and b.tooltip == "Editar conta"))
        self.assertEqual(self.campo("Valor").data, "valor_pendente_edicao")
        self.assertEqual(self.pedidos(), [])

    def test_cancelar_depois_de_digitar_nao_grava_e_o_foco_atrasado_e_ignorado(self):
        antes = self.banco()
        self.detalhes()
        self.informar()
        self.digitar_valor("98,40")
        self.clicar(self.botao("Cancelar"))
        self.assertEqual(self.banco(), antes)
        self.assertEqual(self.focados(self.pedidos()), [])                  # a tela já é a dos Detalhes

    def test_validacao_zero_e_abrangencia(self):
        self.detalhes()
        self.informar()
        self.digitar_valor("abc")
        self.clicar(self.salvar())
        self.assertIn("Informe um valor válido.", self.textos())
        self.assertIn(self.ids[1], self.pendentes())
        self.digitar_valor("0,00")
        nome = self.campo("Nome da conta")
        nome.value = "Energia"
        self.clicar(self.salvar())                                           # outro campo mudou: pergunta o alcance
        self.assertNotEqual(self.dlg().title.value, "Alteração salva")
        self.assertIn(self.ids[1], self.pendentes())                         # nada gravado antes da escolha
        self.clicar(self.acao("Somente este mês"))
        self.assertEqual(self.valor(self.ids[1]), 0.0)
        self.assertEqual(self.pendentes(), set(self.ids[2:]))


if __name__ == "__main__":
    unittest.main()
