"""
database.py — Camada de banco de dados do Sino (v2)
"""

import unicodedata
import sqlite3
import hashlib
import os
import re
import secrets
import time
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from calendar import monthrange

import espacos
from limites import (  # noqa: F401 -- reexportados para a interface (database.*)
    LIMITE_DESCRICAO,
    LIMITE_NOME_CATEGORIA,
    LIMITE_NOME_CONTA,
    LIMITE_NOME_USUARIO,
    LimiteDeCaracteresError,
    contar_caracteres,
    normalizar_descricao,
    validar_limite,
)

NOME_DO_BANCO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sino.db")
PASTA_BACKUPS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backups")


def conectar():
    conexao = sqlite3.connect(NOME_DO_BANCO)
    conexao.execute("PRAGMA foreign_keys = ON;")
    return conexao


# ------------------------------------------------------------------
#  Pagamentos parciais (Sino 6.10, schema v10).
#
#  Cada pagamento é uma linha de `pp_pagamentos` (centavos inteiros), ligada a
#  UMA ocorrência de `contas`. `contas.status` continua 'pendente' enquanto
#  houver saldo e passa a 'pago' só quando os pagamentos somam o valor. Uma
#  conta paga sem nenhuma linha aqui é o registro de sempre (legado ou paga de
#  uma vez): o total pago dela é o próprio valor, sem linhas inventadas.
#  A tabela e o índice são criados pela migração v10 (ver migrar_schema_v10).
# ------------------------------------------------------------------
MENSAGEM_PAGAMENTOS_REGISTRADOS = {
    "desmarcar": "Esta conta foi quitada com pagamentos registrados. Para desfazer, use "
                 "\"Desmarcar como paga\" e escolha quais pagamentos desfazer.",
    "data": "Esta conta ainda não está quitada: não há data de pagamento a alterar. Os pagamentos "
            "parciais têm a data própria, editável em \"Pagamentos registrados\".",
}


class PagamentosRegistradosError(ValueError):
    """Operação recusada (nada é gravado) porque atinge uma ocorrência com
    pagamentos registrados e a regra para esse caso aguarda decisão da autora."""

    def __init__(self, operacao):
        self.operacao = operacao
        super().__init__(MENSAGEM_PAGAMENTOS_REGISTRADOS[operacao])


def _sql_total_pago_centavos(cursor, coluna_id="contas.id"):
    """Subconsulta com a soma dos pagamentos ATIVOS (não estornados) da conta (0 sem a tabela)."""
    if not _tabela_existe(cursor, TABELA_PAGAMENTOS):
        return "0"
    return (f"(SELECT COALESCE(SUM(p.valor_centavos), 0) FROM {TABELA_PAGAMENTOS} p "
            f"WHERE p.conta_id = {coluna_id} AND p.estornado_em IS NULL)")


# ------------------------------------------------------------------
#  Sino 6.12 (Etapa 3): valor CONHECIDO × valor PENDENTE.
#
#  Uma ocorrência de recorrência variável pode ter o valor ainda não informado
#  ("Valor pendente", R8/R9): ela fica registrada na tabela complementar
#  `ocorrencias_valor_pendente` (criada pela migração v11) e o seu `contas.valor`
#  é só um marcador interno -- NUNCA é exibido nem somado como valor. Valor
#  pendente não é R$ 0,00: uma conta com valor conhecido de 0,00 continua
#  sendo um valor conhecido. Todo total passa por estas funções; sem a tabela
#  (ou sem linhas nela) o resultado é idêntico ao da Sino 6.11.
# ------------------------------------------------------------------
TABELA_VALOR_PENDENTE = "ocorrencias_valor_pendente"


def _sql_valor_conhecido(cursor, coluna_id="contas.id"):
    """Condição SQL verdadeira para as contas com valor CONHECIDO ("1" sem a tabela)."""
    if not _tabela_existe(cursor, TABELA_VALOR_PENDENTE):
        return "1"
    return f"{coluna_id} NOT IN (SELECT conta_id FROM {TABELA_VALOR_PENDENTE})"


def _sql_soma_conhecida(cursor, coluna_valor="valor", coluna_id="contas.id"):
    """Expressão SQL que soma só os valores conhecidos (pendentes contam 0 na soma, não como valor)."""
    return f"SUM(CASE WHEN {_sql_valor_conhecido(cursor, coluna_id)} THEN {coluna_valor} ELSE 0 END)"


def valor_conhecido(conta):
    """Valor de uma conta (dicionário das listas) ou `None` quando o valor está pendente.
    0.0 conhecido continua 0.0 -- nunca é confundido com pendente."""
    return None if conta.get("valor_pendente") else conta["valor"]


def soma_dos_valores_conhecidos(contas):
    """Soma só dos valores conhecidos de uma lista de contas (os pendentes ficam de fora)."""
    return sum(v for v in (valor_conhecido(c) for c in contas) if v is not None)


def quantidade_com_valor_pendente(contas):
    """Quantas contas da lista estão com o valor pendente (indicação separada dos totais)."""
    return sum(1 for c in contas if valor_conhecido(c) is None)


def _contas_com_pagamentos(cursor, condicao, parametros, so_ativos=False):
    """Ids das contas (filtradas por `condicao` sobre `contas`) que têm pagamentos
    registrados -- inclusive estornados, salvo `so_ativos=True` (só pagamentos ativos)."""
    if not _tabela_existe(cursor, TABELA_PAGAMENTOS):
        return []
    if so_ativos:
        filtro = (f"EXISTS (SELECT 1 FROM {TABELA_PAGAMENTOS} p WHERE p.conta_id = contas.id "
                  "AND p.estornado_em IS NULL)")
    else:
        filtro = f"id IN ({_sql_contas_com_pagamentos(cursor)})"
    cursor.execute(f"SELECT id FROM contas WHERE ({condicao}) AND {filtro}", parametros)
    return [linha[0] for linha in cursor.fetchall()]


class ValorMenorQuePagoError(ValueError):
    """Novo valor de conta menor que a soma dos pagamentos ativos dela (nada é gravado)."""

    def __init__(self, pago_centavos, serie=False):
        self.pago_centavos = pago_centavos
        self.serie = serie
        pago = f"R$ {pago_centavos / 100:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        self.titulo = "O valor informado é menor que o total já pago."
        if serie:
            texto = (f"Uma das ocorrências que seriam alteradas possui {pago} em pagamentos registrados. "
                     f"Informe um valor igual ou superior a {pago} para continuar.")
        else:
            texto = (f"Esta conta possui {pago} em pagamentos registrados. "
                     f"Informe um valor igual ou superior a {pago} para continuar.")
        super().__init__(texto)


def _maior_pago_centavos(cursor, condicao, parametros):
    """Maior soma de pagamentos ATIVOS entre as contas filtradas (0 sem pagamentos)."""
    if not _tabela_existe(cursor, TABELA_PAGAMENTOS):
        return 0
    cursor.execute(f"SELECT COALESCE(MAX({_sql_total_pago_centavos(cursor)}), 0) FROM contas WHERE {condicao}",
                   parametros)
    return cursor.fetchone()[0]


def _exigir_valor_cobre_pagamentos(cursor, valor, condicao, parametros, serie=False):
    pago = _maior_pago_centavos(cursor, condicao, parametros)
    if centavos_de(valor) < pago:
        raise ValorMenorQuePagoError(pago, serie)


def _sincronizar_quitacao(cursor, condicao, parametros):
    """Status das contas filtradas que têm pagamentos ATIVOS, pelos próprios
    pagamentos: soma >= valor -> 'pago', com a data do pagamento que completou o
    valor (o último ativo na ordem de REGISTRO, não a maior data); soma < valor
    -> 'pendente', sem data. Contas sem pagamentos ativos (pagas antes da
    Sino 6.10, sem registros) não são tocadas.
    "soma > valor" só existe numa fatura de superconta depois da exclusão integral de
    uma compra parcelada (10/12/2026, "valor pago excedente"); nas demais contas a soma
    nunca passa do valor, e o resultado é o mesmo da comparação por igualdade."""
    if not _tabela_existe(cursor, TABELA_PAGAMENTOS):
        return
    ativos = f"FROM {TABELA_PAGAMENTOS} p WHERE p.conta_id = contas.id AND p.estornado_em IS NULL"
    cursor.execute(
        f"""
        UPDATE contas SET
            status = CASE WHEN (SELECT SUM(p.valor_centavos) {ativos}) >= CAST(ROUND(valor * 100) AS INTEGER)
                          THEN 'pago' ELSE 'pendente' END,
            data_pagamento = CASE WHEN (SELECT SUM(p.valor_centavos) {ativos}) >= CAST(ROUND(valor * 100) AS INTEGER)
                                  THEN (SELECT p.data_pagamento {ativos} ORDER BY p.id DESC LIMIT 1) END
        WHERE ({condicao}) AND EXISTS (SELECT 1 {ativos})
        """,
        parametros,
    )


def ocorrencias_protegidas_no_valor(conta_id):
    """Etapa 4.1 (opção D): ocorrências SEGUINTES à selecionada (posição lógica)
    com histórico de pagamentos -- mantêm o valor em "Este mês em diante".
    Lista de vencimentos, em ordem. Só leitura."""
    conexao = conectar()
    try:
        cursor = conexao.cursor()
        linha = cursor.execute("SELECT serie_id, posicao FROM contas WHERE id = ?", (conta_id,)).fetchone()
        if linha is None or linha[0] is None or not _tabela_existe(cursor, TABELA_PAGAMENTOS):
            return []
        cursor.execute(
            f"SELECT data_vencimento FROM contas WHERE serie_id = ? AND posicao > ? "
            f"AND id IN ({_sql_contas_com_pagamentos(cursor)}) ORDER BY posicao",
            linha,
        )
        return [d for (d,) in cursor.fetchall()]
    finally:
        conexao.close()


class DadosDesatualizadosError(ValueError):
    def __init__(self):
        super().__init__("Os valores desta conta mudaram desde que a tela foi aberta. "
                         "Nada foi alterado; confira os valores e tente de novo.")


def _conferir_quitada(cursor, conta_id, esperado):
    """Etapa 4: a escolha da diferença só vale para a conta quitada que a tela
    mostrava -- `esperado` = (valor, total pago) em centavos. Senão, nada muda."""
    linha = cursor.execute(
        f"SELECT status, valor, {_sql_total_pago_centavos(cursor, 'c.id')} FROM contas c WHERE c.id = ?",
        (conta_id,),
    ).fetchone()
    if linha is None or linha[0] != "pago" or (centavos_de(linha[1]), linha[2]) != tuple(esperado):
        raise DadosDesatualizadosError()


def _registrar_diferenca(cursor, conta_id):
    """Opção "Registrar a diferença como paga": um pagamento novo ('saldo', data
    de hoje) com a diferença entre o novo valor e o total pago; os anteriores
    ficam como estão."""
    valor, pago = cursor.execute(
        f"SELECT c.valor, {_sql_total_pago_centavos(cursor, 'c.id')} FROM contas c WHERE c.id = ?", (conta_id,),
    ).fetchone()
    diferenca = centavos_de(valor) - pago
    if diferenca > 0:
        cursor.execute(
            f"INSERT INTO {TABELA_PAGAMENTOS} (conta_id, valor_centavos, data_pagamento, tipo, registrado_em) "
            "VALUES (?, ?, ?, 'saldo', ?)",
            (conta_id, diferenca, date.today().isoformat(), datetime.now().isoformat(timespec="seconds")),
        )


def _apagar_pagamentos(cursor, condicao, parametros):
    """Apaga os pagamentos (ativos e estornados) das contas que serão excluídas,
    na mesma transação da exclusão: nada fica órfão."""
    if _tabela_existe(cursor, TABELA_PAGAMENTOS):
        if _tabela_existe(cursor, TABELA_F1_PAGAMENTOS_DESCRICAO):  # F1 (v12): descrição do pagamento
            cursor.execute(f"DELETE FROM {TABELA_F1_PAGAMENTOS_DESCRICAO} WHERE pagamento_id IN "
                           f"(SELECT id FROM {TABELA_PAGAMENTOS} WHERE conta_id IN "
                           f"(SELECT id FROM contas WHERE {condicao}))", parametros)
        cursor.execute(f"DELETE FROM {TABELA_PAGAMENTOS} WHERE conta_id IN (SELECT id FROM contas WHERE {condicao})",
                       parametros)


def _apagar_complementos_de_contas(cursor, condicao, parametros):
    """Sino 6.12 (v11): apaga as marcas de valor pendente das contas filtradas por
    `condicao` (sobre `contas`), antes de apagar as próprias contas, na mesma
    transação. Sem a tabela (banco anterior à v11), nada a fazer."""
    if _tabela_existe(cursor, TABELA_VALOR_PENDENTE):
        cursor.execute(
            f"DELETE FROM {TABELA_VALOR_PENDENTE} WHERE conta_id IN (SELECT id FROM contas WHERE {condicao})",
            parametros,
        )
    # F1 (v12): vínculos de fatura e de compra única das contas excluídas.
    for tabela in (TABELA_F1_FATURAS, TABELA_F1_LANCAMENTOS):
        if _tabela_existe(cursor, tabela):
            cursor.execute(f"DELETE FROM {tabela} WHERE conta_id IN (SELECT id FROM contas WHERE {condicao})",
                           parametros)


def _apagar_complementos_de_series(cursor, condicao, parametros):
    """Sino 6.12 (v11): apaga parcelamento e marca de série variável das séries
    filtradas por `condicao` (sobre `series_recorrencia`), antes de apagar as
    séries, na mesma transação."""
    for tabela in (TABELA_PARCELAMENTOS, TABELA_SERIES_VARIAVEIS, TABELA_F1_LANCAMENTOS_SERIES):
        if _tabela_existe(cursor, tabela):
            cursor.execute(
                f"DELETE FROM {tabela} WHERE serie_id IN (SELECT id FROM series_recorrencia WHERE {condicao})",
                parametros,
            )


def ocorrencias_futuras_com_pagamentos(conta_id):
    """Etapa 4: ocorrências POSTERIORES à selecionada (posição lógica) que têm
    pagamentos registrados e serão preservadas numa mudança de frequência:
    [{id, data_vencimento, status, pago (centavos ativos)}]. Só leitura."""
    conexao = conectar()
    try:
        cursor = conexao.cursor()
        linha = cursor.execute("SELECT serie_id, posicao FROM contas WHERE id = ?", (conta_id,)).fetchone()
        if linha is None or linha[0] is None or not _tabela_existe(cursor, TABELA_PAGAMENTOS):
            return []
        cursor.execute(
            f"""
            SELECT id, data_vencimento, status, {_sql_total_pago_centavos(cursor)} FROM contas
            WHERE serie_id = ? AND posicao > ?
              AND id IN ({_sql_contas_com_pagamentos(cursor)})
            ORDER BY posicao
            """,
            linha,
        )
        return [{"id": i, "data_vencimento": d, "status": st, "pago": pago} for i, d, st, pago in cursor.fetchall()]
    finally:
        conexao.close()


def _sql_contas_com_pagamentos(cursor):
    """Subconsulta com os ids das contas que TÊM registros de pagamento (ativos ou
    estornados) -- a base de todas as proteções de recorrência. Um registro
    excluído definitivamente deixa de contar (simplificação, etapa 1)."""
    if not _tabela_existe(cursor, TABELA_PAGAMENTOS):
        return "SELECT NULL WHERE 0"
    return f"SELECT conta_id FROM {TABELA_PAGAMENTOS}"


def _exigir_sem_pagamentos(cursor, operacao, condicao, parametros, so_ativos=False):
    if _contas_com_pagamentos(cursor, condicao, parametros, so_ativos):
        raise PagamentosRegistradosError(operacao)


def centavos_de(valor):
    """Valor monetário (float de `contas.valor`, Decimal ou texto) em centavos inteiros."""
    from decimal import ROUND_HALF_UP, Decimal
    return int((Decimal(str(valor)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def criar_tabelas():
    """
    Cria o schema atual (v11: ERS v6.0, 9.2, a posição lógica das ocorrências
    da Etapa 2b, o registro de autorizações usadas da Etapa 8, o registro
    dos aceites por versão da ERS v7.0, M12, os pagamentos parciais da
    Sino 6.10 e, desde a Sino 6.12, parcelamentos, séries de valor variável e
    valores pendentes) em um banco novo. Em um banco que já existe,
    `CREATE TABLE IF NOT EXISTS` não acrescenta colunas; por isso os índices
    de e-mail e de posição e o `user_version` só são gravados quando
    `usuarios` nasce nesta chamada. Um banco v5/v6 existente permanece
    intocado até `migrar_schema_v6()`/`migrar_schema_v7()`/`migrar_schema_v8()`/
    `migrar_schema_v9()`/`migrar_schema_v10()` (com backup).

    Tudo roda em uma única transação (em modo legado, o sqlite3 do Python
    faria autocommit de cada DDL): um banco novo nunca fica com as tabelas
    criadas e sem o índice/`user_version`. `BEGIN` diferido: sobre um banco
    existente, os `IF NOT EXISTS` só leem o schema e nada é gravado.
    """
    conexao = conectar()
    conexao.isolation_level = None  # DDL em uma única transação explícita
    try:
        cursor = conexao.cursor()
        cursor.execute("BEGIN;")
        banco_novo = not _tabela_existe(cursor, "usuarios")
        _criar_tabelas_v6(cursor, banco_novo)
        cursor.execute("COMMIT;")
    except BaseException:
        _reverter_transacao(conexao)
        raise
    finally:
        conexao.close()


def _reverter_transacao(conexao):
    """ROLLBACK que nunca mascara a exceção original; close() descarta o resto."""
    if conexao.in_transaction:
        try:
            conexao.execute("ROLLBACK;")
        except sqlite3.Error:
            pass


@contextmanager
def transacao():
    """
    Sino 6.12 (Etapa 2, D14): UMA transação explícita para operações compostas.
    Entrega um cursor de `conectar()` (chaves estrangeiras ligadas) com BEGIN já
    executado; COMMIT ao sair normalmente; qualquer exceção -- inclusive
    BaseException, como KeyboardInterrupt -- desfaz TUDO o que foi gravado dentro
    do bloco (ROLLBACK) e é repassada sem ser mascarada. A conexão é sempre fechada.
    As funções `_..._no_cursor` gravam só no cursor recebido (nunca confirmam nem
    desfazem), para que várias delas componham uma única gravação atômica.
    """
    conexao = conectar()
    conexao.isolation_level = None  # controle explícito de transação (BEGIN/COMMIT/ROLLBACK)
    try:
        cursor = conexao.cursor()
        cursor.execute("BEGIN;")
        yield cursor
        cursor.execute("COMMIT;")
    except BaseException:
        _reverter_transacao(conexao)
        raise
    finally:
        conexao.close()


def _criar_tabelas_v6(cursor, banco_novo):
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            senha_hash TEXT NOT NULL,
            termos_aceitos_em TEXT NOT NULL,
            email_verificado INTEGER NOT NULL DEFAULT 0 CHECK (email_verificado IN (0, 1)),
            tema TEXT NOT NULL DEFAULT 'claro' CHECK (tema IN ('claro', 'escuro'))
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS categorias (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id INTEGER NOT NULL,
            nome TEXT NOT NULL,
            icone TEXT,
            cor TEXT,
            FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS series_recorrencia (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id INTEGER NOT NULL,
            nome TEXT NOT NULL,
            valor REAL NOT NULL,
            categoria_id INTEGER,
            frequencia TEXT NOT NULL,
            dia_ancora INTEGER NOT NULL,
            mes_ancora INTEGER,
            data_inicio TEXT NOT NULL,
            data_termino TEXT,
            ativa INTEGER NOT NULL DEFAULT 1,
            horizonte_gerado_ate TEXT NOT NULL,
            descricao TEXT,
            posicao_ancora INTEGER,

            FOREIGN KEY (usuario_id) REFERENCES usuarios(id),
            FOREIGN KEY (categoria_id) REFERENCES categorias(id),

            CHECK (frequencia IN ('mensal', 'anual')),
            CHECK (ativa IN (0, 1))
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS contas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id INTEGER NOT NULL,
            categoria_id INTEGER,
            serie_id INTEGER,
            nome TEXT NOT NULL,
            valor REAL NOT NULL,
            data_vencimento TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pendente',
            data_pagamento TEXT,
            editado_individualmente INTEGER NOT NULL DEFAULT 0,
            descricao TEXT,
            posicao INTEGER,
            data_prevista TEXT,

            FOREIGN KEY (usuario_id) REFERENCES usuarios(id),
            FOREIGN KEY (categoria_id) REFERENCES categorias(id),
            FOREIGN KEY (serie_id) REFERENCES series_recorrencia(id),

            CHECK (status IN ('pago', 'pendente')),
            CHECK (editado_individualmente IN (0, 1))
        )
    """)

    cursor.execute("CREATE INDEX IF NOT EXISTS idx_contas_usuario ON contas(usuario_id);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_contas_categoria ON contas(categoria_id);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_contas_vencimento ON contas(data_vencimento);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_contas_serie ON contas(serie_id);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_series_usuario ON series_recorrencia(usuario_id);")

    if banco_novo:
        cursor.execute(f"CREATE UNIQUE INDEX {INDICE_EMAIL_CI} ON usuarios(lower(email));")
        cursor.execute(f"CREATE UNIQUE INDEX {INDICE_POSICAO} ON contas(serie_id, posicao);")
        _criar_tabela_autorizacoes(cursor)
        _criar_tabela_aceites(cursor)
        _criar_tabela_pagamentos(cursor)
        _criar_tabelas_v11(cursor)
        _criar_tabelas_v12(cursor)
        _aplicar_v13(cursor)  # banco novo: o mesmo DDL que a migração v12 -> v13 grava
        _aplicar_v14(cursor)  # Sino 6.16: o mesmo DDL que a migração v13 -> v14 grava
        cursor.execute(f"PRAGMA user_version = {VERSAO_SCHEMA_ATUAL};")


def criar_backup(caminho_banco=None, rotulo="v5"):
    """
    Copia o banco para database/backups/ com timestamp no nome, antes de
    qualquer migração de schema. Usa a API de backup do SQLite (cópia
    consistente página a página, mesmo com outra conexão aberta) e nunca
    sobrescreve um backup anterior do mesmo segundo. Retorna o caminho do
    backup criado, ou None se o arquivo do banco ainda não existir.

    `rotulo` entra no nome do arquivo (`sino_pre_migracao_<rotulo>_...`);
    o padrão "v5" mantém o nome usado por `migrar_schema_v5()`.
    """
    caminho_banco = caminho_banco or NOME_DO_BANCO
    if not os.path.exists(caminho_banco):
        return None
    os.makedirs(PASTA_BACKUPS, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base = os.path.join(PASTA_BACKUPS, f"sino_pre_migracao_{rotulo}_{timestamp}")
    caminho_backup = f"{base}.db"
    sufixo = 1
    while os.path.exists(caminho_backup):
        caminho_backup = f"{base}_{sufixo}.db"
        sufixo += 1

    try:
        origem = sqlite3.connect(caminho_banco)
        try:
            destino = sqlite3.connect(caminho_backup)
            try:
                origem.backup(destino)
            finally:
                destino.close()
        finally:
            origem.close()
    except BaseException:
        if os.path.exists(caminho_backup):
            os.remove(caminho_backup)  # nunca deixar um backup incompleto no disco
        raise
    return caminho_backup


def _tabela_existe(cursor, nome_tabela):
    cursor.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?",
        (nome_tabela,),
    )
    return cursor.fetchone() is not None


def _coluna_existe(cursor, nome_tabela, nome_coluna):
    cursor.execute(f"PRAGMA table_info({nome_tabela})")
    return any(linha[1] == nome_coluna for linha in cursor.fetchall())


def migrar_schema_v5(caminho_banco=None):
    """
    Migração de schema do modelo v4.1 para a ERS v5.0 (seções 9.2 e 9.5).

    Idempotente: se `series_recorrencia` já existir, não faz nada e retorna
    {"executado": False, "motivo": "já migrado"}.

    Passos:
      1. Backup do banco atual (criar_backup) antes de qualquer alteração.
      2. Adiciona `categorias.cor` (aditivo).
      3. Cria `series_recorrencia`, uma linha por `serie_id` distinto hoje
         existente em `contas`, usando a ocorrência-âncora (id == serie_id)
         como fonte do nome/valor/categoria-modelo e da âncora (dia,
         data_inicio); frequência fixada em 'mensal' (única existente hoje);
         `data_termino` copiado de `repetir_ate`; `horizonte_gerado_ate` =
         maior data_vencimento já gerada para aquela série.
      4. Recria `contas` (via tabela auxiliar `contas_novo`, porque SQLite
         não permite alterar o alvo de uma FOREIGN KEY nem remover colunas
         acopladas a CHECK via ALTER TABLE): sem `conta_fixa`/`repetir_ate`,
         com `data_pagamento` e `editado_individualmente` (ambos nascem
         nulos/0 — RNF08, ERS 9.5.3), `serie_id` apontando para
         `series_recorrencia`. Todo id, nome, valor, data_vencimento e
         status são copiados literalmente — nenhum dado de negócio muda.

    Roda inteira dentro de uma transação: qualquer falha reverte (ROLLBACK)
    e nada fica em estado parcial. O backup do passo 1 permanece no disco
    independente de sucesso ou falha.
    """
    caminho_banco = caminho_banco or NOME_DO_BANCO

    conexao = sqlite3.connect(caminho_banco)
    conexao.isolation_level = None  # controle explícito de transação (BEGIN/COMMIT/ROLLBACK)
    conexao.execute("PRAGMA foreign_keys = OFF;")
    cursor = conexao.cursor()

    if _tabela_existe(cursor, "series_recorrencia"):
        conexao.close()
        return {"executado": False, "motivo": "já migrado", "backup": None}

    caminho_backup = criar_backup(caminho_banco)
    mapa_serie_antiga_para_nova = {}
    linhas_antigas = []
    try:
        cursor.execute("BEGIN;")

        if not _coluna_existe(cursor, "categorias", "cor"):
            cursor.execute("ALTER TABLE categorias ADD COLUMN cor TEXT;")

        cursor.execute("""
            CREATE TABLE series_recorrencia (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usuario_id INTEGER NOT NULL,
                nome TEXT NOT NULL,
                valor REAL NOT NULL,
                categoria_id INTEGER,
                frequencia TEXT NOT NULL,
                dia_ancora INTEGER NOT NULL,
                mes_ancora INTEGER,
                data_inicio TEXT NOT NULL,
                data_termino TEXT,
                ativa INTEGER NOT NULL DEFAULT 1,
                horizonte_gerado_ate TEXT NOT NULL,

                FOREIGN KEY (usuario_id) REFERENCES usuarios(id),
                FOREIGN KEY (categoria_id) REFERENCES categorias(id),

                CHECK (frequencia IN ('mensal', 'anual')),
                CHECK (ativa IN (0, 1))
            );
        """)

        cursor.execute("SELECT DISTINCT serie_id FROM contas WHERE serie_id IS NOT NULL;")
        series_antigas = [linha[0] for linha in cursor.fetchall()]

        for serie_id_antigo in series_antigas:
            cursor.execute(
                """
                SELECT usuario_id, categoria_id, nome, valor, data_vencimento, repetir_ate
                FROM contas WHERE id = ?
                """,
                (serie_id_antigo,),
            )
            ancora = cursor.fetchone()
            if ancora is None:
                raise RuntimeError(
                    f"serie_id={serie_id_antigo} não corresponde a nenhuma ocorrência-âncora "
                    "(id == serie_id) — dado pré-existente inconsistente, migração abortada."
                )
            usuario_id, categoria_id, nome, valor, data_vencimento, repetir_ate = ancora
            ano, mes, dia = map(int, data_vencimento.split("-"))

            cursor.execute(
                "SELECT MAX(data_vencimento) FROM contas WHERE serie_id = ?",
                (serie_id_antigo,),
            )
            horizonte_gerado_ate = cursor.fetchone()[0]

            cursor.execute(
                """
                INSERT INTO series_recorrencia
                    (usuario_id, nome, valor, categoria_id, frequencia,
                     dia_ancora, mes_ancora, data_inicio, data_termino,
                     ativa, horizonte_gerado_ate)
                VALUES (?, ?, ?, ?, 'mensal', ?, NULL, ?, ?, 1, ?)
                """,
                (usuario_id, nome, valor, categoria_id, dia,
                 data_vencimento, repetir_ate, horizonte_gerado_ate),
            )
            mapa_serie_antiga_para_nova[serie_id_antigo] = cursor.lastrowid

        cursor.execute("""
            CREATE TABLE contas_novo (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usuario_id INTEGER NOT NULL,
                categoria_id INTEGER,
                serie_id INTEGER,
                nome TEXT NOT NULL,
                valor REAL NOT NULL,
                data_vencimento TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pendente',
                data_pagamento TEXT,
                editado_individualmente INTEGER NOT NULL DEFAULT 0,

                FOREIGN KEY (usuario_id) REFERENCES usuarios(id),
                FOREIGN KEY (categoria_id) REFERENCES categorias(id),
                FOREIGN KEY (serie_id) REFERENCES series_recorrencia(id),

                CHECK (status IN ('pago', 'pendente')),
                CHECK (editado_individualmente IN (0, 1))
            );
        """)

        cursor.execute("""
            SELECT id, usuario_id, categoria_id, serie_id, nome, valor,
                   data_vencimento, status
            FROM contas;
        """)
        linhas_antigas = cursor.fetchall()

        for (id_, usuario_id, categoria_id, serie_id_antigo, nome, valor,
             data_vencimento, status) in linhas_antigas:
            serie_id_novo = (
                mapa_serie_antiga_para_nova.get(serie_id_antigo)
                if serie_id_antigo is not None else None
            )
            cursor.execute(
                """
                INSERT INTO contas_novo
                    (id, usuario_id, categoria_id, serie_id, nome, valor,
                     data_vencimento, status, data_pagamento, editado_individualmente)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, 0)
                """,
                (id_, usuario_id, categoria_id, serie_id_novo, nome, valor,
                 data_vencimento, status),
            )

        cursor.execute("DROP TABLE contas;")
        cursor.execute("ALTER TABLE contas_novo RENAME TO contas;")

        cursor.execute("CREATE INDEX idx_contas_usuario ON contas(usuario_id);")
        cursor.execute("CREATE INDEX idx_contas_categoria ON contas(categoria_id);")
        cursor.execute("CREATE INDEX idx_contas_vencimento ON contas(data_vencimento);")
        cursor.execute("CREATE INDEX idx_contas_serie ON contas(serie_id);")
        cursor.execute("CREATE INDEX idx_series_usuario ON series_recorrencia(usuario_id);")

        cursor.execute("COMMIT;")
    except Exception:
        cursor.execute("ROLLBACK;")
        raise
    finally:
        conexao.execute("PRAGMA foreign_keys = ON;")
        conexao.close()

    return {
        "executado": True,
        "backup": caminho_backup,
        "series_migradas": len(mapa_serie_antiga_para_nova),
        "contas_migradas": len(linhas_antigas),
    }


def validar_migracao_v5(caminho_banco=None):
    """
    Checagens de integridade pós-migração (contagens, FKs órfãs, presença
    das colunas novas e ausência das antigas). Retorna um dicionário com
    os resultados e uma chave "ok" resumindo se tudo passou; não levanta
    exceção por si só — quem chama decide o que fazer com falhas.
    """
    caminho_banco = caminho_banco or NOME_DO_BANCO
    conexao = sqlite3.connect(caminho_banco)
    conexao.execute("PRAGMA foreign_keys = ON;")
    cursor = conexao.cursor()

    resultado = {}

    cursor.execute("SELECT COUNT(*) FROM contas;")
    resultado["total_contas"] = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM series_recorrencia;")
    resultado["total_series"] = cursor.fetchone()[0]

    cursor.execute("SELECT SUM(valor) FROM contas;")
    resultado["soma_valor_contas"] = cursor.fetchone()[0]

    cursor.execute(
        """
        SELECT COUNT(*) FROM contas
        WHERE serie_id IS NOT NULL
              AND serie_id NOT IN (SELECT id FROM series_recorrencia);
        """
    )
    resultado["series_id_orfaos"] = cursor.fetchone()[0]

    cursor.execute("PRAGMA foreign_key_check(contas);")
    resultado["violacoes_fk_contas"] = cursor.fetchall()

    cursor.execute("PRAGMA foreign_key_check(series_recorrencia);")
    resultado["violacoes_fk_series"] = cursor.fetchall()

    for coluna in ("conta_fixa", "repetir_ate"):
        resultado[f"contas_ainda_tem_{coluna}"] = _coluna_existe(cursor, "contas", coluna)

    for coluna in ("data_pagamento", "editado_individualmente"):
        resultado[f"contas_tem_{coluna}"] = _coluna_existe(cursor, "contas", coluna)

    resultado["categorias_tem_cor"] = _coluna_existe(cursor, "categorias", "cor")

    conexao.close()

    resultado["ok"] = (
        resultado["series_id_orfaos"] == 0
        and not resultado["violacoes_fk_contas"]
        and not resultado["violacoes_fk_series"]
        and not resultado["contas_ainda_tem_conta_fixa"]
        and not resultado["contas_ainda_tem_repetir_ate"]
        and resultado["contas_tem_data_pagamento"]
        and resultado["contas_tem_editado_individualmente"]
        and resultado["categorias_tem_cor"]
    )
    return resultado


# ERS v6.0, 9.2: alterações aditivas de schema. Cada item é detectado
# individualmente, para que a migração complete estados parciais e possa
# ser executada repetidas vezes. Cada coluna leva a definição usada no
# ALTER TABLE e o que `PRAGMA table_info` deve devolver para ela
# (tipo, notnull, default) -- uma coluna homônima com outra definição não
# é aceita como "já migrada".
VERSAO_SCHEMA_V6 = 6
INDICE_EMAIL_CI = "idx_usuarios_email_ci"
COLUNAS_V6 = (
    ("contas", "descricao", "TEXT", ("TEXT", 0, None)),
    ("series_recorrencia", "descricao", "TEXT", ("TEXT", 0, None)),
    ("usuarios", "email_verificado",
     "INTEGER NOT NULL DEFAULT 0 CHECK (email_verificado IN (0, 1))", ("INTEGER", 1, "0")),
    ("usuarios", "tema",
     "TEXT NOT NULL DEFAULT 'claro' CHECK (tema IN ('claro', 'escuro'))", ("TEXT", 1, "'claro'")),
)
TABELAS_V5 = ("usuarios", "categorias", "series_recorrencia", "contas")
# Colunas do schema v5.0. Um banco só é tratado como v5 se cada tabela tiver
# exatamente estas colunas (mais as da v6 já presentes, em estado parcial);
# um schema anterior (ex.: v4.1, com `conta_fixa`/`repetir_ate`) ou
# desconhecido é recusado, nunca "migrado" só por não ser v6.
COLUNAS_V5 = {
    "usuarios": ("id", "nome", "email", "senha_hash", "termos_aceitos_em"),
    "categorias": ("id", "usuario_id", "nome", "icone", "cor"),
    "series_recorrencia": (
        "id", "usuario_id", "nome", "valor", "categoria_id", "frequencia", "dia_ancora",
        "mes_ancora", "data_inicio", "data_termino", "ativa", "horizonte_gerado_ate",
    ),
    "contas": (
        "id", "usuario_id", "categoria_id", "serie_id", "nome", "valor", "data_vencimento",
        "status", "data_pagamento", "editado_individualmente",
    ),
}
# Etapa 2b (v7): posição lógica das ocorrências de uma série, independente
# do vencimento real -- `contas.posicao` (escopo, parcela), `contas.data_prevista`
# (a vaga da grade que a ocorrência ocupa) e `series_recorrencia.posicao_ancora`
# (posição onde a grade atual foi ancorada). Mesmo formato de COLUNAS_V6.
VERSAO_SCHEMA_V7 = 7
INDICE_POSICAO = "idx_contas_serie_posicao"
COLUNAS_V7 = (
    ("contas", "posicao", "INTEGER", ("INTEGER", 0, None)),
    ("contas", "data_prevista", "TEXT", ("TEXT", 0, None)),
    ("series_recorrencia", "posicao_ancora", "INTEGER", ("INTEGER", 0, None)),
)
# Etapa 8 (v8): registro local das autorizações do serviço de códigos já
# usadas (uso único do jti; docs/contrato-servico-codigos.md). Sem dados
# pessoais: o jti é aleatório e não há ligação com o usuário. `jti` é NOT NULL
# explícito (num TEXT PRIMARY KEY o SQLite aceitaria NULL) e canônico: 16
# bytes em base64url, 22 caracteres, o último em A/Q/g/w (bits de sobra zero).
VERSAO_SCHEMA_V8 = 8
TABELA_AUTORIZACOES = "autorizacoes_usadas"
INDICE_AUTORIZACOES_EXPIRA = "idx_autorizacoes_expira"
DDL_AUTORIZACOES = """
CREATE TABLE autorizacoes_usadas (
    jti TEXT NOT NULL PRIMARY KEY
        CHECK (length(jti) = 22
               AND jti NOT GLOB '*[^A-Za-z0-9_-]*'
               AND substr(jti, 22, 1) IN ('A', 'Q', 'g', 'w')),
    finalidade TEXT NOT NULL
        CHECK (finalidade IN ('cadastro', 'alteracao_email', 'recuperacao_senha')),
    expira_em INTEGER NOT NULL
        CHECK (typeof(expira_em) = 'integer' AND expira_em > 0)
)
"""
DDL_INDICE_AUTORIZACOES = f"CREATE INDEX {INDICE_AUTORIZACOES_EXPIRA} ON autorizacoes_usadas(expira_em)"
# (cid, nome, tipo, notnull, default, pk) esperados em PRAGMA table_info.
COLUNAS_AUTORIZACOES = (
    (0, "jti", "TEXT", 1, None, 1),
    (1, "finalidade", "TEXT", 1, None, 0),
    (2, "expira_em", "INTEGER", 1, None, 0),
)
FINALIDADES_AUTORIZACAO = ("cadastro", "alteracao_email", "recuperacao_senha")
# ERS v7.0, M12 (v9): registro, por usuário, de qual versão de cada documento
# (Termos de Uso e Política de Privacidade) foi aceita ("aceite") ou apenas
# lida depois de um ajuste menor ("ciencia"), e quando. A versão é a data do
# texto (AAAA-MM-DD, backend/documentos.py). Usuários que aceitaram antes do
# versionamento não têm linha nenhuma: a migração não lhes atribui uma versão
# que não foi registrada no momento do aceite (`usuarios.termos_aceitos_em`
# continua sendo o registro desse aceite).
VERSAO_SCHEMA_V9 = 9
TABELA_ACEITES = "aceites_documentos"
DOCUMENTOS_VERSIONADOS = ("termos", "politica")
TIPOS_REGISTRO_DOCUMENTO = ("aceite", "ciencia")
DDL_ACEITES = """
CREATE TABLE aceites_documentos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    documento TEXT NOT NULL CHECK (documento IN ('termos', 'politica')),
    versao TEXT NOT NULL
        CHECK (length(versao) = 10
               AND versao GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    tipo TEXT NOT NULL CHECK (tipo IN ('aceite', 'ciencia')),
    registrado_em TEXT NOT NULL CHECK (length(registrado_em) >= 10),
    UNIQUE (usuario_id, documento, versao, tipo)
)
"""
# (cid, nome, tipo, notnull, default, pk) esperados em PRAGMA table_info.
COLUNAS_ACEITES = (
    (0, "id", "INTEGER", 0, None, 1),
    (1, "usuario_id", "INTEGER", 1, None, 0),
    (2, "documento", "TEXT", 1, None, 0),
    (3, "versao", "TEXT", 1, None, 0),
    (4, "tipo", "TEXT", 1, None, 0),
    (5, "registrado_em", "TEXT", 1, None, 0),
)
# Schema v10 (Sino 6.10, pagamentos parciais): `pp_pagamentos`, um registro
# por pagamento de uma ocorrência de `contas` -- valor em centavos inteiros,
# data do pagamento, tipo de origem, quando foi registrado e, se estornado,
# quando (o registro estornado fica no histórico e deixa de contar). Só o
# schema nesta migração: nenhuma conta é convertida (uma conta paga sem
# registros continua sendo a quitação de sempre).
VERSAO_SCHEMA_V10 = 10
VERSAO_SCHEMA_V11 = 11  # Sino 6.12: parcelamentos, séries variáveis e valores pendentes
VERSAO_SCHEMA_V12 = 12  # F1: Supercontas (F1-01; Comprovantes passam à v13 ou posterior)
VERSAO_SCHEMA_V13 = 13  # F1 À Vista (E1, 25/11/2026): modalidades, permanência e categorias padrão
VERSAO_SCHEMA_V14 = 14  # Sino 6.16: fechamento das faturas de crédito (Comprovantes passam à v15)
VERSAO_SCHEMA_ATUAL = VERSAO_SCHEMA_V14
TABELA_PAGAMENTOS = "pp_pagamentos"
TIPOS_PAGAMENTO = ("parcial", "saldo", "integral")
DDL_PAGAMENTOS = """
CREATE TABLE pp_pagamentos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conta_id INTEGER NOT NULL REFERENCES contas(id),
    valor_centavos INTEGER NOT NULL CHECK (valor_centavos > 0),
    data_pagamento TEXT NOT NULL,
    tipo TEXT NOT NULL CHECK (tipo IN ('parcial', 'saldo', 'integral')),
    registrado_em TEXT NOT NULL,
    estornado_em TEXT
)
"""
INDICE_PAGAMENTOS = "idx_pp_pagamentos_conta"
DDL_INDICE_PAGAMENTOS = f"CREATE INDEX {INDICE_PAGAMENTOS} ON pp_pagamentos(conta_id)"
# (cid, nome, tipo, notnull, default, pk) esperados em PRAGMA table_info.
COLUNAS_PAGAMENTOS = (
    (0, "id", "INTEGER", 0, None, 1),
    (1, "conta_id", "INTEGER", 1, None, 0),
    (2, "valor_centavos", "INTEGER", 1, None, 0),
    (3, "data_pagamento", "TEXT", 1, None, 0),
    (4, "tipo", "TEXT", 1, None, 0),
    (5, "registrado_em", "TEXT", 1, None, 0),
    (6, "estornado_em", "TEXT", 0, None, 0),
)
# user_version que esta versão do app sabe tratar: 0 (bancos anteriores ao
# controle de versão, validados estruturalmente como v5), 6, 7, 8, 9 e 10.
VERSOES_SUPORTADAS = (0, VERSAO_SCHEMA_V6, VERSAO_SCHEMA_V7, VERSAO_SCHEMA_V8, VERSAO_SCHEMA_V9,
                      VERSAO_SCHEMA_V10, VERSAO_SCHEMA_V11, VERSAO_SCHEMA_V12, VERSAO_SCHEMA_V13,
                      VERSAO_SCHEMA_V14)


class ColisaoDeEmailError(RuntimeError):
    """
    Há e-mails que só diferem em maiúsculas/minúsculas, o que impede o
    índice UNIQUE por lower(email). `grupos_ids` lista os ids de cada grupo
    em colisão; nenhum e-mail aparece na mensagem nem é modificado.
    """

    def __init__(self, grupos_ids):
        self.grupos_ids = grupos_ids
        descricao = "; ".join(", ".join(str(i) for i in grupo) for grupo in grupos_ids)
        super().__init__(
            "Migração v6 abortada: e-mails que colidem sem diferenciar maiúsculas "
            f"de minúsculas (ids de usuários por grupo: {descricao}). Nenhuma alteração foi feita."
        )


class SchemaV6IncompativelError(RuntimeError):
    """
    Já existe um objeto com o nome de um item da v6 (coluna ou índice), mas
    com definição diferente da esperada. A migração não o aceita como
    migrado nem o substitui: `problemas` descreve cada divergência, e a
    correção fica a cargo de uma intervenção manual.
    """

    def __init__(self, problemas):
        self.problemas = problemas
        super().__init__(
            "Migração v6 abortada: schema incompatível ("
            + "; ".join(problemas)
            + "). Nenhuma alteração foi feita."
        )


class SchemaV7IncompativelError(RuntimeError):
    """
    O banco não está no estado que a migração v7 aceita: item da v7 com
    definição diferente, itens da v7 presentes num banco ainda marcado
    como v6 (estado parcial desconhecido) ou v6 incompleto. Nada é alterado.
    """

    def __init__(self, problemas):
        self.problemas = problemas
        super().__init__(
            "Migração v7 abortada: schema incompatível ("
            + "; ".join(problemas)
            + "). Nenhuma alteração foi feita."
        )


class SchemaV8IncompativelError(RuntimeError):
    """
    O banco não está no estado que a migração v8 aceita: anterior à v7,
    `autorizacoes_usadas` (ou o índice dela) com definição diferente, com
    dados fora do formato, ou ausente/incompatível num banco já declarado
    v8. Nada é alterado e nenhum backup é criado.
    """

    def __init__(self, problemas):
        self.problemas = problemas
        super().__init__(
            "Migração v8 abortada: schema incompatível ("
            + "; ".join(problemas)
            + "). Nenhuma alteração foi feita."
        )


class SchemaV9IncompativelError(RuntimeError):
    """
    O banco não está no estado que a migração v9 aceita: anterior à v8,
    `aceites_documentos` com definição diferente, com dados fora do formato,
    ou ausente/incompatível num banco já declarado v9. Nada é alterado e
    nenhum backup é criado.
    """

    def __init__(self, problemas):
        self.problemas = problemas
        super().__init__(
            "Migração v9 abortada: schema incompatível ("
            + "; ".join(problemas)
            + "). Nenhuma alteração foi feita."
        )


class SchemaV10IncompativelError(RuntimeError):
    """
    O banco não está no estado que a migração v10 aceita: anterior à v9,
    `pp_pagamentos` (ou o índice dela) com definição diferente, com dados
    fora do formato, ou ausente/incompatível num banco já declarado v10.
    Nada é alterado e nenhum backup é criado.
    """

    def __init__(self, problemas):
        self.problemas = problemas
        super().__init__(
            "Migração v10 abortada: schema incompatível ("
            + "; ".join(problemas)
            + "). Nenhuma alteração foi feita."
        )


class SchemaV11IncompativelError(RuntimeError):
    """
    Sino 6.12: o banco não está no estado que a migração v11 aceita: anterior à
    v10, uma das tabelas da v11 já existente (com qualquer definição) num banco
    v10, ou ausente/incompatível/com dados inválidos num banco já declarado v11.
    Nada é alterado e nenhum backup é criado.
    """

    def __init__(self, problemas):
        self.problemas = problemas
        super().__init__(
            "Migração v11 abortada: schema incompatível ("
            + "; ".join(problemas)
            + "). Nenhuma alteração foi feita."
        )


class VagasNaoInferiveisError(RuntimeError):
    """
    D3 (Etapa 2b): há ocorrências editadas individualmente cuja vaga
    original na série não pode ser reconstruída com segurança a partir dos
    dados v6. A migração v7 é recusada antes de qualquer escrita e sem
    backup. `diagnostico` lista (conta_id, serie_id, motivo), sem dados
    pessoais.
    """

    def __init__(self, diagnostico):
        self.diagnostico = diagnostico
        itens = "; ".join(f"conta {c} (série {s}): {m}" for c, s, m in diagnostico)
        super().__init__(
            "Migração v7 recusada: vaga não inferível para "
            f"{len(diagnostico)} ocorrência(s) editada(s) -- {itens}. Nenhuma alteração foi feita."
        )


class VersaoDeBancoNaoSuportadaError(RuntimeError):
    """
    `PRAGMA user_version` fora de VERSOES_SUPORTADAS -- em especial, um banco
    de uma versão mais nova do Sino. Detectado antes de qualquer escrita:
    nada é migrado, alterado ou copiado para backup.
    """

    def __init__(self, versao):
        self.versao = versao
        origem = "de uma versão mais nova do Sino" if versao > VERSAO_SCHEMA_ATUAL else "desconhecida"
        super().__init__(
            f"Banco com user_version = {versao} ({origem}); esta versão do Sino só abre "
            f"bancos com user_version {' ou '.join(map(str, VERSOES_SUPORTADAS))}. "
            "Nenhuma alteração foi feita."
        )


def _exigir_versao_suportada(cursor):
    cursor.execute("PRAGMA user_version")
    versao = cursor.fetchone()[0]
    if versao not in VERSOES_SUPORTADAS:
        raise VersaoDeBancoNaoSuportadaError(versao)
    return versao


def _divergencias_schema_v5(cursor):
    """Tabelas cujas colunas não são exatamente as da v5 (+ as da v6/v7 já presentes; a partir da
    v13, também `categorias.chave` -- só num banco com user_version 13 ou maior)."""
    problemas = []
    cursor.execute("PRAGMA user_version")
    posteriores = COLUNAS_V7 + (COLUNAS_V13_CONHECIDAS if cursor.fetchone()[0] >= VERSAO_SCHEMA_V13 else ())
    for tabela, colunas_v5 in COLUNAS_V5.items():
        cursor.execute(f"PRAGMA table_info({tabela})")
        existentes = {linha[1] for linha in cursor.fetchall()}
        colunas_v6 = {coluna for t, coluna, _, _ in COLUNAS_V6 + posteriores if t == tabela}
        faltando = [c for c in colunas_v5 if c not in existentes]
        desconhecidas = sorted(existentes - set(colunas_v5) - colunas_v6)
        if faltando or desconhecidas:
            problemas.append(
                f"tabela {tabela} fora do schema v5 (faltando: {', '.join(faltando) or '-'}; "
                f"desconhecidas: {', '.join(desconhecidas) or '-'})"
            )
    return problemas


def _estado_coluna_v6(cursor, tabela, coluna, esperado):
    """'ausente', 'valida' ou 'incompativel', pela definição em `PRAGMA table_info`."""
    cursor.execute(f"PRAGMA table_info({tabela})")
    for _, nome, tipo, notnull, default, _pk in cursor.fetchall():
        if nome == coluna:
            return "valida" if (tipo.upper(), notnull, default) == esperado else "incompativel"
    return "ausente"


def _estado_indice_email_ci(cursor):
    """
    'ausente', 'valido' ou 'incompativel'. Válido = índice UNIQUE, não
    parcial, da tabela `usuarios`, com uma única chave, que é uma expressão
    com colação BINARY, e que o planejador do SQLite reconhece como a
    expressão lower(email): com `INDEXED BY`, a consulta
    `WHERE lower(email) = ?` precisa ser uma busca (SEARCH) nesse índice. A
    comparação é feita pelo próprio SQLite sobre a árvore da expressão, sem
    depender da formatação do `CREATE INDEX` (espaços, maiúsculas etc.).
    """
    cursor.execute("SELECT type, tbl_name FROM sqlite_master WHERE name = ?", (INDICE_EMAIL_CI,))
    objeto = cursor.fetchone()
    if objeto is None:
        return "ausente"
    if objeto != ("index", "usuarios"):
        return "incompativel"

    cursor.execute("PRAGMA index_list(usuarios)")
    # (seq, name, unique, origin, partial)
    info = next((linha for linha in cursor.fetchall() if linha[1] == INDICE_EMAIL_CI), None)
    if info is None or info[2] != 1 or info[4] != 0:
        return "incompativel"

    cursor.execute(f"PRAGMA index_xinfo({INDICE_EMAIL_CI})")
    # (seqno, cid, name, desc, coll, key); cid -2 = expressão
    chaves = [linha for linha in cursor.fetchall() if linha[5] == 1]
    if len(chaves) != 1 or chaves[0][1] != -2 or chaves[0][4] != "BINARY":
        return "incompativel"

    try:
        cursor.execute(
            f"EXPLAIN QUERY PLAN SELECT id FROM usuarios INDEXED BY {INDICE_EMAIL_CI} "
            "WHERE lower(email) = ?",
            ("",),
        )
        plano = [linha[3] for linha in cursor.fetchall()]
    except sqlite3.OperationalError:  # "no query solution": o índice não serve à consulta
        return "incompativel"
    busca_no_indice = any(
        detalhe.startswith("SEARCH") and INDICE_EMAIL_CI in detalhe for detalhe in plano
    )
    return "valido" if busca_no_indice else "incompativel"


def _colisoes_de_email(cursor):
    cursor.execute(
        """
        SELECT GROUP_CONCAT(id) FROM usuarios
        GROUP BY lower(email) HAVING COUNT(*) > 1
        """
    )
    return sorted(sorted(int(i) for i in linha[0].split(",")) for linha in cursor.fetchall())


def _contagens(cursor):
    contagens = {}
    for tabela in TABELAS_V5:
        cursor.execute(f"SELECT COUNT(*) FROM {tabela}")
        contagens[tabela] = cursor.fetchone()[0]
    return contagens


def _verificar_schema_v6(cursor):
    resultado = {}
    for tabela, coluna, _, esperado in COLUNAS_V6:
        resultado[f"{tabela}.{coluna}"] = _estado_coluna_v6(cursor, tabela, coluna, esperado)

    resultado["indice_email_ci"] = _estado_indice_email_ci(cursor)

    cursor.execute("PRAGMA user_version")
    resultado["user_version"] = cursor.fetchone()[0]

    cursor.execute("PRAGMA integrity_check")
    resultado["integridade"] = [linha[0] for linha in cursor.fetchall()]

    cursor.execute("PRAGMA foreign_key_check")
    resultado["violacoes_fk"] = cursor.fetchall()

    resultado["ok"] = (
        all(resultado[f"{tabela}.{coluna}"] == "valida" for tabela, coluna, _, _ in COLUNAS_V6)
        and resultado["indice_email_ci"] == "valido"
        and resultado["user_version"] in (VERSAO_SCHEMA_V6, VERSAO_SCHEMA_V7, VERSAO_SCHEMA_V8,
                                          VERSAO_SCHEMA_V9, VERSAO_SCHEMA_V10, VERSAO_SCHEMA_V11,
                                          VERSAO_SCHEMA_V12, VERSAO_SCHEMA_V13, VERSAO_SCHEMA_V14)
        and resultado["integridade"] == ["ok"]
        and not resultado["violacoes_fk"]
    )
    return resultado


def _verificar_integridade_backup(caminho_backup):
    try:
        conexao = sqlite3.connect(caminho_backup)
        try:
            return conexao.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        finally:
            conexao.close()
    except sqlite3.DatabaseError:  # inclui "file is not a database"
        return False


def migrar_schema_v6(caminho_banco=None):
    """
    Migração de schema da v5.0 para a ERS v6.0 (seção 9.2). Totalmente
    aditiva: nenhuma tabela é recriada e nenhum dado existente é alterado
    (RNF08). `categoria_id = NULL` continua representando "Sem categoria".

      * `contas.descricao` e `series_recorrencia.descricao` (TEXT, NULL);
      * `usuarios.email_verificado` (0/1, padrão 0) e `usuarios.tema`
        ('claro'/'escuro', padrão 'claro');
      * índice UNIQUE `idx_usuarios_email_ci` em lower(email);
      * `PRAGMA user_version = 6`.

    Cada item é detectado individualmente: o que já existe com a definição
    esperada é mantido e só o que falta é aplicado. Sem pendências, retorna
    {"executado": False, "motivo": "já migrado"} sem criar backup. Um item
    homônimo com definição diferente aborta com `SchemaV6IncompativelError`
    (também quando todo o resto já estiver migrado).

    Ordem, tudo dentro de `BEGIN IMMEDIATE` (nenhuma outra conexão grava a
    partir daqui):
      1. checagens sem escrita: `user_version` suportada
         (`VersaoDeBancoNaoSuportadaError`), quatro tabelas com exatamente as
         colunas da v5, itens da v6 incompatíveis (`SchemaV6IncompativelError`)
         e colisões de e-mail sob lower(email) (`ColisaoDeEmailError`) --
         falhas aqui abortam sem backup e sem alteração;
      2. backup consistente, lido por outra conexão, com `integrity_check`;
      3. alterações, com `user_version` por último;
      4. validação de schema, integridade, FKs e contagens;
      5. COMMIT -- o único ponto em que qualquer alteração, inclusive o
         `user_version`, se torna visível.
    Qualquer falha reverte tudo (ROLLBACK) e a conexão é sempre fechada; o
    backup, se já tiver sido criado, permanece no disco.
    """
    caminho_banco = caminho_banco or NOME_DO_BANCO
    if not os.path.exists(caminho_banco):
        raise FileNotFoundError(f"Banco não encontrado: {caminho_banco}")

    conexao = sqlite3.connect(caminho_banco)
    caminho_backup = None
    try:
        conexao.isolation_level = None  # controle explícito de transação (BEGIN/COMMIT/ROLLBACK)
        cursor = conexao.cursor()
        cursor.execute("BEGIN IMMEDIATE;")

        versao = _exigir_versao_suportada(cursor)

        tabelas_ausentes = [t for t in TABELAS_V5 if not _tabela_existe(cursor, t)]
        if tabelas_ausentes:
            raise RuntimeError(
                f"Schema v5 incompleto (tabelas ausentes: {', '.join(tabelas_ausentes)}); "
                "migração v6 abortada."
            )

        problemas = _divergencias_schema_v5(cursor)
        colunas_pendentes = []
        for tabela, coluna, definicao, esperado in COLUNAS_V6:
            estado = _estado_coluna_v6(cursor, tabela, coluna, esperado)
            if estado == "ausente":
                colunas_pendentes.append((tabela, coluna, definicao))
            elif estado == "incompativel":
                problemas.append(f"coluna {tabela}.{coluna} com definição diferente da esperada")
        estado_indice = _estado_indice_email_ci(cursor)
        if estado_indice == "incompativel":
            problemas.append(f"objeto {INDICE_EMAIL_CI} diferente do índice UNIQUE em lower(email)")
        if problemas:
            raise SchemaV6IncompativelError(problemas)

        indice_pendente = estado_indice == "ausente"
        versao_pendente = versao < VERSAO_SCHEMA_V6

        if not (colunas_pendentes or indice_pendente or versao_pendente):
            cursor.execute("ROLLBACK;")
            return {"executado": False, "motivo": "já migrado", "backup": None}

        if indice_pendente:
            colisoes = _colisoes_de_email(cursor)
            if colisoes:
                raise ColisaoDeEmailError(colisoes)

        # Lido por outra conexão: o RESERVED lock deste BEGIN IMMEDIATE ainda
        # permite leitura e garante que nada muda entre o backup e as alterações.
        caminho_backup = criar_backup(caminho_banco, rotulo="v6")
        if not _verificar_integridade_backup(caminho_backup):
            raise RuntimeError(
                f"Backup pré-migração v6 falhou no integrity_check ({caminho_backup}); "
                "migração abortada."
            )

        contagens_antes = _contagens(cursor)

        for tabela, coluna, definicao in colunas_pendentes:
            cursor.execute(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {definicao};")
        if indice_pendente:
            cursor.execute(f"CREATE UNIQUE INDEX {INDICE_EMAIL_CI} ON usuarios(lower(email));")
        if versao_pendente:
            cursor.execute(f"PRAGMA user_version = {VERSAO_SCHEMA_V6};")

        verificacao = _verificar_schema_v6(cursor)
        if not verificacao["ok"] or _contagens(cursor) != contagens_antes:
            raise RuntimeError("Validação pós-migração v6 falhou; alterações revertidas.")

        cursor.execute("COMMIT;")
    except BaseException:
        _reverter_transacao(conexao)
        raise
    finally:
        conexao.close()

    return {
        "executado": True,
        "backup": caminho_backup,
        "colunas_adicionadas": [f"{tabela}.{coluna}" for tabela, coluna, _ in colunas_pendentes],
        "indice_criado": indice_pendente,
        "versao_atualizada": versao_pendente,
    }


def validar_migracao_v6(caminho_banco=None):
    """
    Checagens pós-migração v6 (definição das colunas novas, índice UNIQUE
    por lower(email), user_version, integrity_check e FKs). Retorna um
    dicionário com os resultados e a chave "ok"; só consulta o banco e não
    cria o arquivo se ele não existir (FileNotFoundError).
    """
    caminho_banco = caminho_banco or NOME_DO_BANCO
    if not os.path.exists(caminho_banco):
        raise FileNotFoundError(f"Banco não encontrado: {caminho_banco}")
    conexao = sqlite3.connect(caminho_banco)
    try:
        return _verificar_schema_v6(conexao.cursor())
    finally:
        conexao.close()


class BancoNaoPreparadoError(RuntimeError):
    """
    O banco não passou na validação depois da preparação (ex.: integridade
    ou FKs com problema), ou um banco v6 não pôde seguir para a v7 por não
    estar íntegro. `validacao` guarda o resultado completo, que não contém
    dados pessoais.
    """

    def __init__(self, validacao):
        self.validacao = validacao
        v7 = "indice_posicao" in validacao
        v8 = "tabela_autorizacoes" in validacao
        v9 = "tabela_aceites" in validacao
        v10 = "tabela_pagamentos" in validacao
        colunas = COLUNAS_V6 + (COLUNAS_V7 if v7 else ())
        falhas = [f"{tabela}.{coluna}" for tabela, coluna, _, _ in colunas
                  if validacao.get(f"{tabela}.{coluna}") != "valida"]
        if validacao.get("indice_email_ci") != "valido":
            falhas.append("indice_email_ci")
        if v7 and validacao.get("indice_posicao") != "valido":
            falhas.append("indice_posicao")
        if v7:
            versoes_aceitas = (validacao.get("versao_esperada", VERSAO_SCHEMA_V7),)
        else:
            versoes_aceitas = (VERSAO_SCHEMA_V6, VERSAO_SCHEMA_V7, VERSAO_SCHEMA_V8, VERSAO_SCHEMA_V9,
                               VERSAO_SCHEMA_V10, VERSAO_SCHEMA_V11, VERSAO_SCHEMA_V12, VERSAO_SCHEMA_V13,
                               VERSAO_SCHEMA_V14)
        if validacao.get("user_version") not in versoes_aceitas:
            falhas.append("user_version")
        if v8 and validacao.get("tabela_autorizacoes") != "valida":
            falhas.append("tabela_autorizacoes")
        if v8 and validacao.get("autorizacoes_invalidas"):
            falhas.append("autorizacoes_invalidas")
        if v9 and validacao.get("tabela_aceites") != "valida":
            falhas.append("tabela_aceites")
        if v9 and validacao.get("aceites_invalidos"):
            falhas.append("aceites_invalidos")
        if v10 and validacao.get("tabela_pagamentos") != "valida":
            falhas.append("tabela_pagamentos")
        if v10 and validacao.get("pagamentos_invalidos"):
            falhas.append("pagamentos_invalidos")
        if validacao.get("integridade") != ["ok"]:
            falhas.append("integridade")
        if validacao.get("violacoes_fk"):
            falhas.append("violacoes_fk")
        for chave in ("ocorrencias_sem_posicao", "series_sem_posicao_ancora", "colunas_fora_do_schema"):
            if validacao.get(chave):
                falhas.append(chave)
        # F1 À Vista (v13): objetos e dados da v13 fora das regras.
        for nome, estado in (validacao.get("objetos_v13") or {}).items():
            if estado != "valida":
                falhas.append(nome)
        if validacao.get("dados_v13_invalidos"):
            falhas.append("dados_v13_invalidos")
        super().__init__(f"Banco não está pronto (itens com problema: {', '.join(falhas)}).")


def _estado_indice_posicao(cursor):
    """'ausente', 'valido' ou 'incompativel': UNIQUE, não parcial, em contas(serie_id, posicao)."""
    cursor.execute("SELECT type, tbl_name FROM sqlite_master WHERE name = ?", (INDICE_POSICAO,))
    objeto = cursor.fetchone()
    if objeto is None:
        return "ausente"
    if objeto != ("index", "contas"):
        return "incompativel"
    cursor.execute("PRAGMA index_list(contas)")
    info = next((linha for linha in cursor.fetchall() if linha[1] == INDICE_POSICAO), None)
    if info is None or info[2] != 1 or info[4] != 0:
        return "incompativel"
    cursor.execute(f"PRAGMA index_info({INDICE_POSICAO})")
    colunas = [linha[2] for linha in sorted(cursor.fetchall())]
    return "valido" if colunas == ["serie_id", "posicao"] else "incompativel"


def _verificar_schema_v7(cursor, versao_esperada=VERSAO_SCHEMA_V7):
    """Checagens da v6 + colunas/índice da v7, posições preenchidas, nenhuma
    coluna fora do schema conhecido (M1) e user_version = `versao_esperada`
    (7; a v8 reaproveita estas checagens com 8)."""
    resultado = _verificar_schema_v6(cursor)
    resultado["versao_esperada"] = versao_esperada
    resultado["colunas_fora_do_schema"] = _divergencias_schema_v5(cursor)
    for tabela, coluna, _, esperado in COLUNAS_V7:
        resultado[f"{tabela}.{coluna}"] = _estado_coluna_v6(cursor, tabela, coluna, esperado)
    resultado["indice_posicao"] = _estado_indice_posicao(cursor)
    colunas_v7_validas = all(resultado[f"{t}.{c}"] == "valida" for t, c, _, _ in COLUNAS_V7)
    if colunas_v7_validas:
        cursor.execute(
            "SELECT COUNT(*) FROM contas WHERE serie_id IS NOT NULL "
            "AND (posicao IS NULL OR data_prevista IS NULL)"
        )
        resultado["ocorrencias_sem_posicao"] = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM series_recorrencia WHERE posicao_ancora IS NULL")
        resultado["series_sem_posicao_ancora"] = cursor.fetchone()[0]
    resultado["ok"] = (
        resultado["ok"]
        and colunas_v7_validas
        and resultado["indice_posicao"] == "valido"
        and resultado["user_version"] == versao_esperada
        and resultado.get("ocorrencias_sem_posicao") == 0
        and resultado.get("series_sem_posicao_ancora") == 0
        and not resultado["colunas_fora_do_schema"]
    )
    return resultado


def _normalizar_ddl(sql):
    return " ".join((sql or "").replace("\n", " ").split()).rstrip(";").strip()


def _estado_tabela_autorizacoes(cursor):
    """
    'ausente', 'valida' ou 'incompativel'. Válida = tabela com o DDL exato
    (todas as restrições, comparado sem diferenças de espaçamento), colunas
    exatas em PRAGMA table_info, o índice por expira_em exato, nenhum outro
    índice além do da chave primária e nenhum gatilho sobre a tabela.
    """
    cursor.execute("SELECT type, sql FROM sqlite_master WHERE name = ?", (TABELA_AUTORIZACOES,))
    objeto = cursor.fetchone()
    if objeto is None:
        cursor.execute("SELECT 1 FROM sqlite_master WHERE name = ?", (INDICE_AUTORIZACOES_EXPIRA,))
        return "ausente" if cursor.fetchone() is None else "incompativel"
    if objeto[0] != "table" or _normalizar_ddl(objeto[1]) != _normalizar_ddl(DDL_AUTORIZACOES):
        return "incompativel"
    cursor.execute(f"PRAGMA table_info({TABELA_AUTORIZACOES})")
    if tuple(tuple(linha) for linha in cursor.fetchall()) != COLUNAS_AUTORIZACOES:
        return "incompativel"
    cursor.execute(
        "SELECT name, sql FROM sqlite_master WHERE type = 'index' AND tbl_name = ? ORDER BY name",
        (TABELA_AUTORIZACOES,),
    )
    indices = cursor.fetchall()
    explicitos = [(nome, sql) for nome, sql in indices if sql is not None]
    automaticos = [nome for nome, sql in indices if sql is None]
    if (len(explicitos) != 1 or explicitos[0][0] != INDICE_AUTORIZACOES_EXPIRA
            or _normalizar_ddl(explicitos[0][1]) != _normalizar_ddl(DDL_INDICE_AUTORIZACOES)):
        return "incompativel"
    cursor.execute(f"PRAGMA index_list({TABELA_AUTORIZACOES})")
    # (seq, name, unique, origin, partial)
    lista = {linha[1]: linha for linha in cursor.fetchall()}
    if set(lista) != {INDICE_AUTORIZACOES_EXPIRA, *automaticos} or len(automaticos) != 1:
        return "incompativel"
    if lista[automaticos[0]][3] != "pk" or lista[INDICE_AUTORIZACOES_EXPIRA][2:5] != (0, "c", 0):
        return "incompativel"
    cursor.execute(f"PRAGMA index_info({INDICE_AUTORIZACOES_EXPIRA})")
    if [linha[2] for linha in cursor.fetchall()] != ["expira_em"]:
        return "incompativel"
    cursor.execute("SELECT 1 FROM sqlite_master WHERE type = 'trigger' AND tbl_name = ?", (TABELA_AUTORIZACOES,))
    if cursor.fetchone() is not None:
        return "incompativel"
    return "valida"


def _autorizacoes_invalidas(cursor):
    """Linhas que não seguem o formato estrito (as restrições do DDL não pegam
    tudo, ex.: texto numérico convertido pela afinidade INTEGER)."""
    cursor.execute(
        f"""
        SELECT COUNT(*) FROM {TABELA_AUTORIZACOES}
        WHERE typeof(jti) != 'text' OR length(jti) != 22
           OR jti GLOB '*[^A-Za-z0-9_-]*' OR substr(jti, 22, 1) NOT IN ('A', 'Q', 'g', 'w')
           OR typeof(finalidade) != 'text'
           OR finalidade NOT IN ('cadastro', 'alteracao_email', 'recuperacao_senha')
           OR typeof(expira_em) != 'integer' OR expira_em <= 0
        """
    )
    return cursor.fetchone()[0]


def _verificar_schema_v8(cursor, versao_esperada=VERSAO_SCHEMA_V8):
    """Checagens da v7 (com user_version `versao_esperada`: 8; a v9
    reaproveita estas checagens com 9) + tabela de autorizações exata e com
    dados no formato estrito."""
    resultado = _verificar_schema_v7(cursor, versao_esperada=versao_esperada)
    resultado["tabela_autorizacoes"] = _estado_tabela_autorizacoes(cursor)
    resultado["autorizacoes_invalidas"] = (
        _autorizacoes_invalidas(cursor) if resultado["tabela_autorizacoes"] == "valida" else None
    )
    resultado["ok"] = (
        resultado["ok"]
        and resultado["tabela_autorizacoes"] == "valida"
        and resultado["autorizacoes_invalidas"] == 0
    )
    return resultado


def _estado_tabela_aceites(cursor):
    """
    'ausente', 'valida' ou 'incompativel'. Válida = tabela com o DDL exato
    (comparado sem diferenças de espaçamento), colunas exatas em PRAGMA
    table_info, só o índice automático da restrição UNIQUE (nenhum índice
    explícito) e nenhum gatilho sobre a tabela.
    """
    cursor.execute("SELECT type, sql FROM sqlite_master WHERE name = ?", (TABELA_ACEITES,))
    objeto = cursor.fetchone()
    if objeto is None:
        return "ausente"
    if objeto[0] != "table" or _normalizar_ddl(objeto[1]) != _normalizar_ddl(DDL_ACEITES):
        return "incompativel"
    cursor.execute(f"PRAGMA table_info({TABELA_ACEITES})")
    if tuple(tuple(linha) for linha in cursor.fetchall()) != COLUNAS_ACEITES:
        return "incompativel"
    cursor.execute(
        "SELECT name, sql FROM sqlite_master WHERE type = 'index' AND tbl_name = ?", (TABELA_ACEITES,),
    )
    indices = cursor.fetchall()
    if len(indices) != 1 or indices[0][1] is not None:
        return "incompativel"
    cursor.execute(f"PRAGMA index_list({TABELA_ACEITES})")
    # (seq, name, unique, origin, partial)
    lista = cursor.fetchall()
    if len(lista) != 1 or lista[0][2:5] != (1, "u", 0):
        return "incompativel"
    cursor.execute(f"PRAGMA index_info({lista[0][1]})")
    if [linha[2] for linha in sorted(cursor.fetchall())] != ["usuario_id", "documento", "versao", "tipo"]:
        return "incompativel"
    cursor.execute("SELECT 1 FROM sqlite_master WHERE type = 'trigger' AND tbl_name = ?", (TABELA_ACEITES,))
    if cursor.fetchone() is not None:
        return "incompativel"
    return "valida"


def _aceites_invalidos(cursor):
    """Linhas fora do formato estrito (tipos de armazenamento, documento,
    versão AAAA-MM-DD, tipo e data do registro). As referências a usuários
    inexistentes aparecem em `PRAGMA foreign_key_check`."""
    cursor.execute(
        f"""
        SELECT COUNT(*) FROM {TABELA_ACEITES}
        WHERE typeof(usuario_id) != 'integer'
           OR typeof(documento) != 'text' OR documento NOT IN ('termos', 'politica')
           OR typeof(versao) != 'text' OR length(versao) != 10
           OR versao NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
           OR typeof(tipo) != 'text' OR tipo NOT IN ('aceite', 'ciencia')
           OR typeof(registrado_em) != 'text' OR length(registrado_em) < 10
        """
    )
    return cursor.fetchone()[0]


def _verificar_schema_v9(cursor, versao_esperada=VERSAO_SCHEMA_V9):
    """Checagens da v8 (com user_version `versao_esperada`: 9; a v10
    reaproveita estas checagens com 10) + tabela de aceites exata e com
    dados no formato estrito."""
    resultado = _verificar_schema_v8(cursor, versao_esperada=versao_esperada)
    resultado["tabela_aceites"] = _estado_tabela_aceites(cursor)
    resultado["aceites_invalidos"] = (
        _aceites_invalidos(cursor) if resultado["tabela_aceites"] == "valida" else None
    )
    resultado["ok"] = (
        resultado["ok"]
        and resultado["tabela_aceites"] == "valida"
        and resultado["aceites_invalidos"] == 0
    )
    return resultado


def validar_schema_atual(caminho_banco=None):
    """
    Checagens do schema atual (v11 desde a Sino 6.12: tudo da v10 abaixo, mais
    as três tabelas da v11 exatas, o gatilho e os dados dentro das regras -- ver
    `_verificar_schema_v11`): tudo o que `validar_migracao_v6()`
    verifica, mais as colunas e o índice da posição lógica, nenhuma
    ocorrência de série sem posição/vaga, nenhuma coluna fora do schema
    conhecido, as tabelas `autorizacoes_usadas`, `aceites_documentos` e
    `pp_pagamentos` exatas e com dados válidos e `user_version = 10`. Só
    consulta o banco (FileNotFoundError se não existir).
    """
    caminho_banco = caminho_banco or NOME_DO_BANCO
    if not os.path.exists(caminho_banco):
        raise FileNotFoundError(f"Banco não encontrado: {caminho_banco}")
    conexao = sqlite3.connect(caminho_banco)
    try:
        return _verificar_schema_v14(conexao.cursor())
    finally:
        conexao.close()


def _classificar_vagas(cursor):
    """
    D3 (Etapa 2b): classifica, só lendo, a vaga de cada ocorrência de série
    para o preenchimento de `data_prevista`:

      * não editada individualmente -> EXATA: o vencimento dela só é
        gravado pela geração ou pela reorganização da série, que também
        definem a vaga;
      * editada, na competência de uma vaga da grade atual (de
        `data_inicio` até o horizonte) e sozinha nessa competência ->
        PROVÁVEL (a competência da vaga é a do vencimento);
      * qualquer outra editada -> NÃO INFERÍVEL.

    Retorna (ids_provaveis, diagnostico) -- diagnostico com
    (conta_id, serie_id, motivo) das não inferíveis.
    """
    provaveis, diagnostico = [], []
    cursor.execute(
        "SELECT id, frequencia, data_inicio, horizonte_gerado_ate FROM series_recorrencia ORDER BY id"
    )
    for serie_id, frequencia, inicio, horizonte in cursor.fetchall():
        if horizonte >= inicio:
            grade = {d[:7] for d in _gerar_datas_ocorrencias(frequencia, inicio, horizonte[:7])}
        else:
            grade = {inicio[:7]}
        cursor.execute(
            "SELECT id, data_vencimento, editado_individualmente FROM contas WHERE serie_id = ? ORDER BY id",
            (serie_id,),
        )
        ocorrencias = cursor.fetchall()
        por_competencia = {}
        for _, vencimento, _ in ocorrencias:
            por_competencia[vencimento[:7]] = por_competencia.get(vencimento[:7], 0) + 1
        for conta_id, vencimento, editado in ocorrencias:
            if not editado:
                continue
            if vencimento < inicio:
                diagnostico.append((conta_id, serie_id, "anterior à âncora atual (grade antiga desconhecida)"))
            elif vencimento[:7] not in grade:
                diagnostico.append((conta_id, serie_id, "fora das competências da grade atual"))
            elif por_competencia[vencimento[:7]] > 1:
                diagnostico.append((conta_id, serie_id, "competência compartilhada com outra ocorrência"))
            else:
                provaveis.append(conta_id)
    return provaveis, diagnostico


def _dados_v6(cursor):
    """Todas as linhas das quatro tabelas com as colunas v5+v6 (para provar RNF08)."""
    dados = {}
    for tabela, colunas in COLUNAS_V5.items():
        colunas = list(colunas) + [c for t, c, _, _ in COLUNAS_V6 if t == tabela]
        cursor.execute(f"SELECT {', '.join(colunas)} FROM {tabela} ORDER BY id")
        dados[tabela] = cursor.fetchall()
    return dados


def migrar_schema_v7(caminho_banco=None):
    """
    Migração v6 -> v7 (Etapa 2b): posição lógica das ocorrências. Aditiva
    (RNF08): nenhuma coluna existente é alterada.

      * `contas.posicao` e `contas.data_prevista`, preenchidas para cada
        série na ordem (vencimento, id), com `data_prevista = vencimento`;
      * `series_recorrencia.posicao_ancora = 1` (0 numa série sem
        ocorrências) -- seguro: a ordem do segmento é a mesma do preenchimento;
      * índice UNIQUE `idx_contas_serie_posicao`;
      * `PRAGMA user_version = 7`.

    Tudo dentro de `BEGIN IMMEDIATE`. Antes de qualquer escrita e sem
    backup, recusa: `user_version` não suportada ou anterior à 6
    (`SchemaV7IncompativelError` -- a v6 vem antes, por `migrar_schema_v6`),
    colunas fora do schema, itens v6 ausentes/incompatíveis, itens v7 já
    presentes num banco ainda v6 (estado parcial desconhecido), banco v6 que
    não passa na própria validação (`BancoNaoPreparadoError`) e ocorrências
    editadas cuja vaga não é inferível (`VagasNaoInferiveisError`, D3).
    Banco já v7 e íntegro: {"executado": False, "motivo": "já migrado"},
    sem backup. Depois: backup com integrity_check, alterações, validação
    (schema, posições, contagens e dados v6 idênticos) e COMMIT. Qualquer
    falha reverte tudo; o backup, se já criado, permanece no disco.

    Retorna {"executado": True, "backup": caminho, "ocorrencias_provaveis":
    [ids das editadas cuja vaga foi inferida pela competência]}.
    """
    caminho_banco = caminho_banco or NOME_DO_BANCO
    if not os.path.exists(caminho_banco):
        raise FileNotFoundError(f"Banco não encontrado: {caminho_banco}")

    conexao = sqlite3.connect(caminho_banco)
    caminho_backup = None
    try:
        conexao.isolation_level = None  # controle explícito de transação (BEGIN/COMMIT/ROLLBACK)
        cursor = conexao.cursor()
        cursor.execute("BEGIN IMMEDIATE;")

        versao = _exigir_versao_suportada(cursor)
        if versao < VERSAO_SCHEMA_V6:
            raise SchemaV7IncompativelError(
                [f"user_version {versao}: o banco precisa passar pela migração v6 antes da v7"]
            )
        tabelas_ausentes = [t for t in TABELAS_V5 if not _tabela_existe(cursor, t)]
        if tabelas_ausentes:
            raise SchemaV7IncompativelError([f"tabelas ausentes: {', '.join(tabelas_ausentes)}"])

        problemas = _divergencias_schema_v5(cursor)
        for tabela, coluna, _, esperado in COLUNAS_V6:
            if _estado_coluna_v6(cursor, tabela, coluna, esperado) != "valida":
                problemas.append(f"coluna v6 {tabela}.{coluna} ausente ou diferente da esperada")
        if _estado_indice_email_ci(cursor) != "valido":
            problemas.append(f"índice v6 {INDICE_EMAIL_CI} ausente ou diferente do esperado")
        estados_v7 = {
            f"{tabela}.{coluna}": _estado_coluna_v6(cursor, tabela, coluna, esperado)
            for tabela, coluna, _, esperado in COLUNAS_V7
        }
        estados_v7[INDICE_POSICAO] = _estado_indice_posicao(cursor)
        for item, estado in estados_v7.items():
            if estado == "incompativel":
                problemas.append(f"{item} com definição diferente da esperada")

        if versao >= VERSAO_SCHEMA_V7:  # v8 também tem todos os itens da v7
            completos = all(e in ("valida", "valido") for e in estados_v7.values())
            if not completos:
                problemas.append(f"user_version {versao} sem todos os itens da v7")
            if problemas:
                raise SchemaV7IncompativelError(problemas)
            cursor.execute("ROLLBACK;")
            return {"executado": False, "motivo": "já migrado", "backup": None}

        presentes = [item for item, estado in estados_v7.items() if estado != "ausente"]
        if presentes:
            problemas.append(f"itens da v7 já presentes num banco v6: {', '.join(presentes)}")
        if problemas:
            raise SchemaV7IncompativelError(problemas)

        validacao_v6 = _verificar_schema_v6(cursor)
        if not validacao_v6["ok"]:
            raise BancoNaoPreparadoError(validacao_v6)

        provaveis, diagnostico = _classificar_vagas(cursor)
        if diagnostico:
            raise VagasNaoInferiveisError(diagnostico)

        # Lido por outra conexão: o RESERVED lock deste BEGIN IMMEDIATE ainda
        # permite leitura e garante que nada muda entre o backup e as alterações.
        caminho_backup = criar_backup(caminho_banco, rotulo="v7")
        if not _verificar_integridade_backup(caminho_backup):
            raise RuntimeError(
                f"Backup pré-migração v7 falhou no integrity_check ({caminho_backup}); "
                "migração abortada."
            )

        contagens_antes = _contagens(cursor)
        dados_antes = _dados_v6(cursor)

        for tabela, coluna, definicao, _ in COLUNAS_V7:
            cursor.execute(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {definicao};")

        cursor.execute("SELECT id FROM series_recorrencia ORDER BY id")
        for (serie_id,) in cursor.fetchall():
            cursor.execute(
                "SELECT id FROM contas WHERE serie_id = ? ORDER BY data_vencimento, id", (serie_id,)
            )
            ids = [linha[0] for linha in cursor.fetchall()]
            for posicao, conta_id in enumerate(ids, start=1):
                cursor.execute(
                    "UPDATE contas SET posicao = ?, data_prevista = data_vencimento WHERE id = ?",
                    (posicao, conta_id),
                )
            cursor.execute(
                "UPDATE series_recorrencia SET posicao_ancora = ? WHERE id = ?",
                (1 if ids else 0, serie_id),
            )

        cursor.execute(f"CREATE UNIQUE INDEX {INDICE_POSICAO} ON contas(serie_id, posicao);")
        cursor.execute(f"PRAGMA user_version = {VERSAO_SCHEMA_V7};")

        verificacao = _verificar_schema_v7(cursor)
        if (not verificacao["ok"] or _contagens(cursor) != contagens_antes
                or _dados_v6(cursor) != dados_antes):
            raise RuntimeError("Validação pós-migração v7 falhou; alterações revertidas.")

        cursor.execute("COMMIT;")
    except BaseException:
        _reverter_transacao(conexao)
        raise
    finally:
        conexao.close()

    return {"executado": True, "backup": caminho_backup, "ocorrencias_provaveis": provaveis}


def _dados_v7(cursor):
    """Todas as linhas das quatro tabelas com as colunas v5+v6+v7 (RNF08 na v8)."""
    dados = {}
    for tabela, colunas in COLUNAS_V5.items():
        colunas = list(colunas) + [c for t, c, _, _ in COLUNAS_V6 + COLUNAS_V7 if t == tabela]
        cursor.execute(f"SELECT {', '.join(colunas)} FROM {tabela} ORDER BY id")
        dados[tabela] = cursor.fetchall()
    return dados


def migrar_schema_v8(caminho_banco=None):
    """
    Migração v7 -> v8 (Etapa 8): tabela `autorizacoes_usadas` e seu índice.
    Aditiva (RNF08): nenhuma tabela ou coluna existente é alterada.

    Tudo dentro de `BEGIN IMMEDIATE`. Antes de qualquer escrita e sem backup:
      * `user_version` não suportada (VersaoDeBancoNaoSuportadaError) ou
        anterior à 7 (SchemaV8IncompativelError -- a v7 vem antes);
      * banco v8: a tabela precisa existir, exata e com dados válidos;
        senão SchemaV8IncompativelError. Íntegro: {"executado": False,
        "motivo": "já migrado"};
      * banco v7: a tabela ausente é o esperado e é criada. Se já existir,
        não se presume que veio de uma migração interrompida (a migração é
        atômica): só é reaproveitada se o DDL, o índice e os dados
        estiverem exatamente no formato; qualquer divergência é recusada;
      * banco v7 que não passa na própria validação: BancoNaoPreparadoError.
    Depois: backup com integrity_check, criação, `user_version = 8`,
    validação (schema v8, contagens e dados v7 idênticos) e COMMIT. Qualquer
    falha reverte tudo; o backup, se já criado, permanece no disco.

    Retorna {"executado": True, "backup": caminho, "tabela_reaproveitada": bool}.
    """
    caminho_banco = caminho_banco or NOME_DO_BANCO
    if not os.path.exists(caminho_banco):
        raise FileNotFoundError(f"Banco não encontrado: {caminho_banco}")

    conexao = sqlite3.connect(caminho_banco)
    caminho_backup = None
    try:
        conexao.isolation_level = None  # controle explícito de transação (BEGIN/COMMIT/ROLLBACK)
        cursor = conexao.cursor()
        cursor.execute("BEGIN IMMEDIATE;")

        versao = _exigir_versao_suportada(cursor)
        if versao < VERSAO_SCHEMA_V7:
            raise SchemaV8IncompativelError(
                [f"user_version {versao}: o banco precisa passar pela migração v7 antes da v8"]
            )
        estado = _estado_tabela_autorizacoes(cursor)
        invalidas = _autorizacoes_invalidas(cursor) if estado == "valida" else 0

        if versao >= VERSAO_SCHEMA_V8:  # v9 também tem todos os itens da v8
            if estado != "valida":
                raise SchemaV8IncompativelError([f"banco v{versao} com {TABELA_AUTORIZACOES} {estado}"])
            if invalidas:
                raise SchemaV8IncompativelError([f"{invalidas} registro(s) de autorização fora do formato"])
            verificacao = _verificar_schema_v8(cursor, versao_esperada=versao)
            if not verificacao["ok"]:
                raise BancoNaoPreparadoError(verificacao)
            cursor.execute("ROLLBACK;")
            return {"executado": False, "motivo": "já migrado", "backup": None}

        if estado == "incompativel":
            raise SchemaV8IncompativelError(
                [f"{TABELA_AUTORIZACOES} ou {INDICE_AUTORIZACOES_EXPIRA} com definição diferente da esperada"]
            )
        if invalidas:
            raise SchemaV8IncompativelError([f"{invalidas} registro(s) de autorização fora do formato"])
        validacao_v7 = _verificar_schema_v7(cursor)
        if not validacao_v7["ok"]:
            raise BancoNaoPreparadoError(validacao_v7)

        # Lido por outra conexão: o RESERVED lock deste BEGIN IMMEDIATE ainda
        # permite leitura e garante que nada muda entre o backup e as alterações.
        caminho_backup = criar_backup(caminho_banco, rotulo="v8")
        if not _verificar_integridade_backup(caminho_backup):
            raise RuntimeError(
                f"Backup pré-migração v8 falhou no integrity_check ({caminho_backup}); "
                "migração abortada."
            )

        contagens_antes = _contagens(cursor)
        dados_antes = _dados_v7(cursor)

        if estado == "ausente":
            _criar_tabela_autorizacoes(cursor)
        cursor.execute(f"PRAGMA user_version = {VERSAO_SCHEMA_V8};")

        verificacao = _verificar_schema_v8(cursor)
        if (not verificacao["ok"] or _contagens(cursor) != contagens_antes
                or _dados_v7(cursor) != dados_antes):
            raise RuntimeError("Validação pós-migração v8 falhou; alterações revertidas.")

        cursor.execute("COMMIT;")
    except BaseException:
        _reverter_transacao(conexao)
        raise
    finally:
        conexao.close()

    return {"executado": True, "backup": caminho_backup, "tabela_reaproveitada": estado == "valida"}


def _criar_tabela_autorizacoes(cursor):
    cursor.execute(DDL_AUTORIZACOES)
    cursor.execute(DDL_INDICE_AUTORIZACOES)


def _dados_v8(cursor):
    """Dados v7 + autorizações usadas (RNF08 na v9)."""
    dados = _dados_v7(cursor)
    cursor.execute(f"SELECT jti, finalidade, expira_em FROM {TABELA_AUTORIZACOES} ORDER BY jti")
    dados[TABELA_AUTORIZACOES] = cursor.fetchall()
    return dados


def migrar_schema_v9(caminho_banco=None):
    """
    Migração v8 -> v9 (ERS v7.0, M12): tabela `aceites_documentos`, vazia.
    Aditiva (RNF08): nenhuma tabela ou coluna existente é alterada, e nenhum
    aceite é criado para os usuários existentes (o aceite deles é anterior
    ao versionamento e continua registrado em `usuarios.termos_aceitos_em`).

    Tudo dentro de `BEGIN IMMEDIATE`. Antes de qualquer escrita e sem backup:
      * `user_version` não suportada (VersaoDeBancoNaoSuportadaError) ou
        anterior à 8 (SchemaV9IncompativelError -- a v8 vem antes);
      * banco v9: a tabela precisa existir, exata e com dados válidos;
        senão SchemaV9IncompativelError. Íntegro: {"executado": False,
        "motivo": "já migrado"};
      * banco v8: a tabela ausente é o esperado e é criada. Se já existir,
        só é reaproveitada se o DDL e os dados estiverem exatamente no
        formato; qualquer divergência é recusada;
      * banco v8 que não passa na própria validação: BancoNaoPreparadoError.
    Depois: backup com integrity_check, criação, `user_version = 9`,
    validação (schema v9, contagens e dados v8 idênticos) e COMMIT. Qualquer
    falha reverte tudo; o backup, se já criado, permanece no disco.

    Retorna {"executado": True, "backup": caminho, "tabela_reaproveitada": bool}.
    """
    caminho_banco = caminho_banco or NOME_DO_BANCO
    if not os.path.exists(caminho_banco):
        raise FileNotFoundError(f"Banco não encontrado: {caminho_banco}")

    conexao = sqlite3.connect(caminho_banco)
    caminho_backup = None
    try:
        conexao.isolation_level = None  # controle explícito de transação (BEGIN/COMMIT/ROLLBACK)
        cursor = conexao.cursor()
        cursor.execute("BEGIN IMMEDIATE;")

        versao = _exigir_versao_suportada(cursor)
        if versao < VERSAO_SCHEMA_V8:
            raise SchemaV9IncompativelError(
                [f"user_version {versao}: o banco precisa passar pela migração v8 antes da v9"]
            )
        estado = _estado_tabela_aceites(cursor)
        invalidos = _aceites_invalidos(cursor) if estado == "valida" else 0

        if versao >= VERSAO_SCHEMA_V9:  # v10 também tem todos os itens da v9
            if estado != "valida":
                raise SchemaV9IncompativelError([f"banco v{versao} com {TABELA_ACEITES} {estado}"])
            if invalidos:
                raise SchemaV9IncompativelError([f"{invalidos} registro(s) de aceite fora do formato"])
            verificacao = _verificar_schema_v9(cursor, versao_esperada=versao)
            if not verificacao["ok"]:
                raise BancoNaoPreparadoError(verificacao)
            cursor.execute("ROLLBACK;")
            return {"executado": False, "motivo": "já migrado", "backup": None}

        if estado == "incompativel":
            raise SchemaV9IncompativelError([f"{TABELA_ACEITES} com definição diferente da esperada"])
        if invalidos:
            raise SchemaV9IncompativelError([f"{invalidos} registro(s) de aceite fora do formato"])
        validacao_v8 = _verificar_schema_v8(cursor)
        if not validacao_v8["ok"]:
            raise BancoNaoPreparadoError(validacao_v8)

        # Mesmo raciocínio da v8: o RESERVED lock deste BEGIN IMMEDIATE
        # permite a leitura do backup e garante que nada muda até o COMMIT.
        caminho_backup = criar_backup(caminho_banco, rotulo="v9")
        if not _verificar_integridade_backup(caminho_backup):
            raise RuntimeError(
                f"Backup pré-migração v9 falhou no integrity_check ({caminho_backup}); "
                "migração abortada."
            )

        contagens_antes = _contagens(cursor)
        dados_antes = _dados_v8(cursor)

        if estado == "ausente":
            _criar_tabela_aceites(cursor)
        cursor.execute(f"PRAGMA user_version = {VERSAO_SCHEMA_V9};")

        verificacao = _verificar_schema_v9(cursor)
        if (not verificacao["ok"] or _contagens(cursor) != contagens_antes
                or _dados_v8(cursor) != dados_antes):
            raise RuntimeError("Validação pós-migração v9 falhou; alterações revertidas.")

        cursor.execute("COMMIT;")
    except BaseException:
        _reverter_transacao(conexao)
        raise
    finally:
        conexao.close()

    return {"executado": True, "backup": caminho_backup, "tabela_reaproveitada": estado == "valida"}


def _criar_tabela_aceites(cursor):
    cursor.execute(DDL_ACEITES)


def _criar_tabela_pagamentos(cursor):
    cursor.execute(DDL_PAGAMENTOS)
    cursor.execute(DDL_INDICE_PAGAMENTOS)


def _estado_tabela_pagamentos(cursor):
    """
    'ausente', 'valida' ou 'incompativel'. Válida = tabela com o DDL exato
    (comparado sem diferenças de espaçamento), colunas exatas em PRAGMA
    table_info, a chave estrangeira para contas(id), só o índice por conta_id
    (DDL exato) e nenhum gatilho sobre a tabela.
    """
    cursor.execute("SELECT type, sql FROM sqlite_master WHERE name = ?", (TABELA_PAGAMENTOS,))
    objeto = cursor.fetchone()
    if objeto is None:
        return "ausente"
    if objeto[0] != "table" or _normalizar_ddl(objeto[1]) != _normalizar_ddl(DDL_PAGAMENTOS):
        return "incompativel"
    cursor.execute(f"PRAGMA table_info({TABELA_PAGAMENTOS})")
    if tuple(tuple(linha) for linha in cursor.fetchall()) != COLUNAS_PAGAMENTOS:
        return "incompativel"
    cursor.execute(f"PRAGMA foreign_key_list({TABELA_PAGAMENTOS})")
    # (id, seq, table, from, to, on_update, on_delete, match)
    if [tuple(linha[2:5]) for linha in cursor.fetchall()] != [("contas", "conta_id", "id")]:
        return "incompativel"
    cursor.execute(
        "SELECT name, sql FROM sqlite_master WHERE type = 'index' AND tbl_name = ?", (TABELA_PAGAMENTOS,),
    )
    indices = cursor.fetchall()
    if (len(indices) != 1 or indices[0][0] != INDICE_PAGAMENTOS
            or _normalizar_ddl(indices[0][1]) != _normalizar_ddl(DDL_INDICE_PAGAMENTOS)):
        return "incompativel"
    cursor.execute("SELECT 1 FROM sqlite_master WHERE type = 'trigger' AND tbl_name = ?", (TABELA_PAGAMENTOS,))
    if cursor.fetchone() is not None:
        return "incompativel"
    return "valida"


def _pagamentos_invalidos(cursor):
    """Linhas fora do formato estrito (tipos de armazenamento, valor positivo,
    datas AAAA-MM-DD, tipo e datas de registro/estorno). As referências a
    contas inexistentes aparecem em `PRAGMA foreign_key_check`."""
    cursor.execute(
        f"""
        SELECT COUNT(*) FROM {TABELA_PAGAMENTOS}
        WHERE typeof(conta_id) != 'integer'
           OR typeof(valor_centavos) != 'integer' OR valor_centavos <= 0
           OR typeof(data_pagamento) != 'text' OR length(data_pagamento) != 10
           OR data_pagamento NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
           OR typeof(tipo) != 'text' OR tipo NOT IN ('parcial', 'saldo', 'integral')
           OR typeof(registrado_em) != 'text' OR length(registrado_em) < 10
           OR (estornado_em IS NOT NULL AND (typeof(estornado_em) != 'text' OR length(estornado_em) < 10))
        """
    )
    return cursor.fetchone()[0]


def _verificar_schema_v10(cursor, versao_esperada=VERSAO_SCHEMA_V10):
    """Checagens da v9 (com user_version `versao_esperada`) + tabela de
    pagamentos exata e com dados no formato estrito."""
    resultado = _verificar_schema_v9(cursor, versao_esperada=versao_esperada)
    resultado["tabela_pagamentos"] = _estado_tabela_pagamentos(cursor)
    resultado["pagamentos_invalidos"] = (
        _pagamentos_invalidos(cursor) if resultado["tabela_pagamentos"] == "valida" else None
    )
    resultado["ok"] = (
        resultado["ok"]
        and resultado["tabela_pagamentos"] == "valida"
        and resultado["pagamentos_invalidos"] == 0
    )
    return resultado


def _dados_v9(cursor):
    """Dados v8 + aceites por versão (RNF08 na v10)."""
    dados = _dados_v8(cursor)
    cursor.execute(f"SELECT * FROM {TABELA_ACEITES} ORDER BY id")
    dados[TABELA_ACEITES] = cursor.fetchall()
    return dados


def migrar_schema_v10(caminho_banco=None):
    """
    Migração v9 -> v10 (Sino 6.10, pagamentos parciais): tabela
    `pp_pagamentos` e o índice por conta, vazios. Aditiva (RNF08): nenhuma
    tabela ou coluna existente é alterada e nenhuma conta é convertida -- uma
    conta já paga continua paga, sem registros (a quitação de sempre).

    Mesmo roteiro da v9. Tudo dentro de `BEGIN IMMEDIATE`. Antes de qualquer
    escrita e sem backup:
      * `user_version` não suportada (VersaoDeBancoNaoSuportadaError) ou
        anterior à 9 (SchemaV10IncompativelError -- a v9 vem antes);
      * banco v10: a tabela precisa existir, exata e com dados válidos;
        senão SchemaV10IncompativelError. Íntegro: {"executado": False,
        "motivo": "já migrado"};
      * banco v9: a tabela ausente é o esperado e é criada. Se já existir
        (ex.: um banco do protótipo de pagamentos parciais), só é
        reaproveitada -- com os registros intactos -- se DDL, colunas, chave
        estrangeira, índice e dados estiverem exatamente no formato; qualquer
        divergência é recusada, sem apagar nem reconstruir nada;
      * banco v9 que não passa na própria validação: BancoNaoPreparadoError.
    Depois: backup com integrity_check (o RESERVED lock deste BEGIN IMMEDIATE
    permite a leitura da cópia e garante que nada muda até o COMMIT), criação,
    `user_version = 10`, validação (schema v10, contagens e dados v9 idênticos
    e, se reaproveitada, os registros de pagamento idênticos) e COMMIT.
    Qualquer falha reverte tudo; o backup, se já criado, permanece no disco.

    Retorna {"executado": True, "backup": caminho, "tabela_reaproveitada": bool}.
    """
    caminho_banco = caminho_banco or NOME_DO_BANCO
    if not os.path.exists(caminho_banco):
        raise FileNotFoundError(f"Banco não encontrado: {caminho_banco}")

    conexao = sqlite3.connect(caminho_banco)
    caminho_backup = None
    try:
        conexao.isolation_level = None  # controle explícito de transação (BEGIN/COMMIT/ROLLBACK)
        cursor = conexao.cursor()
        cursor.execute("BEGIN IMMEDIATE;")

        versao = _exigir_versao_suportada(cursor)
        if versao < VERSAO_SCHEMA_V9:
            raise SchemaV10IncompativelError(
                [f"user_version {versao}: o banco precisa passar pela migração v9 antes da v10"]
            )
        estado = _estado_tabela_pagamentos(cursor)
        invalidos = _pagamentos_invalidos(cursor) if estado == "valida" else 0

        if versao >= VERSAO_SCHEMA_V10:
            if estado != "valida":
                raise SchemaV10IncompativelError([f"banco v{versao} com {TABELA_PAGAMENTOS} {estado}"])
            if invalidos:
                raise SchemaV10IncompativelError([f"{invalidos} registro(s) de pagamento fora do formato"])
            verificacao = _verificar_schema_v10(cursor, versao_esperada=versao)
            if not verificacao["ok"]:
                raise BancoNaoPreparadoError(verificacao)
            cursor.execute("ROLLBACK;")
            return {"executado": False, "motivo": "já migrado", "backup": None}

        if estado == "incompativel":
            raise SchemaV10IncompativelError([f"{TABELA_PAGAMENTOS} com definição diferente da esperada"])
        if invalidos:
            raise SchemaV10IncompativelError([f"{invalidos} registro(s) de pagamento fora do formato"])
        validacao_v9 = _verificar_schema_v9(cursor)
        if not validacao_v9["ok"]:
            raise BancoNaoPreparadoError(validacao_v9)

        caminho_backup = criar_backup(caminho_banco, rotulo="v10")
        if not _verificar_integridade_backup(caminho_backup):
            raise RuntimeError(
                f"Backup pré-migração v10 falhou no integrity_check ({caminho_backup}); "
                "migração abortada."
            )

        contagens_antes = _contagens(cursor)
        dados_antes = _dados_v9(cursor)
        pagamentos_antes = (cursor.execute(f"SELECT * FROM {TABELA_PAGAMENTOS} ORDER BY id").fetchall()
                            if estado == "valida" else [])

        if estado == "ausente":
            _criar_tabela_pagamentos(cursor)
        cursor.execute(f"PRAGMA user_version = {VERSAO_SCHEMA_V10};")

        verificacao = _verificar_schema_v10(cursor)
        pagamentos_depois = cursor.execute(f"SELECT * FROM {TABELA_PAGAMENTOS} ORDER BY id").fetchall()
        if (not verificacao["ok"] or _contagens(cursor) != contagens_antes
                or _dados_v9(cursor) != dados_antes or pagamentos_depois != pagamentos_antes):
            raise RuntimeError("Validação pós-migração v10 falhou; alterações revertidas.")

        cursor.execute("COMMIT;")
    except BaseException:
        _reverter_transacao(conexao)
        raise
    finally:
        conexao.close()

    return {"executado": True, "backup": caminho_backup, "tabela_reaproveitada": estado == "valida"}


# ------------------------------------------------------------------
#  Sino 6.12 -- schema v11 (Etapa 4): parcelamentos, séries de valor variável
#  e ocorrências com valor pendente. Migração ADITIVA: três tabelas novas e um
#  gatilho na tabela de pendentes; nenhuma tabela, coluna ou linha existente
#  muda. Sem linha nas tabelas novas, toda recorrência continua Fixa (R9/R10).
#  As referências seguem o padrão de `pp_pagamentos`: sem exclusão em cascata;
#  quem exclui contas ou séries apaga antes os complementos, na mesma transação
#  (_apagar_complementos_de_contas/_de_series), e a validação acusa órfãos.
#  Nenhum gatilho em `pp_pagamentos` (a validação v10 exige a tabela exata): a
#  recusa de pagar uma ocorrência pendente fica no código e na validação.
# ------------------------------------------------------------------
TABELA_PARCELAMENTOS = "parcelamentos"
TABELA_SERIES_VARIAVEIS = "series_valor_variavel"
GATILHO_PENDENTE_SEM_PAGAMENTOS = "trg_valor_pendente_sem_pagamentos"
MENSAGEM_PENDENTE_COM_PAGAMENTOS = "Uma ocorrência com registros de pagamento não pode ficar com valor pendente."
DDL_V11 = {
    TABELA_PARCELAMENTOS: """
CREATE TABLE parcelamentos (
    serie_id INTEGER PRIMARY KEY REFERENCES series_recorrencia(id),
    quantidade_original INTEGER NOT NULL CHECK (quantidade_original BETWEEN 2 AND 36),
    valor_total_original_centavos INTEGER NOT NULL CHECK (valor_total_original_centavos > 0),
    criado_em TEXT NOT NULL
)
""",
    TABELA_SERIES_VARIAVEIS: """
CREATE TABLE series_valor_variavel (
    serie_id INTEGER PRIMARY KEY REFERENCES series_recorrencia(id),
    definido_em TEXT NOT NULL
)
""",
    TABELA_VALOR_PENDENTE: """
CREATE TABLE ocorrencias_valor_pendente (
    conta_id INTEGER PRIMARY KEY REFERENCES contas(id),
    definido_em TEXT NOT NULL
)
""",
}
DDL_GATILHO_PENDENTE = f"""
CREATE TRIGGER {GATILHO_PENDENTE_SEM_PAGAMENTOS} BEFORE INSERT ON ocorrencias_valor_pendente
WHEN EXISTS (SELECT 1 FROM pp_pagamentos WHERE conta_id = NEW.conta_id)
BEGIN SELECT RAISE(ABORT, '{MENSAGEM_PENDENTE_COM_PAGAMENTOS}'); END
"""
# Objetos esperados por tabela da v11: {(tipo, nome): ddl}.
OBJETOS_V11 = {
    TABELA_PARCELAMENTOS: {("table", TABELA_PARCELAMENTOS): DDL_V11[TABELA_PARCELAMENTOS]},
    TABELA_SERIES_VARIAVEIS: {("table", TABELA_SERIES_VARIAVEIS): DDL_V11[TABELA_SERIES_VARIAVEIS]},
    TABELA_VALOR_PENDENTE: {("table", TABELA_VALOR_PENDENTE): DDL_V11[TABELA_VALOR_PENDENTE],
                            ("trigger", GATILHO_PENDENTE_SEM_PAGAMENTOS): DDL_GATILHO_PENDENTE},
}
# Chaves estrangeiras esperadas: (tabela referida, coluna, coluna referida).
CHAVES_V11 = {
    TABELA_PARCELAMENTOS: [("series_recorrencia", "serie_id", "id")],
    TABELA_SERIES_VARIAVEIS: [("series_recorrencia", "serie_id", "id")],
    TABELA_VALOR_PENDENTE: [("contas", "conta_id", "id")],
}


def _criar_tabelas_v11(cursor):
    for ddl in DDL_V11.values():
        cursor.execute(ddl)
    cursor.execute(DDL_GATILHO_PENDENTE)


def _estado_tabela_v11(cursor, tabela):
    """'ausente', 'valida' ou 'incompativel': DDL exato (sem diferença de
    espaçamento), só os objetos esperados (sem índices ou gatilhos a mais) e as
    chaves estrangeiras esperadas."""
    cursor.execute("SELECT type, name, sql FROM sqlite_master WHERE tbl_name = ? OR name = ?", (tabela, tabela))
    objetos = cursor.fetchall()
    if not objetos:
        return "ausente"
    encontrados = {(tipo, nome): _normalizar_ddl(sql or "") for tipo, nome, sql in objetos}
    esperados = {chave: _normalizar_ddl(ddl) for chave, ddl in OBJETOS_V11[tabela].items()}
    if encontrados != esperados:
        return "incompativel"
    cursor.execute(f"PRAGMA foreign_key_list({tabela})")
    if [tuple(linha[2:5]) for linha in cursor.fetchall()] != CHAVES_V11[tabela]:
        return "incompativel"
    return "valida"


def _estados_v11(cursor):
    return {tabela: _estado_tabela_v11(cursor, tabela) for tabela in DDL_V11}


def _dados_v11_invalidos(cursor):
    """Linhas que contrariam as regras da v11 (as referências inexistentes aparecem
    em `PRAGMA foreign_key_check`): tipos e formatos; parcelamento só em série
    mensal com término; série não pode ser parcelada e variável ao mesmo tempo;
    ocorrência pendente só em série variável, com o marcador interno 0, sem
    quitação e sem registros de pagamento."""
    consultas = (
        f"""SELECT COUNT(*) FROM {TABELA_PARCELAMENTOS}
            WHERE typeof(serie_id) != 'integer' OR typeof(quantidade_original) != 'integer'
               OR typeof(valor_total_original_centavos) != 'integer'
               OR typeof(criado_em) != 'text' OR length(criado_em) < 10""",
        f"""SELECT COUNT(*) FROM {TABELA_PARCELAMENTOS} p JOIN series_recorrencia s ON s.id = p.serie_id
            WHERE s.frequencia != 'mensal' OR s.data_termino IS NULL""",
        f"""SELECT COUNT(*) FROM {TABELA_SERIES_VARIAVEIS}
            WHERE typeof(serie_id) != 'integer' OR typeof(definido_em) != 'text' OR length(definido_em) < 10
               OR serie_id IN (SELECT serie_id FROM {TABELA_PARCELAMENTOS})""",
        f"""SELECT COUNT(*) FROM {TABELA_VALOR_PENDENTE} v LEFT JOIN contas c ON c.id = v.conta_id
            WHERE typeof(v.conta_id) != 'integer' OR typeof(v.definido_em) != 'text' OR length(v.definido_em) < 10
               OR c.id IS NULL OR c.serie_id IS NULL
               OR c.serie_id NOT IN (SELECT serie_id FROM {TABELA_SERIES_VARIAVEIS})
               OR c.valor != 0 OR c.status != 'pendente' OR c.data_pagamento IS NOT NULL
               OR EXISTS (SELECT 1 FROM {TABELA_PAGAMENTOS} p WHERE p.conta_id = v.conta_id)""",
    )
    return sum(cursor.execute(sql).fetchone()[0] for sql in consultas)


def _verificar_schema_v11(cursor, versao_esperada=VERSAO_SCHEMA_V11):
    """Checagens da v10 (com user_version `versao_esperada`) + as três tabelas da
    v11 exatas, o gatilho e os dados dentro das regras."""
    resultado = _verificar_schema_v10(cursor, versao_esperada=versao_esperada)
    resultado["tabelas_v11"] = _estados_v11(cursor)
    validas = all(estado == "valida" for estado in resultado["tabelas_v11"].values())
    # As regras dos dados da v11 consultam `pp_pagamentos`: só com ela válida (senão, banco inválido sem erro).
    consultaveis = validas and resultado["tabela_pagamentos"] == "valida"
    resultado["dados_v11_invalidos"] = _dados_v11_invalidos(cursor) if consultaveis else None
    resultado["ok"] = resultado["ok"] and validas and resultado["dados_v11_invalidos"] == 0
    return resultado


def _dados_v10(cursor):
    """Dados v9 + registros de pagamento (preservados pela migração v11)."""
    dados = _dados_v9(cursor)
    cursor.execute(f"SELECT * FROM {TABELA_PAGAMENTOS} ORDER BY id")
    dados[TABELA_PAGAMENTOS] = cursor.fetchall()
    return dados


def migrar_schema_v11(caminho_banco=None):
    """
    Migração v10 -> v11 (Sino 6.12). Aditiva: cria `parcelamentos`,
    `series_valor_variavel`, `ocorrencias_valor_pendente` e o gatilho que impede
    marcar como pendente uma ocorrência com registros de pagamento. Nenhuma
    conta, série ou pagamento muda; todas as recorrências continuam Fixas.

    Mesmo roteiro da v10, tudo dentro de `BEGIN IMMEDIATE`. Antes de qualquer
    escrita e sem backup:
      * `user_version` não suportada (VersaoDeBancoNaoSuportadaError) ou anterior
        à 10 (SchemaV11IncompativelError -- a v10 vem antes);
      * banco v11: as três tabelas exatas e com dados válidos; senão
        SchemaV11IncompativelError. Íntegro: {"executado": False, "motivo": "já migrado"};
      * banco v10: qualquer tabela da v11 já existente (com qualquer definição) é
        recusada -- solução mais simples, sem reaproveitar nem apagar nada;
      * banco v10 que não passa na própria validação: BancoNaoPreparadoError.
    Depois: backup com integrity_check, criação, `user_version = 11`, validação
    (schema v11, contagens e dados v10 idênticos) e COMMIT. Qualquer falha
    reverte tudo; o backup, se já criado, permanece no disco.

    Retorna {"executado": True, "backup": caminho}.
    """
    caminho_banco = caminho_banco or NOME_DO_BANCO
    if not os.path.exists(caminho_banco):
        raise FileNotFoundError(f"Banco não encontrado: {caminho_banco}")

    conexao = sqlite3.connect(caminho_banco)
    caminho_backup = None
    try:
        conexao.isolation_level = None  # controle explícito de transação (BEGIN/COMMIT/ROLLBACK)
        cursor = conexao.cursor()
        cursor.execute("BEGIN IMMEDIATE;")

        versao = _exigir_versao_suportada(cursor)
        if versao < VERSAO_SCHEMA_V10:
            raise SchemaV11IncompativelError(
                [f"user_version {versao}: o banco precisa passar pela migração v10 antes da v11"]
            )
        estados = _estados_v11(cursor)

        if versao >= VERSAO_SCHEMA_V11:
            problemas = [f"{tabela} {estado}" for tabela, estado in estados.items() if estado != "valida"]
            if problemas:
                raise SchemaV11IncompativelError([f"banco v{versao} com " + ", ".join(problemas)])
            invalidos = _dados_v11_invalidos(cursor)
            if invalidos:
                raise SchemaV11IncompativelError([f"{invalidos} registro(s) da v11 fora das regras"])
            verificacao = _verificar_schema_v11(cursor, versao_esperada=versao)
            if not verificacao["ok"]:
                raise BancoNaoPreparadoError(verificacao)
            cursor.execute("ROLLBACK;")
            return {"executado": False, "motivo": "já migrado", "backup": None}

        existentes = [tabela for tabela, estado in estados.items() if estado != "ausente"]
        if existentes:
            raise SchemaV11IncompativelError([f"banco v{versao} já tem {', '.join(existentes)}"])
        validacao_v10 = _verificar_schema_v10(cursor)
        if not validacao_v10["ok"]:
            raise BancoNaoPreparadoError(validacao_v10)

        caminho_backup = criar_backup(caminho_banco, rotulo="v11")
        if not _verificar_integridade_backup(caminho_backup):
            raise RuntimeError(
                f"Backup pré-migração v11 falhou no integrity_check ({caminho_backup}); migração abortada."
            )

        contagens_antes = _contagens(cursor)
        dados_antes = _dados_v10(cursor)

        _criar_tabelas_v11(cursor)
        cursor.execute(f"PRAGMA user_version = {VERSAO_SCHEMA_V11};")

        verificacao = _verificar_schema_v11(cursor)
        if (not verificacao["ok"] or _contagens(cursor) != contagens_antes
                or _dados_v10(cursor) != dados_antes):
            raise RuntimeError("Validação pós-migração v11 falhou; alterações revertidas.")

        cursor.execute("COMMIT;")
    except BaseException:
        _reverter_transacao(conexao)
        raise
    finally:
        conexao.close()

    return {"executado": True, "backup": caminho_backup}


# ------------------------------------------------------------------
#  Schema v12 (F1 -- Supercontas; F1-01: a v12 é das Supercontas e os
#  Comprovantes passam à v13 ou posterior). Migração ADITIVA, no padrão da
#  v11: cinco tabelas novas, índices e gatilhos só delas (mais um gatilho em
#  `contas` que impede uma fatura ou compra única de virar série). Nenhuma
#  conta, série ou pagamento muda.
#
#  Exclusão explícita, como na v11 (sem ON DELETE CASCADE): quem exclui
#  contas, séries, pagamentos, categorias ou usuários apaga antes os vínculos
#  da F1, na mesma transação (`_apagar_complementos_*`, `_apagar_pagamentos`,
#  `excluir_categoria`, `excluir_usuario`); a validação acusa órfãos.
# ------------------------------------------------------------------
TABELA_F1_SUPERCONTAS = "f1_supercontas"
TABELA_F1_FATURAS = "f1_faturas"
TABELA_F1_LANCAMENTOS = "f1_lancamentos"
TABELA_F1_LANCAMENTOS_SERIES = "f1_lancamentos_series"
TABELA_F1_PAGAMENTOS_DESCRICAO = "f1_pagamentos_descricao"
MENSAGEM_F1_DOIS_NIVEIS = "F1: uma compra não pode virar superconta, nem uma fatura ser compra de outra."
MENSAGEM_F1_SEM_RECORRENCIA = "F1: faturas e compras únicas não podem virar recorrentes."
MENSAGEM_F1_FIXO = "F1: um lançamento ou fatura não muda de superconta."
DDL_V12 = {
    TABELA_F1_SUPERCONTAS: """
CREATE TABLE f1_supercontas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    nome TEXT NOT NULL,
    dia_vencimento INTEGER NOT NULL CHECK (dia_vencimento BETWEEN 1 AND 31),
    categoria_id INTEGER REFERENCES categorias(id),
    descricao TEXT
)
""",
    TABELA_F1_FATURAS: """
CREATE TABLE f1_faturas (
    conta_id INTEGER PRIMARY KEY REFERENCES contas(id),
    superconta_id INTEGER NOT NULL REFERENCES f1_supercontas(id),
    competencia TEXT NOT NULL,
    total_informado REAL,
    UNIQUE (superconta_id, competencia)
)
""",
    TABELA_F1_LANCAMENTOS: """
CREATE TABLE f1_lancamentos (
    conta_id INTEGER PRIMARY KEY REFERENCES contas(id),
    superconta_id INTEGER NOT NULL REFERENCES f1_supercontas(id),
    nao_detalhado INTEGER NOT NULL DEFAULT 0 CHECK (nao_detalhado IN (0, 1)),
    data_compra TEXT
)
""",
    TABELA_F1_LANCAMENTOS_SERIES: """
CREATE TABLE f1_lancamentos_series (
    serie_id INTEGER PRIMARY KEY REFERENCES series_recorrencia(id),
    superconta_id INTEGER NOT NULL REFERENCES f1_supercontas(id),
    nao_detalhado INTEGER NOT NULL DEFAULT 0 CHECK (nao_detalhado IN (0, 1)),
    data_compra TEXT
)
""",
    TABELA_F1_PAGAMENTOS_DESCRICAO: """
CREATE TABLE f1_pagamentos_descricao (
    pagamento_id INTEGER PRIMARY KEY REFERENCES pp_pagamentos(id),
    descricao TEXT NOT NULL CHECK (length(descricao) BETWEEN 1 AND 120)
)
""",
}
INDICES_V12 = {
    TABELA_F1_FATURAS: ("f1_idx_faturas_superconta",
                        "CREATE INDEX f1_idx_faturas_superconta ON f1_faturas(superconta_id)"),
    TABELA_F1_LANCAMENTOS: ("f1_idx_lancamentos_superconta",
                            "CREATE INDEX f1_idx_lancamentos_superconta ON f1_lancamentos(superconta_id)"),
    TABELA_F1_LANCAMENTOS_SERIES: (
        "f1_idx_lancamentos_series_superconta",
        "CREATE INDEX f1_idx_lancamentos_series_superconta ON f1_lancamentos_series(superconta_id)"),
}
# Hierarquia de dois níveis e vínculos fixos, garantidos também no banco.
GATILHOS_V12 = {
    TABELA_F1_FATURAS: {
        "f1_fatura_nao_e_compra": f"""
CREATE TRIGGER f1_fatura_nao_e_compra BEFORE INSERT ON f1_faturas
WHEN NEW.conta_id IN (SELECT conta_id FROM f1_lancamentos)
  OR (SELECT serie_id FROM contas WHERE id = NEW.conta_id) IS NOT NULL
BEGIN SELECT RAISE(ABORT, '{MENSAGEM_F1_DOIS_NIVEIS}'); END
""",
        "f1_fatura_fixa": f"""
CREATE TRIGGER f1_fatura_fixa BEFORE UPDATE OF conta_id, superconta_id, competencia ON f1_faturas
BEGIN SELECT RAISE(ABORT, '{MENSAGEM_F1_FIXO}'); END
""",
    },
    TABELA_F1_LANCAMENTOS: {
        "f1_compra_nao_e_fatura": f"""
CREATE TRIGGER f1_compra_nao_e_fatura BEFORE INSERT ON f1_lancamentos
WHEN NEW.conta_id IN (SELECT conta_id FROM f1_faturas)
BEGIN SELECT RAISE(ABORT, '{MENSAGEM_F1_DOIS_NIVEIS}'); END
""",
        "f1_compra_unica_sem_serie": f"""
CREATE TRIGGER f1_compra_unica_sem_serie BEFORE INSERT ON f1_lancamentos
WHEN (SELECT serie_id FROM contas WHERE id = NEW.conta_id) IS NOT NULL
BEGIN SELECT RAISE(ABORT, '{MENSAGEM_F1_SEM_RECORRENCIA}'); END
""",
        "f1_compra_fixa": f"""
CREATE TRIGGER f1_compra_fixa BEFORE UPDATE OF conta_id, superconta_id ON f1_lancamentos
BEGIN SELECT RAISE(ABORT, '{MENSAGEM_F1_FIXO}'); END
""",
    },
    TABELA_F1_LANCAMENTOS_SERIES: {
        "f1_serie_sem_fatura": f"""
CREATE TRIGGER f1_serie_sem_fatura BEFORE INSERT ON f1_lancamentos_series
WHEN EXISTS (SELECT 1 FROM contas c JOIN f1_faturas ff ON ff.conta_id = c.id WHERE c.serie_id = NEW.serie_id)
BEGIN SELECT RAISE(ABORT, '{MENSAGEM_F1_DOIS_NIVEIS}'); END
""",
        "f1_serie_fixa": f"""
CREATE TRIGGER f1_serie_fixa BEFORE UPDATE OF serie_id, superconta_id ON f1_lancamentos_series
BEGIN SELECT RAISE(ABORT, '{MENSAGEM_F1_FIXO}'); END
""",
    },
}
# Único objeto da v12 sobre uma tabela que não é da F1 (tbl_name = contas).
GATILHO_F1_CONTAS = "f1_sem_serie_em_fatura_ou_compra_unica"
DDL_GATILHO_F1_CONTAS = f"""
CREATE TRIGGER {GATILHO_F1_CONTAS} BEFORE UPDATE OF serie_id ON contas
WHEN NEW.serie_id IS NOT NULL
  AND (NEW.id IN (SELECT conta_id FROM f1_faturas) OR NEW.id IN (SELECT conta_id FROM f1_lancamentos))
BEGIN SELECT RAISE(ABORT, '{MENSAGEM_F1_SEM_RECORRENCIA}'); END
"""
OBJETOS_V12 = {}
for _tabela, _ddl in DDL_V12.items():
    OBJETOS_V12[_tabela] = {("table", _tabela): _ddl}
    if _tabela in INDICES_V12:
        _nome, _ddl_indice = INDICES_V12[_tabela]
        OBJETOS_V12[_tabela][("index", _nome)] = _ddl_indice
    for _nome, _ddl_gatilho in GATILHOS_V12.get(_tabela, {}).items():
        OBJETOS_V12[_tabela][("trigger", _nome)] = _ddl_gatilho
# UNIQUE (superconta_id, competencia) cria o índice automático do SQLite (sem SQL próprio).
OBJETOS_V12[TABELA_F1_FATURAS][("index", "sqlite_autoindex_f1_faturas_1")] = ""
CHAVES_V12 = {
    TABELA_F1_SUPERCONTAS: [("usuarios", "usuario_id", "id"), ("categorias", "categoria_id", "id")],
    TABELA_F1_FATURAS: [("contas", "conta_id", "id"), ("f1_supercontas", "superconta_id", "id")],
    TABELA_F1_LANCAMENTOS: [("contas", "conta_id", "id"), ("f1_supercontas", "superconta_id", "id")],
    TABELA_F1_LANCAMENTOS_SERIES: [("series_recorrencia", "serie_id", "id"),
                                   ("f1_supercontas", "superconta_id", "id")],
    TABELA_F1_PAGAMENTOS_DESCRICAO: [("pp_pagamentos", "pagamento_id", "id")],
}


class SchemaV12IncompativelError(RuntimeError):
    def __init__(self, problemas):
        self.problemas = problemas
        super().__init__("Banco incompatível com a migração v12 (Supercontas): " + "; ".join(problemas))


def _criar_tabelas_v12(cursor):
    for tabela, ddl in DDL_V12.items():
        cursor.execute(ddl)
        if tabela in INDICES_V12:
            cursor.execute(INDICES_V12[tabela][1])
        for ddl_gatilho in GATILHOS_V12.get(tabela, {}).values():
            cursor.execute(ddl_gatilho)
    cursor.execute(DDL_GATILHO_F1_CONTAS)


def _estado_tabela_v12(cursor, tabela, objetos_esperados=None):
    """'ausente', 'valida' ou 'incompativel' (como `_estado_tabela_v11`). `objetos_esperados`:
    OBJETOS_V12 (padrão) ou, num banco v13, OBJETOS_V12_NA_V13 (as colunas e o gatilho da v13)."""
    objetos_esperados = OBJETOS_V12 if objetos_esperados is None else objetos_esperados
    cursor.execute("SELECT type, name, sql FROM sqlite_master WHERE tbl_name = ? OR name = ?", (tabela, tabela))
    objetos = cursor.fetchall()
    if not objetos:
        return "ausente"
    encontrados = {(tipo, nome): _normalizar_ddl(sql or "") for tipo, nome, sql in objetos}
    esperados = {chave: _normalizar_ddl(ddl) for chave, ddl in objetos_esperados[tabela].items()}
    if encontrados != esperados:
        return "incompativel"
    cursor.execute(f"PRAGMA foreign_key_list({tabela})")
    if sorted(tuple(linha[2:5]) for linha in cursor.fetchall()) != sorted(CHAVES_V12[tabela]):
        return "incompativel"
    return "valida"


def _estado_gatilho_f1_contas(cursor):
    linha = cursor.execute("SELECT type, tbl_name, sql FROM sqlite_master WHERE name = ?",
                           (GATILHO_F1_CONTAS,)).fetchone()
    if linha is None:
        return "ausente"
    if (linha[0], linha[1]) != ("trigger", "contas") or _normalizar_ddl(linha[2] or "") != _normalizar_ddl(
            DDL_GATILHO_F1_CONTAS):
        return "incompativel"
    return "valida"


def _estados_v12(cursor, versao=None):
    """Estados dos objetos da v12. `versao` (padrão: o user_version do banco): a partir da 13, as
    tabelas da v12 são esperadas com as colunas e o gatilho da v13 (ALTER TABLE muda o DDL gravado)."""
    if versao is None:
        versao = cursor.execute("PRAGMA user_version").fetchone()[0]
    objetos = (OBJETOS_V12_NA_V14 if versao >= VERSAO_SCHEMA_V14 else
               OBJETOS_V12_NA_V13 if versao >= VERSAO_SCHEMA_V13 else OBJETOS_V12)
    estados = {tabela: _estado_tabela_v12(cursor, tabela, objetos) for tabela in DDL_V12}
    estados[GATILHO_F1_CONTAS] = _estado_gatilho_f1_contas(cursor)
    return estados


def _dados_v12_invalidos(cursor):
    """Linhas que contrariam as regras da v12 (referências inexistentes aparecem em
    `PRAGMA foreign_key_check`): competência AAAA-MM; uma linha de `contas` é fatura OU
    compra, de um único usuário (o da superconta); fatura e compra única sem série; série
    de compra sem fatura; vínculos órfãos (conta, série ou pagamento inexistente)."""
    consultas = (
        """SELECT COUNT(*) FROM f1_faturas
           WHERE typeof(competencia) != 'text' OR competencia NOT GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]'
              OR substr(competencia, 6, 2) NOT BETWEEN '01' AND '12'
              OR (total_informado IS NOT NULL AND typeof(total_informado) NOT IN ('real', 'integer'))""",
        """SELECT COUNT(*) FROM f1_faturas f LEFT JOIN contas c ON c.id = f.conta_id
           LEFT JOIN f1_supercontas s ON s.id = f.superconta_id
           WHERE c.id IS NULL OR s.id IS NULL OR c.serie_id IS NOT NULL OR c.usuario_id != s.usuario_id
              OR f.conta_id IN (SELECT conta_id FROM f1_lancamentos)""",
        """SELECT COUNT(*) FROM f1_lancamentos l LEFT JOIN contas c ON c.id = l.conta_id
           LEFT JOIN f1_supercontas s ON s.id = l.superconta_id
           WHERE c.id IS NULL OR s.id IS NULL OR c.serie_id IS NOT NULL OR c.usuario_id != s.usuario_id""",
        """SELECT COUNT(*) FROM f1_lancamentos_series ls LEFT JOIN series_recorrencia sr ON sr.id = ls.serie_id
           LEFT JOIN f1_supercontas s ON s.id = ls.superconta_id
           WHERE sr.id IS NULL OR s.id IS NULL OR sr.usuario_id != s.usuario_id
              OR EXISTS (SELECT 1 FROM contas c JOIN f1_faturas f ON f.conta_id = c.id WHERE c.serie_id = ls.serie_id)""",
        f"""SELECT COUNT(*) FROM f1_pagamentos_descricao d LEFT JOIN {TABELA_PAGAMENTOS} p ON p.id = d.pagamento_id
           WHERE p.id IS NULL OR typeof(d.descricao) != 'text'""",
    )
    return sum(cursor.execute(sql).fetchone()[0] for sql in consultas)


def _verificar_schema_v12(cursor, versao_esperada=VERSAO_SCHEMA_V12):
    """Checagens da v11 (com user_version `versao_esperada`) + as tabelas da v12
    exatas (com índices e gatilhos), o gatilho em `contas` e os dados dentro das regras."""
    resultado = _verificar_schema_v11(cursor, versao_esperada=versao_esperada)
    resultado["tabelas_v12"] = _estados_v12(cursor, versao_esperada)
    validas = all(estado == "valida" for estado in resultado["tabelas_v12"].values())
    consultaveis = validas and resultado["tabela_pagamentos"] == "valida"
    resultado["dados_v12_invalidos"] = _dados_v12_invalidos(cursor) if consultaveis else None
    resultado["ok"] = resultado["ok"] and validas and resultado["dados_v12_invalidos"] == 0
    return resultado


def _dados_v11(cursor):
    """Dados v10 + as três tabelas da v11 (preservados pela migração v12)."""
    dados = _dados_v10(cursor)
    for tabela in DDL_V11:
        cursor.execute(f"SELECT * FROM {tabela} ORDER BY 1")
        dados[tabela] = cursor.fetchall()
    return dados


def migrar_schema_v12(caminho_banco=None):
    """
    Migração v11 -> v12 (F1, Supercontas). Aditiva: cria as cinco tabelas da F1, os
    índices e os gatilhos delas. Nenhuma conta, série, parcelamento ou pagamento muda.

    Mesmo roteiro da v11, tudo dentro de `BEGIN IMMEDIATE`. Antes de qualquer escrita e
    sem backup:
      * `user_version` não suportada (VersaoDeBancoNaoSuportadaError) ou anterior à 11
        (SchemaV12IncompativelError -- a v11 vem antes);
      * banco v12: as tabelas exatas e com dados válidos; senão SchemaV12IncompativelError.
        Íntegro: {"executado": False, "motivo": "já migrado"};
      * banco v11: qualquer objeto da v12 já existente (com qualquer definição) é recusado
        -- inclusive tabelas `f1_*` de protótipos, sem reaproveitar nem apagar nada;
      * banco v11 que não passa na própria validação: BancoNaoPreparadoError.
    Depois: backup com integrity_check, criação, `user_version = 12`, validação (schema v12,
    contagens e dados v11 idênticos) e COMMIT. Qualquer falha reverte tudo; o backup, se já
    criado, permanece no disco. Retorna {"executado": True, "backup": caminho}.
    """
    caminho_banco = caminho_banco or NOME_DO_BANCO
    if not os.path.exists(caminho_banco):
        raise FileNotFoundError(f"Banco não encontrado: {caminho_banco}")

    conexao = sqlite3.connect(caminho_banco)
    caminho_backup = None
    try:
        conexao.isolation_level = None
        cursor = conexao.cursor()
        cursor.execute("BEGIN IMMEDIATE;")

        versao = _exigir_versao_suportada(cursor)
        if versao < VERSAO_SCHEMA_V11:
            raise SchemaV12IncompativelError(
                [f"user_version {versao}: o banco precisa passar pela migração v11 antes da v12"])
        estados = _estados_v12(cursor, versao)

        if versao >= VERSAO_SCHEMA_V12:
            problemas = [f"{nome} {estado}" for nome, estado in estados.items() if estado != "valida"]
            if problemas:
                raise SchemaV12IncompativelError([f"banco v{versao} com " + ", ".join(problemas)])
            invalidos = _dados_v12_invalidos(cursor)
            if invalidos:
                raise SchemaV12IncompativelError([f"{invalidos} registro(s) da v12 fora das regras"])
            verificacao = _verificar_schema_v12(cursor, versao_esperada=versao)
            if not verificacao["ok"]:
                raise BancoNaoPreparadoError(verificacao)
            cursor.execute("ROLLBACK;")
            return {"executado": False, "motivo": "já migrado", "backup": None}

        existentes = [nome for nome, estado in estados.items() if estado != "ausente"]
        outros = cursor.execute(
            "SELECT name FROM sqlite_master WHERE name LIKE 'f1\\_%' ESCAPE '\\' ORDER BY name").fetchall()
        existentes += [nome for (nome,) in outros if nome not in existentes]
        if existentes:
            raise SchemaV12IncompativelError([f"banco v{versao} já tem {', '.join(existentes)}"])
        validacao_v11 = _verificar_schema_v11(cursor)
        if not validacao_v11["ok"]:
            raise BancoNaoPreparadoError(validacao_v11)

        caminho_backup = criar_backup(caminho_banco, rotulo="v12")
        if not _verificar_integridade_backup(caminho_backup):
            raise RuntimeError(
                f"Backup pré-migração v12 falhou no integrity_check ({caminho_backup}); migração abortada.")

        contagens_antes = _contagens(cursor)
        dados_antes = _dados_v11(cursor)

        _criar_tabelas_v12(cursor)
        cursor.execute(f"PRAGMA user_version = {VERSAO_SCHEMA_V12};")

        verificacao = _verificar_schema_v12(cursor)
        if (not verificacao["ok"] or _contagens(cursor) != contagens_antes
                or _dados_v11(cursor) != dados_antes):
            raise RuntimeError("Validação pós-migração v12 falhou; alterações revertidas.")

        cursor.execute("COMMIT;")
    except BaseException:
        _reverter_transacao(conexao)
        raise
    finally:
        conexao.close()

    return {"executado": True, "backup": caminho_backup}


# ------------------------------------------------------------------
#  Schema v13 (F1 À Vista, E1 de 25/11/2026). Migração ADITIVA, no padrão da
#  v11/v12, sem reconstruir tabelas (só ALTER TABLE ADD COLUMN e objetos novos):
#    * f1_supercontas: `modalidade` ('credito' | 'avista'; as existentes ficam
#      'credito'), `competencia_inicial` (permanência; preenchida com a primeira
#      competência conhecida da superconta) e `competencia_final` (encerramento
#      por "Este mês em diante"; vazia = ativa);
#    * f1_lancamentos: `forma_pagamento` ('debito' | 'pix' | 'dinheiro'; só nas
#      compras à vista);
#    * categorias: `chave` ('cartao_credito' | 'compras_avista': categorias padrão
#      das agrupadoras; vazia nas demais) e o índice que a torna única por usuário;
#    * f1_competencias_excluidas: competências explicitamente excluídas por
#      "Somente este mês" (D01);
#    * gatilho que impede mudar a modalidade depois da criação.
#  Só a estrutura: categorias padrão, permanência, exclusões e À Vista são das
#  etapas seguintes (E2-E5); nesta etapa todas as colunas novas ficam no valor
#  padrão, salvo `competencia_inicial`. Exclusão explícita (sem ON DELETE
#  CASCADE): quem exclui supercontas apaga antes as competências excluídas delas.
# ------------------------------------------------------------------
TABELA_F1_COMPETENCIAS_EXCLUIDAS = "f1_competencias_excluidas"
MODALIDADES_SUPERCONTA = ("credito", "avista")
FORMAS_PAGAMENTO = ("debito", "pix", "dinheiro")
CHAVES_CATEGORIAS_PADRAO = ("cartao_credito", "compras_avista")
MENSAGEM_F1_MODALIDADE_FIXA = "F1: a modalidade de uma superconta não muda depois da criação."
# Colunas acrescentadas, na ordem do ALTER TABLE: (tabela, coluna, definição, (tipo, notnull, default)).
COLUNAS_V13 = (
    (TABELA_F1_SUPERCONTAS, "modalidade",
     "TEXT NOT NULL DEFAULT 'credito' CHECK (modalidade IN ('credito', 'avista'))", ("TEXT", 1, "'credito'")),
    (TABELA_F1_SUPERCONTAS, "competencia_inicial", "TEXT", ("TEXT", 0, None)),
    (TABELA_F1_SUPERCONTAS, "competencia_final", "TEXT", ("TEXT", 0, None)),
    (TABELA_F1_LANCAMENTOS, "forma_pagamento",
     "TEXT CHECK (forma_pagamento IN ('debito', 'pix', 'dinheiro'))", ("TEXT", 0, None)),
    ("categorias", "chave", "TEXT CHECK (chave IN ('cartao_credito', 'compras_avista'))", ("TEXT", 0, None)),
)
# Colunas da v13 em tabelas da v5: aceitas por `_divergencias_schema_v5` só num banco v13 ou maior.
COLUNAS_V13_CONHECIDAS = tuple(coluna for coluna in COLUNAS_V13 if coluna[0] in COLUNAS_V5)
INDICE_CATEGORIAS_CHAVE = "idx_categorias_chave"
DDL_INDICE_CATEGORIAS_CHAVE = (f"CREATE UNIQUE INDEX {INDICE_CATEGORIAS_CHAVE} ON categorias(usuario_id, chave) "
                               "WHERE chave IS NOT NULL")
DDL_F1_COMPETENCIAS_EXCLUIDAS = """
CREATE TABLE f1_competencias_excluidas (
    superconta_id INTEGER NOT NULL REFERENCES f1_supercontas(id),
    competencia TEXT NOT NULL,
    PRIMARY KEY (superconta_id, competencia)
)
"""
OBJETOS_F1_COMPETENCIAS_EXCLUIDAS = {
    ("table", TABELA_F1_COMPETENCIAS_EXCLUIDAS): DDL_F1_COMPETENCIAS_EXCLUIDAS,
    # PRIMARY KEY composta: índice automático do SQLite (sem SQL próprio).
    ("index", "sqlite_autoindex_f1_competencias_excluidas_1"): "",
}
CHAVES_F1_COMPETENCIAS_EXCLUIDAS = [("f1_supercontas", "superconta_id", "id")]
GATILHO_F1_MODALIDADE = "f1_modalidade_fixa"
DDL_GATILHO_F1_MODALIDADE = f"""
CREATE TRIGGER {GATILHO_F1_MODALIDADE} BEFORE UPDATE OF modalidade ON f1_supercontas
WHEN NEW.modalidade IS NOT OLD.modalidade
BEGIN SELECT RAISE(ABORT, '{MENSAGEM_F1_MODALIDADE_FIXA}'); END
"""
# Colunas das tabelas da v12 (os dados preservados pela migração v13, sem as colunas novas).
COLUNAS_TABELAS_V12 = {
    TABELA_F1_SUPERCONTAS: ("id", "usuario_id", "nome", "dia_vencimento", "categoria_id", "descricao"),
    TABELA_F1_FATURAS: ("conta_id", "superconta_id", "competencia", "total_informado"),
    TABELA_F1_LANCAMENTOS: ("conta_id", "superconta_id", "nao_detalhado", "data_compra"),
    TABELA_F1_LANCAMENTOS_SERIES: ("serie_id", "superconta_id", "nao_detalhado", "data_compra"),
    TABELA_F1_PAGAMENTOS_DESCRICAO: ("pagamento_id", "descricao"),
}


def _ddl_com_colunas_v13(ddl, tabela):
    """O DDL que o SQLite grava depois de ALTER TABLE ADD COLUMN: o texto original sem o ")" final,
    mais ", <coluna> <definição>" de cada coluna acrescentada e o ")" de volta (comparado sem
    diferenças de espaçamento, por `_normalizar_ddl`)."""
    base = ddl.rstrip()
    if not base.endswith(")"):
        raise ValueError(f"DDL inesperado para {tabela}")
    acrescimos = "".join(f", {coluna} {definicao}" for t, coluna, definicao, _ in COLUNAS_V13 if t == tabela)
    return base[:-1] + acrescimos + ")"


# Num banco v13, as tabelas da v12 alteradas têm o DDL com as colunas novas; f1_supercontas
# também tem o gatilho da modalidade. As demais tabelas da v12 não mudam.
OBJETOS_V12_NA_V13 = {tabela: dict(objetos) for tabela, objetos in OBJETOS_V12.items()}
for _tabela in (TABELA_F1_SUPERCONTAS, TABELA_F1_LANCAMENTOS):
    OBJETOS_V12_NA_V13[_tabela][("table", _tabela)] = _ddl_com_colunas_v13(DDL_V12[_tabela], _tabela)
OBJETOS_V12_NA_V13[TABELA_F1_SUPERCONTAS][("trigger", GATILHO_F1_MODALIDADE)] = DDL_GATILHO_F1_MODALIDADE


class SchemaV13IncompativelError(RuntimeError):
    def __init__(self, problemas):
        self.problemas = problemas
        super().__init__("Banco incompatível com a migração v13 (F1 À Vista): " + "; ".join(problemas))


def _aplicar_v13(cursor):
    """Os objetos da v13, no cursor de quem chama (banco novo ou migração): as cinco colunas, o
    índice das chaves de categoria, a tabela das competências excluídas e o gatilho da modalidade."""
    for tabela, coluna, definicao, _ in COLUNAS_V13:
        cursor.execute(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {definicao}")
    cursor.execute(DDL_INDICE_CATEGORIAS_CHAVE)
    cursor.execute(DDL_F1_COMPETENCIAS_EXCLUIDAS)
    cursor.execute(DDL_GATILHO_F1_MODALIDADE)


def _estado_categorias_chave(cursor):
    """'ausente', 'valida' ou 'incompativel': a coluna com o tipo esperado e, no DDL gravado de
    `categorias`, a definição completa (com o CHECK) uma única vez. O ALTER TABLE a grava depois da
    última coluna -- antes das restrições de tabela (FOREIGN KEY) quando houver --, e o texto anterior
    de `categorias` varia entre bancos criados por versões diferentes."""
    _, coluna, definicao, esperado = next(c for c in COLUNAS_V13 if c[0] == "categorias")
    estado = _estado_coluna_v6(cursor, "categorias", coluna, esperado)
    if estado != "valida":
        return estado
    sql = cursor.execute("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'categorias'").fetchone()[0]
    return "valida" if _normalizar_ddl(sql).count(_normalizar_ddl(f", {coluna} {definicao}")) == 1 else "incompativel"


def _estado_indice_categorias_chave(cursor):
    """'ausente', 'valida' ou 'incompativel': índice único e parcial de `categorias`, DDL exato."""
    linha = cursor.execute("SELECT type, tbl_name, sql FROM sqlite_master WHERE name = ?",
                           (INDICE_CATEGORIAS_CHAVE,)).fetchone()
    if linha is None:
        return "ausente"
    if (linha[0], linha[1]) != ("index", "categorias") or _normalizar_ddl(linha[2]) != _normalizar_ddl(
            DDL_INDICE_CATEGORIAS_CHAVE):
        return "incompativel"
    return "valida"


def _estado_competencias_excluidas(cursor):
    """'ausente', 'valida' ou 'incompativel': DDL exato, só o índice da chave primária (nenhum
    índice ou gatilho a mais) e a chave estrangeira esperada."""
    tabela = TABELA_F1_COMPETENCIAS_EXCLUIDAS
    objetos = cursor.execute("SELECT type, name, sql FROM sqlite_master WHERE tbl_name = ? OR name = ?",
                             (tabela, tabela)).fetchall()
    if not objetos:
        return "ausente"
    encontrados = {(tipo, nome): _normalizar_ddl(sql or "") for tipo, nome, sql in objetos}
    esperados = {chave: _normalizar_ddl(ddl) for chave, ddl in OBJETOS_F1_COMPETENCIAS_EXCLUIDAS.items()}
    if encontrados != esperados:
        return "incompativel"
    cursor.execute(f"PRAGMA foreign_key_list({tabela})")
    if sorted(tuple(linha[2:5]) for linha in cursor.fetchall()) != CHAVES_F1_COMPETENCIAS_EXCLUIDAS:
        return "incompativel"
    return "valida"


def _estados_v13(cursor):
    """Objetos próprios da v13. O DDL das tabelas da v12 alteradas (com os CHECKs das colunas novas)
    e o gatilho da modalidade são conferidos com as tabelas da v12 (`_estados_v12` na versão 13)."""
    estados = {f"{tabela}.{coluna}": _estado_coluna_v6(cursor, tabela, coluna, esperado)
               for tabela, coluna, _, esperado in COLUNAS_V13 if tabela != "categorias"}
    estados["categorias.chave"] = _estado_categorias_chave(cursor)
    estados[INDICE_CATEGORIAS_CHAVE] = _estado_indice_categorias_chave(cursor)
    estados[TABELA_F1_COMPETENCIAS_EXCLUIDAS] = _estado_competencias_excluidas(cursor)
    return estados


def _nao_e_competencia(coluna):
    """Condição SQL: `coluna` não é uma competência AAAA-MM (inclusive NULL)."""
    return (f"(typeof({coluna}) != 'text' OR {coluna} NOT GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]' "
            f"OR substr({coluna}, 6, 2) NOT BETWEEN '01' AND '12')")


def _dados_v13_invalidos(cursor):
    """Linhas que contrariam as regras estruturais da v13 (os valores de modalidade, forma de
    pagamento e chave são limitados pelos CHECKs; a unicidade da chave, pelo índice):
    competência inicial obrigatória (AAAA-MM); final vazia ou AAAA-MM posterior à inicial; forma
    de pagamento só em compra de superconta à vista; competência excluída AAAA-MM, de superconta
    existente e dentro do período dela (da inicial até antes da final); E3: faturas também dentro
    do período."""
    consultas = (
        f"""SELECT COUNT(*) FROM f1_supercontas
            WHERE {_nao_e_competencia('competencia_inicial')}
               OR (competencia_final IS NOT NULL
                   AND ({_nao_e_competencia('competencia_final')} OR competencia_final <= competencia_inicial))""",
        """SELECT COUNT(*) FROM f1_lancamentos l JOIN f1_supercontas s ON s.id = l.superconta_id
           WHERE l.forma_pagamento IS NOT NULL AND s.modalidade != 'avista'""",
        f"""SELECT COUNT(*) FROM f1_competencias_excluidas e LEFT JOIN f1_supercontas s ON s.id = e.superconta_id
            WHERE s.id IS NULL OR {_nao_e_competencia('e.competencia')}
               OR e.competencia < s.competencia_inicial
               OR (s.competencia_final IS NOT NULL AND e.competencia >= s.competencia_final)""",
        # E3 (26/11/2026; ressalva 2 da E1): nenhuma fatura fora do período da superconta.
        # (Só nas supercontas com período válido: as de período inválido já contam na primeira consulta.)
        f"""SELECT COUNT(*) FROM f1_faturas f JOIN f1_supercontas s ON s.id = f.superconta_id
            WHERE NOT {_nao_e_competencia('s.competencia_inicial')}
              AND (s.competencia_final IS NULL OR (NOT {_nao_e_competencia('s.competencia_final')}
                                                   AND s.competencia_final > s.competencia_inicial))
              AND (f.competencia < s.competencia_inicial
                   OR (s.competencia_final IS NOT NULL AND f.competencia >= s.competencia_final))""",
    )
    return sum(cursor.execute(sql).fetchone()[0] for sql in consultas)


def _verificar_schema_v13(cursor, versao_esperada=VERSAO_SCHEMA_V13):
    """Checagens da v12 (com user_version `versao_esperada` e, a partir da 13, as tabelas da v12 com as
    colunas e o gatilho da v13) + os objetos próprios da v13 e os dados dentro das regras."""
    resultado = _verificar_schema_v12(cursor, versao_esperada=versao_esperada)
    resultado["objetos_v13"] = _estados_v13(cursor)
    validos = all(estado == "valida" for estado in resultado["objetos_v13"].values())
    consultaveis = validos and all(estado == "valida" for estado in resultado["tabelas_v12"].values())
    resultado["dados_v13_invalidos"] = _dados_v13_invalidos(cursor) if consultaveis else None
    resultado["ok"] = resultado["ok"] and validos and resultado["dados_v13_invalidos"] == 0
    return resultado


def _dados_v12(cursor):
    """Dados v11 + as tabelas da v12 com as colunas da v12 (preservados pela migração v13)."""
    dados = _dados_v11(cursor)
    for tabela, colunas in COLUNAS_TABELAS_V12.items():
        cursor.execute(f"SELECT {', '.join(colunas)} FROM {tabela} ORDER BY 1")
        dados[tabela] = cursor.fetchall()
    return dados


def _primeiras_competencias(cursor):
    """{superconta_id: primeira competência conhecida ou None}: a menor entre as faturas, as compras
    (avulsas e ocorrências de séries) e o início das séries de compras da superconta."""
    return dict(cursor.execute("""
        WITH competencias (superconta_id, competencia) AS (
            SELECT superconta_id, competencia FROM f1_faturas
            UNION ALL
            SELECT l.superconta_id, substr(c.data_vencimento, 1, 7)
              FROM f1_lancamentos l JOIN contas c ON c.id = l.conta_id
            UNION ALL
            SELECT ls.superconta_id, substr(c.data_vencimento, 1, 7)
              FROM f1_lancamentos_series ls JOIN contas c ON c.serie_id = ls.serie_id
            UNION ALL
            SELECT ls.superconta_id, substr(sr.data_inicio, 1, 7)
              FROM f1_lancamentos_series ls JOIN series_recorrencia sr ON sr.id = ls.serie_id
        )
        SELECT s.id, MIN(c.competencia) FROM f1_supercontas s
          LEFT JOIN competencias c ON c.superconta_id = s.id
         GROUP BY s.id ORDER BY s.id""").fetchall())


def _objetos_v13_existentes(cursor):
    """Itens da v13 já presentes num banco anterior à v13 (com qualquer definição)."""
    existentes = [f"{tabela}.{coluna}" for tabela, coluna, _, _ in COLUNAS_V13
                  if _coluna_existe(cursor, tabela, coluna)]
    for nome in (INDICE_CATEGORIAS_CHAVE, TABELA_F1_COMPETENCIAS_EXCLUIDAS, GATILHO_F1_MODALIDADE):
        if cursor.execute("SELECT 1 FROM sqlite_master WHERE name = ?", (nome,)).fetchone():
            existentes.append(nome)
    return existentes


def _v13_preenchida(cursor, primeiras):
    """Depois da migração: todas as supercontas em crédito, com a competência inicial calculada e sem
    final; nenhuma forma de pagamento, chave de categoria ou competência excluída."""
    supercontas = dict(cursor.execute(
        "SELECT id, competencia_inicial FROM f1_supercontas "
        "WHERE modalidade = 'credito' AND competencia_final IS NULL").fetchall())
    vazios = cursor.execute(
        "SELECT (SELECT COUNT(*) FROM f1_lancamentos WHERE forma_pagamento IS NOT NULL)"
        " + (SELECT COUNT(*) FROM categorias WHERE chave IS NOT NULL)"
        " + (SELECT COUNT(*) FROM f1_competencias_excluidas)").fetchone()[0]
    return supercontas == primeiras and vazios == 0


def migrar_schema_v13(caminho_banco=None):
    """
    Migração v12 -> v13 (F1 À Vista, E1). Aditiva: as cinco colunas (`f1_supercontas.modalidade`,
    `.competencia_inicial`, `.competencia_final`, `f1_lancamentos.forma_pagamento`,
    `categorias.chave`), o índice único parcial das chaves de categoria, a tabela
    `f1_competencias_excluidas` e o gatilho da modalidade. As supercontas existentes ficam em
    crédito, ativas, com a competência inicial = a primeira competência conhecida delas.
    Nenhuma conta, série, fatura, compra, pagamento ou categoria muda.

    Mesmo roteiro da v12, tudo dentro de `BEGIN IMMEDIATE`. Antes de qualquer escrita e sem backup:
      * `user_version` não suportada (VersaoDeBancoNaoSuportadaError) ou anterior à 12
        (SchemaV13IncompativelError -- a v12 vem antes);
      * banco v13: objetos exatos e dados válidos; senão SchemaV13IncompativelError (ou
        BancoNaoPreparadoError, se o problema for de versões anteriores). Íntegro:
        {"executado": False, "motivo": "já migrado"};
      * banco v12: qualquer item da v13 já existente (com qualquer definição) é recusado;
        superconta sem nenhuma fatura, compra ou série (competência inicial não inferível) também
        -- nada é presumido nem apagado;
      * banco v12 que não passa na própria validação: BancoNaoPreparadoError.
    Depois: backup com integrity_check, criação, preenchimento, `user_version = 13`, validação
    (schema v13, contagens e dados v12 idênticos, colunas novas como esperado) e COMMIT. Qualquer
    falha reverte tudo; o backup, se já criado, permanece no disco.
    Retorna {"executado": True, "backup": caminho}.
    """
    caminho_banco = caminho_banco or NOME_DO_BANCO
    if not os.path.exists(caminho_banco):
        raise FileNotFoundError(f"Banco não encontrado: {caminho_banco}")

    conexao = sqlite3.connect(caminho_banco)
    caminho_backup = None
    try:
        conexao.isolation_level = None
        cursor = conexao.cursor()
        cursor.execute("BEGIN IMMEDIATE;")

        versao = _exigir_versao_suportada(cursor)
        if versao < VERSAO_SCHEMA_V12:
            raise SchemaV13IncompativelError(
                [f"user_version {versao}: o banco precisa passar pela migração v12 antes da v13"])

        if versao >= VERSAO_SCHEMA_V13:
            verificacao = _verificar_schema_v13(cursor, versao_esperada=versao)
            problemas = [f"{nome} {estado}" for nome, estado in
                         {**verificacao["tabelas_v12"], **verificacao["objetos_v13"]}.items() if estado != "valida"]
            if problemas:
                raise SchemaV13IncompativelError([f"banco v{versao} com " + ", ".join(problemas)])
            if verificacao["dados_v13_invalidos"]:
                raise SchemaV13IncompativelError(
                    [f"{verificacao['dados_v13_invalidos']} registro(s) da v13 fora das regras"])
            if not verificacao["ok"]:
                raise BancoNaoPreparadoError(verificacao)
            cursor.execute("ROLLBACK;")
            return {"executado": False, "motivo": "já migrado", "backup": None}

        existentes = _objetos_v13_existentes(cursor)
        if existentes:
            raise SchemaV13IncompativelError([f"banco v{versao} já tem {', '.join(existentes)}"])
        validacao_v12 = _verificar_schema_v12(cursor)
        if not validacao_v12["ok"]:
            raise BancoNaoPreparadoError(validacao_v12)
        primeiras = _primeiras_competencias(cursor)
        sem_competencia = [str(superconta_id) for superconta_id, competencia in primeiras.items()
                           if competencia is None]
        if sem_competencia:
            raise SchemaV13IncompativelError(
                [f"superconta(s) {', '.join(sem_competencia)} sem fatura, compra ou série: "
                 "competência inicial não inferível"])

        caminho_backup = criar_backup(caminho_banco, rotulo="v13")
        if not _verificar_integridade_backup(caminho_backup):
            raise RuntimeError(
                f"Backup pré-migração v13 falhou no integrity_check ({caminho_backup}); migração abortada.")

        contagens_antes = _contagens(cursor)
        dados_antes = _dados_v12(cursor)

        _aplicar_v13(cursor)
        cursor.executemany("UPDATE f1_supercontas SET competencia_inicial = ? WHERE id = ?",
                           [(competencia, superconta_id) for superconta_id, competencia in primeiras.items()])
        cursor.execute(f"PRAGMA user_version = {VERSAO_SCHEMA_V13};")

        verificacao = _verificar_schema_v13(cursor)
        if (not verificacao["ok"] or _contagens(cursor) != contagens_antes
                or _dados_v12(cursor) != dados_antes or not _v13_preenchida(cursor, primeiras)):
            raise RuntimeError("Validação pós-migração v13 falhou; alterações revertidas.")

        cursor.execute("COMMIT;")
    except BaseException:
        _reverter_transacao(conexao)
        raise
    finally:
        conexao.close()

    return {"executado": True, "backup": caminho_backup}


# ------------------------------------------------------------------
#  Schema v14 (Sino 6.16): fechamento das faturas das supercontas de crédito.
#    * f1_fechamento_padroes (AC02, 11/12/2026): HISTÓRICO dos padrões de fechamento. Cada linha vale a
#      partir da competência `desde` até a linha seguinte da mesma superconta: `dia_fechamento` (1-31) e
#      `fechamento_mes_anterior` (0 = o fechamento cai no mesmo mês do vencimento; 1 = no mês anterior);
#      os dois vazios = período SEM fechamento (remoção "desta fatura em diante"). Antes da primeira
#      linha também não há fechamento (nenhuma data histórica fictícia);
#    * f1_faturas: só as EXCEÇÕES individuais. `fechamento_ajustado` = 1 marca a fatura com fechamento
#      próprio: `data_fechamento` preenchida = ajuste individual; vazia = fechamento removido só nesta
#      fatura. Sem exceção (0, data vazia), a data vem do padrão vigente na competência (calculada, não
#      gravada) -- inclusive para meses ainda sem fatura.
#  Só informação de calendário: nenhuma conta, compra, valor ou pagamento muda. Aditiva (as supercontas
#  existentes ficam sem fechamento). Exclusão explícita, como na v13 (sem ON DELETE CASCADE): quem exclui
#  supercontas apaga antes os padrões delas. Os Comprovantes, antes reservados à v14, passam à v15.
#  (O protótipo de 10-11/12 usava três colunas em f1_supercontas, nunca publicadas; os bancos fictícios
#  daquela forma são convertidos por um script do ambiente isolado, fora do aplicativo.)
# ------------------------------------------------------------------
TABELA_F1_FECHAMENTO_PADROES = "f1_fechamento_padroes"
COLUNAS_V14 = (
    (TABELA_F1_FATURAS, "data_fechamento", "TEXT", ("TEXT", 0, None)),
    (TABELA_F1_FATURAS, "fechamento_ajustado",
     "INTEGER NOT NULL DEFAULT 0 CHECK (fechamento_ajustado IN (0, 1))", ("INTEGER", 1, "0")),
)
DDL_F1_FECHAMENTO_PADROES = """
CREATE TABLE f1_fechamento_padroes (
    superconta_id INTEGER NOT NULL REFERENCES f1_supercontas(id),
    desde TEXT NOT NULL,
    dia_fechamento INTEGER CHECK (dia_fechamento BETWEEN 1 AND 31),
    fechamento_mes_anterior INTEGER CHECK (fechamento_mes_anterior IN (0, 1)),
    PRIMARY KEY (superconta_id, desde),
    CHECK ((dia_fechamento IS NULL) = (fechamento_mes_anterior IS NULL))
)
"""
OBJETOS_F1_FECHAMENTO_PADROES = {
    ("table", TABELA_F1_FECHAMENTO_PADROES): DDL_F1_FECHAMENTO_PADROES,
    ("index", "sqlite_autoindex_f1_fechamento_padroes_1"): "",
}
CHAVES_F1_FECHAMENTO_PADROES = [("f1_supercontas", "superconta_id", "id")]


def _ddl_com_colunas(ddl, tabela, colunas):
    """O DDL que o SQLite grava depois de ALTER TABLE ADD COLUMN: as definições novas entram depois da
    última coluna -- antes das restrições de tabela (UNIQUE, PRIMARY KEY, FOREIGN KEY, CHECK, CONSTRAINT),
    quando houver (conferido em `f1_faturas`, que termina em UNIQUE); sem elas, antes do ")" final."""
    base = ddl.rstrip()
    if not base.endswith(")"):
        raise ValueError(f"DDL inesperado para {tabela}")
    acrescimos = "".join(f", {coluna} {definicao}" for t, coluna, definicao, _ in colunas if t == tabela)
    restricao = re.search(r",\s*(UNIQUE|PRIMARY\s+KEY|FOREIGN\s+KEY|CHECK|CONSTRAINT)\s*\(?", base[:-1])
    if restricao is None:
        return base[:-1] + acrescimos + ")"
    return base[:restricao.start()] + acrescimos + base[restricao.start():]


# Num banco v14, f1_faturas tem o DDL com as colunas da v14 (f1_supercontas fica como na v13).
OBJETOS_V12_NA_V14 = {tabela: dict(objetos) for tabela, objetos in OBJETOS_V12_NA_V13.items()}
OBJETOS_V12_NA_V14[TABELA_F1_FATURAS][("table", TABELA_F1_FATURAS)] = _ddl_com_colunas(
    OBJETOS_V12_NA_V13[TABELA_F1_FATURAS][("table", TABELA_F1_FATURAS)], TABELA_F1_FATURAS, COLUNAS_V14)


class SchemaV14IncompativelError(RuntimeError):
    def __init__(self, problemas):
        self.problemas = problemas
        super().__init__("Banco incompatível com a migração v14 (fechamento das faturas): " + "; ".join(problemas))


def _aplicar_v14(cursor):
    """Os objetos da v14, no cursor de quem chama (banco novo ou migração): as duas colunas de
    f1_faturas e a tabela do histórico dos padrões."""
    for tabela, coluna, definicao, _ in COLUNAS_V14:
        cursor.execute(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {definicao}")
    cursor.execute(DDL_F1_FECHAMENTO_PADROES)


def _estado_fechamento_padroes(cursor):
    """'ausente', 'valida' ou 'incompativel': DDL exato, só o índice da chave primária e a chave
    estrangeira esperada (como `_estado_competencias_excluidas`)."""
    tabela = TABELA_F1_FECHAMENTO_PADROES
    objetos = cursor.execute("SELECT type, name, sql FROM sqlite_master WHERE tbl_name = ? OR name = ?",
                             (tabela, tabela)).fetchall()
    if not objetos:
        return "ausente"
    encontrados = {(tipo, nome): _normalizar_ddl(sql or "") for tipo, nome, sql in objetos}
    esperados = {chave: _normalizar_ddl(ddl) for chave, ddl in OBJETOS_F1_FECHAMENTO_PADROES.items()}
    if encontrados != esperados:
        return "incompativel"
    cursor.execute(f"PRAGMA foreign_key_list({tabela})")
    if sorted(tuple(linha[2:5]) for linha in cursor.fetchall()) != CHAVES_F1_FECHAMENTO_PADROES:
        return "incompativel"
    return "valida"


def _estados_v14(cursor):
    estados = {f"{tabela}.{coluna}": _estado_coluna_v6(cursor, tabela, coluna, esperado)
               for tabela, coluna, _, esperado in COLUNAS_V14}
    estados[TABELA_F1_FECHAMENTO_PADROES] = _estado_fechamento_padroes(cursor)
    return estados


def _nao_e_data(coluna):
    """Condição SQL: `coluna` não é uma data AAAA-MM-DD válida (inclusive NULL)."""
    return (f"(typeof({coluna}) != 'text' OR {coluna} NOT GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]-[0-3][0-9]' "
            f"OR date({coluna}) IS NOT {coluna})")


def _dados_v14_invalidos(cursor):
    """Linhas contra as regras da v14: padrão de superconta existente e de crédito, com `desde` AAAA-MM;
    data de fechamento só em exceção individual (`fechamento_ajustado` = 1), data válida, só em crédito,
    antes do vencimento da própria fatura e no mesmo mês dele ou no anterior."""
    consultas = (
        f"""SELECT COUNT(*) FROM f1_fechamento_padroes p LEFT JOIN f1_supercontas s ON s.id = p.superconta_id
            WHERE s.id IS NULL OR s.modalidade != 'credito' OR {_nao_e_competencia('p.desde')}""",
        f"""SELECT COUNT(*) FROM f1_faturas f JOIN f1_supercontas s ON s.id = f.superconta_id
            JOIN contas c ON c.id = f.conta_id
            WHERE f.data_fechamento IS NOT NULL
              AND (f.fechamento_ajustado != 1 OR {_nao_e_data('f.data_fechamento')} OR s.modalidade != 'credito'
                   OR f.data_fechamento >= c.data_vencimento
                   OR f.data_fechamento < date(c.data_vencimento, 'start of month', '-1 month'))""",
        """SELECT COUNT(*) FROM f1_faturas f JOIN f1_supercontas s ON s.id = f.superconta_id
           WHERE f.fechamento_ajustado = 1 AND s.modalidade != 'credito'""",
    )
    return sum(cursor.execute(sql).fetchone()[0] for sql in consultas)


def _verificar_schema_v14(cursor, versao_esperada=VERSAO_SCHEMA_V14):
    """Checagens da v13 (com as tabelas da v12 no DDL da v14) + os objetos da v14 e os dados nas regras."""
    resultado = _verificar_schema_v13(cursor, versao_esperada=versao_esperada)
    resultado["objetos_v14"] = _estados_v14(cursor)
    validos = all(estado == "valida" for estado in resultado["objetos_v14"].values())
    consultaveis = validos and all(estado == "valida" for estado in resultado["tabelas_v12"].values())
    resultado["dados_v14_invalidos"] = _dados_v14_invalidos(cursor) if consultaveis else None
    resultado["ok"] = resultado["ok"] and validos and resultado["dados_v14_invalidos"] == 0
    return resultado


def _todas_as_linhas(cursor, colunas_por_tabela=None):
    """{tabela: linhas} de todas as tabelas do usuário; `colunas_por_tabela` limita as colunas lidas."""
    tabelas = [t for (t,) in cursor.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    dados = {}
    for tabela in tabelas:
        colunas = (colunas_por_tabela or {}).get(tabela) or [
            linha[1] for linha in cursor.execute(f"PRAGMA table_info({tabela})")]
        dados[tabela] = cursor.execute(f"SELECT {', '.join(colunas)} FROM {tabela} ORDER BY 1").fetchall()
    return dados


def migrar_schema_v14(caminho_banco=None):
    """
    Migração v13 -> v14 (Sino 6.16, fechamento das faturas). Aditiva: as duas colunas de COLUNAS_V14,
    vazias (e `fechamento_ajustado` = 0), e a tabela vazia do histórico dos padrões
    (`f1_fechamento_padroes`). Nenhuma linha de nenhuma tabela muda.

    Mesmo roteiro da v13, dentro de `BEGIN IMMEDIATE`. Antes de qualquer escrita e sem backup:
      * `user_version` não suportada (VersaoDeBancoNaoSuportadaError) ou anterior à 13
        (SchemaV14IncompativelError -- a v13 vem antes);
      * banco v14: colunas exatas e dados válidos; senão SchemaV14IncompativelError (ou
        BancoNaoPreparadoError). Íntegro: {"executado": False, "motivo": "já migrado"};
      * banco v13 com alguma coluna da v14 já existente: recusado; que não passa na própria
        validação: BancoNaoPreparadoError.
    Depois: backup com integrity_check, as colunas, `user_version = 14`, validação (schema v14, todas as
    linhas de antes idênticas nas colunas de antes, colunas novas vazias) e COMMIT. Qualquer falha
    reverte tudo; o backup, se já criado, permanece. Retorna {"executado": True, "backup": caminho}.
    """
    caminho_banco = caminho_banco or NOME_DO_BANCO
    if not os.path.exists(caminho_banco):
        raise FileNotFoundError(f"Banco não encontrado: {caminho_banco}")

    conexao = sqlite3.connect(caminho_banco)
    caminho_backup = None
    try:
        conexao.isolation_level = None
        cursor = conexao.cursor()
        cursor.execute("BEGIN IMMEDIATE;")

        versao = _exigir_versao_suportada(cursor)
        if versao < VERSAO_SCHEMA_V13:
            raise SchemaV14IncompativelError(
                [f"user_version {versao}: o banco precisa passar pela migração v13 antes da v14"])

        if versao >= VERSAO_SCHEMA_V14:
            verificacao = _verificar_schema_v14(cursor, versao_esperada=versao)
            problemas = [f"{nome} {estado}" for nome, estado in
                         {**verificacao["tabelas_v12"], **verificacao["objetos_v13"],
                          **verificacao["objetos_v14"]}.items() if estado != "valida"]
            if problemas:
                raise SchemaV14IncompativelError([f"banco v{versao} com " + ", ".join(problemas)])
            if verificacao["dados_v14_invalidos"]:
                raise SchemaV14IncompativelError(
                    [f"{verificacao['dados_v14_invalidos']} registro(s) da v14 fora das regras"])
            if not verificacao["ok"]:
                raise BancoNaoPreparadoError(verificacao)
            cursor.execute("ROLLBACK;")
            return {"executado": False, "motivo": "já migrado", "backup": None}

        existentes = [f"{tabela}.{coluna}" for tabela, coluna, _, _ in COLUNAS_V14
                      if _coluna_existe(cursor, tabela, coluna)]
        if _tabela_existe(cursor, TABELA_F1_FECHAMENTO_PADROES):
            existentes.append(TABELA_F1_FECHAMENTO_PADROES)
        if existentes:
            raise SchemaV14IncompativelError([f"banco v{versao} já tem {', '.join(existentes)}"])
        validacao_v13 = _verificar_schema_v13(cursor)
        if not validacao_v13["ok"]:
            raise BancoNaoPreparadoError(validacao_v13)

        caminho_backup = criar_backup(caminho_banco, rotulo="v14")
        if not _verificar_integridade_backup(caminho_backup):
            raise RuntimeError(
                f"Backup pré-migração v14 falhou no integrity_check ({caminho_backup}); migração abortada.")

        colunas_antes = {tabela: [linha[1] for linha in cursor.execute(f"PRAGMA table_info({tabela})")]
                         for (tabela,) in cursor.execute(
                             "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
                         ).fetchall()}
        dados_antes = _todas_as_linhas(cursor)

        _aplicar_v14(cursor)
        cursor.execute(f"PRAGMA user_version = {VERSAO_SCHEMA_V14};")

        novas_vazias = cursor.execute(
            "SELECT (SELECT COUNT(*) FROM f1_fechamento_padroes)"
            " + (SELECT COUNT(*) FROM f1_faturas WHERE data_fechamento IS NOT NULL OR fechamento_ajustado != 0)"
        ).fetchone()[0] == 0
        verificacao = _verificar_schema_v14(cursor)
        # A tabela nova (vazia, conferida em `novas_vazias`) fica fora da comparação das linhas de antes.
        dados_depois = {tabela: linhas for tabela, linhas in _todas_as_linhas(cursor, colunas_antes).items()
                        if tabela in colunas_antes}
        if not verificacao["ok"] or dados_depois != dados_antes or not novas_vazias:
            raise RuntimeError("Validação pós-migração v14 falhou; alterações revertidas.")

        cursor.execute("COMMIT;")
    except BaseException:
        _reverter_transacao(conexao)
        raise
    finally:
        conexao.close()

    return {"executado": True, "backup": caminho_backup}


def _banco_existente_vazio(caminho_banco):
    """
    Só leitura. Recusa `user_version` não suportada (VersaoDeBancoNaoSuportadaError)
    e retorna True para um arquivo sem nenhum objeto de schema (ex.: 0 bytes).
    """
    conexao = sqlite3.connect(caminho_banco)
    try:
        cursor = conexao.cursor()
        _exigir_versao_suportada(cursor)
        cursor.execute("SELECT COUNT(*) FROM sqlite_master")
        return cursor.fetchone()[0] == 0
    finally:
        conexao.close()


def preparar_banco():
    """
    Garante, na inicialização do app, que `NOME_DO_BANCO` está no schema
    atual (v10), reutilizando `criar_tabelas()`, `migrar_schema_v6()` a
    `migrar_schema_v10()` e `validar_schema_atual()`:

      * `user_version` fora de VERSOES_SUPORTADAS (ex.: banco de uma versão
        futura): `VersaoDeBancoNaoSuportadaError` antes de qualquer escrita;
      * banco inexistente, ou arquivo sem nenhuma tabela: `criar_tabelas()`
        gera o schema v10 direto, sem backup -> situação "criado";
      * banco que já passa em `validar_schema_atual()`: nada é gravado, nem
        lock de escrita é pedido -> "atual";
      * banco v5 (ou v6 incompleto): `migrar_schema_v6()` até
        `migrar_schema_v10()` -- uma transação e um backup por etapa. Se uma
        etapa falhar, o banco fica na última versão válida (com o backup
        dela) e a próxima inicialização retoma a partir dali;
      * banco v6, v7, v8 ou v9: só as migrações que faltam -> "migrado".

    `criar_tabelas()` nunca é chamada sobre um banco existente. Ao final, o
    banco precisa passar em `validar_schema_atual()`; caso contrário,
    `BancoNaoPreparadoError`. Erros das migrações (inclusive
    `VagasNaoInferiveisError`, D3) são propagados sem tratamento: nenhum
    reparo silencioso, e quem chama decide como interromper o app.

    Retorna {"situacao": "criado" | "migrado" | "atual",
             "migracao": dict | None (v6), "migracao_v7": dict | None,
             "migracao_v8": dict | None, "migracao_v9": dict | None,
             "migracao_v10": dict | None, ..., "migracao_v13": dict | None}
    (F1 À Vista: a cadeia termina na v13).
    """
    caminho_banco = NOME_DO_BANCO
    migracao_v6 = migracao_v7 = migracao_v8 = migracao_v9 = migracao_v10 = migracao_v11 = None
    migracao_v12 = migracao_v13 = migracao_v14 = None
    if not os.path.exists(caminho_banco) or _banco_existente_vazio(caminho_banco):
        criar_tabelas()
        situacao = "criado"
    elif validar_schema_atual(caminho_banco)["ok"]:
        return {"situacao": "atual", "migracao": None, "migracao_v7": None, "migracao_v8": None,
                "migracao_v9": None, "migracao_v10": None, "migracao_v11": None, "migracao_v12": None,
                "migracao_v13": None, "migracao_v14": None}
    else:
        if not validar_migracao_v6(caminho_banco)["ok"]:
            migracao_v6 = migrar_schema_v6(caminho_banco)
        migracao_v7 = migrar_schema_v7(caminho_banco)
        migracao_v8 = migrar_schema_v8(caminho_banco)
        migracao_v9 = migrar_schema_v9(caminho_banco)
        migracao_v10 = migrar_schema_v10(caminho_banco)
        migracao_v11 = migrar_schema_v11(caminho_banco)
        migracao_v12 = migrar_schema_v12(caminho_banco)
        migracao_v13 = migrar_schema_v13(caminho_banco)
        migracao_v14 = migrar_schema_v14(caminho_banco)
        executou = any(m is not None and m["executado"]
                       for m in (migracao_v6, migracao_v7, migracao_v8, migracao_v9, migracao_v10, migracao_v11,
                                migracao_v12, migracao_v13, migracao_v14))
        situacao = "migrado" if executou else "atual"

    validacao = validar_schema_atual(caminho_banco)
    if not validacao["ok"]:
        raise BancoNaoPreparadoError(validacao)
    return {"situacao": situacao, "migracao": migracao_v6, "migracao_v7": migracao_v7,
            "migracao_v8": migracao_v8, "migracao_v9": migracao_v9, "migracao_v10": migracao_v10,
            "migracao_v11": migracao_v11, "migracao_v12": migracao_v12, "migracao_v13": migracao_v13,
            "migracao_v14": migracao_v14}


# RNF05: PBKDF2-HMAC-SHA256 (stdlib, sem dependência nova) com salt aleatório
# individual por usuário. Parâmetros nomeados em vez de números mágicos --
# qualquer mudança futura de custo do hash fica visível e centralizada aqui.
PBKDF2_ALGORITMO = "pbkdf2_sha256"
PBKDF2_ITERACOES = 200_000
PBKDF2_TAMANHO_SALT_BYTES = 16


def _derivar_pbkdf2(senha, salt_hex, iteracoes):
    salt = bytes.fromhex(salt_hex)
    return hashlib.pbkdf2_hmac("sha256", senha.encode("utf-8"), salt, iteracoes).hex()


def _gerar_hash_senha(senha):
    """
    RNF05: gera o valor armazenado em `usuarios.senha_hash` no formato novo,
    autodescritivo -- "pbkdf2_sha256$iteracoes$salt$hash" -- para que
    algoritmo e custo fiquem registrados junto do próprio hash, sem exigir
    coluna extra (sem alteração de schema). Salt gerado com `secrets`
    (criptograficamente seguro), único a cada chamada.
    """
    salt_hex = secrets.token_hex(PBKDF2_TAMANHO_SALT_BYTES)
    hash_hex = _derivar_pbkdf2(senha, salt_hex, PBKDF2_ITERACOES)
    return f"{PBKDF2_ALGORITMO}${PBKDF2_ITERACOES}${salt_hex}${hash_hex}"


def _gerar_hash_senha_legado(senha):
    # Formato pré-RNF05 (sha256 puro, sem salt) -- mantido só para permitir
    # que contas já cadastradas nesse formato ainda autentiquem; nunca usado
    # para gerar hash novo.
    return hashlib.sha256(senha.encode("utf-8")).hexdigest()


def _verificar_senha(senha, senha_hash_armazenada):
    """
    RNF05: compara `senha` contra o valor armazenado, reconhecendo tanto o
    formato novo (`pbkdf2_sha256$...`) quanto o legado (sha256 puro, sem
    "$"). Qualquer valor armazenado corrompido ou em formato inesperado
    resulta em False -- nunca lança exceção, para que o login falhe de
    forma controlada em vez de quebrar. Comparação sempre feita com
    `secrets.compare_digest` (resistente a timing attack), nos dois
    formatos.
    """
    if not senha_hash_armazenada:
        return False

    if "$" in senha_hash_armazenada:
        partes = senha_hash_armazenada.split("$")
        if len(partes) != 4:
            return False
        algoritmo, iteracoes_str, salt_hex, hash_esperado = partes
        if algoritmo != PBKDF2_ALGORITMO:
            return False
        try:
            iteracoes = int(iteracoes_str)
            hash_calculado = _derivar_pbkdf2(senha, salt_hex, iteracoes)
        except (ValueError, TypeError):
            return False
        return secrets.compare_digest(hash_calculado, hash_esperado)

    # Formato legado -- sem salt.
    hash_calculado = _gerar_hash_senha_legado(senha)
    return secrets.compare_digest(hash_calculado, senha_hash_armazenada)


# ERS v6.0, 5.33/RF37 (Etapa 7): regras para toda senha DEFINIDA a partir da
# v6.0 -- cadastro, alteração e, na Etapa 8, recuperação. A senha nunca é
# transformada (sem strip nem normalização): uma nova senha com qualquer
# caractere da lista E1 (ERS v7.0, 5.40/5.42: espaços em branco mais U+200B e
# U+FEFF) é recusada como veio; o mínimo conta caracteres
# percebidos, com o mesmo mecanismo dos limites de texto (T5). O login e a
# conferência da senha atual NÃO aplicam estas regras: senhas anteriores,
# mesmo curtas ou com espaços, continuam valendo (CT82).
SENHA_MINIMO = 8


class SenhaInvalidaError(ValueError):
    """Nova senha recusada. A mensagem é amigável e nunca contém a senha."""


class SenhaCurtaError(SenhaInvalidaError):
    def __init__(self):
        super().__init__(f"A senha deve ter pelo menos {SENHA_MINIMO} caracteres.")


class SenhaComEspacosError(SenhaInvalidaError):
    def __init__(self):
        super().__init__(espacos.MENSAGEM_SENHA_NOVA_COM_INVISIVEL)  # v7.0 5.42 (S2)


class SenhaAtualIncorretaError(ValueError):
    def __init__(self):
        super().__init__("A senha atual está incorreta.")


class SenhaIgualAtualError(SenhaInvalidaError):
    def __init__(self):
        super().__init__("A nova senha deve ser diferente da atual.")


def validar_nova_senha(senha):
    """
    5.33: levanta `SenhaInvalidaError` (ou uma subclasse) para entrada que
    não é texto, senha com qualquer caractere da lista E1 (espaço, tabulação,
    quebra de linha, espaço não separável, U+200B, U+FEFF...; em qualquer
    posição; ERS v7.0 5.42) ou com menos de `SENHA_MINIMO` caracteres
    percebidos. Devolve a senha intacta.
    """
    if not isinstance(senha, str):
        raise SenhaInvalidaError("A senha precisa ser um texto.")
    if espacos.contem_caractere_e1(senha):
        raise SenhaComEspacosError()
    if contar_caracteres(senha) < SENHA_MINIMO:
        raise SenhaCurtaError()
    return senha


def criar_usuario(nome, email, senha, aceite_termos=False):
    """
    RF15: `termos_aceitos_em` só é gravado quando `aceite_termos` é True --
    representa o aceite explícito e real do usuário no cadastro (nunca um
    carimbo automático). Sem aceite, nenhuma conta é criada.

    ERS v6.0: o e-mail é único sem diferenciar maiúsculas de minúsculas. A
    consulta prévia por lower(email) mantém a regra também em bancos v5
    ainda não migrados; em bancos v6, o índice `idx_usuarios_email_ci` a
    garante na gravação. O e-mail é gravado como informado.

    5.33 (Etapa 7): a senha segue `validar_nova_senha`; recusada, nenhuma
    conta é criada e a mensagem amigável volta no mesmo contrato.
    """
    if not aceite_termos:
        return False, "É necessário aceitar os Termos de Uso e a Política de Privacidade."
    try:
        validar_limite("nome_usuario", nome, LIMITE_NOME_USUARIO)  # 5.23
    except LimiteDeCaracteresError as erro:
        return False, str(erro)
    try:
        validar_nova_senha(senha)
    except SenhaInvalidaError as erro:
        return False, str(erro)

    conexao = conectar()
    cursor = conexao.cursor()
    senha_hash = _gerar_hash_senha(senha)
    agora = date.today().isoformat()
    try:
        cursor.execute("SELECT 1 FROM usuarios WHERE lower(email) = lower(?)", (email,))
        if cursor.fetchone() is not None:
            return False, "Já existe uma conta com esse e-mail."
        cursor.execute(
            "INSERT INTO usuarios (nome, email, senha_hash, termos_aceitos_em) VALUES (?, ?, ?, ?)",
            (nome, email, senha_hash, agora),
        )
        conexao.commit()
        return True, "Usuário criado com sucesso."
    except sqlite3.IntegrityError:
        return False, "Já existe uma conta com esse e-mail."
    finally:
        conexao.close()


def verificar_login(email, senha):
    """
    RNF05: busca o usuário só por e-mail (a senha não entra mais na consulta
    SQL, pois o hash depende de um salt por usuário) e valida via
    `_verificar_senha`, que reconhece formato novo e legado. Quando a conta
    autentica com sucesso e ainda está no formato legado (sha256 sem salt),
    o hash é substituído pelo formato novo nesse mesmo momento -- nunca
    antes da senha ser confirmada, e nunca para contas que não fizerem
    login (não precisamos conhecer a senha delas para isso). Contrato de
    retorno: dict (id/nome/email/tema) ou None.

    ERS v6.0: a busca por e-mail não diferencia maiúsculas de minúsculas
    (usa `idx_usuarios_email_ci` em bancos v6). `email_verificado` não
    bloqueia o login. Em um banco v5 legado com e-mails que só diferem na
    caixa, a correspondência exata tem prioridade.

    5.36 (Etapa 6): `tema` é a preferência gravada do usuário, para o app
    aplicá-la logo após o login. Em um banco v5 ainda não migrado (sem a
    coluna), vale o padrão `TEMA_PADRAO`.
    """
    conexao = conectar()
    cursor = conexao.cursor()
    tem_tema = _coluna_existe(cursor, "usuarios", "tema")
    cursor.execute(
        f"""
        SELECT id, nome, email, senha_hash{", tema" if tem_tema else ""} FROM usuarios
        WHERE lower(email) = lower(?)
        ORDER BY email = ? DESC, id
        LIMIT 1
        """,
        (email, email),
    )
    resultado = cursor.fetchone()
    if resultado is None:
        conexao.close()
        return None

    usuario_id, nome, email_encontrado, senha_hash_armazenada = resultado[:4]
    tema = resultado[4] if tem_tema else TEMA_PADRAO
    if not _verificar_senha(senha, senha_hash_armazenada):
        conexao.close()
        return None

    if "$" not in senha_hash_armazenada:
        novo_hash = _gerar_hash_senha(senha)
        cursor.execute("UPDATE usuarios SET senha_hash = ? WHERE id = ?", (novo_hash, usuario_id))
        conexao.commit()

    conexao.close()
    return {"id": usuario_id, "nome": nome, "email": email_encontrado, "tema": tema}


# 5.36: temas aceitos em `usuarios.tema` (o CHECK do schema é o mesmo).
TEMAS = ("claro", "escuro")
TEMA_PADRAO = "claro"


def obter_usuario(usuario_id):
    """
    Dados do usuário para a tela Ajustes (RF35, RF40): dict com id, nome,
    email, email_verificado (bool) e tema, ou None se o usuário não existir.
    Nunca devolve `senha_hash` nem `termos_aceitos_em`.
    """
    conexao = conectar()
    try:
        linha = conexao.execute(
            "SELECT id, nome, email, email_verificado, tema FROM usuarios WHERE id = ?",
            (usuario_id,),
        ).fetchone()
    finally:
        conexao.close()
    if linha is None:
        return None
    return {"id": linha[0], "nome": linha[1], "email": linha[2],
            "email_verificado": bool(linha[3]), "tema": linha[4]}


def alterar_nome_usuario(usuario_id, nome):
    """
    RF35/5.23: grava o novo nome do usuário, sem espaços nas bordas.

    Nome vazio (ou só com espaços) levanta ValueError; acima de 70
    caracteres percebidos levanta `LimiteDeCaracteresError`. Nos dois
    casos nada é gravado. Só a linha de `usuario_id` é alterada.

    Retorna o nome gravado, ou None se o usuário não existir -- quem chama
    só atualiza a sessão/interface com esse retorno.
    """
    nome = (nome or "").strip()
    if not nome:
        raise ValueError("O nome é obrigatório.")
    validar_limite("nome_usuario", nome, LIMITE_NOME_USUARIO)

    conexao = conectar()
    try:
        cursor = conexao.execute("UPDATE usuarios SET nome = ? WHERE id = ?", (nome, usuario_id))
        conexao.commit()
        return nome if cursor.rowcount == 1 else None
    finally:
        conexao.close()


def alterar_senha(usuario_id, senha_atual, nova_senha):
    """
    RF38/5.34: troca a senha do usuário, em uma única transação, nesta ordem:

      * usuário inexistente -> devolve False;
      * senha atual incorreta (ou que não é texto) -> SenhaAtualIncorretaError;
      * nova senha inválida (`validar_nova_senha`) -> SenhaInvalidaError;
      * nova senha igual à atual -> SenhaIgualAtualError.

    Em qualquer recusa ou falha nada é gravado. A nova senha é guardada no
    formato PBKDF2 (RNF05), inclusive quando a atual ainda estava no formato
    legado. A confirmação da nova senha é responsabilidade da interface.
    Devolve True quando a senha é alterada.
    """
    conexao = conectar()
    conexao.isolation_level = None  # controle explícito da transação
    try:
        cursor = conexao.cursor()
        cursor.execute("BEGIN IMMEDIATE;")
        linha = cursor.execute("SELECT senha_hash FROM usuarios WHERE id = ?", (usuario_id,)).fetchone()
        if linha is None:
            cursor.execute("ROLLBACK;")
            return False
        senha_hash_atual = linha[0]
        if not isinstance(senha_atual, str) or not _verificar_senha(senha_atual, senha_hash_atual):
            raise SenhaAtualIncorretaError()
        validar_nova_senha(nova_senha)
        if _verificar_senha(nova_senha, senha_hash_atual):
            raise SenhaIgualAtualError()
        cursor.execute("UPDATE usuarios SET senha_hash = ? WHERE id = ?", (_gerar_hash_senha(nova_senha), usuario_id))
        cursor.execute("COMMIT;")
        return True
    except BaseException:
        _reverter_transacao(conexao)
        raise
    finally:
        conexao.close()


# ======================================================================
#  Etapa 8: operações confirmadas por código (consomem a autorização)
# ======================================================================
#
# O serviço de códigos confirma o acesso ao e-mail com uma autorização
# assinada, conferida pelo cliente (backend/servico_codigos.py). Aqui ela é
# consumida: o jti é gravado em `autorizacoes_usadas` na MESMA transação da
# operação (cadastro, alteração de e-mail, redefinição de senha) -- ou tudo
# é gravado, ou nada, e a autorização continua sem uso.
#
# A camada de dados não importa o cliente nem o `cryptography`: recebe o
# objeto da autorização verificada e confere, por atributos, finalidade,
# vínculo com o e-mail da operação e validade (relógio monotônico, injetável
# nos testes) antes do bloqueio, logo após o BEGIN IMMEDIATE e imediatamente
# antes da gravação final. Limite conhecido: quem altera o código do app ou
# edita o banco contorna qualquer conferência local.

_RE_JTI_CANONICO = re.compile(r"[A-Za-z0-9_-]{21}[AQgw]")

# Formato de e-mail dos fluxos com código (novos endereços), igual ao do
# serviço (servidor/src/email.ts) e ao do cliente (backend/servico_codigos.py):
# aparam-se só espaços comuns (U+0020) nas bordas; depois, só ASCII
# imprimível, um único "@", partes não vazias e até 254 caracteres. Em ASCII,
# as minúsculas de Python, JavaScript e do lower() do SQLite coincidem, o que
# mantém a unicidade por lower(email) coerente com o vínculo da autorização.
# E-mails antigos não são alterados e continuam entrando (P2).
TAMANHO_MAXIMO_EMAIL = 254
_RE_EMAIL = re.compile(r"[\x21-\x3f\x41-\x7e]+@[\x21-\x3f\x41-\x7e]+")


class AutorizacaoRecusadaError(ValueError):
    """A confirmação por código não corresponde a esta operação."""

    def __init__(self, mensagem="A confirmação por código não corresponde a esta operação. Comece de novo."):
        super().__init__(mensagem)


class AutorizacaoExpiradaError(AutorizacaoRecusadaError):
    def __init__(self):
        super().__init__("O código expirou. Solicite um novo código.")


class AutorizacaoJaUsadaError(AutorizacaoRecusadaError):
    def __init__(self):
        super().__init__("Este código já foi usado. Solicite um novo código.")


class EmailInvalidoError(ValueError):
    def __init__(self):
        super().__init__("Informe um e-mail válido.")


def aparar_email(texto):
    """Remove só espaços comuns (U+0020) das bordas (sem str.strip, que é mais amplo)."""
    return texto.strip(" ") if isinstance(texto, str) else ""


def validar_email_novo(texto):
    """E-mail sem espaços nas bordas e no formato dos fluxos com código, ou EmailInvalidoError."""
    if type(texto) is not str:
        raise EmailInvalidoError()
    email = aparar_email(texto)
    if len(email) > TAMANHO_MAXIMO_EMAIL or not _RE_EMAIL.fullmatch(email):
        raise EmailInvalidoError()
    return email


class EmailEmUsoError(ValueError):
    def __init__(self):
        super().__init__("Já existe uma conta com esse e-mail.")


class MesmoEmailError(ValueError):
    def __init__(self):
        super().__init__("Esse já é o e-mail da sua conta.")


class EmailAlteradoDuranteOperacaoError(ValueError):
    def __init__(self):
        super().__init__("O e-mail da conta mudou durante a operação. Comece de novo.")


class SenhaAlteradaDuranteOperacaoError(ValueError):
    def __init__(self):
        super().__init__("A senha da conta mudou durante a operação. Comece de novo.")


class ContaNaoEncontradaError(ValueError):
    def __init__(self):
        super().__init__("Não foi possível concluir a operação para esta conta. Comece de novo.")


class SenhaValidada:
    """
    Contrato interno do cadastro: senha nova já aprovada por
    `validar_nova_senha` e convertida em hash PBKDF2, criada só por
    `hash_de_nova_senha`. Permite que o cadastro pendente guarde apenas o
    hash (nunca a senha em texto) e que `concluir_cadastro` não aceite um
    hash qualquer em texto. Organiza o contrato entre as camadas; não é uma
    barreira contra código modificado ou acesso direto ao banco.
    """

    __slots__ = ("_senha_hash",)

    def __init__(self, senha_hash):
        self._senha_hash = senha_hash

    def __repr__(self):
        return "SenhaValidada(<oculta>)"


def hash_de_nova_senha(senha):
    """5.33: valida a nova senha (SenhaInvalidaError) e devolve SenhaValidada."""
    validar_nova_senha(senha)
    return SenhaValidada(_gerar_hash_senha(senha))


def _impressao_senha(senha_hash):
    return hashlib.sha256((senha_hash or "").encode("utf-8")).hexdigest()


class PendenciaAlteracaoEmail:
    """
    Estado de uma alteração de e-mail entre a conferência da senha atual e a
    conclusão: usuário, e-mail original (exatamente como gravado) e a
    impressão do hash da senha. Não guarda a senha. O repr não mostra o
    e-mail nem a impressão.
    """

    __slots__ = ("usuario_id", "email_original", "impressao_senha")

    def __init__(self, usuario_id, email_original, impressao_senha):
        self.usuario_id = usuario_id
        self.email_original = email_original
        self.impressao_senha = impressao_senha

    def __repr__(self):
        return f"PendenciaAlteracaoEmail(usuario_id={self.usuario_id!r})"


def email_em_uso(email, exceto_usuario_id=None):
    """Há outra conta com esse e-mail (sem diferenciar maiúsculas)? Só leitura."""
    conexao = conectar()
    try:
        linha = conexao.execute(
            "SELECT 1 FROM usuarios WHERE lower(email) = lower(?) AND (? IS NULL OR id != ?)",
            (aparar_email(email), exceto_usuario_id, exceto_usuario_id),
        ).fetchone()
    finally:
        conexao.close()
    return linha is not None


def existe_conta_verificada(email):
    """
    Há conta com esse e-mail e e-mail verificado? Decide o `sem_envio` da
    recuperação. Só leitura. O formato é conferido antes de consultar a
    conta (EmailInvalidoError), igual para qualquer endereço.
    """
    email = validar_email_novo(email)
    conexao = conectar()
    try:
        linha = conexao.execute(
            "SELECT 1 FROM usuarios WHERE lower(email) = lower(?) AND email_verificado = 1",
            (email,),
        ).fetchone()
    finally:
        conexao.close()
    return linha is not None


def conferir_senha_atual(usuario_id, senha):
    """
    Início da alteração de e-mail: confere a senha atual (aceita senhas
    antigas, em qualquer formato -- CT82) e devolve a PendenciaAlteracaoEmail.
    SenhaAtualIncorretaError se não conferir; ContaNaoEncontradaError se o
    usuário não existir.
    """
    conexao = conectar()
    try:
        linha = conexao.execute("SELECT email, senha_hash FROM usuarios WHERE id = ?", (usuario_id,)).fetchone()
    finally:
        conexao.close()
    if linha is None:
        raise ContaNaoEncontradaError()
    email, senha_hash = linha
    if not isinstance(senha, str) or not _verificar_senha(senha, senha_hash):
        raise SenhaAtualIncorretaError()
    return PendenciaAlteracaoEmail(usuario_id, email, _impressao_senha(senha_hash))


def _dados_da_autorizacao(autorizacao, finalidade, email):
    """Confere tipos e vínculo da autorização com a operação (sem a validade)."""
    jti = getattr(autorizacao, "jti", None)
    fin = getattr(autorizacao, "finalidade", None)
    exp = getattr(autorizacao, "exp_utc_s", None)
    iat = getattr(autorizacao, "iat_utc_s", None)
    vinculado = getattr(autorizacao, "email_normalizado", None)
    if not (
        type(jti) is str and _RE_JTI_CANONICO.fullmatch(jti)
        and fin == finalidade and finalidade in FINALIDADES_AUTORIZACAO
        and type(exp) is int and type(iat) is int and 0 < iat <= exp
        and type(vinculado) is str and type(email) is str
        and vinculado == email.lower()
        and callable(getattr(autorizacao, "vigente", None))
    ):
        raise AutorizacaoRecusadaError()
    return jti, exp, iat


def _conferir_vigencia(autorizacao, relogio):
    if autorizacao.vigente(relogio()) is not True:
        raise AutorizacaoExpiradaError()


def _consumir_autorizacao(autorizacao, finalidade, email, relogio, preparar):
    """
    Executa uma operação confirmada por código em uma única transação:

      1. confere a autorização (formato, finalidade, vínculo e validade);
      2. BEGIN IMMEDIATE e confere a validade de novo;
      3. `preparar(cursor)` lê e valida (recusas não consomem nada) e
         devolve a função de gravação;
      4. confere a validade imediatamente antes de gravar;
      5. grava o jti (uso único: chave primária), executa a gravação e
         apaga registros com expira_em < iat assinado (referência confiável
         do horário do servidor; nunca antes da expiração real);
      6. COMMIT. Qualquer erro desfaz tudo e a autorização segue sem uso.
    """
    jti, exp, iat = _dados_da_autorizacao(autorizacao, finalidade, email)
    _conferir_vigencia(autorizacao, relogio)
    conexao = conectar()
    conexao.isolation_level = None  # controle explícito da transação
    try:
        cursor = conexao.cursor()
        cursor.execute("BEGIN IMMEDIATE;")
        _conferir_vigencia(autorizacao, relogio)
        gravar = preparar(cursor)
        _conferir_vigencia(autorizacao, relogio)
        try:
            cursor.execute(
                f"INSERT INTO {TABELA_AUTORIZACOES} (jti, finalidade, expira_em) VALUES (?, ?, ?)",
                (jti, finalidade, exp),
            )
        except sqlite3.IntegrityError as erro:
            raise AutorizacaoJaUsadaError() from erro
        resultado = gravar(cursor)
        cursor.execute(f"DELETE FROM {TABELA_AUTORIZACOES} WHERE expira_em < ?", (iat,))
        cursor.execute("COMMIT;")
        return resultado
    except BaseException:
        _reverter_transacao(conexao)
        raise
    finally:
        conexao.close()


def autorizacao_ja_usada(autorizacao):
    """
    Nova tentativa depois de uma falha (Etapa 10, B1): o jti desta
    autorização já está em `autorizacoes_usadas`? Só leitura; jti fora do
    formato -> False.

    Uso restrito: só a nova tentativa da MESMA operação, na mesma tela e com
    a gravação pendente guardada (ControleOperacao.repetir_gravacao), usa a
    presença do jti como sinal de que a tentativa anterior gravou -- o jti é
    aleatório e só é gravado junto com aquela operação. Fora desse contexto
    não é comprovante de nada (registros vencidos são apagados, e o jti não
    identifica usuário nem dados).
    """
    jti = getattr(autorizacao, "jti", None)
    if type(jti) is not str or not _RE_JTI_CANONICO.fullmatch(jti):
        return False
    conexao = conectar()
    try:
        linha = conexao.execute(f"SELECT 1 FROM {TABELA_AUTORIZACOES} WHERE jti = ?", (jti,)).fetchone()
    finally:
        conexao.close()
    return linha is not None


def concluir_cadastro(autorizacao, nome, email, senha, relogio=time.monotonic, versoes_aceitas=None):
    """
    RF01/5.31 (Etapa 8): cria o usuário depois da confirmação do e-mail por
    código, com `email_verificado = 1`, `termos_aceitos_em` na data da
    conclusão (o aceite é exigido pela tela antes de pedir o código) e o
    catálogo de categorias -- tudo na transação que consome a autorização.

    ERS v7.0, 5.53 (M12): `versoes_aceitas` ({documento: "AAAA-MM-DD"}, as
    versões vigentes exibidas no cadastro) é gravado como aceite de cada
    documento na mesma transação. A interface sempre informa as versões;
    None (chamadas antigas e testes) não grava nenhum registro de versão.

    `senha` precisa ser a SenhaValidada de `hash_de_nova_senha` (hash em texto
    é recusado). Recusas: TypeError (senha), ValueError/LimiteDeCaracteresError
    (nome), EmailInvalidoError, EmailEmUsoError, AutorizacaoRecusadaError (e
    subclasses).
    Devolve o id do novo usuário.
    """
    if type(senha) is not SenhaValidada:
        raise TypeError("a senha do cadastro precisa vir de hash_de_nova_senha()")
    nome = (nome or "").strip() if isinstance(nome, str) else ""
    if not nome:
        raise ValueError("O nome é obrigatório.")
    validar_limite("nome_usuario", nome, LIMITE_NOME_USUARIO)
    email = validar_email_novo(email)
    versoes = _validar_versoes_documentos(versoes_aceitas) if versoes_aceitas is not None else []

    def preparar(cursor):
        if cursor.execute("SELECT 1 FROM usuarios WHERE lower(email) = lower(?)", (email,)).fetchone():
            raise EmailEmUsoError()

        def gravar(cursor):
            try:
                cursor.execute(
                    "INSERT INTO usuarios (nome, email, senha_hash, termos_aceitos_em, email_verificado) "
                    "VALUES (?, ?, ?, ?, 1)",
                    (nome, email, senha._senha_hash, date.today().isoformat()),
                )
            except sqlite3.IntegrityError as erro:
                raise EmailEmUsoError() from erro
            usuario_id = cursor.lastrowid
            _inserir_categorias_padrao(cursor, usuario_id)
            _inserir_registros_documentos(cursor, usuario_id, versoes, "aceite")
            return usuario_id

        return gravar

    return _consumir_autorizacao(autorizacao, "cadastro", email, relogio, preparar)


# ------------------------------------------------------------------
#  Versões e aceite dos Termos e da Política (ERS v7.0, 5.53, RF47)
#
#  O banco só registra fatos: qual versão de cada documento o usuário
#  aceitou ("aceite") ou leu depois de um ajuste menor ("ciencia"), e
#  quando. Quais versões existem e se uma mudança é relevante ou menor fica
#  em backend/documentos.py, que decide o que pedir no login.
# ------------------------------------------------------------------
def _validar_versoes_documentos(versoes):
    """{documento: "AAAA-MM-DD"} -> [(documento, versao)]; ValueError/TypeError
    para documento desconhecido ou versão fora do formato."""
    if not isinstance(versoes, dict):
        raise TypeError("as versões precisam ser um dicionário {documento: 'AAAA-MM-DD'}")
    pares = []
    for documento, versao in versoes.items():
        if documento not in DOCUMENTOS_VERSIONADOS:
            raise ValueError(f"documento desconhecido: {documento!r}")
        if not isinstance(versao, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", versao):
            raise ValueError(f"versão fora do formato AAAA-MM-DD: {versao!r}")
        date.fromisoformat(versao)  # data inexistente levanta ValueError
        pares.append((documento, versao))
    return pares


def _inserir_registros_documentos(cursor, usuario_id, pares, tipo):
    """Na transação de quem chama. Um registro repetido (mesmo usuário,
    documento, versão e tipo) é ignorado: vale o primeiro, com a data dele."""
    if tipo not in TIPOS_REGISTRO_DOCUMENTO:
        raise ValueError(f"tipo de registro desconhecido: {tipo!r}")
    agora = datetime.now().isoformat(timespec="seconds")
    for documento, versao in pares:
        cursor.execute(
            f"INSERT OR IGNORE INTO {TABELA_ACEITES} (usuario_id, documento, versao, tipo, registrado_em) "
            "VALUES (?, ?, ?, ?, ?)",
            (usuario_id, documento, versao, tipo, agora),
        )


def registrar_documentos(usuario_id, aceites=None, ciencias=None):
    """
    5.53: grava, numa única transação, os aceites ({documento: versão}) e as
    ciências de ajustes menores do usuário. ContaNaoEncontradaError se o
    usuário não existir (nada é gravado); versões fora do formato levantam
    ValueError antes de qualquer escrita.
    """
    pares_aceite = _validar_versoes_documentos(aceites or {})
    pares_ciencia = _validar_versoes_documentos(ciencias or {})
    conexao = conectar()
    conexao.isolation_level = None  # controle explícito da transação
    try:
        cursor = conexao.cursor()
        cursor.execute("BEGIN IMMEDIATE;")
        if cursor.execute("SELECT 1 FROM usuarios WHERE id = ?", (usuario_id,)).fetchone() is None:
            raise ContaNaoEncontradaError()
        _inserir_registros_documentos(cursor, usuario_id, pares_aceite, "aceite")
        _inserir_registros_documentos(cursor, usuario_id, pares_ciencia, "ciencia")
        cursor.execute("COMMIT;")
    except BaseException:
        _reverter_transacao(conexao)
        raise
    finally:
        conexao.close()


def registros_de_documentos(usuario_id):
    """
    Só leitura: {documento: {"aceite": [versões], "ciencia": [versões]}}, em
    ordem crescente, para cada documento versionado (listas vazias quando
    não houver registro -- caso dos aceites anteriores ao versionamento).
    """
    registros = {documento: {tipo: [] for tipo in TIPOS_REGISTRO_DOCUMENTO}
                 for documento in DOCUMENTOS_VERSIONADOS}
    conexao = conectar()
    try:
        linhas = conexao.execute(
            f"SELECT documento, tipo, versao FROM {TABELA_ACEITES} WHERE usuario_id = ? "
            "ORDER BY documento, tipo, versao",
            (usuario_id,),
        ).fetchall()
    finally:
        conexao.close()
    for documento, tipo, versao in linhas:
        registros[documento][tipo].append(versao)
    return registros


def alterar_email_verificado(autorizacao, pendencia, novo_email, relogio=time.monotonic):
    """
    RF36/5.31 (Etapa 8): troca o e-mail depois da senha atual
    (`conferir_senha_atual`) e da confirmação do novo endereço por código.
    O e-mail atual vale até este COMMIT. Recusas, sem consumir a
    autorização: EmailInvalidoError, ContaNaoEncontradaError, EmailAlteradoDuranteOperacaoError
    (o e-mail mudou, inclusive só em maiúsculas), SenhaAlteradaDuranteOperacaoError,
    MesmoEmailError, EmailEmUsoError (CT111). Devolve o novo e-mail gravado.
    """
    if type(pendencia) is not PendenciaAlteracaoEmail:
        raise TypeError("a alteração de e-mail precisa da pendência de conferir_senha_atual()")
    novo_email = validar_email_novo(novo_email)

    def preparar(cursor):
        linha = cursor.execute(
            "SELECT email, senha_hash FROM usuarios WHERE id = ?", (pendencia.usuario_id,),
        ).fetchone()
        if linha is None:
            raise ContaNaoEncontradaError()
        email_atual, senha_hash = linha
        if email_atual != pendencia.email_original:
            raise EmailAlteradoDuranteOperacaoError()
        if not secrets.compare_digest(_impressao_senha(senha_hash), pendencia.impressao_senha):
            raise SenhaAlteradaDuranteOperacaoError()
        if novo_email.lower() == email_atual.lower():
            raise MesmoEmailError()
        if cursor.execute(
            "SELECT 1 FROM usuarios WHERE lower(email) = lower(?) AND id != ?",
            (novo_email, pendencia.usuario_id),
        ).fetchone():
            raise EmailEmUsoError()

        def gravar(cursor):
            try:
                cursor.execute(
                    "UPDATE usuarios SET email = ?, email_verificado = 1 WHERE id = ? AND email = ?",
                    (novo_email, pendencia.usuario_id, pendencia.email_original),
                )
            except sqlite3.IntegrityError as erro:
                raise EmailEmUsoError() from erro
            if cursor.rowcount != 1:
                raise EmailAlteradoDuranteOperacaoError()
            return novo_email

        return gravar

    return _consumir_autorizacao(autorizacao, "alteracao_email", novo_email, relogio, preparar)


def redefinir_senha_por_autorizacao(autorizacao, email, nova_senha, relogio=time.monotonic):
    """
    RF39/5.35 (Etapa 8): define a nova senha depois da confirmação por
    código. Recusa e-mail fora do formato (EmailInvalidoError) antes de
    consultar a conta. Exige conta com esse e-mail VERIFICADO. A nova senha segue
    `validar_nova_senha` e precisa ser diferente da atual (também comparada
    com hashes antigos); essas recusas (SenhaInvalidaError,
    SenhaIgualAtualError) não consomem a autorização, que segue válida até o
    prazo original. Devolve o id do usuário.
    """
    email = validar_email_novo(email)  # formato antes de consultar a conta
    validar_nova_senha(nova_senha)
    novo_hash = _gerar_hash_senha(nova_senha)  # antes do bloqueio: PBKDF2 é custoso

    def preparar(cursor):
        linha = cursor.execute(
            "SELECT id, senha_hash FROM usuarios WHERE lower(email) = lower(?) AND email_verificado = 1",
            (email,),
        ).fetchone()
        if linha is None:
            raise ContaNaoEncontradaError()
        usuario_id, senha_hash = linha
        if _verificar_senha(nova_senha, senha_hash):
            raise SenhaIgualAtualError()

        def gravar(cursor):
            cursor.execute(
                "UPDATE usuarios SET senha_hash = ? WHERE id = ? AND senha_hash = ?",
                (novo_hash, usuario_id, senha_hash),
            )
            if cursor.rowcount != 1:
                raise SenhaAlteradaDuranteOperacaoError()
            return usuario_id

        return gravar

    return _consumir_autorizacao(autorizacao, "recuperacao_senha", email, relogio, preparar)


# ======================================================================
#  Etapa 9: excluir a conta de usuário (RF43, 5.39; decisão técnica T2)
# ======================================================================
#
# Exclusão explícita, em uma única transação, sem ON DELETE CASCADE nem
# migração: contas -> séries -> categorias -> usuário, sempre filtrando pelo
# usuario_id. As chaves estrangeiras (PRAGMA foreign_keys = ON) ficam como
# rede de segurança: se algum dado de outro usuário apontar para uma série ou
# categoria apagada, o DELETE falha e nada é removido.
#
# `autorizacoes_usadas` não é tocada: não tem vínculo com o usuário (só o
# identificador aleatório, a finalidade e a validade) e os itens vencidos já
# são apagados nas confirmações seguintes.
#
# `PRAGMA secure_delete = ON` zera o conteúdo das páginas liberadas no
# arquivo do banco. É uma medida adicional: não alcança backups, o journal
# temporário, cópias do sistema ou recuperação no dispositivo.

_TABELAS_DO_USUARIO = (
    ("contas", "contas"),
    ("series_recorrencia", "series"),
    ("categorias", "categorias"),
)


class PendenciaExclusaoUsuario:
    """
    Estado da exclusão entre a conferência da senha atual e a confirmação
    final: usuário e a impressão do hash da senha. Não guarda a senha. O repr
    não mostra a impressão.
    """

    __slots__ = ("usuario_id", "impressao_senha")

    def __init__(self, usuario_id, impressao_senha):
        self.usuario_id = usuario_id
        self.impressao_senha = impressao_senha

    def __repr__(self):
        return f"PendenciaExclusaoUsuario(usuario_id={self.usuario_id!r})"


def resumo_dados_do_usuario(usuario_id):
    """
    Aviso da exclusão (5.39): quantidades de contas, séries e categorias do
    usuário, ou None se ele não existir. Só leitura e só informativo: a
    exclusão relê tudo na sua própria transação.
    """
    conexao = conectar()
    try:
        if conexao.execute("SELECT 1 FROM usuarios WHERE id = ?", (usuario_id,)).fetchone() is None:
            return None
        return {
            chave: conexao.execute(f"SELECT COUNT(*) FROM {tabela} WHERE usuario_id = ?", (usuario_id,)).fetchone()[0]
            for tabela, chave in _TABELAS_DO_USUARIO
        }
    finally:
        conexao.close()


def conferir_senha_para_exclusao(usuario_id, senha):
    """
    Passo da senha atual da exclusão: aceita senhas antigas, em qualquer
    formato, e devolve a PendenciaExclusaoUsuario. SenhaAtualIncorretaError se
    não conferir; ContaNaoEncontradaError se o usuário não existir.
    """
    conexao = conectar()
    try:
        linha = conexao.execute("SELECT senha_hash FROM usuarios WHERE id = ?", (usuario_id,)).fetchone()
    finally:
        conexao.close()
    if linha is None:
        raise ContaNaoEncontradaError()
    if not isinstance(senha, str) or not _verificar_senha(senha, linha[0]):
        raise SenhaAtualIncorretaError()
    return PendenciaExclusaoUsuario(usuario_id, _impressao_senha(linha[0]))


def excluir_usuario(pendencia):
    """
    RF43/5.39: apaga definitivamente, em uma única transação, o usuário da
    pendência e as suas contas, séries e categorias. Logo após o BEGIN
    IMMEDIATE, relê o usuário e confere a impressão da senha:
    ContaNaoEncontradaError se ele não existir mais,
    SenhaAlteradaDuranteOperacaoError se a senha mudou desde a conferência.
    Em qualquer recusa ou falha nada é apagado. Os outros usuários não são
    tocados. Devolve as quantidades removidas.
    """
    if type(pendencia) is not PendenciaExclusaoUsuario:
        raise TypeError("a exclusão precisa da pendência de conferir_senha_para_exclusao()")
    conexao = conectar()
    conexao.isolation_level = None  # controle explícito da transação
    try:
        conexao.execute("PRAGMA secure_delete = ON;")
        cursor = conexao.cursor()
        cursor.execute("BEGIN IMMEDIATE;")
        linha = cursor.execute(
            "SELECT senha_hash FROM usuarios WHERE id = ?", (pendencia.usuario_id,),
        ).fetchone()
        if linha is None:
            raise ContaNaoEncontradaError()
        senha_hash = linha[0]
        if not secrets.compare_digest(_impressao_senha(senha_hash), pendencia.impressao_senha):
            raise SenhaAlteradaDuranteOperacaoError()
        # Pagamentos parciais: pagamentos e marcas de histórico das contas do usuário
        _apagar_pagamentos(cursor, "usuario_id = ?", (pendencia.usuario_id,))
        # Sino 6.12 (v11): complementos das contas e séries do usuário, antes delas.
        _apagar_complementos_de_contas(cursor, "usuario_id = ?", (pendencia.usuario_id,))
        _apagar_complementos_de_series(cursor, "usuario_id = ?", (pendencia.usuario_id,))
        if _tabela_existe(cursor, TABELA_F1_COMPETENCIAS_EXCLUIDAS):  # F1 À Vista (v13): antes das supercontas
            cursor.execute("DELETE FROM f1_competencias_excluidas WHERE superconta_id IN "
                           "(SELECT id FROM f1_supercontas WHERE usuario_id = ?)", (pendencia.usuario_id,))
        if _tabela_existe(cursor, TABELA_F1_FECHAMENTO_PADROES):  # Sino 6.16 (v14): antes das supercontas
            cursor.execute("DELETE FROM f1_fechamento_padroes WHERE superconta_id IN "
                           "(SELECT id FROM f1_supercontas WHERE usuario_id = ?)", (pendencia.usuario_id,))
        if _tabela_existe(cursor, TABELA_F1_SUPERCONTAS):  # F1 (v12): depois dos vínculos, antes das categorias
            cursor.execute("DELETE FROM f1_supercontas WHERE usuario_id = ?", (pendencia.usuario_id,))
        removidos = {}
        for tabela, chave in _TABELAS_DO_USUARIO:
            cursor.execute(f"DELETE FROM {tabela} WHERE usuario_id = ?", (pendencia.usuario_id,))
            removidos[chave] = cursor.rowcount
        # 5.53: os registros de aceite por versão são dados da conta de usuário.
        cursor.execute(f"DELETE FROM {TABELA_ACEITES} WHERE usuario_id = ?", (pendencia.usuario_id,))
        cursor.execute(
            "DELETE FROM usuarios WHERE id = ? AND senha_hash = ?", (pendencia.usuario_id, senha_hash),
        )
        if cursor.rowcount != 1:
            raise SenhaAlteradaDuranteOperacaoError()
        cursor.execute("COMMIT;")
        return removidos
    except BaseException:
        _reverter_transacao(conexao)
        raise
    finally:
        conexao.close()


def definir_tema(usuario_id, tema):
    """
    RF40/5.36: grava a preferência de tema do usuário ("claro" ou
    "escuro"). Qualquer outro valor levanta ValueError sem gravar nada.
    Retorna True se gravou, False se o usuário não existir.
    """
    if tema not in TEMAS:
        raise ValueError(f"tema inválido: {tema!r} (aceitos: {', '.join(TEMAS)})")

    conexao = conectar()
    try:
        cursor = conexao.execute("UPDATE usuarios SET tema = ? WHERE id = ?", (tema, usuario_id))
        conexao.commit()
        return cursor.rowcount == 1
    finally:
        conexao.close()


# RF14/5.11: catálogo pré-criado, disponível "desde o primeiro acesso... não é
# necessário criá-las manualmente". Emoji = primeira sugestão de cada linha de
# SUGESTOES_EMOJI_CATEGORIA (backend/main.py).
# 6.13 (E1, catálogo aprovado pela autora em 11/11): 16 categorias -- 7 renomeadas
# (Casa -> Moradia, Automóvel -> Transporte, Faculdade -> Estudos, Academia ->
# Esportes, Streaming -> Assinaturas, Creche -> Crianças, Outro -> Outros), ícones
# revistos e 5 novas no fim (Mercado, Lanches, Animais, Compras, Finanças). Vale
# para usuários novos; categorias já gravadas não mudam por esta lista.
CATEGORIAS_PRE_CRIADAS = [
    ("Moradia", "\U0001F3E0"),            # 🏠
    ("Transporte", "\U0001F697"),         # 🚗
    ("Lazer", "\U0001F3A1"),              # 🎡
    ("Estudos", "\U0001F4DA"),            # 📚
    ("Esportes", "\U0001F3CB\uFE0F"),     # 🏋️
    ("Saúde", "\U0001F3E5"),              # 🏥
    ("Cartão de crédito", "\U0001F4B3"),  # 💳
    ("Beleza", "\U0001F484"),             # 💄
    ("Assinaturas", "\U0001F4FA"),        # 📺
    ("Crianças", "\U0001F476"),           # 👶
    ("Outros", "\U0001F4E6"),             # 📦
    ("Mercado", "\U0001F6D2"),            # 🛒
    ("Lanches", "\U0001F354"),            # 🍔
    ("Animais", "\U0001F43E"),            # 🐾
    ("Compras", "\U0001F6CD\uFE0F"),      # 🛍️
    ("Finanças", "\U0001F4B0"),           # 💰
]

# RF18/5.13: "paleta de até 30 cores... valores exatos não são fixados nesta
# ERS como decisão definitiva". Posições FIXAS (30 até a E2 da F1 À Vista; hoje 32), em progressão de matiz
# (azuis -> índigos -> violetas/roxos -> rosas -> vermelhos/corais -> laranjas
# -> amarelos -> verdes -> turquesas -> ciano) -- revisão visual da usuária
# pós-Bloco 1. A ORDEM É A FONTE DE VERDADE da apresentação visual: o
# seletor de cores (montar_paleta() em backend/main.py) só filtra cores já
# em uso, nunca reordena -- uma cor liberada por edição/exclusão de
# categoria volta a aparecer exatamente nesta mesma posição, nunca no
# início/fim da lista renderizada. As 16 cores de CORES_CATEGORIAS_PRE_CRIADAS
# (abaixo) são um subconjunto desta lista -- existe uma única paleta oficial
# (32 cores desde a E2 da F1 À Vista), e as categorias pré-criadas usam 16 delas.
#
# F1 À Vista, E2 (ressalva 1, alternativa C aprovada em 26/11/2026): 32 cores.
# As 30 anteriores ficam (mesmos valores e mesma ordem entre si) e entram duas
# novas, cada uma na sua faixa de matiz: fúcsia #E040FB (depois do lilás) e
# marrom #795548 (entre os laranjas). Motivo: as duas categorias padrão das
# supercontas usam cor da paleta e não contam no limite de 30 personalizáveis
# -- com 30 + 2 categorias e cores distintas, a paleta precisa de 32.
PALETA_CORES_CATEGORIAS = [
    "#64B5F6", "#1976D2", "#0277BD", "#3F51B5", "#5C6BC0",
    "#A990D8", "#7E57C2", "#8E24AA", "#CE93D8", "#E040FB",
    "#C2185B", "#EC407A", "#F48FB1", "#E53935", "#EF5350",
    "#F3756A", "#EF9A9A", "#FF7043", "#FFAB91", "#F57C00",
    "#795548", "#FFA000", "#FFD54F", "#FBC02D", "#AFB42B",
    "#96E199", "#43A047", "#00897B", "#80CBC4", "#77E3D3",
    "#0097A7", "#00ACC1",
]
CORES_NOVAS_DA_PALETA_E2 = ("#E040FB", "#795548")

# Cor de cada uma das 16 categorias pré-criadas (5.11/5.13), definida
# EXPLICITAMENTE por categoria -- mesma ordem de CATEGORIAS_PRE_CRIADAS.
# Cada valor aqui é uma das cores de PALETA_CORES_CATEGORIAS (não uma cor
# externa), mas a ASSOCIAÇÃO categoria->cor é deliberadamente desacoplada da
# posição de cada HEX na paleta (que existe só para a ordem visual do
# seletor). Reordenar a paleta acima nunca muda estas associações nem afeta
# categorias já existentes no banco -- só rege a cor atribuída a usuários
# novos via inicializar_categorias_padrao().
CORES_CATEGORIAS_PRE_CRIADAS = [
    "#96E199",  # Moradia
    "#FFD54F",  # Transporte
    "#FFAB91",  # Lazer
    "#64B5F6",  # Estudos
    "#CE93D8",  # Esportes
    "#80CBC4",  # Saúde
    "#A990D8",  # Cartão de crédito
    "#F48FB1",  # Beleza
    "#F3756A",  # Assinaturas
    "#77E3D3",  # Crianças
    "#EF9A9A",  # Outros
    "#43A047",  # Mercado
    "#F57C00",  # Lanches
    "#FBC02D",  # Animais
    "#8E24AA",  # Compras
    "#00897B",  # Finanças
]

LIMITE_CATEGORIAS_POR_USUARIO = 30  # 5.11, contando as pré-criadas; E2 (D03): sem as padrão das supercontas

# 5.13/5.25 (Etapa 5): cinza reservado ao agrupamento "Sem categoria" --
# nenhuma categoria pode usá-lo (não está na paleta, e a gravação recusa).
# backend/cores.py (`sem_categoria`) usa exatamente este valor.
COR_RESERVADA_SEM_CATEGORIA = "#888780"


class CorReservadaError(ValueError):
    """Tentativa de gravar o cinza reservado a "Sem categoria" (5.13)."""

    def __init__(self):
        super().__init__("o cinza é reservado para 'Sem categoria' e não pode ser usado por uma categoria")


def _recusar_cor_reservada(cor):
    if cor is not None and str(cor).strip().upper() == COR_RESERVADA_SEM_CATEGORIA:
        raise CorReservadaError()


def cores_de_exibicao(categorias):
    """
    Etapa 5: cor de cada categoria nos gráficos, {categoria_id: cor}. A cor
    gravada é usada como está; uma categoria sem cor recebe, só para a
    exibição (nada é gravado), uma cor da paleta que nenhuma categoria do
    usuário usa -- na ordem da paleta, distribuídas por ordem de id. Assim a
    cor é estável entre períodos e nunca é o cinza reservado. Pelo limite
    de 30 personalizáveis + 2 padrão (32 cores) sempre há cor livre; se um banco legado passar do
    limite, a paleta é reaproveitada em ciclo (a legenda desambigua pelo nome).
    """
    usadas = {c["cor"].upper() for c in categorias if c.get("cor")}
    livres = [cor for cor in PALETA_CORES_CATEGORIAS if cor.upper() not in usadas] or list(PALETA_CORES_CATEGORIAS)
    sem_cor = sorted(c["id"] for c in categorias if not c.get("cor"))
    resultado = {c["id"]: c["cor"] for c in categorias if c.get("cor")}
    resultado.update({categoria_id: livres[i % len(livres)] for i, categoria_id in enumerate(sem_cor)})
    return resultado


def _proxima_cor_disponivel(cursor, usuario_id, ignorar_categoria_id=None):
    """Primeira cor da paleta ainda não usada por outra categoria do usuário (5.13)."""
    sql = "SELECT cor FROM categorias WHERE usuario_id = ? AND cor IS NOT NULL"
    parametros = [usuario_id]
    if ignorar_categoria_id is not None:
        sql += " AND id != ?"
        parametros.append(ignorar_categoria_id)
    cursor.execute(sql, parametros)
    cores_em_uso = {linha[0] for linha in cursor.fetchall()}
    for cor in PALETA_CORES_CATEGORIAS:
        if cor not in cores_em_uso:
            return cor
    return None


def criar_categoria(usuario_id, nome, icone=None, cor=None):
    """
    RF14/RF18 (5.11/5.13): cria uma categoria para o usuário.

    Respeita o limite de 30 categorias por usuário (contando as
    pré-criadas) -- levanta ValueError se já atingido. Se `cor` não for
    informada, atribui automaticamente a primeira cor disponível da
    paleta; se for informada e já estiver em uso por outra categoria do
    mesmo usuário, ou se não houver nenhuma cor disponível para
    atribuição automática, a chamada é rejeitada (levanta ValueError) --
    nunca falha silenciosamente nem atribui cor duplicada.

    Nome com no máximo 30 caracteres (5.11/5.23): acima disso levanta
    `LimiteDeCaracteresError` (subclasse de ValueError) sem gravar nada.

    Operação transacional. Retorna o id da categoria criada. O cinza
    reservado a "Sem categoria" é recusado (`CorReservadaError`, 5.13).

    E2 (D03): as categorias padrão das supercontas não contam no limite, e
    os nomes delas são reservados (`NomeReservadoError`).
    """
    validar_limite("nome_categoria", nome, LIMITE_NOME_CATEGORIA)
    _recusar_cor_reservada(cor)
    _recusar_nome_reservado(nome)

    conexao = sqlite3.connect(NOME_DO_BANCO)
    conexao.isolation_level = None  # controle explícito de transação (BEGIN/COMMIT/ROLLBACK)
    conexao.execute("PRAGMA foreign_keys = ON;")
    cursor = conexao.cursor()
    try:
        if _contar_personalizaveis(cursor, usuario_id) >= LIMITE_CATEGORIAS_POR_USUARIO:
            raise ValueError(
                f"limite de {LIMITE_CATEGORIAS_POR_USUARIO} categorias atingido "
                f"para o usuário {usuario_id}"
            )

        if cor is not None:
            cursor.execute(
                "SELECT COUNT(*) FROM categorias WHERE usuario_id = ? AND cor = ?",
                (usuario_id, cor),
            )
            if cursor.fetchone()[0] > 0:
                raise ValueError(f"cor {cor!r} já está em uso por outra categoria deste usuário")
        else:
            cor = _proxima_cor_disponivel(cursor, usuario_id)
            if cor is None:
                raise ValueError(f"nenhuma cor disponível na paleta para o usuário {usuario_id}")

        try:
            cursor.execute("BEGIN;")
            cursor.execute(
                "INSERT INTO categorias (usuario_id, nome, icone, cor) VALUES (?, ?, ?, ?)",
                (usuario_id, nome, icone, cor),
            )
            novo_id = cursor.lastrowid
            cursor.execute("COMMIT;")
        except Exception:
            cursor.execute("ROLLBACK;")
            raise
    finally:
        conexao.close()

    return novo_id


def inicializar_categorias_padrao(usuario_id):
    """
    RF14 (5.11): cria as 16 categorias pré-criadas para um usuário, cada
    uma com emoji sugerido (5.12) e cor própria da paleta (5.13). Pensada
    para ser chamada uma vez ao cadastrar o usuário (RF01) -- o catálogo
    fica disponível "desde o primeiro acesso... não é necessário
    criá-las manualmente".

    Idempotente: se o usuário já tiver qualquer categoria (deste
    catálogo ou não), não faz nada -- evita duplicar caso seja chamada
    de novo. Operação transacional. Retorna a lista de ids criados, ou
    lista vazia se o usuário já tinha categorias.
    """
    conexao = sqlite3.connect(NOME_DO_BANCO)
    conexao.isolation_level = None  # controle explícito de transação (BEGIN/COMMIT/ROLLBACK)
    conexao.execute("PRAGMA foreign_keys = ON;")
    cursor = conexao.cursor()
    try:
        cursor.execute("SELECT COUNT(*) FROM categorias WHERE usuario_id = ?", (usuario_id,))
        if cursor.fetchone()[0] > 0:
            return []

        try:
            cursor.execute("BEGIN;")
            ids_criados = _inserir_categorias_padrao(cursor, usuario_id)
            cursor.execute("COMMIT;")
        except Exception:
            cursor.execute("ROLLBACK;")
            raise
    finally:
        conexao.close()

    return ids_criados


def _inserir_categorias_padrao(cursor, usuario_id):
    """Insere o catálogo pré-criado na transação de quem chama; devolve os ids do catálogo. E2 (D03): no
    schema v13, a "Cartão de crédito" do catálogo já nasce marcada como categoria padrão das supercontas;
    AV02 (27/11/2026): a "Compras à vista" também é criada aqui (fora da lista devolvida, que continua a
    do catálogo de 16)."""
    ids_criados = []
    for indice, (nome, icone) in enumerate(CATEGORIAS_PRE_CRIADAS):
        cursor.execute(
            "INSERT INTO categorias (usuario_id, nome, icone, cor) VALUES (?, ?, ?, ?)",
            (usuario_id, nome, icone, CORES_CATEGORIAS_PRE_CRIADAS[indice]),
        )
        ids_criados.append(cursor.lastrowid)
    if _coluna_existe(cursor, "categorias", "chave"):
        _garantir_categorias_padrao_no_cursor(cursor, usuario_id)
    return ids_criados


def listar_categorias(usuario_id):
    """Todas as categorias do usuário, por nome. `padrao` (E2, D03): True nas categorias padrão das
    supercontas ("Cartão de crédito" e "Compras à vista"), que a interface mostra sem editar/excluir e
    não oferece nos seletores; elas continuam aqui porque os gráficos, Início e Detalhes precisam do
    nome, do ícone e da cor delas."""
    conexao = conectar()
    cursor = conexao.cursor()
    chave = "chave" if _coluna_existe(cursor, "categorias", "chave") else "NULL"
    cursor.execute(
        f"SELECT id, nome, icone, cor, {chave} FROM categorias WHERE usuario_id = ? ORDER BY nome",
        (usuario_id,),
    )
    linhas = cursor.fetchall()
    conexao.close()
    return [{"id": l[0], "nome": l[1], "icone": l[2], "cor": l[3], "padrao": l[4] is not None, "chave": l[4]}
            for l in linhas]


def _chave_alfabetica(nome):
    """AV02 (27/11/2026): ordem alfabética da tela Categorias -- sem distinguir maiúsculas nem acentos
    ("Água" junto de "Animais", não depois de "Viagem"); empate desfeito pelo nome original."""
    sem_acentos = "".join(c for c in unicodedata.normalize("NFD", str(nome or "")) if not unicodedata.combining(c))
    return (" ".join(sem_acentos.split()).casefold(), str(nome or ""))


def ordenar_categorias_da_tela(categorias):
    """AV02 (27/11/2026): ordem obrigatória da tela Categorias -- "Cartão de crédito", "Compras à vista" e
    as demais em ordem alfabética. Recebe a lista de `listar_categorias`; não muda nada no banco."""
    posicao = {chave: i for i, chave in enumerate(CHAVES_CATEGORIAS_PADRAO)}
    return sorted(categorias, key=lambda c: (0, posicao[c["chave"]], "") if c.get("chave") in posicao
                  else (1, 0, _chave_alfabetica(c["nome"])))


def categoria_padrao_da_modalidade(usuario_id, modalidade):
    """AV03 (27/11/2026): a categoria padrão da modalidade ('credito' ou 'avista') do usuário, como em
    `listar_categorias`, só para exibir (nunca cria). Sem ela (banco antes da rotina), None."""
    chave = CATEGORIA_DA_MODALIDADE[modalidade]
    return next((c for c in listar_categorias(usuario_id) if c["chave"] == chave), None)


# ------------------------------------------------------------------
#  E2 (F1 À Vista, 25/11/2026): categorias padrão das supercontas (D03/D04)
#
#  "Cartão de crédito" (modalidade crédito) e "Compras à vista" (modalidade à
#  vista) são categorias comuns do usuário marcadas por `categorias.chave`
#  (schema v13). Regras:
#    * reaproveitamento: uma categoria existente com o nome (ignorando
#      maiúsculas e espaços) é marcada, mantendo id, ícone e cor; havendo mais
#      de uma, a de menor id (as outras seguem como categorias comuns);
#    * criação: AV02 (27/11/2026) -- as duas existem sempre, para todos os
#      usuários, com ou sem supercontas (antes: só quando uma superconta da
#      modalidade precisava dela). No cadastro, a "Cartão de crédito" do
#      catálogo já nasce marcada e a "Compras à vista" é criada; a rotina de
#      inicialização cria as que faltarem para os usuários existentes;
#    * atribuição: a superconta recebe a categoria da sua modalidade;
#    * proteção: nome, ícone, cor e exclusão (editar_categoria/excluir_categoria
#      recusam); os nomes são reservados (criar/renomear recusam);
#    * fora do limite de 30 categorias personalizáveis.
#  A proteção fica no código (não há bloqueio no banco): excluir_usuario apaga
#  as categorias do usuário, inclusive as padrão.
# ------------------------------------------------------------------
CATEGORIAS_PADRAO = {
    # chave: (nome, ícone, cor). A cor é a preferida; se outra categoria do usuário já a usa, vale a
    # primeira livre da paleta (sem cor livre, fica sem cor gravada e os gráficos atribuem uma).
    "cartao_credito": ("Cartão de crédito", "\U0001F4B3", "#A990D8"),  # 💳, as do catálogo pré-criado
    "compras_avista": ("Compras à vista", "\U0001F4B5", "#1976D2"),    # 💵
}
CATEGORIA_DA_MODALIDADE = {"credito": "cartao_credito", "avista": "compras_avista"}
MENSAGEM_CATEGORIA_PROTEGIDA = ("“{nome}” é uma categoria padrão das supercontas e não pode ser editada "
                                "nem excluída.")
MENSAGEM_NOME_RESERVADO = "“{nome}” é o nome de uma categoria padrão das supercontas. Escolha outro nome."


class CategoriaProtegidaError(ValueError):
    """Edição ou exclusão de uma categoria padrão das supercontas (E2, D03)."""

    def __init__(self, nome):
        super().__init__(MENSAGEM_CATEGORIA_PROTEGIDA.format(nome=nome))


class NomeReservadoError(ValueError):
    """Criar ou renomear uma categoria com o nome de uma categoria padrão (E2, D03)."""

    def __init__(self, nome):
        super().__init__(MENSAGEM_NOME_RESERVADO.format(nome=nome))


def _nome_de_categoria_normalizado(nome):
    """Comparação de nomes das categorias padrão: ignora maiúsculas e espaços extras (não acentos)."""
    return " ".join(str(nome or "").split()).casefold()


NOMES_RESERVADOS = {_nome_de_categoria_normalizado(nome): nome for nome, _, _ in CATEGORIAS_PADRAO.values()}


def _recusar_nome_reservado(nome, nome_atual=None):
    """Recusa um nome reservado. `nome_atual`: na edição, manter o próprio nome (uma categoria comum
    legada que já tinha um desses nomes, quando outra foi a escolhida) não é recusado."""
    normalizado = _nome_de_categoria_normalizado(nome)
    if normalizado in NOMES_RESERVADOS and normalizado != _nome_de_categoria_normalizado(nome_atual):
        raise NomeReservadoError(NOMES_RESERVADOS[normalizado])


def _categoria_padrao_no_cursor(cursor, usuario_id, chave, criar):
    """(id, o que foi feito) da categoria padrão `chave` do usuário: a já marcada ("existente"); senão a
    existente com o nome, marcada agora ("marcada"); senão, com `criar`, uma nova ("criada"). Sem `criar`
    e sem nenhuma das duas, (None, None). Só grava o necessário."""
    linha = cursor.execute("SELECT id FROM categorias WHERE usuario_id = ? AND chave = ?",
                           (usuario_id, chave)).fetchone()
    if linha:
        return linha[0], "existente"
    nome, icone, cor = CATEGORIAS_PADRAO[chave]
    alvo = _nome_de_categoria_normalizado(nome)
    for categoria_id, nome_existente in cursor.execute(
            "SELECT id, nome FROM categorias WHERE usuario_id = ? AND chave IS NULL ORDER BY id",
            (usuario_id,)).fetchall():
        if _nome_de_categoria_normalizado(nome_existente) == alvo:
            cursor.execute("UPDATE categorias SET chave = ? WHERE id = ?", (chave, categoria_id))
            return categoria_id, "marcada"
    if not criar:
        return None, None
    if cursor.execute("SELECT 1 FROM categorias WHERE usuario_id = ? AND upper(cor) = upper(?)",
                      (usuario_id, cor)).fetchone():
        cor = _proxima_cor_disponivel(cursor, usuario_id)
    cursor.execute("INSERT INTO categorias (usuario_id, nome, icone, cor, chave) VALUES (?, ?, ?, ?, ?)",
                   (usuario_id, nome, icone, cor, chave))
    return cursor.lastrowid, "criada"


def categoria_da_modalidade_no_cursor(cursor, usuario_id, modalidade):
    """Id da categoria padrão da modalidade ('credito' ou 'avista'), criando-a se faltar. Para quem
    cria uma superconta, na transação dela."""
    return _categoria_padrao_no_cursor(cursor, usuario_id, CATEGORIA_DA_MODALIDADE[modalidade], criar=True)[0]


def _garantir_categorias_padrao_no_cursor(cursor, usuario_id):
    """Marca/cria as categorias padrão do usuário e atribui a de cada modalidade às supercontas dele.
    AV02 (27/11/2026): as duas são garantidas sempre, mesmo sem nenhuma superconta (reaproveitando a
    existente com o nome, como na E2). Idempotente: na segunda vez não grava nada. Devolve o que mudou."""
    mudancas = {"marcadas": 0, "criadas": 0, "supercontas": 0}
    tem_supercontas = _tabela_existe(cursor, TABELA_F1_SUPERCONTAS)
    for modalidade, chave in CATEGORIA_DA_MODALIDADE.items():
        categoria_id, feito = _categoria_padrao_no_cursor(cursor, usuario_id, chave, criar=True)
        if feito in ("marcada", "criada"):
            mudancas[feito + "s"] += 1
        if tem_supercontas:
            cursor.execute("UPDATE f1_supercontas SET categoria_id = ? WHERE usuario_id = ? AND modalidade = ? "
                           "AND categoria_id IS NOT ?", (categoria_id, usuario_id, modalidade, categoria_id))
            mudancas["supercontas"] += cursor.rowcount
    return mudancas


def garantir_categorias_padrao(caminho_banco=None):
    """
    E2 (D03/D04): rotina idempotente das categorias padrão, para todos os usuários, chamada na
    inicialização do app logo depois de `preparar_banco()` (exige o schema v13). Numa transação só
    (BEGIN IMMEDIATE; qualquer falha desfaz tudo). Quando não há nada a fazer, nenhuma linha é
    gravada e o arquivo do banco não muda. Devolve {"marcadas", "criadas", "supercontas"}.
    """
    conexao = sqlite3.connect(caminho_banco or NOME_DO_BANCO)
    conexao.isolation_level = None
    conexao.execute("PRAGMA foreign_keys = ON;")
    cursor = conexao.cursor()
    try:
        if not _coluna_existe(cursor, "categorias", "chave"):
            raise RuntimeError("as categorias padrão exigem o schema v13 (rode preparar_banco antes)")
        total = {"marcadas": 0, "criadas": 0, "supercontas": 0}
        cursor.execute("BEGIN IMMEDIATE;")
        try:
            for (usuario_id,) in cursor.execute("SELECT id FROM usuarios ORDER BY id").fetchall():
                for chave_total, valor in _garantir_categorias_padrao_no_cursor(cursor, usuario_id).items():
                    total[chave_total] += valor
            cursor.execute("COMMIT;")
        except BaseException:
            cursor.execute("ROLLBACK;")
            raise
    finally:
        conexao.close()
    return total


def contar_categorias_personalizaveis(usuario_id):
    """Categorias que contam no limite de 30 (5.11): todas, menos as padrão das supercontas (D03)."""
    conexao = conectar()
    try:
        cursor = conexao.cursor()
        return _contar_personalizaveis(cursor, usuario_id)
    finally:
        conexao.close()


def _contar_personalizaveis(cursor, usuario_id):
    filtro = " AND chave IS NULL" if _coluna_existe(cursor, "categorias", "chave") else ""
    return cursor.execute(f"SELECT COUNT(*) FROM categorias WHERE usuario_id = ?{filtro}", (usuario_id,)).fetchone()[0]


def _ajustar_dia(ano, mes, dia):
    """Reduz `dia` ao último dia válido de `ano/mes`, se necessário (ex.: 31 -> 28/29 em fevereiro)."""
    ultimo_dia_do_mes = monthrange(ano, mes)[1]
    return min(dia, ultimo_dia_do_mes)


def _somar_mes(ano, mes, dia):
    mes += 1
    if mes > 12:
        mes = 1
        ano += 1
    dia_ajustado = _ajustar_dia(ano, mes, dia)
    return date(ano, mes, dia_ajustado).isoformat()


def _somar_ano(ano, mes_ancora, dia_ancora):
    """
    Próxima ocorrência anual a partir de `ano`, sem arrasto (ERS 5.2.2):
    sempre recalcula a partir de `mes_ancora`/`dia_ancora` fixos (nunca do
    dia já ajustado de uma ocorrência anterior), então 29/02 é ajustado
    para 28/02 em ano não bissexto, mas volta a 29/02 assim que o próximo
    ano bissexto chega — a data-âncora em si nunca muda.
    """
    proximo_ano = ano + 1
    dia_ajustado = _ajustar_dia(proximo_ano, mes_ancora, dia_ancora)
    return date(proximo_ano, mes_ancora, dia_ajustado).isoformat()


def _validar_textos_conta(nome=None, descricao=None):
    """5.23: valida só os textos que serão gravados (`None` = não enviado)."""
    if nome is not None:
        validar_limite("nome_conta", nome, LIMITE_NOME_CONTA)
    if descricao is not None:
        validar_limite("descricao", descricao, LIMITE_DESCRICAO)


def criar_conta_unica(usuario_id, nome, valor, data_vencimento, categoria_id=None, descricao=None):
    """
    Cria uma conta avulsa (RF04/RF10 — tipo Única): uma única linha em
    `contas`, sem série. `serie_id` fica `NULL` e nenhum registro é criado
    em `series_recorrencia`.

    `descricao` é opcional (5.22) e gravada já normalizada (sem espaços nas
    bordas; vazia vira NULL). Nome acima de 30 ou descrição acima de 250
    caracteres levantam `LimiteDeCaracteresError` sem gravar nada (5.23;
    limite da descrição: 1000 pela v7.0, 5.45; 250 desde a 6.12).
    """
    descricao = normalizar_descricao(descricao)
    _validar_textos_conta(nome, descricao)

    conexao = conectar()
    cursor = conexao.cursor()
    cursor.execute(
        """
        INSERT INTO contas (usuario_id, categoria_id, nome, valor, data_vencimento, status, descricao)
        VALUES (?, ?, ?, ?, ?, 'pendente', ?)
        """,
        (usuario_id, categoria_id, nome, valor, data_vencimento, descricao),
    )
    novo_id = cursor.lastrowid
    conexao.commit()
    conexao.close()
    return novo_id


def _avancar_ate_limite(avancar, data_referencia, limite_ano, limite_mes):
    """
    Datas seguintes a (mas sem incluir) `data_referencia`, avançando via
    `avancar(ano, mes) -> proxima_data_iso`, até `limite_ano`/`limite_mes`
    inclusive. Lista vazia se `data_referencia` já está no limite ou além
    dele. Cada chamada de `avancar` recalcula a partir do ano/mês atuais —
    quem fecha `avancar` (mensal: `_somar_mes`; anual: `_somar_ano`) é
    responsável por manter o dia/mês-âncora fixos, garantindo "sem
    arrasto" (5.2).
    """
    datas = []
    ultima = data_referencia
    while True:
        ano_atual, mes_atual, _ = map(int, ultima.split("-"))
        proxima = avancar(ano_atual, mes_atual)
        ano_proxima, mes_proxima, _ = map(int, proxima.split("-"))
        if (ano_proxima, mes_proxima) > (limite_ano, limite_mes):
            break
        datas.append(proxima)
        ultima = proxima
    return datas


def _gerar_datas_ocorrencias(frequencia, data_inicio, data_termino):
    """
    Lista de datas (ISO, em ordem) da ocorrência-âncora (`data_inicio`) até
    onde a geração inicial da série deve chegar, sem arrasto (5.2).

    Com `data_termino` ("AAAA-MM"): gera até esse mês, inclusive, sem
    limite de 12 meses (5.3/CT34) — mesmo critério (comparação de ano/mês)
    já usado pelo modelo anterior para "conta fixa".

    Sem `data_termino`: gera até o horizonte inicial de "os 12 meses
    seguintes à ocorrência-âncora" (5.3/9.4/CT07). Isso é uma janela de
    calendário — 12 meses corridos a partir da âncora, ou seja, até
    ano_ancora+1/mes_ancora inclusive — e não uma contagem fixa de
    ocorrências: numa série mensal essa janela produz 12 ocorrências além
    da âncora (uma por mês); numa série anual, a próxima ocorrência já cai
    exatamente na borda dessa janela (12 meses = 1 ano depois), então
    produz só mais 1. É só o horizonte inicial, não o fim da recorrência —
    a série continua aberta e a extensão contínua fica a cargo da geração
    sob demanda (`gerar_ocorrencias_sob_demanda`, seção 5.20).
    """
    ano_ancora, mes_ancora, dia_ancora = map(int, data_inicio.split("-"))
    avancar = (
        (lambda ano, mes: _somar_mes(ano, mes, dia_ancora))
        if frequencia == "mensal"
        else (lambda ano, mes: _somar_ano(ano, mes_ancora, dia_ancora))
    )

    if data_termino is not None:
        limite_ano, limite_mes = map(int, data_termino.split("-"))
    else:
        limite_ano, limite_mes = ano_ancora + 1, mes_ancora

    return [data_inicio] + _avancar_ate_limite(avancar, data_inicio, limite_ano, limite_mes)


def _competencia(data_iso):
    """Competência (AAAA-MM) de uma data ISO."""
    return data_iso[:7]


def _inserir_ocorrencia(cursor, usuario_id, categoria_id, serie_id, nome, valor, data, descricao,
                        posicao=None):
    """
    Nova ocorrência pendente de série, na vaga `data` (vencimento real =
    vaga). Sem `posicao`, entra com NULL e ganha a posição na próxima
    `_renumerar_segmento` da mesma transação.
    """
    cursor.execute(
        """
        INSERT INTO contas
            (usuario_id, categoria_id, serie_id, nome, valor, data_vencimento, status, descricao,
             posicao, data_prevista)
        VALUES (?, ?, ?, ?, ?, ?, 'pendente', ?, ?, ?)
        """,
        (usuario_id, categoria_id, serie_id, nome, valor, data, descricao, posicao, data),
    )
    return cursor.lastrowid


def _renumerar_segmento(cursor, serie_id, apos_posicao):
    """
    Etapa 2b, invariante I3: as ocorrências da série com posição maior que
    `apos_posicao` (e as recém-inseridas, com posição NULL) passam a ter
    posições apos_posicao+1, +2, ... na ordem (data_prevista, id). As
    posições até `apos_posicao` (a âncora e tudo antes dela) nunca mudam.
    Duas fases (primeiro -id, depois o valor final) para o índice UNIQUE
    (serie_id, posicao) nunca colidir no meio da transação.
    """
    filtro = "serie_id = ? AND (posicao > ? OR posicao IS NULL)"
    cursor.execute(f"SELECT id FROM contas WHERE {filtro} ORDER BY data_prevista, id",
                   (serie_id, apos_posicao))
    ids = [linha[0] for linha in cursor.fetchall()]
    cursor.execute(f"UPDATE contas SET posicao = -id WHERE {filtro}", (serie_id, apos_posicao))
    for posicao, conta_id in enumerate(ids, start=apos_posicao + 1):
        cursor.execute("UPDATE contas SET posicao = ? WHERE id = ?", (posicao, conta_id))


def _grade_a_partir_da_vaga(frequencia, dia_ancora, mes_ancora, vaga, data_termino):
    """
    D1, variante "d" (Etapa 2b): nova grade ao alterar a frequência a partir
    de uma ocorrência cuja VAGA é `vaga`. O dia (e o mês, se anual) vêm do
    vencimento real da selecionada; as novas vagas começam na competência
    seguinte à vaga dela, até o término (ou 12 meses depois da vaga, se
    aberta). Sem vencimento movido para outro mês, é exatamente a grade que
    `_gerar_datas_ocorrencias` gera a partir do vencimento.

    Retorna (data_inicio da grade, [datas das novas vagas]).
    """
    vaga_data = date.fromisoformat(vaga)
    if frequencia == "mensal":
        ano, mes = vaga_data.year, vaga_data.month
        avancar = lambda a, m: _somar_mes(a, m, dia_ancora)  # noqa: E731
    else:
        ano = vaga_data.year if mes_ancora <= vaga_data.month else vaga_data.year - 1
        mes = mes_ancora
        avancar = lambda a, m: _somar_ano(a, mes_ancora, dia_ancora)  # noqa: E731
    base = date(ano, mes, _ajustar_dia(ano, mes, dia_ancora)).isoformat()
    if data_termino is not None:
        limite_ano, limite_mes = map(int, data_termino.split("-"))
    else:
        limite_ano, limite_mes = vaga_data.year + 1, vaga_data.month
    return base, _avancar_ate_limite(avancar, base, limite_ano, limite_mes)


def _vaga_na_grade(data_prevista, frequencia, mes_ancora, data_termino):
    """
    D2/D4: a vaga pertence à grade atual da série? Não pertence quando está
    além do término ou, numa série anual, em outro mês que não o da âncora
    (ex.: uma editada preservada depois de mensal -> anual).
    """
    if data_termino is not None and _competencia(data_prevista) > data_termino:
        return False
    return frequencia == "mensal" or int(data_prevista[5:7]) == mes_ancora


def _competencias_ocupadas(cursor, serie_id, apos_posicao):
    """Competências previstas já ocupadas por ocorrências depois de `apos_posicao`."""
    cursor.execute(
        "SELECT data_prevista FROM contas WHERE serie_id = ? AND posicao > ?",
        (serie_id, apos_posicao),
    )
    return {_competencia(linha[0]) for linha in cursor.fetchall()}


def _mesmo_mes_com_dia(data_iso, dia):
    """A data no mesmo mês e ano de `data_iso`, com o `dia` ajustado ao mês (31 -> 28/29/30)."""
    ano, mes = int(data_iso[:4]), int(data_iso[5:7])
    return date(ano, mes, _ajustar_dia(ano, mes, dia)).isoformat()


def _plano_do_vencimento(conta_id, data_vencimento, frequencia, mes_ancora_atual, data_termino,
                         futuras, com_pagamentos):
    """
    Sino 6.10 (H2, I1, I2, I4) -- plano de "Este mês em diante" com um novo
    vencimento para a selecionada `conta_id`. Só calcula; não grava. `futuras`
    = linhas (id, data_prevista, editado_individualmente, data_vencimento) das
    ocorrências depois da selecionada, em ordem de posição; `com_pagamentos` =
    ids delas com registros de pagamento, ativos ou estornados (vazio = o
    comportamento sem a proteção, usado para descobrir quais meses a proteção
    manteve -- I3).

    - D2 (inalterado): uma EDITADA fora da grade atual mantém data e vaga.
    - H2: uma ocorrência com pagamentos fica no próprio mês e ano (vencimento
      e vaga), só com o novo dia ajustado ao mês; nunca é levada a outra
      competência. A selecionada não está em `futuras`: o novo vencimento
      dela é a escolha expressa da usuária (I1).
    - As demais seguem a nova sequência, que pula os meses ocupados pelas que
      ficam. I2 (série anual): uma que tem pagamentos e estava NA grade anual
      vigente era a cobrança daquele ano -- o ano fica ocupado e não ganha
      outra cobrança. Uma com pagamentos fora da grade (ex.: mês herdado de
      antes de mensal -> anual) ocupa só o próprio mês; numa série mensal,
      nenhuma ocupa o ano.
    - I4: a selecionada não pode ir para o mês de uma seguinte com pagamentos
      ("mesmo_mes"), nem para depois dele ("depois" -- a série sairia da ordem
      do calendário), nem, numa série anual, para um ano ocupado pela I2
      ("ano"). Nesses casos `recusa` traz o motivo e quem chama recusa a
      operação inteira, antes de gravar (CompetenciaComPagamentosError).

    Retorna {"datas": {id: (vencimento, vaga)}, "horizonte": última vaga da
    nova sequência (para o término), "horizonte_gerado": a mesma ou a vaga
    do último ano ocupado, se for depois -- a geração sob demanda nunca volta
    a um ano ocupado --, "fixas_pagamento": ids mantidos no mês por H2,
    "recusa": None ou o motivo da I4}.
    """
    dia_novo = int(data_vencimento[8:10])
    mes_novo = int(data_vencimento[5:7])
    avancar = (
        (lambda ano, mes: _somar_mes(ano, mes, dia_novo))
        if frequencia == "mensal"
        else (lambda ano, mes: _somar_ano(ano, mes_novo, dia_novo))
    )
    datas = {conta_id: (data_vencimento, data_vencimento)}
    da_grade, ocupadas, anos_ocupados, fixas_pagamento = [], set(), set(), []
    for oc_id, prevista, editado, vencimento in futuras:
        if editado and not _vaga_na_grade(prevista, frequencia, mes_ancora_atual, data_termino):
            ocupadas.add(_competencia(prevista))                       # D2: fica como está
        elif oc_id in com_pagamentos:
            datas[oc_id] = (_mesmo_mes_com_dia(vencimento, dia_novo), _mesmo_mes_com_dia(prevista, dia_novo))
            ocupadas.update({_competencia(prevista), _competencia(vencimento)})
            if frequencia == "anual" and _vaga_na_grade(prevista, frequencia, mes_ancora_atual, data_termino):
                anos_ocupados.add(int(vencimento[:4]))
            fixas_pagamento.append(oc_id)
        else:
            da_grade.append(oc_id)
    novas_datas = []
    ultima = data_vencimento
    while len(novas_datas) < len(da_grade):
        ano_atual, mes_atual, _ = map(int, ultima.split("-"))
        ultima = avancar(ano_atual, mes_atual)
        if _competencia(ultima) not in ocupadas and int(ultima[:4]) not in anos_ocupados:
            novas_datas.append(ultima)
    datas.update({oc_id: (nova, nova) for oc_id, nova in zip(da_grade, novas_datas)})
    horizonte = novas_datas[-1] if novas_datas else data_vencimento
    vagas_ocupadas = [date(ano, mes_novo, _ajustar_dia(ano, mes_novo, dia_novo)).isoformat() for ano in anos_ocupados]

    # I4: meses (vaga e vencimento real) de TODAS as seguintes com pagamentos,
    # inclusive uma editada fora da grade, que fica onde está pela D2.
    meses_com_pagamentos = {c for oc_id, prevista, _, vencimento in futuras if oc_id in com_pagamentos
                            for c in (_competencia(prevista), _competencia(vencimento))}
    competencia_nova = _competencia(data_vencimento)
    recusa = None
    if competencia_nova in meses_com_pagamentos:
        recusa = "mesmo_mes"
    elif meses_com_pagamentos and competencia_nova > min(meses_com_pagamentos):
        recusa = "depois"
    elif int(data_vencimento[:4]) in anos_ocupados:
        recusa = "ano"
    return {"datas": datas, "horizonte": horizonte, "horizonte_gerado": max([horizonte, *vagas_ocupadas]),
            "fixas_pagamento": fixas_pagamento, "recusa": recusa}


def ocorrencias_mantidas_no_vencimento(conta_id, data_vencimento):
    """
    Sino 6.10 (I3): vencimentos das ocorrências seguintes que, em "Este mês em
    diante" com `data_vencimento` ("AAAA-MM-DD") para a selecionada, MANTÊM o
    mês por terem pagamentos -- só as que, sem essa proteção, iriam para outro
    mês ou ano (uma mudança só do dia não conta; a selecionada nunca conta;
    editadas sem pagamentos seguem a D2 e não contam). Vazia também quando
    "Este mês em diante" seria recusado (D5, I4 ou término): o aviso só
    descreve uma alteração que de fato pode ser aplicada. Só leitura.
    """
    conexao = conectar()
    try:
        cursor = conexao.cursor()
        linha = cursor.execute("SELECT serie_id, posicao, data_vencimento FROM contas WHERE id = ?",
                               (conta_id,)).fetchone()
        if linha is None or linha[0] is None or linha[2] == data_vencimento:
            return []
        serie_id, posicao = linha[0], linha[1]
        serie = cursor.execute("SELECT frequencia, mes_ancora, data_termino, ativa FROM series_recorrencia "
                               "WHERE id = ?", (serie_id,)).fetchone()
        if serie is None or serie[3] == 0:
            return []
        frequencia, mes_ancora, data_termino, _ = serie
        anterior = cursor.execute("SELECT data_prevista FROM contas WHERE serie_id = ? AND posicao < ? "
                                  "ORDER BY posicao DESC LIMIT 1", (serie_id, posicao)).fetchone()
        if anterior is not None and _competencia(data_vencimento) <= _competencia(anterior[0]):
            return []                                                   # D5: seria recusado
        futuras = cursor.execute(
            "SELECT id, data_prevista, editado_individualmente, data_vencimento FROM contas "
            "WHERE serie_id = ? AND posicao > ? ORDER BY posicao", (serie_id, posicao)).fetchall()
        com_pagamentos = set(_contas_com_pagamentos(cursor, "serie_id = ? AND posicao > ?", (serie_id, posicao)))
    finally:
        conexao.close()
    com = _plano_do_vencimento(conta_id, data_vencimento, frequencia, mes_ancora, data_termino,
                               futuras, com_pagamentos)
    if com["recusa"] is not None or (data_termino is not None and _competencia(com["horizonte"]) > data_termino):
        return []                                                       # I4 ou término: seria recusado
    sem = _plano_do_vencimento(conta_id, data_vencimento, frequencia, mes_ancora, data_termino, futuras, set())
    vencimentos = {oc_id: vencimento for oc_id, _, _, vencimento in futuras}
    return [vencimentos[oc_id] for oc_id in com["fixas_pagamento"]
            if oc_id in sem["datas"] and _competencia(sem["datas"][oc_id][0]) != _competencia(vencimentos[oc_id])]


def criar_serie_recorrente(usuario_id, nome, valor, data_vencimento, frequencia,
                            data_termino=None, categoria_id=None, descricao=None, variavel=False):
    """
    Cria uma série recorrente (RF10 — Mensal/Anual): insere `series_recorrencia`
    e gera as ocorrências correspondentes em `contas`, cada uma apontando
    para a série via `serie_id`. `data_vencimento` é a ocorrência-âncora —
    define `data_inicio`/`dia_ancora`/`mes_ancora` (5.2).

    Sem `data_termino`: gera o horizonte inicial de 12 meses (5.3/CT07); a
    série fica aberta (`ativa=1`, `data_termino=NULL`).
    Com `data_termino` ("AAAA-MM"): gera integralmente até esse mês,
    inclusive, sem cap de 12 meses (5.3/CT34).

    Operação atômica: qualquer falha reverte tudo (ROLLBACK) — nunca deixa
    a série sem suas ocorrências, nem ocorrências órfãs. Retorna
    (serie_id, [ids das ocorrências criadas, em ordem]).

    `descricao` (5.22) vai para o modelo da série e para cada ocorrência,
    normalizada como em `criar_conta_unica`; limites de nome/descrição
    (5.23) são verificados antes de qualquer gravação.

    Sino 6.12 (Etapa 8): `variavel=True` cria a série de valor variável -- a
    primeira ocorrência com o `valor` informado (obrigatório) e as seguintes
    com valor pendente, na mesma transação.
    """
    if frequencia not in ("mensal", "anual"):
        raise ValueError(f"frequencia inválida: {frequencia!r} (use 'mensal' ou 'anual')")
    descricao = normalizar_descricao(descricao)
    _validar_textos_conta(nome, descricao)

    with transacao() as cursor:
        return _criar_serie_recorrente_no_cursor(cursor, usuario_id, nome, valor, data_vencimento, frequencia,
                                                 data_termino=data_termino, categoria_id=categoria_id,
                                                 descricao=descricao, variavel=variavel)


def _criar_serie_recorrente_no_cursor(cursor, usuario_id, nome, valor, data_vencimento, frequencia,
                                      data_termino=None, categoria_id=None, descricao=None, variavel=False):
    """
    Sino 6.12 (Etapa 2): núcleo de `criar_serie_recorrente`, gravando só no
    `cursor` recebido (dentro de `transacao()`), sem COMMIT/ROLLBACK próprios.
    Mesmas validações, mesmas linhas e mesmo retorno (serie_id, [ids]).
    """
    if frequencia not in ("mensal", "anual"):
        raise ValueError(f"frequencia inválida: {frequencia!r} (use 'mensal' ou 'anual')")
    descricao = normalizar_descricao(descricao)
    _validar_textos_conta(nome, descricao)
    if variavel:  # Sino 6.12 (Etapa 8): a primeira ocorrência sempre com valor
        _exigir_primeiro_valor(valor)

    ano_ancora, mes_ancora_da_data, dia_ancora = map(int, data_vencimento.split("-"))
    mes_ancora = mes_ancora_da_data if frequencia == "anual" else None

    datas = _gerar_datas_ocorrencias(frequencia, data_vencimento, data_termino)
    horizonte_gerado_ate = datas[-1]

    cursor.execute(
        """
        INSERT INTO series_recorrencia
            (usuario_id, nome, valor, categoria_id, frequencia, dia_ancora,
             mes_ancora, data_inicio, data_termino, ativa, horizonte_gerado_ate, descricao,
             posicao_ancora)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, 1)
        """,
        (usuario_id, nome, valor, categoria_id, frequencia, dia_ancora,
         mes_ancora, data_vencimento, data_termino, horizonte_gerado_ate, descricao),
    )
    serie_id = cursor.lastrowid

    ids_ocorrencias = [
        _inserir_ocorrencia(cursor, usuario_id, categoria_id, serie_id, nome, valor,
                            data_ocorrencia, descricao, posicao=posicao)
        for posicao, data_ocorrencia in enumerate(datas, start=1)
    ]
    if variavel:  # Sino 6.12 (Etapa 8): as seguintes nascem com valor pendente
        _registrar_serie_variavel(cursor, serie_id)
        _marcar_valor_pendente(cursor, ids_ocorrencias[1:])
    return serie_id, ids_ocorrencias


def _proximas_vagas(frequencia, dia_ancora, mes_ancora, a_partir_de, limite_ano, limite_mes):
    """Vagas da grade da série depois de `a_partir_de` (sem incluí-la) até o limite, inclusive --
    o passo de `gerar_ocorrencias_sob_demanda` (dia/mês-âncora fixos, sem arrasto), separado em
    6.13 para ser reaproveitado por `alterar_termino_recorrencia`."""
    avancar = (
        (lambda ano, mes: _somar_mes(ano, mes, dia_ancora))
        if frequencia == "mensal"
        else (lambda ano, mes: _somar_ano(ano, mes_ancora, dia_ancora))
    )
    return _avancar_ate_limite(avancar, a_partir_de, limite_ano, limite_mes)


def _vagas_livres(cursor, serie_id, datas, ignorar_ids=()):
    """As `datas` cuja competência ainda não está ocupada no segmento atual da série
    (posição >= `posicao_ancora`), desconsiderando `ignorar_ids` (ocorrências que a
    mesma operação vai excluir antes de inserir)."""
    (posicao_ancora,) = cursor.execute(
        "SELECT posicao_ancora FROM series_recorrencia WHERE id = ?", (serie_id,)).fetchone()
    cursor.execute("SELECT id, data_prevista FROM contas WHERE serie_id = ? AND posicao > ?",
                   (serie_id, posicao_ancora - 1))
    ocupadas = {_competencia(prevista) for conta_id, prevista in cursor.fetchall() if conta_id not in ignorar_ids}
    return [d for d in datas if _competencia(d) not in ocupadas]


def _inserir_vagas_no_cursor(cursor, serie_id, datas):
    """Insere, no cursor (transação) de quem chama, as ocorrências das `datas` ainda livres,
    copiando o modelo da série; numa série variável elas nascem com valor pendente; depois
    renumera o segmento. É o miolo de `gerar_ocorrencias_sob_demanda` (sem mudança de
    comportamento), separado em 6.13 para `alterar_termino_recorrencia`. Retorna os ids novos."""
    usuario_id, nome, valor, categoria_id, descricao, posicao_ancora = cursor.execute(
        "SELECT usuario_id, nome, valor, categoria_id, descricao, posicao_ancora "
        "FROM series_recorrencia WHERE id = ?", (serie_id,)).fetchone()
    ocupadas = _competencias_ocupadas(cursor, serie_id, posicao_ancora - 1)
    ids_novos = [
        _inserir_ocorrencia(cursor, usuario_id, categoria_id, serie_id, nome, valor,
                            data_ocorrencia, descricao)
        for data_ocorrencia in datas
        if _competencia(data_ocorrencia) not in ocupadas
    ]
    if _serie_variavel_no_cursor(cursor, serie_id):  # Sino 6.12 (Etapa 8): nascem pendentes
        _marcar_valor_pendente(cursor, ids_novos)
    _renumerar_segmento(cursor, serie_id, posicao_ancora)
    return ids_novos


def gerar_ocorrencias_sob_demanda(serie_id, ate_data):
    """
    Gera as ocorrências que faltam para cobrir `ate_data` ("AAAA-MM") de
    uma série ativa e sem término (RF10/5.20/9.4/CT08) — o mecanismo que
    estende o horizonte inicial de 12 meses (2.4) conforme a necessidade
    real de exibir um período futuro ainda não gerado.

    - Série inativa (`ativa=0`) ou com `data_termino`: não gera nada,
      retorna `[]` — séries com término já saem geradas integralmente na
      criação (2.4); séries removidas (RF29, fora do escopo desta fase)
      não devem voltar a gerar ocorrências, só se preserva essa checagem.
    - As novas ocorrências copiam o modelo da série: nome, valor,
      categoria e descrição (5.6/5.22 -- "Este mês em diante" atualiza
      esse modelo, então elas já nascem com os dados novos).
    - Nunca toca ocorrências existentes (passadas, pagas, editadas
      individualmente ou não) — só insere o que falta a partir de
      `horizonte_gerado_ate`, sempre usando `dia_ancora`/`mes_ancora` da
      própria série (nunca redevirados de uma ocorrência já gerada), o
      que garante ausência de arrasto (5.2) e preserva a âncora original.
    - Etapa 2b: uma vaga só é criada se nenhuma ocorrência do segmento
      atual (posição >= `posicao_ancora`) já ocupar a mesma competência
      prevista -- uma editada preservada ocupa a própria vaga mesmo com o
      vencimento real movido, e uma ocorrência movida para a data da
      próxima vaga não a suprime (a comparação é pela vaga, não pelo
      vencimento). As novas entram no segmento em ordem de vaga.
    - Idempotente: se `ate_data` já está coberto por `horizonte_gerado_ate`
      (ou atrás dele), não há nada a avançar e a função retorna `[]` sem
      abrir transação nenhuma; chamar de novo com o mesmo `ate_data` nunca
      duplica nem altera o estado.
    - `horizonte_gerado_ate` passa a ser a última vaga da grade coberta
      por esta chamada (inclusive se ela já estava ocupada por uma
      preservada) -- nunca salta para o vencimento de uma ocorrência.
    - Atômica: qualquer falha reverte tudo (ROLLBACK); nunca deixa parte
      das ocorrências criadas nem o horizonte atualizado parcialmente.

    Retorna a lista de ids das novas ocorrências criadas (vazia se não
    havia nada a gerar). Levanta ValueError se `serie_id` não existir.
    """
    conexao = sqlite3.connect(NOME_DO_BANCO)
    conexao.isolation_level = None  # controle explícito de transação (BEGIN/COMMIT/ROLLBACK)
    conexao.execute("PRAGMA foreign_keys = ON;")
    cursor = conexao.cursor()
    try:
        cursor.execute(
            """
            SELECT usuario_id, nome, valor, categoria_id, frequencia,
                   dia_ancora, mes_ancora, data_termino, ativa, horizonte_gerado_ate, descricao,
                   posicao_ancora
            FROM series_recorrencia WHERE id = ?
            """,
            (serie_id,),
        )
        linha = cursor.fetchone()
        if linha is None:
            raise ValueError(f"series_recorrencia com id={serie_id} não existe")

        (usuario_id, nome, valor, categoria_id, frequencia, dia_ancora,
         mes_ancora, data_termino, ativa, horizonte_gerado_ate, descricao, posicao_ancora) = linha

        if ativa == 0 or data_termino is not None:
            return []

        limite_ano, limite_mes = map(int, ate_data.split("-"))
        novas_datas = _proximas_vagas(frequencia, dia_ancora, mes_ancora, horizonte_gerado_ate,
                                      limite_ano, limite_mes)

        if not novas_datas:
            return []

        # Só a partir daqui uma transação é aberta -- o ROLLBACK abaixo deve
        # cobrir exclusivamente este trecho, nunca as checagens acima (uma
        # série inexistente/inativa/já coberta nunca chega a abrir transação).
        try:
            cursor.execute("BEGIN;")

            ids_novos = _inserir_vagas_no_cursor(cursor, serie_id, novas_datas)

            cursor.execute(
                "UPDATE series_recorrencia SET horizonte_gerado_ate = ? WHERE id = ?",
                (novas_datas[-1], serie_id),
            )

            cursor.execute("COMMIT;")
        except Exception:
            cursor.execute("ROLLBACK;")
            raise
    finally:
        conexao.close()

    return ids_novos


def transformar_em_recorrente(conta_id, frequencia, data_termino=None, variavel=False):
    """
    RF28 (5.4): transforma uma conta avulsa (Única) em recorrente. A
    ocorrência existente passa a ser a âncora de uma nova série -- não é
    duplicada nem recriada, só passa a referenciar a série nova via
    `serie_id`. "Não existem ocorrências anteriores a incorporar — a
    série começa exatamente a partir daquela ocorrência" (5.4).

    RF28 se aplica tanto a uma conta avulsa de verdade (`serie_id IS NULL`)
    quanto a uma conta cuja recorrência já foi encerrada (RF29/§5.8,
    `serie_id` aponta para uma série com `ativa = 0`): depois do
    encerramento, a conta passa a ser tratada como avulsa em toda a camada
    de produto/UI, então "Transformar em recorrente" deve funcionar nela
    exatamente como funcionaria numa conta que nunca foi recorrente. Só é
    rejeitada quando `serie_id` aponta para uma série **ativa** -- nesse
    caso a operação correta é "Alterar frequência" (RF27), não RF28. O
    `serie_id` antigo (da série encerrada) nunca é apagado nem alterado
    por esta função além do próprio `UPDATE` que aponta a conta para a
    série nova -- a série antiga permanece intacta no banco, preservando o
    histórico das demais ocorrências que ainda a referenciam.

    Gera as ocorrências futuras a partir da âncora com a mesma regra de
    horizonte de `criar_serie_recorrente` (2.4): integral até
    `data_termino` se houver, ou até o horizonte inicial de "12 meses
    seguintes à âncora" se não houver (5.3/9.4).

    Levanta ValueError se `conta_id` não existir, já pertencer a uma
    série ativa, ou `frequencia` for inválida. Operação transacional:
    qualquer falha reverte tudo (ROLLBACK), inclusive o `UPDATE` que
    vincula a âncora à nova série.

    Retorna (serie_id, ids_das_novas_ocorrencias) -- a própria `conta_id`
    não está nessa lista: ela é a âncora, mantém seu id e todos os seus
    dados (nome/valor/categoria/descricao/status/data_pagamento), só ganha
    um `serie_id` novo. Nome, valor, categoria e descrição da conta viram o
    modelo da série e são copiados para as ocorrências criadas; como são
    dados já gravados (não uma entrada nova), não são revalidados (P4).

    Sino 6.12 (Etapa 8, R2): `variavel=True` cria a série de valor variável; a
    conta continua a primeira ocorrência com valor, status, data de pagamento e
    pagamentos intactos, e as ocorrências criadas nascem com valor pendente.
    Conta com valor pendente: recusada (a primeira ocorrência sempre tem valor).
    """
    if frequencia not in ("mensal", "anual"):
        raise ValueError(f"frequencia inválida: {frequencia!r} (use 'mensal' ou 'anual')")

    with transacao() as cursor:
        return _transformar_em_recorrente_no_cursor(cursor, conta_id, frequencia, data_termino=data_termino,
                                                    variavel=variavel)


def _transformar_em_recorrente_no_cursor(cursor, conta_id, frequencia, data_termino=None, variavel=False):
    """
    Sino 6.12 (Etapa 2): núcleo de `transformar_em_recorrente`, gravando só no
    `cursor` recebido (dentro de `transacao()`), sem COMMIT/ROLLBACK próprios.
    Mesmas recusas (ValueError antes de qualquer gravação) e mesmo retorno.
    """
    if frequencia not in ("mensal", "anual"):
        raise ValueError(f"frequencia inválida: {frequencia!r} (use 'mensal' ou 'anual')")
    cursor.execute(
        """
        SELECT usuario_id, categoria_id, serie_id, nome, valor, data_vencimento, descricao
        FROM contas WHERE id = ?
        """,
        (conta_id,),
    )
    linha = cursor.fetchone()
    if linha is None:
        raise ValueError(f"conta com id={conta_id} não existe")
    usuario_id, categoria_id, serie_id_atual, nome, valor, data_vencimento, descricao = linha
    if serie_id_atual is not None:
        cursor.execute("SELECT ativa FROM series_recorrencia WHERE id = ?", (serie_id_atual,))
        linha_serie_atual = cursor.fetchone()
        serie_atual_ativa = linha_serie_atual is not None and linha_serie_atual[0] == 1
        if serie_atual_ativa:  # X1 (Sino 6.12, Etapa 10: mensagem para a tela)
            raise EstruturaRecusadaError(MENSAGEM_TRANSFORMAR_SO_UNICA)
    if _valor_pendente_no_cursor(cursor, conta_id):  # Sino 6.12 (Etapa 8)
        raise ValorVariavelRecusadoError(MENSAGEM_TRANSFORMAR_COM_VALOR_PENDENTE)

    ano_ancora, mes_ancora_da_data, dia_ancora = map(int, data_vencimento.split("-"))
    mes_ancora = mes_ancora_da_data if frequencia == "anual" else None

    datas = _gerar_datas_ocorrencias(frequencia, data_vencimento, data_termino)
    datas_futuras = datas[1:]  # a primeira (data_vencimento) já existe -- é a própria conta_id
    horizonte_gerado_ate = datas[-1]

    cursor.execute(
        """
        INSERT INTO series_recorrencia
            (usuario_id, nome, valor, categoria_id, frequencia, dia_ancora,
             mes_ancora, data_inicio, data_termino, ativa, horizonte_gerado_ate, descricao,
             posicao_ancora)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, 1)
        """,
        (usuario_id, nome, valor, categoria_id, frequencia, dia_ancora,
         mes_ancora, data_vencimento, data_termino, horizonte_gerado_ate, descricao),
    )
    serie_id = cursor.lastrowid

    # Etapa 2b: a conta vira a âncora (posição 1) e sua vaga é o
    # próprio vencimento.
    cursor.execute(
        "UPDATE contas SET serie_id = ?, posicao = 1, data_prevista = data_vencimento WHERE id = ?",
        (serie_id, conta_id),
    )

    ids_novos = [
        _inserir_ocorrencia(cursor, usuario_id, categoria_id, serie_id, nome, valor,
                            data_ocorrencia, descricao, posicao=posicao)
        for posicao, data_ocorrencia in enumerate(datas_futuras, start=2)
    ]
    if variavel:  # Sino 6.12 (Etapa 8, R2): só as criadas ficam pendentes; a conta não muda
        _registrar_serie_variavel(cursor, serie_id)
        _marcar_valor_pendente(cursor, ids_novos)
    return serie_id, ids_novos


# ------------------------------------------------------------------
#  F1 (v12): nas listas e totais, as COMPRAS de uma superconta (únicas e de
#  séries) não aparecem sozinhas -- aparece a fatura, uma linha de `contas` por
#  superconta e competência. Sem superconta nenhuma, os filtros não tiram nada.
# ------------------------------------------------------------------


def _f1_sql(cursor, coluna_id="contas.id"):
    """
    (filtro, marca) para consultas sobre `contas`. `filtro` tira as compras das
    supercontas; `marca` vale 0 (conta comum), 1 (fatura com total informado), 2
    (fatura estimada) ou 3 (fatura com compras acima do total informado). Sem as
    tabelas da F1 (banco anterior à v12): ("", "0").
    """
    if not _tabela_existe(cursor, TABELA_F1_FATURAS):
        return "", "0"
    serie = "serie_id" if coluna_id == "contas.id" else coluna_id.replace(".id", ".serie_id")
    return (f" AND {coluna_id} NOT IN (SELECT conta_id FROM f1_lancamentos)"
            f" AND ({serie} IS NULL OR {serie} NOT IN (SELECT serie_id FROM f1_lancamentos_series))",
            "COALESCE((SELECT CASE WHEN f1f.total_informado IS NULL THEN 2 "
            "WHEN ROUND((SELECT COALESCE(SUM(c2.valor), 0) FROM contas c2 "
            "LEFT JOIN f1_lancamentos l2 ON l2.conta_id = c2.id "
            "LEFT JOIN f1_lancamentos_series s2 ON s2.serie_id = c2.serie_id "
            "WHERE COALESCE(l2.superconta_id, s2.superconta_id) = f1f.superconta_id "
            "AND substr(c2.data_vencimento, 1, 7) = f1f.competencia) * 100) > ROUND(f1f.total_informado * 100) "
            "THEN 3 ELSE 1 END "
            f"FROM f1_faturas f1f WHERE f1f.conta_id = {coluna_id}), 0)")



def _f1_sql_fatura_so_com_pendentes(cursor, coluna_id="contas.id", coluna_valor="valor"):
    """Etapa 1C (Obs. 15; R8/V5 da 6.12): condição SQL das faturas com total conhecido ZERO e compras
    de "Valor pendente" -- nas listas elas são "Valor pendente", nunca uma dívida de R$ 0,00 nem uma
    fatura que some. Sem as tabelas: "0"."""
    if not (_tabela_existe(cursor, TABELA_F1_FATURAS) and _tabela_existe(cursor, TABELA_VALOR_PENDENTE)):
        return "0"
    return (f"({coluna_id} IN (SELECT ff.conta_id FROM f1_faturas ff WHERE EXISTS ("
            "SELECT 1 FROM contas cp LEFT JOIN f1_lancamentos lp ON lp.conta_id = cp.id "
            "LEFT JOIN f1_lancamentos_series sp ON sp.serie_id = cp.serie_id "
            f"WHERE COALESCE(lp.superconta_id, sp.superconta_id) = ff.superconta_id "
            "AND substr(cp.data_vencimento, 1, 7) = ff.competencia "
            f"AND cp.id IN (SELECT conta_id FROM {TABELA_VALOR_PENDENTE}))) "
            f"AND ROUND({coluna_valor} * 100) = 0)")


def _f1_sql_eh_pendente(cursor):
    """`_sql_eh_pendente` das listas, com a fatura só de pendentes (Etapa 1C) também como pendente."""
    oficial = _sql_eh_pendente(cursor)
    fatura = _f1_sql_fatura_so_com_pendentes(cursor)
    return oficial if fatura == "0" else f"(CASE WHEN {fatura} THEN 1 ELSE {oficial} END)"


def _f1_sem_valor_a_pagar(cursor):
    """F1-10: filtro que tira de "próximas" e "em atraso" as faturas sem valor a pagar (total 0).
    Etapa 1C: a fatura com total zero e compras de "Valor pendente" fica (é uma despesa pendente)."""
    if not _tabela_existe(cursor, TABELA_F1_FATURAS):
        return ""
    return (" AND NOT (id IN (SELECT conta_id FROM f1_faturas) AND ROUND(valor * 100) = 0"
            f" AND NOT {_f1_sql_fatura_so_com_pendentes(cursor)})")


def _f1_marcas(marca):
    return {"superconta": marca > 0, "estimativa": marca == 2, "conciliacao_pendente": marca == 3}


def listar_contas(usuario_id, ano_mes=None):
    conexao = conectar()
    cursor = conexao.cursor()
    total_pago = _sql_total_pago_centavos(cursor)
    pendente = _f1_sql_eh_pendente(cursor)  # Sino 6.12 (Etapa 8): valor pendente (R8); F1 Etapa 1C
    filtro_f1, marca_f1 = _f1_sql(cursor)

    if ano_mes:
        cursor.execute(
            f"""
            SELECT id, nome, valor, data_vencimento, status, categoria_id,
                   serie_id, data_pagamento, editado_individualmente, descricao, {total_pago}, {pendente}, {marca_f1}
            FROM contas WHERE usuario_id = ? AND data_vencimento LIKE ?{filtro_f1}
            ORDER BY data_vencimento, posicao, id
            """,
            (usuario_id, f"{ano_mes}%"),
        )
    else:
        cursor.execute(
            f"""
            SELECT id, nome, valor, data_vencimento, status, categoria_id,
                   serie_id, data_pagamento, editado_individualmente, descricao, {total_pago}, {pendente}, {marca_f1}
            FROM contas WHERE usuario_id = ?{filtro_f1}
            ORDER BY data_vencimento, posicao, id
            """,
            (usuario_id,),
        )

    linhas = cursor.fetchall()
    conexao.close()

    hoje = date.today().isoformat()
    contas = []
    for l in linhas:
        status = l[4]
        if status == "pendente" and l[3] < hoje:
            status = "atrasado"
        contas.append({
            "id": l[0], "nome": l[1], "valor": l[2], "data_vencimento": l[3],
            "status": status, "categoria_id": l[5], "serie_id": l[6],
            "data_pagamento": l[7], "editado_individualmente": l[8],
            "descricao": l[9], **_situacao_do_pagamento(l[4], l[2], l[10]),
            "valor_pendente": bool(l[11]), **_f1_marcas(l[12]),
        })
    return contas


def _situacao_do_pagamento(status, valor, pago_centavos):
    """Pagamentos parciais: total pago e saldo (em reais, exatos ao centavo) de uma
    ocorrência. Paga sem linhas = paga por inteiro (registro de sempre)."""
    valor_centavos = centavos_de(valor)
    if status == "pago":
        pago_centavos = valor_centavos
    return {
        "total_pago": pago_centavos / 100,
        "saldo": (valor_centavos - pago_centavos) / 100,
        "pago_parcialmente": status != "pago" and pago_centavos > 0,
    }


def listar_contas_proximas(usuario_id, dias=7):
    """Contas pendentes com vencimento entre hoje e os próximos `dias` dias (RF17)."""
    conexao = conectar()
    cursor = conexao.cursor()

    hoje = date.today()
    limite = hoje + timedelta(days=dias)
    filtro_f1, marca_f1 = _f1_sql(cursor)

    cursor.execute(
        f"""
        SELECT id, nome, valor, data_vencimento, status, categoria_id, serie_id, descricao,
               {_sql_total_pago_centavos(cursor)}, {_f1_sql_eh_pendente(cursor)}, {marca_f1}
        FROM contas
        WHERE usuario_id = ? AND status = 'pendente'
              AND data_vencimento BETWEEN ? AND ?{filtro_f1}{_f1_sem_valor_a_pagar(cursor)}
        ORDER BY data_vencimento
        """,
        (usuario_id, hoje.isoformat(), limite.isoformat()),
    )
    linhas = cursor.fetchall()
    conexao.close()

    return [
        {"id": l[0], "nome": l[1], "valor": l[2], "data_vencimento": l[3],
         "status": l[4], "categoria_id": l[5], "serie_id": l[6], "descricao": l[7],
         **_situacao_do_pagamento(l[4], l[2], l[8]), "valor_pendente": bool(l[9]), **_f1_marcas(l[10])}
        for l in linhas
    ]


def listar_contas_atrasadas(usuario_id):
    """Contas pendentes com vencimento já passado, de qualquer mês (RF25)."""
    conexao = conectar()
    cursor = conexao.cursor()

    hoje = date.today().isoformat()
    filtro_f1, marca_f1 = _f1_sql(cursor)

    cursor.execute(
        f"""
        SELECT id, nome, valor, data_vencimento, categoria_id, serie_id, descricao,
               {_sql_total_pago_centavos(cursor)}, {_f1_sql_eh_pendente(cursor)}, {marca_f1}
        FROM contas
        WHERE usuario_id = ? AND status = 'pendente' AND data_vencimento < ?{filtro_f1}{_f1_sem_valor_a_pagar(cursor)}
        ORDER BY data_vencimento
        """,
        (usuario_id, hoje),
    )
    linhas = cursor.fetchall()
    conexao.close()

    return [
        {"id": l[0], "nome": l[1], "valor": l[2], "data_vencimento": l[3],
         "status": "atrasado", "categoria_id": l[4], "serie_id": l[5], "descricao": l[6],
         **_situacao_do_pagamento("pendente", l[2], l[7]), "valor_pendente": bool(l[8]), **_f1_marcas(l[9])}
        for l in linhas
    ]


# ------------------------------------------------------------------
#  Gráfico (ERS v6.0, Etapa 5: RF21-RF23, 5.24-5.30)
#
#  Somente leitura. Consideram todas as contas JÁ REGISTRADAS do usuário,
#  em qualquer status, pelo mês do vencimento real e pela categoria de cada
#  ocorrência. Nenhuma delas gera ocorrências recorrentes (5.26, CT114).
# ------------------------------------------------------------------
def _somas(cursor, sql, parametros):
    cursor.execute(sql, parametros)
    return cursor.fetchall()


def resumo_do_periodo(usuario_id, inicio, fim):
    """(total, pago) das contas com vencimento entre `inicio` e `fim` (ISO,
    inclusive), em centavos arredondados. Status não altera o total (5.24)."""
    conexao = conectar()
    try:
        # Pagamentos parciais: o pago inclui os pagamentos parciais das contas em aberto;
        # o total (despesas) nunca é reduzido por eles.
        parcial = _sql_total_pago_centavos(conexao.cursor())
        soma = _sql_soma_conhecida(conexao.cursor())  # Sino 6.12: só valores conhecidos
        filtro_f1, _ = _f1_sql(conexao.cursor())
        total, pago = conexao.execute(
            f"""
            SELECT COALESCE({soma}, 0),
                   COALESCE(SUM(CASE WHEN status = 'pago' THEN valor ELSE {parcial} / 100.0 END), 0)
            FROM contas WHERE usuario_id = ? AND data_vencimento BETWEEN ? AND ?{filtro_f1}
            """,
            (usuario_id, inicio, fim),
        ).fetchone()
    finally:
        conexao.close()
    return round(total, 2), round(pago, 2)


def totais_por_mes(usuario_id, primeiro_ano_mes, ultimo_ano_mes):
    """{"AAAA-MM": total} dos meses com contas no intervalo (inclusive)."""
    conexao = conectar()
    try:
        linhas = _somas(
            conexao.cursor(),
            f"""
            SELECT substr(data_vencimento, 1, 7), {_sql_soma_conhecida(conexao.cursor())} FROM contas
            WHERE usuario_id = ? AND substr(data_vencimento, 1, 7) BETWEEN ? AND ?{_f1_sql(conexao.cursor())[0]}
            GROUP BY 1
            """,
            (usuario_id, primeiro_ano_mes, ultimo_ano_mes),
        )
    finally:
        conexao.close()
    return {mes: round(total, 2) for mes, total in linhas}


def totais_por_ano(usuario_id):
    """[(ano, total)] só dos anos com contas registradas, em ordem (5.26)."""
    conexao = conectar()
    try:
        linhas = _somas(
            conexao.cursor(),
            f"SELECT substr(data_vencimento, 1, 4), {_sql_soma_conhecida(conexao.cursor())} FROM contas "
            f"WHERE usuario_id = ?{_f1_sql(conexao.cursor())[0]} GROUP BY 1 ORDER BY 1",
            (usuario_id,),
        )
    finally:
        conexao.close()
    return [(int(ano), round(total, 2)) for ano, total in linhas]


def anos_com_contas(usuario_id):
    return [ano for ano, _ in totais_por_ano(usuario_id)]


def usuario_tem_contas(usuario_id):
    """
    ERS v7.0 5.43 (M2, U1): o usuário tem alguma conta, em qualquer mês
    (inclusive ocorrências de séries já geradas)? Calculado pelos dados
    atuais, sem marca de primeiro acesso. Só leitura.
    """
    conexao = conectar()
    try:
        linha = conexao.execute(
            "SELECT EXISTS(SELECT 1 FROM contas WHERE usuario_id = ?)", (usuario_id,),
        ).fetchone()
    finally:
        conexao.close()
    return bool(linha[0])


def gastos_por_categoria(usuario_id, inicio, fim):
    """
    RF22: [{categoria_id, nome, icone, cor, total}] das categorias com contas
    no período, pela categoria de cada ocorrência (5.28). Contas sem
    categoria formam o item com `categoria_id` None ("Sem categoria", 5.25).
    Sem ordenação de apresentação (feita na interface).

    F1 (v12): a fatura de uma superconta não entra pela própria linha. Entram as
    compras detalhadas, pelas categorias delas (mês da fatura; sem categoria
    própria, pela categoria da superconta -- herança dinâmica; superconta também
    sem categoria: "Sem categoria"), e o restante de cada fatura (total em vigor -
    compras detalhadas) soma na CATEGORIA DA SUPERCONTA (alternativa b). D7 (13/11/2026):
    superconta sem categoria -> o restante soma em "Sem categoria" (`categoria_id` None),
    junto das contas e compras sem categoria, num único item (antes era uma fatia
    "<superconta> (sem detalhamento)"). Restante zero não forma item. Valores pendentes
    contam 0 (F1-04). A soma é igual ao total do período, exceto numa fatura com compras
    acima do total informado (D4: só por ocorrência gerada depois), em que as compras
    aparecem pelo valor real e o total não sobe sozinho.
    """
    conexao = conectar()
    try:
        cursor = conexao.cursor()
        f1 = _tabela_existe(cursor, TABELA_F1_FATURAS)
        soma = _sql_soma_conhecida(cursor, "c.valor", "c.id")
        filtro = (
            " AND c.id NOT IN (SELECT conta_id FROM f1_faturas)"
            " AND c.id NOT IN (SELECT conta_id FROM f1_lancamentos WHERE nao_detalhado = 1)"
            " AND (c.serie_id IS NULL OR c.serie_id NOT IN"
            " (SELECT serie_id FROM f1_lancamentos_series WHERE nao_detalhado = 1))"
        ) if f1 else ""
        categoria = "COALESCE(c.categoria_id, s.categoria_id)" if f1 else "c.categoria_id"
        juncoes = (
            " LEFT JOIN f1_lancamentos l ON l.conta_id = c.id"
            " LEFT JOIN f1_lancamentos_series ls ON ls.serie_id = c.serie_id"
            " LEFT JOIN f1_supercontas s ON s.id = COALESCE(l.superconta_id, ls.superconta_id)"
        ) if f1 else ""
        linhas = _somas(
            cursor,
            f"""
            SELECT {categoria}, cat.nome, cat.icone, cat.cor, {soma}
            FROM contas c{juncoes} LEFT JOIN categorias cat ON cat.id = {categoria}
            WHERE c.usuario_id = ? AND c.data_vencimento BETWEEN ? AND ?{filtro}
            GROUP BY {categoria}
            """,
            (usuario_id, inicio, fim),
        )
        faturas = _somas(
            cursor,
            """
            SELECT ff.superconta_id, s.nome, ff.competencia, fc.valor, s.categoria_id, cat.nome, cat.icone, cat.cor
            FROM f1_faturas ff JOIN contas fc ON fc.id = ff.conta_id JOIN f1_supercontas s ON s.id = ff.superconta_id
                 LEFT JOIN categorias cat ON cat.id = s.categoria_id
            WHERE fc.usuario_id = ? AND fc.data_vencimento BETWEEN ? AND ?
            """,
            (usuario_id, inicio, fim),
        ) if f1 else []
        detalhados = {(sc, comp): total for sc, comp, total in _somas(
            cursor,
            f"""
            SELECT COALESCE(l.superconta_id, ls.superconta_id), substr(c.data_vencimento, 1, 7), {soma}
            FROM contas c LEFT JOIN f1_lancamentos l ON l.conta_id = c.id
                 LEFT JOIN f1_lancamentos_series ls ON ls.serie_id = c.serie_id
            WHERE c.usuario_id = ? AND c.data_vencimento BETWEEN ? AND ?
                  AND COALESCE(l.nao_detalhado, ls.nao_detalhado) = 0
            GROUP BY 1, 2
            """,
            (usuario_id, inicio, fim),
        )} if f1 else {}
    finally:
        conexao.close()
    itens = [
        {"categoria_id": categoria_id, "nome": nome if categoria_id is not None else "Sem categoria",
         "icone": icone, "cor": cor, "total": round(total, 2)}
        for categoria_id, nome, icone, cor, total in linhas
    ]
    por_categoria = {item["categoria_id"]: item for item in itens}
    for superconta_id, nome, competencia, total, categoria_id, nome_cat, icone_cat, cor_cat in faturas:
        restante = round(total - detalhados.get((superconta_id, competencia), 0), 2)
        if restante <= 0:
            continue
        # D7: a categoria da superconta; sem categoria, "Sem categoria" (o mesmo item das contas sem categoria).
        novo = {"categoria_id": categoria_id, "nome": nome_cat if categoria_id is not None else "Sem categoria",
                "icone": icone_cat, "cor": cor_cat, "total": 0}
        item = por_categoria.setdefault(categoria_id, novo)
        if item is novo:
            itens.append(item)
        item["total"] = round(item["total"] + restante, 2)
    return itens


def obter_parcela(serie_id, conta_id):
    """
    Posição (X) e total (Y) de uma ocorrência dentro da série (RF26/5.19).
    Etapa 2b: X segue a posição lógica (`contas.posicao`), não o
    vencimento -- uma ocorrência movida com "Somente este mês" mantém a
    própria parcela.

    Série com data de término definida: retorna (posição, total).
    Série sem data de término: retorna (posição, None) -- a ERS proíbe
    exibir um "total" nesse caso, por não haver um número definitivo de
    ocorrências (mostrar "quantas já foram geradas até agora" seria
    enganoso). Quem exibe o texto decide o formato a partir do segundo
    elemento ser ou não None.
    """
    if serie_id is None:
        return None

    conexao = conectar()
    cursor = conexao.cursor()
    cursor.execute(
        "SELECT id FROM contas WHERE serie_id = ? ORDER BY posicao, id",
        (serie_id,),
    )
    ids_ordenados = [linha[0] for linha in cursor.fetchall()]

    if conta_id not in ids_ordenados:
        conexao.close()
        return None

    cursor.execute(
        "SELECT data_termino FROM series_recorrencia WHERE id = ?",
        (serie_id,),
    )
    linha_serie = cursor.fetchone()
    conexao.close()

    tem_termino = linha_serie is not None and linha_serie[0] is not None
    posicao = ids_ordenados.index(conta_id) + 1
    total = len(ids_ordenados) if tem_termino else None
    return posicao, total


def serie_parcelada(serie_id):
    """Sino 6.12 (D1): a série é um parcelamento (linha em `parcelamentos`)? Só
    leitura; False para série inexistente, `None` ou banco sem a tabela (anterior à v11)."""
    if serie_id is None:
        return False
    conexao = conectar()
    try:
        cursor = conexao.cursor()
        if not _tabela_existe(cursor, TABELA_PARCELAMENTOS):
            return False
        return cursor.execute(f"SELECT 1 FROM {TABELA_PARCELAMENTOS} WHERE serie_id = ?",
                              (serie_id,)).fetchone() is not None
    finally:
        conexao.close()


def obter_identificacao(serie_id, conta_id):
    """
    Sino 6.12 (D1): como identificar a ocorrência `conta_id` da série -- "Parcela X
    de Y" num parcelamento, "Ocorrência X de Y" (ou "Ocorrência X", sem término)
    numa recorrência mensal ou anual. Posição e total são os de `obter_parcela`
    (posição lógica; total só com término). Só leitura. Retorna
    {"tipo": "parcela" | "ocorrencia", "posicao": X, "total": Y ou None}, ou
    `None` se a conta não pertence à série (ou `serie_id` é None).
    """
    posicao_total = obter_parcela(serie_id, conta_id)
    if posicao_total is None:
        return None
    posicao, total = posicao_total
    return {"tipo": "parcela" if serie_parcelada(serie_id) else "ocorrencia", "posicao": posicao, "total": total}


# ------------------------------------------------------------------
#  Sino 6.12 (Etapa 6): contas Parceladas (D2-D4, D10, D13, D14, P6, R1).
#
#  Parcelada = série MENSAL com término + linha em `parcelamentos` (quantidade e
#  total original em centavos). O valor total é dividido em centavos, com a
#  diferença na PRIMEIRA parcela (D3); 2 a 36 parcelas (D4); vencimentos pelo
#  mesmo cálculo das recorrências mensais (dias 29-31 sem arrasto). Tudo numa
#  única transação (D14). Parceladas não mudam de tipo: "Alterar frequência" e
#  "Encerrar recorrência" as recusam (regra estrutural da 6.12).
# ------------------------------------------------------------------
MINIMO_PARCELAS = 2
MAXIMO_PARCELAS = 36
MENSAGEM_QUANTIDADE_DE_PARCELAS = f"Informe de {MINIMO_PARCELAS} a {MAXIMO_PARCELAS} parcelas."
MENSAGEM_VALOR_TOTAL_INVALIDO = "Informe um valor total válido."
MENSAGEM_VALOR_PEQUENO_PARA_PARCELAS = "O valor total é pequeno demais para essa quantidade de parcelas."
MENSAGEM_UNICA_COM_PAGAMENTOS = ("Esta conta tem registros de pagamento (inclusive desfeitos) e não pode ser "
                                 "parcelada.")
MENSAGEM_NAO_E_UNICA = "Só uma conta Única pode ser parcelada."
MENSAGEM_PARCELADA_NAO_MUDA_DE_TIPO = "Uma conta parcelada não pode mudar de tipo."


class ParcelamentoRecusadoError(ValueError):
    """Operação de parcelamento recusada antes de qualquer gravação (mensagem para a tela)."""


def dividir_em_parcelas(total_centavos, quantidade):
    """D3: valores (centavos) das parcelas -- todas iguais, com a diferença de
    centavos na PRIMEIRA. A soma é sempre exatamente `total_centavos`."""
    base, resto = divmod(total_centavos, quantidade)
    return [base + resto] + [base] * (quantidade - 1)


def _validar_parcelamento(valor_total, quantidade):
    """Total em centavos, se `valor_total` e `quantidade` forem aceitos (D2, D4, P6)."""
    if isinstance(quantidade, bool) or not isinstance(quantidade, int) or not (
            MINIMO_PARCELAS <= quantidade <= MAXIMO_PARCELAS):
        raise ParcelamentoRecusadoError(MENSAGEM_QUANTIDADE_DE_PARCELAS)
    if isinstance(valor_total, bool) or not isinstance(valor_total, (int, float)) or not valor_total > 0:
        raise ParcelamentoRecusadoError(MENSAGEM_VALOR_TOTAL_INVALIDO)
    total_centavos = centavos_de(valor_total)
    if total_centavos < quantidade:
        raise ParcelamentoRecusadoError(MENSAGEM_VALOR_PEQUENO_PARA_PARCELAS)
    return total_centavos


def _termino_do_parcelamento(data_primeira, quantidade):
    """Competência ("AAAA-MM") da última parcela."""
    ano, mes = map(int, data_primeira[:7].split("-"))
    indice = ano * 12 + (mes - 1) + quantidade - 1
    return f"{indice // 12:04d}-{indice % 12 + 1:02d}"


def previa_parcelamento(valor_total, quantidade, data_primeira):
    """
    Prévia (só cálculo, nada é gravado) das parcelas de `valor_total` em
    `quantidade` vezes, a primeira em `data_primeira` ("AAAA-MM-DD"):
    [{"posicao", "quantidade", "vencimento", "valor_centavos", "valor"}]. As mesmas
    regras e recusas (ParcelamentoRecusadoError) da gravação.
    """
    total_centavos = _validar_parcelamento(valor_total, quantidade)
    datas = _gerar_datas_ocorrencias("mensal", data_primeira, _termino_do_parcelamento(data_primeira, quantidade))
    assert len(datas) == quantidade, (datas, quantidade)
    return [{"posicao": posicao, "quantidade": quantidade, "vencimento": vencimento,
             "valor_centavos": centavos, "valor": centavos / 100}
            for posicao, (vencimento, centavos) in enumerate(
                zip(datas, dividir_em_parcelas(total_centavos, quantidade)), start=1)]


def _registrar_parcelamento(cursor, serie_id, ids, quantidade, total_centavos):
    """Valores das parcelas (diferença na 1ª, D3), valor-modelo da série e a linha
    de `parcelamentos` -- no cursor da mesma transação que criou a série."""
    assert len(ids) == quantidade, (ids, quantidade)
    valores = dividir_em_parcelas(total_centavos, quantidade)
    for conta_id, centavos in zip(ids, valores):
        cursor.execute("UPDATE contas SET valor = ? WHERE id = ?", (centavos / 100, conta_id))
    cursor.execute("UPDATE series_recorrencia SET valor = ? WHERE id = ?", (valores[-1] / 100, serie_id))
    cursor.execute(
        f"INSERT INTO {TABELA_PARCELAMENTOS} (serie_id, quantidade_original, valor_total_original_centavos, "
        "criado_em) VALUES (?, ?, ?, ?)",
        (serie_id, quantidade, total_centavos, datetime.now().isoformat(timespec="seconds")),
    )


def criar_conta_parcelada(usuario_id, nome, valor_total, quantidade, data_primeira, categoria_id=None,
                          descricao=None):
    """
    Cria uma conta Parcelada: `quantidade` parcelas mensais (2 a 36) do
    `valor_total`, a primeira em `data_primeira`. Uma única transação: a série,
    todas as parcelas, os valores (diferença na 1ª) e o registro do parcelamento
    -- ou nada. Recusas antes de gravar: ParcelamentoRecusadoError (quantidade,
    valor) e LimiteDeCaracteresError (nome/descrição). Retorna (serie_id, [ids]).
    """
    total_centavos = _validar_parcelamento(valor_total, quantidade)
    descricao = normalizar_descricao(descricao)
    _validar_textos_conta(nome, descricao)
    termino = _termino_do_parcelamento(data_primeira, quantidade)
    with transacao() as cursor:
        serie_id, ids = _criar_serie_recorrente_no_cursor(
            cursor, usuario_id, nome, dividir_em_parcelas(total_centavos, quantidade)[-1] / 100, data_primeira,
            "mensal", data_termino=termino, categoria_id=categoria_id, descricao=descricao)
        _registrar_parcelamento(cursor, serie_id, ids, quantidade, total_centavos)
    return serie_id, ids


def _conferir_unica_para_parcelar(cursor, conta_id):
    """(valor, vencimento) da conta, se ela pode ser parcelada; senão
    ParcelamentoRecusadoError. Única = sem série ou de série encerrada (R7/X2).
    R1: nenhum registro de pagamento -- ativo, estornado ou quitação sem registro."""
    linha = cursor.execute(
        "SELECT serie_id, valor, data_vencimento, status, data_pagamento FROM contas WHERE id = ?", (conta_id,),
    ).fetchone()
    if linha is None:
        raise ParcelamentoRecusadoError("Conta não encontrada.")
    serie_id, valor, vencimento, status, data_pagamento = linha
    if serie_id is not None:
        ativa = cursor.execute("SELECT ativa FROM series_recorrencia WHERE id = ?", (serie_id,)).fetchone()
        if ativa is not None and ativa[0] == 1:
            raise ParcelamentoRecusadoError(MENSAGEM_NAO_E_UNICA)
    if status == "pago" or data_pagamento is not None or _contas_com_pagamentos(cursor, "id = ?", (conta_id,)):
        raise ParcelamentoRecusadoError(MENSAGEM_UNICA_COM_PAGAMENTOS)
    if _valor_pendente_no_cursor(cursor, conta_id):  # Sino 6.12 (Etapa 8): o total precisa ser conhecido
        raise ParcelamentoRecusadoError(MENSAGEM_PARCELAR_COM_VALOR_PENDENTE)
    return valor, vencimento


def conferir_unica_para_parcelar(conta_id):
    """Só leitura: (valor, vencimento) se a conta pode ser parcelada (R1, Única);
    senão ParcelamentoRecusadoError com o motivo."""
    conexao = conectar()
    try:
        return _conferir_unica_para_parcelar(conexao.cursor(), conta_id)
    finally:
        conexao.close()


def transformar_unica_em_parcelada(conta_id, quantidade):
    """
    Única -> Parcelada (P6, R1): a própria conta vira a parcela 1, no mesmo
    vencimento; o valor dela é o total. As demais parcelas são criadas nos meses
    seguintes. Recusada (nada gravado) se a conta não for Única (série ativa), se
    tiver qualquer registro de pagamento -- inclusive estornado ou quitação sem
    registro -- ou se o valor em centavos for menor que a quantidade. Uma única
    transação. Retorna (serie_id, [ids das parcelas, a primeira = conta_id]).
    """
    with transacao() as cursor:
        valor, vencimento = _conferir_unica_para_parcelar(cursor, conta_id)
        total_centavos = _validar_parcelamento(valor, quantidade)
        serie_id, ids_novos = _transformar_em_recorrente_no_cursor(
            cursor, conta_id, "mensal", data_termino=_termino_do_parcelamento(vencimento, quantidade))
        ids = [conta_id] + ids_novos
        _registrar_parcelamento(cursor, serie_id, ids, quantidade, total_centavos)
    return serie_id, ids


# ------------------------------------------------------------------
#  Sino 6.12 (Etapa 7): edição e exclusão de parcelas.
#
#  Parcela PROTEGIDA = tem registro de pagamento (ativo ou estornado) ou
#  quitação; parcela EDITADA = editada individualmente; LIVRE = nenhuma das
#  duas. Total do parcelamento = soma das parcelas existentes (C3); a linha de
#  `parcelamentos` guarda só o original. Toda recusa acontece antes de gravar
#  (ParcelamentoRecusadoError) e toda operação composta é uma transação (D14).
# ------------------------------------------------------------------
MENSAGEM_PARCELA_PROTEGIDA_EDICAO = ("Esta parcela tem registros de pagamento: o valor e o vencimento dela não "
                                     "podem ser alterados.")
MENSAGEM_PARCELA_PROTEGIDA_EXCLUSAO = ("Esta parcela tem registros de pagamento (inclusive desfeitos) e não pode "
                                       "ser excluída.")
MENSAGEM_EM_DIANTE_COM_PROTEGIDAS = ("Há parcelas com registros de pagamento a partir desta. Exclua somente as "
                                     "parcelas sem pagamentos.")
MENSAGEM_COMPETENCIA_DE_OUTRA_PARCELA = "Já existe outra parcela deste parcelamento nesse mês. Escolha outro mês."
MENSAGEM_VENCIMENTO_COM_PROTEGIDAS = ("O novo vencimento levaria parcelas para o mês de uma parcela com registros de "
                                      "pagamento, que mantém o vencimento. Nada foi alterado.")
# Sino 6.12 (validação final): texto corrigido -- desde o ajuste A a ação fica em Editar conta > Recorrência.
MENSAGEM_VALOR_COLETIVO_PARCELADA = ("Para mudar o valor de várias parcelas, use “Alterar parcelamento” "
                                     "em Editar conta, no campo Recorrência.")
MENSAGEM_REDUCAO_COM_FIXAS = ("Para reduzir a quantidade, seria preciso excluir parcelas com pagamentos ou "
                              "editadas. Nada foi alterado.")
MENSAGEM_SEM_PARCELAS_LIVRES = ("Não há parcelas livres (sem pagamentos e sem edição individual) suficientes "
                                "para esse valor total. Nada foi alterado.")


def _serie_parcelada_no_cursor(cursor, serie_id):
    if serie_id is None or not _tabela_existe(cursor, TABELA_PARCELAMENTOS):
        return False
    return cursor.execute(f"SELECT 1 FROM {TABELA_PARCELAMENTOS} WHERE serie_id = ?",
                          (serie_id,)).fetchone() is not None


def _parcela_protegida(cursor, conta_id):
    """Registro de pagamento (ativo ou estornado) ou quitação, inclusive sem registro."""
    linha = cursor.execute("SELECT status, data_pagamento FROM contas WHERE id = ?", (conta_id,)).fetchone()
    return (linha is not None and (linha[0] == "pago" or linha[1] is not None)) or bool(
        _contas_com_pagamentos(cursor, "id = ?", (conta_id,)))


def _parcelas(cursor, serie_id):
    """Parcelas da série em ordem: dicts com id, posicao, vencimento, vaga, valor_centavos, protegida, editada."""
    linhas = cursor.execute(
        "SELECT id, posicao, data_vencimento, data_prevista, valor, editado_individualmente FROM contas "
        "WHERE serie_id = ? ORDER BY posicao, id", (serie_id,)).fetchall()
    return [{"id": i, "posicao": pos, "vencimento": venc, "vaga": vaga, "valor_centavos": centavos_de(valor),
             "protegida": _parcela_protegida(cursor, i), "editada": editado == 1}
            for i, pos, venc, vaga, valor, editado in linhas]


def situacao_das_parcelas(conta_id):
    """Só leitura: as parcelas do parcelamento da conta (ordem, vencimento, valor,
    protegida/editada) e o total atual. ParcelamentoRecusadoError se não for parcela."""
    conexao = conectar()
    try:
        cursor = conexao.cursor()
        linha = cursor.execute("SELECT serie_id FROM contas WHERE id = ?", (conta_id,)).fetchone()
        if linha is None or not _serie_parcelada_no_cursor(cursor, linha[0]):
            raise ParcelamentoRecusadoError("Esta conta não é parcelada.")
        parcelas = _parcelas(cursor, linha[0])
        return {"serie_id": linha[0], "parcelas": parcelas,
                "total_centavos": sum(p["valor_centavos"] for p in parcelas)}
    finally:
        conexao.close()


def _plano_do_parcelamento(cursor, serie_id, novo_total_centavos, nova_quantidade):
    """
    D6/E5/R12: plano de um novo total e/ou quantidade. Protegidas e editadas
    ("fixas") mantêm o valor; só as LIVRES (inclusive as novas) recebem o novo
    total menos as fixas, com a diferença de centavos na primeira livre (D3).
    Aumentar a quantidade cria parcelas livres depois da última; reduzir exclui
    parcelas do fim, só se forem livres. Recusa (nada gravado) quando a operação
    exigiria alterar ou excluir uma fixa, ou quando as livres não comportam o valor.
    """
    if isinstance(nova_quantidade, bool) or not isinstance(nova_quantidade, int) or not (
            MINIMO_PARCELAS <= nova_quantidade <= MAXIMO_PARCELAS):
        raise ParcelamentoRecusadoError(MENSAGEM_QUANTIDADE_DE_PARCELAS)
    if not isinstance(novo_total_centavos, int) or novo_total_centavos <= 0:
        raise ParcelamentoRecusadoError(MENSAGEM_VALOR_TOTAL_INVALIDO)
    parcelas = _parcelas(cursor, serie_id)
    atuais = len(parcelas)
    removidas = parcelas[nova_quantidade:]
    if any(p["protegida"] or p["editada"] for p in removidas):
        raise ParcelamentoRecusadoError(MENSAGEM_REDUCAO_COM_FIXAS)
    mantidas = parcelas[:nova_quantidade]
    dia_ancora = cursor.execute("SELECT dia_ancora FROM series_recorrencia WHERE id = ?", (serie_id,)).fetchone()[0]
    novas, ultima = [], mantidas[-1]["vaga"]
    for _ in range(nova_quantidade - atuais):
        ano, mes = map(int, ultima[:7].split("-"))
        ultima = _somar_mes(ano, mes, dia_ancora)
        novas.append({"id": None, "vencimento": ultima, "vaga": ultima})
    fixas = [p for p in mantidas if p["protegida"] or p["editada"]]
    livres = [p for p in mantidas if not (p["protegida"] or p["editada"])] + novas
    restante = novo_total_centavos - sum(p["valor_centavos"] for p in fixas)
    if not livres:
        if restante != 0:
            raise ParcelamentoRecusadoError(MENSAGEM_SEM_PARCELAS_LIVRES)
        valores = []
    else:
        if restante < len(livres):
            raise ParcelamentoRecusadoError(MENSAGEM_SEM_PARCELAS_LIVRES)
        valores = dividir_em_parcelas(restante, len(livres))
    novo_valor = {id(p): v for p, v in zip(livres, valores)}
    resultado = []
    for p in mantidas + novas:
        if p["id"] is None:
            situacao = "nova"
        elif p["protegida"]:
            situacao = "com_pagamentos"
        elif p["editada"]:
            situacao = "editada"
        else:
            situacao = "recalculada"
        resultado.append({"id": p["id"], "vencimento": p["vencimento"], "vaga": p["vaga"],
                          "antes_centavos": p.get("valor_centavos"),
                          "depois_centavos": novo_valor.get(id(p), p.get("valor_centavos")), "situacao": situacao})
    return {"parcelas": resultado, "removidas": [p["id"] for p in removidas],
            "total_centavos": novo_total_centavos, "valor_modelo_centavos": valores[-1] if valores else None}


def _serie_parcelada_da_conta(cursor, conta_id):
    linha = cursor.execute("SELECT serie_id FROM contas WHERE id = ?", (conta_id,)).fetchone()
    if linha is None or not _serie_parcelada_no_cursor(cursor, linha[0]):
        raise ParcelamentoRecusadoError("Esta conta não é parcelada.")
    return linha[0]


def previa_alteracao_parcelamento(conta_id, novo_total=None, nova_quantidade=None):
    """Só leitura: o plano de `alterar_parcelamento` (mesmas recusas). Sem um dos
    argumentos, vale o atual (total = soma das parcelas; quantidade = parcelas existentes)."""
    conexao = conectar()
    try:
        cursor = conexao.cursor()
        serie_id = _serie_parcelada_da_conta(cursor, conta_id)
        return _plano_do_parcelamento(cursor, serie_id, *_argumentos_do_plano(cursor, serie_id, novo_total,
                                                                              nova_quantidade))
    finally:
        conexao.close()


def _argumentos_do_plano(cursor, serie_id, novo_total, nova_quantidade):
    parcelas = cursor.execute("SELECT valor FROM contas WHERE serie_id = ?", (serie_id,)).fetchall()
    if novo_total is None:
        total = sum(centavos_de(v) for (v,) in parcelas)
    elif isinstance(novo_total, bool) or not isinstance(novo_total, (int, float)) or not novo_total > 0:
        raise ParcelamentoRecusadoError(MENSAGEM_VALOR_TOTAL_INVALIDO)
    else:
        total = centavos_de(novo_total)
    return total, (len(parcelas) if nova_quantidade is None else nova_quantidade)


def alterar_parcelamento(conta_id, novo_total=None, nova_quantidade=None):
    """
    D6/E5/R12: aplica o plano de `previa_alteracao_parcelamento` numa única
    transação -- exclui as livres do fim (redução), cria as novas (aumento),
    grava os valores das livres, o valor-modelo e o novo término da série. As
    parcelas protegidas e editadas não mudam. Retorna o plano aplicado.
    """
    with transacao() as cursor:
        serie_id = _serie_parcelada_da_conta(cursor, conta_id)
        plano = _plano_do_parcelamento(cursor, serie_id, *_argumentos_do_plano(cursor, serie_id, novo_total,
                                                                              nova_quantidade))
        if plano["removidas"]:
            marcas = ",".join("?" * len(plano["removidas"]))
            _apagar_complementos_de_contas(cursor, f"id IN ({marcas})", plano["removidas"])
            cursor.execute(f"DELETE FROM contas WHERE id IN ({marcas})", plano["removidas"])
        usuario_id, nome, categoria_id, descricao = cursor.execute(
            "SELECT usuario_id, nome, categoria_id, descricao FROM series_recorrencia WHERE id = ?",
            (serie_id,)).fetchone()
        posicao = cursor.execute("SELECT COALESCE(MAX(posicao), 0) FROM contas WHERE serie_id = ?",
                                 (serie_id,)).fetchone()[0]
        for parcela in plano["parcelas"]:
            valor = parcela["depois_centavos"] / 100
            if parcela["id"] is None:
                posicao += 1
                parcela["id"] = _inserir_ocorrencia(cursor, usuario_id, categoria_id, serie_id, nome, valor,
                                                    parcela["vencimento"], descricao, posicao=posicao)
            elif parcela["situacao"] == "recalculada":
                cursor.execute("UPDATE contas SET valor = ? WHERE id = ?", (valor, parcela["id"]))
        ultima_vaga = plano["parcelas"][-1]["vaga"]
        campos = ["data_termino = ?", "horizonte_gerado_ate = ?"]
        valores = [ultima_vaga[:7], ultima_vaga]
        if plano["valor_modelo_centavos"] is not None:
            campos.append("valor = ?")
            valores.append(plano["valor_modelo_centavos"] / 100)
        cursor.execute(f"UPDATE series_recorrencia SET {', '.join(campos)} WHERE id = ?", (*valores, serie_id))
    return plano


def _conferir_edicao_de_parcela(cursor, conta_id, serie_id, valor_atual, vencimento_atual, valor, data_vencimento):
    """D5/P4/C7 ("Somente este mês" numa parcela): valor e vencimento só mudam numa
    parcela sem registros de pagamento; o novo vencimento não pode cair no mês de
    outra parcela do mesmo parcelamento."""
    muda_valor = valor is not None and valor != valor_atual
    muda_data = data_vencimento is not None and data_vencimento != vencimento_atual
    if (muda_valor or muda_data) and _parcela_protegida(cursor, conta_id):
        raise ParcelamentoRecusadoError(MENSAGEM_PARCELA_PROTEGIDA_EDICAO)
    if muda_data and cursor.execute(
            "SELECT 1 FROM contas WHERE serie_id = ? AND id != ? AND substr(data_vencimento, 1, 7) = ?",
            (serie_id, conta_id, data_vencimento[:7])).fetchone():
        raise ParcelamentoRecusadoError(MENSAGEM_COMPETENCIA_DE_OUTRA_PARCELA)


def _editar_parcelada_em_diante(conta_id, serie_id, posicao_referencia, nome=None, valor=None, categoria_id=None,
                                data_vencimento=None, remover_categoria=False, descricao=None,
                                remover_descricao=False):
    """
    "Este mês em diante" numa parcela (Etapa 7). Nome, categoria e descrição: a
    selecionada, as seguintes e o modelo da série, como nas recorrências (5.1).
    Valor coletivo: recusado (o valor de várias parcelas muda por
    `alterar_parcelamento`; decisão pendente). Vencimento (C7/P4/E6): a
    selecionada recebe a data; as seguintes seguem mês a mês a partir dela, com o
    novo dia; as protegidas mantêm o vencimento e precisam continuar no próprio
    mês da nova sequência -- senão, recusa integral; o término passa a ser o mês
    da última parcela. A selecionada não pode ter registros de pagamento nem ir
    para antes da parcela anterior. Uma transação.
    """
    with transacao() as cursor:
        return _editar_parcelada_em_diante_no_cursor(
            cursor, conta_id, serie_id, posicao_referencia, nome=nome, valor=valor, categoria_id=categoria_id,
            data_vencimento=data_vencimento, remover_categoria=remover_categoria, descricao=descricao,
            remover_descricao=remover_descricao)


def _editar_parcelada_em_diante_no_cursor(cursor, conta_id, serie_id, posicao_referencia, nome=None, valor=None,
                                          categoria_id=None, data_vencimento=None, remover_categoria=False,
                                          descricao=None, remover_descricao=False):
    """6.13 (correção 1): núcleo de `_editar_parcelada_em_diante` no cursor recebido (D14)."""
    if valor is not None:
        raise ParcelamentoRecusadoError(MENSAGEM_VALOR_COLETIVO_PARCELADA)
    parcelas = [p for p in _parcelas(cursor, serie_id) if p["posicao"] >= posicao_referencia]
    if data_vencimento is not None:
        if parcelas[0]["protegida"]:
            raise ParcelamentoRecusadoError(MENSAGEM_PARCELA_PROTEGIDA_EDICAO)
        anterior = cursor.execute(
            "SELECT data_prevista FROM contas WHERE serie_id = ? AND posicao < ? ORDER BY posicao DESC LIMIT 1",
            (serie_id, posicao_referencia)).fetchone()
        if anterior is not None and data_vencimento[:7] <= anterior[0][:7]:
            raise VencimentoAntesDaParcelaAnteriorError()
        ano, mes, dia = map(int, data_vencimento.split("-"))
        vagas = [data_vencimento]
        for _ in parcelas[1:]:
            ano, mes = (ano + 1, 1) if mes == 12 else (ano, mes + 1)
            vagas.append(date(ano, mes, _ajustar_dia(ano, mes, dia)).isoformat())
        for parcela, vaga in zip(parcelas, vagas):
            if parcela["protegida"]:
                if parcela["vencimento"][:7] != vaga[:7]:
                    raise ParcelamentoRecusadoError(MENSAGEM_VENCIMENTO_COM_PROTEGIDAS)
            else:
                cursor.execute("UPDATE contas SET data_vencimento = ?, data_prevista = ? WHERE id = ?",
                               (vaga, vaga, parcela["id"]))
        cursor.execute(
            "UPDATE series_recorrencia SET dia_ancora = ?, data_inicio = ?, posicao_ancora = ?, "
            "data_termino = ?, horizonte_gerado_ate = ? WHERE id = ?",
            (dia, data_vencimento, posicao_referencia, vagas[-1][:7], vagas[-1], serie_id))
    campos, valores = [], []
    if nome is not None:
        campos.append("nome = ?")
        valores.append(nome)
    if remover_categoria:
        campos.append("categoria_id = NULL")
    elif categoria_id is not None:
        campos.append("categoria_id = ?")
        valores.append(categoria_id)
    if remover_descricao:
        campos.append("descricao = NULL")
    elif descricao is not None:
        campos.append("descricao = ?")
        valores.append(descricao)
    if campos:
        cursor.execute(f"UPDATE contas SET {', '.join(campos)} WHERE serie_id = ? AND posicao >= ?",
                       (*valores, serie_id, posicao_referencia))
        cursor.execute(f"UPDATE series_recorrencia SET {', '.join(campos)} WHERE id = ?", (*valores, serie_id))
    return True


def _recusar_se_parcelada(conta_id):
    """Regra estrutural da 6.12: operações que mudariam o tipo de uma conta
    parcelada são recusadas antes de qualquer gravação."""
    conexao = conectar()
    try:
        linha = conexao.execute("SELECT serie_id FROM contas WHERE id = ?", (conta_id,)).fetchone()
    finally:
        conexao.close()
    if linha is not None and serie_parcelada(linha[0]):
        raise ParcelamentoRecusadoError(MENSAGEM_PARCELADA_NAO_MUDA_DE_TIPO)


# ------------------------------------------------------------------
#  Sino 6.12 (Etapa 8): recorrências de valor VARIÁVEL (R2, R8, R9).
#
#  Série variável = linha em `series_valor_variavel` (sem linha = Fixa, o
#  comportamento da 6.11). A primeira ocorrência sempre tem valor informado; as
#  seguintes -- na criação, na transformação de uma Única (R2) e na geração sob
#  demanda -- nascem com VALOR PENDENTE: linha em `ocorrencias_valor_pendente` e
#  `contas.valor = 0` só como marcador interno (nunca exibido nem somado).
#  Ocorrência pendente não recebe pagamento (nem "Marcar como paga", nem
#  pagamento parcial): a recusa fica aqui e em `pagamentos.py`, pois a v11 não
#  tem gatilho em `pp_pagamentos`; o gatilho da v11 impede o inverso (marcar
#  como pendente uma ocorrência com registros).
#  Etapa 9: informar o valor (a ocorrência deixa de ser pendente na mesma
#  gravação; R$ 0,00 é valor conhecido), R5 ("Este mês em diante" numa
#  variável muda só a selecionada e o valor-modelo), R3 (Fixo -> Variável) e
#  R4 (Variável -> Fixo), com o alcance da X3.
# ------------------------------------------------------------------
MENSAGEM_PRIMEIRO_VALOR_OBRIGATORIO = "Informe o valor da primeira ocorrência."
MENSAGEM_PAGAMENTO_COM_VALOR_PENDENTE = ("Esta conta está com valor pendente. Informe o valor antes de registrar "
                                         "um pagamento.")
MENSAGEM_VALOR_INVALIDO = "Informe um valor válido."
MENSAGEM_SO_RECORRENCIA_ATIVA = "Só uma recorrência ativa pode ter o valor fixo ou variável alterado."
MENSAGEM_JA_VARIAVEL = "Esta recorrência já tem valor variável."
MENSAGEM_JA_FIXA = "Esta recorrência já tem valor fixo."
MENSAGEM_PENDENTES_ANTERIORES = ("Há ocorrências anteriores a esta com valor pendente. Informe esses valores ou "
                                 "faça a mudança a partir da primeira ocorrência pendente. Nada foi alterado.")
MENSAGEM_VARIAVEL_NAO_MUDA_FREQUENCIA = "Uma recorrência de valor variável não pode mudar de frequência."
MENSAGEM_TRANSFORMAR_COM_VALOR_PENDENTE = "Esta conta está com valor pendente: informe o valor antes de transformá-la."
MENSAGEM_PARCELAR_COM_VALOR_PENDENTE = "Esta conta está com valor pendente: informe o valor antes de parcelá-la."


class ValorVariavelRecusadoError(ValueError):
    """Sino 6.12 (Etapa 8): operação recusada por valor pendente ou série variável (nada é gravado)."""


def _serie_variavel_no_cursor(cursor, serie_id):
    if serie_id is None or not _tabela_existe(cursor, TABELA_SERIES_VARIAVEIS):
        return False
    return cursor.execute(f"SELECT 1 FROM {TABELA_SERIES_VARIAVEIS} WHERE serie_id = ?",
                          (serie_id,)).fetchone() is not None


def serie_variavel(serie_id):
    """True se a série tem valor variável (só leitura)."""
    conexao = conectar()
    try:
        return _serie_variavel_no_cursor(conexao.cursor(), serie_id)
    finally:
        conexao.close()


def _valor_pendente_no_cursor(cursor, conta_id):
    if not _tabela_existe(cursor, TABELA_VALOR_PENDENTE):
        return False
    return cursor.execute(f"SELECT 1 FROM {TABELA_VALOR_PENDENTE} WHERE conta_id = ?",
                          (conta_id,)).fetchone() is not None


def conta_com_valor_pendente(conta_id):
    """True se a ocorrência está com o valor pendente (só leitura)."""
    conexao = conectar()
    try:
        return _valor_pendente_no_cursor(conexao.cursor(), conta_id)
    finally:
        conexao.close()


def _agora_iso():
    return datetime.now().isoformat(timespec="seconds")


def _registrar_serie_variavel(cursor, serie_id):
    cursor.execute(f"INSERT INTO {TABELA_SERIES_VARIAVEIS} (serie_id, definido_em) VALUES (?, ?)",
                   (serie_id, _agora_iso()))


def _marcar_valor_pendente(cursor, ids):
    """Ocorrências novas (sem pagamentos) passam a ter o valor pendente; o gatilho da
    v11 recusa (e a transação inteira é desfeita) se alguma tiver registros de pagamento."""
    agora = _agora_iso()
    for conta_id in ids:
        cursor.execute("UPDATE contas SET valor = 0 WHERE id = ?", (conta_id,))
        cursor.execute(f"INSERT INTO {TABELA_VALOR_PENDENTE} (conta_id, definido_em) VALUES (?, ?)",
                       (conta_id, agora))


def _valor_valido(valor):
    return valor is not None and not isinstance(valor, bool) and isinstance(valor, (int, float)) and valor >= 0


def _exigir_primeiro_valor(valor):
    if not _valor_valido(valor):
        raise ValorVariavelRecusadoError(MENSAGEM_PRIMEIRO_VALOR_OBRIGATORIO)


def _informar_valor_no_cursor(cursor, conta_id, valor):
    """Etapa 9: a ocorrência pendente recebe `valor` e deixa de ser pendente (mesma transação)."""
    cursor.execute("UPDATE contas SET valor = ? WHERE id = ?", (valor, conta_id))
    cursor.execute(f"DELETE FROM {TABELA_VALOR_PENDENTE} WHERE conta_id = ?", (conta_id,))


def _serie_para_comportamento(cursor, conta_id):
    """(serie_id, posicao) de uma ocorrência de recorrência ATIVA e não parcelada; senão recusa."""
    linha = cursor.execute("SELECT serie_id, posicao FROM contas WHERE id = ?", (conta_id,)).fetchone()
    if linha is None or linha[0] is None:
        raise ValorVariavelRecusadoError(MENSAGEM_SO_RECORRENCIA_ATIVA)
    serie_id, posicao = linha
    ativa = cursor.execute("SELECT ativa FROM series_recorrencia WHERE id = ?", (serie_id,)).fetchone()
    if ativa is None or ativa[0] != 1:
        raise ValorVariavelRecusadoError(MENSAGEM_SO_RECORRENCIA_ATIVA)
    if _serie_parcelada_no_cursor(cursor, serie_id):
        raise ValorVariavelRecusadoError(MENSAGEM_PARCELADA_NAO_MUDA_DE_TIPO)
    return serie_id, posicao


def _plano_tornar_variavel(cursor, conta_id):
    """R3/X3: as ocorrências SEGUINTES livres (sem registros de pagamento ou quitação e sem
    edição individual) ficam pendentes; a selecionada, as anteriores, as protegidas e as
    editadas mantêm o valor."""
    serie_id, posicao = _serie_para_comportamento(cursor, conta_id)
    if _serie_variavel_no_cursor(cursor, serie_id):
        raise ValorVariavelRecusadoError(MENSAGEM_JA_VARIAVEL)
    seguintes = cursor.execute("SELECT id, editado_individualmente FROM contas WHERE serie_id = ? AND posicao > ? "
                               "ORDER BY posicao", (serie_id, posicao)).fetchall()
    livres = [i for i, editado in seguintes if editado != 1 and not _parcela_protegida(cursor, i)]
    return {"serie_id": serie_id, "pendentes": livres,
            "mantidas": [i for i, _ in seguintes if i not in livres]}


def previa_tornar_variavel(conta_id):
    """Só leitura: o que R3 faria (ids que ficariam pendentes e os mantidos); recusa como na gravação."""
    conexao = conectar()
    try:
        plano = _plano_tornar_variavel(conexao.cursor(), conta_id)
    finally:
        conexao.close()
    return {"pendentes": plano["pendentes"], "mantidas": plano["mantidas"]}


def tornar_variavel(conta_id):
    """R3 (X3): Fixo -> Variável a partir da ocorrência selecionada, numa transação.
    A frequência, os pagamentos e os estornos não mudam. Devolve os ids que ficaram pendentes."""
    with transacao() as cursor:
        plano = _plano_tornar_variavel(cursor, conta_id)
        _registrar_serie_variavel(cursor, plano["serie_id"])
        _marcar_valor_pendente(cursor, plano["pendentes"])
    return plano["pendentes"]


def _ultimo_valor_conhecido(cursor, serie_id):
    linha = cursor.execute(
        f"SELECT valor FROM contas WHERE serie_id = ? AND {_sql_valor_conhecido(cursor)} "
        "ORDER BY posicao DESC LIMIT 1", (serie_id,)).fetchone()
    if linha is None:
        linha = cursor.execute("SELECT valor FROM series_recorrencia WHERE id = ?", (serie_id,)).fetchone()
    return linha[0]


def _plano_tornar_fixa(cursor, conta_id):
    """R4/X3: a selecionada (se pendente) e as SEGUINTES pendentes recebem o valor fixo; os
    valores informados, as protegidas e as editadas não mudam. Pendentes ANTERIORES à
    selecionada: recusa (a série fixa não pode ficar com valor pendente)."""
    serie_id, posicao = _serie_para_comportamento(cursor, conta_id)
    if not _serie_variavel_no_cursor(cursor, serie_id):
        raise ValorVariavelRecusadoError(MENSAGEM_JA_FIXA)
    pendentes = cursor.execute(
        f"SELECT c.id, c.posicao FROM contas c JOIN {TABELA_VALOR_PENDENTE} v ON v.conta_id = c.id "
        "WHERE c.serie_id = ? ORDER BY c.posicao", (serie_id,)).fetchall()
    return {"serie_id": serie_id, "preencher": [i for i, pos in pendentes if pos >= posicao],
            "anteriores": [i for i, pos in pendentes if pos < posicao],
            "sugestao": _ultimo_valor_conhecido(cursor, serie_id)}


def previa_tornar_fixa(conta_id):
    """Só leitura: valor sugerido (o último informado), ids que receberiam o valor e a recusa
    (texto) se houver pendentes anteriores à selecionada."""
    conexao = conectar()
    try:
        plano = _plano_tornar_fixa(conexao.cursor(), conta_id)
    finally:
        conexao.close()
    return {"sugestao": plano["sugestao"], "preencher": plano["preencher"],
            "recusa": MENSAGEM_PENDENTES_ANTERIORES if plano["anteriores"] else None}


def tornar_fixa(conta_id, valor):
    """R4 (X3): Variável -> Fixo com o valor informado (obrigatório), numa transação: a série
    deixa de ser variável, o valor-modelo passa a ser `valor` e as pendentes da selecionada em
    diante recebem esse valor. Devolve os ids preenchidos."""
    if not _valor_valido(valor):
        raise ValorVariavelRecusadoError(MENSAGEM_VALOR_INVALIDO)
    with transacao() as cursor:
        plano = _plano_tornar_fixa(cursor, conta_id)
        if plano["anteriores"]:
            raise ValorVariavelRecusadoError(MENSAGEM_PENDENTES_ANTERIORES)
        for oc_id in plano["preencher"]:
            _informar_valor_no_cursor(cursor, oc_id, valor)
        cursor.execute(f"DELETE FROM {TABELA_SERIES_VARIAVEIS} WHERE serie_id = ?", (plano["serie_id"],))
        cursor.execute("UPDATE series_recorrencia SET valor = ? WHERE id = ?", (valor, plano["serie_id"]))
    return plano["preencher"]


def _recusar_se_variavel(conta_id):
    """R6 para as séries variáveis (a 6.12 não oferece "Alterar frequência" a elas)."""
    conexao = conectar()
    try:
        cursor = conexao.cursor()
        linha = cursor.execute("SELECT serie_id FROM contas WHERE id = ?", (conta_id,)).fetchone()
        variavel = linha is not None and _serie_variavel_no_cursor(cursor, linha[0])
    finally:
        conexao.close()
    if variavel:
        raise ValorVariavelRecusadoError(MENSAGEM_VARIAVEL_NAO_MUDA_FREQUENCIA)


def _sql_eh_pendente(cursor, coluna_id="contas.id"):
    """Expressão SQL 1/0: a conta está com valor pendente? (0 sem a tabela)."""
    if not _tabela_existe(cursor, TABELA_VALOR_PENDENTE):
        return "0"
    return f"(CASE WHEN {coluna_id} IN (SELECT conta_id FROM {TABELA_VALOR_PENDENTE}) THEN 1 ELSE 0 END)"


def pendentes_do_periodo(usuario_id, inicio, fim):
    """V7: quantas contas com valor pendente vencem entre `inicio` e `fim` (ISO, inclusive)."""
    conexao = conectar()
    try:
        return conexao.execute(
            f"SELECT COALESCE(SUM({_sql_eh_pendente(conexao.cursor())}), 0) FROM contas "
            "WHERE usuario_id = ? AND data_vencimento BETWEEN ? AND ?", (usuario_id, inicio, fim)).fetchone()[0]
    finally:
        conexao.close()


def pendentes_por_mes(usuario_id, primeiro_ano_mes, ultimo_ano_mes):
    """V7: {"AAAA-MM": quantidade} só dos meses do intervalo com contas de valor pendente."""
    conexao = conectar()
    try:
        linhas = conexao.execute(
            f"SELECT substr(data_vencimento, 1, 7), SUM({_sql_eh_pendente(conexao.cursor())}) FROM contas "
            "WHERE usuario_id = ? AND substr(data_vencimento, 1, 7) BETWEEN ? AND ? GROUP BY 1",
            (usuario_id, primeiro_ano_mes, ultimo_ano_mes)).fetchall()
    finally:
        conexao.close()
    return {mes: n for mes, n in linhas if n}


def pendentes_por_ano(usuario_id):
    """V7: {ano: quantidade} só dos anos com contas de valor pendente."""
    conexao = conectar()
    try:
        linhas = conexao.execute(
            f"SELECT substr(data_vencimento, 1, 4), SUM({_sql_eh_pendente(conexao.cursor())}) FROM contas "
            "WHERE usuario_id = ? GROUP BY 1", (usuario_id,)).fetchall()
    finally:
        conexao.close()
    return {int(ano): n for ano, n in linhas if n}


def pendentes_por_categoria(usuario_id, inicio, fim):
    """V7: {categoria_id (None = sem categoria): quantidade} das contas com valor pendente no período."""
    conexao = conectar()
    try:
        cursor = conexao.cursor()
        if _tabela_existe(cursor, TABELA_F1_FATURAS):
            # F1 (Etapa 1C): a compra de superconta sem categoria própria conta na categoria da superconta
            # (herança dinâmica, alternativa b) -- a mesma em que o valor dela entra no gráfico.
            categoria = ("COALESCE(contas.categoria_id, (SELECT s.categoria_id FROM f1_supercontas s WHERE s.id = "
                         "COALESCE((SELECT l.superconta_id FROM f1_lancamentos l WHERE l.conta_id = contas.id), "
                         "(SELECT ls.superconta_id FROM f1_lancamentos_series ls WHERE ls.serie_id = contas.serie_id))))")
        else:
            categoria = "categoria_id"
        linhas = conexao.execute(
            f"SELECT {categoria}, SUM({_sql_eh_pendente(cursor)}) FROM contas "
            "WHERE usuario_id = ? AND data_vencimento BETWEEN ? AND ? GROUP BY 1",
            (usuario_id, inicio, fim)).fetchall()
    finally:
        conexao.close()
    return {categoria_id: n for categoria_id, n in linhas if n}


def obter_info_serie(serie_id):
    """
    Dados de uma série para exibição (frase contextual de recorrência,
    §5.8/RF29 revisado -- D7): frequência, término e se está ativa.
    Somente leitura. Retorna `None` se `serie_id` for `None` ou não
    corresponder a nenhuma série.
    """
    if serie_id is None:
        return None
    conexao = conectar()
    cursor = conexao.cursor()
    cursor.execute(
        "SELECT frequencia, data_termino, ativa FROM series_recorrencia WHERE id = ?",
        (serie_id,),
    )
    linha = cursor.fetchone()
    conexao.close()
    if linha is None:
        return None
    frequencia, data_termino, ativa = linha
    return {"frequencia": frequencia, "data_termino": data_termino, "ativa": ativa == 1}


def serie_esta_ativa(serie_id):
    """
    True se `serie_id` existe e está ativa (`series_recorrencia.ativa = 1`);
    False se foi encerrada (RF29 revisado -- `encerrar_recorrencia`, `ativa = 0`) ou
    se `serie_id` não corresponde a nenhuma série -- nos dois casos a
    resposta prática para quem chama é a mesma: não deve ser tratada como
    recorrência em funcionamento (RF27, "Este mês em diante" do RF20,
    geração sob demanda).

    Somente leitura -- não altera nenhum dado.
    """
    conexao = conectar()
    cursor = conexao.cursor()
    cursor.execute("SELECT ativa FROM series_recorrencia WHERE id = ?", (serie_id,))
    linha = cursor.fetchone()
    conexao.close()
    return linha is not None and linha[0] == 1


def marcar_conta_como_paga(conta_id, data_pagamento=None, apos_inserir=None):
    """
    Marca a ocorrência como paga (RF06/RF24/5.10). Se `data_pagamento` não
    for informada, usa a data atual. Rejeita data de pagamento futura --
    nada é alterado e a função retorna False. Afeta somente esta
    ocorrência: nunca outras da mesma série (5.9/5.1). Retorna True quando
    a alteração é aplicada. `apos_inserir(cursor, pagamento_id)` (F1, opcional): roda
    na MESMA transação, logo depois do registro do saldo; se falhar, nada é gravado.
    """
    data_pagamento = data_pagamento or date.today().isoformat()
    if data_pagamento > date.today().isoformat():
        return False

    conexao = conectar()
    conexao.isolation_level = None
    cursor = conexao.cursor()
    try:
        cursor.execute("BEGIN IMMEDIATE;")
        # Pagamentos parciais: toda quitação registra um
        # pagamento individual com o saldo restante -- 'integral' quando não
        # havia pagamentos ativos, 'saldo' quando completa pagamentos parciais
        # (nunca o valor cheio de novo). Conta já paga: nada muda (sem
        # duplicar). A data de pagamento da conta é a deste pagamento, que é o
        # que completou o valor. Sem a tabela (banco anterior à v10), o de sempre.
        if _tabela_existe(cursor, TABELA_PAGAMENTOS):
            cursor.execute(
                f"SELECT c.status, c.valor, {_sql_total_pago_centavos(cursor, 'c.id')} FROM contas c WHERE c.id = ?",
                (conta_id,),
            )
            linha = cursor.fetchone()
            if linha is None or linha[0] == "pago":
                cursor.execute("ROLLBACK;")
                return False
            status, valor, pago_centavos = linha
            if _valor_pendente_no_cursor(cursor, conta_id):  # Sino 6.12 (Etapa 8): R8
                raise ValorVariavelRecusadoError(MENSAGEM_PAGAMENTO_COM_VALOR_PENDENTE)
            saldo = centavos_de(valor) - pago_centavos
            if saldo <= 0:
                cursor.execute("ROLLBACK;")
                return False
            cursor.execute(
                f"INSERT INTO {TABELA_PAGAMENTOS} (conta_id, valor_centavos, data_pagamento, tipo, registrado_em) "
                "VALUES (?, ?, ?, ?, ?)",
                (conta_id, saldo, data_pagamento, "integral" if pago_centavos == 0 else "saldo",
                 datetime.now().isoformat(timespec="seconds")),
            )
            if apos_inserir is not None:
                apos_inserir(cursor, cursor.lastrowid)
        cursor.execute(
            "UPDATE contas SET status = 'pago', data_pagamento = ? WHERE id = ?",
            (data_pagamento, conta_id),
        )
        cursor.execute("COMMIT;")
    except BaseException:
        _reverter_transacao(conexao)
        raise
    finally:
        conexao.close()
    return True


class OperacaoDaAvistaError(ValueError):
    """F1 À Vista (E4): a fatura e as compras de uma superconta à vista são pagas pelas próprias compras --
    o status pago não se desfaz nem tem a data editada por aqui."""

    def __init__(self):
        super().__init__("Na superconta à vista, as compras já são pagas: o pagamento não se desfaz nem se "
                         "edita. Para corrigir, edite ou exclua a compra.")


def _e_da_avista(cursor, conta_id):
    """A conta é a fatura ou uma compra de superconta à vista (v13)?"""
    if not _coluna_existe(cursor, TABELA_F1_SUPERCONTAS, "modalidade"):
        return False
    return cursor.execute(
        """SELECT 1 FROM f1_supercontas s WHERE s.modalidade = 'avista' AND s.id IN (
               SELECT superconta_id FROM f1_faturas WHERE conta_id = ?
               UNION SELECT superconta_id FROM f1_lancamentos WHERE conta_id = ?)""",
        (conta_id, conta_id)).fetchone() is not None


def marcar_conta_como_pendente(conta_id):
    """
    Reverte a ocorrência para pendente e limpa `data_pagamento` (RF06/5.10).
    Afeta somente esta ocorrência. F1 À Vista (E4): recusado na fatura e nas
    compras de superconta à vista (`OperacaoDaAvistaError`).
    """
    conexao = conectar()
    cursor = conexao.cursor()
    try:
        if _e_da_avista(cursor, conta_id):
            raise OperacaoDaAvistaError()
        _exigir_sem_pagamentos(cursor, "desmarcar", "id = ?", (conta_id,), so_ativos=True)
    except (PagamentosRegistradosError, OperacaoDaAvistaError):
        conexao.close()
        raise
    cursor.execute(
        "UPDATE contas SET status = 'pendente', data_pagamento = NULL WHERE id = ?",
        (conta_id,),
    )
    conexao.commit()
    conexao.close()


def editar_data_pagamento(conta_id, nova_data):
    """
    Altera a data de pagamento de uma ocorrência (RF06/5.10). Rejeita data
    futura -- nada é alterado e a função retorna False. Não altera
    `data_vencimento` nem qualquer outra ocorrência da série (5.9/5.1).
    Retorna True quando a alteração é aplicada.
    """
    if nova_data > date.today().isoformat():
        return False

    conexao = conectar()
    cursor = conexao.cursor()
    if _e_da_avista(cursor, conta_id):  # F1 À Vista (E4): a data é a da compra (edita-se a compra)
        conexao.close()
        raise OperacaoDaAvistaError()
    # Pagamentos parciais: com pagamentos ativos, a data de pagamento da conta
    # não é uma segunda informação -- muda-se a data do pagamento que completou o
    # valor (o último ativo na ordem de registro) e a da conta acompanha. Valor,
    # total pago, saldo e demais registros ficam como estão. Conta em aberto com
    # pagamentos parciais não tem data de quitação a alterar.
    if _contas_com_pagamentos(cursor, "id = ?", (conta_id,), so_ativos=True):
        status = cursor.execute("SELECT status FROM contas WHERE id = ?", (conta_id,)).fetchone()[0]
        if status != "pago":
            conexao.close()
            raise PagamentosRegistradosError("data")
        cursor.execute(
            f"UPDATE {TABELA_PAGAMENTOS} SET data_pagamento = ? WHERE id = (SELECT id FROM {TABELA_PAGAMENTOS} "
            "WHERE conta_id = ? AND estornado_em IS NULL ORDER BY id DESC LIMIT 1)",
            (nova_data, conta_id),
        )
        _sincronizar_quitacao(cursor, "id = ?", (conta_id,))
        conexao.commit()
        conexao.close()
        return True
    cursor.execute(
        "UPDATE contas SET data_pagamento = ? WHERE id = ?",
        (nova_data, conta_id),
    )
    conexao.commit()
    conexao.close()
    return True


def _normalizar_entrada_descricao(descricao, remover_descricao):
    """
    5.22: `(descricao, remover_descricao)` já normalizados. Uma descrição
    informada que fica vazia após o strip é o mesmo que removê-la; a
    remoção explícita tem prioridade sobre um texto informado junto.
    """
    if remover_descricao:
        return None, True
    if descricao is None:
        return None, False  # não enviada: não alterar
    descricao = normalizar_descricao(descricao)
    return descricao, descricao is None


def editar_conta_ocorrencia(conta_id, nome=None, valor=None, categoria_id=None, data_vencimento=None,
                             remover_categoria=False, descricao=None, remover_descricao=False,
                             pp_diferenca=None):
    """
    RF20 "Somente este mês" (5.6): altera nome/valor/categoria/data de
    vencimento de uma única ocorrência. Sem restrição de mês/ano — a trava
    do modelo antigo (conta_fixa) não existe mais no v5.0 (seção 9); quem
    determina o que pode mudar é a posição da ocorrência e seu estado, não
    o mês do calendário atual.

    Se a ocorrência pertence a uma série (`serie_id IS NOT NULL`), marca
    `editado_individualmente = 1`: passa a ser histórico protegido contra
    um ajuste mecânico futuro da série (RF27, seção 5.5) — ver o princípio
    geral em 5.1. Para conta avulsa (`serie_id` NULL) o campo não é
    tocado — não há série para a ocorrência "seguir" ou se desviar.

    `None` em `nome`/`valor`/`data_vencimento`/`categoria_id` significa "não
    alterar este campo" (não "limpar" — mesma convenção já usada em
    `editar_categoria`). Como essa convenção não permite distinguir "não
    mexer na categoria" de "remover a categoria" (RF07/5.11 -- ambos
    seriam `categoria_id=None`), `remover_categoria=True` é o sinal
    explícito para o segundo caso -- aplica `categoria_id = NULL` e tem
    prioridade sobre `categoria_id` quando os dois forem informados juntos
    (não deveria acontecer, mas a prioridade evita ambiguidade). Retorna
    False se a conta não existir; True quando a alteração é aplicada
    (inclusive quando nenhum campo foi informado — nada a fazer).

    Descrição (5.22): mesma convenção -- `descricao=None` é "não alterar" e
    `remover_descricao=True` grava NULL. O texto é gravado normalizado
    (strip nas bordas, quebras internas preservadas); uma descrição
    informada que fica vazia equivale a removê-la.

    Limites (5.23): só `nome`/`descricao` efetivamente enviados são
    validados, antes de qualquer gravação (`LimiteDeCaracteresError`);
    valores antigos não enviados nunca são revalidados nem cortados (P4).
    """
    descricao, remover_descricao = _normalizar_entrada_descricao(descricao, remover_descricao)
    _validar_textos_conta(nome, descricao)

    with transacao() as cursor:
        return _editar_conta_ocorrencia_no_cursor(
            cursor, conta_id, nome=nome, valor=valor, categoria_id=categoria_id,
            data_vencimento=data_vencimento, remover_categoria=remover_categoria, descricao=descricao,
            remover_descricao=remover_descricao, pp_diferenca=pp_diferenca)


def _editar_conta_ocorrencia_no_cursor(cursor, conta_id, nome=None, valor=None, categoria_id=None,
                                       data_vencimento=None, remover_categoria=False, descricao=None,
                                       remover_descricao=False, pp_diferenca=None):
    """
    Sino 6.12 (Etapa 2): núcleo de `editar_conta_ocorrencia` ("Somente este
    mês"), gravando só no `cursor` recebido (dentro de `transacao()`), sem
    COMMIT/ROLLBACK próprios. Mesmas recusas antes de gravar e mesmo retorno.
    """
    descricao, remover_descricao = _normalizar_entrada_descricao(descricao, remover_descricao)
    _validar_textos_conta(nome, descricao)

    cursor.execute("SELECT serie_id, valor, data_vencimento FROM contas WHERE id = ?", (conta_id,))
    linha = cursor.fetchone()
    if linha is None:
        return False
    serie_id = linha[0]
    if _serie_parcelada_no_cursor(cursor, serie_id):  # Sino 6.12 (Etapa 7): D5, P4, C7
        _conferir_edicao_de_parcela(cursor, conta_id, serie_id, linha[1], linha[2], valor, data_vencimento)
    informar = valor is not None and _valor_pendente_no_cursor(cursor, conta_id)  # Sino 6.12 (Etapa 9)
    if informar and not _valor_valido(valor):
        raise ValorVariavelRecusadoError(MENSAGEM_VALOR_INVALIDO)
    if valor is not None and valor != linha[1]:
        # Pagamentos parciais: o novo valor não pode ficar abaixo do que já foi pago
        _exigir_valor_cobre_pagamentos(cursor, valor, "id = ?", (conta_id,))
        if pp_diferenca is not None:  # conta quitada: só a que a tela mostrava
            _conferir_quitada(cursor, conta_id, pp_diferenca["esperado"])

    campos, valores = [], []
    if nome is not None:
        campos.append("nome = ?")
        valores.append(nome)
    if valor is not None:
        campos.append("valor = ?")
        valores.append(valor)
    if remover_categoria:
        campos.append("categoria_id = NULL")
    elif categoria_id is not None:
        campos.append("categoria_id = ?")
        valores.append(categoria_id)
    if data_vencimento is not None:
        campos.append("data_vencimento = ?")
        valores.append(data_vencimento)
    if remover_descricao:
        campos.append("descricao = NULL")
    elif descricao is not None:
        campos.append("descricao = ?")
        valores.append(descricao)
    if serie_id is not None and campos:
        campos.append("editado_individualmente = 1")

    if campos:
        sql = f"UPDATE contas SET {', '.join(campos)} WHERE id = ?"
        cursor.execute(sql, (*valores, conta_id))
        if informar:  # Etapa 9: deixa de ser pendente só junto com a gravação do valor
            cursor.execute(f"DELETE FROM {TABELA_VALOR_PENDENTE} WHERE conta_id = ?", (conta_id,))
        if valor is not None:  # Pagamentos parciais: saldo e status pelos pagamentos ativos
            if pp_diferenca is not None and pp_diferenca["registrar"]:
                _registrar_diferenca(cursor, conta_id)  # mesma transação da alteração do valor
            _sincronizar_quitacao(cursor, "id = ?", (conta_id,))
    return True


MENSAGEM_VENCIMENTO_ANTES_DA_PARCELA_ANTERIOR = (
    "Para alterar esta conta e as próximas, escolha um mês posterior ao da ocorrência anterior."
)


MENSAGEM_COMPETENCIA_COM_PAGAMENTOS = (
    "O mês escolhido já tem uma ocorrência com pagamentos registrados desta recorrência. "
    "Escolha outro mês ou altere somente esta ocorrência."
)

MENSAGENS_COMPETENCIA_COM_PAGAMENTOS = {
    "mesmo_mes": MENSAGEM_COMPETENCIA_COM_PAGAMENTOS,
    "depois": "Há uma ocorrência com pagamentos registrados desta recorrência antes do mês escolhido. "
              "Escolha um mês anterior a ela ou altere somente esta ocorrência.",
    "ano": "O ano escolhido já tem uma ocorrência com pagamentos registrados desta recorrência anual. "
           "Escolha outro ano ou altere somente esta ocorrência.",
}


class CompetenciaComPagamentosError(ValueError):
    """
    Sino 6.10 (I4, complementar à I1): "Este mês em diante" levaria a
    selecionada para o mesmo mês de uma ocorrência seguinte que tem pagamentos
    (e por isso fica no mês, H2) -- seriam duas cobranças no mesmo mês --, para
    depois desse mês (a série sairia da ordem do calendário) ou, numa série
    anual, para um ano já ocupado por uma ocorrência paga (I2). Recusado
    integralmente, antes de qualquer gravação; nada é excluído, substituído ou
    fundido. `motivo` = "mesmo_mes", "depois" ou "ano".
    """

    def __init__(self, motivo="mesmo_mes"):
        self.motivo = motivo
        super().__init__(MENSAGENS_COMPETENCIA_COM_PAGAMENTOS[motivo])


class VencimentoAntesDaParcelaAnteriorError(ValueError):
    """
    D5 (Etapa 2b): "Este mês em diante" com um novo vencimento cuja
    competência não é posterior à VAGA (`data_prevista`) da ocorrência
    imediatamente anterior na série. Recusado antes de qualquer gravação.
    """

    def __init__(self):
        super().__init__(MENSAGEM_VENCIMENTO_ANTES_DA_PARCELA_ANTERIOR)


def editar_conta_serie(conta_id, nome=None, valor=None, categoria_id=None, data_vencimento=None,
                        remover_categoria=False, descricao=None, remover_descricao=False,
                        pp_diferenca=None):
    """
    RF20 "Este mês em diante" (5.6): aplica nome/valor/categoria/data à
    ocorrência selecionada e às futuras da mesma série (posição lógica >=
    a da selecionada -- Etapa 2b; nunca pelo vencimento real) — INCLUSIVE
    ocorrências já editadas individualmente (`editado_individualmente=1`)
    ou já pagas. Decisão fechada da ERS (5.1): "Este mês em diante" é uma
    ação deliberada do usuário sobre a série no escopo que ele escolheu, e
    continua se aplicando à selecionada e às futuras exatamente como
    definido — a proteção de `editado_individualmente` só vale contra um
    ajuste MECÂNICO de outra operação (RF27, seção 5.5), nunca contra este
    escopo. `status` e `data_pagamento` nunca são tocados, para nenhuma
    ocorrência (5.9) — não fazem parte do que esta função altera.

    nome/valor/categoria são copiados literalmente para as ocorrências
    afetadas e para o "modelo" da série (`series_recorrencia`), para que
    ocorrências futuras ainda não geradas já nasçam com o novo padrão
    (9.3). Só campos realmente alterados em relação à ocorrência
    selecionada são propagados: um campo informado com o mesmo valor que
    ela já tem é ignorado (correção v6.0, Etapa 0).

    data_vencimento redefine a âncora da série a partir desta ocorrência
    (9.3): a ocorrência selecionada recebe exatamente a data informada (e
    essa passa a ser a sua vaga), e as futuras que ocupam vagas da grade
    atual -- a mesma quantidade -- são recalculadas
    em sequência a partir da nova âncora (dia/mês) e da frequência atual
    da série, sem arrasto (mesmo mecanismo de `_somar_mes`/`_somar_ano`
    usado na geração — seção 5.2). `dia_ancora`/`mes_ancora`/`data_inicio`
    da série são atualizados de acordo, `posicao_ancora` passa a ser a
    posição da selecionada e `horizonte_gerado_ate` a última vaga da nova
    sequência. D2: editadas preservadas fora da grade (outro mês numa série
    anual, ou além do término -- D4) mantêm data e vaga, e a sequência pula
    as competências que elas ocupam.
    D5: um novo vencimento cuja competência não seja posterior à vaga da
    ocorrência imediatamente anterior levanta
    `VencimentoAntesDaParcelaAnteriorError` antes de qualquer gravação
    (nenhum campo é alterado). Na primeira ocorrência não há limite.
    Sino 6.10 (exceção aprovada à ERS 5.1 -- ver `_plano_do_vencimento`):
    H2 -- as seguintes com pagamentos (ativos ou estornados) mantêm mês e
    ano, só com o novo dia; I1 -- a selecionada pode mudar de mês com os
    próprios pagamentos; I2 -- numa série anual, um ano já cobrado por uma
    ocorrência paga não ganha outra cobrança; I4 -- colisão da selecionada
    com uma seguinte com pagamentos levanta `CompetenciaComPagamentosError`
    antes de qualquer gravação.
    Se a série tem `data_termino` e a reorganização ultrapassaria esse
    limite, a chamada inteira é rejeitada (nada é alterado) e a função
    retorna False.

    `remover_categoria=True` (RF07/5.11) aplica `categoria_id = NULL` tanto
    às ocorrências afetadas quanto ao "modelo" da série, com prioridade
    sobre `categoria_id` -- mesma convenção de `editar_conta_ocorrencia`.

    Descrição (5.6/5.22, P3): `descricao`/`remover_descricao` seguem a mesma
    convenção de `editar_conta_ocorrencia` (normalizada; vazia = remover) e
    entram na mesma regra de "só o que mudou": adicionar, alterar ou
    remover a descrição da ocorrência selecionada é aplicado a ela, às
    futuras e ao modelo, de onde `gerar_ocorrencias_sob_demanda` a copia.

    Limites (5.23): validados DEPOIS do descarte dos campos iguais aos da
    ocorrência selecionada -- um nome antigo acima do limite que não foi
    alterado nunca bloqueia a edição de outro campo (P4). Acima do limite,
    levanta `LimiteDeCaracteresError` antes de qualquer gravação.

    Conta avulsa (`serie_id` NULL): delega para `editar_conta_ocorrencia`
    (CT40 — sem diálogo de escopo, edição direta).

    Série inativa (`ativa = 0`, encerrada via RF29 -- `encerrar_recorrencia`):
    a chamada é rejeitada (nada é alterado), mesmo contrato de retorno já
    usado para "reorganização ultrapassaria o término" -- False, sem
    exceção. RF29 (5.8) encerra o ajuste mecânico da série; sem esta
    checagem, "Este mês em diante" continuaria reorganizando âncora/datas
    de uma série que o usuário já havia removido. A rejeição acontece
    antes de qualquer UPDATE/DELETE/INSERT.

    Operação transacional: qualquer falha reverte tudo (ROLLBACK). Retorna
    True quando aplicada, False se rejeitada (conta inexistente, série
    inativa, ou reorganização ultrapassaria o término).
    """
    with transacao() as cursor:
        return _editar_conta_serie_no_cursor(
            cursor, conta_id, nome=nome, valor=valor, categoria_id=categoria_id, data_vencimento=data_vencimento,
            remover_categoria=remover_categoria, descricao=descricao, remover_descricao=remover_descricao,
            pp_diferenca=pp_diferenca)


def _editar_conta_serie_no_cursor(cursor, conta_id, nome=None, valor=None, categoria_id=None, data_vencimento=None,
                                  remover_categoria=False, descricao=None, remover_descricao=False,
                                  pp_diferenca=None):
    """6.13 (correção 1): núcleo de `editar_conta_serie` (mesmas regras, recusas e retorno), lendo e
    gravando só no `cursor` recebido, sem COMMIT/ROLLBACK próprios (D14) -- para compor com o
    término da recorrência numa única transação (`salvar_edicao_com_termino`)."""
    cursor.execute(
        """
        SELECT serie_id, data_vencimento, nome, valor, categoria_id, descricao, posicao
        FROM contas WHERE id = ?
        """,
        (conta_id,),
    )
    linha = cursor.fetchone()
    if linha is None:
        return False
    (serie_id, data_referencia, nome_atual, valor_atual, categoria_id_atual, descricao_atual,
     posicao_referencia) = linha
    descricao, remover_descricao = _normalizar_entrada_descricao(descricao, remover_descricao)
    # Sino 6.12 (Etapa 9): numa pendente, qualquer valor (inclusive 0,00) é informado, nunca "igual".
    selecionada_pendente = _valor_pendente_no_cursor(cursor, conta_id)
    if selecionada_pendente and valor is not None and not _valor_valido(valor):
        raise ValorVariavelRecusadoError(MENSAGEM_VALOR_INVALIDO)

    # Correção v6.0 (Etapa 0): só propaga o que o usuário realmente alterou
    # em relação à ocorrência selecionada. Um campo repetido com o mesmo
    # valor é tratado como "não alterar": a data repetida não redefine a
    # âncora (5.2, "sem arrasto" -- ex.: 28/02 numa série de âncora 31), e
    # nome/valor/categoria repetidos não sobrescrevem ocorrências futuras
    # que tenham valores próprios (editadas individualmente).
    if nome == nome_atual:
        nome = None
    if valor == valor_atual and not selecionada_pendente:
        valor = None
    if data_vencimento == data_referencia:
        data_vencimento = None
    if remover_categoria and categoria_id_atual is None:
        remover_categoria = False
    if not remover_categoria and categoria_id == categoria_id_atual:
        categoria_id = None
    if remover_descricao and descricao_atual is None:
        remover_descricao = False
    if descricao is not None and descricao == descricao_atual:
        descricao = None

    _validar_textos_conta(nome, descricao)

    if serie_id is None:
        return _editar_conta_ocorrencia_no_cursor(cursor, conta_id, nome=nome, valor=valor,
                                                  categoria_id=categoria_id, data_vencimento=data_vencimento,
                                                  remover_categoria=remover_categoria,
                                                  descricao=descricao, remover_descricao=remover_descricao,
                                                  pp_diferenca=pp_diferenca)

    cursor.execute(
        "SELECT frequencia, data_termino, ativa, mes_ancora FROM series_recorrencia WHERE id = ?",
        (serie_id,),
    )
    frequencia, data_termino, ativa, mes_ancora_atual = cursor.fetchone()
    if ativa == 0:
        return False
    if _serie_parcelada_no_cursor(cursor, serie_id):  # Sino 6.12 (Etapa 7): regras próprias
        return _editar_parcelada_em_diante_no_cursor(
            cursor, conta_id, serie_id, posicao_referencia, nome=nome, valor=valor, categoria_id=categoria_id,
            data_vencimento=data_vencimento, remover_categoria=remover_categoria, descricao=descricao,
            remover_descricao=remover_descricao)
    # Sino 6.12 (Etapa 9, R5): numa variável, o valor vai só para a selecionada e para o modelo.
    variavel = _serie_variavel_no_cursor(cursor, serie_id)

    if valor is not None:  # Pagamentos parciais: a selecionada segue as regras individuais (as protegidas não mudam)
        _exigir_valor_cobre_pagamentos(cursor, valor, "id = ?", (conta_id,))

    # D5: o novo vencimento precisa cair numa competência posterior à VAGA
    # da ocorrência imediatamente anterior (não ao vencimento real dela, que
    # pode ter sido movido). Sem anterior (primeira ocorrência), sem limite.
    if data_vencimento is not None:
        cursor.execute(
            "SELECT data_prevista FROM contas WHERE serie_id = ? AND posicao < ? "
            "ORDER BY posicao DESC LIMIT 1",
            (serie_id, posicao_referencia),
        )
        anterior = cursor.fetchone()
        if anterior is not None and _competencia(data_vencimento) <= _competencia(anterior[0]):
            raise VencimentoAntesDaParcelaAnteriorError()

    # Etapa 2b: "futuras" = posição lógica maior que a da selecionada (não
    # o vencimento real), em ordem de posição.
    cursor.execute(
        """
        SELECT id, data_prevista, editado_individualmente, data_vencimento FROM contas
        WHERE serie_id = ? AND posicao > ?
        ORDER BY posicao
        """,
        (serie_id, posicao_referencia),
    )
    ocorrencias_futuras = cursor.fetchall()
    # H2: as seguintes com pagamentos (ativos ou estornados) não mudam de mês nem de ano.
    com_pagamentos = set(_contas_com_pagamentos(cursor, "serie_id = ? AND posicao > ?",
                                                (serie_id, posicao_referencia)))

    novas_datas_por_id = None
    dia_ancora_novo = mes_ancora_novo = None
    horizonte_novo = None
    if data_vencimento is not None:
        data_nova = date.fromisoformat(data_vencimento)
        dia_ancora_novo, mes_ancora_novo = data_nova.day, data_nova.month
        # D2: as futuras são resequenciadas, exceto as EDITADAS preservadas
        # fora da grade atual (outro mês numa série anual, ou além do
        # término -- D4), que mantêm data e vaga; a nova sequência pula as
        # competências que elas ocupam. Uma não editada é sempre mecânica
        # e sempre resequenciada, mesmo vinda de um bloco antigo da grade
        # (ex.: meses de antes de uma mudança mensal -> anual) -- C3.
        # Sino 6.10: H2, I1, I2 e I4 no plano (_plano_do_vencimento).
        plano = _plano_do_vencimento(conta_id, data_vencimento, frequencia, mes_ancora_atual, data_termino,
                                     ocorrencias_futuras, com_pagamentos)
        # I4: colisão com uma seguinte com pagamentos -- recusa integral, nada gravado.
        if plano["recusa"] is not None:
            raise CompetenciaComPagamentosError(plano["recusa"])
        if data_termino is not None and _competencia(plano["horizonte"]) > data_termino:
            return False
        horizonte_novo = plano["horizonte_gerado"]

        novas_datas_por_id = plano["datas"]

    if valor is not None and pp_diferenca is not None:  # só a conta quitada que a tela mostrava
        _conferir_quitada(cursor, conta_id, pp_diferenca["esperado"])

    campos, valores = [], []
    if nome is not None:
        campos.append("nome = ?"); valores.append(nome)
    if remover_categoria:
        campos.append("categoria_id = NULL")
    elif categoria_id is not None:
        campos.append("categoria_id = ?"); valores.append(categoria_id)
    if remover_descricao:
        campos.append("descricao = NULL")
    elif descricao is not None:
        campos.append("descricao = ?"); valores.append(descricao)
    if campos:
        sql = f"UPDATE contas SET {', '.join(campos)} WHERE serie_id = ? AND posicao >= ?"
        cursor.execute(sql, (*valores, serie_id, posicao_referencia))
    if valor is not None and variavel:
        # Sino 6.12 (Etapa 9, R5): só a selecionada (que deixa de ser pendente, se era);
        # pendências e valores futuros já informados não mudam.
        _informar_valor_no_cursor(cursor, conta_id, valor)
        if pp_diferenca is not None and pp_diferenca["registrar"]:
            _registrar_diferenca(cursor, conta_id)
        _sincronizar_quitacao(cursor, "id = ?", (conta_id,))
    elif valor is not None:
        # Pagamentos parciais (opção D): o valor novo vai para a selecionada e
        # para as ocorrências seguintes SEM histórico de pagamentos; as que têm
        # qualquer pagamento (parcial, quitação ou só estornado) mantêm o valor,
        # os pagamentos, o saldo e o status. Nada é reaberto nem pago.
        cursor.execute(
            f"UPDATE contas SET valor = ? WHERE serie_id = ? AND posicao >= ? "
            f"AND (id = ? OR id NOT IN ({_sql_contas_com_pagamentos(cursor)}))",
            (valor, serie_id, posicao_referencia, conta_id),
        )
        if pp_diferenca is not None and pp_diferenca["registrar"]:
            _registrar_diferenca(cursor, conta_id)  # só a selecionada, nunca as outras
        _sincronizar_quitacao(cursor, "id = ?", (conta_id,))

    if novas_datas_por_id is not None:
        for oc_id, (novo_vencimento, nova_vaga) in novas_datas_por_id.items():
            cursor.execute(
                "UPDATE contas SET data_vencimento = ?, data_prevista = ? WHERE id = ?",
                (novo_vencimento, nova_vaga, oc_id),
            )
        _renumerar_segmento(cursor, serie_id, posicao_referencia)

    campos_serie, valores_serie = [], []
    if nome is not None:
        campos_serie.append("nome = ?"); valores_serie.append(nome)
    if valor is not None:
        campos_serie.append("valor = ?"); valores_serie.append(valor)
    if remover_categoria:
        campos_serie.append("categoria_id = NULL")
    elif categoria_id is not None:
        campos_serie.append("categoria_id = ?"); valores_serie.append(categoria_id)
    if remover_descricao:
        campos_serie.append("descricao = NULL")
    elif descricao is not None:
        campos_serie.append("descricao = ?"); valores_serie.append(descricao)
    if data_vencimento is not None:
        campos_serie.append("dia_ancora = ?"); valores_serie.append(dia_ancora_novo)
        campos_serie.append("mes_ancora = ?")
        valores_serie.append(mes_ancora_novo if frequencia == "anual" else None)
        campos_serie.append("data_inicio = ?"); valores_serie.append(data_vencimento)
        campos_serie.append("posicao_ancora = ?"); valores_serie.append(posicao_referencia)
        campos_serie.append("horizonte_gerado_ate = ?"); valores_serie.append(horizonte_novo)
    if campos_serie:
        sql = f"UPDATE series_recorrencia SET {', '.join(campos_serie)} WHERE id = ?"
        cursor.execute(sql, (*valores_serie, serie_id))

    return True


# ------------------------------------------------------------------
#  Sino 6.12 (Etapa 10): restrições estruturais (R6, X1, X2).
#
#  R6: a frequência de uma recorrência não muda (Mensal <-> Anual), para fixas e
#  variáveis -- `alterar_frequencia_serie` recusa sempre, antes de qualquer
#  leitura ou gravação. O caminho aceito é o da X2, em duas ações explícitas:
#  "Encerrar recorrência" e, depois, "Transformar" uma ocorrência que ficou
#  avulsa. O corpo da 6.11 continua em `_alterar_frequencia_serie_611`, SEM
#  nenhum caminho do app: os testes o usam só para montar séries que mudaram de
#  frequência na 6.11 (dados legados que podem existir em bancos migrados).
#  X1: "Transformar" só em conta Única ou em ocorrência de série encerrada.
# ------------------------------------------------------------------
MENSAGEM_FREQUENCIA_NAO_MUDA = ("A frequência de uma recorrência não pode ser alterada. Para usar outra "
                                "frequência, encerre esta recorrência e depois transforme uma ocorrência que "
                                "ficou avulsa.")
MENSAGEM_TRANSFORMAR_SO_UNICA = ("Só uma conta Única ou uma ocorrência de recorrência encerrada pode ser "
                                 "transformada.")


class EstruturaRecusadaError(ValueError):
    """Sino 6.12 (Etapa 10): mudança estrutural não permitida (nada é gravado)."""


def alterar_frequencia_serie(conta_id, nova_frequencia, data_termino=None):
    """R6 (Sino 6.12, Etapa 10): retirada. Sempre recusada (`EstruturaRecusadaError`),
    sem ler nem gravar nada -- fixas, variáveis e parceladas mantêm a frequência."""
    raise EstruturaRecusadaError(MENSAGEM_FREQUENCIA_NAO_MUDA)


def _alterar_frequencia_serie_611(conta_id, nova_frequencia, data_termino=None):
    """
    Sino 6.12 (Etapa 10): corpo da 6.11, sem caminho no app (só para montar dados
    legados nos testes). Texto original abaixo.

    RF27 (5.5): altera a frequência de uma série a partir da ocorrência
    selecionada, que passa a ser a nova âncora.

    Etapa 2b: anteriores/futuras pela posição lógica (`contas.posicao`),
    nunca pelo vencimento real.

    - Ocorrências anteriores à selecionada: nunca tocadas.
    - A ocorrência selecionada em si: não é alterada (nem a vaga) -- só a
      configuração da série muda a partir dela.
    - D1, variante "d": o dia (e o mês, se anual) da nova grade vêm do
      vencimento real da selecionada, mas as novas vagas começam na
      competência seguinte à VAGA dela (`_grade_a_partir_da_vaga`) -- uma
      selecionada movida para antes do histórico não gera vagas por cima
      das anteriores.
    - Ocorrências futuras que ainda seguem
      o padrão mecânico da série (`editado_individualmente = 0`) são
      substituídas: removidas e regeradas sob a nova frequência e o novo
      término, a partir da nova âncora (sem arrasto —
      `_somar_mes`/`_somar_ano`).
    - Ocorrências futuras já editadas individualmente
      (`editado_individualmente = 1`): preservadas, nunca substituídas —
      exceção fechada em 5.1/5.5, independente do novo término escolhido
      (D4: além do término continuam existindo e contando). Cada uma
      ocupa a própria vaga: a nova grade não cria outra ocorrência na
      mesma competência prevista.
    - `status` e `data_pagamento` nunca são tocados, para nenhuma
      ocorrência (5.9).
    - As ocorrências regeneradas copiam o modelo da série (nome, valor,
      categoria e descrição); o modelo não é alterado por esta função.
    - `series_recorrencia.frequencia/dia_ancora/mes_ancora/data_inicio/
      data_termino/posicao_ancora` são atualizados para refletir a nova
      configuração; `horizonte_gerado_ate` é a última vaga da nova grade
      -- nunca uma preservada distante, que faria a geração sob demanda
      saltar períodos (E3).

    Fase D5 (decisão de produto): `data_termino` ("AAAA-MM" ou `None`) é
    uma escolha nova e explícita do usuário a cada alteração de
    frequência -- o término anterior da série NUNCA é preservado
    automaticamente. `None` = a série passa a ser sem término (aberta,
    sujeita à geração sob demanda — 5.20). Reaproveita
    `_gerar_datas_ocorrencias` (a mesma função usada por
    `criar_serie_recorrente`/`transformar_em_recorrente`) para não
    duplicar a regra de horizonte: geração integral até o término quando
    informado, ou 12 meses a partir da nova âncora quando aberta (5.3).
    Isso substitui o comportamento anterior (Fase 3.8), que reaproveitava
    cegamente o `horizonte_gerado_ate` antigo como teto -- o que podia
    deixar uma série com término travada permanentemente quando a nova
    frequência não coubesse mais nenhuma vez antes do término antigo
    (bug identificado na auditoria pós-Fase-3, item D3).

    Operação transacional: qualquer falha reverte tudo (ROLLBACK). Retorna
    um dicionário com os ids afetados. Levanta ValueError se `conta_id`
    não existir, não pertencer a nenhuma série, a série estiver inativa
    (encerrada via RF29 -- `encerrar_recorrencia`), ou `nova_frequencia` for
    inválida.

    Fase de correção D2 (série inativa): RF29 (5.8) encerra o ajuste
    mecânico de uma série -- "a série deixa de gerar novas ocorrências".
    Sem esta checagem, uma série já removida (`ativa = 0`) ainda podia ter
    sua âncora/frequência reescritas e suas ocorrências futuras não
    editadas individualmente substituídas, contradizendo RF29. A rejeição
    acontece antes de qualquer UPDATE/DELETE/INSERT -- nada é tocado numa
    tentativa contra série inativa.
    """
    _recusar_se_parcelada(conta_id)  # Sino 6.12: parcelada não muda de tipo
    _recusar_se_variavel(conta_id)   # Sino 6.12 (Etapa 8): R6 para as variáveis
    if nova_frequencia not in ("mensal", "anual"):
        raise ValueError(f"frequencia inválida: {nova_frequencia!r} (use 'mensal' ou 'anual')")

    conexao = sqlite3.connect(NOME_DO_BANCO)
    conexao.isolation_level = None  # controle explícito de transação (BEGIN/COMMIT/ROLLBACK)
    conexao.execute("PRAGMA foreign_keys = ON;")
    cursor = conexao.cursor()
    try:
        cursor.execute(
            "SELECT serie_id, data_vencimento, posicao, data_prevista FROM contas WHERE id = ?", (conta_id,)
        )
        linha = cursor.fetchone()
        if linha is None:
            raise ValueError(f"conta com id={conta_id} não existe")
        serie_id, referencia, posicao_referencia, vaga_referencia = linha
        if serie_id is None:
            raise ValueError("RF27 não se aplica a conta avulsa (sem série)")

        cursor.execute(
            """
            SELECT usuario_id, nome, valor, categoria_id, ativa, descricao
            FROM series_recorrencia WHERE id = ?
            """,
            (serie_id,),
        )
        usuario_id, nome_serie, valor_serie, categoria_id_serie, ativa, descricao_serie = cursor.fetchone()
        if ativa == 0:
            raise ValueError(
                f"série id={serie_id} não está ativa -- recorrência já removida (RF29), "
                "não é possível alterar sua frequência"
            )

        data_referencia = date.fromisoformat(referencia)
        dia_ancora_novo = data_referencia.day
        mes_ancora_novo = data_referencia.month if nova_frequencia == "anual" else None
        data_inicio_nova, novas_datas = _grade_a_partir_da_vaga(
            nova_frequencia, dia_ancora_novo, mes_ancora_novo, vaga_referencia, data_termino,
        )

        # Etapa 2b: futuras pela posição lógica, não pelo vencimento real.
        cursor.execute(
            "SELECT id, editado_individualmente FROM contas WHERE serie_id = ? AND posicao > ?",
            (serie_id, posicao_referencia),
        )
        futuras = cursor.fetchall()
        # Pagamentos parciais: ocorrências com pagamentos registrados (ativos
        # ou estornados) são preservadas como as editadas -- ficam como estão,
        # ocupam a própria competência e a nova grade não cria outra cobrança
        # nela (_competencias_ocupadas). Nada é apagado nem fundido.
        com_pagamentos = set(_contas_com_pagamentos(cursor, "serie_id = ? AND posicao > ?",
                                                    (serie_id, posicao_referencia)))
        substituiveis = [oc_id for oc_id, editado in futuras if editado == 0 and oc_id not in com_pagamentos]
        preservadas = [oc_id for oc_id, editado in futuras if editado == 1 or oc_id in com_pagamentos]

        try:
            cursor.execute("BEGIN;")

            if substituiveis:
                placeholders = ",".join("?" * len(substituiveis))
                _apagar_complementos_de_contas(cursor, f"id IN ({placeholders})", substituiveis)
                cursor.execute(f"DELETE FROM contas WHERE id IN ({placeholders})", substituiveis)

            # Uma editada preservada ocupa a própria vaga: a nova grade não
            # cria outra ocorrência na mesma competência prevista (E1/E2).
            ocupadas = _competencias_ocupadas(cursor, serie_id, posicao_referencia)
            ids_novos = [
                _inserir_ocorrencia(cursor, usuario_id, categoria_id_serie, serie_id, nome_serie,
                                    valor_serie, nova_data, descricao_serie)
                for nova_data in novas_datas
                if _competencia(nova_data) not in ocupadas
            ]
            _renumerar_segmento(cursor, serie_id, posicao_referencia)

            cursor.execute(
                """
                UPDATE series_recorrencia
                SET frequencia = ?, dia_ancora = ?, mes_ancora = ?, data_inicio = ?, data_termino = ?,
                    horizonte_gerado_ate = ?, posicao_ancora = ?
                WHERE id = ?
                """,
                (nova_frequencia, dia_ancora_novo, mes_ancora_novo, data_inicio_nova, data_termino,
                 novas_datas[-1] if novas_datas else data_inicio_nova, posicao_referencia, serie_id),
            )

            cursor.execute("COMMIT;")
        except Exception:
            cursor.execute("ROLLBACK;")
            raise
    finally:
        conexao.close()

    return {
        "serie_id": serie_id,
        "ocorrencias_substituidas": substituiveis,
        "ocorrencias_preservadas": preservadas,
        "ocorrencias_novas": ids_novos,
    }


def _categoria_do_usuario(cursor, usuario_id, categoria_id):
    """(nome, é padrão) da categoria, se pertencer ao usuário; senão None."""
    chave = "chave IS NOT NULL" if _coluna_existe(cursor, "categorias", "chave") else "0"
    linha = cursor.execute(f"SELECT nome, {chave} FROM categorias WHERE id = ? AND usuario_id = ?",
                           (categoria_id, usuario_id)).fetchone()
    return None if linha is None else (linha[0], bool(linha[1]))


def editar_categoria(usuario_id, categoria_id, nome=None, icone=None, cor=None):
    """
    Atualiza nome/ícone/cor de uma categoria (RF18/5.13). Isolamento
    entre usuários: só altera se `categoria_id` pertencer a `usuario_id`
    -- retorna False caso contrário (a categoria de um usuário não pode
    ser alterada por outro).

    Se `cor` for informada, deve estar livre entre as OUTRAS categorias
    do mesmo usuário -- caso contrário a chamada é rejeitada (nada é
    alterado) e a função levanta ValueError. Trocar a cor libera a
    anterior automaticamente (5.13): assim que a linha é atualizada, a
    cor antiga deixa de estar em uso por qualquer categoria, sem
    nenhuma ação extra necessária.

    `nome`, quando informado, tem no máximo 30 caracteres (5.23) --
    acima disso levanta `LimiteDeCaracteresError` sem alterar nada. Um
    nome antigo não informado (`None`) nunca é revalidado.

    Operação transacional. Retorna True quando a alteração é aplicada
    (inclusive quando nenhum campo foi informado).

    E2 (D03): uma categoria padrão das supercontas não é alterada
    (`CategoriaProtegidaError`, mesmo sem campos), e nenhuma categoria pode
    passar a ter o nome de uma delas (`NomeReservadoError`; manter o próprio
    nome é permitido).
    """
    if nome is not None:
        validar_limite("nome_categoria", nome, LIMITE_NOME_CATEGORIA)
    _recusar_cor_reservada(cor)

    conexao = sqlite3.connect(NOME_DO_BANCO)
    conexao.isolation_level = None  # controle explícito de transação (BEGIN/COMMIT/ROLLBACK)
    conexao.execute("PRAGMA foreign_keys = ON;")
    cursor = conexao.cursor()
    try:
        linha = _categoria_do_usuario(cursor, usuario_id, categoria_id)
        if linha is None:
            return False
        nome_atual, protegida = linha
        if protegida:
            raise CategoriaProtegidaError(nome_atual)
        if nome is not None:
            _recusar_nome_reservado(nome, nome_atual)

        if cor is not None:
            cursor.execute(
                "SELECT COUNT(*) FROM categorias WHERE usuario_id = ? AND cor = ? AND id != ?",
                (usuario_id, cor, categoria_id),
            )
            if cursor.fetchone()[0] > 0:
                raise ValueError(f"cor {cor!r} já está em uso por outra categoria deste usuário")

        campos, valores = [], []
        if nome is not None:
            campos.append("nome = ?"); valores.append(nome)
        if icone is not None:
            campos.append("icone = ?"); valores.append(icone)
        if cor is not None:
            campos.append("cor = ?"); valores.append(cor)

        if campos:
            try:
                cursor.execute("BEGIN;")
                sql = f"UPDATE categorias SET {', '.join(campos)} WHERE id = ?"
                cursor.execute(sql, (*valores, categoria_id))
                cursor.execute("COMMIT;")
            except Exception:
                cursor.execute("ROLLBACK;")
                raise
    finally:
        conexao.close()

    return True


def excluir_categoria(usuario_id, categoria_id):
    """
    Exclui uma categoria do usuário informado (RF14/5.11). Contas
    associadas NÃO são excluídas: passam a ficar sem categoria
    (`categoria_id = NULL`). Séries recorrentes associadas também ficam
    sem categoria, para que ocorrências futuras geradas por elas
    (`gerar_ocorrencias_sob_demanda`) não voltem a herdar a categoria
    excluída. A cor da categoria excluída volta a ficar disponível
    automaticamente (5.13) -- basta a linha deixar de existir.

    Isolamento entre usuários: só exclui se `categoria_id` pertencer a
    `usuario_id` -- retorna False caso contrário. Operação transacional.
    Retorna True quando a exclusão é aplicada.

    E2 (D03): uma categoria padrão das supercontas não é excluída
    (`CategoriaProtegidaError`). A exclusão da conta do usuário não passa
    por aqui e apaga todas as categorias dele, inclusive as padrão.
    """
    conexao = sqlite3.connect(NOME_DO_BANCO)
    conexao.isolation_level = None  # controle explícito de transação (BEGIN/COMMIT/ROLLBACK)
    conexao.execute("PRAGMA foreign_keys = ON;")
    cursor = conexao.cursor()
    try:
        linha = _categoria_do_usuario(cursor, usuario_id, categoria_id)
        if linha is None:
            return False
        if linha[1]:
            raise CategoriaProtegidaError(linha[0])

        try:
            cursor.execute("BEGIN;")
            cursor.execute("UPDATE contas SET categoria_id = NULL WHERE categoria_id = ?", (categoria_id,))
            cursor.execute("UPDATE series_recorrencia SET categoria_id = NULL WHERE categoria_id = ?", (categoria_id,))
            if _tabela_existe(cursor, TABELA_F1_SUPERCONTAS):  # F1 (v12): superconta fica sem categoria
                cursor.execute("UPDATE f1_supercontas SET categoria_id = NULL WHERE categoria_id = ?", (categoria_id,))
            cursor.execute("DELETE FROM categorias WHERE id = ?", (categoria_id,))
            cursor.execute("COMMIT;")
        except Exception:
            cursor.execute("ROLLBACK;")
            raise
    finally:
        conexao.close()

    return True


def excluir_conta(conta_id):
    """
    RF08 "Somente este mês" (5.7): exclui APENAS esta ocorrência. Nenhuma
    outra ocorrência da mesma série é tocada, passada ou futura. Funciona
    mesmo quando a ocorrência é a primeira da série — a limitação do
    modelo antigo (serie_id autorreferenciado, seção 9.1) não existe mais:
    `contas.serie_id` aponta para `series_recorrencia`, nunca para outra
    linha de `contas`, então não há mais FK para quebrar.

    Se a ocorrência excluída pertencia a uma série:
      - se ainda restar ao menos uma ocorrência da série,
        `horizonte_gerado_ate` NÃO muda (Etapa 2b): ele é a última vaga que
        a grade já gerou, não a maior vaga restante. Assim a vaga excluída
        fica vazia de vez (excluir a última gerada não a faz ser recriada
        ao navegar -- C2), as seguintes continuam sendo geradas, e uma
        editada preservada muito além da grade não faz o horizonte saltar
        competências (C1);
      - se não restar nenhuma ocorrência, o próprio registro em
        `series_recorrencia` é removido junto — sem ocorrências, não há
        mais nada para a série rastrear.

    Retorna False se a conta não existir; True quando a exclusão é
    aplicada. Operação transacional.
    """
    conexao = sqlite3.connect(NOME_DO_BANCO)
    conexao.isolation_level = None  # controle explícito de transação (BEGIN/COMMIT/ROLLBACK)
    conexao.execute("PRAGMA foreign_keys = ON;")
    cursor = conexao.cursor()
    try:
        cursor.execute("SELECT serie_id FROM contas WHERE id = ?", (conta_id,))
        linha = cursor.fetchone()
        if linha is None:
            return False
        serie_id = linha[0]

        if _serie_parcelada_no_cursor(cursor, serie_id) and _parcela_protegida(cursor, conta_id):
            raise ParcelamentoRecusadoError(MENSAGEM_PARCELA_PROTEGIDA_EXCLUSAO)  # Sino 6.12: C4/E4

        try:
            cursor.execute("BEGIN;")
            _apagar_pagamentos(cursor, "id = ?", (conta_id,))  # Pagamentos parciais: junto com a conta
            _apagar_complementos_de_contas(cursor, "id = ?", (conta_id,))  # Sino 6.12 (v11)
            cursor.execute("DELETE FROM contas WHERE id = ?", (conta_id,))

            if serie_id is not None:
                cursor.execute("SELECT 1 FROM contas WHERE serie_id = ? LIMIT 1", (serie_id,))
                if cursor.fetchone() is None:
                    _apagar_complementos_de_series(cursor, "id = ?", (serie_id,))  # Sino 6.12 (v11)
                    cursor.execute("DELETE FROM series_recorrencia WHERE id = ?", (serie_id,))

            cursor.execute("COMMIT;")
        except Exception:
            cursor.execute("ROLLBACK;")
            raise
    finally:
        conexao.close()

    return True


def excluir_conta_serie(conta_id):
    """
    RF08 "Este mês em diante" (5.7): exclui a ocorrência selecionada e
    todas as futuras da mesma série (posição lógica >= a da selecionada,
    Etapa 2b -- não o vencimento real).
    Ocorrências anteriores permanecem no histórico. Sem exceção para
    ocorrências já pagas ou editadas individualmente dentro do trecho
    excluído — a ERS (5.7) não prevê nenhuma proteção nesse sentido para
    exclusão (diferente da edição, RF20/RF27, onde `editado_individualmente`
    protege contra RF27): "Este mês em diante" aqui é definido sem
    ressalvas, exclui tudo dali pra frente.

    Funciona mesmo quando a ocorrência selecionada é a primeira da série
    (CT15): nesse caso todas as ocorrências desaparecem e o próprio
    registro em `series_recorrencia` é removido junto — "a série inteira
    é removida", sem erro de integridade referencial. Quando restam
    ocorrências anteriores à referência, a série persiste e
    `horizonte_gerado_ate` é recalculado para a última ocorrência que de
    fato permanece.

    Fase 3.10 (fecho de arquitetura): se a série sobrevive à exclusão e
    era sem término (`data_termino IS NULL`), `data_termino` passa a ser
    definido como o mês/ano da última ocorrência que restou. Sem isso,
    `horizonte_gerado_ate` sozinho não distingue "nunca gerado" de
    "gerado e depois excluído por decisão explícita do usuário" — uma
    chamada futura de `gerar_ocorrencias_sob_demanda` (5.20) recriaria,
    a partir do novo horizonte mais baixo, exatamente as ocorrências que
    "Este mês em diante" acabou de remover. Fechar a série no ponto onde
    ela de fato termina agora reaproveita um mecanismo já existente e já
    coberto por teste (`gerar_ocorrencias_sob_demanda` já recusa gerar
    quando `data_termino is not None`) — não introduz nenhum campo ou
    conceito novo. Não é o mesmo que RF29 revisado (`encerrar_recorrencia`,
    seção 5.8): esta função (RF08) exclui a partir da própria ocorrência
    selecionada (`>=`), sem nenhuma proteção para ocorrências pagas ou
    editadas individualmente; `encerrar_recorrencia` preserva a ocorrência
    selecionada e tudo que já aconteceu, removendo só o que ainda não se
    realizou, com proteção explícita para ocorrências pagas/editadas.
    Séries que já tinham `data_termino` não são alteradas.

    Conta avulsa (`serie_id` NULL): exclui diretamente, sem efeito em
    nenhuma série.

    Retorna False se a conta não existir; True quando a exclusão é
    aplicada. Operação transacional.
    """
    conexao = sqlite3.connect(NOME_DO_BANCO)
    conexao.isolation_level = None  # controle explícito de transação (BEGIN/COMMIT/ROLLBACK)
    conexao.execute("PRAGMA foreign_keys = ON;")
    cursor = conexao.cursor()
    try:
        cursor.execute("SELECT serie_id, posicao FROM contas WHERE id = ?", (conta_id,))
        linha = cursor.fetchone()
        if linha is None:
            return False
        serie_id, posicao_referencia = linha
        if _serie_parcelada_no_cursor(cursor, serie_id) and any(  # Sino 6.12: P1
                p["protegida"] for p in _parcelas(cursor, serie_id) if p["posicao"] >= posicao_referencia):
            raise ParcelamentoRecusadoError(MENSAGEM_EM_DIANTE_COM_PROTEGIDAS)
        try:
            cursor.execute("BEGIN;")

            if serie_id is None:
                _apagar_pagamentos(cursor, "id = ?", (conta_id,))  # Pagamentos parciais: junto com a conta
                _apagar_complementos_de_contas(cursor, "id = ?", (conta_id,))  # Sino 6.12 (v11)
                cursor.execute("DELETE FROM contas WHERE id = ?", (conta_id,))
            else:
                cursor.execute(
                    "SELECT data_termino FROM series_recorrencia WHERE id = ?", (serie_id,)
                )
                (termino_atual,) = cursor.fetchone()

                # Etapa 2b: "daqui em diante" pela posição lógica -- uma
                # ocorrência anterior com o vencimento movido para depois
                # da selecionada é preservada.
                _apagar_pagamentos(cursor, "serie_id = ? AND posicao >= ?",
                                   (serie_id, posicao_referencia))
                _apagar_complementos_de_contas(cursor, "serie_id = ? AND posicao >= ?",
                                               (serie_id, posicao_referencia))  # Sino 6.12 (v11)
                cursor.execute(
                    "DELETE FROM contas WHERE serie_id = ? AND posicao >= ?",
                    (serie_id, posicao_referencia),
                )
                cursor.execute(
                    "SELECT MAX(data_prevista) FROM contas WHERE serie_id = ?", (serie_id,)
                )
                novo_horizonte = cursor.fetchone()[0]
                if novo_horizonte is None:
                    _apagar_complementos_de_series(cursor, "id = ?", (serie_id,))  # Sino 6.12 (v11)
                    cursor.execute("DELETE FROM series_recorrencia WHERE id = ?", (serie_id,))
                else:
                    # Série era sem término: fecha-a no mês/ano da última ocorrência
                    # que restou, para que gerar_ocorrencias_sob_demanda nunca mais
                    # recrie o que "Este mês em diante" acabou de excluir (ver
                    # docstring). Série que já tinha término fica como estava.
                    novo_termino = termino_atual if termino_atual is not None else novo_horizonte[:7]
                    cursor.execute(
                        """
                        UPDATE series_recorrencia
                        SET horizonte_gerado_ate = ?, data_termino = ?
                        WHERE id = ?
                        """,
                        (novo_horizonte, novo_termino, serie_id),
                    )

            cursor.execute("COMMIT;")
        except Exception:
            cursor.execute("ROLLBACK;")
            raise
    finally:
        conexao.close()

    return True


def encerrar_recorrencia(conta_id):
    """
    RF29 revisado (5.8, decisão D7): encerra a recorrência de uma série a
    partir da ocorrência selecionada (`conta_id`) -- a série para de gerar
    novas ocorrências (`ativa = 0`) e as ocorrências que ainda não se
    realizaram são removidas, mas **tudo que já aconteceu é preservado**.

    Substitui o antigo "Remover recorrência" (que nunca excluía nenhuma
    ocorrência). A regra fundamental é nunca apagar histórico: o corte
    usado para decidir o que remover é sempre o **maior** entre a data da
    ocorrência selecionada e a data atual --
    `corte = max(data_vencimento da ocorrência selecionada, hoje)` (5.8),
    aplicado só às ocorrências POSTERIORES à selecionada na posição lógica
    (Etapa 2b) -- uma anterior com o vencimento movido nunca é removida:

    - se a ocorrência selecionada é passada (ex.: hoje é setembro/2026 e o
      usuário está editando março/2026), o corte vira "hoje" -- tudo até
      setembro/2026, inclusive o que aconteceu entre março e setembro,
      permanece; só outubro/2026 em diante é removido;
    - se a ocorrência selecionada é futura (ainda não chegou), o corte é a
      própria ocorrência -- ela e tudo antes dela permanecem, só o que vem
      estritamente depois é removido.
    Em ambos os casos, a ocorrência selecionada nunca é removida.

    Proteção adicional (defensiva, sem pedir nada extra ao usuário):
    ocorrências que estariam no intervalo removido, mas que já carregam
    informação histórica relevante -- `status = 'pago'`, `data_pagamento`
    preenchida, ou `editado_individualmente = 1` -- são preservadas em vez
    de apagadas silenciosamente.

    `series_recorrencia.ativa = 0` já é respeitado por
    `gerar_ocorrencias_sob_demanda`, que se recusa a gerar qualquer
    ocorrência nova para uma série inativa -- nenhuma mudança adicional
    foi necessária ali. Pelo mesmo motivo, `alterar_frequencia_serie` e
    `editar_conta_serie` ("este mês em diante") já rejeitam série
    inativa -- uma série encerrada não pode mais ser mecanicamente
    ajustada.

    `horizonte_gerado_ate` é recalculado como o maior `data_vencimento`
    realmente restante na série (nunca `NULL`, pois a ocorrência
    selecionada e tudo até o corte sempre permanecem).

    Operação transacional. Levanta ValueError se `conta_id` não existir,
    não pertencer a nenhuma série (conta avulsa), ou a série já estiver
    encerrada.
    """
    _recusar_se_parcelada(conta_id)  # Sino 6.12: parcelada não muda de tipo (não vira avulsas)
    conexao = sqlite3.connect(NOME_DO_BANCO)
    conexao.isolation_level = None  # controle explícito de transação (BEGIN/COMMIT/ROLLBACK)
    conexao.execute("PRAGMA foreign_keys = ON;")
    cursor = conexao.cursor()
    try:
        cursor.execute("SELECT serie_id, data_vencimento, posicao FROM contas WHERE id = ?", (conta_id,))
        linha = cursor.fetchone()
        if linha is None:
            raise ValueError(f"conta com id={conta_id} não existe")
        serie_id, referencia, posicao_referencia = linha
        if serie_id is None:
            raise ValueError("RF29 não se aplica a conta avulsa (sem série)")

        cursor.execute("SELECT ativa FROM series_recorrencia WHERE id = ?", (serie_id,))
        linha_serie = cursor.fetchone()
        if linha_serie is None:
            raise ValueError(f"series_recorrencia com id={serie_id} não existe")
        if linha_serie[0] == 0:
            raise ValueError(f"série id={serie_id} já está encerrada")

        corte = max(referencia, date.today().isoformat())

        try:
            cursor.execute("BEGIN;")

            removiveis = (
                f"""
                serie_id = ?
                  AND posicao > ?
                  AND data_vencimento > ?
                  AND status != 'pago'
                  AND data_pagamento IS NULL
                  AND editado_individualmente = 0
                  AND id NOT IN ({_sql_contas_com_pagamentos(cursor)})
                """
            )
            # Sino 6.12 (v11): marcas de valor pendente das removidas, antes delas.
            _apagar_complementos_de_contas(cursor, removiveis, (serie_id, posicao_referencia, corte))
            cursor.execute(f"DELETE FROM contas WHERE {removiveis}", (serie_id, posicao_referencia, corte))
            ocorrencias_removidas = cursor.rowcount

            cursor.execute("SELECT MAX(data_prevista) FROM contas WHERE serie_id = ?", (serie_id,))
            novo_horizonte = cursor.fetchone()[0]

            cursor.execute(
                "UPDATE series_recorrencia SET ativa = 0, horizonte_gerado_ate = ? WHERE id = ?",
                (novo_horizonte, serie_id),
            )

            cursor.execute("COMMIT;")
        except Exception:
            cursor.execute("ROLLBACK;")
            raise
    finally:
        conexao.close()

    return {"serie_id": serie_id, "ocorrencias_removidas": ocorrencias_removidas}



# ------------------------------------------------------------------
#  Sino 6.13 (protótipo, melhoria B): "Alterar término da recorrência".
#
#  Decisões da autora (11/11/2026), B1-B7:
#  - B1: o novo término nunca é anterior ao mês mais recente entre o da
#    ocorrência em edição e o mês atual -- nada que já venceu é excluído;
#  - B2/B3: depois do novo término, só são excluídas as ocorrências SEM
#    histórico protegido, com a mesma proteção de `encerrar_recorrencia`
#    (pagamentos ativos ou estornados, pagas antes da 6.10 -- status 'pago'
#    ou data de pagamento --, editadas individualmente); as protegidas
#    continuam registradas além do término e contando (D4);
#  - B4: prorrogar ou remover o término volta a gerar a grade da série
#    (inclusive meses antes excluídos), pelas mesmas funções da geração;
#  - B5: uma só transação, com ROLLBACK integral em qualquer falha;
#  - B6: só séries ativas, mensais ou anuais, fixas ou variáveis (parcelada não);
#  - B7: o mês do término é o limite inclusivo, como na criação.
#  Sem coluna nova nem migração: `data_termino` já existe.
# ------------------------------------------------------------------
MENSAGEM_TERMINO_SO_RECORRENCIA_ATIVA = "Só uma recorrência mensal ou anual ativa pode ter o término alterado."
MENSAGEM_TERMINO_INVALIDO = "Escolha um mês e um ano válidos para o término."
_MESES_DO_TERMINO = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
                     "setembro", "outubro", "novembro", "dezembro")
_FORMATO_TERMINO = re.compile(r"^[0-9]{4}-(0[1-9]|1[0-2])$")


class TerminoRecusadoError(ValueError):
    """6.13 (B): alteração de término recusada antes de qualquer gravação."""


def mensagem_termino_minimo(minimo):
    ano, mes = map(int, minimo.split("-"))
    return f"O término não pode ser anterior a {_MESES_DO_TERMINO[mes - 1]} de {ano}."


def _somar_meses_a_competencia(competencia, meses):
    ano, mes = map(int, competencia.split("-"))
    total = ano * 12 + (mes - 1) + meses
    return f"{total // 12:04d}-{total % 12 + 1:02d}"


def _plano_do_termino(cursor, conta_id, novo_termino, referencia=None):
    """Só leitura: o que `alterar_termino_recorrencia` faria. `referencia` (ISO) é o vencimento
    ainda não salvo da ocorrência em edição, se houver (B1); sem ela, o vencimento gravado."""
    linha = cursor.execute("SELECT serie_id, posicao, data_vencimento FROM contas WHERE id = ?",
                           (conta_id,)).fetchone()
    if linha is None or linha[0] is None or _serie_parcelada_no_cursor(cursor, linha[0]):
        raise TerminoRecusadoError(MENSAGEM_TERMINO_SO_RECORRENCIA_ATIVA)
    serie_id, posicao, vencimento = linha
    ativa, atual, horizonte, frequencia, dia_ancora, mes_ancora = cursor.execute(
        "SELECT ativa, data_termino, horizonte_gerado_ate, frequencia, dia_ancora, mes_ancora "
        "FROM series_recorrencia WHERE id = ?", (serie_id,)).fetchone()
    if ativa != 1 or frequencia not in ("mensal", "anual"):
        raise TerminoRecusadoError(MENSAGEM_TERMINO_SO_RECORRENCIA_ATIVA)
    if novo_termino is not None and not (isinstance(novo_termino, str) and _FORMATO_TERMINO.match(novo_termino)):
        raise TerminoRecusadoError(MENSAGEM_TERMINO_INVALIDO)

    hoje = date.today().isoformat()
    minimo = max(_competencia(referencia or vencimento), _competencia(hoje))           # B1
    if novo_termino is not None and novo_termino < minimo:
        raise TerminoRecusadoError(mensagem_termino_minimo(minimo))

    removidas, preservadas = [], []
    if novo_termino is not None:
        # Depois do novo término: as SEGUINTES à ocorrência em edição (posição lógica, Etapa 2b)
        # com vaga e vencimento além do término e ainda por vencer. Proteção = encerrar_recorrencia.
        cursor.execute(
            f"""
            SELECT id, data_vencimento,
                   (status = 'pago' OR data_pagamento IS NOT NULL OR editado_individualmente != 0
                    OR id IN ({_sql_contas_com_pagamentos(cursor)}))
            FROM contas
            WHERE serie_id = ? AND posicao > ?
              AND substr(data_prevista, 1, 7) > ? AND substr(data_vencimento, 1, 7) > ?
              AND data_vencimento > ?
            ORDER BY posicao
            """,
            (serie_id, posicao, novo_termino, novo_termino, hoje),
        )
        for ocorrencia_id, vencimento_ocorrencia, protegida in cursor.fetchall():
            if protegida:
                preservadas.append(vencimento_ocorrencia)                              # B2/B3
            else:
                removidas.append(ocorrencia_id)

    # Grade: antecipar recua o horizonte para a última vaga que fica dentro do novo término;
    # prorrogar/remover gera, a partir do horizonte, até o novo término (ou 12 meses, B4).
    base = horizonte
    if novo_termino is not None and _competencia(horizonte) > novo_termino:
        marcas = ",".join("?" * len(removidas)) or "NULL"
        (ultima_dentro,) = cursor.execute(
            f"SELECT MAX(data_prevista) FROM contas WHERE serie_id = ? "
            f"AND substr(data_prevista, 1, 7) <= ? AND id NOT IN ({marcas})",
            (serie_id, novo_termino, *removidas)).fetchone()
        base = ultima_dentro or horizonte
    limite = novo_termino if novo_termino is not None else _somar_meses_a_competencia(minimo, 12)
    grade = _proximas_vagas(frequencia, dia_ancora, mes_ancora, base, *map(int, limite.split("-")))
    return {
        "serie_id": serie_id, "minimo": minimo, "atual": atual, "novo": novo_termino,
        "sem_mudanca": novo_termino == atual,
        "removidas": removidas, "preservadas": preservadas,
        "grade": grade, "novas": _vagas_livres(cursor, serie_id, grade, set(removidas)),
        "horizonte": grade[-1] if grade else base,
        # B4: prorrogar ou remover um término existente pode recriar meses antes excluídos.
        "recriacao": atual is not None and (novo_termino is None or novo_termino > atual),
    }


def previa_alteracao_termino(conta_id, novo_termino, referencia=None):
    """6.13 (B), só leitura: término mínimo (B1), quantas ocorrências seriam excluídas, os
    vencimentos das que ficam além do novo término por histórico protegido (B3), quantas seriam
    geradas e se meses antes excluídos podem voltar (B4). Recusa com `TerminoRecusadoError`."""
    conexao = conectar()
    try:
        plano = _plano_do_termino(conexao.cursor(), conta_id, novo_termino, referencia)
    finally:
        conexao.close()
    return {chave: plano[chave] for chave in ("minimo", "atual", "novo", "sem_mudanca", "preservadas",
                                              "recriacao")} | {"removidas": len(plano["removidas"]),
                                                              "novas": len(plano["novas"])}


def alterar_termino_recorrencia(conta_id, novo_termino):
    """6.13 (B): define o término ("AAAA-MM", inclusivo) ou o remove (`None`) numa série ativa,
    mensal ou anual, a partir da ocorrência em edição. Uma transação só (B5): exclui as
    seguintes sem histórico protegido além do novo término, gera a grade que faltar até o
    término (ou 12 meses, sem término) e grava `data_termino`/`horizonte_gerado_ate`.
    Qualquer falha desfaz tudo. Retorna {serie_id, removidas, preservadas, novas}."""
    with transacao() as cursor:
        return _alterar_termino_no_cursor(cursor, conta_id, novo_termino)


def _alterar_termino_no_cursor(cursor, conta_id, novo_termino):
    """6.13 (correção 1): núcleo de `alterar_termino_recorrencia` no cursor recebido (D14)."""
    plano = _plano_do_termino(cursor, conta_id, novo_termino)
    ids_novos = []
    if not plano["sem_mudanca"]:
        if plano["removidas"]:
            marcas = ",".join("?" * len(plano["removidas"]))
            _apagar_complementos_de_contas(cursor, f"id IN ({marcas})", plano["removidas"])
            cursor.execute(f"DELETE FROM contas WHERE id IN ({marcas})", plano["removidas"])
        ids_novos = _inserir_vagas_no_cursor(cursor, plano["serie_id"], plano["grade"])
        cursor.execute("UPDATE series_recorrencia SET data_termino = ?, horizonte_gerado_ate = ? "
                       "WHERE id = ?", (novo_termino, plano["horizonte"], plano["serie_id"]))
    return {"serie_id": plano["serie_id"], "removidas": plano["removidas"],
            "preservadas": plano["preservadas"], "novas": ids_novos}


MENSAGEM_TERMINO_COM_VENCIMENTO_EM_DIANTE = (
    "Não é possível mudar o vencimento em “Este mês em diante” junto com a alteração do término. "
    "Salve uma alteração de cada vez: desfaça o término pendente ou escolha “Somente este mês”.")
ESCOPOS_DA_EDICAO = ("somente_este_mes", "este_mes_em_diante")


class _CamposRecusados(Exception):
    """Interna: a gravação dos campos foi recusada (retorno False) -- desfaz a transação inteira."""


def salvar_edicao_com_termino(conta_id, escopo, novo_termino, **campos):
    """6.13 (correção 1): o Salvar de Editar com um término pendente, ATÔMICO. Os campos do
    formulário (`escopo` "somente_este_mes" = `editar_conta_ocorrencia`, "este_mes_em_diante" =
    `editar_conta_serie`, com as mesmas regras, recusas e pagamentos -- inclusive `pp_diferenca`) e
    o término (`alterar_termino_recorrencia`, B1-B7) são gravados numa ÚNICA transação: qualquer
    falha, recusa ou erro inesperado em qualquer etapa desfaz tudo (ROLLBACK), e nada fica gravado
    pela metade. B5: um novo vencimento em "Este mês em diante" não combina com o término (recusa
    antes de qualquer gravação). Retorna False se os campos forem recusados (nada gravado); senão,
    o resultado do término."""
    if escopo not in ESCOPOS_DA_EDICAO:
        raise ValueError(f"escopo inválido: {escopo!r}")
    if escopo == "este_mes_em_diante" and campos.get("data_vencimento") is not None:
        raise TerminoRecusadoError(MENSAGEM_TERMINO_COM_VENCIMENTO_EM_DIANTE)
    gravar_campos = (_editar_conta_ocorrencia_no_cursor if escopo == "somente_este_mes"
                     else _editar_conta_serie_no_cursor)
    try:
        with transacao() as cursor:
            if not gravar_campos(cursor, conta_id, **campos):
                raise _CamposRecusados()
            return _alterar_termino_no_cursor(cursor, conta_id, novo_termino)
    except _CamposRecusados:
        return False

if __name__ == "__main__":
    criar_tabelas()
    print("Tabelas criadas (ou já existiam): usuarios, categorias, contas.")
