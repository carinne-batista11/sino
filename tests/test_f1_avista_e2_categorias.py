"""
test_f1_avista_e2_categorias.py — F1 À Vista, E2 (25/11/2026): categorias padrão das supercontas (D03/D04).

"Cartão de crédito" (modalidade crédito) e "Compras à vista" (modalidade à vista), marcadas por
`categorias.chave` (schema v13, sem nova versão):
  * reaproveitamento da existente com o nome (mesmo id, ícone e cor; maiúsculas e espaços ignorados;
    duplicadas: a de menor id) e criação quando falta -- AV02 (27/11/2026): as duas existem SEMPRE, para
    todos os usuários, com ou sem supercontas (antes: só quando uma superconta da modalidade precisava). Os
    testes que esperavam a regra antiga foram atualizados para a nova, com o mesmo rigor (marcadas, criadas,
    ids, ícones, cores e chaves conferidos);
  * rotina idempotente (`db.garantir_categorias_padrao`, na inicialização): sem nada a fazer, nada é gravado;
  * atribuição automática pela modalidade (criação e supercontas existentes, D04);
  * proteção (nome, ícone, cor, exclusão), nomes reservados, fora do limite de 30 e dos seletores;
  * associações existentes de contas comuns preservadas; herança da M02; gráficos sem duplicação;
  * exclusão da conta do usuário; isolamento entre usuários; telas (Categorias, seletores, formulários
    da superconta sem seletor de categoria).
"""

import hashlib
import unittest
from unittest import mock

from apoio_banco import TesteComBancoTemporario, db
from test_f1_compras_colunas import TesteColunas
from test_f1_interface import TesteF1Interface
from test_f1_supercontas import TesteSupercontas, criar_lancamento_prototipo
from test_613_editar_detalhes_prototipo import Base as BaseEditar
from test_613_telas_e2_e4_prototipo import BaseTelas, percorrer

import flet as ft
import main
import pagamentos  # noqa: F401  (registro de pagamentos usado pela camada das supercontas)
import supercontas

CARTAO, AVISTA = "Cartão de crédito", "Compras à vista"


class BaseE2(TesteComBancoTemporario):
    def setUp(self):
        super().setUp()
        supercontas.garantir_tabelas()
        self.usuario = self.criar_usuario()
        db.inicializar_categorias_padrao(self.usuario)
        self.cat = {c["nome"]: c["id"] for c in db.listar_categorias(self.usuario)}

    def sha(self):
        with open(db.NOME_DO_BANCO, "rb") as arquivo:
            return hashlib.sha256(arquivo.read()).hexdigest()

    def categoria(self, categoria_id):
        linha = self.consultar("SELECT id, usuario_id, nome, icone, cor, chave FROM categorias WHERE id = ?",
                               (categoria_id,))
        return linha[0] if linha else None

    def chaves(self, usuario_id=None):
        return dict(self.consultar("SELECT chave, id FROM categorias WHERE usuario_id = ? AND chave IS NOT NULL",
                                   (usuario_id or self.usuario,)))

    def legado(self, usuario_id=None):
        """Estado de antes da E2: nenhuma categoria marcada."""
        self.executar("UPDATE categorias SET chave = NULL WHERE usuario_id = ?", (usuario_id or self.usuario,))

    def superconta_avista(self, usuario_id=None, nome="Dia a dia", competencia="2026-09"):
        """Superconta à vista gravada direto (a criação À Vista é da E4); só a estrutura da v13."""
        return self.executar(
            "INSERT INTO f1_supercontas (usuario_id, nome, dia_vencimento, modalidade, competencia_inicial) "
            "VALUES (?, ?, 31, 'avista', ?)", (usuario_id or self.usuario, nome, competencia))

    def tudo(self):
        return {t: self.consultar(f"SELECT * FROM {t} ORDER BY 1")
                for t in ("categorias", "contas", "series_recorrencia", "f1_supercontas")}


