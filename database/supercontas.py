"""
supercontas.py -- F1 (Supercontas e compras descendentes) sobre a Sino 6.13.1, no
ambiente isolado /var/tmp/sino-f1-613-20261112 (Etapa 1, 12/11/2026). Porte do
protótipo F1 de 02 a 06/11/2026 (base 6.11, `fd7c018`), com as regras dele e as
decisões F1-01 a F1-16. O que mudou em relação ao protótipo:
  * tabelas pela migração formal v12 (`db.migrar_schema_v12`, F1-01), sem
    ON DELETE CASCADE: as exclusões oficiais apagam antes os vínculos da F1;
  * UMA transação por operação (`db.transacao` e as funções `_no_cursor` da
    6.12/6.13). Não existe mais cópia do banco para simular: `simular` aplica a
    operação na mesma conexão e desfaz tudo (ROLLBACK) -- nada sai do banco;
  * compra parcelada pelo parcelamento OFICIAL (`parcelamentos`, F1-02), com a
    numeração original "X de Y" (posição e quantidade original, F1-13); sem
    exclusão individual de parcela; edição do valor total (alternativa A) e
    cancelamento das parcelas elegíveis (F1-14, F1-15);
  * compras recorrentes de valor variável (F1-03): a primeira com valor (D3: R$ 0,00
    informado é aceito), as seguintes com "Valor pendente", que conta 0 na fatura
    (F1-04, F1-05);
  * operações manuais nunca deixam compras acima do total informado (F1-07/D4,
    13/11/2026): Detalhar ou Editar que não cabe -> nada é gravado, sem atalho que
    aumente o total ("Acrescentar" e "Adicionar como nova" saíram); o total só muda
    em Editar superconta. "Compras acima do total" só surge de ocorrência GERADA
    depois (D4, 7.2): fica na competência, com aviso; quitação integral bloqueada,
    parciais menores que o saldo permitidos;
  * D5 (13/11/2026; substitui a preservação parcial da F1-11/F1-12/F1-15): exclusões,
    cancelamentos, encerramentos e edições "em diante" que alcançariam uma competência
    PROTEGIDA (fatura com registros de pagamento, ativos ou estornados) são recusados
    por inteiro (HistoricoProtegidoError); a exclusão "somente este mês" também;
  * D1/D2: com compras de "Valor pendente", o total conhecido pode ser pago (Paga,
    sem ✓, com aviso); total conhecido R$ 0,00 não recebe pagamento;
  * D6: o novo total da parcelada recalcula todas as parcelas livres.

Modelo:
  * superconta (`f1_supercontas`): nome, dia de vencimento, categoria (E2: a padrão da modalidade) e
    descrição; não tem recorrência própria nem cria cobranças só por existir;
  * fatura (`f1_faturas` + uma linha de `contas`): uma por competência
    ("AAAA-MM"). `total_informado` é o total COMPLETO que o usuário informou
    (inclui as compras detalhadas); sem ele, a fatura é uma ESTIMATIVA (soma dos
    valores conhecidos das compras) e nunca copia o total de outra fatura.
    `contas.valor` guarda o total em vigor;
  * lançamento: compra (com categoria) ou despesa não detalhada (`nao_detalhado`),
    única (`f1_lancamentos`) ou de série do Sino (`f1_lancamentos_series`:
    mensal, anual ou parcelada oficial). A competência de um lançamento é o mês do
    seu vencimento; o vencimento exibido é o da fatura.

Valores de uma fatura:
  detalhado      = soma das compras
  não detalhado  = total informado - detalhado (com total) ou as despesas não
                   detalhadas (estimativa) -- "Compras não detalhadas", inclusive zero
  excedente      = compras acima do total informado (só de ocorrências geradas depois)

Valores em reais (float, como em `contas`); comparações em centavos.
"""

import contextvars
import math
import re
import unicodedata
from contextlib import contextmanager
from datetime import date

import db
import limites
import pagamentos

TIPOS = ("unica", "mensal", "anual", "parcelada")
MINIMO_PARCELAS = 2
MAXIMO_PARCELAS = 36
NOME_PADRAO_NAO_DETALHADO = "Despesa não detalhada"
ESCOPOS = ("somente", "em_diante")
MODOS = ("adicionar", "detalhar")

_COMPETENCIA = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_DATA = re.compile(r"^\d{4}-\d{2}-\d{2}$")


# ------------------------------------------------------------------
#  Erros
# ------------------------------------------------------------------
class SupercontaError(ValueError):
    pass


class SupercontaNaoEncontradaError(SupercontaError):
    def __init__(self):
        super().__init__("Superconta não encontrada.")


class FaturaNaoEncontradaError(SupercontaError):
    def __init__(self):
        super().__init__("Não há fatura neste mês.")


class OperacaoNaoDisponivelNaAvistaError(SupercontaError):
    """E4 (26/11/2026): ação de superconta em crédito pedida numa superconta à vista (pagamento, total
    informado, vencimento, compras não detalhadas, parceladas e recorrentes) -- ou o contrário."""

    def __init__(self, mensagem="Esta ação não está disponível na superconta à vista: o total é sempre a soma "
                                "das compras, já pagas."):
        super().__init__(mensagem)


class ForaDoPeriodoError(SupercontaError):
    """E3 (D10 e permanência, 26/11/2026): lançamento, total ou exclusão fora do período da superconta --
    antes da competência inicial ou a partir da competência final (encerramento)."""

    def __init__(self, mensagem):
        super().__init__(mensagem)


class LancamentoNaoEncontradoError(SupercontaError):
    def __init__(self):
        super().__init__("Compra não encontrada.")


class ValorInvalidoError(SupercontaError):
    def __init__(self, mensagem="Informe um valor válido."):
        super().__init__(mensagem)


class TotalMenorQueLancamentosError(SupercontaError):
    def __init__(self, lancamentos):
        self.lancamentos = lancamentos
        super().__init__("O total não pode ser menor que os lançamentos da fatura.")


class NaoDetalhadoMenorQueDespesasError(SupercontaError):
    def __init__(self, despesas):
        self.despesas = despesas
        super().__init__("O valor não detalhado não pode ser menor que as despesas não detalhadas registradas.")


class FaturaComPagamentosError(SupercontaError):
    def __init__(self):
        super().__init__("Esta fatura tem pagamentos registrados; o total dela não pode voltar a ser estimado.")


class FaturaPendenteDeConciliacaoError(SupercontaError):
    """Compras acima do total informado (D4, 13/11/2026: só por ocorrência gerada depois). Enquanto
    houver excedente, a fatura não volta para estimativa e não pode ser quitada por inteiro (nem por
    "Marcar como paga", nem por um pagamento parcial que complete o saldo); pagamentos parciais menores
    que o saldo continuam permitidos (D4, 7.3). `parcial`: a recusa foi de um pagamento parcial."""

    def __init__(self, excedente, parcial=False):
        self.excedente = excedente
        self.parcial = parcial
        acima = f"As compras desta fatura passam do total informado em {_moeda(excedente)}."
        if parcial:
            texto = (f"{acima} Enquanto o total não for revisado, o pagamento parcial precisa ser menor que o "
                     "saldo devedor. Nada foi registrado.")
        else:
            texto = (f"{acima} Revise o total da fatura em Editar superconta (ou as compras) antes de quitá-la. "
                     "Nada foi registrado.")
        super().__init__(texto)


class DetalhamentoAcimaDoDisponivelError(SupercontaError):
    """Detalhar compra (simplificação de 05/11): o valor que a compra põe em
    alguma fatura com total informado não cabe nas compras não detalhadas
    dela. Detalhar nunca aumenta o total: nada é gravado. `faturas`: as que
    não comportam a compra, [{"competencia", "valor", "livre"}] em reais."""

    def __init__(self, faturas):
        self.faturas = faturas
        if len(faturas) == 1:
            f = faturas[0]
            mensagem = (f"Esta fatura possui {_moeda(f['livre'])} em compras não detalhadas, mas a compra informada "
                        f"é de {_moeda(f['valor'])}.")
        else:
            mensagem = f"A compra não cabe nas compras não detalhadas de {len(faturas)} faturas."
        # D4 (13/11/2026): orienta a revisar o total em Editar superconta (sem "Adicionar como nova").
        super().__init__(mensagem + " Nada foi salvo. Corrija o valor ou, se o total da fatura mudou, revise-o em "
                         "Editar superconta.")


class SerieNaoEditavelError(SupercontaError):
    def __init__(self):
        super().__init__("Não foi possível aplicar a todas as próximas (série encerrada ou término ultrapassado).")


class EdicaoNaoDisponivelError(SupercontaError):
    """Alteração cuja regra ainda aguarda decisão da autora: nada é gravado."""


class VencimentoForaDaCompetenciaError(SupercontaError):
    def __init__(self):
        super().__init__("Escolha um dia do mesmo mês da fatura.")


class ParcelaNaoExcluivelError(SupercontaError):
    """F1-14: parcela não se exclui sozinha. Desde a exclusão integral (10/12/2026), o caminho da tela é
    excluir a compra parcelada inteira (`excluir_parcelada`)."""

    def __init__(self):
        super().__init__("Uma parcela não pode ser excluída sozinha. Para corrigir o lançamento, exclua a "
                         "compra parcelada inteira.")


class AjusteDaExclusaoError(SupercontaError):
    """Exclusão integral da parcelada (10/12/2026): `ajuste` diferente de "descontar" e "manter"."""

    def __init__(self):
        super().__init__("Escolha “Descontar do total” ou “Manter o total”.")


class TotalNegativoNaExclusaoError(SupercontaError):
    """Exclusão integral da parcelada, "Descontar do total": o total informado de alguma fatura ficaria
    negativo (só acontece com compras acima do total, D4). Nada é gravado; "Manter o total" continua
    possível. `competencias`: as faturas que ficariam negativas."""

    def __init__(self, competencias):
        self.competencias = sorted(set(competencias))
        plural = len(self.competencias) > 1
        super().__init__(f"Descontar a compra deixaria {'as faturas' if plural else 'a fatura'} de "
                         f"{_lista_de_meses(self.competencias)} com total negativo, porque "
                         f"{'elas têm' if plural else 'ela tem'} compras acima do total informado. "
                         "Use “Manter o total”.")


class ParcelaComPagamentosError(SupercontaError):
    """Conferência da exclusão integral: uma parcela de superconta nunca recebe pagamento (o pagamento é
    da fatura). Se alguma tiver registro, nada é excluído -- excluí-la apagaria esse registro."""

    def __init__(self):
        super().__init__("Uma parcela desta compra tem pagamentos registrados nela mesma. Nada foi alterado.")


class PrimeiraFaturaIgualError(SupercontaError):
    """P02 (alteração da primeira fatura): a competência escolhida é a primeira fatura atual."""

    def __init__(self):
        super().__init__("Escolha uma fatura diferente da primeira fatura atual.")


class FaturaSemEspacoError(SupercontaError):
    """P02: uma fatura com total informado não tem compras não detalhadas suficientes para receber a
    parcela (o total informado não muda). Nada é gravado. `faturas`: [{competencia, falta}] em reais."""

    def __init__(self, faturas):
        self.faturas = faturas
        competencias = [f["competencia"] for f in faturas]
        falta = sum(f["falta"] for f in faturas)
        plural = len(faturas) > 1
        super().__init__(f"{'As faturas' if plural else 'A fatura'} de {_lista_de_meses(competencias)} "
                         f"{'não têm' if plural else 'não tem'} compras não detalhadas suficientes para receber "
                         f"{'as parcelas' if plural else 'a parcela'} (faltam {_moeda(falta)}). O total informado "
                         "não muda nesta alteração: revise-o em Editar superconta ou escolha outra fatura.")


class CompraAcimaDoTotalError(SupercontaError):
    """F1-07/D4: a alteração deixaria compras acima do total informado de alguma fatura.
    Nada foi gravado; o total só muda em Editar superconta (D4, 13/11/2026: sem "Acrescentar R$ X")."""

    def __init__(self, faturas):
        self.faturas = faturas  # [{competencia, total, compras_depois, excedente}] em reais
        excedente = sum(f["excedente"] for f in faturas)
        super().__init__(f"A alteração passa do total da fatura em {_moeda(excedente)}. Nada foi salvo. "
                         "Para incluir essa diferença, revise o total da fatura em Editar superconta.")


def _nome_da_competencia(competencia):
    """"novembro de 2026" (mensagens desta camada)."""
    ano, mes = competencia.split("-")
    return f"{db._MESES_DO_TERMINO[int(mes) - 1]} de {ano}"


def _lista_de_meses(competencias):
    meses = [_nome_da_competencia(c) for c in sorted(set(competencias))]
    if len(meses) > 3:
        return f"{meses[0]} a {meses[-1]} ({len(meses)} faturas)"
    return meses[0] if len(meses) == 1 else ", ".join(meses[:-1]) + " e " + meses[-1]


class HistoricoProtegidoError(SupercontaError):
    """D5 (13/11/2026): a operação alcançaria uma competência PROTEGIDA -- fatura com registros de
    pagamento, ativos ou estornados. A operação inteira é recusada (nada é gravado; sem exclusão ou
    edição parcial das competências livres). `competencias`: as protegidas alcançadas; `sugestao`:
    orientação para outro intervalo (ou None)."""

    def __init__(self, acao, competencias, sugestao=None):
        self.competencias = sorted(set(competencias))
        plural = len(self.competencias) > 1
        texto = (f"{acao} alcançaria {'as faturas' if plural else 'a fatura'} de {_lista_de_meses(self.competencias)}, "
                 f"com pagamentos registrados (inclusive estornados). O histórico de "
                 f"{'faturas pagas é protegido' if plural else 'uma fatura paga é protegido'}: nada foi alterado.")
        self.sugestao = sugestao
        super().__init__(texto + (f" {sugestao}" if sugestao else ""))


class ExclusaoPendenteDeAutorizacaoError(SupercontaError):
    """Exclusão de fatura/superconta "somente este mês" com parcela de compra parcelada: recusa
    definitiva (C3, 13/11/2026 -- uma parcela não se exclui sozinha, como na F1-14; a parte "com
    pagamentos" é a D5: HistoricoProtegidoError). O nome da classe ficou o da época em que a regra
    aguardava decisão. `explicacao`: o motivo e o caminho disponível na tela, sem "Nada foi excluído"."""

    def __init__(self, motivo):
        self.motivo = motivo
        self.explicacao = (motivo[:1].upper() + motivo[1:].rstrip(".") + ", e uma parcela não pode ser excluída "
                           "sozinha. Para corrigir um lançamento, use a lixeira da compra parcelada em "
                           "“Compras relacionadas” e escolha “Excluir compra”.")
        super().__init__("Não é possível excluir somente este mês. " + self.explicacao + " Nada foi excluído.")


class DataDaCompraFuturaError(SupercontaError):
    """Etapa 1B (Observação 10): a data da compra (informativa) não pode ser posterior a hoje.
    Não se compara com o mês da fatura: uma compra de outubro pode entrar na fatura de novembro."""

    def __init__(self, hoje):
        super().__init__(f"A data da compra não pode ser posterior a hoje ({hoje.strftime('%d/%m/%Y')}).")
        self.hoje = hoje


def _validar_data_da_compra(data_iso):
    """Data da compra: vazia, ou uma data válida até hoje (data local do aplicativo)."""
    _validar_data(data_iso, "Informe uma data da compra válida ou deixe em branco.")
    if data_iso is not None:
        hoje = db.date.today()  # E4: o mesmo relógio do resto do módulo (obter_fatura, encerrar_lancamento)
        if date.fromisoformat(data_iso) > hoje:
            raise DataDaCompraFuturaError(hoje)


class FaturaComValorPendenteError(SupercontaError):
    """Regra oficial R8 da 6.12 ("pendente não é zero") na fatura. D1 (13/11/2026): com compras de "Valor
    pendente", o total CONHECIDO pode ser pago (a fatura fica Paga, sem ✓ e com o aviso); a recusa fica só
    para a fatura cujo total conhecido é R$ 0,00 -- nada a pagar, nunca um pagamento de R$ 0,00."""

    def __init__(self, nomes):
        self.nomes = list(nomes)
        lista = _lista_de_nomes(self.nomes)
        quantidade = len(self.nomes)
        texto = (f"Esta fatura ainda não tem valor conhecido a pagar: "
                 f"{'1 compra está' if quantidade == 1 else f'{quantidade} compras estão'} com valor pendente "
                 f"({lista}). Informe {'esse valor' if quantidade == 1 else 'esses valores'} para pagar. "
                 "Nada foi registrado.")
        super().__init__(texto)


def _lista_de_nomes(nomes):
    nomes = [f"“{n}”" for n in nomes]
    if len(nomes) <= 1:
        return "".join(nomes)
    return ", ".join(nomes[:-1]) + " e " + nomes[-1]


class BancoDoPrototipoAnteriorError(RuntimeError):
    """Banco sem as tabelas da v12 (anterior à migração das Supercontas)."""

    def __init__(self):
        super().__init__("Banco do protótipo de 26/10 (pagamento próprio da fatura): não é usado nesta versão.")


# ------------------------------------------------------------------
#  Tabelas
# ------------------------------------------------------------------
def garantir_tabelas():
    """Compatibilidade com o protótipo: na 6.13.1 as tabelas vêm da migração v12
    (`db.preparar_banco`). Só confere que existem."""
    if not _ler(lambda cursor: db._tabela_existe(cursor, db.TABELA_F1_FATURAS)):
        raise BancoDoPrototipoAnteriorError()

# ------------------------------------------------------------------
#  Auxiliares
# ------------------------------------------------------------------
def _centavos(valor):
    return db.centavos_de(valor)


def _reais(centavos):
    return centavos / 100


def _moeda(valor):
    """"R$ 1.234,56" (só para mensagens de erro desta camada)."""
    texto = f"{valor:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return f"R$ {texto}"


def _validar_valor(valor, aceita_zero=False):
    """Valor em reais: número finito, >= 0 (0 só com `aceita_zero`) e com no máximo dois decimais.
    Etapa 1C: NaN/infinito chegavam ao banco (IntegrityError / InvalidOperation) e valores com mais de
    dois decimais (0,001; 12,345) eram gravados como estavam -- exibidos arredondados, a soma das linhas
    deixava de bater com o total (duas compras de 0,005 = "R$ 0,01" cada e "R$ 0,01" no total)."""
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not math.isfinite(valor):
        raise ValorInvalidoError()
    if valor < 0 or (valor == 0 and not aceita_zero):
        raise ValorInvalidoError()
    if abs(valor * 100 - round(valor * 100)) > 1e-6:
        raise ValorInvalidoError("Informe um valor com no máximo dois decimais.")
    return float(valor)


def _validar_nome(nome, mensagem):
    """Etapa 1C: nome obrigatório também na camada de dados (a tela já exigia; só espaços era aceito)."""
    if not isinstance(nome, str) or not nome.strip():
        raise ValorInvalidoError(mensagem)


def _validar_competencia(competencia):
    if not isinstance(competencia, str) or not _COMPETENCIA.match(competencia):
        raise ValorInvalidoError("Informe o mês e o ano da fatura.")
    return competencia


def _validar_data(data_iso, mensagem="Informe uma data válida."):
    if data_iso is None:
        return None
    try:
        if not _DATA.match(data_iso):
            raise ValueError
        date.fromisoformat(data_iso)
    except (TypeError, ValueError):
        raise ValorInvalidoError(mensagem) from None
    return data_iso


def competencia_de(data_iso):
    return data_iso[:7]


def somar_meses(competencia, meses):
    ano, mes = map(int, competencia.split("-"))
    indice = ano * 12 + (mes - 1) + meses
    return f"{indice // 12:04d}-{indice % 12 + 1:02d}"


def data_da_fatura(dia, competencia):
    ano, mes = map(int, competencia.split("-"))
    return date(ano, mes, db._ajustar_dia(ano, mes, dia)).isoformat()


def dividir_em_parcelas(total, parcelas):
    """Valores (reais) das parcelas de uma compra de `total`: todas iguais,
    com a diferença de centavos na primeira (decisão 2 da autora)."""
    total_centavos = _centavos(total)
    base, resto = divmod(total_centavos, parcelas)
    return [_reais(base + resto)] + [_reais(base)] * (parcelas - 1)


# Simulação (prévias "o que muda em cada fatura"): enquanto houver um cursor de
# simulação, as operações gravam nele e as leituras o usam; no fim, ROLLBACK. Nada
# é copiado nem sai do banco (o protótipo copiava o banco inteiro para /tmp).
_cursor_simulado = contextvars.ContextVar("f1_cursor_simulado", default=None)


def _executar(operacao):
    """Roda `operacao(cursor)` numa transação (db.transacao); qualquer falha desfaz tudo.
    Dentro de `simular`, usa o cursor da simulação (sem confirmar)."""
    cursor = _cursor_simulado.get()
    if cursor is not None:
        return operacao(cursor)
    with db.transacao() as cursor:
        return operacao(cursor)

