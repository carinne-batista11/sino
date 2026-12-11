"""
Inicialização do banco (ERS v6.0, Etapa 1): database.preparar_banco() e a
integração em backend/main.py (preparar_banco_ou_exibir_erro).

`db.NOME_DO_BANCO` aponta para um arquivo na pasta temporária do teste; a
guarda de apoio_banco continua impedindo qualquer acesso ao banco real.
"""

import io
import os
import sqlite3
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import apoio_banco
from apoio_banco import db
from fixture_schema_v5 import criar_banco_v5
from test_migracao_v6 import VERSAO_FUTURA, AuxiliaresBancoV6

sys.path.insert(0, os.path.join(apoio_banco.RAIZ_PROJETO, "backend"))

import flet as ft  # noqa: E402
import main  # noqa: E402


class TestePrepararBanco(AuxiliaresBancoV6):
    def setUp(self):
        super().setUp()
        # o "banco do app" deste teste é self.caminho_v5 (ainda inexistente)
        patcher = mock.patch.object(db, "NOME_DO_BANCO", self.caminho_v5)
        patcher.start()
        self.addCleanup(patcher.stop)

    def estado(self):
        return (self.sha256(self.caminho_v5), os.path.getmtime(self.caminho_v5), self.backups())

    def criar_v6_populado(self):
        self.criar_v5()
        db.migrar_schema_v6(self.caminho_v5)

    def criar_v7_populado(self):
        self.criar_v6_populado()
        db.migrar_schema_v7(self.caminho_v5)

    def criar_v8_populado(self):
        self.criar_v7_populado()
        db.migrar_schema_v8(self.caminho_v5)

    def criar_v9_populado(self):
        self.criar_v8_populado()
        db.migrar_schema_v9(self.caminho_v5)

    def criar_v10_populado(self):
        self.criar_v9_populado()
        db.migrar_schema_v10(self.caminho_v5)

    def criar_v11_populado(self):
        """Sino 6.12: v11. F1: o schema atual é a v12 (Supercontas), também aplicada aqui."""
        self.criar_v10_populado()
        db.migrar_schema_v11(self.caminho_v5)
        db.migrar_schema_v12(self.caminho_v5)
        db.migrar_schema_v13(self.caminho_v5)  # F1 À Vista
        db.migrar_schema_v14(self.caminho_v5)  # Sino 6.16: o schema atual é a v14

    SEM_MIGRACAO = {"migracao": None, "migracao_v7": None, "migracao_v8": None, "migracao_v9": None,
                    "migracao_v10": None, "migracao_v11": None, "migracao_v12": None,
                    "migracao_v13": None, "migracao_v14": None}

    # ------------------------------------------------------------------
    #  Os três cenários normais
    # ------------------------------------------------------------------
    def test_banco_inexistente_cria_v10_sem_backup(self):
        self.assertFalse(os.path.exists(self.caminho_v5))

        resultado = db.preparar_banco()

        self.assertEqual(resultado, {"situacao": "criado", **self.SEM_MIGRACAO})
        self.assert_schema_v14(self.caminho_v5)
        self.assertTrue(db.validar_schema_atual(self.caminho_v5)["ok"])
        self.assertEqual(self.backups(), [])

    def test_arquivo_vazio_e_tratado_como_banco_novo(self):
        open(self.caminho_v5, "wb").close()

        resultado = db.preparar_banco()

        self.assertEqual(resultado["situacao"], "criado")
        self.assert_schema_v14(self.caminho_v5)
        self.assertEqual(self.backups(), [])

    def test_banco_v5_e_migrado_com_backup_e_dados_preservados(self):
        self.criar_v5()
        dados_antes = self.dados_v5(self.caminho_v5)

        with mock.patch.object(db, "criar_tabelas", wraps=db.criar_tabelas) as criar_tabelas:
            resultado = db.preparar_banco()

        criar_tabelas.assert_not_called()  # nunca sobre um banco existente
        self.assertEqual(resultado["situacao"], "migrado")
        # cadeia v5 -> v6 -> v7 -> v8 -> v9 -> v10 -> v11 (Sino 6.12): seis transações, seis backups
        chaves = ("migracao", "migracao_v7", "migracao_v8", "migracao_v9", "migracao_v10", "migracao_v11",
                  "migracao_v12", "migracao_v13", "migracao_v14")  # F1: + v12; F1 À Vista: + v13; 6.16: + v14
        for chave in chaves:
            self.assertTrue(resultado[chave]["executado"], chave)
        self.assertEqual(self.backups(), sorted(os.path.basename(resultado[chave]["backup"]) for chave in chaves))
        self.assert_schema_v14(self.caminho_v5)
        self.assertEqual(self.dados_v5(self.caminho_v5), dados_antes)
        self.assertTrue(db.validar_schema_atual(self.caminho_v5)["ok"])
        # Aceites anteriores ao versionamento: nenhuma versão é atribuída (5.53).
        self.assertEqual(self.sql(self.caminho_v5, "SELECT COUNT(*) FROM aceites_documentos"), [(0,)])

    def test_banco_v6_e_migrado_para_v10_com_backup(self):
        self.criar_v6_populado()
        backups_v6 = self.backups()
        dados_antes = self.dados_v5(self.caminho_v5)

        with mock.patch.object(db, "migrar_schema_v6", wraps=db.migrar_schema_v6) as migrar_v6:
            resultado = db.preparar_banco()

        migrar_v6.assert_not_called()  # a v6 já é válida: só a v7, a v8, a v9 e a v10 rodam
        self.assertEqual(resultado["situacao"], "migrado")
        self.assertIsNone(resultado["migracao"])
        self.assertEqual(self.backups(), sorted(backups_v6 + [
            os.path.basename(resultado[chave]["backup"])
            for chave in ("migracao_v7", "migracao_v8", "migracao_v9", "migracao_v10", "migracao_v11",
                          "migracao_v12", "migracao_v13", "migracao_v14")
        ]))
        self.assert_schema_v14(self.caminho_v5)
        self.assertEqual(self.dados_v5(self.caminho_v5), dados_antes)

    def test_banco_v7_recebe_a_v8_a_v9_e_a_v10(self):
        self.criar_v7_populado()
        backups_antes = self.backups()
        dados_antes = self.dados_v5(self.caminho_v5)

        resultado = db.preparar_banco()

        self.assertEqual(resultado["situacao"], "migrado")
        self.assertIsNone(resultado["migracao"])
        self.assertFalse(resultado["migracao_v7"]["executado"])
        self.assertTrue(resultado["migracao_v8"]["executado"])
        self.assertTrue(resultado["migracao_v9"]["executado"])
        self.assertTrue(resultado["migracao_v10"]["executado"])
        self.assertEqual(self.backups(), sorted(backups_antes + [
            os.path.basename(resultado[chave]["backup"])
            for chave in ("migracao_v8", "migracao_v9", "migracao_v10", "migracao_v11", "migracao_v12",
                          "migracao_v13", "migracao_v14")
        ]))
        self.assert_schema_v14(self.caminho_v5)
        self.assertEqual(self.dados_v5(self.caminho_v5), dados_antes)

    def test_banco_v8_recebe_a_v9_e_a_v10(self):
        self.criar_v8_populado()
        backups_antes = self.backups()
        dados_antes = self.dados_v5(self.caminho_v5)

        resultado = db.preparar_banco()

        self.assertEqual(resultado["situacao"], "migrado")
        self.assertIsNone(resultado["migracao"])
        self.assertFalse(resultado["migracao_v7"]["executado"])
        self.assertFalse(resultado["migracao_v8"]["executado"])
        self.assertTrue(resultado["migracao_v9"]["executado"])
        self.assertTrue(resultado["migracao_v10"]["executado"])
        self.assertEqual(self.backups(), sorted(backups_antes + [
            os.path.basename(resultado[chave]["backup"])
            for chave in ("migracao_v9", "migracao_v10", "migracao_v11", "migracao_v12", "migracao_v13",
                          "migracao_v14")
        ]))
        self.assert_schema_v14(self.caminho_v5)
        self.assertEqual(self.dados_v5(self.caminho_v5), dados_antes)

    def test_banco_v9_recebe_so_a_migracao_v10(self):
        self.criar_v9_populado()
        backups_antes = self.backups()
        dados_antes = self.dados_v5(self.caminho_v5)

        resultado = db.preparar_banco()

        self.assertEqual(resultado["situacao"], "migrado")
        self.assertIsNone(resultado["migracao"])
        for chave in ("migracao_v7", "migracao_v8", "migracao_v9"):
            self.assertFalse(resultado[chave]["executado"], chave)
        self.assertTrue(resultado["migracao_v10"]["executado"])
        self.assertTrue(resultado["migracao_v11"]["executado"])  # Sino 6.12
        self.assertEqual(self.backups(), sorted(backups_antes + [
            os.path.basename(resultado[chave]["backup"]) for chave in ("migracao_v10", "migracao_v11",
                                                                      "migracao_v12", "migracao_v13",
                                                                      "migracao_v14")]))
        self.assert_schema_v14(self.caminho_v5)
        self.assertEqual(self.dados_v5(self.caminho_v5), dados_antes)

    def test_banco_v10_nao_e_alterado_nem_recebe_backup(self):
        # Sino 6.12: o "banco atual" é v11 (o v10 agora recebe a migração v11, testada em test_612_schema_v11).
        self.criar_v11_populado()
        estado_antes = self.estado()

        with mock.patch.object(db, "migrar_schema_v6", wraps=db.migrar_schema_v6) as migrar_v6, \
                mock.patch.object(db, "migrar_schema_v7", wraps=db.migrar_schema_v7) as migrar_v7, \
                mock.patch.object(db, "migrar_schema_v8", wraps=db.migrar_schema_v8) as migrar_v8, \
                mock.patch.object(db, "migrar_schema_v9", wraps=db.migrar_schema_v9) as migrar_v9, \
                mock.patch.object(db, "migrar_schema_v10", wraps=db.migrar_schema_v10) as migrar_v10, \
                mock.patch.object(db, "migrar_schema_v11", wraps=db.migrar_schema_v11) as migrar_v11, \
                mock.patch.object(db, "migrar_schema_v12", wraps=db.migrar_schema_v12) as migrar_v12, \
                mock.patch.object(db, "migrar_schema_v13", wraps=db.migrar_schema_v13) as migrar_v13, \
                mock.patch.object(db, "migrar_schema_v14", wraps=db.migrar_schema_v14) as migrar_v14, \
                mock.patch.object(db, "criar_tabelas", wraps=db.criar_tabelas) as criar_tabelas:
            resultado = db.preparar_banco()

        self.assertEqual(resultado, {"situacao": "atual", **self.SEM_MIGRACAO})
        for migrar in (migrar_v6, migrar_v7, migrar_v8, migrar_v9, migrar_v10, migrar_v11, migrar_v12, migrar_v13,
                       migrar_v14):
            migrar.assert_not_called()  # nem o lock de escrita das migrações é pedido
        criar_tabelas.assert_not_called()
        self.assertEqual(self.estado(), estado_antes)

    def test_inicializacoes_repetidas_sao_idempotentes(self):
        self.criar_v5()
        self.assertEqual(db.preparar_banco()["situacao"], "migrado")
        estado_depois_da_migracao = self.estado()

        for _ in range(3):
            self.assertEqual(db.preparar_banco(), {"situacao": "atual", **self.SEM_MIGRACAO})

        self.assertEqual(self.estado(), estado_depois_da_migracao)
        self.assertEqual(len(self.backups()), 9)  # v6 a v11 (Sino 6.12) + v12 (F1) + v13 (F1 À Vista) + v14 (6.16)

    def test_falha_na_v7_deixa_o_banco_em_v6_e_a_proxima_inicializacao_retoma(self):
        self.criar_v5()
        verificar_real = db._verificar_schema_v7
        chamadas = []

        def falhar_dentro_da_migracao_v7(cursor, versao_esperada=db.VERSAO_SCHEMA_V7):
            # 1ª chamada: validar_schema_atual() do início de preparar_banco
            # (via _verificar_schema_v8); 2ª: a validação final dentro de
            # migrar_schema_v7, depois do backup e dos ALTER TABLE.
            chamadas.append(cursor)
            if len(chamadas) == 2:
                raise RuntimeError("falha simulada")
            return verificar_real(cursor, versao_esperada=versao_esperada)

        with mock.patch.object(db, "_verificar_schema_v7", side_effect=falhar_dentro_da_migracao_v7):
            with self.assertRaisesRegex(RuntimeError, "falha simulada"):
                db.preparar_banco()

        # a v6 foi concluída e continua válida; a v7 foi revertida
        self.assertEqual(self.sql(self.caminho_v5, "PRAGMA user_version")[0][0], 6)
        self.assertTrue(db.validar_migracao_v6(self.caminho_v5)["ok"])
        self.assertNotIn("posicao", self.colunas(self.caminho_v5, "contas"))
        self.assertEqual([b[:22] for b in self.backups()],
                         ["sino_pre_migracao_v6_2", "sino_pre_migracao_v7_2"])
        self.assert_sem_transacao_nem_lock(self.caminho_v5)

        resultado = db.preparar_banco()
        self.assertEqual(resultado["situacao"], "migrado")
        self.assertIsNone(resultado["migracao"])
        self.assert_schema_v14(self.caminho_v5)

    # ------------------------------------------------------------------
    #  Falhas: nada é alterado e a exceção chega a quem chamou
    # ------------------------------------------------------------------
    def assert_falha_sem_alteracao(self, excecao, backups_esperados=0, regex=None):
        schema_antes = self.schema(self.caminho_v5)
        dados_antes = self.dados_v5(self.caminho_v5)

        with self.assertRaises(excecao) as contexto:
            db.preparar_banco()

        if regex:
            self.assertRegex(str(contexto.exception), regex)
        self.assert_nada_mudou(self.caminho_v5, schema_antes, dados_antes)
        self.assertEqual(len(self.backups()), backups_esperados)
        return contexto.exception

    def test_banco_de_versao_futura_e_recusado_sem_tentar_migrar(self):
        self.criar_v7_populado()
        self.sql(self.caminho_v5, f"PRAGMA user_version = {VERSAO_FUTURA}")
        estado_antes = self.estado()
        schema_antes = self.schema(self.caminho_v5)
        backups_antes = self.backups()

        with mock.patch.object(db, "migrar_schema_v6", wraps=db.migrar_schema_v6) as migrar, \
                mock.patch.object(db, "migrar_schema_v7", wraps=db.migrar_schema_v7) as migrar_v7, \
                mock.patch.object(db, "criar_tabelas", wraps=db.criar_tabelas) as criar_tabelas, \
                mock.patch.object(db, "criar_backup", wraps=db.criar_backup) as criar_backup:
            with self.assertRaises(db.VersaoDeBancoNaoSuportadaError) as contexto:
                db.preparar_banco()

        self.assertEqual(contexto.exception.versao, VERSAO_FUTURA)
        self.assertIn("versão mais nova", str(contexto.exception))
        migrar.assert_not_called()
        migrar_v7.assert_not_called()
        criar_tabelas.assert_not_called()
        criar_backup.assert_not_called()
        self.assertEqual(self.estado(), estado_antes)
        self.assertEqual(self.schema(self.caminho_v5), schema_antes)
        self.assertEqual(self.backups(), backups_antes)
        self.assert_sem_transacao_nem_lock(self.caminho_v5)

    def test_arquivo_sem_tabelas_mas_de_versao_futura_nao_e_tratado_como_novo(self):
        self.sql(self.caminho_v5, f"PRAGMA user_version = {VERSAO_FUTURA}")
        sha_antes = self.sha256(self.caminho_v5)

        with mock.patch.object(db, "criar_tabelas", wraps=db.criar_tabelas) as criar_tabelas:
            with self.assertRaises(db.VersaoDeBancoNaoSuportadaError):
                db.preparar_banco()

        criar_tabelas.assert_not_called()
        self.assertEqual(self.sha256(self.caminho_v5), sha_antes)

    def test_banco_de_versao_desconhecida_e_recusado(self):
        self.criar_v5()
        self.sql(self.caminho_v5, "PRAGMA user_version = 3")
        self.assert_falha_sem_alteracao(db.VersaoDeBancoNaoSuportadaError, regex="desconhecida")

    def test_schema_anterior_a_v5_nao_e_migrado(self):
        self.criar_v5()
        self.recriar_contas_v41()
        with mock.patch.object(db, "criar_tabelas", wraps=db.criar_tabelas) as criar_tabelas:
            self.assert_recusado_sem_alteracao(
                db.preparar_banco, db.SchemaV6IncompativelError, "tabela contas fora do schema v5",
            )
        criar_tabelas.assert_not_called()

    def test_colisao_de_email_impede_a_inicializacao(self):
        self.criar_v5(usuarios_extras=[(8, "Ana duplicada", "ANA@Sino.com", "x", "2026-09-03")])
        erro = self.assert_falha_sem_alteracao(db.ColisaoDeEmailError)
        self.assertEqual(erro.grupos_ids, [[3, 8]])

    def test_schema_incompativel_impede_a_inicializacao(self):
        self.criar_v5()
        self.sql(self.caminho_v5, f"CREATE INDEX {db.INDICE_EMAIL_CI} ON usuarios(lower(email))")
        self.assert_falha_sem_alteracao(db.SchemaV6IncompativelError)

    def test_coluna_homonima_incompativel_impede_a_inicializacao(self):
        self.criar_v5()
        self.sql(self.caminho_v5, "ALTER TABLE usuarios ADD COLUMN tema TEXT")
        self.assert_falha_sem_alteracao(db.SchemaV6IncompativelError, regex="usuarios.tema")

    def test_schema_v5_incompleto_impede_a_inicializacao(self):
        self.sql(self.caminho_v5, "CREATE TABLE usuarios (id INTEGER PRIMARY KEY, email TEXT)")
        schema_antes = self.schema(self.caminho_v5)

        with self.assertRaisesRegex(RuntimeError, "Schema v5 incompleto"):
            db.preparar_banco()

        self.assertEqual(self.schema(self.caminho_v5), schema_antes)
        self.assertEqual(self.backups(), [])

    def test_falha_de_backup_preserva_o_banco(self):
        self.criar_v5()
        with mock.patch.object(db, "criar_backup", side_effect=OSError("disco cheio")):
            self.assert_falha_sem_alteracao(OSError, regex="disco cheio")

    def test_falha_durante_a_migracao_faz_rollback(self):
        self.criar_v5()
        colunas_com_falha = db.COLUNAS_V6 + (("tabela_inexistente", "x", "TEXT", ("TEXT", 0, None)),)
        with mock.patch.object(db, "COLUNAS_V6", colunas_com_falha):
            self.assert_falha_sem_alteracao(sqlite3.OperationalError, backups_esperados=1)

    def test_arquivo_invalido_impede_a_inicializacao_sem_alterar_o_arquivo(self):
        with open(self.caminho_v5, "wb") as arquivo:
            arquivo.write(b"isto nao e um banco sqlite" * 200)
        sha_antes = self.sha256(self.caminho_v5)

        with self.assertRaises(sqlite3.DatabaseError):
            db.preparar_banco()

        self.assertEqual(self.sha256(self.caminho_v5), sha_antes)
        self.assertEqual(self.backups(), [])

    def test_banco_v6_que_falha_na_validacao_impede_a_inicializacao(self):
        self.criar_v6_populado()
        # FK órfã gravada com foreign_keys desligado: o schema está correto,
        # mas o banco não passa em validar_migracao_v6()
        self.sql(self.caminho_v5,
                 "INSERT INTO contas (usuario_id, nome, valor, data_vencimento) "
                 "VALUES (999, 'Órfã', 1.0, '2026-10-01')")
        estado_antes = self.estado()

        with self.assertRaises(db.BancoNaoPreparadoError) as contexto:
            db.preparar_banco()

        self.assertIn("violacoes_fk", str(contexto.exception))
        self.assertEqual(self.estado(), estado_antes)