# ============================================================================ criação e reaproveitamento
class TestCriacaoEReaproveitamento(BaseE2):
    def test_cadastro_marca_a_cartao_do_catalogo_e_cria_compras_a_vista(self):
        # AV02: o catálogo de 16 + "Compras à vista" (antes: só com uma superconta à vista).
        self.assertEqual(len(self.cat), 17)
        cartao = self.categoria(self.cat[CARTAO])
        self.assertEqual(cartao[2:], (CARTAO, "\U0001F4B3", "#A990D8", "cartao_credito"))
        avista = self.categoria(self.cat[AVISTA])
        self.assertEqual(avista[2:], (AVISTA, "\U0001F4B5", "#1976D2", "compras_avista"))
        self.assertEqual(self.chaves(), {"cartao_credito": self.cat[CARTAO], "compras_avista": self.cat[AVISTA]})
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM f1_supercontas"), [(0,)])  # sem nenhuma superconta
        self.assertEqual(sorted(c["nome"] for c in db.listar_categorias(self.usuario) if c["padrao"]), [CARTAO, AVISTA])
        self.assertEqual(db.contar_categorias_personalizaveis(self.usuario), 15)  # as padrão fora do limite

    def test_cadastro_pelo_fluxo_real_tambem_marca(self):
        outro = self.criar_usuario(email="outro@sino.com")
        db.inicializar_categorias_padrao(outro)
        self.assertEqual(sorted(self.chaves(outro)), ["cartao_credito", "compras_avista"])

    def test_reaproveita_a_existente_com_mesmo_id_icone_e_cor(self):
        self.executar("UPDATE categorias SET icone = '🏦', cor = '#00ACC1' WHERE id = ?", (self.cat[CARTAO],))
        self.legado()
        antes = self.categoria(self.cat[CARTAO])
        # AV02: as duas existentes com o nome são marcadas (nenhuma criada), mesmo sem supercontas.
        self.assertEqual(db.garantir_categorias_padrao(), {"marcadas": 2, "criadas": 0, "supercontas": 0})
        self.assertEqual(self.categoria(self.cat[CARTAO]), antes[:5] + ("cartao_credito",))
        self.assertEqual(self.chaves()["compras_avista"], self.cat[AVISTA])
        self.assertEqual(len(db.listar_categorias(self.usuario)), 17)

    def test_reaproveitamento_ignora_maiusculas_e_espacos_e_escolhe_a_de_menor_id(self):
        self.legado()
        self.executar("UPDATE categorias SET nome = '  cartão   DE crédito ' WHERE id = ?", (self.cat[CARTAO],))
        duplicada = self.executar("INSERT INTO categorias (usuario_id, nome, cor) VALUES (?, ?, '#0097A7')",
                                  (self.usuario, CARTAO))
        db.garantir_categorias_padrao()
        self.assertEqual(self.chaves(), {"cartao_credito": self.cat[CARTAO], "compras_avista": self.cat[AVISTA]})
        self.assertIsNone(self.categoria(duplicada)[5])  # a outra segue como categoria comum, sem mescla
        self.assertEqual(self.categoria(self.cat[CARTAO])[2], "  cartão   DE crédito ")  # nome preservado

    def test_acento_diferente_nao_e_o_mesmo_nome(self):
        self.legado()
        self.executar("UPDATE categorias SET nome = 'Cartao de credito' WHERE id = ?", (self.cat[CARTAO],))
        self.assertEqual(db.garantir_categorias_padrao(), {"marcadas": 1, "criadas": 1, "supercontas": 0})
        # Sem acento não é o mesmo nome: a "Cartao de credito" segue comum e a padrão é criada (AV02).
        self.assertIsNone(self.categoria(self.cat[CARTAO])[5])
        self.assertNotEqual(self.chaves()["cartao_credito"], self.cat[CARTAO])
        self.assertEqual(self.chaves()["compras_avista"], self.cat[AVISTA])

    def test_cria_a_cartao_quando_falta_mesmo_sem_superconta(self):
        self.executar("DELETE FROM categorias WHERE id = ?", (self.cat[CARTAO],))
        # AV02: a rotina cria a que falta mesmo sem nenhuma superconta (antes: só quando uma precisava).
        self.assertEqual(db.garantir_categorias_padrao(), {"marcadas": 0, "criadas": 1, "supercontas": 0})
        nova = self.chaves()["cartao_credito"]
        self.assertEqual(db.garantir_categorias_padrao(), {"marcadas": 0, "criadas": 0, "supercontas": 0})
        sc = supercontas.criar_superconta(self.usuario, "Nubank", 100.0, "2026-09-20")
        self.assertEqual(self.chaves()["cartao_credito"], nova)  # reaproveitada, sem outra criação
        self.assertEqual(self.categoria(nova)[2:], (CARTAO, "\U0001F4B3", "#A990D8", "cartao_credito"))
        self.assertEqual(supercontas.obter_superconta(sc)["categoria_id"], nova)

    def test_cor_preferida_em_uso_vale_a_primeira_livre_da_paleta(self):
        self.executar("DELETE FROM categorias WHERE id = ?", (self.cat[CARTAO],))
        db.criar_categoria(self.usuario, "Roxa", cor="#A990D8")
        supercontas.criar_superconta(self.usuario, "Nubank", 100.0, "2026-09-20")
        usadas = {c["cor"] for c in db.listar_categorias(self.usuario) if c["nome"] != CARTAO}
        esperada = next(c for c in db.PALETA_CORES_CATEGORIAS if c not in usadas)
        self.assertEqual(self.categoria(self.chaves()["cartao_credito"])[4], esperada)

    def test_compras_a_vista_criada_para_superconta_a_vista(self):
        # Usuário de antes da AV02 (sem "Compras à vista") com uma superconta à vista.
        self.executar("DELETE FROM categorias WHERE id = ?", (self.cat[AVISTA],))
        sc = self.superconta_avista()
        self.assertEqual(db.garantir_categorias_padrao(), {"marcadas": 0, "criadas": 1, "supercontas": 1})
        avista = self.chaves()["compras_avista"]
        self.assertEqual(self.categoria(avista)[2:], (AVISTA, "\U0001F4B5", "#1976D2", "compras_avista"))
        self.assertEqual(self.consultar("SELECT categoria_id FROM f1_supercontas WHERE id = ?", (sc,)), [(avista,)])

    def test_compras_a_vista_existente_e_reaproveitada(self):
        # O nome é reservado desde a E2: uma "Compras à vista" de antes só existe gravada direto. AV02: o
        # usuário é de antes da AV02 (sem a criada no cadastro).
        self.executar("DELETE FROM categorias WHERE id = ?", (self.cat[AVISTA],))
        propria = self.executar("INSERT INTO categorias (usuario_id, nome, icone, cor) VALUES (?, ?, ?, ?)",
                                (self.usuario, "compras à  VISTA", "🧾", "#00ACC1"))
        self.assertEqual(db.garantir_categorias_padrao()["marcadas"], 1)  # marcada mesmo sem superconta à vista
        self.superconta_avista()
        self.assertEqual(db.garantir_categorias_padrao(), {"marcadas": 0, "criadas": 0, "supercontas": 1})
        self.assertEqual(self.categoria(propria)[2:], ("compras à  VISTA", "🧾", "#00ACC1", "compras_avista"))

    def test_sem_cor_livre_a_padrao_fica_sem_cor_gravada(self):
        self.executar("DELETE FROM categorias WHERE usuario_id = ?", (self.usuario,))
        # Banco legado com todas as cores em uso (acima do limite de hoje): gravadas direto.
        for indice, cor in enumerate(db.PALETA_CORES_CATEGORIAS):
            self.executar("INSERT INTO categorias (usuario_id, nome, cor) VALUES (?, ?, ?)",
                          (self.usuario, f"C{indice}", cor))
        self.superconta_avista()
        db.garantir_categorias_padrao()
        self.assertIsNone(self.categoria(self.chaves()["compras_avista"])[4])
        cores = db.cores_de_exibicao(db.listar_categorias(self.usuario))
        self.assertNotEqual(cores[self.chaves()["compras_avista"]], db.COR_RESERVADA_SEM_CATEGORIA)


