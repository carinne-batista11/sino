"""
test_f1_avista_v13.py — F1 À Vista, E1 (25/11/2026): schema v13 e migração v12 -> v13.

Só a estrutura aprovada (D01-D10): as cinco colunas (`f1_supercontas.modalidade`,
`.competencia_inicial`, `.competencia_final`, `f1_lancamentos.forma_pagamento`,
`categorias.chave`), o índice único parcial das chaves de categoria, a tabela
`f1_competencias_excluidas` e o gatilho que impede mudar a modalidade. Nenhuma regra
de negócio (categorias padrão, permanência, À Vista) é testada aqui: são das etapas E2-E5.

Cobre: banco novo, migração com dados (preservação, preenchimento, backup), cadeia
v11 -> v12 -> v13 pela inicialização, execução repetida, recusas sem escrita,
reversão completa em falhas, restrições do banco e validação dos dados.
"""

import hashlib
import os
import sqlite3
import unittest
from unittest import mock

import apoio_banco
from apoio_banco import _conectar_original, db
from test_f1_supercontas import TesteSupercontas

import pagamentos  # noqa: F401  (registro de pagamentos usado pela camada das supercontas)
import supercontas

TABELAS_PRESERVADAS = ("usuarios", "contas", "series_recorrencia", "parcelamentos", "series_valor_variavel",
                       "ocorrencias_valor_pendente", "pp_pagamentos", "aceites_documentos", "autorizacoes_usadas",
                       "f1_faturas", "f1_lancamentos_series", "f1_pagamentos_descricao")


class BaseV13(TesteSupercontas):
    """Banco do teste: nasce v13 (com a superconta "Cartão do Nubank", fatura de 2026-09)."""

    def sha256(self, caminho=None):
        with open(caminho or self.caminho_banco, "rb") as arquivo:
            return hashlib.sha256(arquivo.read()).hexdigest()

    def backups(self):
        if not os.path.isdir(self.pasta_backups):
            return []
        return sorted(os.listdir(self.pasta_backups))

    def versao(self):
        return self.consultar("PRAGMA user_version")[0][0]

    def colunas(self, tabela):
        return [linha[1] for linha in self.consultar(f"PRAGMA table_info({tabela})")]

    def objetos(self):
        return self.consultar("SELECT type, name, tbl_name, sql FROM sqlite_master ORDER BY type, name")

    def rebaixar_para_v12(self):
        """Sem os objetos da v13 e com user_version 12, é um banco da F1 consolidada (b40723b)."""
        apoio_banco.remover_objetos_v13(self.executar)
        self.executar("PRAGMA user_version = 12")
        conexao = _conectar_original(self.caminho_banco)
        try:
            self.assertTrue(db._verificar_schema_v12(conexao.cursor())["ok"])
        finally:
            conexao.close()

    def popular(self):
        """Dados de todos os tipos da F1: compra única, parcelada, recorrente, não detalhada, pagamento
        parcial, conta comum com pagamento e uma segunda superconta com categoria e descrição."""
        self.lancar("Mercado", 120.0)
        self.lancar("Geladeira", 600.0, "parcelada", "2026-10", parcelas=3)
        self.lancar("Assinatura", 40.0, "mensal", "2026-09", categoria="Lazer")
        self.lancar("Diversos", 30.0, nao_detalhado=True)
        self.pagar_parcial("2026-09", 50.0)
        comum = db.criar_conta_unica(self.usuario, "Luz", 100.0, "2026-09-10")
        pagamentos.registrar_pagamento_parcial(comum, 40_00, "2026-09-10")
        self.outra = supercontas.criar_superconta(self.usuario, "Cartão B", 100.0, "2026-11-05", descricao="Segunda")
        # Na v12 a categoria da superconta era escolhida: uma com categoria própria (a E2 não muda a migração).
        self.executar("UPDATE f1_supercontas SET categoria_id = ? WHERE id = ?", (self.cat["Lazer"], self.outra))
        # Compra anterior à primeira fatura: a competência inicial é a menor conhecida.
        supercontas.criar_lancamento(self.outra, "Antiga", 25.0, "unica", "2026-08")
        supercontas.gerar_e_sincronizar(self.usuario, "2026-12")

    def dados_preservados(self):
        dados = {tabela: self.consultar(f"SELECT * FROM {tabela} ORDER BY 1") for tabela in TABELAS_PRESERVADAS}
        dados["categorias"] = self.consultar("SELECT id, usuario_id, nome, icone, cor FROM categorias ORDER BY 1")
        dados["f1_supercontas"] = self.consultar(
            "SELECT id, usuario_id, nome, dia_vencimento, categoria_id, descricao FROM f1_supercontas ORDER BY 1")
        dados["f1_lancamentos"] = self.consultar(
            "SELECT conta_id, superconta_id, nao_detalhado, data_compra FROM f1_lancamentos ORDER BY 1")
        return dados

    def recriar_banco(self):
        """Banco v13 vazio no mesmo caminho (para repetir um cenário dentro do mesmo teste)."""
        os.remove(self.caminho_banco)
        db.criar_tabelas()

    def assert_recusado(self, excecao, regex):
        """Recusa antes de qualquer escrita: banco byte a byte igual e nenhum backup."""
        sha, backups = self.sha256(), self.backups()
        with self.assertRaisesRegex(excecao, regex):
            db.migrar_schema_v13(self.caminho_banco)
        self.assertEqual((self.sha256(), self.backups()), (sha, backups))