def _ler(consulta):
    cursor = _cursor_simulado.get()
    if cursor is not None:
        return consulta(cursor)
    conexao = db.conectar()
    try:
        return consulta(conexao.cursor())
    finally:
        conexao.close()

_DE_LANCAMENTOS = """
    FROM contas c
    LEFT JOIN f1_lancamentos l ON l.conta_id = c.id
    LEFT JOIN f1_lancamentos_series ls ON ls.serie_id = c.serie_id
    LEFT JOIN series_recorrencia sr ON sr.id = c.serie_id
    LEFT JOIN parcelamentos pc ON pc.serie_id = c.serie_id
    WHERE COALESCE(l.superconta_id, ls.superconta_id) = ?
"""
# F1-02: a compra é parcelada quando a série tem parcelamento OFICIAL (`parcelamentos`).
_PARCELADA = "pc.serie_id IS NOT NULL"
_COLUNAS_LANCAMENTO = """
    c.id, c.nome, c.valor, c.categoria_id, c.serie_id, c.data_vencimento, c.descricao,
    COALESCE(l.nao_detalhado, ls.nao_detalhado), COALESCE(l.data_compra, ls.data_compra),
    (pc.serie_id IS NOT NULL), sr.frequencia, sr.data_termino, sr.ativa, sr.data_inicio,
    COALESCE(l.superconta_id, ls.superconta_id), c.posicao, pc.quantidade_original,
    (c.id IN (SELECT conta_id FROM ocorrencias_valor_pendente)),
    (c.serie_id IN (SELECT serie_id FROM series_valor_variavel)),
    l.forma_pagamento
"""


def _lancamento(linha):
    (conta_id, nome, valor, categoria_id, serie_id, data_vencimento, descricao, nao_detalhado,
     data_compra, parcelada, frequencia, data_termino, ativa, data_inicio, superconta_id, posicao,
     quantidade_original, valor_pendente, variavel, forma_pagamento) = linha
    if serie_id is None:
        tipo = "unica"
    else:
        tipo = "parcelada" if parcelada else frequencia
    lancamento = {
        "id": conta_id, "nome": nome, "valor": valor, "categoria_id": categoria_id, "serie_id": serie_id,
        "competencia": competencia_de(data_vencimento),
        "descricao": descricao, "nao_detalhado": bool(nao_detalhado), "data_compra": data_compra,
        "tipo": tipo, "data_termino": data_termino, "ativa": ativa is None or ativa == 1,
        "primeira_competencia": competencia_de(data_inicio) if data_inicio else competencia_de(data_vencimento),
        "superconta_id": superconta_id, "valor_pendente": bool(valor_pendente), "variavel": bool(variavel),
        "forma_pagamento": forma_pagamento,  # E4: só nas compras à vista ("debito", "pix", "dinheiro")
    }
    if parcelada:
        # F1-13: numeração ORIGINAL -- a posição da parcela e a quantidade do parcelamento
        # como foi criado; cancelar as próximas não renumera as que ficam.
        lancamento["parcela"] = (posicao, quantidade_original)
    return lancamento

def _herdar_categoria(lancamento, categoria_da_superconta):
    """Herança DINÂMICA de categoria (pedido da autora, 03/11/2026): a compra
    sem categoria própria é classificada pela categoria da superconta; nada é
    gravado na compra (`categoria_id` continua None). A despesa não detalhada
    não tem categoria própria e sempre segue a superconta."""
    propria = lancamento["categoria_id"]
    lancamento["categoria_efetiva_id"] = propria if propria is not None else categoria_da_superconta
    lancamento["categoria_herdada"] = propria is None and categoria_da_superconta is not None
    return lancamento


def _modalidade(cursor, superconta_id):
    linha = cursor.execute("SELECT modalidade FROM f1_supercontas WHERE id = ?", (superconta_id,)).fetchone()
    if linha is None:
        raise SupercontaNaoEncontradaError()
    return linha[0]


def _exigir_credito(cursor, superconta_id):
    """E4: recusa (OperacaoNaoDisponivelNaAvistaError) as ações que só existem na superconta em crédito."""
    if _modalidade(cursor, superconta_id) == "avista":
        raise OperacaoNaoDisponivelNaAvistaError()


def _dados_superconta(cursor, superconta_id):
    linha = cursor.execute("SELECT usuario_id, nome, dia_vencimento FROM f1_supercontas WHERE id = ?",
                           (superconta_id,)).fetchone()
    if linha is None:
        raise SupercontaNaoEncontradaError()
    return linha


def _lancamentos_por_competencia(cursor, superconta_id):
    return {comp: (total, qtd) for comp, total, qtd in cursor.execute(
        f"SELECT substr(c.data_vencimento, 1, 7), SUM(c.valor), COUNT(*) {_DE_LANCAMENTOS} GROUP BY 1",
        (superconta_id,)).fetchall()}


def _total_de_lancamentos(cursor, superconta_id, competencia):
    return _lancamentos_por_competencia(cursor, superconta_id).get(competencia, (0, 0))[0]


def _fatura(cursor, superconta_id, competencia):
    """(conta_id, total_informado, status) ou None."""
    return cursor.execute(
        """
        SELECT ff.conta_id, ff.total_informado, c.status
        FROM f1_faturas ff JOIN contas c ON c.id = ff.conta_id
        WHERE ff.superconta_id = ? AND ff.competencia = ?
        """,
        (superconta_id, competencia),
    ).fetchone()


def _tem_registros_de_pagamento(cursor, conta_id):
    """Pagamentos registrados (ativos ou estornados): a mesma base das
    proteções oficiais de recorrência (Sino 6.10)."""
    return bool(db._contas_com_pagamentos(cursor, "id = ?", (conta_id,)))


def _competencias_protegidas(cursor, superconta_id):
    """Competências cuja fatura tem registros de pagamento (ativos ou estornados): as
    compras delas não mudam em edições coletivas, cancelamentos e exclusões em lote."""
    return {comp for comp, conta_id in cursor.execute(
        "SELECT competencia, conta_id FROM f1_faturas WHERE superconta_id = ?", (superconta_id,)).fetchall()
        if _tem_registros_de_pagamento(cursor, conta_id)}


def _excluir_contas_no_cursor(cursor, ids):
    """Exclusão definitiva (F1-16) de ocorrências de compras, no cursor de quem chama,
    pela convenção oficial: vínculos e marcas antes das contas. Uma série que fica sem
    nenhuma ocorrência sai junto (com o parcelamento e as marcas dela)."""
    if not ids:
        return
    marcas = ",".join("?" * len(ids))
    condicao = f"id IN ({marcas})"
    series = {s for (s,) in cursor.execute(
        f"SELECT DISTINCT serie_id FROM contas WHERE {condicao} AND serie_id IS NOT NULL", ids).fetchall()}
    db._apagar_pagamentos(cursor, condicao, ids)
    db._apagar_complementos_de_contas(cursor, condicao, ids)
    cursor.execute(f"DELETE FROM contas WHERE {condicao}", ids)
    for serie_id in series:
        if cursor.execute("SELECT 1 FROM contas WHERE serie_id = ? LIMIT 1", (serie_id,)).fetchone() is None:
            db._apagar_complementos_de_series(cursor, "id = ?", (serie_id,))
            cursor.execute("DELETE FROM series_recorrencia WHERE id = ?", (serie_id,))


def _pago_centavos(cursor, conta_id):
    return cursor.execute(
        f"SELECT {db._sql_total_pago_centavos(cursor, 'c.id')} FROM contas c WHERE c.id = ?", (conta_id,)
    ).fetchone()[0]


def _exigir_conciliada(cursor, superconta_id, competencia, informado):
    if informado is None:
        return
    excedente = _centavos(_total_de_lancamentos(cursor, superconta_id, competencia)) - _centavos(informado)
    if excedente > 0:
        raise FaturaPendenteDeConciliacaoError(_reais(excedente))


def _criar_fatura(cursor, superconta_id, competencia, total_informado=None):
    usuario_id, nome, dia = _dados_superconta(cursor, superconta_id)
    cursor.execute(
        "INSERT INTO contas (usuario_id, nome, valor, data_vencimento, status) VALUES (?, ?, ?, ?, 'pendente')",
        (usuario_id, nome, total_informado or 0, data_da_fatura(dia, competencia)),
    )
    conta_id = cursor.lastrowid
    cursor.execute(
        "INSERT INTO f1_faturas (conta_id, superconta_id, competencia, total_informado) VALUES (?, ?, ?, ?)",
        (conta_id, superconta_id, competencia, total_informado),
    )
    # Sino 6.16 (AC02): a fatura nova não grava fechamento -- a data vem do padrão vigente na competência
    # (histórico em f1_fechamento_padroes), calculada como para os meses sem fatura.
    return conta_id


# ------------------------------------------------------------------
#  Sino 6.16: fechamento das faturas (só crédito; informação de calendário)
#
#  AC02/AC03 (11/12/2026): HISTÓRICO dos padrões (`f1_fechamento_padroes`: cada linha vale de `desde` até
#  a linha seguinte; dia vazio = período sem fechamento) e, em `f1_faturas`, só as EXCEÇÕES individuais
#  (`fechamento_ajustado` = 1: com data = ajuste; sem data = removido só nesta fatura).
#  Regra ÚNICA da data de fechamento de uma competência (`_fechamento_da_competencia`), usada por Detalhes,
#  sugestão, Editar compra, P02, painel do cadastro e situação do ciclo:
#    1. exceção individual da fatura (ajuste ou remoção);
#    2. senão, o padrão VIGENTE NAQUELA competência (com ou sem fatura no banco);
#    3. senão, não informado. Nenhuma data é inventada com um padrão de outro período.
#  Cálculo pelo padrão: o dia (ajustado ao fim do mês, como o vencimento) no mês da competência ou no
#  anterior; se cair no vencimento ou depois (meses curtos), a véspera do vencimento.
#  Compra NO DIA do fechamento vai para a fatura seguinte. Nada aqui muda compra, parcela, recorrência,
#  total, pagamento, estorno ou situação de fatura.
# ------------------------------------------------------------------
ESCOPOS_FECHAMENTO = ("somente", "em_diante")
_SEM_MUDANCA_NO_FECHAMENTO = object()
SITUACOES_DO_CICLO = ("futura", "aberta", "fechada")


class FechamentoInvalidoError(SupercontaError):
    pass


def _menos_um_dia(data_iso):
    return date.fromordinal(date.fromisoformat(data_iso).toordinal() - 1).isoformat()


def _data_br(data_iso):
    return date.fromisoformat(data_iso).strftime("%d/%m/%Y")


def _padrao_vigente(cursor, superconta_id, competencia):
    """(dia, mês anterior 0/1) do padrão que vale em `competencia` -- a linha do histórico com o maior
    `desde` até ela -- ou None (antes do primeiro padrão, ou num período sem fechamento)."""
    linha = cursor.execute(
        "SELECT dia_fechamento, fechamento_mes_anterior FROM f1_fechamento_padroes WHERE superconta_id = ? "
        "AND desde <= ? ORDER BY desde DESC LIMIT 1", (superconta_id, competencia)).fetchone()
    return None if linha is None or linha[0] is None else (linha[0], linha[1])


def _vencimento_da_competencia(cursor, superconta_id, competencia):
    """O vencimento gravado na fatura ou, sem fatura, o do dia de vencimento da superconta."""
    fatura = _fatura(cursor, superconta_id, competencia)
    if fatura is not None:
        return cursor.execute("SELECT data_vencimento FROM contas WHERE id = ?", (fatura[0],)).fetchone()[0]
    return data_da_fatura(_dados_superconta(cursor, superconta_id)[2], competencia)


def _fechamento_calculado(cursor, superconta_id, competencia, padrao):
    dia, mes_anterior = padrao
    data = data_da_fatura(dia, somar_meses(competencia, -1) if mes_anterior else competencia)
    vencimento = _vencimento_da_competencia(cursor, superconta_id, competencia)
    return data if data < vencimento else _menos_um_dia(vencimento)


def _fechamento_da_competencia(cursor, superconta_id, competencia):
    """Regra única (ver o cabeçalho): {"data", "origem"} com origem "ajuste" (data individual), "removido"
    (fechamento removido só nesta fatura; data None), "padrao" (calculada pelo padrão vigente) ou None
    (não informado; também em superconta à vista)."""
    if _modalidade(cursor, superconta_id) != "credito":
        return {"data": None, "origem": None}
    linha = cursor.execute("SELECT data_fechamento, fechamento_ajustado FROM f1_faturas WHERE superconta_id = ? "
                           "AND competencia = ?", (superconta_id, competencia)).fetchone()
    if linha is not None and linha[1]:
        return {"data": linha[0], "origem": "ajuste" if linha[0] else "removido"}
    padrao = _padrao_vigente(cursor, superconta_id, competencia)
    if padrao is not None:
        return {"data": _fechamento_calculado(cursor, superconta_id, competencia, padrao), "origem": "padrao"}
    return {"data": None, "origem": None}


def _situacao_do_ciclo(cursor, superconta_id, competencia, hoje):
    """AC07: "fechada" (hoje >= fechamento), "aberta" (fechamento anterior <= hoje < fechamento) ou "futura"
    (hoje < fechamento anterior); None sem informação suficiente. Sem a data do fechamento anterior, a
    fatura ainda é "aberta" quando hoje já passou do vencimento anterior (o fechamento anterior é sempre
    antes dele): é dedução, não data inventada. Independente da situação de pagamento."""
    fechamento = _fechamento_da_competencia(cursor, superconta_id, competencia)["data"]
    if fechamento is None:
        return None
    if hoje >= fechamento:
        return "fechada"
    anterior = somar_meses(competencia, -1)
    fechamento_anterior = _fechamento_da_competencia(cursor, superconta_id, anterior)["data"]
    if fechamento_anterior is not None:
        return "aberta" if hoje >= fechamento_anterior else "futura"
    return "aberta" if hoje >= _vencimento_da_competencia(cursor, superconta_id, anterior) else None


def _validar_fechamento(cursor, superconta_id, competencia, data_fechamento, vencimento):
    """(dia, mês anterior 0/1) da data de fechamento da fatura de `competencia` com o `vencimento` dado:
    depois do vencimento anterior e antes deste. FechamentoInvalidoError, sem gravar nada."""
    _validar_data(data_fechamento, "Informe a data de fechamento da fatura.")
    if data_fechamento >= vencimento:
        raise FechamentoInvalidoError(f"O fechamento precisa ser antes do vencimento da fatura ({_data_br(vencimento)}).")
    anterior = _vencimento_da_competencia(cursor, superconta_id, somar_meses(competencia, -1))
    if data_fechamento <= anterior:
        raise FechamentoInvalidoError(f"O fechamento precisa ser depois do vencimento anterior ({_data_br(anterior)}).")
    return int(data_fechamento[8:10]), int(competencia_de(data_fechamento) != competencia_de(vencimento))


def _conferir_calendario(cursor, superconta_id, desde_competencia=None):
    """Depois de mudar vencimento ou fechamento, da competência `desde_competencia` (padrão: a inicial)
    em diante: (a) padrão no mesmo mês com dia antes do dia de vencimento; (b) cada data de fechamento
    efetiva (ajustes e padrões, com ou sem fatura, por 24 meses ou até a última fatura) depois do
    vencimento anterior e antes do próprio vencimento. FechamentoInvalidoError; a transação de quem
    chama é desfeita."""
    dia_vencimento = _dados_superconta(cursor, superconta_id)[2]
    inicio = desde_competencia or cursor.execute(
        "SELECT competencia_inicial FROM f1_supercontas WHERE id = ?", (superconta_id,)).fetchone()[0]
    padroes = [_padrao_vigente(cursor, superconta_id, inicio)] + [
        (dia, mes) for dia, mes in cursor.execute(
            "SELECT dia_fechamento, fechamento_mes_anterior FROM f1_fechamento_padroes WHERE superconta_id = ? "
            "AND desde > ? AND dia_fechamento IS NOT NULL", (superconta_id, inicio)).fetchall()]
    for padrao in padroes:
        if padrao is not None and not padrao[1] and padrao[0] >= dia_vencimento:
            raise FechamentoInvalidoError(f"O fechamento (dia {padrao[0]}) precisa ser antes do vencimento (dia "
                                          f"{dia_vencimento}) no mesmo mês. Ajuste também o fechamento.")
    ultima = cursor.execute("SELECT MAX(competencia) FROM f1_faturas WHERE superconta_id = ?",
                            (superconta_id,)).fetchone()[0]
    fim = max(somar_meses(inicio, 24), ultima or inicio)
    competencia = inicio
    while competencia <= fim:
        fechamento = _fechamento_da_competencia(cursor, superconta_id, competencia)["data"]
        if fechamento is not None:
            vencimento = _vencimento_da_competencia(cursor, superconta_id, competencia)
            anterior = _vencimento_da_competencia(cursor, superconta_id, somar_meses(competencia, -1))
            if not anterior < fechamento < vencimento:
                raise FechamentoInvalidoError(
                    f"O fechamento da fatura de {_nome_da_competencia(competencia)} ({_data_br(fechamento)}) "
                    f"ficaria fora do período entre o vencimento anterior ({_data_br(anterior)}) e o vencimento "
                    f"({_data_br(vencimento)}). Ajuste o fechamento dessa fatura.")
        competencia = somar_meses(competencia, 1)


def _ajustes_depois_de(cursor, superconta_id, competencia):
    """[{"competencia", "data"}] das exceções individuais (ajuste ou remoção, data None) DEPOIS de
    `competencia`, em ordem."""
    return [{"competencia": comp, "data": data} for comp, data in cursor.execute(
        "SELECT competencia, data_fechamento FROM f1_faturas WHERE superconta_id = ? AND competencia > ? "
        "AND fechamento_ajustado = 1 ORDER BY competencia", (superconta_id, competencia)).fetchall()]


def _ajustes_da_remocao_em_diante(cursor, superconta_id, competencia):
    """As exceções que a remoção "desta fatura em diante" desfaz e que a pessoa vê, antes e depois de gravar:
    o ajuste com data da própria `competencia` e as posteriores (_ajustes_depois_de). Um "removido só nesta
    fatura" da própria competência não entra: ela já estava sem fechamento."""
    propria = _fechamento_da_competencia(cursor, superconta_id, competencia)
    return ([{"competencia": competencia, "data": propria["data"]}] if propria["origem"] == "ajuste" else []
            ) + _ajustes_depois_de(cursor, superconta_id, competencia)


def _aplicar_fechamento(cursor, superconta_id, competencia, data_fechamento, escopo):
    """Grava o fechamento da fatura de `competencia` (que precisa existir). Retorna o que foi feito:
    {"operacao": "ajuste" | "remocao_individual" | "padrao" | "remocao_padrao", "data", "ajustes"}.
      * "somente" + data = ajuste individual; "somente" + None = removido só nesta fatura;
      * "em_diante" + data = novo padrão a partir desta competência: as linhas do histórico desta em diante
        são substituídas (o padrão anterior continua valendo antes dela); esta fatura passa a seguir o
        padrão; os ajustes individuais POSTERIORES continuam ("ajustes" = os preservados);
      * "em_diante" + None = sem fechamento desta competência em diante (linha sem dia no histórico, se
        havia padrão antes) e as exceções individuais desta e das posteriores são desfeitas, pois a pessoa
        pediu a remoção do período inteiro ("ajustes" = os removidos, inclusive o da própria competência: a mesma
        lista mostrada antes da confirmação, _ajustes_da_remocao_em_diante).
    As competências anteriores nunca mudam."""
    if escopo not in ESCOPOS_FECHAMENTO:
        raise ValorInvalidoError("Escolha \"Somente esta fatura\" ou \"Esta fatura e as seguintes\".")
    _exigir_credito(cursor, superconta_id)
    fatura = _fatura(cursor, superconta_id, competencia)
    if fatura is None:
        raise FaturaNaoEncontradaError()
    vencimento = cursor.execute("SELECT data_vencimento FROM contas WHERE id = ?", (fatura[0],)).fetchone()[0]
    dia_mes = None
    if data_fechamento is not None:
        dia_mes = _validar_fechamento(cursor, superconta_id, competencia, data_fechamento, vencimento)
    if escopo == "somente":
        cursor.execute("UPDATE f1_faturas SET data_fechamento = ?, fechamento_ajustado = 1 WHERE conta_id = ?",
                       (data_fechamento, fatura[0]))
        return {"operacao": "ajuste" if data_fechamento else "remocao_individual", "data": data_fechamento,
                "ajustes": []}
    posteriores = _ajustes_depois_de(cursor, superconta_id, competencia)
    cursor.execute("DELETE FROM f1_fechamento_padroes WHERE superconta_id = ? AND desde >= ?",
                   (superconta_id, competencia))
    anterior = _padrao_vigente(cursor, superconta_id, competencia)  # agora, o que valia antes desta
    if data_fechamento is None:
        removidos = _ajustes_da_remocao_em_diante(cursor, superconta_id, competencia)  # antes de desfazê-los
        if anterior is not None:
            cursor.execute("INSERT INTO f1_fechamento_padroes (superconta_id, desde, dia_fechamento, "
                           "fechamento_mes_anterior) VALUES (?, ?, NULL, NULL)", (superconta_id, competencia))
        cursor.execute("UPDATE f1_faturas SET data_fechamento = NULL, fechamento_ajustado = 0 "
                       "WHERE superconta_id = ? AND competencia >= ?", (superconta_id, competencia))
        return {"operacao": "remocao_padrao", "data": None, "ajustes": removidos}
    if anterior != dia_mes:
        cursor.execute("INSERT INTO f1_fechamento_padroes (superconta_id, desde, dia_fechamento, "
                       "fechamento_mes_anterior) VALUES (?, ?, ?, ?)", (superconta_id, competencia, *dia_mes))
    cursor.execute("UPDATE f1_faturas SET data_fechamento = NULL, fechamento_ajustado = 0 WHERE conta_id = ?",
                   (fatura[0],))
    return {"operacao": "padrao", "data": data_fechamento, "ajustes": posteriores}