# ============================================================================ idempotência
class TestIdempotencia(BaseE2):
    def test_segunda_execucao_nao_grava_nada(self):
        supercontas.criar_superconta(self.usuario, "Nubank", 100.0, "2026-09-20")
        self.superconta_avista()
        self.legado()
        self.executar("UPDATE f1_supercontas SET categoria_id = ?", (self.cat["Esportes"],))
        self.executar("DELETE FROM categorias WHERE id = ?", (self.cat[AVISTA],))  # AV02: usuário de antes dela
        primeira = db.garantir_categorias_padrao()
        self.assertEqual(primeira, {"marcadas": 1, "criadas": 1, "supercontas": 2})
        antes, sha = self.tudo(), self.sha()
        for _ in range(3):
            self.assertEqual(db.garantir_categorias_padrao(), {"marcadas": 0, "criadas": 0, "supercontas": 0})
        self.assertEqual(self.tudo(), antes)
        self.assertEqual(self.sha(), sha)  # nem o arquivo muda
        self.assertEqual(len(self.consultar("SELECT id FROM categorias WHERE usuario_id = ? AND nome IN (?, ?)",
                                            (self.usuario, CARTAO, AVISTA))), 2)

    def test_inicializacao_do_app_repetida_nao_duplica_nem_grava(self):
        self.legado()
        db.preparar_banco()
        db.garantir_categorias_padrao()
        antes, sha = self.tudo(), self.sha()
        for _ in range(2):
            self.assertEqual(db.preparar_banco()["situacao"], "atual")
            db.garantir_categorias_padrao()
        self.assertEqual((self.tudo(), self.sha()), (antes, sha))

    def test_falha_no_meio_desfaz_tudo(self):
        self.legado()
        outro = self.criar_usuario(email="outro@sino.com")
        db.inicializar_categorias_padrao(outro)
        self.legado(outro)
        antes, sha = self.tudo(), self.sha()
        original = db._garantir_categorias_padrao_no_cursor
        chamadas = []

        def falhar_no_segundo(cursor, usuario_id):
            chamadas.append(usuario_id)
            resultado = original(cursor, usuario_id)
            if len(chamadas) == 2:
                raise RuntimeError("falha simulada")
            return resultado

        with mock.patch.object(db, "_garantir_categorias_padrao_no_cursor", falhar_no_segundo):
            with self.assertRaises(RuntimeError):
                db.garantir_categorias_padrao()
        self.assertEqual((self.tudo(), self.sha()), (antes, sha))

    def test_exige_o_schema_v13(self):
        self.executar("DROP INDEX idx_categorias_chave")
        self.executar("ALTER TABLE categorias DROP COLUMN chave")
        antes = self.sha()
        with self.assertRaises(RuntimeError):
            db.garantir_categorias_padrao()
        self.assertEqual(self.sha(), antes)