class TesteInicializacaoInterface(AuxiliaresBancoV6):
    """backend/main.py: uma falha de preparação nunca chega ao login."""

    def pagina_falsa(self):
        pagina = mock.MagicMock()
        pagina.controls = []
        pagina.add.side_effect = lambda *controles: pagina.controls.extend(controles)
        return pagina

    @staticmethod
    def textos(controle):
        encontrados = []
        if isinstance(controle, ft.Text):
            encontrados.append(controle.value)
        for filho in getattr(controle, "controls", None) or []:
            encontrados.extend(TesteInicializacaoInterface.textos(filho))
        conteudo = getattr(controle, "content", None)
        if conteudo is not None and not isinstance(conteudo, str):
            encontrados.extend(TesteInicializacaoInterface.textos(conteudo))
        return encontrados

    def test_falha_de_preparacao_mostra_erro_e_nao_abre_o_login(self):
        pagina = self.pagina_falsa()
        erro = db.ColisaoDeEmailError([[3, 8]])
        stderr = io.StringIO()

        with mock.patch.object(main.database, "preparar_banco", side_effect=erro), \
                redirect_stderr(stderr):
            main.main(pagina)

        self.assertEqual(len(pagina.controls), 1)  # só a tela de erro
        textos = [t for c in pagina.controls for t in self.textos(c)]
        self.assertIn("Não foi possível abrir o Sino", textos)
        self.assertFalse(any("Bem-vindo" in t or "E-mail" in t for t in textos))
        self.assertFalse(any("ColisaoDeEmailError" in t or "3, 8" in t for t in textos))
        # o diagnóstico técnico completo fica no terminal
        self.assertIn("Traceback", stderr.getvalue())
        self.assertIn("ColisaoDeEmailError", stderr.getvalue())

    def test_banco_de_versao_futura_mostra_so_a_tela_de_erro(self):
        """De ponta a ponta, sem mock em preparar_banco."""
        criar_banco_v5(self.caminho_v5, conectar=apoio_banco._conectar_original)
        db.migrar_schema_v6(self.caminho_v5)
        db.migrar_schema_v7(self.caminho_v5)
        self.sql(self.caminho_v5, f"PRAGMA user_version = {VERSAO_FUTURA}")
        sha_antes = self.sha256(self.caminho_v5)
        backups_antes = self.backups()
        pagina = self.pagina_falsa()
        stderr = io.StringIO()

        with mock.patch.object(db, "NOME_DO_BANCO", self.caminho_v5), redirect_stderr(stderr):
            main.main(pagina)

        textos = [t for c in pagina.controls for t in self.textos(c)]
        self.assertEqual(len(pagina.controls), 1)
        self.assertIn("Não foi possível abrir o Sino", textos)
        self.assertFalse(any("user_version" in t or str(VERSAO_FUTURA) in t for t in textos))
        self.assertIn("VersaoDeBancoNaoSuportadaError", stderr.getvalue())
        self.assertEqual(self.sha256(self.caminho_v5), sha_antes)
        self.assertEqual(self.backups(), backups_antes)

    def test_preparacao_bem_sucedida_segue_para_o_login(self):
        pagina = self.pagina_falsa()
        with mock.patch.object(main.database, "preparar_banco",
                               return_value={"situacao": "atual", "migracao": None}):
            main.main(pagina)

        textos = [t for c in pagina.controls for t in self.textos(c)]
        self.assertIn("Bem-vindo de volta", textos)
        self.assertNotIn("Não foi possível abrir o Sino", textos)

    def test_migracao_na_inicializacao_informa_o_backup_no_terminal(self):
        pagina = self.pagina_falsa()
        resultado = {"situacao": "migrado",
                     "migracao": {"executado": True, "backup": "/tmp/x/backup.db"},
                     "migracao_v7": {"executado": True, "backup": "/tmp/x/backup_v7.db"},
                     "migracao_v8": {"executado": True, "backup": "/tmp/x/backup_v8.db"},
                     "migracao_v9": {"executado": True, "backup": "/tmp/x/backup_v9.db"},
                     "migracao_v10": {"executado": True, "backup": "/tmp/x/backup_v10.db"},
                     "migracao_v11": {"executado": True, "backup": "/tmp/x/backup_v11.db"}}
        stdout = io.StringIO()
        with mock.patch.object(main.database, "preparar_banco", return_value=resultado), \
                redirect_stdout(stdout):
            self.assertTrue(main.preparar_banco_ou_exibir_erro(pagina))
        self.assertIn("/tmp/x/backup.db", stdout.getvalue())
        self.assertIn("/tmp/x/backup_v7.db", stdout.getvalue())
        self.assertIn("banco migrado para a v8", stdout.getvalue())
        self.assertIn("/tmp/x/backup_v8.db", stdout.getvalue())
        self.assertIn("banco migrado para a v9", stdout.getvalue())
        self.assertIn("/tmp/x/backup_v9.db", stdout.getvalue())
        self.assertIn("banco migrado para a v10", stdout.getvalue())
        self.assertIn("/tmp/x/backup_v10.db", stdout.getvalue())
        self.assertIn("banco migrado para a v11", stdout.getvalue())
        self.assertIn("/tmp/x/backup_v11.db", stdout.getvalue())

    def test_main_usa_o_banco_temporario_de_ponta_a_ponta(self):
        """Sem mocks em preparar_banco: o banco do teste é criado em v10 e o login abre."""
        pagina = self.pagina_falsa()
        with mock.patch.object(db, "NOME_DO_BANCO", self.caminho_v5):
            main.main(pagina)
        self.assert_schema_v14(self.caminho_v5)
        self.assertIn("Bem-vindo de volta", [t for c in pagina.controls for t in self.textos(c)])


if __name__ == "__main__":
    unittest.main()