def alterar_fechamento(superconta_id, competencia, data_fechamento, escopo):
    """Fechamento da fatura de `competencia` (Editar superconta), numa transação: ver _aplicar_fechamento.
    Só calendário: nenhuma compra, total ou pagamento muda."""
    _validar_competencia(competencia)

    def operacao(cursor):
        resultado = _aplicar_fechamento(cursor, superconta_id, competencia, data_fechamento, escopo)
        _conferir_calendario(cursor, superconta_id, competencia)
        return resultado
    return _executar(operacao)


def fechamento_da_competencia(superconta_id, competencia):
    """Só leitura: {"data", "origem", "situacao", "fechada"} da competência (regra única; ver
    _fechamento_da_competencia e _situacao_do_ciclo); "fechada" = situacao == "fechada" (None sem data)."""
    _validar_competencia(competencia)

    def consulta(cursor):
        resultado = _fechamento_da_competencia(cursor, superconta_id, competencia)
        resultado["situacao"] = (_situacao_do_ciclo(cursor, superconta_id, competencia, db.date.today().isoformat())
                                 if resultado["data"] is not None else None)
        resultado["fechada"] = None if resultado["data"] is None else resultado["situacao"] == "fechada"
        return resultado
    return _ler(consulta)


def vencimento_da_competencia(superconta_id, competencia):
    """Só leitura: o vencimento da fatura de `competencia` (gravado ou, sem fatura, o previsto)."""
    _validar_competencia(competencia)
    return _ler(lambda cursor: _vencimento_da_competencia(cursor, superconta_id, competencia))


def ajustes_depois_de(superconta_id, competencia):
    """Só leitura: as exceções individuais de fechamento depois de `competencia` (ver _ajustes_depois_de)."""
    _validar_competencia(competencia)
    return _ler(lambda cursor: _ajustes_depois_de(cursor, superconta_id, competencia))


def ajustes_da_remocao_em_diante(superconta_id, competencia):
    """Só leitura: os ajustes que a remoção desta competência em diante desfaz (ver
    _ajustes_da_remocao_em_diante); a gravação devolve a mesma lista."""
    _validar_competencia(competencia)
    return _ler(lambda cursor: _ajustes_da_remocao_em_diante(cursor, superconta_id, competencia))


def competencia_sugerida(superconta_id, data_compra):
    """Só leitura: {"competencia", "fechamento"} da fatura sugerida para uma compra de `data_compra` (ISO)
    ou None. A fatura C é sugerida quando fechamento(C) é DEPOIS da data (compra no dia do fechamento vai
    para a seguinte) e a data não é anterior ao fechamento de C-1 -- conhecido, ou garantido por a data já
    ser do vencimento de C-1 em diante (o fechamento vem sempre antes do vencimento). Uma competência sem
    fechamento só é pulada quando a data já passou do vencimento dela; senão não há informação suficiente
    e não há sugestão (a escolha fica com a pessoa). Datas pela regra única. Nada é gravado."""
    if not data_compra:
        return None
    _validar_data(data_compra, "Informe uma data válida.")

    def consulta(cursor):
        if _modalidade(cursor, superconta_id) != "credito":
            return None
        base = competencia_de(data_compra)
        for deslocamento in range(-1, 3):
            competencia = somar_meses(base, deslocamento)
            fechamento = _fechamento_da_competencia(cursor, superconta_id, competencia)["data"]
            if fechamento is None:
                if data_compra >= _vencimento_da_competencia(cursor, superconta_id, competencia):
                    continue
                return None
            if data_compra >= fechamento:
                continue
            anterior = somar_meses(competencia, -1)
            fechamento_anterior = _fechamento_da_competencia(cursor, superconta_id, anterior)["data"]
            if (fechamento_anterior is not None and data_compra >= fechamento_anterior) or (
                    data_compra >= _vencimento_da_competencia(cursor, superconta_id, anterior)):
                return {"competencia": competencia, "fechamento": fechamento}
            return None
        return None
    return _ler(consulta)


def _atualizar_valor_da_fatura(cursor, conta_id, valor, permitir_abaixo_do_pago=False):
    """Total em vigor da fatura pelas regras oficiais dos pagamentos parciais:
    nunca abaixo do já pago; status e data de quitação pelos pagamentos ativos.

    Exclusão integral da parcelada (10/12/2026): só ela passa `permitir_abaixo_do_pago`
    -- o total pode ficar abaixo do pago ("valor pago excedente", calculado na leitura).
    Nas demais operações, a recusa vale para uma REDUÇÃO abaixo do pago: sem valor pago
    excedente é exatamente a regra anterior (o total atual já cobre o pago); com ele, o
    total pode voltar a subir, mas nenhuma outra operação o reduz ainda mais."""
    atual = cursor.execute("SELECT valor FROM contas WHERE id = ?", (conta_id,)).fetchone()[0]
    if _centavos(atual) == _centavos(valor):
        return
    if not permitir_abaixo_do_pago and _centavos(valor) < _centavos(atual):
        db._exigir_valor_cobre_pagamentos(cursor, valor, "id = ?", (conta_id,))
    cursor.execute("UPDATE contas SET valor = ? WHERE id = ?", (valor, conta_id))
    db._sincronizar_quitacao(cursor, "id = ?", (conta_id,))


def _sincronizar(cursor, superconta_id, permitir_abaixo_do_pago=False):
    """Cria a fatura (estimada) do mês que recebeu um lançamento, atualiza o
    total em vigor e o nome de todas, e remove só a estimativa que ficou vazia
    (sem nenhuma compra) e sem nenhum registro de pagamento. Vencimentos já gravados não mudam.
    `permitir_abaixo_do_pago`: só a exclusão integral da parcelada (ver _atualizar_valor_da_fatura)."""
    _, nome, _ = _dados_superconta(cursor, superconta_id)
    avista = _modalidade(cursor, superconta_id) == "avista"
    lancamentos = _lancamentos_por_competencia(cursor, superconta_id)
    faturas = {comp: (conta_id, informado) for conta_id, comp, informado in cursor.execute(
        "SELECT conta_id, competencia, total_informado FROM f1_faturas WHERE superconta_id = ?",
        (superconta_id,)).fetchall()}
    for competencia in lancamentos:
        if competencia not in faturas:
            faturas[competencia] = (_criar_fatura(cursor, superconta_id, competencia), None)
    # E3 (decisão complementar): em crédito, um registro anterior à competência inicial a recua (a inicial é
    # sempre a primeira competência conhecida, a regra da migração v13). A À Vista nunca chega aqui com
    # registro anterior (recusado em _exigir_no_periodo).
    if faturas:
        cursor.execute("UPDATE f1_supercontas SET competencia_inicial = ? WHERE id = ? AND competencia_inicial > ?",
                       (min(faturas), superconta_id, min(faturas)))
    for competencia, (conta_id, informado) in sorted(faturas.items()):
        total_lancamentos, quantidade = lancamentos.get(competencia, (0, 0))
        # Estimativa SEM nenhuma compra e sem registros de pagamento sai. Com compras de
        # "Valor pendente" (F1-04, contam 0) ela fica, pelo valor conhecido (F1-05).
        if informado is None and quantidade == 0 and not _tem_registros_de_pagamento(cursor, conta_id):
            db._apagar_complementos_de_contas(cursor, "id = ?", (conta_id,))  # vínculo antes (sem cascata)
            cursor.execute("DELETE FROM contas WHERE id = ?", (conta_id,))  # estimativa vazia
            continue
        cursor.execute("UPDATE contas SET nome = ? WHERE id = ?", (nome, conta_id))
        valor = informado if informado is not None else _reais(_centavos(total_lancamentos))
        _atualizar_valor_da_fatura(cursor, conta_id, valor, permitir_abaixo_do_pago)
        if avista:
            # E4 (P09): a fatura à vista é paga pelas próprias compras -- status 'pago', data da compra mais
            # recente do mês, sem nenhum registro em pp_pagamentos (assim a D5 nunca a protege).
            cursor.execute(
                f"UPDATE contas SET status = 'pago', data_pagamento = (SELECT MAX(COALESCE(l.data_compra, "
                f"c.data_vencimento)) {_DE_LANCAMENTOS} AND substr(c.data_vencimento, 1, 7) = ?) WHERE id = ?",
                (superconta_id, competencia, conta_id))
        # D09 (E3): uma competência excluída que voltou a ter registro (fatura) é reativada.
        cursor.execute("DELETE FROM f1_competencias_excluidas WHERE superconta_id = ? AND competencia = ?",
                       (superconta_id, competencia))


def sincronizar(superconta_id):
    _executar(lambda cursor: _sincronizar(cursor, superconta_id))


@contextmanager
def _simulacao():
    conexao = db.conectar()
    conexao.isolation_level = None
    cursor = conexao.cursor()
    cursor.execute("BEGIN;")
    marca = _cursor_simulado.set(cursor)
    try:
        yield cursor
    finally:
        _cursor_simulado.reset(marca)
        cursor.execute("ROLLBACK;")
        conexao.close()

# ------------------------------------------------------------------
#  Consultas
# ------------------------------------------------------------------
def obter_superconta(superconta_id):
    linha = _ler(lambda cursor: cursor.execute(
        "SELECT usuario_id, nome, dia_vencimento, categoria_id, descricao, modalidade, competencia_inicial, "
        "competencia_final FROM f1_supercontas WHERE id = ?", (superconta_id,)).fetchone())
    if linha is None:
        raise SupercontaNaoEncontradaError()
    usuario_id, nome, dia, categoria_id, descricao, modalidade, inicial, final = linha
    padroes = _ler(lambda cursor: cursor.execute(
        "SELECT desde, dia_fechamento, fechamento_mes_anterior FROM f1_fechamento_padroes WHERE superconta_id = ? "
        "ORDER BY desde", (superconta_id,)).fetchall())
    return {"id": superconta_id, "usuario_id": usuario_id, "nome": nome, "dia_vencimento": dia,
            "categoria_id": categoria_id, "descricao": descricao, "modalidade": modalidade,
            "competencia_inicial": inicial, "competencia_final": final,
            # Sino 6.16 (AC02): histórico dos padrões de fechamento (dia None = período sem fechamento).
            "fechamento_padroes": [{"desde": desde, "dia": dia_f,
                                    "mes_anterior": None if mes is None else bool(mes)}
                                   for desde, dia_f, mes in padroes]}


# ------------------------------------------------------------------
#  E3 (26/11/2026): permanência da superconta entre competências (D01, D02, D08-D10)
#
#  A superconta existe de `competencia_inicial` até antes de `competencia_final` (vazia =
#  sem fim), menos as competências excluídas por "Somente este mês". Num mês do período sem
#  fatura, ela aparece com R$ 0,00 e "Sem compras" (linha montada na hora: nada é gravado,
#  nada entra em totais, indicadores ou gráficos). Qualquer fatura ou lançamento novo numa
#  competência excluída a reativa (D09, em `_sincronizar`).
# ------------------------------------------------------------------
def _periodo(cursor, superconta_id):
    """(inicial, final ou None, {competências excluídas})."""
    linha = cursor.execute("SELECT competencia_inicial, competencia_final FROM f1_supercontas WHERE id = ?",
                           (superconta_id,)).fetchone()
    if linha is None:
        raise SupercontaNaoEncontradaError()
    excluidas = {c for (c,) in cursor.execute(
        "SELECT competencia FROM f1_competencias_excluidas WHERE superconta_id = ?", (superconta_id,)).fetchall()}
    return linha[0], linha[1], excluidas


def _no_periodo(inicial, final, competencia):
    return competencia >= inicial and (final is None or competencia < final)


def periodo_da_superconta(superconta_id):
    """{inicial, final, ultima (a última competência ativa, ou None sem encerramento), excluidas}."""
    inicial, final, excluidas = _ler(lambda cursor: _periodo(cursor, superconta_id))
    return {"inicial": inicial, "final": final, "ultima": somar_meses(final, -1) if final else None,
            "excluidas": sorted(excluidas)}


def situacao_da_competencia(superconta_id, competencia):
    """"antes_do_inicio", "encerrada" (a partir da final), "excluida" ou "ativa"."""
    _validar_competencia(competencia)
    inicial, final, excluidas = _ler(lambda cursor: _periodo(cursor, superconta_id))
    if competencia < inicial:
        return "antes_do_inicio"
    if final is not None and competencia >= final:
        return "encerrada"
    return "excluida" if competencia in excluidas else "ativa"


def linhas_sem_fatura(usuario_id, competencia):
    """D02/D08: as supercontas do usuário ATIVAS em `competencia` (no período e não excluídas) e sem
    fatura nesse mês, como linhas de Início montadas na hora: valor 0, status "sem_compras", sem
    vencimento exibido (`data_vencimento` só ordena a lista) e `virtual` True. Nada é gravado."""
    _validar_competencia(competencia)

    def consulta(cursor):
        return cursor.execute(
            """
            SELECT s.id, s.nome, s.dia_vencimento, s.categoria_id, s.modalidade FROM f1_supercontas s
            WHERE s.usuario_id = ? AND s.competencia_inicial <= ?
              AND (s.competencia_final IS NULL OR ? < s.competencia_final)
              AND NOT EXISTS (SELECT 1 FROM f1_competencias_excluidas e
                              WHERE e.superconta_id = s.id AND e.competencia = ?)
              AND NOT EXISTS (SELECT 1 FROM f1_faturas f WHERE f.superconta_id = s.id AND f.competencia = ?)
            ORDER BY s.nome, s.id
            """, (usuario_id, competencia, competencia, competencia, competencia)).fetchall()

    return [{"id": None, "virtual": True, "superconta": True, "superconta_id": sid, "competencia": competencia,
             "nome": nome, "valor": 0.0, "status": "sem_compras", "categoria_id": categoria_id,
             "modalidade": modalidade, "serie_id": None, "data_vencimento": data_da_fatura(dia, competencia),
             "estimativa": False, "conciliacao_pendente": False, "pago_parcialmente": False,
             "valor_pendente": False, "total_pago": 0.0, "saldo": 0.0, "descricao": None}
            for sid, nome, dia, categoria_id, modalidade in _ler(consulta)]


def _exigir_no_periodo(cursor, superconta_id, competencias, sem_termino=False):
    """D10/permanência: nada antes da competência inicial; com encerramento, nada a partir da final
    (inclusive recorrência sem término, que passaria dela). ForaDoPeriodoError, sem gravar nada."""
    inicial, final, _ = _periodo(cursor, superconta_id)
    competencias = sorted(competencias)
    # Em crédito, um lançamento anterior recua a competência inicial (_sincronizar), como a F1 sempre
    # permitiu (compras e parcelas anteriores à primeira fatura); só a À Vista recusa (a inicial é escolhida
    # na criação e as compras ficam na competência, D06).
    modalidade = cursor.execute("SELECT modalidade FROM f1_supercontas WHERE id = ?", (superconta_id,)).fetchone()[0]
    if competencias and competencias[0] < inicial and modalidade == "avista":
        raise ForaDoPeriodoError(f"Esta superconta começa em {_nome_da_competencia(inicial)}: não há faturas "
                                 "antes disso.")
    if final is not None and (sem_termino or (competencias and competencias[-1] >= final)):
        raise ForaDoPeriodoError(
            f"Esta superconta foi encerrada a partir de {_nome_da_competencia(final)}. "
            + (f"Escolha um término até {_nome_da_competencia(somar_meses(final, -1))}." if sem_termino else
               f"Os lançamentos precisam ficar até {_nome_da_competencia(somar_meses(final, -1))}."))


def fatura_da_conta(conta_id):
    """(superconta_id, competencia) da fatura que é a linha `conta_id`, ou None."""
    return _ler(lambda cursor: cursor.execute(
        "SELECT superconta_id, competencia FROM f1_faturas WHERE conta_id = ?", (conta_id,)).fetchone())


def competencias_com_fatura(superconta_id):
    return [linha[0] for linha in _ler(lambda cursor: cursor.execute(
        "SELECT competencia FROM f1_faturas WHERE superconta_id = ? ORDER BY competencia",
        (superconta_id,)).fetchall())]


def obter_fatura(superconta_id, competencia):
    """
    Tudo o que os Detalhes da superconta mostram numa competência: totais,
    estimativa, conciliação, situação de pagamento (pelos pagamentos oficiais),
    parcelas futuras e os lançamentos do mês (compras primeiro, depois as
    despesas não detalhadas). `existe` é False quando o mês não tem fatura.
    """
    def consulta(cursor):
        _, nome, dia = _dados_superconta(cursor, superconta_id)
        categoria_id, descricao, modalidade = cursor.execute(
            "SELECT categoria_id, descricao, modalidade FROM f1_supercontas WHERE id = ?", (superconta_id,)).fetchone()
        futuras = cursor.execute(
            f"SELECT COUNT(*), COALESCE(SUM(c.valor), 0), COUNT(DISTINCT c.serie_id) {_DE_LANCAMENTOS} "
            f"AND {_PARCELADA} AND substr(c.data_vencimento, 1, 7) > ?", (superconta_id, competencia)).fetchone()
        fatura = cursor.execute(
            """
            SELECT ff.conta_id, ff.total_informado, c.valor, c.status, c.data_pagamento, c.data_vencimento
            FROM f1_faturas ff JOIN contas c ON c.id = ff.conta_id
            WHERE ff.superconta_id = ? AND ff.competencia = ?
            """,
            (superconta_id, competencia),
        ).fetchone()
        lancamentos = [_lancamento(l) for l in cursor.execute(
            f"SELECT {_COLUNAS_LANCAMENTO} {_DE_LANCAMENTOS} AND substr(c.data_vencimento, 1, 7) = ? "
            "ORDER BY COALESCE(l.nao_detalhado, ls.nao_detalhado), c.id",
            (superconta_id, competencia)).fetchall()]
        pago = _pago_centavos(cursor, fatura[0]) if fatura is not None else 0
        return nome, dia, categoria_id, descricao, futuras, fatura, lancamentos, pago, modalidade

    nome, dia, categoria_id, descricao, futuras, fatura, lancamentos, pago, modalidade = _ler(consulta)
    detalhado = sum(_centavos(l["valor"]) for l in lancamentos if not l["nao_detalhado"])
    despesas_nao_detalhadas = sum(_centavos(l["valor"]) for l in lancamentos if l["nao_detalhado"])
    total_lancamentos = detalhado + despesas_nao_detalhadas
    if fatura is None:
        conta_id, informado, status, data_pagamento = None, None, "pendente", None
        data_vencimento = data_da_fatura(dia, competencia)
        total = total_lancamentos
    else:
        conta_id, informado, valor, status, data_pagamento, data_vencimento = fatura
        total = _centavos(valor)
    em_aberto = status != "pago"
    if fatura is None:
        # E3 (D02): mês sem fatura = "Sem compras" (nunca pendente nem atrasado). `data_vencimento` continua
        # a prevista (contexto do formulário de compra), mas a tela não a mostra como vencimento.
        status = "sem_compras"
    elif status == "pendente" and data_vencimento < db.date.today().isoformat():
        status = "atrasado"
    estimativa = informado is None
    excedente = 0 if estimativa else max(0, total_lancamentos - _centavos(informado))
    # ✓ (decisão 3, B3): só com a fatura INTEGRALMENTE quitada -- paga pelos
    # pagamentos oficiais e sem lançamentos acima do total (com excedente, o
    # pago não cobre todas as compras). Sinalização calculada, nunca gravada.
    # Etapa 1C (Obs. 15): compras recorrentes variáveis ainda sem valor ("Valor pendente", nunca R$ 0,00).
    # Elas contam 0 no total (F1-04/F1-05), mas a fatura não está integralmente quitada enquanto houver.
    compras_pendentes = [{"id": l["id"], "nome": l["nome"]} for l in lancamentos if l["valor_pendente"]]
    quitada = fatura is not None and not em_aberto and excedente == 0 and not compras_pendentes
    for lancamento in lancamentos:
        if lancamento["serie_id"] is not None:
            lancamento.setdefault("parcela", db.obter_parcela(lancamento["serie_id"], lancamento["id"]))
        lancamento["quitada"] = quitada
        _herdar_categoria(lancamento, categoria_id)
    recorrentes = recorrencias_futuras(superconta_id, competencia)
    com_termino = [r for r in recorrentes if r["termino"] is not None]
    sem_termino = [r for r in recorrentes if r["termino"] is None]
    return {
        "superconta_id": superconta_id, "nome": nome, "dia_vencimento": dia, "descricao": descricao,
        "modalidade": modalidade, "competencia": competencia, "existe": fatura is not None, "sem_compras": fatura is None, "conta_id": conta_id,
        "data_vencimento": data_vencimento, "status": status, "data_pagamento": data_pagamento,
        "total_informado": informado, "estimativa": estimativa,
        "total": _reais(total), "detalhado": _reais(detalhado),
        "despesas_nao_detalhadas": _reais(despesas_nao_detalhadas),
        # Com excedente, nada fica "não detalhado": o excesso aparece só em
        # `excedente`, nunca como valor negativo.
        "nao_detalhado": _reais(despesas_nao_detalhadas if estimativa else max(0, total - detalhado)),
        "residuo": _reais(0 if estimativa else max(0, total - total_lancamentos)),
        "total_lancamentos": _reais(total_lancamentos), "excedente": _reais(excedente),
        "pendente_conciliacao": excedente > 0,
        "compras_com_valor_pendente": compras_pendentes,
        # Pagamentos oficiais (só leitura aqui): total pago e saldo da fatura.
        "total_pago": _reais(pago), "saldo_devedor": _reais(max(0, total - pago)) if fatura is not None else _reais(total),
        # Exclusão integral da parcelada (10/12/2026): pago acima do total, só calculado (nunca gravado).
        "pago_acima_do_total": _reais(max(0, pago - total)) if fatura is not None else 0.0,
        # Sino 6.16: fechamento desta competência ({"data", "origem", "fechada"}; só crédito).
        "fechamento": fechamento_da_competencia(superconta_id, competencia),
        "pago_parcialmente": em_aberto and pago > 0, "quitada": quitada,
        "categoria_id": categoria_id,
        # Parcelas de compras parceladas em faturas DEPOIS desta.
        "parcelas_futuras": futuras[0],
        "valor_parcelas_futuras": _reais(_centavos(futuras[1])),
        "compras_com_parcelas_futuras": futuras[2],
        # Recorrências (mensais/anuais, não parceladas) com ocorrências DEPOIS
        # desta fatura. Com término: total definido (todas já existem no banco).
        # Sem término: só o valor por ocorrência -- nunca um total.
        "recorrencias_com_termino": len(com_termino),
        "ocorrencias_futuras_com_termino": sum(r["ocorrencias"] for r in com_termino),
        "valor_recorrencias_com_termino": _reais(sum(_centavos(r["total"]) for r in com_termino)),
        "recorrencias_sem_termino": len(sem_termino),
        "valor_mensal_sem_termino": _reais(sum(_centavos(r["valor_proxima"]) for r in sem_termino
                                               if r["tipo"] == "mensal")),
        "valor_anual_sem_termino": _reais(sum(_centavos(r["valor_proxima"]) for r in sem_termino
                                              if r["tipo"] == "anual")),
        "lancamentos": lancamentos,
    }