# ============================================================================ isolamento entre usuários
class TestIsolamento(BaseE2):
    def test_cada_usuario_tem_as_suas(self):
        outro = self.criar_usuario(email="outro@sino.com")
        db.inicializar_categorias_padrao(outro)
        cat_outro = {c["nome"]: c["id"] for c in db.listar_categorias(outro)}
        self.superconta_avista(outro)
        db.garantir_categorias_padrao()
        # AV02: cada usuário tem as duas, as próprias (o à vista do outro não muda nada aqui).
        self.assertEqual(self.chaves(), {"cartao_credito": self.cat[CARTAO], "compras_avista": self.cat[AVISTA]})
        self.assertEqual(set(self.chaves(outro)), {"cartao_credito", "compras_avista"})
        self.assertNotEqual(self.chaves()["cartao_credito"], self.chaves(outro)["cartao_credito"])
        self.assertEqual(self.chaves(outro)["cartao_credito"], cat_outro[CARTAO])
        sc = supercontas.criar_superconta(outro, "Inter", 10.0, "2026-09-10")
        self.assertEqual(supercontas.obter_superconta(sc)["categoria_id"], cat_outro[CARTAO])

    def test_categoria_de_outro_usuario_nao_e_alterada_nem_recusada_por_aqui(self):
        outro = self.criar_usuario(email="outro@sino.com")
        db.inicializar_categorias_padrao(outro)
        cartao_outro = self.chaves(outro)["cartao_credito"]
        self.assertFalse(db.editar_categoria(self.usuario, cartao_outro, nome="X"))
        self.assertFalse(db.excluir_categoria(self.usuario, cartao_outro))
        self.assertEqual(self.categoria(cartao_outro)[2], CARTAO)

    def test_mesmo_nome_reservado_vale_para_todos(self):
        outro = self.criar_usuario(email="outro@sino.com")
        with self.assertRaises(db.NomeReservadoError):
            db.criar_categoria(outro, CARTAO)


# ============================================================================ proteção e nomes reservados
class TestProtecao(BaseE2):
    def test_padrao_nao_se_edita(self):
        self.superconta_avista()
        db.garantir_categorias_padrao()
        antes = self.tudo()
        for categoria_id in self.chaves().values():
            for campos in ({"nome": "Outro"}, {"icone": "🏦"}, {"cor": "#00ACC1"}, {}):
                with self.subTest(categoria_id=categoria_id, campos=campos):
                    with self.assertRaises(db.CategoriaProtegidaError) as recusa:
                        db.editar_categoria(self.usuario, categoria_id, **campos)
                    self.assertIn("não pode ser editada nem excluída", str(recusa.exception))
        self.assertEqual(self.tudo(), antes)

    def test_padrao_nao_se_exclui(self):
        conta = db.criar_conta_unica(self.usuario, "Anuidade", 50.0, "2026-09-05", categoria_id=self.cat[CARTAO])
        antes = self.tudo()
        with self.assertRaises(db.CategoriaProtegidaError):
            db.excluir_categoria(self.usuario, self.cat[CARTAO])
        self.assertEqual(self.tudo(), antes)
        self.assertEqual(self.consultar("SELECT categoria_id FROM contas WHERE id = ?", (conta,)), [(self.cat[CARTAO],)])

    def test_nomes_reservados_na_criacao(self):
        for nome in (CARTAO, AVISTA, "  cartão de CRÉDITO ", "COMPRAS   À VISTA"):
            with self.subTest(nome=nome):
                with self.assertRaises(db.NomeReservadoError):
                    db.criar_categoria(self.usuario, nome)
        self.assertEqual(len(db.listar_categorias(self.usuario)), 17)  # AV02: 16 do catálogo + "Compras à vista"
        db.criar_categoria(self.usuario, "Cartão de crédito PJ")  # outro nome: permitido
        db.criar_categoria(self.usuario, "Cartao de credito")     # sem acento: outro nome

    def test_nomes_reservados_na_edicao(self):
        lazer = self.cat["Lazer"]
        for nome in (CARTAO, AVISTA, "compras à vista"):
            with self.subTest(nome=nome):
                with self.assertRaises(db.NomeReservadoError):
                    db.editar_categoria(self.usuario, lazer, nome=nome)
        self.assertEqual(self.categoria(lazer)[2], "Lazer")
        self.assertTrue(db.editar_categoria(self.usuario, lazer, nome="Passeios", icone="🎢"))

    def test_duplicada_legada_mantem_o_proprio_nome(self):
        duplicada = self.executar("INSERT INTO categorias (usuario_id, nome, cor) VALUES (?, ?, '#0097A7')",
                                  (self.usuario, "CARTÃO DE CRÉDITO"))
        self.assertTrue(db.editar_categoria(self.usuario, duplicada, nome="CARTÃO DE CRÉDITO", cor="#00ACC1"))
        with self.assertRaises(db.NomeReservadoError):
            db.editar_categoria(self.usuario, duplicada, nome=AVISTA)
        self.assertTrue(db.excluir_categoria(self.usuario, duplicada))  # comum: pode ser excluída