# ----------------------------------------------------------------------
#  Banco novo
# ----------------------------------------------------------------------
class TestBancoNovoV13(BaseV13):
    def test_nasce_v13_valido_com_todos_os_objetos(self):
        # Sino 6.16: o banco novo nasce v14, que contém a v13 inteira.
        self.assertEqual(self.versao(), 14)
        self.assertEqual(db.VERSAO_SCHEMA_ATUAL, db.VERSAO_SCHEMA_V14)
        self.assertIn(13, db.VERSOES_SUPORTADAS)
        self.assertIn(14, db.VERSOES_SUPORTADAS)
        self.assertNotIn(15, db.VERSOES_SUPORTADAS)
        conexao = _conectar_original(self.caminho_banco)
        try:
            cursor = conexao.cursor()
            self.assertEqual(set(db._estados_v13(cursor).values()), {"valida"})
            self.assertEqual(set(db._estados_v12(cursor).values()), {"valida"})
        finally:
            conexao.close()
        validacao = db.validar_schema_atual(self.caminho_banco)
        self.assertTrue(validacao["ok"], validacao)
        self.assertEqual(validacao["dados_v13_invalidos"], 0)

    def test_colunas_novas_no_fim_das_tabelas(self):
        self.assertEqual(self.colunas("f1_supercontas"),
                         ["id", "usuario_id", "nome", "dia_vencimento", "categoria_id", "descricao",
                          "modalidade", "competencia_inicial", "competencia_final",
                          "dia_fechamento", "fechamento_mes_anterior", "fechamento_desde"])  # + v14 (6.16)
        self.assertEqual(self.colunas("f1_lancamentos"),
                         ["conta_id", "superconta_id", "nao_detalhado", "data_compra", "forma_pagamento"])
        self.assertEqual(self.colunas("categorias"), ["id", "usuario_id", "nome", "icone", "cor", "chave"])
        self.assertEqual(self.colunas("f1_competencias_excluidas"), ["superconta_id", "competencia"])

    def test_superconta_criada_fica_em_credito_com_a_competencia_inicial_da_primeira_fatura(self):
        self.assertEqual(self.consultar(
            "SELECT modalidade, competencia_inicial, competencia_final FROM f1_supercontas WHERE id = ?",
            (self.nubank,)), [("credito", "2026-09", None)])
        outra = supercontas.criar_superconta(self.usuario, "Outra", 10.0, "2027-01-31")
        self.assertEqual(self.consultar("SELECT modalidade, competencia_inicial FROM f1_supercontas WHERE id = ?",
                                        (outra,)), [("credito", "2027-01")])

    def test_nada_alem_da_estrutura_categorias_e_compras_sem_valores_novos(self):
        """E1: nenhuma regra de negócio -- forma de pagamento e competências excluídas vazias. E2 (D03): só
        a "Cartão de crédito" do catálogo fica marcada (testes em test_f1_avista_e2_categorias). AV02
        (27/11/2026): a "Compras à vista" passa a existir sempre, criada no cadastro."""
        self.popular()
        self.assertEqual(self.consultar("SELECT nome, chave FROM categorias WHERE chave IS NOT NULL ORDER BY chave"),
                         [("Cartão de crédito", "cartao_credito"), ("Compras à vista", "compras_avista")])
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_lancamentos WHERE forma_pagamento IS NOT NULL"),
                         [(0,)])
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_competencias_excluidas"), [(0,)])
        self.assertEqual(self.consultar("SELECT DISTINCT modalidade FROM f1_supercontas"), [("credito",)])
        self.assertTrue(db.validar_schema_atual(self.caminho_banco)["ok"])

    def test_banco_novo_e_banco_migrado_tem_o_mesmo_schema(self):
        objetos_novo = self.objetos()
        self.popular()
        self.rebaixar_para_v12()
        db.migrar_schema_v13(self.caminho_banco)
        db.migrar_schema_v14(self.caminho_banco)  # Sino 6.16: o banco novo nasce v14
        self.assertEqual(self.objetos(), objetos_novo)