def obter_lancamento(conta_id):
    linha = _ler(lambda cursor: cursor.execute(
        f"SELECT {_COLUNAS_LANCAMENTO} FROM contas c"
        " LEFT JOIN f1_lancamentos l ON l.conta_id = c.id"
        " LEFT JOIN f1_lancamentos_series ls ON ls.serie_id = c.serie_id"
        " LEFT JOIN series_recorrencia sr ON sr.id = c.serie_id"
        " LEFT JOIN parcelamentos pc ON pc.serie_id = c.serie_id"
        " WHERE c.id = ? AND COALESCE(l.superconta_id, ls.superconta_id) IS NOT NULL",
        (conta_id,)).fetchone())
    if linha is None:
        raise LancamentoNaoEncontradoError()
    lancamento = _lancamento(linha)
    _herdar_categoria(lancamento, obter_superconta(lancamento["superconta_id"])["categoria_id"])
    if lancamento["serie_id"] is not None and "parcela" not in lancamento:
        lancamento["parcela"] = db.obter_parcela(lancamento["serie_id"], conta_id)
    if lancamento["tipo"] == "parcelada":
        valores = [v for (v,) in _ler(lambda cursor: cursor.execute(
            "SELECT valor FROM contas WHERE serie_id = ? ORDER BY posicao", (lancamento["serie_id"],)).fetchall())]
        lancamento["valor_total"] = _reais(sum(_centavos(v) for v in valores))
        lancamento["parcelas"] = lancamento["parcela"][1]
        lancamento["parcelas_restantes"] = len(valores)
    return lancamento

def parcelas_futuras(superconta_id, competencia):
    """Parcelas de compras parceladas depois de `competencia`:
    [{competencia, nome, parcela, valor, nao_detalhado, serie_id}]."""
    linhas = _ler(lambda cursor: cursor.execute(
        f"SELECT {_COLUNAS_LANCAMENTO} {_DE_LANCAMENTOS} AND {_PARCELADA} "
        "AND substr(c.data_vencimento, 1, 7) > ? ORDER BY c.data_vencimento, c.id",
        (superconta_id, competencia)).fetchall())
    resultado = []
    for linha in linhas:
        l = _lancamento(linha)
        resultado.append({"competencia": l["competencia"], "nome": l["nome"], "valor": l["valor"],
                          "parcela": l["parcela"], "nao_detalhado": l["nao_detalhado"],
                          "serie_id": l["serie_id"]})
    return resultado


def compras_futuras(superconta_id, competencia):
    """
    Janela "Compras futuras" (06/11): uma entrada por compra (série) com parcela
    ou ocorrência DEPOIS de `competencia` -- a fatura visualizada, nunca a data
    de hoje. Só junta o que `parcelas_futuras` e `recorrencias_futuras` já leem
    (nada é gerado, gravado ou somado): o valor é o da PRÓXIMA parcela ou
    ocorrência, nunca um total. [{serie_id, nome, tipo ("parcelada" | "mensal" |
    "anual"), termino, proxima_competencia, valor_proximo, parcela (posição,
    total) ou None, nao_detalhado}], ordenada pela próxima competência e nome.
    A quantidade é a mesma de obter_fatura: compras_com_parcelas_futuras +
    recorrencias_com_termino + recorrencias_sem_termino.
    """
    compras = {}
    for p in parcelas_futuras(superconta_id, competencia):  # já em ordem de vencimento
        if p["serie_id"] not in compras:
            compras[p["serie_id"]] = {
                "serie_id": p["serie_id"], "nome": p["nome"], "tipo": "parcelada", "termino": None,
                "proxima_competencia": p["competencia"], "valor_proximo": p["valor"], "parcela": p["parcela"],
                "nao_detalhado": p["nao_detalhado"], "pendente": False}
    for r in recorrencias_futuras(superconta_id, competencia):
        compras[r["serie_id"]] = {
            "serie_id": r["serie_id"], "nome": r["nome"], "tipo": r["tipo"], "termino": r["termino"],
            "proxima_competencia": r["proxima_competencia"], "valor_proximo": r["valor_proxima"], "parcela": None,
            "nao_detalhado": r["nao_detalhado"], "pendente": r["proxima_pendente"]}
    def ordem_do_nome(nome):  # "Água" junto de "Academia", não depois de "Z"
        return "".join(ch for ch in unicodedata.normalize("NFD", nome.casefold()) if not unicodedata.combining(ch))

    return sorted(compras.values(), key=lambda c: (c["proxima_competencia"], ordem_do_nome(c["nome"]), c["serie_id"]))


def recorrencias_futuras(superconta_id, competencia):
    """
    Compras recorrentes (mensais e anuais; parceladas ficam em
    `parcelas_futuras`) com ocorrências em faturas DEPOIS de `competencia`,
    uma entrada por série: [{serie_id, nome, tipo, termino, nao_detalhado,
    proxima_competencia, valor_proxima, ocorrencias, total}].

    Só lê o que já existe; não gera ocorrências nem cria obrigações:
      * com término: o Sino gera a série inteira na criação, então
        `ocorrencias` e `total` são as ocorrências restantes de fato;
      * sem término: o banco só tem o horizonte gerado até agora, que não é
        um número definitivo (mesma regra de `db.obter_parcela`):
        `ocorrencias` e `total` ficam None; vale só `valor_proxima`.
    """
    linhas = _ler(lambda cursor: cursor.execute(
        f"SELECT {_COLUNAS_LANCAMENTO} {_DE_LANCAMENTOS} AND c.serie_id IS NOT NULL "
        f"AND NOT {_PARCELADA} AND substr(c.data_vencimento, 1, 7) > ? "
        "ORDER BY c.data_vencimento, c.id", (superconta_id, competencia)).fetchall())
    series = {}
    for linha in linhas:
        l = _lancamento(linha)
        r = series.get(l["serie_id"])
        if r is None:
            r = series[l["serie_id"]] = {
                "serie_id": l["serie_id"], "nome": l["nome"], "tipo": l["tipo"], "termino": l["data_termino"],
                "nao_detalhado": l["nao_detalhado"], "proxima_competencia": l["competencia"],
                "valor_proxima": l["valor"], "proxima_pendente": l["valor_pendente"],  # Etapa 1C (Obs. 15)
                "ocorrencias": 0, "centavos": 0}
        r["ocorrencias"] += 1
        r["centavos"] += _centavos(l["valor"])
    resultado = []
    for r in series.values():
        centavos = r.pop("centavos")
        if r["termino"] is None:
            r["ocorrencias"], r["total"] = None, None
        else:
            r["total"] = _reais(centavos)
        resultado.append(r)
    return resultado


def proximas_faturas(superconta_id, competencia, quantidade=3):
    """As `quantidade` faturas existentes depois de `competencia`:
    [{competencia, total, estimativa, status, pendente_conciliacao}]."""
    competencias = [c for c in competencias_com_fatura(superconta_id) if c > competencia][:quantidade]
    resultado = []
    for comp in competencias:
        f = obter_fatura(superconta_id, comp)
        resultado.append({"competencia": comp, "total": f["total"], "estimativa": f["estimativa"],
                          "status": f["status"], "pendente_conciliacao": f["pendente_conciliacao"]})
    return resultado


def resumo_por_competencia(superconta_id):
    """{competência: {lancamentos (centavos), qtd, informado, pago}} -- base de `simular`."""
    def consulta(cursor):
        if cursor.execute("SELECT 1 FROM f1_supercontas WHERE id = ?", (superconta_id,)).fetchone() is None:
            return {}
        resumo = {comp: {"lancamentos": _centavos(total), "qtd": qtd, "informado": None, "pago": False}
                  for comp, (total, qtd) in _lancamentos_por_competencia(cursor, superconta_id).items()}
        for comp, informado, status in cursor.execute(
                "SELECT ff.competencia, ff.total_informado, c.status FROM f1_faturas ff "
                "JOIN contas c ON c.id = ff.conta_id WHERE ff.superconta_id = ?", (superconta_id,)).fetchall():
            item = resumo.setdefault(comp, {"lancamentos": 0, "qtd": 0, "informado": None, "pago": False})
            item["informado"] = None if informado is None else _centavos(informado)
            item["pago"] = status == "pago"
        return resumo
    return _ler(consulta)


def _excedente(item):
    if item is None or item["informado"] is None:
        return 0
    return max(0, item["lancamentos"] - item["informado"])


def efeitos(antes, depois):
    """Faturas que uma operação muda: [{competencia, antes, depois (lançamentos),
    informado, informado_antes, pago, excedente_antes, excedente_depois,
    removidas, novas}] (valores em reais), em ordem de competência."""
    vazio = {"lancamentos": 0, "qtd": 0, "informado": None, "pago": False}
    resultado = []
    for competencia in sorted(set(antes) | set(depois)):
        a, d = antes.get(competencia, vazio), depois.get(competencia, vazio)
        if (a["lancamentos"], a["qtd"], a["informado"]) == (d["lancamentos"], d["qtd"], d["informado"]):
            continue
        resultado.append({
            "competencia": competencia, "antes": _reais(a["lancamentos"]), "depois": _reais(d["lancamentos"]),
            "informado": None if d["informado"] is None else _reais(d["informado"]),
            "informado_antes": None if a["informado"] is None else _reais(a["informado"]),
            "pago": a["pago"] or d["pago"],
            "excedente_antes": _reais(_excedente(antes.get(competencia))),
            "excedente_depois": _reais(_excedente(depois.get(competencia))),
            "removidas": max(0, a["qtd"] - d["qtd"]), "novas": max(0, d["qtd"] - a["qtd"]),
        })
    return resultado


def simular(superconta_id, operacao):
    """
    Aplica `operacao()` (funções públicas deste módulo) numa transação que é
    SEMPRE desfeita e devolve efeitos(antes, depois). Nada é gravado nem copiado.
    Erros da operação chegam a quem chamou.
    """
    with _simulacao():
        antes = resumo_por_competencia(superconta_id)
        operacao()
        return efeitos(antes, resumo_por_competencia(superconta_id))

def faturas_pendentes_de_conciliacao(usuario_id, inicio, fim):
    """Faturas do usuário com vencimento entre `inicio` e `fim` (ISO) e
    lançamentos acima do total informado: [{superconta_id, nome, competencia,
    total_informado, lancamentos, excedente}], em ordem de competência e nome."""
    def consulta(cursor):
        faturas = cursor.execute(
            """
            SELECT ff.superconta_id, s.nome, ff.competencia, ff.total_informado
            FROM f1_faturas ff JOIN f1_supercontas s ON s.id = ff.superconta_id JOIN contas c ON c.id = ff.conta_id
            WHERE s.usuario_id = ? AND ff.total_informado IS NOT NULL AND c.data_vencimento BETWEEN ? AND ?
            ORDER BY ff.competencia, s.nome
            """,
            (usuario_id, inicio, fim),
        ).fetchall()
        pendentes = []
        for superconta_id, nome, competencia, informado in faturas:
            lancamentos = _centavos(_total_de_lancamentos(cursor, superconta_id, competencia))
            if lancamentos > _centavos(informado):
                pendentes.append({"superconta_id": superconta_id, "nome": nome, "competencia": competencia,
                                  "total_informado": informado, "lancamentos": _reais(lancamentos),
                                  "excedente": _reais(lancamentos - _centavos(informado))})
        return pendentes

    return _ler(consulta)


# ------------------------------------------------------------------
#  Superconta e faturas
# ------------------------------------------------------------------
def criar_superconta(usuario_id, nome, total, data_vencimento, *, descricao=None, data_fechamento=None):
    """Superconta + a primeira fatura (competência do vencimento) com o valor
    inicial informado, que começa todo não detalhado. Sem recorrência própria.
    E2 (D03): a categoria não é escolhida -- é a padrão da modalidade (crédito:
    "Cartão de crédito", criada se faltar), herdada pelas compras sem categoria
    própria e pelo restante não detalhado nos gráficos.
    Sino 6.16: `data_fechamento` (ISO, opcional) é o fechamento desta primeira fatura -- depois do
    vencimento anterior e antes do dela -- e define o primeiro padrão do histórico (dia e mês) a partir
    dela."""
    _validar_nome(nome, "Digite um nome para a superconta.")
    descricao = limites.normalizar_descricao(descricao)
    db._validar_textos_conta(nome, descricao)
    total = _validar_valor(total)
    _validar_data(data_vencimento, "Informe a data de vencimento da fatura.")
    dia = int(data_vencimento[8:10])

    def operacao(cursor):
        # v13 (E1): a competência inicial é a da primeira fatura (modalidade: crédito, o padrão).
        categoria_id = db.categoria_da_modalidade_no_cursor(cursor, usuario_id, "credito")
        cursor.execute(
            "INSERT INTO f1_supercontas (usuario_id, nome, dia_vencimento, categoria_id, descricao, "
            "competencia_inicial) VALUES (?, ?, ?, ?, ?, ?)",
            (usuario_id, nome, dia, categoria_id, descricao, competencia_de(data_vencimento)))
        superconta_id = cursor.lastrowid
        if data_fechamento is not None:
            dia_fechamento, mes_anterior = _validar_fechamento(
                cursor, superconta_id, competencia_de(data_vencimento), data_fechamento, data_vencimento)
            cursor.execute("INSERT INTO f1_fechamento_padroes (superconta_id, desde, dia_fechamento, "
                           "fechamento_mes_anterior) VALUES (?, ?, ?, ?)",
                           (superconta_id, competencia_de(data_vencimento), dia_fechamento, mes_anterior))
        _criar_fatura(cursor, superconta_id, competencia_de(data_vencimento), total)
        _sincronizar(cursor, superconta_id)
        _conferir_calendario(cursor, superconta_id)
        return superconta_id

    return _executar(operacao)


# ------------------------------------------------------------------
#  E4 (26/11/2026): Superconta À Vista -- camada de dados
#
#  Agrupadora de compras já pagas: o total do mês é sempre a soma das compras;
#  a fatura do mês (linha de Início) e as compras ficam com status 'pago', sem
#  nenhum registro em pp_pagamentos (P09); sem vencimento exibido (dia técnico 31
#  = último dia do mês, só para a competência e a ordem), sem total informado,
#  compras não detalhadas, parceladas ou recorrentes. Cada compra: nome, valor,
#  data (dentro da competência e nunca futura, D06), forma de pagamento (Débito,
#  Pix, Dinheiro, obrigatória, D05), categoria própria opcional (a herdada é
#  "Compras à vista", D03) e descrição. Excluir uma compra é definitivo e só
#  recalcula o total (D07); sem compras, o mês fica "Sem compras" (E3).
# ------------------------------------------------------------------
DIA_TECNICO_AVISTA = 31
FORMAS_PAGAMENTO = db.FORMAS_PAGAMENTO  # ("debito", "pix", "dinheiro")
NOMES_FORMAS_PAGAMENTO = {"debito": "Débito", "pix": "Pix", "dinheiro": "Dinheiro"}
FORMA_PAGAMENTO_INICIAL = "debito"  # D05: Débito já vem escolhido na tela


def _validar_forma_pagamento(forma):
    if forma not in FORMAS_PAGAMENTO:
        raise ValorInvalidoError("Escolha a forma de pagamento: Débito, Pix ou Dinheiro.")


def _validar_data_da_compra_avista(data_compra, competencia):
    """D06: obrigatória, dentro da competência e nunca futura."""
    if not data_compra:
        raise ValorInvalidoError("Informe a data da compra.")
    _validar_data_da_compra(data_compra)
    if competencia_de(data_compra) != competencia:
        raise ValorInvalidoError(f"A data da compra precisa estar em {_nome_da_competencia(competencia)}.")


def _exigir_avista(cursor, superconta_id):
    if _modalidade(cursor, superconta_id) != "avista":
        raise OperacaoNaoDisponivelNaAvistaError("Esta ação é só da superconta à vista.")


def criar_superconta_avista(usuario_id, nome, competencia_inicial, *, descricao=None):
    """Superconta à vista: nome, competência inicial (AAAA-MM) e descrição. Categoria "Compras à vista"
    (criada se faltar, D03). Nenhuma fatura é criada: o mês fica "Sem compras" até a primeira compra."""
    _validar_nome(nome, "Digite um nome para a superconta.")
    _validar_competencia(competencia_inicial)
    descricao = limites.normalizar_descricao(descricao)
    db._validar_textos_conta(nome, descricao)

    def operacao(cursor):
        categoria_id = db.categoria_da_modalidade_no_cursor(cursor, usuario_id, "avista")
        cursor.execute(
            "INSERT INTO f1_supercontas (usuario_id, nome, dia_vencimento, categoria_id, descricao, modalidade, "
            "competencia_inicial) VALUES (?, ?, ?, ?, ?, 'avista', ?)",
            (usuario_id, nome, DIA_TECNICO_AVISTA, categoria_id, descricao, competencia_inicial))
        return cursor.lastrowid

    return _executar(operacao)