# ============================================================================ paleta (ressalva 1, alternativa C)
class TestPaleta32(unittest.TestCase):
    ORIGINAIS = ["#64B5F6", "#1976D2", "#0277BD", "#3F51B5", "#5C6BC0", "#A990D8", "#7E57C2", "#8E24AA", "#CE93D8",
                 "#C2185B", "#EC407A", "#F48FB1", "#E53935", "#EF5350", "#F3756A", "#EF9A9A", "#FF7043", "#FFAB91",
                 "#F57C00", "#FFA000", "#FFD54F", "#FBC02D", "#AFB42B", "#96E199", "#43A047", "#00897B", "#80CBC4",
                 "#77E3D3", "#0097A7", "#00ACC1"]

    def test_30_originais_preservadas_na_mesma_ordem_e_duas_novas(self):
        paleta = db.PALETA_CORES_CATEGORIAS
        self.assertEqual(len(paleta), 32)
        self.assertEqual([c for c in paleta if c in self.ORIGINAIS], self.ORIGINAIS)
        self.assertEqual([c for c in paleta if c not in self.ORIGINAIS], list(db.CORES_NOVAS_DA_PALETA_E2))
        self.assertEqual(set(db.CORES_NOVAS_DA_PALETA_E2), {"#E040FB", "#795548"})
        self.assertNotIn(db.COR_RESERVADA_SEM_CATEGORIA, paleta)
        self.assertTrue(set(db.CORES_CATEGORIAS_PRE_CRIADAS) <= set(paleta))
        self.assertTrue({cor for _, _, cor in db.CATEGORIAS_PADRAO.values()} <= set(paleta))

    def test_texto_legivel_sobre_as_novas(self):
        for cor in db.CORES_NOVAS_DA_PALETA_E2:
            with self.subTest(cor=cor):
                texto = main.texto_sobre_cor_de_categoria(cor, "#FFFFFF", "#000000")
                maior, menor = sorted((main._luminancia(texto), main._luminancia(cor)), reverse=True)
                self.assertGreaterEqual((maior + 0.05) / (menor + 0.05), 4.6)


class TestCoresExistentesPreservadas(BaseE2):
    def test_cores_e_vinculos_nao_mudam(self):
        conta = db.criar_conta_unica(self.usuario, "Luz", 120.0, "2026-09-25", categoria_id=self.cat["Moradia"])
        antes = self.tudo()
        self.assertEqual(db.garantir_categorias_padrao(), {"marcadas": 0, "criadas": 0, "supercontas": 0})
        self.assertEqual(self.tudo(), antes)
        cores = {c["nome"]: c["cor"] for c in db.listar_categorias(self.usuario)}
        self.assertEqual([cores[n] for n, _ in db.CATEGORIAS_PRE_CRIADAS], db.CORES_CATEGORIAS_PRE_CRIADAS)
        self.assertEqual(self.consultar("SELECT categoria_id FROM contas WHERE id = ?", (conta,)), [(self.cat["Moradia"],)])


# ============================================================================ limite de 30
class TestLimite(BaseE2):
    def test_padrao_fora_do_limite_de_30(self):
        """Ressalva 1 resolvida (alternativa C, 26/11): com a paleta de 32, as 30 personalizáveis + as 2 padrão
        recebem cores automáticas, todas distintas e da paleta."""
        self.superconta_avista()
        db.garantir_categorias_padrao()  # 15 comuns do catálogo + "Cartão de crédito" + "Compras à vista"
        self.assertEqual(db.contar_categorias_personalizaveis(self.usuario), 15)
        for indice in range(15):
            db.criar_categoria(self.usuario, f"Extra {indice}")  # cor automática
        categorias = db.listar_categorias(self.usuario)
        self.assertEqual(db.contar_categorias_personalizaveis(self.usuario), 30)
        self.assertEqual(len(categorias), 32)
        cores = [c["cor"] for c in categorias]
        self.assertEqual(sorted(cores), sorted(db.PALETA_CORES_CATEGORIAS))  # todas distintas, a paleta inteira
        with self.assertRaises(ValueError):
            db.criar_categoria(self.usuario, "Uma a mais", cor="#000099")
        with self.assertRaises(ValueError):
            db.criar_categoria(self.usuario, "Uma a mais")
        self.assertEqual(db.contar_categorias_personalizaveis(self.usuario), 30)

    def test_contagem_sem_as_padrao(self):
        self.assertEqual(db.contar_categorias_personalizaveis(self.usuario), 15)
        outro = self.criar_usuario(email="outro@sino.com")
        self.assertEqual(db.contar_categorias_personalizaveis(outro), 0)