# ----------------------------------------------------------------------
#  Migração v12 -> v13
# ----------------------------------------------------------------------
class TestMigracaoV13(BaseV13):
    def test_v12_com_dados_recebe_a_v13_com_backup_e_dados_preservados(self):
        self.popular()
        self.rebaixar_para_v12()
        antes, contagens = self.dados_preservados(), self.consultar("SELECT COUNT(*) FROM contas")

        resultado = db.migrar_schema_v13(self.caminho_banco)

        self.assertTrue(resultado["executado"])
        self.assertIn("sino_pre_migracao_v13_", resultado["backup"])
        self.assertTrue(db._verificar_integridade_backup(resultado["backup"]))
        backup = sqlite3.connect(resultado["backup"])
        try:
            self.assertEqual(backup.execute("PRAGMA user_version").fetchone()[0], 12)
        finally:
            backup.close()
        self.assertEqual(self.versao(), 13)
        self.assertEqual(self.dados_preservados(), antes)
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM contas"), contagens)
        self.assertEqual(self.consultar("PRAGMA foreign_key_check"), [])
        self.assertEqual(self.consultar("PRAGMA integrity_check"), [("ok",)])
        self.assertTrue(db.migrar_schema_v14(self.caminho_banco)["executado"])  # Sino 6.16: o atual é a v14
        self.assertTrue(db.validar_schema_atual(self.caminho_banco)["ok"])

    def test_supercontas_existentes_ficam_em_credito_ativas_com_a_primeira_competencia(self):
        self.popular()
        self.rebaixar_para_v12()
        db.migrar_schema_v13(self.caminho_banco)
        self.assertEqual(self.consultar(
            "SELECT id, modalidade, competencia_inicial, competencia_final FROM f1_supercontas ORDER BY id"),
            [(self.nubank, "credito", "2026-09", None),
             (self.outra, "credito", "2026-08", None)])  # compra anterior à primeira fatura
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM categorias WHERE chave IS NOT NULL"), [(0,)])
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_lancamentos WHERE forma_pagamento IS NOT NULL"),
                         [(0,)])
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_competencias_excluidas"), [(0,)])

    def test_competencia_inicial_considera_faturas_compras_e_series(self):
        self.rebaixar_para_v12()
        # Superconta cujas faturas não existem mais: resta só uma série de compras iniciada em 2026-07.
        conexao = _conectar_original(self.caminho_banco)
        try:
            cursor = conexao.cursor()
            cursor.execute("INSERT INTO f1_supercontas (usuario_id, nome, dia_vencimento) VALUES (?, 'S', 10)",
                           (self.usuario,))
            superconta = cursor.lastrowid
            cursor.execute(
                "INSERT INTO series_recorrencia (usuario_id, nome, valor, frequencia, dia_ancora, data_inicio, "
                "horizonte_gerado_ate, posicao_ancora) VALUES (?, 'Série', 10.0, 'mensal', 10, '2026-07-10', "
                "'2026-06-10', 1)", (self.usuario,))
            cursor.execute("INSERT INTO f1_lancamentos_series (serie_id, superconta_id) VALUES (?, ?)",
                           (cursor.lastrowid, superconta))
            conexao.commit()
            self.assertEqual(db._primeiras_competencias(cursor), {self.nubank: "2026-09", superconta: "2026-07"})
        finally:
            conexao.close()

    def test_execucao_repetida_nao_altera_nada(self):
        self.popular()
        self.rebaixar_para_v12()
        db.migrar_schema_v13(self.caminho_banco)
        db.migrar_schema_v14(self.caminho_banco)  # Sino 6.16
        sha, backups = self.sha256(), self.backups()
        for _ in range(3):
            self.assertEqual(db.migrar_schema_v14(self.caminho_banco),
                             {"executado": False, "motivo": "já migrado", "backup": None})
            self.assertEqual(db.migrar_schema_v13(self.caminho_banco),
                             {"executado": False, "motivo": "já migrado", "backup": None})
            self.assertEqual(db.migrar_schema_v12(self.caminho_banco),
                             {"executado": False, "motivo": "já migrado", "backup": None})
            self.assertEqual(db.migrar_schema_v11(self.caminho_banco)["executado"], False)
            self.assertEqual(db.migrar_schema_v7(self.caminho_banco)["executado"], False)
            with mock.patch.object(db, "NOME_DO_BANCO", self.caminho_banco):
                self.assertEqual(db.preparar_banco()["situacao"], "atual")
        self.assertEqual((self.sha256(), self.backups()), (sha, backups))

    def test_banco_novo_ja_e_v13_e_a_migracao_nao_faz_nada(self):
        sha = self.sha256()
        self.assertEqual(db.migrar_schema_v13(self.caminho_banco),
                         {"executado": False, "motivo": "já migrado", "backup": None})
        self.assertEqual((self.sha256(), self.backups()), (sha, []))