def adicionar_compra_avista(superconta_id, competencia, nome, valor, data_compra, forma_pagamento,
                            categoria_id=None, descricao=None):
    """Compra à vista na `competencia` (a aberta nos Detalhes). Devolve o id da compra. Numa transação: a
    compra, a fatura do mês (criada se faltar, paga) e o total."""
    _validar_competencia(competencia)
    _validar_nome(nome, "Digite um nome para a compra.")
    valor = _validar_valor(valor)
    _validar_data_da_compra_avista(data_compra, competencia)
    _validar_forma_pagamento(forma_pagamento)
    descricao = limites.normalizar_descricao(descricao)
    db._validar_textos_conta(nome, descricao)

    def operacao(cursor):
        usuario_id, _, dia = _dados_superconta(cursor, superconta_id)
        _exigir_avista(cursor, superconta_id)
        _exigir_no_periodo(cursor, superconta_id, [competencia])
        cursor.execute(
            "INSERT INTO contas (usuario_id, categoria_id, nome, valor, data_vencimento, status, data_pagamento, "
            "descricao) VALUES (?, ?, ?, ?, ?, 'pago', ?, ?)",
            (usuario_id, categoria_id, nome, valor, data_da_fatura(dia, competencia), data_compra, descricao))
        conta_id = cursor.lastrowid
        cursor.execute("INSERT INTO f1_lancamentos (conta_id, superconta_id, nao_detalhado, data_compra, "
                       "forma_pagamento) VALUES (?, ?, 0, ?, ?)",
                       (conta_id, superconta_id, data_compra, forma_pagamento))
        _sincronizar(cursor, superconta_id)
        return conta_id

    return _executar(operacao)


def editar_compra_avista(conta_id, nome, valor, data_compra, forma_pagamento, categoria_id=None, descricao=None):
    """Editar compra à vista: nome, valor, data (dentro da mesma competência, D06), forma de pagamento,
    categoria e descrição. A compra não muda de mês nem de superconta."""
    _validar_nome(nome, "Digite um nome para a compra.")
    valor = _validar_valor(valor)
    _validar_forma_pagamento(forma_pagamento)
    descricao = limites.normalizar_descricao(descricao)
    db._validar_textos_conta(nome, descricao)
    lancamento = obter_lancamento(conta_id)
    _validar_data_da_compra_avista(data_compra, lancamento["competencia"])

    def operacao(cursor):
        _exigir_avista(cursor, lancamento["superconta_id"])
        cursor.execute("UPDATE contas SET nome = ?, valor = ?, categoria_id = ?, descricao = ?, data_pagamento = ? "
                       "WHERE id = ?",
                       (nome, valor, categoria_id, descricao, data_compra, conta_id))
        cursor.execute("UPDATE f1_lancamentos SET data_compra = ?, forma_pagamento = ? WHERE conta_id = ?",
                       (data_compra, forma_pagamento, conta_id))
        _sincronizar(cursor, lancamento["superconta_id"])

    _executar(operacao)


def _definir_total(cursor, superconta_id, competencia, total):
    _dados_superconta(cursor, superconta_id)
    _exigir_credito(cursor, superconta_id)  # E4: na À Vista o total é sempre a soma das compras
    _exigir_no_periodo(cursor, superconta_id, [competencia])  # E3
    lancamentos = _total_de_lancamentos(cursor, superconta_id, competencia)
    if _centavos(total) < _centavos(lancamentos):
        raise TotalMenorQueLancamentosError(_reais(_centavos(lancamentos)))
    fatura = _fatura(cursor, superconta_id, competencia)
    if fatura is None:
        _criar_fatura(cursor, superconta_id, competencia, total)
    else:
        cursor.execute("UPDATE f1_faturas SET total_informado = ? WHERE conta_id = ?", (total, fatura[0]))
    _sincronizar(cursor, superconta_id)


def _mudar_vencimento(cursor, superconta_id, competencia, data_vencimento):
    """Decisão 5: o novo dia vale para a competência escolhida e as seguintes
    SEM registros de pagamento (e para as faturas criadas depois); as que têm
    pagamentos e as anteriores mantêm o vencimento que tinham."""
    _exigir_credito(cursor, superconta_id)  # E4: a À Vista não tem vencimento
    _validar_data(data_vencimento, "Informe a data de vencimento da fatura.")
    if competencia_de(data_vencimento) != competencia:
        raise VencimentoForaDaCompetenciaError()
    dia = int(data_vencimento[8:10])
    cursor.execute("UPDATE f1_supercontas SET dia_vencimento = ? WHERE id = ?", (dia, superconta_id))
    for conta_id, comp in cursor.execute(
            "SELECT conta_id, competencia FROM f1_faturas WHERE superconta_id = ? AND competencia >= ?",
            (superconta_id, competencia)).fetchall():
        if not _tem_registros_de_pagamento(cursor, conta_id):
            cursor.execute("UPDATE contas SET data_vencimento = ? WHERE id = ?", (data_da_fatura(dia, comp), conta_id))
            # Sino 6.16: o fechamento calculado pelo padrão acompanha o novo vencimento (é calculado, não
            # gravado); os ajustes individuais ficam e são conferidos no fim da edição (_conferir_calendario).


def editar_superconta(superconta_id, competencia, nome, *, descricao=None, total=None, data_vencimento=None,
                      data_fechamento=_SEM_MUDANCA_NO_FECHAMENTO, escopo_fechamento="em_diante"):
    """
    Editar superconta (decisão 5), numa transação só:
      * nome e descrição: a superconta toda (todas as competências); a
        categoria não se edita (E2, D03: é a padrão da modalidade);
      * `total`: só a fatura de `competencia` (nunca abaixo dos lançamentos nem
        do já pago); `None` = não alterar;
      * `data_vencimento` (ISO, no mês de `competencia`): ver _mudar_vencimento;
        `None` = não alterar.
      * Sino 6.16: `data_fechamento` (ISO, ou None para remover) com `escopo_fechamento` "somente" (ajuste
        desta fatura) ou "em_diante" (novo padrão a partir dela): ver _aplicar_fechamento; omitido = não
        alterar. Vencimento e fechamento são conferidos juntos depois das duas mudanças.
    Retorna {"fechamento": o resultado de _aplicar_fechamento, ou None sem mudança no fechamento}.
    Não existe conversão de superconta em conta comum.
    """
    _validar_competencia(competencia)
    _validar_nome(nome, "Digite um nome para a superconta.")
    descricao = limites.normalizar_descricao(descricao)
    db._validar_textos_conta(nome, descricao)
    if total is not None:
        total = _validar_valor(total)

    def operacao(cursor):
        _dados_superconta(cursor, superconta_id)
        cursor.execute("UPDATE f1_supercontas SET nome = ?, descricao = ? WHERE id = ?",
                       (nome, descricao, superconta_id))
        if data_vencimento is not None:
            _mudar_vencimento(cursor, superconta_id, competencia, data_vencimento)
        resultado = None
        if data_fechamento is not _SEM_MUDANCA_NO_FECHAMENTO:
            resultado = _aplicar_fechamento(cursor, superconta_id, competencia, data_fechamento, escopo_fechamento)
        if total is not None:
            _definir_total(cursor, superconta_id, competencia, total)
        _sincronizar(cursor, superconta_id)
        if data_vencimento is not None or data_fechamento is not _SEM_MUDANCA_NO_FECHAMENTO:
            _conferir_calendario(cursor, superconta_id, competencia)
        return {"fechamento": resultado}

    return _executar(operacao)


def definir_total(superconta_id, competencia, total):
    """Total informado da fatura (cria a fatura do mês, se faltar). Nunca abaixo
    dos lançamentos nem do já pago."""
    _validar_competencia(competencia)
    total = _validar_valor(total)
    _executar(lambda cursor: _definir_total(cursor, superconta_id, competencia, total))


def remover_total(superconta_id, competencia):
    """Volta a fatura para a estimativa (só sem pagamentos ativos e conciliada)."""
    def operacao(cursor):
        _exigir_credito(cursor, superconta_id)
        fatura = _fatura(cursor, superconta_id, competencia)
        if fatura is None:
            raise FaturaNaoEncontradaError()
        if _pago_centavos(cursor, fatura[0]) > 0 or fatura[2] == "pago":
            raise FaturaComPagamentosError()
        _exigir_conciliada(cursor, superconta_id, competencia, fatura[1])
        cursor.execute("UPDATE f1_faturas SET total_informado = NULL WHERE conta_id = ?", (fatura[0],))
        _sincronizar(cursor, superconta_id)

    _executar(operacao)




def definir_nao_detalhado(superconta_id, competencia, valor):
    """AJUSTAR o valor de "+ <nome>" nesta fatura: o total passa a ser
    detalhado + valor (é uma alteração do total, não um detalhamento: para
    detalhar parte do valor que já está no total, registra-se uma compra, e o
    total não muda). Recusado com conciliação pendente (decisão 9).
    Desde o refinamento do fluxo de compras (03/11), a tela não oferece mais
    este ajuste: o total muda só em Editar superconta e em Adicionar compra (D4,
    13/11/2026: a confirmação "Acrescentar" de Detalhar compra saiu)."""
    _validar_competencia(competencia)
    valor = _validar_valor(valor, aceita_zero=True)

    def operacao(cursor):
        _dados_superconta(cursor, superconta_id)
        _exigir_credito(cursor, superconta_id)
        detalhado = despesas = 0
        for nao_detalhado, total in cursor.execute(
                f"SELECT COALESCE(l.nao_detalhado, ls.nao_detalhado), SUM(c.valor) {_DE_LANCAMENTOS} "
                "AND substr(c.data_vencimento, 1, 7) = ? GROUP BY 1", (superconta_id, competencia)).fetchall():
            if nao_detalhado:
                despesas = _centavos(total)
            else:
                detalhado = _centavos(total)
        _exigir_no_periodo(cursor, superconta_id, [competencia])  # E3
        if _centavos(valor) < despesas:
            raise NaoDetalhadoMenorQueDespesasError(_reais(despesas))
        novo_total = _reais(detalhado + _centavos(valor))
        if novo_total <= 0:
            raise ValorInvalidoError("O total da fatura precisa ser maior que zero.")
        fatura = _fatura(cursor, superconta_id, competencia)
        if fatura is not None:
            # Decisão 9: a conciliação só se resolve pelas escolhas explícitas
            # (acrescentar a diferença ou rever as compras). Ajustar o valor não
            # detalhado elevaria o total sem que o usuário escolhesse isso.
            _exigir_conciliada(cursor, superconta_id, competencia, fatura[1])
        if fatura is None:
            _criar_fatura(cursor, superconta_id, competencia, novo_total)
        else:
            cursor.execute("UPDATE f1_faturas SET total_informado = ? WHERE conta_id = ?", (novo_total, fatura[0]))
        _sincronizar(cursor, superconta_id)
        return novo_total

    return _executar(operacao)


# ------------------------------------------------------------------
#  Pagamentos da fatura (B3): só o mecanismo oficial da Sino 6.10
# ------------------------------------------------------------------
#  A fatura é uma conta como as outras para `pagamentos.py`: registro, "Marcar
#  como paga" (só o saldo), estorno, correção e exclusão de estornado são as
#  funções oficiais, chamadas com o `conta_id` da fatura. Aqui só entram as
#  regras da F1 que vêm ANTES de pagar: a fatura precisa existir e não pode
#  estar pendente de conciliação (decisão 9). Corrigir ou desfazer pagamentos
#  já registrados não é bloqueado pela conciliação.
def conta_da_fatura(superconta_id, competencia):
    """conta_id da fatura (para as funções oficiais de pagamento); recusa mês sem fatura."""
    conta_id = fatura_da_competencia(superconta_id, competencia)
    if conta_id is None:
        raise FaturaNaoEncontradaError()
    return conta_id


def _compras_com_valor_pendente(cursor, superconta_id, competencia):
    """Etapa 1C (Obs. 15): [(conta_id, nome)] das compras da fatura com "Valor pendente"."""
    return cursor.execute(
        f"SELECT c.id, c.nome {_DE_LANCAMENTOS} AND substr(c.data_vencimento, 1, 7) = ? "
        "AND c.id IN (SELECT conta_id FROM ocorrencias_valor_pendente) ORDER BY c.id",
        (superconta_id, competencia)).fetchall()


def quantidade_com_valor_pendente(superconta_id, competencia):
    """Quantas compras da fatura estão com "Valor pendente" (D2: indicação discreta em Início)."""
    return len(_ler(lambda cursor: _compras_com_valor_pendente(cursor, superconta_id, competencia)))


def _exigir_pagavel(superconta_id, competencia, valor_centavos=None):
    """conta_id da fatura, se ela pode receber o pagamento (`valor_centavos` None = "Marcar como paga", a
    quitação do saldo; senão, um pagamento parcial -- as demais recusas são as oficiais de `pagamentos.py`):
      * D4 (7.3/7.5): com compras acima do total informado, nenhuma quitação integral -- nem o "Marcar
        como paga", nem o parcial que complete o saldo; o parcial menor que o saldo é aceito;
      * D1: com compras de "Valor pendente", o saldo CONHECIDO pode ser pago (inteiro ou em partes, até o
        saldo); só a fatura cujo total conhecido não deixa saldo a pagar é recusada (nada de R$ 0,00)."""
    def consulta(cursor):
        _exigir_credito(cursor, superconta_id)  # E4: a fatura à vista já é paga pelas compras
        fatura = _fatura(cursor, superconta_id, competencia)
        if fatura is None:
            raise FaturaNaoEncontradaError()
        valor = cursor.execute("SELECT valor FROM contas WHERE id = ?", (fatura[0],)).fetchone()[0]
        saldo = _centavos(valor) - _pago_centavos(cursor, fatura[0])
        parcial = isinstance(valor_centavos, int) and not isinstance(valor_centavos, bool)
        if fatura[1] is not None:
            excedente = _centavos(_total_de_lancamentos(cursor, superconta_id, competencia)) - _centavos(fatura[1])
            if excedente > 0 and (valor_centavos is None or (parcial and valor_centavos >= saldo)):
                raise FaturaPendenteDeConciliacaoError(_reais(excedente), parcial=valor_centavos is not None)
        pendentes = _compras_com_valor_pendente(cursor, superconta_id, competencia)
        if pendentes and saldo <= 0 and fatura[2] != "pago":
            raise FaturaComValorPendenteError([nome for _, nome in pendentes])
        return fatura[0]
    return _ler(consulta)


LIMITE_DESCRICAO_PAGAMENTO = 30


def normalizar_descricao_do_pagamento(descricao):
    """Descrição opcional do pagamento (05/11): texto livre de 0 a 30
    caracteres percebidos (mesma contagem de `limites`), sem espaços nas
    bordas. Vazia -> None. Acima do limite: LimiteDeCaracteresError."""
    texto = (descricao or "").strip()
    if not texto:
        return None
    contagem = limites.contar_caracteres(texto)
    if contagem > LIMITE_DESCRICAO_PAGAMENTO:
        raise limites.LimiteDeCaracteresError("descricao", LIMITE_DESCRICAO_PAGAMENTO, contagem)
    return texto


def _gravar_descricao(descricao):
    """Gancho `apos_inserir` das funções oficiais: grava a descrição na mesma transação do pagamento."""
    if descricao is None:
        return None

    def gravar(cursor, pagamento_id):
        cursor.execute("INSERT INTO f1_pagamentos_descricao (pagamento_id, descricao) VALUES (?, ?)",
                       (pagamento_id, descricao))
    return gravar


def registrar_pagamento_da_fatura(superconta_id, competencia, valor_centavos, data_pagamento=None,
                                  saldo_esperado_centavos=None, descricao=None):
    """Pagamento (parcial ou do saldo) da fatura de `competencia` por
    `pagamentos.registrar_pagamento_parcial`, com todas as recusas oficiais.
    Só desta competência: nunca quita outras. O pagamento pertence à FATURA,
    nunca a uma compra (05/11). `descricao` opcional (0 a 30 caracteres), só
    informativa, gravada na mesma transação. Devolve a situação oficial."""
    descricao = normalizar_descricao_do_pagamento(descricao)
    conta_id = _exigir_pagavel(superconta_id, competencia, valor_centavos)
    return pagamentos.registrar_pagamento_parcial(conta_id, valor_centavos, data_pagamento, saldo_esperado_centavos,
                                                  apos_inserir=_gravar_descricao(descricao))


def marcar_fatura_como_paga(superconta_id, competencia, data_pagamento=None, descricao=None):
    """"Marcar como paga" da fatura: `db.marcar_conta_como_paga`, que registra só
    o saldo restante. False quando a regra oficial não grava nada (data futura,
    fatura já paga). `descricao`: como em registrar_pagamento_da_fatura."""
    descricao = normalizar_descricao_do_pagamento(descricao)
    conta_id = _exigir_pagavel(superconta_id, competencia)
    if descricao is None:
        return db.marcar_conta_como_paga(conta_id, data_pagamento)
    return db.marcar_conta_como_paga(conta_id, data_pagamento, apos_inserir=_gravar_descricao(descricao))


def descricoes_dos_pagamentos(conta_id):
    """{pagamento_id: descrição} dos pagamentos da fatura que têm descrição."""
    return dict(_ler(lambda cursor: cursor.execute(
        "SELECT d.pagamento_id, d.descricao FROM f1_pagamentos_descricao d "
        "JOIN pp_pagamentos p ON p.id = d.pagamento_id WHERE p.conta_id = ?", (conta_id,)).fetchall()))


def situacao_da_fatura(superconta_id, competencia):
    """`pagamentos.obter_situacao` da fatura (total pago, saldo, histórico com
    estornos) + `pendente_conciliacao` e `quitada` (o ✓ das compras) + a
    `descricao` de cada pagamento (None quando não tem)."""
    f = obter_fatura(superconta_id, competencia)
    if not f["existe"]:
        raise FaturaNaoEncontradaError()
    situacao = pagamentos.obter_situacao(f["conta_id"])
    descricoes = descricoes_dos_pagamentos(f["conta_id"])
    for p in situacao["pagamentos"]:
        p["descricao"] = descricoes.get(p["id"])
    situacao["pendente_conciliacao"] = f["pendente_conciliacao"]
    situacao["quitada"] = f["quitada"]
    situacao["compras_com_valor_pendente"] = f["compras_com_valor_pendente"]
    return situacao


# ------------------------------------------------------------------
#  Exclusão por competência (decisão 6)
# ------------------------------------------------------------------
def _alcance(competencia, escopo):
    if escopo == "somente":
        return "= ?", (competencia,)
    if escopo == "em_diante":
        return ">= ?", (competencia,)
    raise ValorInvalidoError("Escolha \"Somente este mês\" ou \"Este mês em diante\".")


def consequencias_exclusao(superconta_id, competencia, escopo):
    """Quantidades para a confirmação antes de excluir: faturas atingidas, as
    que têm registros de pagamento, lançamentos atingidos, parcelas atingidas,
    faturas anteriores preservadas e `pendente` (motivo pelo qual a exclusão
    está indisponível até a decisão da autora, ou None)."""
    _validar_competencia(competencia)
    operador, parametros = _alcance(competencia, escopo)

    def consulta(cursor):
        _dados_superconta(cursor, superconta_id)
        faturas = [l[0] for l in cursor.execute(
            f"SELECT conta_id FROM f1_faturas WHERE superconta_id = ? AND competencia {operador}",
            (superconta_id, *parametros)).fetchall()]
        com_pagamentos = sum(_tem_registros_de_pagamento(cursor, f) for f in faturas)
        pagamentos = sum(_pago_centavos(cursor, f) for f in faturas)
        lancamentos = cursor.execute(
            f"SELECT COUNT(*) {_DE_LANCAMENTOS} AND substr(c.data_vencimento, 1, 7) {operador}",
            (superconta_id, *parametros)).fetchone()[0]
        anteriores = cursor.execute(
            "SELECT COUNT(*) FROM f1_faturas WHERE superconta_id = ? AND competencia < ?",
            (superconta_id, competencia)).fetchone()[0]
        parcelas = cursor.execute(
            f"SELECT COUNT(*) {_DE_LANCAMENTOS} AND {_PARCELADA} AND substr(c.data_vencimento, 1, 7) {operador}",
            (superconta_id, *parametros)).fetchone()[0]
        protegidas = [comp for (comp, conta_id) in cursor.execute(
            f"SELECT competencia, conta_id FROM f1_faturas WHERE superconta_id = ? AND competencia {operador}",
            (superconta_id, *parametros)).fetchall() if _tem_registros_de_pagamento(cursor, conta_id)]
        inicial, final, excluidas = _periodo(cursor, superconta_id)
        return {"faturas": len(faturas), "faturas_com_pagamentos": com_pagamentos,
                # E3 (D01/D10): "em_diante" encerra a superconta a partir do mês (competência final); a
                # partir da competência inicial, ela sai inteira. "somente" tira o mês de Início.
                "encerra": escopo == "em_diante" and competencia > inicial,
                "apaga_superconta": escopo == "em_diante" and competencia <= inicial,
                "ja_excluida": competencia in excluidas, "no_periodo": _no_periodo(inicial, final, competencia),
                "valor_pago": _reais(pagamentos), "lancamentos": lancamentos, "parcelas": parcelas,
                "faturas_anteriores_preservadas": anteriores,
                # D5: faturas protegidas no alcance -> a exclusão é recusada por inteiro (definitivo).
                "protegidas": sorted(protegidas),
                "pendente": _motivo_exclusao_pendente(escopo, parcelas) if not protegidas else None}

    return _ler(consulta)