# ============================================================================ supercontas e associações
class TestAtribuicaoEAssociacoes(BaseE2):
    def test_criar_superconta_recebe_a_cartao(self):
        sc = supercontas.criar_superconta(self.usuario, "Nubank", 100.0, "2026-09-20", descricao="X")
        self.assertEqual(supercontas.obter_superconta(sc)["categoria_id"], self.cat[CARTAO])
        with self.assertRaises(TypeError):  # não há parâmetro de categoria
            supercontas.criar_superconta(self.usuario, "Inter", 100.0, "2026-09-20", self.cat["Lazer"])

    def test_editar_superconta_nao_muda_a_categoria(self):
        sc = supercontas.criar_superconta(self.usuario, "Nubank", 100.0, "2026-09-20")
        supercontas.editar_superconta(sc, "2026-09", "Nubank PJ", descricao="Nova", total=150.0)
        self.assertEqual(supercontas.obter_superconta(sc)["categoria_id"], self.cat[CARTAO])
        with self.assertRaises(TypeError):
            supercontas.editar_superconta(sc, "2026-09", "Nubank", self.cat["Lazer"])

    def test_supercontas_existentes_passam_a_cartao_e_compras_proprias_ficam(self):
        """D04, como o "teste D4" do banco fictício (Esportes)."""
        sc = supercontas.criar_superconta(self.usuario, "teste D4", 500.0, "2026-09-20")
        propria = supercontas.criar_lancamento(sc, "Tênis", 200.0, "unica", "2026-09", categoria_id=self.cat["Esportes"])
        herdada = supercontas.criar_lancamento(sc, "Feira", 100.0, "unica", "2026-09")
        self.executar("UPDATE f1_supercontas SET categoria_id = ? WHERE id = ?", (self.cat["Esportes"], sc))
        self.legado()
        db.garantir_categorias_padrao()
        self.assertEqual(supercontas.obter_superconta(sc)["categoria_id"], self.cat[CARTAO])
        self.assertEqual(supercontas.obter_lancamento(propria)["categoria_id"], self.cat["Esportes"])
        h = supercontas.obter_lancamento(herdada)
        self.assertEqual((h["categoria_id"], h["categoria_efetiva_id"], h["categoria_herdada"]),
                         (None, self.cat[CARTAO], True))  # M02: nada gravado na compra

    def test_contas_comuns_mantem_a_cartao(self):
        self.legado()
        conta = db.criar_conta_unica(self.usuario, "Anuidade", 50.0, "2026-09-05", categoria_id=self.cat[CARTAO])
        serie, _ = db.criar_serie_recorrente(self.usuario, "Seguro", 30.0, "2026-09-10", "mensal",
                                             categoria_id=self.cat[CARTAO])
        db.garantir_categorias_padrao()
        self.assertEqual(self.consultar("SELECT categoria_id FROM contas WHERE id = ?", (conta,)), [(self.cat[CARTAO],)])
        self.assertEqual(self.consultar("SELECT categoria_id FROM series_recorrencia WHERE id = ?", (serie,)),
                         [(self.cat[CARTAO],)])
        db.editar_conta_ocorrencia(conta, nome="Anuidade 2026", categoria_id=self.cat[CARTAO])  # mantida
        self.assertEqual(self.consultar("SELECT nome, categoria_id FROM contas WHERE id = ?", (conta,)),
                         [("Anuidade 2026", self.cat[CARTAO])])

    def test_excluir_usuario_apaga_as_padrao_e_o_resto(self):
        supercontas.criar_superconta(self.usuario, "Nubank", 100.0, "2026-09-20")
        self.superconta_avista()
        db.garantir_categorias_padrao()
        outro = self.criar_usuario(email="outro@sino.com")
        db.inicializar_categorias_padrao(outro)
        do_outro = self.consultar("SELECT * FROM categorias WHERE usuario_id = ? ORDER BY id", (outro,))
        db.excluir_usuario(db.conferir_senha_para_exclusao(self.usuario, "senha123"))
        for tabela in ("categorias", "f1_supercontas", "contas"):
            self.assertEqual(self.consultar(f"SELECT COUNT(*) FROM {tabela} WHERE usuario_id = ?",
                                            (self.usuario,))[0][0], 0, tabela)
        self.assertEqual(self.consultar("SELECT * FROM categorias WHERE usuario_id = ? ORDER BY id", (outro,)), do_outro)
        self.assertEqual(self.consultar("PRAGMA foreign_key_check"), [])
        self.assertTrue(db.validar_schema_atual()["ok"])