class TestCadeiaV11V12V13(BaseV13):
    def rebaixar_para_v11(self):
        """Sem os objetos da v13 e da v12 e com user_version 11, é um banco da Sino 6.13.1."""
        for tabela in ("f1_pagamentos_descricao", "f1_lancamentos_series", "f1_lancamentos", "f1_faturas"):
            self.executar(f"DELETE FROM {tabela}")
        self.executar("DELETE FROM contas WHERE id NOT IN (SELECT id FROM contas WHERE usuario_id = ? AND nome IN "
                      "('Luz', 'Sofá'))", (self.usuario,))
        self.executar("DELETE FROM f1_supercontas")
        apoio_banco.remover_objetos_v12(self.executar)
        self.executar("PRAGMA user_version = 11")
        conexao = _conectar_original(self.caminho_banco)
        try:
            self.assertTrue(db._verificar_schema_v11(conexao.cursor())["ok"])
        finally:
            conexao.close()

    def test_inicializacao_leva_um_banco_v11_ate_a_v13_com_dois_backups(self):
        db.criar_conta_unica(self.usuario, "Luz", 100.0, "2026-09-10")
        _, ids = db.criar_conta_parcelada(self.usuario, "Sofá", 600.0, 3, "2026-09-05")
        pagamentos.registrar_pagamento_parcial(ids[0], 50_00, "2026-09-05")
        self.rebaixar_para_v11()
        antes = {t: self.consultar(f"SELECT * FROM {t} ORDER BY 1") for t in
                 ("contas", "series_recorrencia", "parcelamentos", "pp_pagamentos", "usuarios", "categorias")}

        with mock.patch.object(db, "NOME_DO_BANCO", self.caminho_banco):
            resultado = db.preparar_banco()

        self.assertEqual(resultado["situacao"], "migrado")
        for chave in ("migracao_v12", "migracao_v13", "migracao_v14"):  # Sino 6.16: + v14
            self.assertTrue(resultado[chave]["executado"], chave)
        for chave in ("migracao_v7", "migracao_v8", "migracao_v9", "migracao_v10", "migracao_v11"):
            self.assertFalse(resultado[chave]["executado"], chave)
        self.assertEqual(self.backups(), sorted(os.path.basename(resultado[c]["backup"])
                                                for c in ("migracao_v12", "migracao_v13", "migracao_v14")))
        self.assertEqual(self.versao(), 14)
        depois = {t: self.consultar(f"SELECT * FROM {t} ORDER BY 1") for t in antes if t != "categorias"}
        self.assertEqual(depois, {t: v for t, v in antes.items() if t != "categorias"})
        self.assertEqual(self.consultar("SELECT id, usuario_id, nome, icone, cor FROM categorias ORDER BY 1"),
                         antes["categorias"])
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM categorias WHERE chave IS NOT NULL"), [(0,)])
        self.assertTrue(db.validar_schema_atual(self.caminho_banco)["ok"])
        with mock.patch.object(db, "NOME_DO_BANCO", self.caminho_banco):
            self.assertEqual(db.preparar_banco()["situacao"], "atual")

    def test_migracoes_manuais_em_sequencia(self):
        self.rebaixar_para_v11()
        self.assertTrue(db.migrar_schema_v12(self.caminho_banco)["executado"])
        self.assertEqual(self.versao(), 12)
        self.assertFalse(db.validar_schema_atual(self.caminho_banco)["ok"])  # o atual é a v14 (6.16)
        self.assertTrue(db.migrar_schema_v13(self.caminho_banco)["executado"])
        self.assertFalse(db.validar_schema_atual(self.caminho_banco)["ok"])
        self.assertTrue(db.migrar_schema_v14(self.caminho_banco)["executado"])
        self.assertTrue(db.validar_schema_atual(self.caminho_banco)["ok"])