def _motivo_exclusao_pendente(escopo, parcelas):
    """Exclusão recusada (C3, recusa definitiva): "somente este mês" com parcela (seria excluir
    uma parcela sozinha, contra a F1-14). None = disponível. (Faturas com pagamentos: D5, recusa
    definitiva -- HistoricoProtegidoError.)"""
    if escopo == "somente" and parcelas:
        return "a fatura tem parcela de compra parcelada."
    return None


def excluir_superconta(superconta_id, competencia, escopo):
    """
    Decisão 6, por competência: "somente" = a fatura de `competencia` e os
    lançamentos desse mês; "em_diante" = essa fatura e as seguintes, com os
    lançamentos e as séries dali em diante (as séries param antes do mês).
    Competências anteriores ficam intactas; não existe exclusão do histórico
    inteiro: a superconta só deixa de existir quando não lhe resta nada.

    D5 (13/11/2026): fatura com registros de pagamento (ativos ou estornados) no
    alcance -> HistoricoProtegidoError, nada é excluído (sem exclusão parcial).
    C3 (13/11/2026), recusa definitiva (ExclusaoPendenteDeAutorizacaoError): "somente" com parcela.
    Tudo numa transação (F1-16: exclusão definitiva).

    E3 (D01/D10, permanência): vale também para mês sem fatura do período.
      * "somente": apaga os registros do mês e grava a competência em
        f1_competencias_excluidas (a superconta sai de Início nesse mês; um registro
        novo a reativa -- D09). A superconta nunca some por ficar vazia.
      * "em_diante": apaga dali em diante, interrompe TODAS as séries da superconta
        antes do mês e grava a competência final (encerramento: nada é lançado a
        partir dela). A partir da competência inicial, a superconta sai inteira.
    Mês fora do período (antes da inicial ou já encerrado): ForaDoPeriodoError.
    """
    _validar_competencia(competencia)
    operador, parametros = _alcance(competencia, escopo)
    consequencias = consequencias_exclusao(superconta_id, competencia, escopo)
    if consequencias["protegidas"]:
        raise HistoricoProtegidoError("A exclusão", consequencias["protegidas"],
                                      None if escopo == "somente" else
                                      "Escolha um mês depois da última fatura paga ou exclua mês a mês as faturas "
                                      "sem pagamentos.")
    if consequencias["pendente"]:
        raise ExclusaoPendenteDeAutorizacaoError(consequencias["pendente"])

    def operacao(cursor):
        inicial, final, _ = _periodo(cursor, superconta_id)
        if not _no_periodo(inicial, final, competencia):
            raise ForaDoPeriodoError(f"{_nome_da_competencia(competencia).capitalize()} está fora do período desta "
                                     "superconta.")
        ids = [i for (i,) in cursor.execute(
            f"SELECT c.id {_DE_LANCAMENTOS} AND substr(c.data_vencimento, 1, 7) {operador}",
            (superconta_id, *parametros)).fetchall()]
        series = {sid for (sid,) in cursor.execute(
            f"SELECT DISTINCT c.serie_id {_DE_LANCAMENTOS} AND c.serie_id IS NOT NULL "
            f"AND substr(c.data_vencimento, 1, 7) {operador}", (superconta_id, *parametros)).fetchall()}
        _excluir_contas_no_cursor(cursor, ids)
        if escopo == "em_diante":
            for serie_id in series:  # nada além do mês pode ser gerado depois
                cursor.execute("UPDATE series_recorrencia SET ativa = 0 WHERE id = ?", (serie_id,))
                _parar_serie_na_ultima(cursor, serie_id)
            # E3 (D10): as demais séries da superconta (sem ocorrência no alcance ainda) também param antes
            # do mês, para a geração sob demanda nunca passar do encerramento.
            cursor.execute(
                "UPDATE series_recorrencia SET data_termino = ? WHERE id IN (SELECT serie_id FROM "
                "f1_lancamentos_series WHERE superconta_id = ?) AND (data_termino IS NULL OR data_termino >= ?)",
                (somar_meses(competencia, -1), superconta_id, competencia))
        faturas = [i for (i,) in cursor.execute(
            f"SELECT conta_id FROM f1_faturas WHERE superconta_id = ? AND competencia {operador}",
            (superconta_id, *parametros)).fetchall()]
        db._apagar_complementos_de_contas(cursor, f"id IN ({','.join('?' * len(faturas))})", faturas)
        cursor.execute(f"DELETE FROM contas WHERE id IN ({','.join('?' * len(faturas))})", faturas)
        _sincronizar(cursor, superconta_id)
        if escopo == "somente":
            cursor.execute("INSERT OR IGNORE INTO f1_competencias_excluidas (superconta_id, competencia) "
                           "VALUES (?, ?)", (superconta_id, competencia))
            return
        cursor.execute("DELETE FROM f1_competencias_excluidas WHERE superconta_id = ? AND competencia >= ?",
                       (superconta_id, competencia))
        if competencia > inicial:
            cursor.execute("UPDATE f1_supercontas SET competencia_final = ? WHERE id = ?",
                           (competencia, superconta_id))
            return
        # A partir da competência inicial: nada fica (não há registros antes dela) e a superconta sai inteira.
        restam = cursor.execute(
            f"SELECT (SELECT COUNT(*) FROM f1_faturas WHERE superconta_id = ?) + "
            f"(SELECT COUNT(*) {_DE_LANCAMENTOS})", (superconta_id, superconta_id)).fetchone()[0]
        if restam:
            raise ValorInvalidoError("Há registros antes da competência inicial; nada foi excluído.")
        cursor.execute("DELETE FROM f1_lancamentos_series WHERE superconta_id = ?", (superconta_id,))
        # v13 (E1): vínculos antes da superconta (sem ON DELETE CASCADE).
        cursor.execute("DELETE FROM f1_competencias_excluidas WHERE superconta_id = ?", (superconta_id,))
        # Sino 6.16 (v14): o histórico dos padrões de fechamento, também antes da superconta.
        cursor.execute("DELETE FROM f1_fechamento_padroes WHERE superconta_id = ?", (superconta_id,))
        cursor.execute("DELETE FROM f1_supercontas WHERE id = ?", (superconta_id,))

    _executar(operacao)

def fatura_da_competencia(superconta_id, competencia):
    """conta_id da fatura de `competencia`, ou None."""
    linha = _ler(lambda cursor: _fatura(cursor, superconta_id, competencia))
    return None if linha is None else linha[0]


# ------------------------------------------------------------------
#  Lançamentos (compras e despesas não detalhadas)
# ------------------------------------------------------------------
def _validar_compra(valor, tipo, primeira_competencia, parcelas, termino, variavel=False):
    """Regras comuns a criar e planejar: (valor, valores das parcelas ou None, término)."""
    if tipo not in TIPOS:
        raise ValorInvalidoError("Tipo de compra inválido.")
    if variavel and tipo not in ("mensal", "anual"):
        raise ValorInvalidoError("Valor variável só vale para compras recorrentes (mensal ou anual).")
    _validar_competencia(primeira_competencia)
    # D3 (13/11/2026): na recorrência variável, o valor da primeira ocorrência é obrigatório, mas R$ 0,00
    # informado é aceito (valor CONHECIDO zero, diferente de "Valor pendente"); as demais seguem > 0.
    valor = _validar_valor(valor, aceita_zero=variavel)
    valores_parcelas = None
    if tipo == "parcelada":
        if isinstance(parcelas, bool) or not isinstance(parcelas, int) or not (
                MINIMO_PARCELAS <= parcelas <= MAXIMO_PARCELAS):
            raise ValorInvalidoError(f"Informe de {MINIMO_PARCELAS} a {MAXIMO_PARCELAS} parcelas.")
        if _centavos(valor) < parcelas:
            raise ValorInvalidoError("O valor total é pequeno demais para essa quantidade de parcelas.")
        valores_parcelas = dividir_em_parcelas(valor, parcelas)
        termino = somar_meses(primeira_competencia, parcelas - 1)
    elif parcelas is not None:
        raise ValorInvalidoError("Parcelas só valem para compra parcelada.")
    if tipo in ("mensal", "anual") and termino is not None:
        _validar_competencia(termino)
        if termino < primeira_competencia:
            raise ValorInvalidoError("O término não pode ser anterior à primeira fatura.")
    if tipo == "unica" and termino is not None:
        raise ValorInvalidoError("Compra única não tem término.")
    return valor, valores_parcelas, termino


def _validar_modo(modo):
    if modo not in MODOS:
        raise ValorInvalidoError("Modo de registro inválido.")


def _ocorrencias_da_compra(dia, valor, tipo, primeira_competencia, valores_parcelas, termino, variavel=False):
    """[(competencia, centavos)] que a compra cria AGORA, pelas mesmas regras da
    criação: parcelas pela divisão exata; séries pelas datas do Sino (com
    término, todas; sem término, só o horizonte inicial de 12 meses). Valor
    variável (F1-03): só a primeira tem valor; as seguintes nascem pendentes e
    contam 0 (F1-04)."""
    if tipo == "unica":
        return [(primeira_competencia, _centavos(valor))]
    if valores_parcelas:
        return [(somar_meses(primeira_competencia, n), _centavos(v)) for n, v in enumerate(valores_parcelas)]
    datas = db._gerar_datas_ocorrencias("anual" if tipo == "anual" else "mensal",
                                        data_da_fatura(dia, primeira_competencia), termino)
    return [(competencia_de(d), _centavos(valor) if (n == 0 or not variavel) else 0) for n, d in enumerate(datas)]


def _plano(cursor, superconta_id, ocorrencias, modo):
    """Efeito da compra em cada fatura (centavos), lido do banco sem gravar."""
    lancamentos = _lancamentos_por_competencia(cursor, superconta_id)
    por_competencia = {}
    for competencia, centavos in ocorrencias:
        por_competencia[competencia] = por_competencia.get(competencia, 0) + centavos
    faturas = []
    for competencia, valor in sorted(por_competencia.items()):
        fatura = _fatura(cursor, superconta_id, competencia)
        compras = _centavos(lancamentos.get(competencia, (0, 0))[0])
        informado = None if fatura is None or fatura[1] is None else _centavos(fatura[1])
        if informado is None:  # estimativa (ou fatura que a compra vai criar)
            total_antes = compras
            livre = usa = diferenca = 0
            acrescimo = valor
        else:
            total_antes = informado
            livre = max(0, informado - compras)
            if modo == "adicionar":
                usa, diferenca, acrescimo = 0, 0, valor
            else:
                usa = min(valor, livre)
                diferenca = acrescimo = valor - usa
        faturas.append({
            "competencia": competencia, "valor": valor, "existe": fatura is not None,
            "estimativa": informado is None, "total_antes": total_antes, "livre": livre, "usa": usa,
            "diferenca": diferenca, "acrescimo": acrescimo, "total_depois": total_antes + acrescimo,
            "nao_detalhado_depois": (livre - usa) if informado is not None else None,
            "paga": fatura is not None and fatura[2] == "pago",
            "pago": _pago_centavos(cursor, fatura[0]) if fatura is not None else 0,
            "pendente_conciliacao": informado is not None and compras > informado,
        })
    return faturas


def planejar_compra(superconta_id, valor, tipo, primeira_competencia, parcelas=None, termino=None,
                    modo="detalhar", variavel=False):
    """
    Prévia de Registrar compra no `modo` ("adicionar" ou "detalhar"), sem
    gravar: {"modo", "faturas": [...], "diferenca", "acrescimo"} em reais. Cada
    fatura: competencia, valor (o que a compra põe nela), existe, estimativa,
    total_antes, livre (não detalhado disponível), usa (quanto dele a compra
    consome), diferenca (detalhar: o que falta no não detalhado), acrescimo (o
    quanto o total sobe), total_depois, nao_detalhado_depois, paga, pago,
    pendente_conciliacao. `diferenca` total é o valor que não cabe nas compras
    não detalhadas (D4: com diferença, Detalhar é recusado); estimativas nunca
    entram nela (não têm total informado: a compra entra na previsão).
    """
    _validar_modo(modo)
    valor, valores_parcelas, termino = _validar_compra(valor, tipo, primeira_competencia, parcelas, termino,
                                                       variavel)

    def consulta(cursor):
        _, _, dia = _dados_superconta(cursor, superconta_id)
        ocorrencias = _ocorrencias_da_compra(dia, valor, tipo, primeira_competencia, valores_parcelas, termino,
                                             variavel)
        _exigir_credito(cursor, superconta_id)
        _exigir_no_periodo(cursor, superconta_id, [c for c, _ in ocorrencias],
                           sem_termino=tipo in ("mensal", "anual") and termino is None)
        return _plano(cursor, superconta_id, ocorrencias, modo)

    faturas = _ler(consulta)
    centavos = ("valor", "total_antes", "livre", "usa", "diferenca", "acrescimo", "total_depois",
                "nao_detalhado_depois", "pago")
    diferenca = sum(f["diferenca"] for f in faturas)
    acrescimo = sum(f["acrescimo"] for f in faturas)
    for f in faturas:
        for chave in centavos:
            if f[chave] is not None:
                f[chave] = _reais(f[chave])
    return {"modo": modo, "faturas": faturas, "diferenca": _reais(diferenca), "acrescimo": _reais(acrescimo)}


def disponivel_para_detalhar(superconta_id, competencia):
    """Só leitura (Sino 6.16, AV02.1): quanto Detalhar compra pode usar na fatura de `competencia`, em reais,
    pela MESMA regra da prévia e da recusa de Detalhar (`livre` de _plano: total informado menos os
    lançamentos da fatura, nunca negativo). None quando a fatura não tem total informado (estimada ou ainda
    sem fatura): nada é "disponível"; a compra entra na previsão. Nada é gravado."""
    _validar_competencia(competencia)
    fatura = _ler(lambda cursor: _plano(cursor, superconta_id, [(competencia, 0)], "detalhar"))[0]
    return None if fatura["estimativa"] else _reais(fatura["livre"])


def _faturas_sem_espaco(plano):
    """Faturas do plano (centavos) em que a compra não cabe nas compras não detalhadas, em reais."""
    return [{"competencia": f["competencia"], "valor": _reais(f["valor"]), "livre": _reais(f["livre"])}
            for f in plano if f["diferenca"]]


def _aplicar_modo(cursor, superconta_id, antes, modo):
    """Depois de gravar a compra (antes de sincronizar), na MESMA transação:
    "adicionar" -> o total informado de cada fatura que a compra alcançou sobe pelo
    valor que ela pôs ali; "detalhar" -> o total nunca sobe (D4, 13/11/2026: nem com
    confirmação): uma fatura com total informado sem espaço para a compra recusa tudo
    (DetalhamentoAcimaDoDisponivelError) e a transação é desfeita.
    `antes`: _lancamentos_por_competencia de antes da compra."""
    depois = _lancamentos_por_competencia(cursor, superconta_id)
    ajustes, sem_espaco = [], []
    for competencia, (total_depois, _) in sorted(depois.items()):
        compras_antes = _centavos(antes.get(competencia, (0, 0))[0])
        valor = _centavos(total_depois) - compras_antes
        if valor <= 0:
            continue
        fatura = _fatura(cursor, superconta_id, competencia)
        if fatura is None or fatura[1] is None:
            continue  # estimativa: o total já é a soma das compras
        informado = _centavos(fatura[1])
        if modo == "adicionar":
            ajustes.append((fatura[0], _reais(informado + valor)))
        else:
            livre = max(0, informado - compras_antes)
            if valor > livre:
                sem_espaco.append({"competencia": competencia, "valor": _reais(valor), "livre": _reais(livre)})
    if sem_espaco:
        raise DetalhamentoAcimaDoDisponivelError(sem_espaco)
    for conta_id, total in ajustes:
        cursor.execute("UPDATE f1_faturas SET total_informado = ? WHERE conta_id = ?", (total, conta_id))


def criar_lancamento(superconta_id, nome, valor, tipo, primeira_competencia, categoria_id=None,
                     descricao=None, data_compra=None, parcelas=None, termino=None, nao_detalhado=False,
                     modo="detalhar", variavel=False):
    """
    Compra única, mensal, anual ou parcelada, começando na fatura de
    `primeira_competencia` ("AAAA-MM", escolhida pelo usuário; a data da compra
    é opcional e só informativa). Parcelada: `valor` é o VALOR TOTAL da compra,
    dividido em `parcelas` (2 a 36) com a diferença de centavos na primeira, pelo
    parcelamento OFICIAL (F1-02). `termino` ("AAAA-MM") opcional para mensal e
    anual; `variavel` (F1-03) só para mensal e anual. Devolve o id da primeira
    ocorrência. Tudo numa transação: a compra, a série, o parcelamento, os totais
    e as faturas mudam juntos, ou nada muda.

    `modo`: "adicionar" (despesa nova: o total de cada fatura com total informado
    sobe pelo valor que a compra põe nela) ou "detalhar" (consome as compras não
    detalhadas; o total não muda). F1-07/D4 (13/11/2026): detalhar acima do
    disponível NUNCA grava -- nada é gravado (DetalhamentoAcimaDoDisponivelError,
    com as faturas) e não existe confirmação que aumente o total; o total só muda
    em Editar superconta. Estimativas (sem total informado) recebem a compra nos
    dois modos.
    """
    _validar_modo(modo)
    valor, valores_parcelas, termino = _validar_compra(valor, tipo, primeira_competencia, parcelas, termino,
                                                       variavel)
    _validar_nome(nome, "Digite um nome para a compra.")
    _validar_data_da_compra(data_compra)
    descricao = limites.normalizar_descricao(descricao)
    db._validar_textos_conta(nome, descricao)
    if nao_detalhado:
        categoria_id = None

    def operacao(cursor):
        usuario_id, _, dia = _dados_superconta(cursor, superconta_id)
        _exigir_credito(cursor, superconta_id)  # E4: na À Vista, adicionar_compra_avista
        data_vencimento = data_da_fatura(dia, primeira_competencia)
        ocorrencias = _ocorrencias_da_compra(dia, valor, tipo, primeira_competencia, valores_parcelas,
                                             termino, variavel)
        # E3 (D10): nada antes da competência inicial nem a partir do encerramento.
        _exigir_no_periodo(cursor, superconta_id, [c for c, _ in ocorrencias],
                           sem_termino=tipo in ("mensal", "anual") and termino is None)
        if modo == "detalhar":  # D4: recusa antes de criar qualquer linha, pelas regras do plano
            sem_espaco = _faturas_sem_espaco(_plano(cursor, superconta_id, ocorrencias, modo))
            if sem_espaco:
                raise DetalhamentoAcimaDoDisponivelError(sem_espaco)
        antes = _lancamentos_por_competencia(cursor, superconta_id)
        if tipo == "unica":
            cursor.execute(
                """
                INSERT INTO contas (usuario_id, categoria_id, nome, valor, data_vencimento, status, descricao)
                VALUES (?, ?, ?, ?, ?, 'pendente', ?)
                """,
                (usuario_id, categoria_id, nome, valor, data_vencimento, descricao),
            )
            primeira = cursor.lastrowid
            cursor.execute(
                "INSERT INTO f1_lancamentos (conta_id, superconta_id, nao_detalhado, data_compra) VALUES (?, ?, ?, ?)",
                (primeira, superconta_id, int(nao_detalhado), data_compra),
            )
        else:
            valor_da_serie = valores_parcelas[-1] if valores_parcelas else valor
            serie_id, ids = db._criar_serie_recorrente_no_cursor(
                cursor, usuario_id, nome, valor_da_serie, data_vencimento,
                "anual" if tipo == "anual" else "mensal", data_termino=termino, categoria_id=categoria_id,
                descricao=descricao, variavel=variavel)
            if valores_parcelas:  # parcelamento oficial: valores (diferença na 1ª) e a linha de `parcelamentos`
                db._registrar_parcelamento(cursor, serie_id, ids, parcelas, _centavos(valor))
            cursor.execute(
                "INSERT INTO f1_lancamentos_series (serie_id, superconta_id, nao_detalhado, data_compra) "
                "VALUES (?, ?, ?, ?)", (serie_id, superconta_id, int(nao_detalhado), data_compra))
            primeira = ids[0]
        _aplicar_modo(cursor, superconta_id, antes, modo)
        _sincronizar(cursor, superconta_id)
        return primeira

    return _executar(operacao)

def adicionar_compra(superconta_id, nome, valor, tipo, primeira_competencia, **campos):
    """"Adicionar compra" e "Adicionar como nova" (05/11): despesa nova. Cada
    fatura com total informado sobe pelo valor INTEGRAL que a compra põe nela;
    as compras não detalhadas não mudam. Mesmos `campos` de criar_lancamento."""
    return criar_lancamento(superconta_id, nome, valor, tipo, primeira_competencia, modo="adicionar", **campos)