# ============================================================================ gráficos
class TestGraficos(TesteSupercontas):
    def grafico(self, competencia="2026-09"):
        return {i["nome"]: i["total"] for i in db.gastos_por_categoria(self.usuario, f"{competencia}-01",
                                                                      f"{competencia}-30")}

    def test_distribuicao_muda_so_de_fatia_sem_duplicar(self):
        """D04: a superconta legada com "Esportes" passa a "Cartão de crédito"; as compras com categoria
        própria ficam; o total do mês, de Início e do gráfico continuam iguais (sem contagem dupla)."""
        self.lancar("Mercado", 300.0, categoria="Moradia")
        self.lancar("Feira", 100.0)
        db.criar_conta_unica(self.usuario, "Luz", 120.0, "2026-09-25", categoria_id=self.cat["Moradia"])
        self.executar("UPDATE f1_supercontas SET categoria_id = ? WHERE id = ?", (self.cat["Esportes"], self.nubank))
        antes = self.grafico()
        self.assertEqual(antes, {"Moradia": 420.0, "Esportes": 500.0})
        db.garantir_categorias_padrao()
        depois = self.grafico()
        self.assertEqual(depois, {"Moradia": 420.0, CARTAO: 500.0})  # Feira (100) + não detalhado (400)
        total, _ = db.resumo_do_periodo(self.usuario, "2026-09-01", "2026-09-30")
        self.assertEqual(round(sum(depois.values()), 2), total)
        self.assertEqual(round(sum(c["valor"] for c in db.listar_contas(self.usuario, "2026-09")), 2), total)


# ============================================================================ telas
class TestTelaCategorias(BaseTelas):
    def abrir(self):
        self.entrar()
        self.clicar(self.aba("categorias"))

    def linhas(self):
        return [c for c in self.controles(ft.Container) if c.data in ("linha_categoria", "linha_categoria_empilhada")]

    def test_padrao_aparece_com_cadeado_e_sem_botoes(self):
        self.abrir()
        linhas = self.linhas()
        self.assertEqual(len(linhas), 17)  # AV02: "Compras à vista" sempre presente
        padrao = [l for l in linhas if CARTAO in self.textos([l]) or AVISTA in self.textos([l])]
        self.assertEqual(len(padrao), 2)
        for linha in padrao:
            self.assertEqual([b for b in percorrer(linha) if isinstance(b, ft.IconButton)], [])
            cadeado = next(c for c in percorrer(linha) if isinstance(c, ft.Icon) and c.icon == ft.Icons.LOCK_OUTLINE)
            self.assertIn("categoria padrão das supercontas", cadeado.semantics_label)
        for linha in linhas:
            if all(linha is not p for p in padrao):
                self.assertEqual(len([b for b in percorrer(linha) if isinstance(b, ft.IconButton)]), 3)

    def test_criar_com_nome_reservado_mostra_a_mensagem(self):
        self.abrir()
        self.clicar(self.com_data("nova_categoria")[0])
        dialogo = self.dialogos[-1]
        campos = [c for c in percorrer(dialogo.content) if isinstance(c, ft.TextField)]
        campos[0].value = " cartão de crédito"
        salvar = next(b for b in dialogo.actions if getattr(b, "content", None) == "Salvar")
        salvar.on_click(None)
        erro = next(c for c in percorrer(dialogo.content) if isinstance(c, ft.Text) and c.value
                    and "nome de uma categoria padrão" in c.value)
        self.assertIn("Escolha outro nome", erro.value)
        self.assertEqual(len(db.listar_categorias(self.uid)), 17)  # AV02: 16 + "Compras à vista"; nada criado

    def test_limite_conta_so_as_personalizaveis(self):
        for indice in range(14):  # 15 do catálogo + 14 = 29 personalizáveis (30 com a "Cartão de crédito")
            db.criar_categoria(self.uid, f"Extra {indice}")
        self.abrir()
        self.clicar(self.com_data("nova_categoria")[0])
        dialogo = self.dialogos[-1]
        self.assertEqual(dialogo.title.value, "Nova categoria")  # antes da E2: "Limite atingido"
        # Ressalva 1 resolvida: a 30ª personalizável ainda tem cor livre na paleta e é gravada pela tela.
        paleta = [c for c in percorrer(dialogo.content) if isinstance(c, ft.Container) and c.width == 28]
        # AV02: 32 cores - 29 personalizáveis - "Cartão de crédito" - "Compras à vista" = 1 livre para a 30ª.
        self.assertEqual(len(paleta), 1)
        [c for c in percorrer(dialogo.content) if isinstance(c, ft.TextField)][0].value = "Trigésima"
        next(b for b in dialogo.actions if getattr(b, "content", None) == "Salvar").on_click(None)
        self.assertEqual(db.contar_categorias_personalizaveis(self.uid), 30)
        self.clicar(self.com_data("nova_categoria")[0])
        self.assertEqual(self.dialogos[-1].title.value, "Limite atingido")