# ----------------------------------------------------------------------
#  Recusas (nada é gravado) e reversão
# ----------------------------------------------------------------------
class TestRecusasV13(BaseV13):
    def test_anterior_a_v12_e_recusado(self):
        self.rebaixar_para_v12()
        self.executar("PRAGMA user_version = 11")
        self.assert_recusado(db.SchemaV13IncompativelError, "precisa passar pela migração v12")

    def test_versao_futura_e_recusada(self):
        self.executar("PRAGMA user_version = 15")  # Sino 6.16: a v14 passou a ser conhecida
        self.assert_recusado(db.VersaoDeBancoNaoSuportadaError, "14")

    def test_v12_com_item_da_v13_ja_existente_e_recusado(self):
        for preparo, nome in (
                ("ALTER TABLE categorias ADD COLUMN chave TEXT", "categorias.chave"),
                ("ALTER TABLE f1_supercontas ADD COLUMN modalidade TEXT", "f1_supercontas.modalidade"),
                ("CREATE TABLE f1_competencias_excluidas (x)", "f1_competencias_excluidas"),
                ("CREATE INDEX idx_categorias_chave ON categorias(nome)", "idx_categorias_chave")):
            with self.subTest(nome=nome):
                self.rebaixar_para_v12()
                self.executar(preparo)
                self.assert_recusado(db.SchemaV13IncompativelError, f"já tem .*{nome}")
                self.recriar_banco()

    def test_superconta_sem_nenhuma_competencia_e_recusada(self):
        self.rebaixar_para_v12()
        self.executar("INSERT INTO f1_supercontas (usuario_id, nome, dia_vencimento) VALUES (?, 'Vazia', 5)",
                      (self.usuario,))
        self.assert_recusado(db.SchemaV13IncompativelError, "competência inicial não inferível")

    def test_v12_invalido_nao_e_migrado(self):
        self.rebaixar_para_v12()
        self.executar("CREATE INDEX f1_extra ON f1_faturas(competencia)")
        self.assert_recusado(db.BancoNaoPreparadoError, "Banco não está pronto")

    def test_v13_com_objeto_alterado_e_recusado(self):
        for preparo, nome in (
                ("CREATE INDEX f1_extra ON f1_competencias_excluidas(competencia)", "f1_competencias_excluidas"),
                (f"DROP TRIGGER {db.GATILHO_F1_MODALIDADE}", "f1_supercontas"),
                (f"DROP INDEX {db.INDICE_CATEGORIAS_CHAVE}", "idx_categorias_chave")):
            with self.subTest(nome=nome):
                self.executar(preparo)
                self.assertFalse(db.validar_schema_atual(self.caminho_banco)["ok"])
                self.assert_recusado(db.SchemaV13IncompativelError, nome)
                self.recriar_banco()

    def test_falha_depois_das_alteracoes_reverte_tudo_e_preserva_o_backup(self):
        self.popular()
        self.rebaixar_para_v12()
        sha, objetos = self.sha256(), self.objetos()
        with mock.patch.object(db, "_v13_preenchida", return_value=False):
            with self.assertRaisesRegex(RuntimeError, "Validação pós-migração v13 falhou"):
                db.migrar_schema_v13(self.caminho_banco)
        self.assertEqual((self.sha256(), self.objetos(), self.versao()), (sha, objetos, 12))
        self.assertEqual(len(self.backups()), 1)  # o backup permanece no disco
        self.assertTrue(db.migrar_schema_v13(self.caminho_banco)["executado"])  # e a migração segue depois

    def test_falha_no_meio_das_alteracoes_reverte_tudo(self):
        self.popular()
        self.rebaixar_para_v12()
        sha, objetos = self.sha256(), self.objetos()
        original = db._aplicar_v13

        def aplicar_pela_metade(cursor):
            for tabela, coluna, definicao, _ in db.COLUNAS_V13[:3]:
                cursor.execute(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {definicao}")
            raise KeyboardInterrupt  # interrupção (BaseException) no meio da migração

        with mock.patch.object(db, "_aplicar_v13", aplicar_pela_metade):
            with self.assertRaises(KeyboardInterrupt):
                db.migrar_schema_v13(self.caminho_banco)
        self.assertEqual((self.sha256(), self.objetos(), self.versao()), (sha, objetos, 12))
        self.assertIs(db._aplicar_v13, original)
        self.assertTrue(db.migrar_schema_v13(self.caminho_banco)["executado"])
        self.assertTrue(db.migrar_schema_v14(self.caminho_banco)["executado"])  # Sino 6.16
        self.assertTrue(db.validar_schema_atual(self.caminho_banco)["ok"])


# ----------------------------------------------------------------------
#  Restrições do banco e validação dos dados
# ----------------------------------------------------------------------
class TestRestricoesV13(BaseV13):
    def gravar(self, sql, parametros=()):
        """Como o app: `db.conectar()` (chaves estrangeiras ligadas)."""
        conexao = db.conectar()
        try:
            conexao.execute(sql, parametros)
            conexao.commit()
        finally:
            conexao.close()

    def test_valores_fora_do_dominio_sao_recusados(self):
        self.lancar("Compra", 10.0)
        for sql, parametros in (
                ("UPDATE f1_supercontas SET modalidade = 'boleto' WHERE id = ?", (self.nubank,)),
                ("INSERT INTO f1_supercontas (usuario_id, nome, dia_vencimento, modalidade, competencia_inicial) "
                 "VALUES (?, 'X', 5, 'outra', '2026-09')", (self.usuario,)),
                ("UPDATE f1_lancamentos SET forma_pagamento = 'cartao'", ()),
                ("UPDATE categorias SET chave = 'outra' WHERE id = ?", (self.cat["Lazer"],))):
            with self.subTest(sql=sql):
                with self.assertRaises(sqlite3.IntegrityError):
                    self.gravar(sql, parametros)

    def test_modalidade_nao_muda_depois_da_criacao(self):
        with self.assertRaisesRegex(sqlite3.IntegrityError, "modalidade de uma superconta não muda"):
            self.gravar("UPDATE f1_supercontas SET modalidade = 'avista' WHERE id = ?", (self.nubank,))
        self.gravar("UPDATE f1_supercontas SET modalidade = 'credito', nome = 'Novo' WHERE id = ?", (self.nubank,))
        self.gravar("INSERT INTO f1_supercontas (usuario_id, nome, dia_vencimento, modalidade, competencia_inicial) "
                    "VALUES (?, 'À vista', 31, 'avista', '2026-09')", (self.usuario,))
        self.assertEqual(self.consultar("SELECT nome, modalidade FROM f1_supercontas ORDER BY id"),
                         [("Novo", "credito"), ("À vista", "avista")])

    def test_chave_de_categoria_unica_por_usuario(self):
        outro = self.criar_usuario(email="outro@sino.com")
        db.inicializar_categorias_padrao(outro)
        categorias_outro = {c["nome"]: c["id"] for c in db.listar_categorias(outro)}
        self.gravar("UPDATE categorias SET chave = 'cartao_credito' WHERE id = ?", (self.cat["Cartão de crédito"],))
        self.gravar("UPDATE categorias SET chave = 'cartao_credito' WHERE id = ?",
                    (categorias_outro["Cartão de crédito"],))  # outro usuário: permitido
        with self.assertRaises(sqlite3.IntegrityError):
            self.gravar("UPDATE categorias SET chave = 'cartao_credito' WHERE id = ?", (self.cat["Lazer"],))
        # AV02 (27/11/2026): a "Compras à vista" já existe desde o cadastro -- a mesma chave em outra categoria
        # do usuário é recusada; liberada a original, a outra chave vale para outra categoria.
        with self.assertRaises(sqlite3.IntegrityError):
            self.gravar("UPDATE categorias SET chave = 'compras_avista' WHERE id = ?", (self.cat["Lazer"],))
        self.gravar("UPDATE categorias SET chave = NULL WHERE id = ?", (self.cat["Compras à vista"],))
        self.gravar("UPDATE categorias SET chave = 'compras_avista' WHERE id = ?", (self.cat["Lazer"],))
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM categorias WHERE chave IS NULL")[0][0],
                         self.consultar("SELECT COUNT(*) FROM categorias")[0][0] - 4)  # várias sem chave

    def test_competencia_excluida_unica_e_com_superconta_existente(self):
        self.gravar("INSERT INTO f1_competencias_excluidas VALUES (?, '2026-10')", (self.nubank,))
        with self.assertRaises(sqlite3.IntegrityError):
            self.gravar("INSERT INTO f1_competencias_excluidas VALUES (?, '2026-10')", (self.nubank,))
        with self.assertRaises(sqlite3.IntegrityError):
            self.gravar("INSERT INTO f1_competencias_excluidas VALUES (999999, '2026-10')")
        self.assertTrue(db.validar_schema_atual(self.caminho_banco)["ok"])

    def test_validacao_acusa_dados_fora_das_regras(self):
        compra = self.lancar("Compra", 10.0)
        for sql, parametros in (
                ("UPDATE f1_supercontas SET competencia_inicial = NULL WHERE id = ?", (self.nubank,)),
                ("UPDATE f1_supercontas SET competencia_inicial = '2026-13' WHERE id = ?", (self.nubank,)),
                ("UPDATE f1_supercontas SET competencia_final = '2026-09' WHERE id = ?", (self.nubank,)),
                ("UPDATE f1_supercontas SET competencia_final = '2026/12' WHERE id = ?", (self.nubank,)),
                ("UPDATE f1_lancamentos SET forma_pagamento = 'pix' WHERE conta_id = ?", (compra,)),
                ("INSERT INTO f1_competencias_excluidas VALUES (?, '2026-08')", (self.nubank,)),
                ("INSERT INTO f1_competencias_excluidas VALUES (?, '2026-1')", (self.nubank,))):
            with self.subTest(sql=sql):
                estado = self.consultar("SELECT competencia_inicial, competencia_final FROM f1_supercontas "
                                        "WHERE id = ?", (self.nubank,))[0]
                self.executar(sql, parametros)
                validacao = db.validar_schema_atual(self.caminho_banco)
                self.assertFalse(validacao["ok"])
                self.assertEqual(validacao["dados_v13_invalidos"], 1)
                self.assertIn("dados_v13_invalidos", str(db.BancoNaoPreparadoError(validacao)))
                self.executar("DELETE FROM f1_competencias_excluidas")
                self.executar("UPDATE f1_lancamentos SET forma_pagamento = NULL")
                self.executar("UPDATE f1_supercontas SET competencia_inicial = ?, competencia_final = ? WHERE id = ?",
                              (*estado, self.nubank))
                self.assertTrue(db.validar_schema_atual(self.caminho_banco)["ok"])

    def test_dados_validos_do_modelo(self):
        """Uma superconta à vista com compra com forma de pagamento, encerrada, com competência excluída
        dentro do período: estrutura válida (as regras de uso são das etapas seguintes)."""
        self.executar("INSERT INTO f1_supercontas (id, usuario_id, nome, dia_vencimento, modalidade, "
                      "competencia_inicial, competencia_final) VALUES (50, ?, 'À vista', 31, 'avista', '2026-09', "
                      "'2027-01')", (self.usuario,))
        conta = self.executar("INSERT INTO contas (usuario_id, nome, valor, data_vencimento, status) "
                              "VALUES (?, 'Pão', 8.0, '2026-09-30', 'pago')", (self.usuario,))
        self.executar("INSERT INTO f1_lancamentos (conta_id, superconta_id, data_compra, forma_pagamento) "
                      "VALUES (?, 50, '2026-09-03', 'dinheiro')", (conta,))
        self.executar("INSERT INTO f1_competencias_excluidas VALUES (50, '2026-12')")
        self.assertTrue(db.validar_schema_atual(self.caminho_banco)["ok"])
        self.executar("INSERT INTO f1_competencias_excluidas VALUES (50, '2027-01')")  # a partir da final
        self.assertFalse(db.validar_schema_atual(self.caminho_banco)["ok"])