def detalhar_compra(superconta_id, nome, valor, tipo, primeira_competencia, **campos):
    """"Detalhar compra" (05/11; botão e linha "Compras não detalhadas"):
    identifica uma despesa que já está no total. O total nunca sobe; se não
    couber em alguma fatura, nada é gravado (DetalhamentoAcimaDoDisponivelError)."""
    return criar_lancamento(superconta_id, nome, valor, tipo, primeira_competencia, modo="detalhar", **campos)


_NAO_ALTERAR = object()


class SemParcelasLivresError(EdicaoNaoDisponivelError):
    """Todas as parcelas a recalcular estão em faturas com registros de
    pagamento: nada pode absorver o novo total (alternativa A, 03/11)."""

    def __init__(self, competencias):
        self.competencias = competencias
        super().__init__("Todas as parcelas que mudariam estão em faturas com pagamentos registrados. "
                         "Nada foi alterado.")


def _classificar_parcelas(cursor, lancamento):
    """(anteriores, protegidas, livres) da série: tuplas (conta_id, posição, valor, competência).
    D6 (13/11/2026; substitui a alternativa A de 03/11, que só recalculava da parcela aberta em diante):
    TODAS as parcelas da compra, independentemente da aberta -- protegidas = em faturas com registros de
    pagamento (ativos ou estornados); livres = as demais, inclusive as anteriores já vencidas sem
    pagamento. `anteriores` fica sempre vazia (mantida pela forma de retorno)."""
    parcelas = cursor.execute("SELECT id, posicao, valor, substr(data_vencimento, 1, 7) FROM contas "
                              "WHERE serie_id = ? ORDER BY posicao", (lancamento["serie_id"],)).fetchall()
    anteriores = []
    protegidas, livres = [], []
    for parcela in parcelas:
        fatura = _fatura(cursor, lancamento["superconta_id"], parcela[3])
        protegida = fatura is not None and _tem_registros_de_pagamento(cursor, fatura[0])
        (protegidas if protegida else livres).append(parcela)
    return anteriores, protegidas, livres


def previa_das_parcelas(conta_id, novo_total):
    """
    Só leitura (revisão de usabilidade, 03/11/2026): como ficaria cada parcela
    de uma compra parcelada com `novo_total`, pela mesma regra da gravação
    (D6). [{conta_id, posicao, parcelas, competencia, antes, depois,
    situacao}], com `situacao` "com_pagamentos" (fatura com registros de
    pagamento, não muda) ou "recalculada" (todas as livres). As recusas são as
    mesmas de `editar_lancamento`.
    """
    lancamento = obter_lancamento(conta_id)
    if lancamento["tipo"] != "parcelada":
        raise ValorInvalidoError("Só compras parceladas têm parcelas.")
    novo_total = _validar_valor(novo_total)

    def consulta(cursor):
        anteriores, protegidas, livres = _classificar_parcelas(cursor, lancamento)
        novas = dict(_novas_parcelas(cursor, lancamento, novo_total))
        situacoes = ([(p, "anterior") for p in anteriores] + [(p, "com_pagamentos") for p in protegidas]
                     + [(p, "recalculada") for p in livres])
        quantidade = len(situacoes)
        return sorted(({"conta_id": p[0], "posicao": p[1], "parcelas": quantidade, "competencia": p[3],
                        "antes": p[2], "depois": novas.get(p[0], p[2]), "situacao": situacao}
                       for p, situacao in situacoes), key=lambda item: item["posicao"])
    return _ler(consulta)


def _novas_parcelas(cursor, lancamento, novo_total):
    """
    D6 (13/11/2026). [(conta_id, novo valor)] de TODAS as parcelas LIVRES da
    compra, independentemente da parcela aberta (inclusive as anteriores já
    vencidas sem pagamento):
      * parcelas em faturas com registros de pagamento (ativos ou estornados):
        protegidas, mantêm o valor;
      * as livres recebem o novo total menos as protegidas, com a diferença de
        centavos na primeira livre (decisão 2) -- a soma de todas é exatamente o
        novo total; cada livre fica com pelo menos R$ 0,01.
    Recusa (nada é gravado) sem parcela livre ou quando o novo total não cobre
    as protegidas + R$ 0,01 por parcela livre.
    """
    anteriores, protegidas, livres = _classificar_parcelas(cursor, lancamento)
    if not livres:
        raise SemParcelasLivresError(sorted({p[3] for p in protegidas}))
    restante = (_centavos(novo_total) - sum(_centavos(p[2]) for p in anteriores)
                - sum(_centavos(p[2]) for p in protegidas))
    if restante < len(livres):
        minimo = sum(_centavos(p[2]) for p in protegidas) + len(livres)
        raise ValorInvalidoError(f"O novo valor total precisa ser de pelo menos {_moeda(_reais(minimo))}: as parcelas "
                                 "em faturas com pagamentos não mudam e cada parcela livre fica com pelo menos "
                                 "R$ 0,01. Nada foi alterado.")
    return list(zip([p[0] for p in livres], dividir_em_parcelas(_reais(restante), len(livres))))


def editar_lancamento(conta_id, escopo, nome, valor, categoria_id=None, descricao=None, data_compra=_NAO_ALTERAR):
    """
    Nome, valor, categoria, descrição e data da compra; `escopo` "somente" (só
    esta ocorrência) ou "em_diante" (esta e as próximas da série), pelas funções
    de edição do Sino, numa transação só. Ocorrências anteriores nunca mudam. A
    data da compra é da compra inteira. Tipo, primeira fatura e superconta não mudam.
    `valor` None = não alterar (uma compra com "Valor pendente" continua pendente).

    D5 (13/11/2026; substitui a preservação parcial da F1-11): em "em_diante", se a
    alteração mudar alguma ocorrência (esta ou as seguintes) numa competência
    PROTEGIDA (fatura com registros de pagamento, ativos ou estornados), nada é
    gravado (HistoricoProtegidoError) -- nem nas livres.
    Compra PARCELADA: `valor` é o VALOR TOTAL da compra (D6: recalcula TODAS as
    parcelas livres; as protegidas mantêm o valor -- isso não é bloqueado pela D5).
    F1-07/D4: se a alteração deixar compras acima do total informado de alguma
    fatura, nada é gravado (CompraAcimaDoTotalError); o total só muda em Editar
    superconta.
    """
    if escopo not in ESCOPOS:
        raise ValorInvalidoError("Escolha \"Somente este mês\" ou \"Este mês em diante\".")
    _validar_nome(nome, "Digite um nome para a compra.")
    lancamento = obter_lancamento(conta_id)
    if _ler(lambda cursor: _modalidade(cursor, lancamento["superconta_id"])) == "avista":
        raise OperacaoNaoDisponivelNaAvistaError("Na superconta à vista, a compra se edita pela edição da compra "
                                                 "à vista.")
    if valor is not None:
        valor = _validar_valor(valor, aceita_zero=lancamento["variavel"])
    parcelada = lancamento["tipo"] == "parcelada"
    novo_total = parcelada and valor is not None and _centavos(valor) != _centavos(lancamento["valor_total"])
    if data_compra is not _NAO_ALTERAR:
        if data_compra == lancamento["data_compra"]:
            data_compra = _NAO_ALTERAR  # a mesma data: nada a validar nem a gravar (registros antigos ficam)
        else:
            _validar_data_da_compra(data_compra)  # Etapa 1B: só a data NOVA é conferida com hoje
    descricao = limites.normalizar_descricao(descricao)
    db._validar_textos_conta(nome, descricao)
    campos = {"nome": nome}
    if not parcelada and valor is not None and (lancamento["valor_pendente"] or _centavos(valor) != _centavos(
            lancamento["valor"])):
        campos["valor"] = valor
    if descricao:
        campos["descricao"] = descricao
    else:
        campos["remover_descricao"] = True
    if not lancamento["nao_detalhado"]:
        if categoria_id is None:
            campos["remover_categoria"] = True
        else:
            campos["categoria_id"] = categoria_id
    superconta_id = lancamento["superconta_id"]

    def operacao(cursor):
        antes = _lancamentos_por_competencia(cursor, superconta_id)
        if novo_total:
            _novas_parcelas(cursor, lancamento, valor)  # recusas antes de gravar
        coletiva = lancamento["serie_id"] is not None and escopo == "em_diante"
        if coletiva:
            protegidas = _competencias_protegidas(cursor, superconta_id)
            posicao = cursor.execute("SELECT posicao FROM contas WHERE id = ?", (conta_id,)).fetchone()[0]
            consulta = ("SELECT id, nome, valor, categoria_id, descricao, substr(data_vencimento, 1, 7), posicao, "
                        f"id IN (SELECT conta_id FROM {db.TABELA_VALOR_PENDENTE}) FROM contas "
                        "WHERE serie_id = ? AND posicao >= ? ORDER BY posicao")
            antes_da_edicao = cursor.execute(consulta, (lancamento["serie_id"], posicao)).fetchall()
            db._editar_conta_serie_no_cursor(cursor, conta_id, **campos)
            depois_da_edicao = {linha[0]: linha for linha in cursor.execute(
                consulta, (lancamento["serie_id"], posicao)).fetchall()}
            # D5 (8.5): alguma ocorrência em competência protegida mudou (ou saiu)? Então nada é gravado.
            alcancadas = [linha[5] for linha in antes_da_edicao
                          if linha[5] in protegidas and depois_da_edicao.get(linha[0]) != linha]
            if alcancadas:
                raise HistoricoProtegidoError(
                    "A alteração", alcancadas,
                    _sugestao_depois_das_protegidas([(l[0], l[5], l[6]) for l in antes_da_edicao], protegidas,
                                                    "Use \"Somente este mês\" ou aplique")
                    or "Use \"Somente este mês\".")
        else:
            db._editar_conta_ocorrencia_no_cursor(cursor, conta_id, **campos)
        if data_compra is not _NAO_ALTERAR:
            if lancamento["serie_id"] is None:
                cursor.execute("UPDATE f1_lancamentos SET data_compra = ? WHERE conta_id = ?", (data_compra, conta_id))
            else:
                cursor.execute("UPDATE f1_lancamentos_series SET data_compra = ? WHERE serie_id = ?",
                               (data_compra, lancamento["serie_id"]))
        if novo_total:
            for parcela_id, valor_parcela in _novas_parcelas(cursor, lancamento, valor):
                cursor.execute("UPDATE contas SET valor = ? WHERE id = ?", (valor_parcela, parcela_id))
        _exigir_dentro_do_total(cursor, superconta_id, antes)
        _sincronizar(cursor, superconta_id)
        return []

    return _executar(operacao)


def _exigir_dentro_do_total(cursor, superconta_id, antes):
    """F1-07/D4 nas edições: excedente CRIADO pela operação (compras depois acima do
    maior entre o total informado e as compras de antes) recusa tudo
    (CompraAcimaDoTotalError). Nenhum total é aumentado aqui (D4, 13/11/2026)."""
    depois = _lancamentos_por_competencia(cursor, superconta_id)
    faturas = []
    for competencia, (total_depois, _) in sorted(depois.items()):
        fatura = _fatura(cursor, superconta_id, competencia)
        if fatura is None or fatura[1] is None:
            continue
        informado = _centavos(fatura[1])
        compras_antes = _centavos(antes.get(competencia, (0, 0))[0])
        compras_depois = _centavos(total_depois)
        excedente = compras_depois - max(informado, compras_antes)
        if excedente > 0:
            faturas.append({"competencia": competencia, "total": _reais(informado),
                            "compras_depois": _reais(compras_depois), "excedente": _reais(excedente)})
    if faturas:
        raise CompraAcimaDoTotalError(faturas)


def previa_da_edicao(conta_id, escopo, nome, valor, **campos):
    """Só leitura (prévias da tela): efeitos(antes, depois) da edição -- ou o
    CompraAcimaDoTotalError que ela daria -- sem gravar nada."""
    lancamento = obter_lancamento(conta_id)
    return simular(lancamento["superconta_id"],
                   lambda: editar_lancamento(conta_id, escopo, nome, valor, **campos))

def excluir_lancamento(conta_id, escopo="somente"):
    """
    Exclusão definitiva (F1-16), numa transação:
      * única ou "somente": esta ocorrência (com total informado, o valor passa a
        compras não detalhadas; numa estimativa, o total desce);
      * recorrente "em_diante": esta e as próximas; a série deixa de gerar depois
        da última que restar;
      * parcelada: parcela não se exclui sozinha (F1-14, ParcelaNaoExcluivelError);
        "em_diante" é o cancelamento (`cancelar_parcelada`).
    D5 (13/11/2026; substitui a F1-12): se o alcance tiver competência PROTEGIDA
    (fatura com registros de pagamento, ativos ou estornados), nada é excluído
    (HistoricoProtegidoError) -- nem "somente", nem as livres de um "em_diante".
    Devolve [] (sem ids preservados: não há mais exclusão parcial).
    """
    if escopo not in ESCOPOS:
        raise ValorInvalidoError("Escolha \"Somente este mês\" ou \"Este mês em diante\".")
    lancamento = obter_lancamento(conta_id)
    if lancamento["tipo"] == "parcelada":
        if escopo == "somente":
            raise ParcelaNaoExcluivelError()
        return cancelar_parcelada(conta_id)
    superconta_id = lancamento["superconta_id"]

    def operacao(cursor):
        protegidas = _competencias_protegidas(cursor, superconta_id)
        if lancamento["serie_id"] is None or escopo == "somente":
            if lancamento["competencia"] in protegidas:  # D5 (8.1)
                raise HistoricoProtegidoError("A exclusão desta compra", [lancamento["competencia"]])
            _excluir_contas_no_cursor(cursor, [conta_id])
        else:
            posicao = cursor.execute("SELECT posicao FROM contas WHERE id = ?", (conta_id,)).fetchone()[0]
            linhas = cursor.execute("SELECT id, substr(data_vencimento, 1, 7), posicao FROM contas WHERE serie_id = ? "
                                    "AND posicao >= ? ORDER BY posicao", (lancamento["serie_id"], posicao)).fetchall()
            alcancadas = [comp for _, comp, _ in linhas if comp in protegidas]
            if alcancadas:  # D5 (8.2): recusa total, sem excluir as livres
                raise HistoricoProtegidoError("A exclusão", alcancadas,
                                              _sugestao_depois_das_protegidas(linhas, protegidas, "Exclua"))
            _excluir_contas_no_cursor(cursor, [i for i, _, _ in linhas])
            _parar_serie_na_ultima(cursor, lancamento["serie_id"])
        _sincronizar(cursor, superconta_id)
        return []

    return _executar(operacao)


def _sugestao_depois_das_protegidas(linhas, protegidas, acao):
    """D5 (8.7): orientação para outro intervalo -- a primeira ocorrência LIVRE depois da última protegida
    alcançada, se houver. `linhas`: [(conta_id, competência, posição)] em ordem."""
    ultima = max(i for i, (_, comp, _) in enumerate(linhas) if comp in protegidas)
    livres_depois = [l for l in linhas[ultima + 1:] if l[1] not in protegidas]
    if not livres_depois:
        return None
    return f"{acao} a partir da fatura de {_nome_da_competencia(livres_depois[0][1])}."


def _parar_serie_na_ultima(cursor, serie_id):
    """Depois de uma exclusão "em diante": a série (se restar) não gera mais nada
    além da última ocorrência que ficou (como `db.excluir_conta_serie`)."""
    ultima = cursor.execute("SELECT MAX(data_vencimento) FROM contas WHERE serie_id = ?", (serie_id,)).fetchone()[0]
    if ultima is None:
        return
    cursor.execute("UPDATE series_recorrencia SET data_termino = ?, horizonte_gerado_ate = ? WHERE id = ? "
                   "AND (data_termino IS NULL OR data_termino > ?)", (ultima[:7], ultima, serie_id, ultima[:7]))


def cancelar_parcelada(conta_id):
    """
    F1-14: cancelamento simplificado da compra parcelada, a partir desta
    parcela: exclui esta e as próximas. D5 (13/11/2026; substitui a F1-15): se
    alguma delas estiver numa competência protegida (fatura com registros de
    pagamento, ativos ou estornados), nada é cancelado (HistoricoProtegidoError,
    com a parcela a partir da qual o cancelamento é possível). Sem créditos nem
    estornos automáticos. A numeração original continua ("3 de 10" não vira
    "3 de 5"). Sem nenhuma parcela restante, a compra sai inteira (F1-16).
    Devolve [] (sem ids preservados).
    """
    lancamento = obter_lancamento(conta_id)
    if lancamento["tipo"] != "parcelada":
        raise ValorInvalidoError("Só compras parceladas podem ser canceladas.")
    superconta_id = lancamento["superconta_id"]

    def operacao(cursor):
        protegidas = _competencias_protegidas(cursor, superconta_id)
        posicao = cursor.execute("SELECT posicao FROM contas WHERE id = ?", (conta_id,)).fetchone()[0]
        linhas = cursor.execute("SELECT id, substr(data_vencimento, 1, 7), posicao FROM contas WHERE serie_id = ? "
                                "AND posicao >= ? ORDER BY posicao", (lancamento["serie_id"], posicao)).fetchall()
        alcancadas = [comp for _, comp, _ in linhas if comp in protegidas]
        if alcancadas:  # D5 (8.3): recusa integral, com a orientação da parcela permitida
            sugestao = None
            ultima = max(i for i, (_, comp, _) in enumerate(linhas) if comp in protegidas)
            if ultima + 1 < len(linhas):
                _, comp, pos = linhas[ultima + 1]
                sugestao = (f"Comece o cancelamento na parcela {pos} de {lancamento['parcela'][1]} "
                            f"(fatura de {_nome_da_competencia(comp)}).")
            raise HistoricoProtegidoError("O cancelamento", alcancadas, sugestao)
        _excluir_contas_no_cursor(cursor, [i for i, _, _ in linhas])
        _sincronizar(cursor, superconta_id)
        return []

    return _executar(operacao)


def consequencias_cancelamento(conta_id):
    """Só leitura: {canceladas: [competências], protegidas: [competências], valor} do cancelamento
    (D5: com `protegidas`, nada seria cancelado)."""
    lancamento = obter_lancamento(conta_id)

    def consulta(cursor):
        protegidas = _competencias_protegidas(cursor, lancamento["superconta_id"])
        posicao = cursor.execute("SELECT posicao FROM contas WHERE id = ?", (conta_id,)).fetchone()[0]
        linhas = cursor.execute("SELECT substr(data_vencimento, 1, 7), valor FROM contas WHERE serie_id = ? "
                                "AND posicao >= ? ORDER BY posicao", (lancamento["serie_id"], posicao)).fetchall()
        # D5: com alguma protegida no intervalo, o cancelamento é recusado inteiro (`protegidas` não vazia).
        return {"canceladas": [c for c, _ in linhas], "protegidas": sorted({c for c, _ in linhas if c in protegidas}),
                "valor": _reais(sum(_centavos(v) for _, v in linhas))}
    return _ler(consulta)


# ------------------------------------------------------------------
#  Exclusão integral da compra parcelada (10/12/2026, superconta de crédito)
#
#  Corrige uma compra parcelada lançada por engano: TODAS as parcelas saem, numa transação,
#  mesmo em faturas com registros de pagamento (exceção à D5, só nesta operação). A F1-14
#  continua: nenhuma parcela sai sozinha. Os pagamentos são da FATURA, nunca da parcela, e
#  nenhum registro (ativo ou estornado) é tocado. Tratamento financeiro escolhido pela usuária:
#    * "descontar": o total informado de cada fatura alcançada cai pelo valor das parcelas dela
#      (o inverso de "Adicionar compra"); sem limite pelo valor pago -- o pago pode passar do
#      total ("valor pago excedente", só calculado na leitura, nunca gravado nem compensado);
#    * "manter": o total informado fica, e o valor passa a compras não detalhadas (o inverso de
#      "Detalhar compra"). Uma fatura ESTIMADA com pagamento ativo passa a ter total informado
#      igual ao total que tinha (decisão da autora, 10/12/2026), para o total realmente não mudar.
#  Estimadas sem pagamento ativo seguem o cálculo automático (caem nas duas opções); as que ficam
#  vazias e sem registros de pagamento saem (`_sincronizar`). Um total informado nunca fica
#  negativo (TotalNegativoNaExclusaoError) e, se chegar a zero, a fatura volta a ser estimativa
#  (o Sino não tem total informado de R$ 0,00): sem compras nem registros, sai como as demais.
#  Se a fatura da competência inicial sair, a inicial avança para a primeira que restar.
# ------------------------------------------------------------------
AJUSTES_EXCLUSAO = ("descontar", "manter")


def _parcelas_da_compra(cursor, serie_id):
    """[(conta_id, posição, valor, competência)] das parcelas que existem, em ordem."""
    return cursor.execute("SELECT id, posicao, valor, substr(data_vencimento, 1, 7) FROM contas "
                          "WHERE serie_id = ? ORDER BY posicao", (serie_id,)).fetchall()