class TestSeletoresEFormularios(TesteF1Interface):
    def opcoes(self, campo):
        return [o.text for o in campo.options]

    def test_nova_conta_comum_nao_oferece_as_padrao(self):
        pagina = self.abrir()
        self.clicar(pagina, next(c for c in self.todos(pagina) if getattr(c, "data", None) == "nova_conta"))
        opcoes = self.opcoes(self.campo(pagina, "Categoria"))
        self.assertEqual(opcoes[0], "Sem categoria")
        self.assertEqual(opcoes[-1], "+ Nova categoria")
        self.assertFalse(any(CARTAO in o or AVISTA in o for o in opcoes))
        self.assertEqual(len(opcoes), 2 + 15)

    def test_superconta_sem_seletor_e_salva_com_a_cartao(self):
        pagina = self.abrir()
        self.clicar(pagina, next(c for c in self.todos(pagina) if getattr(c, "data", None) == "nova_conta"))
        self.clicar(pagina, self.por_data(pagina, "modo_superconta"))
        self.clicar(pagina, self.por_data(pagina, "modalidade_credito"))  # F1 À Vista, E5: na Nova superconta, À vista vem escolhida
        # AV03 (27/11/2026): a Categoria aparece, mas como campo fixo (somente leitura, com cadeado) -- nunca
        # como seletor.
        self.assertNotIn("Categoria", {c.label for c in self.todos(pagina) if isinstance(c, ft.Dropdown)})
        fixa = self.campo(pagina, "Categoria")
        self.assertIsInstance(fixa, ft.TextField)
        self.assertTrue(fixa.read_only)
        self.assertEqual(fixa.value, CARTAO)
        self.assertIsNone(self.por_data(pagina, "categoria_superconta"))
        self.campo(pagina, "Nome da superconta").value = "Cartão Inter"
        self.campo(pagina, "Valor total da fatura").value = "500,00"
        self.escolher_data(pagina, (2026, 10, 10))
        self.clicar(pagina, self.por_data(pagina, "salvar_superconta"))
        sc = self.consultar("SELECT categoria_id FROM f1_supercontas WHERE nome = 'Cartão Inter'")
        self.assertEqual(sc, [(self.cat[CARTAO],)])

    def test_editar_superconta_sem_seletor(self):
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_editar_superconta"))
        self.assertFalse(any(isinstance(c, ft.Dropdown) and c.label == "Categoria" for c in self.todos(pagina)))
        nome = self.campo(pagina, "Nome da superconta")
        self.digitar(pagina, nome, "Nubank")
        self.clicar(pagina, self.por_data(pagina, "f1_salvar_superconta"))
        self.assertEqual(supercontas.obter_superconta(self.sc)["categoria_id"], self.cat[CARTAO])
        self.assertIn("Nome e descrição valem para todas as faturas.",
                      " ".join(self.textos(pagina, self.dialogo(pagina))))

    def test_adicionar_compra_nao_oferece_as_padrao(self):
        pagina = self.abrir()
        self.abrir_detalhes(pagina)
        self.clicar(pagina, self.por_data(pagina, "f1_adicionar_compra"))
        opcoes = self.opcoes(self.campo(pagina, "Categoria"))
        self.assertFalse(any(CARTAO in o for o in opcoes))
        self.assertIn("🏠 Moradia", opcoes)


class TestEdicaoPreservaAAssociacao(BaseEditar):
    def test_editar_conta_com_a_cartao_mantem_a_opcao_so_para_ela(self):
        db.inicializar_categorias_padrao(self.usuario_id)
        cat = {c["nome"]: c["id"] for c in db.listar_categorias(self.usuario_id)}
        anuidade = db.criar_conta_unica(self.usuario_id, "Anuidade", 50.0, "2026-09-05", categoria_id=cat[CARTAO])
        db.criar_conta_unica(self.usuario_id, "Luz", 120.0, "2026-09-25", categoria_id=cat["Moradia"])
        for nome, tem_cartao in (("Anuidade", True), ("Luz", False)):
            with self.subTest(conta=nome):
                self.abrir_editar(nome)
                campo = self.campo("Categoria")
                opcoes = [o.text for o in campo.options]
                self.assertEqual(any(CARTAO in o for o in opcoes), tem_cartao)
                self.assertFalse(any(AVISTA in o for o in opcoes))
                if tem_cartao:
                    self.assertEqual(campo.value, str(cat[CARTAO]))
        # Salvar sem mexer na categoria mantém a associação.
        self.abrir_editar("Anuidade")
        self.digitar(self.campo("Nome da conta"), "Anuidade do cartão")
        self.clicar(self.botao_salvar())
        self.assertEqual(self.consultar("SELECT nome, categoria_id FROM contas WHERE id = ?", (anuidade,)),
                         [("Anuidade do cartão", cat[CARTAO])])


class TestIconesDasDescendentes(TesteColunas):
    def test_compra_sem_categoria_propria_mostra_o_icone_da_cartao(self):
        pagina = self.abrir_em(1000)
        feira = criar_lancamento_prototipo(self.sc, "Feira", 50.0, "unica", "2026-09")
        self.reabrir(pagina)
        self.assertEqual(self.textos(pagina, self.por_data(pagina, f"f1_compra_{feira}")),
                         ["\U0001F4B3", "Feira", CARTAO, "R$", "50,00"])
        self.assertEqual(self.chip(pagina, f"f1_compra_{feira}").tooltip, "Categoria herdada da superconta")
        self.assertEqual(self.textos(pagina, self.por_data(pagina, f"f1_compra_{self.mercado}"))[:3],
                         ["🏠", "Mercado", "Moradia"])  # própria: não muda


if __name__ == "__main__":
    unittest.main()