class TestExclusoesComCompetenciasExcluidas(BaseV13):
    """Exclusão explícita (sem cascata): quem apaga a superconta apaga antes as competências excluídas."""

    def test_excluir_a_superconta_inteira_apaga_as_competencias_excluidas(self):
        self.executar("INSERT INTO f1_competencias_excluidas VALUES (?, '2026-10')", (self.nubank,))
        supercontas.excluir_superconta(self.nubank, "2026-09", "em_diante")
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_supercontas"), [(0,)])
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_competencias_excluidas"), [(0,)])
        self.assertEqual(self.consultar("PRAGMA foreign_key_check"), [])

    def test_excluir_o_usuario_apaga_as_competencias_excluidas(self):
        self.executar("INSERT INTO f1_competencias_excluidas VALUES (?, '2026-10')", (self.nubank,))
        db.excluir_usuario(db.conferir_senha_para_exclusao(self.usuario, "senha123"))
        for tabela in ("f1_competencias_excluidas", "f1_supercontas", "categorias", "usuarios"):
            self.assertEqual(self.consultar(f"SELECT COUNT(*) FROM {tabela}"), [(0,)], tabela)
        self.assertEqual(self.consultar("PRAGMA foreign_key_check"), [])


if __name__ == "__main__":
    unittest.main()