def _avancar_competencia_inicial(cursor, superconta_id, inicial_antes, tinha_fatura_na_inicial):
    """Se a operação removeu a fatura da competência inicial, a inicial passa à primeira competência
    que ainda tem fatura ou compra (a regra da migração v13: a primeira competência conhecida). Sem
    nenhum registro restante, ou se a inicial já não tinha fatura (um mês excluído por "Somente este
    mês" continua no período, D01), nada muda."""
    if not tinha_fatura_na_inicial or _fatura(cursor, superconta_id, inicial_antes) is not None:
        return
    conhecidas = {c for (c,) in cursor.execute("SELECT competencia FROM f1_faturas WHERE superconta_id = ?",
                                               (superconta_id,)).fetchall()}
    conhecidas |= set(_lancamentos_por_competencia(cursor, superconta_id))
    if conhecidas and min(conhecidas) > inicial_antes:
        cursor.execute("UPDATE f1_supercontas SET competencia_inicial = ? WHERE id = ?",
                       (min(conhecidas), superconta_id))


def excluir_parcelada(conta_id, ajuste):
    """
    Exclusão integral da compra parcelada da parcela `conta_id` (qualquer uma), com `ajuste`
    "descontar" ou "manter" (ver o bloco acima). Uma transação: as parcelas, a série, o
    parcelamento e os vínculos saem; os totais, a situação das faturas e a competência inicial
    mudam juntos -- ou nada muda. Recusas (nada gravado): AjusteDaExclusaoError,
    TotalNegativoNaExclusaoError (só "descontar") e ParcelaComPagamentosError. Devolve [].
    """
    if ajuste not in AJUSTES_EXCLUSAO:
        raise AjusteDaExclusaoError()
    lancamento = obter_lancamento(conta_id)
    if lancamento["tipo"] != "parcelada":
        raise ValorInvalidoError("Só compras parceladas são excluídas por inteiro.")
    superconta_id = lancamento["superconta_id"]

    def operacao(cursor):
        _exigir_credito(cursor, superconta_id)
        parcelas = _parcelas_da_compra(cursor, lancamento["serie_id"])
        ids = [p[0] for p in parcelas]
        if db._contas_com_pagamentos(cursor, f"id IN ({','.join('?' * len(ids))})", ids):
            raise ParcelaComPagamentosError()
        por_competencia = {}
        for _, _, valor, competencia in parcelas:
            por_competencia[competencia] = por_competencia.get(competencia, 0) + _centavos(valor)
        inicial_antes = _periodo(cursor, superconta_id)[0]
        tinha_fatura_na_inicial = _fatura(cursor, superconta_id, inicial_antes) is not None
        novos_totais, negativas = {}, []
        for competencia, valor in sorted(por_competencia.items()):
            fatura = _fatura(cursor, superconta_id, competencia)
            if fatura is None:
                continue
            conta_da_fatura_, informado, _ = fatura
            if informado is not None:
                if ajuste == "descontar":
                    novo = _centavos(informado) - valor
                    if novo < 0:
                        negativas.append(competencia)
                    else:
                        novos_totais[conta_da_fatura_] = novo
            elif ajuste == "manter" and _pago_centavos(cursor, conta_da_fatura_) > 0:
                atual = cursor.execute("SELECT valor FROM contas WHERE id = ?", (conta_da_fatura_,)).fetchone()[0]
                novos_totais[conta_da_fatura_] = _centavos(atual)
        if negativas:
            raise TotalNegativoNaExclusaoError(negativas)
        _excluir_contas_no_cursor(cursor, ids)
        for conta_da_fatura_, total in novos_totais.items():
            cursor.execute("UPDATE f1_faturas SET total_informado = ? WHERE conta_id = ?",
                           (_reais(total) if total > 0 else None, conta_da_fatura_))
        _sincronizar(cursor, superconta_id, permitir_abaixo_do_pago=True)
        _avancar_competencia_inicial(cursor, superconta_id, inicial_antes, tinha_fatura_na_inicial)
        return []

    return _executar(operacao)


def _estado_financeiro(cursor, superconta_id, competencia):
    """Situação de uma fatura para a prévia (centavos), ou None sem fatura."""
    fatura = _fatura(cursor, superconta_id, competencia)
    if fatura is None:
        return None
    conta_id, informado, status = fatura
    valor, vencimento = cursor.execute("SELECT valor, data_vencimento FROM contas WHERE id = ?",
                                       (conta_id,)).fetchone()
    total, pago = _centavos(valor), _pago_centavos(cursor, conta_id)
    if status == "pendente" and vencimento < db.date.today().isoformat():
        status = "atrasado"
    compras = _centavos(_total_de_lancamentos(cursor, superconta_id, competencia))
    return {"estimativa": informado is None, "total": total, "pago": pago, "saldo": max(0, total - pago),
            "pago_acima_do_total": max(0, pago - total), "status": status,
            "registros": _tem_registros_de_pagamento(cursor, conta_id), "compras": compras,
            "nao_detalhado": None if informado is None else max(0, total - compras)}


def _em_reais(estado):
    if estado is None:
        return None
    return {chave: (_reais(valor) if chave in ("total", "pago", "saldo", "pago_acima_do_total", "compras",
                                                "nao_detalhado") and valor is not None else valor)
            for chave, valor in estado.items()}


def previa_exclusao_parcelada(conta_id):
    """
    Só leitura: o que a exclusão integral faria, nas DUAS opções, calculado ao abrir o diálogo
    (a escolha só troca a lista exibida). Cada opção roda `excluir_parcelada` numa simulação
    desfeita no fim (o mesmo código da gravação: a prévia é o resultado). Devolve:
      {"nome", "quantidade" (do parcelamento original), "parcelas": [{posicao, competencia, valor}],
       "valor_total", "competencia_inicial",
       "opcoes": {"descontar"|"manter": {"recusa": texto} ou
                  {"faturas": [{competencia, parcelas: [(posição, valor)], valor, antes, depois,
                                removida, fixada, voltou_a_estimativa}],
                   "competencia_inicial"}}}
    `antes`/`depois`: estimativa, total, pago, saldo, pago_acima_do_total, status ("pago",
    "pendente", "atrasado"), registros (de pagamento, inclusive estornados), compras,
    nao_detalhado (None numa estimativa); `depois` None = a fatura sai. Valores em reais.
    """
    lancamento = obter_lancamento(conta_id)
    if lancamento["tipo"] != "parcelada":
        raise ValorInvalidoError("Só compras parceladas são excluídas por inteiro.")
    superconta_id = lancamento["superconta_id"]
    parcelas = _ler(lambda cursor: _parcelas_da_compra(cursor, lancamento["serie_id"]))
    competencias = sorted({p[3] for p in parcelas})
    opcoes = {}
    for ajuste in AJUSTES_EXCLUSAO:
        with _simulacao() as cursor:
            antes = {c: _estado_financeiro(cursor, superconta_id, c) for c in competencias}
            inicial = _periodo(cursor, superconta_id)[0]
            try:
                excluir_parcelada(conta_id, ajuste)
            except SupercontaError as recusa:
                opcoes[ajuste] = {"recusa": str(recusa)}
                continue
            depois = {c: _estado_financeiro(cursor, superconta_id, c) for c in competencias}
            inicial_depois = _periodo(cursor, superconta_id)[0]
        faturas = []
        for competencia in competencias:
            a, d = antes[competencia], depois[competencia]
            faturas.append({
                "competencia": competencia,
                "parcelas": [(p[1], p[2]) for p in parcelas if p[3] == competencia],
                "valor": _reais(sum(_centavos(p[2]) for p in parcelas if p[3] == competencia)),
                "antes": _em_reais(a), "depois": _em_reais(d), "removida": a is not None and d is None,
                "fixada": a is not None and d is not None and a["estimativa"] and not d["estimativa"],
                "voltou_a_estimativa": a is not None and d is not None and not a["estimativa"] and d["estimativa"],
            })
        opcoes[ajuste] = {"faturas": faturas, "competencia_inicial": (inicial, inicial_depois)}
    return {"nome": lancamento["nome"], "quantidade": lancamento["parcela"][1],
            "parcelas": [{"posicao": p[1], "competencia": p[3], "valor": p[2]} for p in parcelas],
            "valor_total": lancamento["valor_total"], "opcoes": opcoes}


# ------------------------------------------------------------------
#  P02: alteração da primeira fatura do parcelamento (superconta de crédito)
#
#  Todas as parcelas da compra mudam de competência juntas, numa transação, pela redistribuição dos
#  parcelamentos comuns (db._editar_parcelada_em_diante_no_cursor a partir da primeira parcela): a
#  compra, a série, o parcelamento e as parcelas continuam os mesmos (ids, posição, valores,
#  numeração, nome, categoria, descrição, data da compra e edições individuais). Regra única
#  aprovada (versão simplificada): os TOTAIS INFORMADOS NÃO MUDAM -- na origem, a parcela que sai
#  passa a compras não detalhadas; no destino, a que entra consome as compras não detalhadas e, sem
#  espaço, nada é gravado (FaturaSemEspacoError). Estimadas seguem o cálculo automático: são criadas
#  quando recebem parcela e saem quando ficam vazias e sem registros de pagamento. Uma estimada com
#  pagamento ativo que perde valor passa a ter total informado igual ao que tinha (o tratamento de
#  "Manter o total" da P01). Nenhum pagamento muda de fatura. A competência inicial recua (E3) ou
#  avança (P01); o encerramento da superconta é respeitado (ForaDoPeriodoError).
# ------------------------------------------------------------------
def _meses_entre(de, ate):
    """Quantos meses de `de` até `ate` ("AAAA-MM"; negativo para trás)."""
    (a1, m1), (a2, m2) = (map(int, de.split("-")), map(int, ate.split("-")))
    return (a2 * 12 + m2) - (a1 * 12 + m1)


def _exigir_parcelada(lancamento):
    if lancamento["tipo"] != "parcelada":
        raise ValorInvalidoError("Só compras parceladas têm primeira fatura do parcelamento.")


def alterar_primeira_fatura(conta_id, nova_competencia):
    """P02: a compra parcelada da parcela `conta_id` (qualquer uma) passa a começar na fatura de
    `nova_competencia` ("AAAA-MM"), anterior ou posterior. Uma transação; recusas sem gravar nada:
    PrimeiraFaturaIgualError, ForaDoPeriodoError, FaturaSemEspacoError, ParcelaComPagamentosError."""
    _validar_competencia(nova_competencia)
    lancamento = obter_lancamento(conta_id)
    _exigir_parcelada(lancamento)
    superconta_id, serie_id = lancamento["superconta_id"], lancamento["serie_id"]

    def operacao(cursor):
        _exigir_credito(cursor, superconta_id)
        parcelas = _parcelas_da_compra(cursor, serie_id)
        atual = parcelas[0][3]
        if nova_competencia == atual:
            raise PrimeiraFaturaIgualError()
        ids = [p[0] for p in parcelas]
        if db._contas_com_pagamentos(cursor, f"id IN ({','.join('?' * len(ids))})", ids):
            raise ParcelaComPagamentosError()
        deslocamento = _meses_entre(atual, nova_competencia)
        _exigir_no_periodo(cursor, superconta_id, [somar_meses(p[3], deslocamento) for p in parcelas])
        variacao = {}
        for _, _, valor, competencia in parcelas:
            variacao[competencia] = variacao.get(competencia, 0) - _centavos(valor)
            destino = somar_meses(competencia, deslocamento)
            variacao[destino] = variacao.get(destino, 0) + _centavos(valor)
        # P01 ("Manter o total"): estimada com pagamento ativo que perde valor fica com o total que tinha.
        fixar = {}
        for competencia, delta in variacao.items():
            fatura = _fatura(cursor, superconta_id, competencia)
            if delta < 0 and fatura is not None and fatura[1] is None and _pago_centavos(cursor, fatura[0]) > 0:
                fixar[fatura[0]] = _centavos(cursor.execute("SELECT valor FROM contas WHERE id = ?",
                                                            (fatura[0],)).fetchone()[0])
        inicial_antes = _periodo(cursor, superconta_id)[0]
        tinha_fatura_na_inicial = _fatura(cursor, superconta_id, inicial_antes) is not None
        antes = _lancamentos_por_competencia(cursor, superconta_id)
        _, _, dia = _dados_superconta(cursor, superconta_id)
        db._editar_parcelada_em_diante_no_cursor(cursor, parcelas[0][0], serie_id, parcelas[0][1],
                                                 data_vencimento=data_da_fatura(dia, nova_competencia))
        for conta_da_fatura_, total in fixar.items():
            cursor.execute("UPDATE f1_faturas SET total_informado = ? WHERE conta_id = ?",
                           (_reais(total) if total > 0 else None, conta_da_fatura_))
        try:
            _exigir_dentro_do_total(cursor, superconta_id, antes)  # D4: o total informado nunca sobe
        except CompraAcimaDoTotalError as recusa:
            raise FaturaSemEspacoError([{"competencia": f["competencia"], "falta": f["excedente"]}
                                        for f in recusa.faturas]) from None
        _sincronizar(cursor, superconta_id)
        _avancar_competencia_inicial(cursor, superconta_id, inicial_antes, tinha_fatura_na_inicial)
        return []

    return _executar(operacao)


def previa_alteracao_primeira_fatura(conta_id, nova_competencia):
    """
    Só leitura (P02): o que `alterar_primeira_fatura` faria, simulado e desfeito (a prévia é o
    resultado). Devolve {"nome", "quantidade", "parcelas", "valor_total", "primeira_atual", "nova",
    e "recusa" (texto) ou "faturas" + "competencia_inicial" (antes, depois)}. Cada fatura, em ordem:
    {competencia, grupo ("deixa", "continua" ou "recebe"), antes_parcelas / depois_parcelas
    [(posição, valor)], antes, depois (os estados de _estado_financeiro em reais; None = sem fatura),
    criada, removida, fixada, sem_alteracao_financeira}.
    """
    lancamento = obter_lancamento(conta_id)
    _exigir_parcelada(lancamento)
    superconta_id, serie_id = lancamento["superconta_id"], lancamento["serie_id"]
    parcelas = _ler(lambda cursor: _parcelas_da_compra(cursor, serie_id))
    base = {"nome": lancamento["nome"], "quantidade": lancamento["parcela"][1],
            "parcelas": [{"posicao": p[1], "competencia": p[3], "valor": p[2]} for p in parcelas],
            "valor_total": lancamento["valor_total"], "primeira_atual": parcelas[0][3], "nova": nova_competencia}
    try:
        _validar_competencia(nova_competencia)
        deslocamento = _meses_entre(parcelas[0][3], nova_competencia)
    except SupercontaError as recusa:
        return {**base, "recusa": str(recusa)}
    competencias = sorted({p[3] for p in parcelas} | {somar_meses(p[3], deslocamento) for p in parcelas})
    with _simulacao() as cursor:
        antes = {c: _estado_financeiro(cursor, superconta_id, c) for c in competencias}
        inicial = _periodo(cursor, superconta_id)[0]
        try:
            alterar_primeira_fatura(conta_id, nova_competencia)
        except SupercontaError as recusa:
            return {**base, "recusa": str(recusa)}
        depois = {c: _estado_financeiro(cursor, superconta_id, c) for c in competencias}
        inicial_depois = _periodo(cursor, superconta_id)[0]
        novas = _parcelas_da_compra(cursor, serie_id)
    financeiro = ("estimativa", "total", "pago", "saldo", "pago_acima_do_total", "status", "compras",
                  "nao_detalhado")
    faturas = []
    for competencia in competencias:
        a, d = antes[competencia], depois[competencia]
        antes_parcelas = [(p[1], p[2]) for p in parcelas if p[3] == competencia]
        depois_parcelas = [(p[1], p[2]) for p in novas if p[3] == competencia]
        faturas.append({
            "competencia": competencia,
            "grupo": "continua" if antes_parcelas and depois_parcelas else ("deixa" if antes_parcelas else "recebe"),
            "antes_parcelas": antes_parcelas, "depois_parcelas": depois_parcelas,
            "antes": _em_reais(a), "depois": _em_reais(d),
            "criada": a is None and d is not None, "removida": a is not None and d is None,
            "fixada": a is not None and d is not None and a["estimativa"] and not d["estimativa"],
            "sem_alteracao_financeira": a is not None and d is not None and all(a[k] == d[k] for k in financeiro),
        })
    return {**base, "faturas": faturas, "competencia_inicial": (inicial, inicial_depois)}

def encerrar_lancamento(conta_id):
    """Encerra uma recorrência (regra oficial 5.8, numa transação com a sincronização):
    a série para de gerar; as ocorrências POSTERIORES à selecionada e depois de
    max(vencimento dela, hoje) saem, salvo as pagas e as editadas (5.8). O passado nunca muda.
    D5 (13/11/2026; substitui a preservação parcial da F1-11): se alguma ocorrência desse
    intervalo estiver numa competência PROTEGIDA (fatura com registros de pagamento, ativos
    ou estornados), nada é encerrado (HistoricoProtegidoError)."""
    lancamento = obter_lancamento(conta_id)
    if lancamento["tipo"] == "parcelada":
        raise ValorInvalidoError("Uma compra parcelada se cancela; não se encerra.")
    if lancamento["serie_id"] is None:
        raise ValorInvalidoError("Compra única não tem recorrência.")
    superconta_id = lancamento["superconta_id"]

    def operacao(cursor):
        serie_id = lancamento["serie_id"]
        referencia, posicao = cursor.execute("SELECT data_vencimento, posicao FROM contas WHERE id = ?",
                                             (conta_id,)).fetchone()
        if cursor.execute("SELECT ativa FROM series_recorrencia WHERE id = ?", (serie_id,)).fetchone()[0] == 0:
            raise ValorInvalidoError("Esta recorrência já está encerrada.")
        corte = max(referencia, db.date.today().isoformat())
        protegidas = _competencias_protegidas(cursor, superconta_id)
        intervalo = cursor.execute(
            "SELECT id, substr(data_vencimento, 1, 7), posicao FROM contas WHERE serie_id = ? AND posicao > ? "
            "AND data_vencimento > ? ORDER BY posicao", (serie_id, posicao, corte)).fetchall()
        alcancadas = [comp for _, comp, _ in intervalo if comp in protegidas]
        if alcancadas:  # D5 (8.4): recusa total
            ultima = max(comp for comp in alcancadas)
            raise HistoricoProtegidoError(
                "O encerramento", alcancadas,
                f"Para encerrar, abra a compra na fatura de {_nome_da_competencia(ultima)} (ou depois) e encerre "
                "a partir dela.")
        ids = [i for (i,) in cursor.execute(
            f"""SELECT id FROM contas
                WHERE serie_id = ? AND posicao > ? AND data_vencimento > ? AND status != 'pago'
                  AND data_pagamento IS NULL AND editado_individualmente = 0
                  AND id NOT IN ({db._sql_contas_com_pagamentos(cursor)})""",
            (serie_id, posicao, corte)).fetchall()]
        _excluir_contas_no_cursor(cursor, ids)
        horizonte = cursor.execute("SELECT MAX(data_prevista) FROM contas WHERE serie_id = ?", (serie_id,)).fetchone()[0]
        cursor.execute("UPDATE series_recorrencia SET ativa = 0, horizonte_gerado_ate = COALESCE(?, horizonte_gerado_ate) "
                       "WHERE id = ?", (horizonte, serie_id))
        _sincronizar(cursor, superconta_id)
        return len(ids)

    return _executar(operacao)

def gerar_e_sincronizar(usuario_id, ate_competencia):
    """Geração sob demanda das séries das supercontas do usuário até
    `ate_competencia` (como Início faz com as séries comuns) e sincronização.
    D4 (7.2, 13/11/2026): uma ocorrência gerada assim numa fatura com total
    informado fica na competência e não muda o total; se passar dele, a fatura
    fica com "compras acima do total" (aviso; quitação integral bloqueada, parciais
    menores que o saldo permitidos) até o total ser revisado em Editar superconta
    ou as compras serem revistas."""
    if not _ler(lambda cursor: db._tabela_existe(cursor, "f1_lancamentos_series")):
        return
    series, supercontas = _ler(lambda cursor: (
        [l[0] for l in cursor.execute(
            "SELECT ls.serie_id FROM f1_lancamentos_series ls JOIN f1_supercontas s ON s.id = ls.superconta_id "
            "WHERE s.usuario_id = ?", (usuario_id,)).fetchall()],
        [l[0] for l in cursor.execute("SELECT id FROM f1_supercontas WHERE usuario_id = ?",
                                      (usuario_id,)).fetchall()],
    ))
    for serie_id in series:
        db.gerar_ocorrencias_sob_demanda(serie_id, ate_competencia)
    for superconta_id in supercontas:
        sincronizar(superconta_id)
