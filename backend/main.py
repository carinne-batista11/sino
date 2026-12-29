"""
main.py — App do Sino em Flet, conectado ao banco SQLite.
Tela de login/cadastro + tela de Categorias (CRUD).
"""

import asyncio
import math
import os
import re
import sys
import time
import traceback
from calendar import monthrange
from collections import Counter
from datetime import date, datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "database"))

import flet as ft
import flet_charts as fch
import db as database
import pagamentos  # Pagamentos parciais: pagamentos parciais
import supercontas  # F1: supercontas (ambiente isolado sobre a Sino 6.13.1)
import aviso_sonoro
import cores as modulo_cores
import documentos
import espacos
import fluxos_codigo
import limites

MESES_PT = [
    "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
]

# RF04/RF07 (5.11): chave de opção de Dropdown para "+ Nova categoria" nos
# seletores de categoria de Nova Conta/Editar Conta -- nunca colide com um
# categoria_id real (sempre str(int)) nem com "" ("Sem categoria").
SENTINELA_NOVA_CATEGORIA = "__nova__"

# RF18/5.12 (Fase D4): sugestões de emoji por nome de categoria pré-criada --
# dado só de apresentação (UI), por isso vive aqui e não em database/db.py.
# Baseado na tabela da seção 5.12 do ERS v5.0; a própria ERS declara esses
# valores como "proposta inicial de UX, não valores imutáveis". A linha
# "Casa" da ERS lista só 4 emojis (🏡 🏘️ 🏚️ 🏢) -- completada aqui com uma
# quinta opção coerente (🛋️) para manter 5 sugestões por categoria, como o
# restante da tabela já tem. Chaves normalizadas (minúsculas, sem espaços
# nas bordas) -- ver sugestoes_emoji_para.
# 6.13 (E1): chaves do catálogo de 16 categorias (a primeira sugestão é o ícone
# padrão de CATEGORIAS_PRE_CRIADAS, em database/db.py), mais as do catálogo
# anterior, inalteradas.
SUGESTOES_EMOJI_CATEGORIA = {
    "moradia": ["🏠", "🏡", "🏘️", "🏢", "🛋️"],
    "transporte": ["🚗", "🚌", "🚕", "🏍️", "⛽"],
    "lazer": ["🎡", "🏟️", "🏖️", "🎮", "🎳"],
    "estudos": ["📚", "📝", "🎓", "💻", "📖"],
    "esportes": ["🏋️", "⚽", "🏊", "🚴", "🎾"],
    "saúde": ["🏥", "💊", "🩺", "🩻", "💉"],
    "cartão de crédito": ["💳", "💵", "🪙", "💰", "🪪"],
    "beleza": ["💄", "💅🏻", "👗", "👟", "👜"],
    "assinaturas": ["📺", "🎬", "🎵", "🎮", "▶️"],
    "crianças": ["👶", "🧸", "🍼", "🎈", "🎒"],
    "outros": ["📦", "⭐", "❤️", "📌", "🔔"],
    "mercado": ["🛒", "🧺", "🥦", "🍎", "🥖"],
    "lanches": ["🍔", "🍕", "🌭", "🍟", "☕"],
    "animais": ["🐾", "🐕", "🐈", "🐇", "🦜"],
    "compras": ["🛍️", "🎁", "👗", "👟", "👜"],
    "finanças": ["💰", "💵", "🪙", "💳", "🏦"],
    # Nomes do catálogo anterior (até a 6.12): usuários já cadastrados continuam com eles
    # e mantêm as mesmas sugestões de antes.
    "casa": ["🏡", "🏘️", "🏚️", "🏢", "🛋️"],
    "automóvel": ["🚗", "🚕", "🏍️", "✈️", "🚃"],
    "faculdade": ["📚", "📋", "📝", "👩‍💻", "📖"],
    "academia": ["🏋🏻‍♀️", "⛹🏻‍♂️", "🛹", "🏊🏻‍♂️", "🚴🏻‍♂️"],
    "streaming": ["📽️", "🎥", "📺", "🍿", "🎬"],
    "creche": ["👶", "👧", "🧒", "🧸", "🚼"],
    "outro": ["💕", "🔨", "🐾", "🧳", "🛒"],
}


# Seletor geral de emojis (RF18/5.12, melhoria de UX pós-Bloco 1): catálogo
# próprio do Sino organizado em grupos, independente do nome digitado --
# garante acesso a um emoji pelo próprio app mesmo quando
# sugestoes_emoji_para não reconhece o nome. Configuração inicial de UX
# (mesmo espírito de PALETA_CORES_CATEGORIAS): dados puros, sem nenhuma
# lógica de renderização aqui -- a tela (abrir_seletor_emoji_geral, dentro
# de mostrar_tela_categorias) só lê esta lista. Editar/adicionar/remover/
# reordenar um grupo ou um emoji é só editar esta estrutura.
#
# "nome": rótulo do grupo, exibido pequeno e integrado ao contorno.
# "principais": exatamente 5 emojis, sempre visíveis com o grupo recolhido.
# "adicionais": só aparecem quando o grupo é expandido.
#
# Emojis podem se repetir entre grupos de propósito (ex.: ❤️ aparece em
# "Família", "Crianças" e "Outros") -- não há deduplicação global.
GRUPOS_EMOJI_CATEGORIA = [
    {
        "nome": "Finanças",
        "principais": ["💲", "💰", "🪙", "💳", "💸"],
        "adicionais": ["💵", "💴", "💶", "💷", "💱", "🤑", "💹", "📊", "🏦", "🪪", "⚖️", "🧾", "📈", "📉", "💼", "🏧", "🧮", "🏷️", "💎"],
    },
    {
        "nome": "Residencial",
        "principais": ["🏠", "🏡", "🏘️", "🏢", "🏨"],
        "adicionais": ["🏚️", "🏩", "🏬", "🏙️", "🏗️", "🛖", "🛋️", "🛏️", "🚪", "🪟", "🪑", "🛁", "🚿", "🚽", "🧹", "🧺", "🧽", "🪣", "🔑", "🔒", "💡", "🪴"],
    },
    {
        "nome": "Veículo",
        "principais": ["🚗", "🚕", "🚙", "🚌", "🏍️"],
        "adicionais": ["🚎", "🚓", "🚐", "🛻", "🚚", "🚛", "🚜", "🚲", "🛵", "✈️", "🚂", "🛳️", "🚆", "🚇", "🚄", "🚢", "⛵", "🚤", "🚁", "🛺", "🚘", "🛞", "⛽", "🅿️", "🚦", "🔧"],
    },
    {
        "nome": "Hospitalar",
        "principais": ["🏥", "🚑", "💊", "💉", "🩺"],
        "adicionais": ["🩻", "🤒", "😷", "🤧", "🤕", "🤢", "🩹", "🩼", "🦽", "🦷", "👓", "🧬", "🧪", "🌡️", "🩸", "❤️", "🫀", "🧠", "👩‍⚕️", "👨‍⚕️", "🧑‍⚕️"],
    },
    {
        "nome": "Pets",
        "principais": ["🐕", "🐈", "🐾", "🐇", "🦜"],
        "adicionais": ["🐩", "🐈‍⬛", "🐁", "🐿️", "🦮", "🐕‍🦺", "🐠", "🐴", "🐎", "🐶", "🐱", "🐹", "🐰", "🐭", "🐦", "🐟", "🐢", "🦎", "🐍", "🐸", "🐔", "🦆", "🦉", "🦔", "🦴"],
    },
    {
        "nome": "Estudos",
        "principais": ["📚", "📝", "💻", "🎓", "📖"],
        "adicionais": ["👩🏻‍💻", "🧑🏻‍💻", "📃", "📓", "📕", "📗", "📘", "📙", "📔", "📒", "📑", "📄", "📋", "✏️", "🖊️", "🖋️", "🖍️", "📏", "📐", "🏫", "🎒", "🧮", "🔬", "🔭", "🧪", "💡"],
    },
    {
        "nome": "Lazer",
        "principais": ["🎮", "🎬", "🎡", "🏖️", "🎨"],
        "adicionais": ["🎲", "🎳", "🏟️", "⛱️", "🎢", "🎠", "🎥", "🍿", "🎭", "🎤", "🎧", "🎵", "🎶", "🎸", "🎹", "🥁", "🎯", "🎰", "🧩", "♟️", "🃏", "🎴", "🎪", "🏕️", "📺", "📷", "📸", "🎉"],
    },
    {
        "nome": "Esportes",
        "principais": ["⚽", "🛼", "🏋️", "🏊", "🚴"],
        "adicionais": ["🏀", "🏈", "⚾", "🥎", "🎾", "🏐", "🏉", "🥏", "🎱", "🏓", "🏸", "🏒", "🏑", "🥍", "🏏", "⛳", "🥊", "🥋", "🎽", "🛹", "⛸️", "🎿", "🏂", "🤸", "🏃", "🧘", "🤾", "🏄", "🤽", "🤺", "🏆", "🥇", "🥈", "🥉"],
    },
    {
        "nome": "Alimentação",
        "principais": ["🍽️", "🍔", "🍕", "🍎", "☕"],
        "adicionais": ["🍴", "🥄", "🥢", "🍳", "🥘", "🍲", "🥗", "🍛", "🍝", "🍜", "🍣", "🍤", "🍱", "🍚", "🍟", "🌭", "🥪", "🌮", "🌯", "🥙", "🥩", "🍗", "🥓", "🥚", "🧀", "🥖", "🥐", "🍞", "🥞", "🧇", "🍌", "🍓", "🍇", "🥑", "🥦", "🍰", "🎂", "🍫", "🍪", "🍩", "🍦", "🫖", "🧃", "🥤"],
    },
    {
        "nome": "Compras",
        "principais": ["🛍️", "🛒", "👗", "👟", "🎁"],
        "adicionais": ["🏷️", "👕", "👚", "👖", "🩳", "👔", "👙", "🩱", "👘", "👠", "👞", "🥾", "👜", "👛", "🎒", "💍", "💎", "⌚", "🕶️", "👓", "💄", "🧴", "🧼", "🧸", "📱", "💻", "🎧", "📦"],
    },
    {
        "nome": "Família",
        "principais": ["👨‍👩‍👧", "👨‍👩‍👧‍👦", "👵", "👴", "👶"],
        "adicionais": ["👨‍👩‍👦", "👩‍👧", "👩‍👦", "👨‍👧", "👨‍👦", "👩", "👨", "🧑", "🧒", "👧", "👦", "👩‍🦰", "👨‍🦰", "👩‍🦳", "👨‍🦳", "🫂", "❤️", "💕", "🏡", "🎂", "🎁"],
    },
    {
        "nome": "Trabalho",
        "principais": ["💼", "🧑‍💻", "🏢", "📊", "📌"],
        "adicionais": ["👩‍💼", "👨‍💼", "🧑‍💼", "👩‍💻", "👨‍💻", "💻", "🖥️", "⌨️", "🖱️", "🖨️", "📱", "☎️", "📞", "📧", "📅", "🗓️", "📋", "📎", "🗂️", "📁", "📈", "🤝", "✍️", "🪪"],
    },
    {
        "nome": "Crianças",
        "principais": ["👶", "🧸", "🍼", "🎈", "🛝"],
        "adicionais": ["🪀", "🪁", "🎠", "🎡", "🎨", "🖍️", "📚", "🎒", "🏫", "🍭", "🍬", "🍪", "🎂", "🎁", "👕", "👟", "🛏️", "🛁", "🧩", "🎮", "⚽", "🚲", "🛴", "❤️"],
    },
    {
        "nome": "Serviços",
        "principais": ["🔧", "🔨", "🧰", "🧹", "⚙️"],
        "adicionais": ["🪛", "🪚", "🔩", "🛠️", "🪜", "🧽", "🧺", "🪣", "🧼", "🚿", "🔌", "💡", "🔑", "🔒", "✂️", "📞", "📦", "🚚", "👷", "🧑‍🔧", "👨‍🔧", "👩‍🔧", "🧑‍🍳", "🧑‍🏫", "🧑‍⚕️", "💇", "💅"],
    },
    {
        "nome": "Beleza e cuidados",
        "principais": ["💄", "💅", "💋", "🧴", "👠"],
        "adicionais": ["💇", "💇‍♀️", "💇‍♂️", "🧖", "🧖‍♀️", "🧖‍♂️", "💆", "💆‍♀️", "💆‍♂️", "👄", "🪞", "🪮", "✂️", "🧼", "🫧", "🚿", "🛁", "👗", "💍", "🕶️", "🌸", "✨"],
    },
    {
        "nome": "Tecnologia",
        "principais": ["📱", "💻", "📸", "🎧", "⌚"],
        "adicionais": ["🖥️", "⌨️", "🖱️", "🖨️", "📷", "📹", "🎥", "📺", "📡", "🔌", "🔋", "💾", "💿", "📀", "🎮", "🕹️", "📞", "☎️", "🤖", "⚙️"],
    },
    {
        "nome": "Assinaturas",
        "principais": ["📺", "🎬", "🎵", "🎮", "▶️"],
        "adicionais": ["🎧", "💻", "🖥️", "📚", "📰", "🗞️", "☁️", "📦", "🎥", "🍿", "🎙️", "📻", "🔔", "🔁", "🗓️", "💳"],
    },
    {
        "nome": "Viagens",
        "principais": ["✈️", "🧳", "🏨", "🗺️", "🏖️"],
        "adicionais": ["🚆", "🚂", "🚄", "🚗", "🚕", "🚌", "🚢", "🛳️", "⛵", "🚤", "🚁", "🛫", "🛬", "🏝️", "⛱️", "🏕️", "🏙️", "🌆", "🌇", "🗽", "🗼", "🏰", "🏯", "🎡", "📷", "📸", "🎒", "🧭", "🌍", "🌎", "🌏"],
    },
    {
        "nome": "Eventos e comemorações",
        "principais": ["🎉", "🎂", "🎁", "🎈", "💐"],
        "adicionais": ["🎊", "🥳", "🍰", "🧁", "🥂", "💍", "👰", "🤵", "💒", "🎓", "🪩", "🎶", "🎵", "🎤", "🎪", "🎀", "🪅", "🕯️", "🌹", "❤️", "💌", "🎟️", "📸", "✨", "🎇", "🎆"],
    },
    {
        "nome": "Outros",
        "principais": ["⭐", "❤️", "✨", "📌", "🔔"],
        "adicionais": ["🌟", "💫", "💖", "💕", "🩷", "🧡", "💛", "💚", "💙", "💜", "🖤", "🤍", "🤎", "🔥", "🌈", "☀️", "🌙", "☁️", "🌸", "🌻", "🍀", "🎯", "🏷️", "🔖", "📅", "🗓️", "⏰", "⏳", "🎉", "🎊", "🎁", "❗", "❓", "❕", "❔", "✅", "☑️", "➕", "➖", "🔵", "🟢", "🟡", "🟠", "🔴", "🟣", "⚪", "⚫", "🟤", "🔷", "🔶", "🔹", "🔸", "💠", "♻️"],
    },
]


def sugestoes_emoji_para(nome):
    """RF18 (5.12): 5 sugestões de emoji para um nome de categoria
    reconhecido, ou lista vazia se não houver sugestão específica (ERS:
    "sem sugestões pré-definidas específicas" para categorias do usuário).
    Comparação tolerante a diferenças simples de maiúsculas/minúsculas e
    espaços nas bordas -- nada além disso."""
    chave = (nome or "").strip().lower()
    return SUGESTOES_EMOJI_CATEGORIA.get(chave, [])


def formatar_moeda(valor):
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


TEXTO_VALOR_PENDENTE = "Valor pendente"
OPACIDADE_DESATIVADO = 0.38  # Sino 6.12 (Etapa 11): controle desativado distinguível em qualquer tema
TEXTO_INFORMAR_VALOR = "O valor desta ocorrência ainda não foi informado."
TEXTO_DIGITE_O_VALOR = "R$ 0,00 também é um valor."
TEXTO_AVISO_R5 = ("Numa recorrência de valor variável, “Este mês em diante” muda o valor só desta ocorrência e o "
                  "valor de referência da recorrência; as próximas mantêm o próprio valor ou continuam com "
                  "“Valor pendente”.")
TEXTO_AJUDA_VARIAVEL = "Com valor variável, as próximas ocorrências ficam com “Valor pendente”."
# Sino 6.12 (ajustes pós-validação manual, A/D): ações de Recorrência que gravam na hora.
TEXTO_SALVE_ANTES_DA_ACAO = ("Salve ou cancele as alterações desta tela antes de usar esta opção; "
                             "ela é aplicada na hora e as alterações não salvas seriam perdidas.")


def texto_do_valor(conta):
    """Sino 6.12 (Etapa 3): o valor de uma conta como texto -- "Valor pendente"
    quando ainda não foi informado (nunca "R$ 0,00"); um valor conhecido, mesmo
    0,00, sai formatado em reais. Em uso nas listas desde a Etapa 8."""
    valor = database.valor_conhecido(conta)
    return TEXTO_VALOR_PENDENTE if valor is None else formatar_moeda(valor)


def frase_valores_pendentes(quantidade):
    """Sino 6.12 (Etapa 8, V6/V7): contagem das contas com valor pendente (fora das somas)."""
    if quantidade == 1:
        return "1 conta com valor pendente"
    return f"{quantidade} contas com valor pendente"


def texto_total_proximas(proximas):
    """V6: total (saldo) das contas dos próximos 7 dias com valor conhecido; as com valor
    pendente são contadas, nunca somadas como R$ 0,00."""
    pendentes = database.quantidade_com_valor_pendente(proximas)
    conhecidas = [c for c in proximas if not c.get("valor_pendente")]
    partes = []
    if conhecidas:
        partes.append(f"Total de {formatar_moeda(sum(c['saldo'] for c in conhecidas))}")
    if pendentes:
        partes.append(frase_valores_pendentes(pendentes))
    return " · ".join(partes)


def texto_valor_do_periodo(total, pendentes):
    """V7: rótulo de uma barra ou categoria -- "Valor pendente" quando só há contas com
    valor pendente (nunca "R$ 0,00"); senão, o total conhecido e a contagem das pendentes."""
    if pendentes and not total:
        return TEXTO_VALOR_PENDENTE
    if pendentes:
        return f"{formatar_moeda(total)}\n+{pendentes} pendente{'s' if pendentes > 1 else ''}"
    return formatar_moeda(total)


def frase_vencimento_futuro(dias_delta):
    """RF11 (5.17): linguagem natural para uma conta pendente/a vencer -- só
    apresentação, não recalcula nem reinterpreta dias_delta."""
    if dias_delta == 0:
        return "vence hoje"
    if dias_delta == 1:
        return "vence amanhã"
    return f"vence em {dias_delta} dias"


def frase_vencimento_passado(dias_atraso):
    """RF11 (5.17): linguagem natural para uma conta atrasada. `dias_atraso`
    é a quantidade de dias já passados (positiva) -- quem chama já calcula
    isso a partir de dias_delta; esta função só formata o texto."""
    if dias_atraso == 1:
        return "venceu ontem"
    return f"venceu há {dias_atraso} dias"


def frase_resumo_proximas(quantidade):
    """RF17 (5.17): singular/plural correto para o resumo de contas que
    vencem nos próximos 7 dias."""
    if quantidade == 1:
        return "1 conta vence nos próximos 7 dias"
    return f"{quantidade} contas vencem nos próximos 7 dias"


def frase_recorrencia(frequencia, data_termino, variavel=False):
    """RF29 revisado (5.8, D7): frase contextual sobre a recorrência de uma
    série ativa, no lugar do texto genérico "Recorrente: Sim". Não trata o
    caso de série encerrada -- quem chama decide esse texto a partir de
    `ativa` (obter_info_serie), já que aqui a série é sempre ativa."""
    frequencia_texto = "mensalmente" if frequencia == "mensal" else "anualmente"
    # Sino 6.12 (Etapa 8): recorrência de valor variável.
    complemento = " O valor varia a cada ocorrência." if variavel else ""
    if data_termino:
        ano_t, mes_t = map(int, data_termino.split("-"))
        return (f"Esta conta se repete {frequencia_texto} até {MESES_PT[mes_t - 1].lower()} de {ano_t}."
                f"{complemento}")
    return f"Esta conta se repete {frequencia_texto} sem prazo definido para término.{complemento}"


def montar_mensagem_alteracao(nome_antigo, nome_novo, valor_antigo, valor_novo, data_antiga, data_nova,
                               categoria_nome_antiga=None, categoria_nome_nova=None,
                               status_antigo=None, status_novo=None,
                               data_pagamento_antiga=None, data_pagamento_nova=None,
                               recorrencia_acao=None, recorrencia_frequencia=None,
                               recorrencia_data_termino=None,
                               descricao_antiga=None, descricao_nova=None):
    """RF20/RF07 (5.6/5.11): frase em linguagem natural descrevendo somente os
    campos realmente alterados (nome, valor, data de vencimento, categoria,
    status/data de pagamento e/ou recorrência). `data_antiga`/`data_nova`
    são objetos `date`. `categoria_nome_antiga`/`categoria_nome_nova` são os
    NOMES já resolvidos da categoria (nunca IDs) -- `None` representa "sem
    categoria". `status_antigo`/`status_novo` são os valores de
    `contas.status` ("pago"/"pendente"/"atrasado"); `data_pagamento_antiga`/
    `data_pagamento_nova` são strings ISO ou `None`. `recorrencia_acao` é
    `None` (nada pendente) | "transformar" | "alterar_frequencia" |
    "encerrar" -- só chamada aqui DEPOIS que a operação estrutural
    correspondente já foi persistida com sucesso (nunca ao só configurar o
    rascunho). Retorna `None` quando nada mudou -- quem chama decide não
    exibir confirmação nenhuma nesse caso. Não inclui IDs nem o escopo da
    edição -- fora do escopo desta frase por decisão de produto.

    Troca de categoria (ambos os nomes preenchidos e diferentes) e mudança
    de data de pagamento SEM troca de status (conta continua paga, só a
    data muda) entram na mesma frase de "Você alterou ...", lado a lado com
    nome/valor/vencimento -- mesmo padrão, mesma pontuação (vírgulas + "e"
    antes do último item). Remoção/definição de categoria, qualquer
    TRANSIÇÃO de status (pendente/atrasado -> pago ou pago -> pendente) e
    qualquer ação de recorrência usam verbo próprio ("removeu"/"definiu"/
    "marcou"/"voltou"/"transformou"/"encerrou") que não combina com
    "alterou" -- por isso viram frases à parte, concatenadas com um espaço
    quando há também alterações que cabem na frase principal.

    Descrição (5.22), comparada já normalizada: alterar entra na frase
    principal ("a descrição", sem repetir o texto); adicionar e remover
    viram frases à parte, como a categoria."""
    partes = []
    if nome_antigo != nome_novo:
        partes.append(f"o nome de '{nome_antigo}' para '{nome_novo}'")
    if valor_antigo != valor_novo:
        # Sino 6.12 (Etapa 9): valor antigo None = "Valor pendente" (valor informado agora).
        antigo = TEXTO_VALOR_PENDENTE if valor_antigo is None else formatar_moeda(valor_antigo)
        partes.append(f"o valor de {antigo} para {formatar_moeda(valor_novo)}")
    if data_antiga != data_nova:
        partes.append(f"o vencimento de {data_antiga.strftime('%d/%m')} para {data_nova.strftime('%d/%m')}")

    frase_categoria_especial = None
    if categoria_nome_antiga != categoria_nome_nova:
        if categoria_nome_antiga is not None and categoria_nome_nova is not None:
            partes.append(f"a categoria de '{categoria_nome_antiga}' para '{categoria_nome_nova}'")
        elif categoria_nome_antiga is not None:
            frase_categoria_especial = f"Você removeu a categoria '{categoria_nome_antiga}'."
        else:
            frase_categoria_especial = f"Você definiu a categoria como '{categoria_nome_nova}'."

    frase_descricao_especial = None
    descricao_antiga = limites.normalizar_descricao(descricao_antiga)
    descricao_nova = limites.normalizar_descricao(descricao_nova)
    if descricao_antiga != descricao_nova:
        if descricao_antiga is not None and descricao_nova is not None:
            partes.append("a descrição")
        elif descricao_antiga is None:
            frase_descricao_especial = "Você adicionou uma descrição."
        else:
            frase_descricao_especial = "Você removeu a descrição."

    frase_status_especial = None
    estava_pago = status_antigo == "pago"
    esta_pago = status_novo == "pago"
    if status_antigo is not None and status_novo is not None and estava_pago != esta_pago:
        if esta_pago:
            if data_pagamento_nova:
                data_fmt = date.fromisoformat(data_pagamento_nova).strftime("%d/%m/%Y")
                frase_status_especial = f"Você marcou a conta como paga em {data_fmt}."
            else:
                frase_status_especial = "Você marcou a conta como paga."
        else:
            frase_status_especial = "Você voltou a conta para pendente."
    elif estava_pago and esta_pago and data_pagamento_antiga != data_pagamento_nova:
        if data_pagamento_antiga and data_pagamento_nova:
            antiga_fmt = date.fromisoformat(data_pagamento_antiga).strftime("%d/%m")
            nova_fmt = date.fromisoformat(data_pagamento_nova).strftime("%d/%m")
            partes.append(f"a data de pagamento de {antiga_fmt} para {nova_fmt}")

    def _frequencia_e_termino_em_texto(frequencia, termino):
        frequencia_texto = "mensalmente" if frequencia == "mensal" else "anualmente"
        if termino:
            ano_t, mes_t = map(int, termino.split("-"))
            termino_texto = f"até {MESES_PT[mes_t - 1].lower()} de {ano_t}"
        else:
            termino_texto = "sem data de término"
        return frequencia_texto, termino_texto

    frase_recorrencia_especial = None
    if recorrencia_acao == "transformar":
        frequencia_texto, termino_texto = _frequencia_e_termino_em_texto(
            recorrencia_frequencia, recorrencia_data_termino,
        )
        frase_recorrencia_especial = (
            f"Você transformou esta conta em recorrente ({frequencia_texto}, {termino_texto})."
        )
    elif recorrencia_acao == "alterar_frequencia":
        frequencia_texto, termino_texto = _frequencia_e_termino_em_texto(
            recorrencia_frequencia, recorrencia_data_termino,
        )
        frase_recorrencia_especial = (
            f"Você alterou a frequência da recorrência para {frequencia_texto}, {termino_texto}."
        )
    elif recorrencia_acao == "encerrar":
        frase_recorrencia_especial = "Você encerrou a recorrência desta conta."
    elif recorrencia_acao == "alterar_termino":  # 6.13 (melhoria B)
        if recorrencia_data_termino:
            ano_t, mes_t = map(int, recorrencia_data_termino.split("-"))
            frase_recorrencia_especial = (f"Você alterou o término da recorrência para "
                                          f"{MESES_PT[mes_t - 1].lower()} de {ano_t}.")
        else:
            frase_recorrencia_especial = "Você deixou a recorrência sem data de término."

    frase_alterou = None
    if partes:
        if len(partes) == 1:
            corpo = partes[0]
        else:
            corpo = f"{', '.join(partes[:-1])} e {partes[-1]}"
        frase_alterou = f"Você alterou {corpo}."

    frases = [
        f for f in (frase_alterou, frase_categoria_especial, frase_descricao_especial,
                    frase_status_especial, frase_recorrencia_especial)
        if f
    ]
    if not frases:
        return None
    return " ".join(frases)


def campos_alterados_edicao(nome_original, nome_novo, valor_original, valor_novo,
                            data_original, data_nova, categoria_original, categoria_nova,
                            descricao_original=None, descricao_nova=None):
    """RF20/5.6 (correção v6.0, Etapa 0): argumentos para
    `database.editar_conta_ocorrencia`/`editar_conta_serie` contendo SOMENTE
    os campos que o usuário realmente alterou -- um campo não alterado nunca
    é enviado, para não redefinir a âncora da série nem sobrescrever
    ocorrências futuras com valores próprios. `data_original`/`data_nova`
    são objetos `date`; categoria `None` = sem categoria (vira
    `remover_categoria=True` quando ela foi removida). Dicionário vazio
    quando nada propagável mudou.

    Descrição (5.22): comparada já normalizada (`limites.normalizar_descricao`)
    -- só espaços nas bordas não contam como alteração. Removida vira
    `remover_descricao=True` (mesmo motivo da categoria: `None` sozinho
    significa "não mexer")."""
    campos = {}
    if nome_novo != nome_original:
        campos["nome"] = nome_novo
    if valor_novo != valor_original:
        campos["valor"] = valor_novo
    if data_nova != data_original:
        campos["data_vencimento"] = data_nova.isoformat()
    if categoria_nova != categoria_original:
        if categoria_nova is None:
            campos["remover_categoria"] = True
        else:
            campos["categoria_id"] = categoria_nova
    descricao_original = limites.normalizar_descricao(descricao_original)
    descricao_nova = limites.normalizar_descricao(descricao_nova)
    if descricao_nova != descricao_original:
        if descricao_nova is None:
            campos["remover_descricao"] = True
        else:
            campos["descricao"] = descricao_nova
    return campos


def erro_de_limite(campo, texto, limite):
    """5.23: mensagem amigável se `texto` passar de `limite` caracteres
    percebidos (`limites.contar_caracteres`); `None` quando está dentro."""
    contagem = limites.contar_caracteres(texto)
    if contagem > limite:
        return limites.mensagem_limite(campo, limite, contagem)
    return None


def erro_de_nova_senha(senha):
    """5.33: mensagem amigável se `senha` não puder ser definida (mesma regra
    de `database.validar_nova_senha`); `None` quando pode. Nunca contém a senha."""
    try:
        database.validar_nova_senha(senha)
    except database.SenhaInvalidaError as erro:
        return str(erro)
    return None


def ler_email_digitado(campo):
    """
    v7.0 5.41 (M1: E1, E2, E4): limpeza única do e-mail digitado nas quatro
    telas -- tira os caracteres da lista E1 só das extremidades -- e, ao enviar
    o formulário, o campo passa a mostrar essa versão limpa (mesmo que outra
    validação impeça o envio). Nada do meio é removido.
    """
    limpo = espacos.limpar_email_digitado(campo.value or "")
    campo.value = limpo
    return limpo


def validar_email_digitado(limpo):
    """
    v7.0 5.41 (E3): (e-mail, None) para um novo endereço válido (Cadastro,
    "Esqueci minha senha" e novo e-mail em Ajustes) ou (None, mensagem). Um
    caractere da lista E1 no meio tem mensagem própria; o resto segue a regra
    compartilhada de formato, que não muda. Nada é consultado aqui.
    """
    if espacos.contem_caractere_e1(limpo):
        return None, espacos.MENSAGEM_EMAIL_COM_INVISIVEL_NO_MEIO
    try:
        return database.validar_email_novo(limpo), None
    except database.EmailInvalidoError as erro:
        return None, str(erro)


def mensagem_de_senha_recusada(mensagem, senha_digitada, email_digitado=None):
    """
    v7.0 5.42 (S1) e 5.41 (E3, só no login): orientações acrescentadas à
    mensagem de recusa, sem repeti-la -- caractere da lista E1 no meio do
    e-mail digitado e no início ou no fim da senha digitada. Dependem só do
    que foi digitado (nunca da existência da conta); a senha não é alterada.
    """
    linhas = [mensagem]
    if email_digitado is not None and espacos.email_com_invisivel_no_meio(email_digitado):
        linhas.append(espacos.MENSAGEM_EMAIL_COM_INVISIVEL_NO_MEIO)
    if espacos.tem_caractere_e1_nas_pontas(senha_digitada):
        linhas.append(espacos.MENSAGEM_SENHA_COM_INVISIVEL_NAS_PONTAS)
    return "\n".join(linhas)


def texto_contador(texto, limite):
    """Contador exibido junto ao campo, por grafemas (ex.: "12/30")."""
    return f"{limites.contar_caracteres(texto)}/{limite}"


def texto_para_limite(campo, texto):
    """Texto como será contado e gravado: descrição normalizada, nomes com strip."""
    if campo == "descricao":
        return limites.normalizar_descricao(texto)
    return (texto or "").strip()


def atualizar_contador_de_limite(controle, campo, limite, mostrar_contador=True):
    """5.23: contador pelos grafemas do valor VISÍVEL (bruto, com espaços e
    quebras de linha) -- o mesmo que o bloqueio da digitação usa -- e, se o
    texto que seria gravado (normalizado) passar do limite, a mensagem
    amigável no campo. Nunca altera `controle.value` (P4: nada é cortado).
    Com `mostrar_contador=False` (5.46, nome do usuário), o contador fica
    sempre oculto; a mensagem de limite continua."""
    controle.counter = texto_contador(controle.value, limite) if mostrar_contador else None
    controle.error = erro_de_limite(campo, texto_para_limite(campo, controle.value), limite)


MENSAGEM_LIMITE_ATINGIDO = "Limite atingido"


def edicao_dentro_do_limite(anterior, novo, limite):
    """
    5.23: uma edição (digitação, colagem, substituição da seleção) é aceita
    se o valor visível resultante couber no limite ou, num dado antigo que
    já estava acima dele, se REDUZIR a contagem -- apagar ou substituir por
    menos continua possível até o texto se adequar (P4).

    Conta os grafemas do valor bruto do campo, inclusive espaços nas bordas
    e quebras de linha: com o contador em 30/30, qualquer 31º grafema é
    recusado. A normalização (strip) continua valendo ao salvar e na
    persistência, que validam o texto normalizado.
    """
    contagem_nova = limites.contar_caracteres(novo)
    return contagem_nova <= limite or contagem_nova < limites.contar_caracteres(anterior)


def cursor_apos_recusa(anterior, novo):
    """
    Posição do cursor (em unidades UTF-16, como o Flutter conta) ao
    restaurar `anterior` depois de recusar `novo`: onde a edição recusada
    começou (fim do prefixo comum), recuada até a fronteira de grafema mais
    próxima -- o cursor nunca fica no meio de um emoji composto.
    """
    anterior = anterior or ""
    novo = novo or ""
    prefixo = 0
    while prefixo < min(len(anterior), len(novo)) and anterior[prefixo] == novo[prefixo]:
        prefixo += 1
    posicao = 0
    for grafema in limites.grafemas(anterior):
        if posicao + len(grafema) > prefixo:
            break
        posicao += len(grafema)
    return len(anterior[:posicao].encode("utf-16-le")) // 2


class LimiteDoCampo:
    """
    Liga a um TextField o contador por grafemas e o bloqueio do limite
    (5.23). Uma edição que ultrapassaria o limite é recusada inteira: o
    campo volta ao último valor válido (nada é cortado, então um emoji
    composto nunca fica pela metade), o cursor volta para onde a edição
    começou e o campo mostra "Limite atingido". Usado em vez de
    `max_length`, que truncaria o texto colado e um dado antigo acima do
    limite ao editar.

    Cada recusa também pede um som curto a `aviso` (por padrão
    `aviso_sonoro.aviso_limite`, melhor esforço, sem bloquear a interface).

    `mostrar_contador=False` (5.46, nome do usuário no Cadastro e em Editar
    nome) oculta o contador em todos os estados; limite, recusa, "Limite
    atingido", som e mensagem de limite continuam iguais.
    """

    def __init__(self, controle, campo, limite, ao_mudar=None, aviso=None, mostrar_contador=True):
        self.controle = controle
        self.campo = campo
        self.limite = limite
        self.mostrar_contador = mostrar_contador
        self.ao_mudar = ao_mudar
        self.aviso = aviso if aviso is not None else aviso_sonoro.aviso_limite
        controle.on_change = self.tratar_mudanca
        self.sincronizar()

    def sincronizar(self):
        """Adota o valor atual do campo como o último válido (abertura do
        formulário ou valor definido pelo código)."""
        self.ultimo_valor = self.controle.value or ""
        self.controle.helper = None
        atualizar_contador_de_limite(self.controle, self.campo, self.limite, self.mostrar_contador)

    def tratar_mudanca(self, e):
        novo = self.controle.value or ""
        if edicao_dentro_do_limite(self.ultimo_valor, novo, self.limite):
            self.ultimo_valor = novo
            self.controle.helper = None
            atualizar_contador_de_limite(self.controle, self.campo, self.limite, self.mostrar_contador)
            if self.ao_mudar is not None:
                self.ao_mudar(e)
        else:
            cursor = cursor_apos_recusa(self.ultimo_valor, novo)
            self.controle.value = self.ultimo_valor
            self.controle.selection = ft.TextSelection(base_offset=cursor, extent_offset=cursor)
            self.controle.helper = MENSAGEM_LIMITE_ATINGIDO
            atualizar_contador_de_limite(self.controle, self.campo, self.limite, self.mostrar_contador)
            self.aviso.tocar()
        e.page.update()


def ligar_contador_de_limite(controle, campo, limite, ao_mudar=None, aviso=None, mostrar_contador=True):
    """Contador por grafemas e bloqueio do limite em `controle` (ver
    `LimiteDoCampo`); `ao_mudar` só é chamado para edições aceitas.
    `mostrar_contador=False` só no nome do usuário (5.46)."""
    return LimiteDoCampo(controle, campo, limite, ao_mudar, aviso, mostrar_contador)


def resumo_do_mes(contas):
    """
    RF12/5.16 (Etapa 3): (total, pago, pendente) das contas do mês. O total
    soma TODAS as contas, independentemente do status -- marcar ou
    desmarcar uma conta como paga só move o valor entre pago e pendente.
    Atrasadas contam como pendentes (e no mês do vencimento).
    """
    total = database.soma_dos_valores_conhecidos(contas)  # Sino 6.12: pendentes ficam de fora
    # Pagamentos parciais: o pago inclui os pagamentos parciais das contas em aberto.
    pago = sum(c["valor"] if c["status"] == "pago" else c.get("total_pago", 0) for c in contas)
    return total, pago, total - pago


def ordenar_contas_do_mes(contas):
    """Ordem da lista do mês: atrasadas primeiro, depois por vencimento."""
    return sorted(contas, key=lambda c: (0 if c["status"] == "atrasado" else 1, c["data_vencimento"]))


def posicoes_de_contas_iguais(contas):
    """
    RNF14 (Sino 6.9.1, grupo A): "1 de 2", "2 de 2"... para as contas da lista
    exibida que tenham o mesmo nome e o mesmo vencimento (indistinguíveis no
    nome acessível); None para as demais. Segue a ordem recebida, sem reordenar
    e sem guardar nada: é a posição na lista, não uma identidade da conta.
    """
    def chave(c):
        return c["nome"], c["data_vencimento"]

    totais = Counter(chave(c) for c in contas)
    vistas = Counter()
    posicoes = []
    for c in contas:
        if totais[chave(c)] > 1:
            vistas[chave(c)] += 1
            posicoes.append(f"{vistas[chave(c)]} de {totais[chave(c)]}")
        else:
            posicoes.append(None)
    return posicoes


FILTROS_DE_STATUS = (
    ("todas", "Todas"), ("pendentes", "Pendentes"), ("pagas", "Pagas"), ("atrasadas", "Atrasadas"),
)


def filtrar_por_status(contas, filtro):
    """RF09/5.21: filtro da tela Ver status (as contas já são as do mês)."""
    status = {"pendentes": "pendente", "pagas": "pago", "atrasadas": "atrasado"}.get(filtro)
    return list(contas) if status is None else [c for c in contas if c["status"] == status]


TEXTO_NAO_RECORRENTE = "Esta conta não é recorrente."


# 6.13 (melhoria B): textos do diálogo "Alterar término da recorrência".
TEXTO_AVISO_RECRIACAO_TERMINO = ("Ao prorrogar ou remover o término, ocorrências que tinham sido excluídas "
                                 "poderão voltar a ser geradas.")
TEXTO_TERMINO_COM_VENCIMENTO_EM_DIANTE = database.MENSAGEM_TERMINO_COM_VENCIMENTO_EM_DIANTE  # B5 (fonte: banco)


def texto_ocorrencias_excluidas_no_termino(quantidade):
    if quantidade == 1:
        return "1 ocorrência sem pagamentos depois do novo término será excluída ao salvar."
    return f"{quantidade} ocorrências sem pagamentos depois do novo término serão excluídas ao salvar."


def texto_ocorrencias_preservadas_no_termino(vencimentos):
    """B3: os vencimentos (ISO) das que ficam além do novo término por histórico protegido."""
    datas = ", ".join(date.fromisoformat(v).strftime("%d/%m/%Y") for v in vencimentos)
    if len(vencimentos) == 1:
        return ("Esta ocorrência tem pagamentos ou edição individual e continuará registrada depois "
                f"do novo término: {datas}.")
    return ("Estas ocorrências têm pagamentos ou edição individual e continuarão registradas depois "
            f"do novo término: {datas}.")


def resumo_curto_recorrencia(tipo, variavel=False, data_termino=None, parcelas=None):
    """6.13 (Editar conta): resumo curto do campo Recorrência, no padrão da Nova conta.
    tipo: "unica", "parcelada", "mensal" ou "anual"; data_termino "AAAA-MM" ou None.
    Ex.: "Única · Sem repetição", "Parcelada · 11 parcelas", "Mensal · Fixo · Até set/2027".
    A frase longa continua nos Detalhes e nos diálogos."""
    if tipo == "unica":
        return "Única · Sem repetição"
    if tipo == "parcelada":
        return f"Parcelada · {parcelas} parcelas"
    if data_termino:
        ano, mes = map(int, data_termino.split("-"))
        termino = f"Até {MESES_PT[mes - 1][:3].lower()}/{ano}"
    else:
        termino = "Sem término"
    return " · ".join(("Mensal" if tipo == "mensal" else "Anual", "Variável" if variavel else "Fixo", termino))
# Sino 6.10 (visual de Editar): um só raio para campos, painéis e botões do formulário.
RAIO_EDICAO = 10
# ERS v7.0 5.43 (M2, U2): orientação de Início para o usuário sem nenhuma conta.
TEXTO_USUARIO_SEM_CONTAS = "Registre suas primeiras contas e tenha tudo sob controle."
# Etapa 10 (8.4): Detalhes mostra sempre os mesmos campos; sem informação,
# o campo exibe o texto de ausência no cinza secundário.
TEXTO_SEM_PARCELAS = "Não há parcelas"
TEXTO_SEM_DESCRICAO = "Sem descrição"


def identificacao_categoria(categoria):
    """
    Etapa 4 (8.4): como a categoria identifica a conta em Detalhes. `None`
    = "Sem categoria" (cinza, sem emoji nem substituto). Uma categoria sem
    emoji ou sem cor mantém o próprio nome, com apresentação neutra.
    """
    if categoria is None:
        return {"nome": "Sem categoria", "emoji": None, "cor": None, "sem_categoria": True}
    return {"nome": categoria["nome"], "emoji": categoria.get("icone") or None,
            "cor": categoria.get("cor") or None, "sem_categoria": False}


def status_para_detalhes(conta, hoje):
    """
    Etapa 4 (8.4): status e ação de pagamento lado a lado em Detalhes.
    Três status (Atrasado, Pendente, Pago); vencer hoje continua Pendente
    ("Vence hoje" é informação de vencimento, `vence_hoje`).
    """
    vencimento = date.fromisoformat(conta["data_vencimento"])
    if conta["status"] == "pago":
        rotulo = "🟢 Pago"
        if conta.get("data_pagamento"):
            rotulo += f" em {date.fromisoformat(conta['data_pagamento']).strftime('%d/%m/%Y')}"
        return {"status": "pago", "rotulo": rotulo, "acao": "Desmarcar como paga", "vence_hoje": False}
    if conta["status"] == "atrasado":
        return {"status": "atrasado", "rotulo": "🔴 Atrasado", "acao": "Marcar como paga", "vence_hoje": False}
    return {"status": "pendente", "rotulo": "Pendente", "acao": "Marcar como paga",
            "vence_hoje": vencimento == hoje}


def status_ao_desmarcar(conta, hoje):
    """Status de uma conta que volta a ficar em aberto: atrasada se o
    vencimento real já passou, pendente caso contrário (5.10)."""
    return "atrasado" if date.fromisoformat(conta["data_vencimento"]) < hoje else "pendente"


def texto_recorrencia_detalhes(serie_ativa, info_serie, variavel=False):
    """Frase de recorrência: série ativa -> frase contextual; conta única ou
    série encerrada (tratada como avulsa, 5.8) -> TEXTO_NAO_RECORRENTE."""
    if serie_ativa:
        return frase_recorrencia(info_serie["frequencia"], info_serie["data_termino"], variavel)
    return TEXTO_NAO_RECORRENTE


def frase_parcelamento(total, data_termino):
    """Sino 6.12 (Etapa 6): frase de "Recorrência" de uma conta parcelada (Detalhes e Editar)."""
    ano, mes = map(int, data_termino.split("-"))
    return f"Esta conta é parcelada em {total} parcelas mensais, até {MESES_PT[mes - 1].lower()} de {ano}."


def linhas_da_previa_de_parcelas(previa):
    """Sino 6.12 (Etapa 6): uma linha por parcela da prévia (`database.previa_parcelamento`)."""
    linhas = []
    for parcela in previa:
        ano, mes, dia = parcela["vencimento"].split("-")
        linhas.append(f"Parcela {parcela['posicao']} de {parcela['quantidade']} · {dia}/{mes}/{ano} · "
                      f"{formatar_moeda(parcela['valor'])}")
    return linhas


OPCOES_DE_PARCELAS = [str(n) for n in range(database.MINIMO_PARCELAS, database.MAXIMO_PARCELAS + 1)]


# PROTÓTIPO 6.13 (10/11/2026, Nova conta): textos das faixas de cada modalidade e da Superconta
# (só visual; nenhuma regra nova). Referências: novaconta_unica.png, novaconta_parcela.png,
# novaconta_recorrencia.png e novatelacriarconta_superconta.png.
FAIXAS_NOVA_CONTA = {
    "unica": ("Conta única", "A despesa é registrada uma única vez, pelo valor informado."),
    "parcelada": ("Conta parcelada", "Divida o valor total em parcelas mensais."),
    "mensal": ("Conta recorrente mensal", "A despesa se repete todos os meses, com ou sem data de término."),
    "anual": ("Conta recorrente anual", "A despesa se repete todos os anos, com ou sem data de término."),
}
TITULO_SUPERCONTA_EM_DESENVOLVIMENTO = "Supercontas em desenvolvimento"
TEXTO_SUPERCONTA_EM_DESENVOLVIMENTO = (
    "Organize suas faturas, registre compras únicas, parceladas ou recorrentes e acompanhe seus gastos em um "
    "só lugar. As supercontas estarão disponíveis na próxima versão do Sino.")
TEXTO_SUPERCONTA_FAIXA = ("Representa uma fatura (ex.: cartão de crédito). Ela não possui recorrência própria. "
                          "As compras, parcelas e recorrências são cadastradas depois de salvar.")
TEXTO_SUPERCONTA_NOTA = ("A superconta não possui recorrência própria. As recorrências, parcelas e demais regras "
                         "serão definidas nas compras relacionadas.")
TEXTO_SEM_ESTIMATIVA_PARCELAS = "Informe o valor total para ver o valor de cada parcela."


# Protótipo 6.13: abaixo desta largura, os cartões de tipo põem o ícone acima do nome.
LARGURA_TIPOS_EMPILHADOS = 520


def tipos_da_conta_empilhados(largura_pagina):
    """True: ícone acima do nome nos cartões de tipo. Largura desconhecida conta como larga."""
    return isinstance(largura_pagina, (int, float)) and 0 < largura_pagina < LARGURA_TIPOS_EMPILHADOS


# Protótipo 6.13 (2ª rodada, referência tela_mensal_anual.png): Tipo de valor como um campo, com
# Valor fixo | Valor variável dentro dele e um "i" em cada opção. Textos sem "ocorrência".
TEXTOS_TIPO_DE_VALOR = {
    "mensal": {"fixo": "O mesmo valor todos os meses.", "variavel": "O valor pode mudar a cada mês."},
    "anual": {"fixo": "O mesmo valor todos os anos.", "variavel": "O valor pode mudar a cada ano."},
}
ROTULO_VALOR_RECORRENTE = {"mensal": "Valor do primeiro mês", "anual": "Valor do primeiro ano"}
# Medidas do formulário da Nova conta usadas para saber a largura de um campo. A margem lateral
# real é 44 px de cada lado (medida nas capturas: 20 do Container da tela + 24 da vista da página).
MARGEM_NOVA_CONTA = 44
ESPACO_COLUNAS_NOVA_CONTA = 12
INICIO_DUAS_COLUNAS = 576  # breakpoint "sm" do ResponsiveRow
# Largura mínima do campo Tipo de valor para as duas opções lado a lado: com o ícone do campo
# e, abaixo disso, sem ele. Menor que a compacta, uma opção fica sobre a outra.
LARGURA_TIPO_DE_VALOR_COM_ICONE = 400
LARGURA_TIPO_DE_VALOR_COMPACTA = 330


def disposicao_tipo_de_valor(largura_pagina):
    """(linha_inteira, forma) do campo Tipo de valor; forma: "com_icone", "compacta" ou "empilhada".

    Em duas colunas, se a meia coluna não comporta as opções lado a lado, o campo ocupa a linha
    inteira (nunca fica mais alto que o vizinho). Largura desconhecida conta como larga.
    """
    if not isinstance(largura_pagina, (int, float)) or largura_pagina <= 0:
        return False, "com_icone"
    util = largura_pagina - 2 * MARGEM_NOVA_CONTA
    linha_inteira = False
    campo = util
    if largura_pagina >= INICIO_DUAS_COLUNAS:
        campo = (util - ESPACO_COLUNAS_NOVA_CONTA) / 2
        if campo < LARGURA_TIPO_DE_VALOR_COMPACTA:
            campo, linha_inteira = util, True
    if campo >= LARGURA_TIPO_DE_VALOR_COM_ICONE:
        return linha_inteira, "com_icone"
    return linha_inteira, "compacta" if campo >= LARGURA_TIPO_DE_VALOR_COMPACTA else "empilhada"


def quantidade_de_parcelas(texto):
    """Quantidade digitada, se for um número de 2 a 36; senão None (vazio, não numérico, fora dos limites)."""
    texto = (texto or "").strip()
    if not (texto.isascii() and texto.isdigit()):
        return None
    quantidade = int(texto)
    return quantidade if database.MINIMO_PARCELAS <= quantidade <= database.MAXIMO_PARCELAS else None


def base_das_setas_de_parcelas(texto, ultimo_valido):
    """Número de onde as setas partem: o digitado (mesmo fora dos limites) ou, sem número, o último válido."""
    texto = (texto or "").strip()
    return int(texto) if texto.isascii() and texto.isdigit() else ultimo_valido


def passo_de_parcelas(texto, ultimo_valido, delta):
    """Quantidade depois de uma seta (+1 ou -1), sempre dentro de 2 a 36."""
    base = base_das_setas_de_parcelas(texto, ultimo_valido)
    return max(database.MINIMO_PARCELAS, min(database.MAXIMO_PARCELAS, base + delta))


def valor_do_campo_estimado(resumo):
    """Texto do campo Valor por parcela (estimado): o valor das parcelas e, se a 1ª for diferente (D3), ela."""
    if resumo["valor"] is None:
        return "—"
    if resumo["primeira"] is None:
        return formatar_moeda(resumo["valor"])
    return f"{formatar_moeda(resumo['valor'])} (1ª: {formatar_moeda(resumo['primeira'])})"


def resumo_estimado_das_parcelas(valor_total, quantidade):
    """PROTÓTIPO 6.13: valor por parcela mostrado na Nova conta (Parcelada), só cálculo.

    Usa exatamente `database.dividir_em_parcelas` (D3: diferença de centavos na 1ª parcela) e as
    mesmas condições de `database.previa_parcelamento` (2 a 36 parcelas, total positivo e de pelo
    menos 1 centavo por parcela). Sem estimativa possível: {"frase": motivo, "valor": None}.
    """
    if valor_total is None or not isinstance(quantidade, int) or not (
            database.MINIMO_PARCELAS <= quantidade <= database.MAXIMO_PARCELAS):
        return {"valor": None, "primeira": None, "frase": TEXTO_SEM_ESTIMATIVA_PARCELAS}
    total = database.centavos_de(valor_total)
    if total < quantidade:
        return {"valor": None, "primeira": None, "frase": database.MENSAGEM_VALOR_PEQUENO_PARA_PARCELAS}
    valores = database.dividir_em_parcelas(total, quantidade)
    primeira, demais = valores[0] / 100, valores[-1] / 100
    if valores[0] == valores[-1]:
        frase = f"Serão registradas {quantidade} parcelas de {formatar_moeda(demais)}, com vencimento mensal."
    else:
        frase = (f"Serão registradas {quantidade} parcelas, com vencimento mensal: a 1ª de "
                 f"{formatar_moeda(primeira)} e as demais de {formatar_moeda(demais)}.")
    return {"valor": demais, "primeira": primeira if valores[0] != valores[-1] else None, "frase": frase}


def texto_parcela(parcela):
    """(posição, total) -> "Parcela X de Y"; total None -> "Parcela X"."""
    posicao, total = parcela
    return f"Parcela {posicao} de {total}" if total is not None else f"Parcela {posicao}"


def texto_ocorrencia(posicao, total):
    """Sino 6.12 (D1): recorrência mensal/anual -> "Ocorrência X de Y"; sem término, "Ocorrência X"."""
    return f"Ocorrência {posicao} de {total}" if total is not None else f"Ocorrência {posicao}"


def texto_identificacao(identificacao):
    """Sino 6.12 (D1): "Parcela X de Y" (parcelamento) ou "Ocorrência X de Y" (recorrência),
    a partir de `database.obter_identificacao`."""
    if identificacao["tipo"] == "parcela":
        return texto_parcela((identificacao["posicao"], identificacao["total"]))
    return texto_ocorrencia(identificacao["posicao"], identificacao["total"])


def rotulo_identificacao(identificacao):
    """Rótulo do campo nos Detalhes: "Ocorrência" numa recorrência; "Parcela" num
    parcelamento e numa conta Única (que mostra "Não há parcelas")."""
    return "Ocorrência" if identificacao is not None and identificacao["tipo"] == "ocorrencia" else "Parcela"


MESES_ABREVIADOS = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]


def linhas_dados_da_exclusao(resumo):
    """Aviso da exclusão da conta (5.39): uma linha por tipo de dado, no singular ou no plural."""
    def quantidade(n, singular, plural):
        return f"{n} {singular if n == 1 else plural}"

    return [
        quantidade(resumo["contas"], "conta registrada", "contas registradas"),
        quantidade(resumo["series"], "série recorrente", "séries recorrentes"),
        quantidade(resumo["categorias"], "categoria", "categorias"),
    ]


def formatar_percentual(valor):
    """5.28: casa decimal só quando necessária -- 42%, 24,5%, 8,3%."""
    arredondado = round(valor + 0.0, 1)
    if arredondado == int(arredondado):
        return f"{int(arredondado)}%"
    return f"{arredondado:.1f}%".replace(".", ",")


def percentual_da_categoria(valor, total):
    """GR01 (27/11/2026): percentual de uma categoria sobre o TOTAL do período, no formato de 5.28; uma fatia
    com valor que arredondaria para 0% aparece como "< 0,1%" (nunca "0%" para um gasto real)."""
    if not valor or not total:
        return "—"
    percentual = valor / total * 100
    if 0 < percentual < 0.05:
        return "< 0,1%"
    return formatar_percentual(percentual)


def percentual_de(parte, total):
    return 0.0 if not total else parte / total * 100


def mes_anterior(ano, mes):
    return (ano - 1, 12) if mes == 1 else (ano, mes - 1)


def intervalo_do_periodo(modo, ano, mes=None):
    """(início, fim) ISO do mês ou do ano."""
    if modo == "anual":
        return f"{ano:04d}-01-01", f"{ano:04d}-12-31"
    return f"{ano:04d}-{mes:02d}-01", f"{ano:04d}-{mes:02d}-{monthrange(ano, mes)[1]:02d}"


def rotulo_periodo(modo, ano, mes=None):
    return str(ano) if modo == "anual" else f"{MESES_PT[mes - 1]} de {ano}"


def competencia_da_ocorrencia(data_vencimento):
    """Sino 6.10 (Editar conta): "Outubro de 2026" -- mês e ano da ocorrência
    pelo vencimento GRAVADO, o mesmo critério que põe a conta na lista de cada
    mês (listar_contas filtra por data_vencimento). Nunca o mês atual do
    sistema nem o do pagamento."""
    vencimento = date.fromisoformat(data_vencimento)
    return rotulo_periodo("mensal", vencimento.year, vencimento.month)


def faixa_de_anos(anos_com_contas, ano_atual, ano_exibido):
    """
    v7.0 5.44 (M3-2): (primeiro, último) ano do seletor de mês e ano de Início:
    do menor entre o ano atual e o primeiro ano com contas até o maior entre o
    ano atual + 5 e o último ano com contas. Inclui também o ano exibido em
    Início (as setas de mês são livres e podem levar para fora da faixa).
    """
    anos = list(anos_com_contas) + [ano_exibido]
    return min([ano_atual] + anos), max([ano_atual + 5] + anos)


def nome_do_mes_no_seletor(ano, mes, exibido, de_hoje):
    """v7.0 5.44 (M3-4): nome acessível de um mês do seletor, com os estados."""
    estados = (["exibido"] if exibido else []) + (["mês atual"] if de_hoje else [])
    return ", ".join([rotulo_periodo("mensal", ano, mes)] + estados)


def janela_seis_meses(ano, mes):
    """RF21: o mês (ano, mes) e os cinco anteriores, em ordem."""
    meses = [(ano, mes)]
    while len(meses) < 6:
        meses.insert(0, mes_anterior(*meses[0]))
    return meses


def texto_total_pago(pago, total):
    """5.24: "R$ 2.000,00 de R$ 2.340,00 pagos — 85,5%"."""
    return (f"{formatar_moeda(pago)} de {formatar_moeda(total)} pagos — "
            f"{formatar_percentual(percentual_de(pago, total))}")


def ordenar_distribuicao(itens):
    """RF22: maior valor primeiro; "Sem categoria" sempre por último (5.25)."""
    com_categoria = sorted((i for i in itens if i["categoria_id"] is not None),
                           key=lambda i: (-i["total"], i["nome"].lower()))
    return com_categoria + [i for i in itens if i["categoria_id"] is None]


def layout_do_grafico(largura_pagina):
    """
    Disposição da tela Gráfico pela largura útil. GR01/GR02 (27/11/2026): "Gastos por categoria" e
    "Evolução dos gastos" ocupam, cada um, a largura toda (um embaixo do outro); `legenda_ao_lado`: a
    lista de categorias à direita da rosca dentro do cartão (senão, embaixo); `resumo_em_linha`: o cartão
    de resumo numa linha só. Largura desconhecida conta como larga.
    """
    util = largura_util(largura_pagina)
    conteudo = 10_000 if util is None else util - 40
    interno = conteudo - 36
    legenda_ao_lado = interno >= GRAFICO_INTERNO_MINIMO_LISTA_AO_LADO
    rosca = GRAFICO_ROSCA_AO_LADO if legenda_ao_lado else int(max(180, min(260, interno - 20)))
    return {"legenda_ao_lado": legenda_ao_lado, "tamanho_rosca": rosca,
            "resumo_em_linha": conteudo >= 760, "cabecalho_em_linha": conteudo >= 760,
            # Cartão estreito: selo de categorias embaixo do título, valores menores no resumo e nos
            # rótulos das barras da evolução.
            "estreito": interno < 340,
            # GR02: evolução em largura total -- colunas e área mais largas quando sobra espaço.
            "evolucao_larga": interno >= 700}


# GR01/GR04 (27/11/2026): "Gastos por categoria" unificado -- rosca à esquerda e lista comparativa com
# barras horizontais à direita (embaixo, em janela estreita), numa área de altura controlada com rolagem
# própria. Só apresentação: os itens são os de distribuicao_por_categoria (os mesmos valores, ordem e cores).
GRAFICO_INTERNO_MINIMO_LISTA_AO_LADO = 560   # rosca (240) + espaço (28) + lista (>= ~290 px)
GRAFICO_ROSCA_AO_LADO = 240
GRAFICO_ESPACO_ROSCA_LISTA = 28
ALTURA_LISTA_CATEGORIAS = 344                # cerca de sete categorias visíveis (largo), quatro (estreito)
ALTURA_ESTIMADA_LINHA_CATEGORIA = 48         # nome (uma linha) + barra + espaçamentos (medida na janela real)
ALTURA_ESTIMADA_LINHA_CATEGORIA_ESTREITA = 84  # cartão estreito: nome, valor e percentual, barra
GRAFICO_FOLGA_DA_BARRA_DE_ROLAGEM = 16       # a barra de rolagem não cobre o percentual
# GR03: dica das fatias da rosca.
GRAFICO_DICA_LARGURA = 200
GRAFICO_DICA_DISTANCIA = 14                  # do cursor até a dica (a dica nunca fica sob o cursor)
GRAFICO_DICA_CARACTERES_POR_LINHA = 20


def fracao_da_barra(total, maior):
    """GR01: comprimento da barra horizontal -- escala comum, o maior valor do período = barra cheia."""
    if not maior or not total or total <= 0:
        return 0.0
    return min(total / maior, 1.0)


def altura_da_lista_de_categorias(quantidade, estreito=False):
    """GR04: None (altura natural) enquanto as linhas cabem na área; senão, a altura fixa da área, com
    rolagem própria -- o cartão não cresce com a quantidade de categorias."""
    linha = ALTURA_ESTIMADA_LINHA_CATEGORIA_ESTREITA if estreito else ALTURA_ESTIMADA_LINHA_CATEGORIA
    if quantidade * linha <= ALTURA_LISTA_CATEGORIAS:
        return None
    return ALTURA_LISTA_CATEGORIAS


def altura_estimada_da_dica(nome):
    """GR03: altura da dica (padding + nome em uma ou mais linhas + valor e percentual)."""
    linhas = max(1, -(-limites.contar_caracteres(nome) // GRAFICO_DICA_CARACTERES_POR_LINHA))
    return 20 + 18 * min(linhas, 3) + 4 + 18


def posicao_da_dica(x, y, largura, altura, area):
    """
    GR03: canto superior esquerdo da dica para o cursor em (x, y), dentro de `area` = (x_min, y_min,
    x_max, y_max) -- a região do cartão onde a dica pode aparecer, sempre dentro da janela. Prefere
    à direita e abaixo do cursor; sem espaço, à esquerda; sem espaço dos lados, abaixo ou acima. Em
    todos os casos há uma distância entre a dica e o cursor (a dica não fica sob o ponteiro).
    """
    x_min, y_min, x_max, y_max = area
    d = GRAFICO_DICA_DISTANCIA

    def limitar(v, menor, maior):
        return menor if maior < menor else max(menor, min(v, maior))
    topo = limitar(y + d, y_min, y_max - altura)
    if x + d + largura <= x_max:
        return x + d, topo
    if x - d - largura >= x_min:
        return x - d - largura, topo
    esquerda = limitar(x - largura / 2, x_min, x_max - largura)
    if y + d + altura <= y_max:
        return esquerda, y + d
    return esquerda, limitar(y - d - altura, y_min, y_max - altura)


def distribuicao_por_categoria(itens, cores_exibicao, cor_sem_categoria):
    """
    Sino 6.9 (E12, F3-A): base comum da rosca e da lista de "Gastos por
    categoria" (GR01, 27/11/2026) -- os itens de gastos_por_categoria na
    ordem de RF22 (ordenar_distribuicao), cada um com `cor_exibicao`: o cinza
    de "Sem categoria" do tema; senão a cor de exibição da categoria
    (cores_de_exibicao) ou, sem ela, a gravada. Função pura: devolve
    dicionários novos, sem alterar os de entrada.
    """
    return [
        {**item, "cor_exibicao": cor_sem_categoria if item["categoria_id"] is None
         else cores_exibicao.get(item["categoria_id"]) or item["cor"]}
        for item in ordenar_distribuicao(itens)
    ]


def comparacao_com_anterior(atual, anterior):
    """
    RF23 (5.29): variação do período em relação ao anterior, pelos totais.
    Retorna {"tipo", "destaque", "complemento"}; `tipo` em aumento, reducao,
    igual, sem_base, sem_gastos.
    """
    diferenca = round(atual - anterior, 2)
    if atual == 0 and anterior == 0:
        return {"tipo": "sem_gastos", "destaque": "Sem gastos nos dois períodos.", "complemento": None}
    if anterior == 0:
        return {"tipo": "sem_base", "destaque": "Não há base de comparação",
                "complemento": f"{formatar_moeda(diferenca)} a mais"}
    if diferenca == 0:
        return {"tipo": "igual", "destaque": "0% — Sem alteração", "complemento": None}
    variacao = formatar_percentual(abs(diferenca) / anterior * 100)
    if diferenca > 0:
        return {"tipo": "aumento", "destaque": f"▲ {variacao}", "complemento": f"{formatar_moeda(diferenca)} a mais"}
    return {"tipo": "reducao", "destaque": f"▼ {variacao}", "complemento": f"{formatar_moeda(-diferenca)} a menos"}


LARGURA_MINIMA_LEGENDA_EM_COLUNAS = 700


def layout_gastos_por_categoria(largura_pagina):
    """
    Etapa 5 (protótipo 10): medidas de "Gastos por categoria". Em janela
    larga, colunas fixas e próximas -- nome (cabe um nome de 30 caracteres
    numa linha), valor e percentual -- e uma rosca grande. Em janela
    estreita, o nome ocupa o espaço livre e quebra linha, e a rosca encolhe
    para caber. Largura desconhecida é tratada como larga.
    """
    if not isinstance(largura_pagina, (int, float)) or largura_pagina >= LARGURA_MINIMA_LEGENDA_EM_COLUNAS:
        return {"largura_nome": 240, "largura_valor": 130, "largura_percentual": 60, "tamanho_rosca": 320,
                "estreita": False}
    return {"largura_nome": None, "largura_valor": 112, "largura_percentual": 56,
            "tamanho_rosca": int(max(200, min(300, largura_pagina - 90))), "estreita": True}


def _luminancia(cor):
    # Cores da paleta: "#RRGGBB" ou o nome do branco (único valor sem "#").
    canais = (int(cor[i:i + 2], 16) / 255 for i in (1, 3, 5)) if cor.startswith("#") else (1.0, 1.0, 1.0)
    r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canais)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def texto_sobre_cor_de_categoria(cor_fundo, claro, escuro):
    """RNF09: entre `claro` e `escuro`, o texto de maior contraste (WCAG) sobre `cor_fundo`."""
    fundo = _luminancia(cor_fundo)

    def razao(cor):
        maior, menor = sorted((_luminancia(cor), fundo), reverse=True)
        return (maior + 0.05) / (menor + 0.05)
    return max((claro, escuro), key=razao)


# Etapa 10 (8.4): em Detalhes, o rótulo fica à esquerda do conteúdo só quando
# sobra espaço para o valor (célula de linha inteira: ~234 px a partir de
# 520 px de página); abaixo disso, o rótulo volta para cima do valor.
LARGURA_MINIMA_ROTULO_AO_LADO = 520
LARGURA_ROTULO_DETALHES = 100


def rotulo_ao_lado_em_detalhes(largura_pagina):
    """True: rótulo à esquerda do conteúdo; False: acima. Largura desconhecida conta como larga."""
    return not isinstance(largura_pagina, (int, float)) or largura_pagina >= LARGURA_MINIMA_ROTULO_AO_LADO


# v7.0 5.52 (M11): linha de conta em Início, Ver status e Contas em atraso.
# Lado a lado, o nome divide a linha com a coluna de valor e status (92 px) e
# com os botões de ação (40 px cada, o tamanho do próprio IconButton), com o
# espaçamento padrão da linha (10 px), dentro do cartão (12 px de cada lado
# mais 4 px da borda) e da lista (20 px de cada lado). Abaixo de
# LARGURA_MINIMA_NOME_NA_LINHA px para o nome, a linha se empilha: nome e
# subtítulo em cima, com toda a largura; valor, status e botões embaixo. Sem
# largura mínima de janela. Decisão técnica da implementação (5.52): 100 px
# para o nome. 6.13 (E2): o cálculo passou a descontar a margem real da página
# (MARGEM_DA_PAGINA, abaixo); com ela, a linha empilha abaixo de 418 px em
# Início (dois botões; a 380 px o nome teria só ~62 px) e de 318 px em Ver
# status e Contas em atraso.
LARGURA_MINIMA_NOME_NA_LINHA = 100
# 6.13 (E2): margem efetiva da página. As telas abertas depois do login herdam o
# `page.padding = 24` do login: no Flet 0.86, `page.padding = 0` (inteiro) não chega
# ao cliente (`ft.Padding(0, 0, 0, 0)` chegaria -- conferido numa janela isolada;
# pendência registrada no LEIA-ME, porque corrigir mudaria todas as telas). Os
# cálculos de largura das telas modernizadas descontam essa margem dos dois lados;
# antes, a linha de 380 px deixava ~62 px para o nome ("Academi/a").
# 6.13 (logotipo): imagem aprovada pela autora (cópia byte a byte do arquivo aprovado,
# 1254 x 1254 px), usada no login, na recuperação de senha, na confirmação do código do
# cadastro (opção A, 12/11; mesmo tamanho do login) e ao lado da saudação em Início. O quadrado
# arredondado ocupa 55..1197 px da imagem (fora dele, preto); o enquadramento recorta
# 8 px para dentro (63..1189) e arredonda os cantos em 27% do lado, sem sobra preta e
# sem tocar no texto "$ino" (215..1090 x 375..835). Proporção 1:1 preservada.
CAMINHO_DO_LOGOTIPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "logo_sino.png")
LOGOTIPO_LADO_ORIGINAL = 1254
LOGOTIPO_RECORTE_INICIO = 63
LOGOTIPO_RECORTE_LADO = 1126
LOGOTIPO_RAIO_RELATIVO = 0.27
LOGOTIPO_LADO_LOGIN = 104
LOGOTIPO_LADO_INICIO = 46


def origem_do_logotipo():
    """Caminho absoluto do PNG do logotipo, ou None se o arquivo não existir. O Flet 0.86
    (desktop) exibe arquivos locais pelo caminho; a imagem enviada em bytes (1,3 MB) não
    chega a aparecer no cliente."""
    return CAMINHO_DO_LOGOTIPO if os.path.isfile(CAMINHO_DO_LOGOTIPO) else None


MARGEM_DA_PAGINA = 24
_MARGENS_DA_LINHA = 2 * MARGEM_DA_PAGINA + 2 * 20 + 2 * 12 + 4
_LARGURA_VALOR_STATUS = 92
_LARGURA_ACAO_NA_LINHA = 40
_ESPACO_NA_LINHA = 10


def largura_do_valor_na_linha(texto_do_valor):
    """
    M03 (25/11/2026): largura da coluna de valor e status da linha de conta para o
    valor caber numa linha só. O mínimo continua _LARGURA_VALOR_STATUS (cabe até
    "R$ 99.999,99"); "Valor pendente" e valores maiores ganham a largura de que
    precisam, estimada por excesso (Roboto 15 px negrito: algarismo 8,6 px; ponto e
    vírgula 4,2; espaço 4,0; letra ou símbolo 9,5). A borda direita da coluna não
    muda (o nome ao lado é que cede o espaço), então valor e status continuam
    alinhados à direita com os das outras linhas.
    """
    estimada = sum(8.6 if c.isdigit() else 4.2 if c in ".," else 4.0 if c == " " else 9.5
                   for c in (texto_do_valor or ""))
    return max(_LARGURA_VALOR_STATUS, math.ceil(estimada))


def linha_de_conta_empilhada(largura_pagina, quantidade_de_acoes=0, largura_valor=_LARGURA_VALOR_STATUS):
    """True: a linha de conta se empilha (5.52). Largura desconhecida conta como larga.
    `largura_valor` (M03): a da coluna de valor desta linha (largura_do_valor_na_linha)."""
    if not isinstance(largura_pagina, (int, float)):
        return False
    ocupado = (_MARGENS_DA_LINHA + largura_valor + _ESPACO_NA_LINHA
               + quantidade_de_acoes * (_LARGURA_ACAO_NA_LINHA + _ESPACO_NA_LINHA))
    return largura_pagina - ocupado < LARGURA_MINIMA_NOME_NA_LINHA


# 6.13 (E2, D3): ícone colorido da categoria na linha só quando cabe sem empilhar a
# linha (o nome mantém LARGURA_MINIMA_NOME_NA_LINHA); em janela estreita, a linha
# fica sem o ícone e a categoria continua no subtítulo.
_LARGURA_ICONE_NA_LINHA = 36
# Com o ícone, o nome precisa de mais folga que o mínimo da linha: abaixo disso,
# nome e subtítulo quebrariam em várias linhas só para caber o ícone.
LARGURA_MINIMA_NOME_COM_ICONE = 160


def linha_com_icone_de_categoria(largura_pagina, quantidade_de_acoes=0, largura_valor=_LARGURA_VALOR_STATUS):
    """True: a linha de conta mostra o ícone da categoria. Largura desconhecida conta como larga.
    `largura_valor` (M03): a da coluna de valor desta linha (largura_do_valor_na_linha)."""
    if not isinstance(largura_pagina, (int, float)):
        return True
    ocupado = (_MARGENS_DA_LINHA + largura_valor + _ESPACO_NA_LINHA
               + quantidade_de_acoes * (_LARGURA_ACAO_NA_LINHA + _ESPACO_NA_LINHA)
               + _LARGURA_ICONE_NA_LINHA + _ESPACO_NA_LINHA)
    return largura_pagina - ocupado >= LARGURA_MINIMA_NOME_COM_ICONE


def _controles_de(controle):
    """Controles de `controle` em pré-ordem (content/controls), para conferências de layout."""
    yield controle
    filhos = getattr(controle, "controls", None)
    if isinstance(filhos, list):
        for filho in filhos:
            yield from _controles_de(filho)
    conteudo = getattr(controle, "content", None)
    if isinstance(conteudo, ft.Control):
        yield from _controles_de(conteudo)


def largura_util(largura_pagina):
    """Largura disponível para o conteúdo (descontada a margem da página); None se desconhecida."""
    if not isinstance(largura_pagina, (int, float)):
        return None
    return largura_pagina - 2 * MARGEM_DA_PAGINA


# 6.13 (E2, D1): disposição do cartão de resumo de Início pela largura útil -- três
# colunas lado a lado; Total em cima com Pago e Pendente lado a lado; ou tudo empilhado.
LARGURA_UTIL_RESUMO_EM_LINHA = 560
LARGURA_UTIL_RESUMO_EM_DUAS_COLUNAS = 320
# Alertas (próximos 7 dias e atraso) lado a lado a partir desta largura útil.
LARGURA_UTIL_ALERTAS_LADO_A_LADO = 640
# Abaixo desta largura útil, "Ver essas contas" desce para baixo do texto do alerta
# (antes, a 320 px, o texto quebrava letra a letra ao lado do botão).
LARGURA_UTIL_ALERTA_EM_LINHA = 420


# 6.13 (E3, P1): linha da tela Categorias com nome e os três botões lado a lado só a
# partir desta largura útil; abaixo, os botões descem para baixo do nome (todos
# visíveis, sem corte nem sobreposição).
LARGURA_UTIL_CATEGORIA_EM_LINHA = 360


def categoria_em_linha(largura_pagina):
    util = largura_util(largura_pagina)
    return util is None or util >= LARGURA_UTIL_CATEGORIA_EM_LINHA


# Banner de Categorias com o botão "Nova categoria" ao lado do título a partir desta largura útil.
LARGURA_UTIL_BANNER_EM_LINHA = 480


def alerta_em_linha(largura_pagina):
    util = largura_util(largura_pagina)
    return util is None or util >= LARGURA_UTIL_ALERTA_EM_LINHA


def disposicao_do_resumo(largura_pagina):
    """"linha", "duas_colunas" ou "uma_coluna". Largura desconhecida conta como larga."""
    util = largura_util(largura_pagina)
    if util is None or util >= LARGURA_UTIL_RESUMO_EM_LINHA:
        return "linha"
    return "duas_colunas" if util >= LARGURA_UTIL_RESUMO_EM_DUAS_COLUNAS else "uma_coluna"


def alertas_lado_a_lado(largura_pagina):
    util = largura_util(largura_pagina)
    return util is None or util >= LARGURA_UTIL_ALERTAS_LADO_A_LADO


def ano_inicial_anual(anos_com_historico, ano_atual):
    """5.26: o ano atual se tiver contas; senão o mais recente com contas."""
    if not anos_com_historico or ano_atual in anos_com_historico:
        return ano_atual
    return max(anos_com_historico)


def parse_valor(texto):
    texto = (texto or "").strip().replace("R$", "").strip()
    if not texto:
        return None
    if "," in texto:
        # vírgula é o separador decimal; pontos restantes são de milhar
        texto = texto.replace(".", "").replace(",", ".")
    elif "." in texto and len(texto.rsplit(".", 1)[-1]) == 3:
        # sem vírgula: ponto seguido de 3 dígitos é separador de milhar
        # (ex.: "1.234" -> 1234); com 1 ou 2 dígitos, é decimal (ex.: "150.50")
        texto = texto.replace(".", "")
    try:
        valor = float(texto)
    except ValueError:
        return None
    # Etapa 1C (F1): "inf"/"nan" digitados viravam float não finito e quebravam a gravação.
    return valor if math.isfinite(valor) and valor > 0 else None


def parse_valor_informado(texto):
    """Sino 6.12 (Etapa 9): como `parse_valor`, mas aceita R$ 0,00 -- usado só para informar
    o valor de uma ocorrência pendente (0,00 é um valor conhecido, diferente de pendente)."""
    if parse_valor(texto) is not None:
        return parse_valor(texto)
    numero = (texto or "").strip().replace("R$", "").strip().replace(".", "").replace(",", ".")
    try:
        return 0.0 if numero and float(numero) == 0 else None
    except ValueError:
        return None


def preparar_banco_ou_exibir_erro(page, cores=modulo_cores):
    """
    ERS v6.0, Etapas 1, 2b e 8, e ERS v7.0, M12: garante o banco no schema
    atual (v11) antes de qualquer tela que dependa dele (database.preparar_banco:
    cria, migra v5 -> v6 -> v7 -> v8 -> v9 -> v10 -> v11 com backup ou reconhece que já está
    atualizado). Em caso de falha, o traceback
    completo vai para o terminal, a usuária vê só uma mensagem genérica e o
    retorno False impede que o app siga para o login.

    `cores`: a Paleta da sessão (antes do login é sempre o tema Claro, P8).
    """
    try:
        resultado = database.preparar_banco()
        # E2 (D03/D04): categorias padrão das supercontas, idempotente (sem nada a fazer, nada é gravado).
        database.garantir_categorias_padrao()
    except Exception:
        print("Sino: falha ao preparar o banco de dados; o app não foi iniciado.", file=sys.stderr)
        traceback.print_exc()
        page.controls.clear()
        page.add(
            ft.Column(
                controls=[
                    ft.Icon(ft.Icons.ERROR_OUTLINE, color=cores.texto_erro, size=48),
                    ft.Text(
                        "Não foi possível abrir o Sino",
                        size=20,
                        weight=ft.FontWeight.BOLD,
                        color=cores.texto_principal,
                        text_align=ft.TextAlign.CENTER,
                    ),
                    ft.Text(
                        "O Sino encontrou um problema ao preparar seus dados e foi interrompido "
                        "para protegê-los. Nenhuma informação foi apagada. Os detalhes técnicos "
                        "foram registrados no terminal.",
                        size=14,
                        color=cores.texto_secundario,
                        text_align=ft.TextAlign.CENTER,
                    ),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=12,
            )
        )
        return False

    if resultado["situacao"] == "migrado":
        for versao, chave in (("v6", "migracao"), ("v7", "migracao_v7"), ("v8", "migracao_v8"),
                              ("v9", "migracao_v9"), ("v10", "migracao_v10"), ("v11", "migracao_v11")):
            migracao = resultado.get(chave)
            if migracao and migracao.get("executado"):
                print(f"Sino: banco migrado para a {versao}. Backup pré-migração: {migracao['backup']}")
    return True


def tema_flet(tema):
    """
    `ft.Theme` de um tema do Sino (5.36): semente e cores principais da
    identidade verde, para que os controles que usam as cores padrão do
    Flet (diálogos, campos, botões de texto) sigam a paleta daquele tema.
    """
    paleta = modulo_cores.PALETAS[modulo_cores.validar_tema(tema)]
    return ft.Theme(
        color_scheme_seed=paleta["acao_primaria"],
        color_scheme=ft.ColorScheme(
            primary=paleta["acao_primaria"],
            on_primary=paleta["texto_sobre_acao"],
            surface=paleta["fundo_card"],
            on_surface=paleta["texto_principal"],
            on_surface_variant=paleta["texto_secundario"],
            outline=paleta["borda_campo"],
            error=paleta["texto_erro"],
        ),
        # Rede de segurança para diálogos e para o calendário (ft.DatePicker
        # não tem atributos de cor próprios).
        dialog_theme=ft.DialogTheme(
            bgcolor=paleta["fundo_dialogo"],
            title_text_style=ft.TextStyle(color=paleta["texto_principal"], size=20),
            content_text_style=ft.TextStyle(color=paleta["texto_principal"], size=14),
        ),
        date_picker_theme=ft.DatePickerTheme(
            bgcolor=paleta["fundo_dialogo"],
            header_bgcolor=paleta["fundo_dialogo"],
            header_foreground_color=paleta["texto_principal"],
            divider_color=paleta["divisor"],
            # v7.0 5.47 (M6): a cor do número de hoje depende do estado --
            # selecionado, o fundo é a cor de ação, então o número usa a cor
            # de texto sobre ação (antes ficava 1:1 e sumia).
            today_foreground_color={
                ft.ControlState.SELECTED: paleta["texto_sobre_acao"],
                ft.ControlState.DEFAULT: paleta["acao_primaria"],
            },
            today_border_side=ft.BorderSide(1, paleta["acao_primaria"]),
            cancel_button_style=ft.ButtonStyle(color=paleta["acao_primaria"]),
            confirm_button_style=ft.ButtonStyle(color=paleta["acao_primaria"]),
        ),
    )


def configuracao_de_idioma():
    """v7.0 5.47 (M6): português do Brasil para os textos padrão do Flutter
    (calendário: meses, dias da semana a partir do domingo, dd/mm/aaaa)."""
    pt_br = ft.Locale("pt", "BR")
    return ft.LocaleConfiguration(supported_locales=[pt_br], current_locale=pt_br)


# v7.0 5.47 (M6): textos próprios dos calendários de Nova conta e Editar conta.
TEXTOS_CALENDARIO = {
    "help_text": "Selecione a data",
    "cancel_text": "Cancelar",
    "confirm_text": "OK",
    "field_label_text": "Data (dd/mm/aaaa)",
    "error_format_text": "Formato inválido. Use dd/mm/aaaa.",
    "error_invalid_text": "Data fora do intervalo permitido.",
}


def criar_seletor_data(**opcoes):
    """`ft.DatePicker` com os textos em português (TEXTOS_CALENDARIO); a data
    continua digitável pelo lápis (modo de entrada padrão do Flutter)."""
    return ft.DatePicker(**TEXTOS_CALENDARIO, **opcoes)


def data_inicial_do_calendario(competencia, hoje, primeira=date(2000, 1, 1), ultima=date(2100, 12, 31)):
    """
    M01 (25/11/2026): dia em que o calendário de vencimento da criação abre quando o
    campo ainda está vazio. `competencia` = (ano, mês) exibido em Início, ou None.
    Sem competência ou no mês de hoje: hoje (como antes). Em outro mês: o mesmo dia
    de hoje nesse mês, limitado ao último dia dele (dia 31 abre em 30/04, 28/02 ou
    29/02 em ano bissexto). O Flutter abre o calendário no mês desse dia e o deixa
    marcado, como já fazia com hoje; o campo só muda quando a pessoa confirma.
    """
    if competencia:
        ano, mes = competencia
        base = date(ano, mes, min(hoje.day, monthrange(ano, mes)[1]))
    else:
        base = hoje
    return min(max(base, primeira), ultima)


def icone_com_nome(icone, nome, cor, tamanho=None):
    """
    RNF14 (Sino 6.9.1): ícone de um IconButton com o nome acessível do botão. O
    tooltip não dá nome no Linux (AT-SPI) e o IconButton do Flet 0.86.5 não tem
    semantics_label; cor e tamanho repetem os do botão, sem mudar a aparência
    (mesmo padrão das setas de mês e de ano do seletor).
    """
    return ft.Icon(icone, size=tamanho, color=cor, semantics_label=nome)


class ServicoCodigos:
    """Cliente do serviço de códigos de uma página, com o relógio que ele usa."""

    def __init__(self, cliente, transporte=None, relogio=time.monotonic, esperar=asyncio.sleep):
        self.cliente = cliente
        self.transporte = transporte
        self.relogio = relogio
        # Tique do contador de reenvio (Bloco 3); None = sem tique automático.
        self.esperar = esperar

    async def fechar(self):
        if self.transporte is not None:
            await self.transporte.fechar()


def criar_servico_codigos():
    """
    Etapa 8: cliente do serviço de códigos, ou None se ele não estiver
    disponível nesta instalação. O módulo do cliente (que usa `cryptography`)
    só é importado aqui: sem a dependência ou sem configuração, cadastro,
    alteração de e-mail e recuperação ficam indisponíveis, e o login continua
    funcionando normalmente.
    """
    try:
        import servico_codigos
    except ImportError as erro:
        fluxos_codigo.registrar_falha("carregamento do serviço de códigos", erro)
        return None
    configuracao = servico_codigos.configuracao_do_ambiente()
    if configuracao is None:
        return None
    transporte = servico_codigos.TransporteHttpx()
    return ServicoCodigos(servico_codigos.ClienteServicoCodigos(configuracao, transporte), transporte)


RE_CODIGO = re.compile(r"[0-9]{6}")

# Telas de autenticação (login/cadastro, código, recuperação): a coluna ocupa
# a altura da janela e rola quando o conteúdo passa dela -- campos do
# cadastro + mensagem de erro longa não cabem nos 760 px (Etapa 8).
ROLAGEM_DE_TELA = {"scroll": ft.ScrollMode.AUTO, "expand": True}


class SessaoSino:
    """
    Estado de UMA página do Sino (ERS v6.0, 5.36/5.38): o usuário
    autenticado e a Paleta de cores própria da página. Nada disso é global:
    duas páginas no mesmo processo têm sessões e temas independentes.

    `ao_encerrar` é a função que abre o login (definida por main()).
    """

    MODOS_FLET = {"claro": ft.ThemeMode.LIGHT, "escuro": ft.ThemeMode.DARK}

    def __init__(self, page):
        self.page = page
        self.cores = modulo_cores.Paleta()
        self.usuario = {"id": None, "nome": None}
        self.ao_encerrar = None

    def aplicar_tema(self, tema):
        """Paleta da página, `theme_mode` e fundo; tema inválido não altera nada."""
        self.cores.definir_tema(tema)
        self.page.theme_mode = self.MODOS_FLET[tema]
        self.page.bgcolor = self.cores.fundo_pagina

    def autenticar(self, usuario):
        """
        Após `verificar_login` bem-sucedido: aplica o tema gravado do usuário e
        só então preenche a sessão (um tema inválido não deixa sessão parcial).
        """
        self.aplicar_tema(usuario["tema"])
        self.usuario["id"] = usuario["id"]
        self.usuario["nome"] = usuario["nome"]

    def encerrar(self, mensagem=None):
        """
        Sair da conta (5.38): limpa o usuário, fecha os diálogos abertos,
        esvazia o overlay, desliga o `on_resize` da tela anterior, volta ao
        tema Claro (P8) e abre o login. Nenhum dado é removido do banco.
        Também encerra a sessão depois de excluir a conta (5.39); `mensagem`
        ((texto, é_erro)) aparece no login.
        """
        self.usuario["id"] = None
        self.usuario["nome"] = None
        while self.page.pop_dialog() is not None:
            pass
        self.page.overlay.clear()
        self.page.on_resize = None
        self.aplicar_tema(modulo_cores.TEMA_PADRAO)
        if self.ao_encerrar is not None:
            if mensagem is None:
                self.ao_encerrar()
            else:
                self.ao_encerrar(mensagem)


def main(page: ft.Page):
    # Uma sessão (e uma Paleta) por página, antes de qualquer uso de cores.
    sessao = SessaoSino(page)
    cores = sessao.cores
    usuario_atual = sessao.usuario
    aplicar_tema = sessao.aplicar_tema

    # Campos e listas de seleção com as cores da Paleta da sessão (legíveis
    # nos dois temas; no Claro, as mesmas cores que o tema verde já dava).
    def estilo_campo_texto():
        return dict(
            border_color=cores.borda_campo, focused_border_color=cores.acao_primaria,
            cursor_color=cores.acao_primaria,
            label_style=ft.TextStyle(color=cores.texto_secundario),
            hint_style=ft.TextStyle(color=cores.texto_secundario),
            counter_style=ft.TextStyle(color=cores.texto_secundario),
            helper_style=ft.TextStyle(color=cores.texto_secundario),
            error_style=ft.TextStyle(color=cores.texto_erro),
        )

    def estilo_lista():
        return dict(
            border_color=cores.borda_campo, focused_border_color=cores.acao_primaria,
            label_style=ft.TextStyle(color=cores.texto_secundario),
            error_style=ft.TextStyle(color=cores.texto_erro),
            bgcolor=cores.fundo_dialogo,  # fundo do menu aberto
        )

    def controle_quantidade_de_parcelas(estado, chave, ao_mudar, data, **estilo):
        """6.13 (melhoria A): quantidade de parcelas de 2 a 36, digitada ou pelas setas -- o mesmo
        controle em Nova conta, Parcelar esta conta e Alterar parcelamento. `estado[chave]` guarda o
        último número válido (texto); `ao_mudar(e)` é chamado a cada mudança (o campo pode estar
        vazio ou fora dos limites: quem chama confere com `quantidade_de_parcelas`). Nenhuma regra
        financeira aqui: limites e cálculos continuam no banco."""
        def seta(icone, nome, delta, chave_da_seta):
            return ft.IconButton(
                icon=icone_com_nome(icone, nome, cores.texto_secundario, 18), icon_size=18,
                icon_color=cores.texto_secundario, data=chave_da_seta, width=34, height=22, padding=0,
                size_constraints=ft.BoxConstraints(min_width=34, min_height=22, max_width=34, max_height=22),
                style=ft.ButtonStyle(padding=0, shape=ft.RoundedRectangleBorder(radius=6)),
                on_click=lambda e: mudar_pela_seta(delta),
            )

        seta_mais = seta(ft.Icons.KEYBOARD_ARROW_UP, "Aumentar a quantidade de parcelas", 1, "aumentar_parcelas")
        seta_menos = seta(ft.Icons.KEYBOARD_ARROW_DOWN, "Diminuir a quantidade de parcelas", -1,
                          "diminuir_parcelas")
        campo = ft.TextField(
            label="Quantidade de parcelas", value=estado[chave], color=cores.texto_principal,
            keyboard_type=ft.KeyboardType.NUMBER, data=data,
            input_filter=ft.InputFilter(regex_string=r"^[0-9]{0,2}$", allow=True, replacement_string=""),
            suffix_icon=ft.Container(padding=ft.Padding(0, 0, 6, 0), content=ft.Column(
                spacing=0, tight=True, alignment=ft.MainAxisAlignment.CENTER, controls=[seta_mais, seta_menos])),
            **estilo,
        )

        def atualizar_setas():
            base = base_das_setas_de_parcelas(campo.value, int(estado[chave]))
            seta_mais.disabled = base >= database.MAXIMO_PARCELAS
            seta_menos.disabled = base <= database.MINIMO_PARCELAS

        def avisar(e):
            atualizar_setas()
            ao_mudar(e)

        def ao_digitar(e):
            # Vazio ou fora de 2 a 36 durante a digitação: o último válido não muda.
            quantidade = quantidade_de_parcelas(campo.value)
            if quantidade is not None:
                estado[chave] = str(quantidade)
                campo.error = None
            avisar(e)

        def ao_sair(e):
            # Vazio ao sair volta ao último número válido; fora dos limites, o campo avisa.
            if not (campo.value or "").strip():
                campo.value = estado[chave]
            campo.error = (None if quantidade_de_parcelas(campo.value) is not None
                           else database.MENSAGEM_QUANTIDADE_DE_PARCELAS)
            avisar(e)

        def mudar_pela_seta(delta):
            novo = passo_de_parcelas(campo.value, int(estado[chave]), delta)
            campo.value = estado[chave] = str(novo)
            campo.error = None
            avisar(None)
            page.update()

        campo.on_change = ao_digitar
        campo.on_blur = ao_sair
        atualizar_setas()
        return campo

    # ------------------------------------------------------------------------------------------
    # F1, Etapa 1A (12/11/2026): peças do formulário da Nova conta da 6.13, promovidas de
    # `mostrar_tela_nova_conta` para serem as MESMAS em Adicionar/Detalhar compra da superconta
    # (Observação 07). Mesmo visual e comportamento de antes na Nova conta; só os nomes de `data`
    # podem variar por tela (os da Nova conta continuam os padrões).
    def estilo_campo_criacao(icone=None):
        """Estilo dos campos da Nova conta (borda, raio, texto 15 e ícone à esquerda)."""
        estilo = dict(**estilo_campo_texto(), border_radius=RAIO_EDICAO, border_width=1,
                      focused_border_width=2, text_size=15)
        if icone is not None:
            estilo["prefix_icon"] = ft.Icon(icone, size=20, color=cores.texto_secundario)
        return estilo

    def botao_informacao(mensagem, nome, data, data_informacao="informacao_nova_conta"):
        """Etapa 1B (Observação 08): o "i" de um campo, no padrão da Nova conta -- botão de ícone com
        nome acessível (leitor de tela e teclado: Tab + Enter/Espaço), tooltip com o texto e, ao
        tocar, o texto num aviso curto. Não muda o valor nem abre o seletor do campo."""
        return ft.IconButton(
            icon=icone_com_nome(ft.Icons.INFO_OUTLINE, nome, cores.texto_secundario, 20), icon_size=20,
            icon_color=cores.texto_secundario, tooltip=mensagem, data=data,
            on_click=lambda e: mostrar_informacao_curta(mensagem, data_informacao),
        )

    def ligar_contador_interno(campo, chave, limite, data, ao_mudar=None, extras=()):
        """Contador dentro do campo, à direita, na linha do conteúdo (suffix_icon fica sempre visível
        e o texto nunca passa por baixo dele). Limite, recusa, "Limite atingido" e som continuam os
        de `LimiteDoCampo`; só o contador de baixo (que reservava uma linha) fica desligado.
        `ao_mudar` (opcional) é chamado depois de cada edição aceita."""
        contador = ft.Text(texto_contador(campo.value, limite), size=12, color=cores.texto_secundario, data=data)
        # Largura fixa para o maior contador do limite ("250/250"): sem ela, o alinhamento faria o
        # Container ocupar a largura toda e espremer o texto; com ela, o contador fica centrado na
        # altura do campo, à direita, e o texto quebra antes dele.
        largura = 8 * len(f"{limite}/{limite}") + 16
        caixa = ft.Container(content=contador, width=largura, padding=ft.Padding(0, 0, 12, 0),
                             alignment=ft.Alignment.CENTER_RIGHT)
        # `extras` (Etapa 1B): botões que já ficavam no fim do campo (o lápis das telas de edição)
        # continuam ao lado do contador.
        campo.suffix_icon = (ft.Row(tight=True, spacing=0, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                    controls=[caixa, *extras]) if extras else caixa)

        def ao_mudar_campo(e):
            contador.value = texto_contador(campo.value, limite)
            if ao_mudar is not None:
                ao_mudar(e)

        ligar_contador_de_limite(campo, chave, limite, ao_mudar=ao_mudar_campo, mostrar_contador=False)
        return contador

    def mostrar_informacao_curta(mensagem, data):
        """Toque no "i" de um campo: o texto num aviso curto."""
        page.show_dialog(ft.SnackBar(ft.Text(mensagem, color=cores.fundo_card), bgcolor=cores.texto_principal,
                                     data=data))
        page.update()

    def texto_do_formulario(valor, tamanho=14, negrito=False, cor=None, **opcoes):
        return ft.Text(valor, size=tamanho, weight=ft.FontWeight.BOLD if negrito else ft.FontWeight.NORMAL,
                       color=cor or cores.texto_principal, **opcoes)

    def faixa_do_formulario(icone, titulo, conteudo, data=None, aviso=False, exemplo=None):
        """Faixa explicativa da Nova conta (ícone, título e texto; `exemplo` é uma linha a mais, menor)."""
        fundo = cores.aviso_fundo if aviso else cores.grafico_total_fundo
        cor_titulo = cores.aviso_texto if aviso else cores.texto_sucesso
        cor_icone = cores.aviso_icone if aviso else cores.grafico_total_icone
        linhas = [texto_do_formulario(titulo, 15, True, cor_titulo),
                  texto_do_formulario(conteudo, 13, cor=cores.aviso_texto if aviso else cores.texto_principal)]
        if exemplo:
            linhas.append(texto_do_formulario(exemplo, 12, cor=cores.texto_secundario))
        return ft.Container(
            data=data, bgcolor=fundo, border_radius=12, padding=ft.Padding(16, 12, 16, 12),
            content=ft.Row(spacing=14, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                ft.Icon(icone, size=26, color=cor_icone),
                ft.Column(expand=True, spacing=2, controls=linhas),
            ]),
        )

    def desenhar_cartoes_de_tipo(cartoes, tipos, tipo_ativo, empilhado):
        """Cartões Única | Parcelada | Recorrente mensal | Recorrente anual da Nova conta: quatro na
        mesma linha a partir de md; abaixo disso, 2 x 2; em janela muito estreita, ícone acima do nome."""
        for cartao, (valor, rotulo, icone) in zip(cartoes, tipos):
            ativo = valor == tipo_ativo
            cor = cores.chip_ativo_texto if ativo else cores.texto_principal
            # 6.13.1 (RNF09): cor de texto explícita no próprio botão, como nos cartões Conta comum |
            # Superconta; a mesma do nome e da marca (o conteúdo já tinha cor própria).
            cartao.color = cor
            cartao.height = 72 if empilhado else 56
            cartao.style = ft.ButtonStyle(
                bgcolor=cores.chip_ativo_fundo if ativo else cores.fundo_card,
                side=None if ativo else ft.BorderSide(1, cores.borda_suave),
                shape=ft.RoundedRectangleBorder(radius=12),
                padding=ft.Padding(4, 4, 4, 4) if empilhado else ft.Padding(8, 4, 8, 4), elevation=0)
            simbolo = ft.Icon(icone, size=22, color=cor if ativo else cores.acao_primaria)
            nome = ft.Text(rotulo, size=14, weight=ft.FontWeight.BOLD, color=cor,
                           text_align=ft.TextAlign.CENTER if empilhado else ft.TextAlign.START)
            marca = (ft.Icon(ft.Icons.CHECK_CIRCLE, size=18, color=cor, semantics_label="Selecionado")
                     if ativo else ft.Container(width=18, height=18))
            if empilhado:
                miolo = ft.Column(spacing=2, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                  alignment=ft.MainAxisAlignment.CENTER, controls=[simbolo, nome])
            else:
                miolo = ft.Row(spacing=8, alignment=ft.MainAxisAlignment.CENTER,
                               vertical_alignment=ft.CrossAxisAlignment.CENTER,
                               controls=[simbolo, ft.Container(content=nome, expand=False)])
            cartao.content = ft.Stack(expand=True, controls=[
                # Empilhado, a marca fica no canto acima do ícone; sem recuo
                # lateral, "Recorrente" cabe inteiro em 320 px.
                ft.Container(expand=True, alignment=ft.Alignment.CENTER,
                             padding=ft.Padding(0, 0, 0, 0) if empilhado else ft.Padding(14, 0, 14, 0),
                             content=miolo),
                ft.Container(right=0, top=0, content=marca),
            ])

    # Tipo de valor (só Mensal e Anual): um campo com borda, rótulo na borda e a altura dos outros
    # (caixa de 48 px), com Valor fixo | Valor variável dentro. Fixo é o padrão, como na 6.12.
    # Cada opção é um botão (escolhe) e um "i" separado (só informa; não muda a escolha).
    ALTURA_CAMPO_TIPO_DE_VALOR = 48

    def campo_tipo_de_valor(periodo, forma, variavel, ao_escolher, prefixo="", data_informacao="informacao_nova_conta"):
        """`ao_escolher(valor)` recebe "fixo" ou "variavel". `prefixo` nos `data` (vazio na Nova conta)."""
        lado_a_lado = forma != "empilhada"

        def opcao_de_valor(valor, rotulo):
            ativo = (valor == "variavel") == variavel
            mensagem = TEXTOS_TIPO_DE_VALOR[periodo][valor]
            indicador = ft.Icon(ft.Icons.RADIO_BUTTON_CHECKED if ativo else ft.Icons.RADIO_BUTTON_UNCHECKED, size=18,
                                color=cores.acao_primaria if ativo else cores.texto_secundario,
                                semantics_label="Selecionado" if ativo else "Não selecionado")
            escolher = ft.TextButton(
                data=f"{prefixo}comportamento_{valor}", expand=True, height=34,
                on_click=lambda e: ao_escolher(valor),
                style=ft.ButtonStyle(color=cores.texto_principal, padding=ft.Padding(8, 0, 2, 0),
                                     alignment=ft.Alignment.CENTER_LEFT, shape=ft.RoundedRectangleBorder(radius=8)),
                content=ft.Row(spacing=6, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                    indicador, ft.Text(rotulo, size=13, weight=ft.FontWeight.BOLD, color=cores.texto_principal,
                                       no_wrap=True)]),
            )
            info = ft.IconButton(
                icon=icone_com_nome(ft.Icons.INFO_OUTLINE, f"Sobre {rotulo.lower()}", cores.texto_secundario, 18),
                icon_size=18, icon_color=cores.texto_secundario, data=f"{prefixo}info_comportamento_{valor}",
                width=30, height=30, padding=0, tooltip=mensagem,
                size_constraints=ft.BoxConstraints(min_width=30, min_height=30, max_width=30, max_height=30),
                on_click=lambda e: mostrar_informacao_curta(mensagem, data_informacao),
            )
            return ft.Container(
                expand=lado_a_lado, height=36, border_radius=8,
                bgcolor=cores.grafico_total_fundo if ativo else cores.fundo_card,
                border=ft.Border.all(1.5 if ativo else 1, cores.acao_primaria if ativo else cores.borda_suave),
                padding=ft.Padding(0, 0, 2, 0), data=f"{prefixo}opcao_{valor}",
                content=ft.Row(spacing=0, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[escolher, info]),
            )

        opcoes = [opcao_de_valor("fixo", "Valor fixo"), opcao_de_valor("variavel", "Valor variável")]
        miolo = (ft.Row(spacing=8, expand=True, controls=opcoes) if lado_a_lado else
                 ft.Column(spacing=6, expand=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                           controls=opcoes))
        icone = [ft.Icon(ft.Icons.PRICE_CHANGE_OUTLINED, size=20, color=cores.texto_secundario)] \
            if forma == "com_icone" else []
        caixa = ft.Container(
            height=ALTURA_CAMPO_TIPO_DE_VALOR if lado_a_lado else None, border=ft.Border.all(1, cores.borda_campo),
            border_radius=RAIO_EDICAO,
            padding=ft.Padding(12 if icone else 5, 5, 5, 5),
            content=ft.Row(spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=icone + [miolo]),
        )
        # Rótulo na borda, como o rótulo flutuante dos campos (o fundo da página "corta" a linha).
        rotulo = ft.Container(left=10, top=-8, padding=ft.Padding(4, 0, 4, 0), bgcolor=cores.fundo_pagina,
                              content=ft.Text("Tipo de valor", size=12, color=cores.texto_secundario))
        return ft.Stack(data=f"{prefixo}linha_comportamento_valor", clip_behavior=ft.ClipBehavior.NONE,
                        controls=[caixa, rotulo])

    def texto_do_termino_da_recorrencia(estado):
        if estado["sem_termino"]:
            return "Sem data de término"
        return f"Até {MESES_PT[int(estado['mes']) - 1].lower()} de {estado['ano']}"

    def mostrar_dialogo_termino_da_recorrencia(estado, ao_confirmar, focar_depois, foco_ao_fechar,
                                               data="dialogo_termino", data_chave="sem_termino_recorrencia"):
        """Término da recorrência (padrão de "Configurar recorrência" da 6.12): Mês e Ano num diálogo
        central, que só leva o rascunho para `estado` no Confirmar (e então chama `ao_confirmar()`).
        `focar_depois(controle)` é a corrotina de foco da tela; o foco volta a `foco_ao_fechar`."""
        rascunho = dict(estado)
        sem_termino = ft.Switch(value=rascunho["sem_termino"], active_color=cores.acao_primaria, data=data_chave)
        ano_atual = date.today().year
        campo_mes = ft.Dropdown(
            label="Mês", color=cores.texto_principal, expand=True, value=rascunho["mes"],
            options=[ft.dropdown.Option(key=str(i), text=MESES_PT[i - 1]) for i in range(1, 13)],
            **estilo_lista(),
        )
        campo_ano = ft.Dropdown(
            label="Ano", color=cores.texto_principal, expand=True, value=rascunho["ano"],
            options=[ft.dropdown.Option(key=str(a), text=str(a)) for a in range(ano_atual, ano_atual + 11)],
            **estilo_lista(),
        )
        # Em telas estreitas, Mês e Ano ficam um sobre o outro para não cortar o texto.
        estreita = isinstance(page.width, (int, float)) and 0 < page.width < 600
        if estreita:
            campo_mes.expand = campo_ano.expand = False
        # 6.13: Mês e Ano ficam sempre visíveis; com "Sem data de término" ativado, desabilitados.
        linha_mes_ano = (ft.Column(spacing=12, controls=[campo_mes, campo_ano],
                                   horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
                         if estreita else
                         ft.Row(spacing=8, controls=[campo_mes, campo_ano]))

        def habilitar_mes_ano():
            inativos = bool(rascunho["sem_termino"])
            campo_mes.disabled = campo_ano.disabled = inativos
            # As cores dos campos são explícitas; a opacidade deixa claro que estão inativos.
            linha_mes_ano.opacity = 0.45 if inativos else 1.0

        habilitar_mes_ano()

        def ao_mudar_sem_termino(ev):
            rascunho["sem_termino"] = sem_termino.value
            habilitar_mes_ano()
            page.update()

        def ao_mudar_mes(ev):
            rascunho["mes"] = campo_mes.value

        def ao_mudar_ano(ev):
            rascunho["ano"] = campo_ano.value

        sem_termino.on_change = ao_mudar_sem_termino
        campo_mes.on_select = ao_mudar_mes
        campo_ano.on_select = ao_mudar_ano

        def fechar():
            page.pop_dialog()
            page.update()
            page.run_task(focar_depois, foco_ao_fechar)

        def confirmar(ev):
            estado.update({k: rascunho[k] for k in ("sem_termino", "mes", "ano")})
            ao_confirmar()
            fechar()

        page.show_dialog(ft.AlertDialog(
            modal=True, bgcolor=cores.fundo_dialogo, data=data,
            title=ft.Text("Término da recorrência", color=cores.texto_principal),
            content=ft.Column(tight=True, spacing=12, width=420, controls=[
                ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
                    ft.Text("Sem data de término", size=13, color=cores.texto_principal), sem_termino]),
                linha_mes_ano,
                ft.Text(value="", color=cores.texto_erro, size=12),
            ]),
            actions=[
                ft.TextButton(content="Cancelar", on_click=lambda ev: fechar(),
                              style=ft.ButtonStyle(color=cores.acao_primaria)),
                ft.Button(content="Confirmar", bgcolor=cores.acao_primaria, color=cores.texto_sobre_acao,
                          on_click=confirmar),
            ],
        ))
        page.run_task(focar_depois, sem_termino)

    def campo_valor_estimado_das_parcelas(data, data_info, data_informacao="informacao_nova_conta"):
        """Valor por parcela (estimado): campo informativo, do tamanho dos outros, com o mesmo cálculo
        do banco (D3: a diferença de centavos fica na 1ª parcela). O "i" mostra a distribuição, que
        fica em `frase["valor"]`. Devolve (campo, frase)."""
        frase = {"valor": TEXTO_SEM_ESTIMATIVA_PARCELAS}
        info = ft.IconButton(
            icon=icone_com_nome(ft.Icons.INFO_OUTLINE, "Como as parcelas serão registradas", cores.acao_primaria, 20),
            icon_color=cores.acao_primaria, data=data_info,
            on_click=lambda e: mostrar_informacao_curta(frase["valor"], data_informacao),
        )
        estilo_estimado = estilo_campo_criacao()
        estilo_estimado.pop("text_size")
        campo = ft.TextField(
            label="Valor por parcela (estimado)", value="—", read_only=True, can_request_focus=False,
            multiline=True, min_lines=1, max_lines=2, data=data,
            filled=True, fill_color=cores.grafico_total_fundo, suffix_icon=info,
            prefix_icon=ft.Icon(ft.Icons.CALCULATE_OUTLINED, size=20, color=cores.grafico_total_icone),
            # 6.13.1 (RNF09): cor explícita no próprio campo, a mesma do text_style (sem mudança visual).
            color=cores.texto_sucesso,
            text_style=ft.TextStyle(size=16, weight=ft.FontWeight.BOLD, color=cores.texto_sucesso),
            **estilo_estimado,
        )
        return campo, frase

    def estilo_botao_rodape(fundo, texto_cor, borda=None):
        """Botões do rodapé da Nova conta (altura 44, texto 14 em negrito)."""
        return ft.ButtonStyle(bgcolor=fundo, color=texto_cor, side=borda,
                              shape=ft.RoundedRectangleBorder(radius=RAIO_EDICAO), padding=ft.Padding(8, 0, 8, 0),
                              text_style=ft.TextStyle(size=14, weight=ft.FontWeight.BOLD))

    def cabecalho_do_formulario(titulo, ao_voltar, data, data_voltar):
        """Cabeçalho da Nova conta: em janela estreita, Voltar numa linha própria (sem quebrar a
        palavra) e o título centralizado embaixo; a partir de sm, os dois na mesma linha."""
        return ft.ResponsiveRow(spacing=0, run_spacing=4, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                data=data, controls=[
            ft.Container(col={"xs": 12, "sm": 3}, alignment=ft.Alignment.CENTER_LEFT, content=ft.TextButton(
                content="Voltar", icon=ft.Icons.ARROW_BACK, data=data_voltar, on_click=lambda e: ao_voltar(),
                style=ft.ButtonStyle(color=cores.acao_primaria, bgcolor=cores.grafico_total_fundo,
                                     shape=ft.RoundedRectangleBorder(radius=10), padding=ft.Padding(10, 4, 14, 4),
                                     text_style=ft.TextStyle(size=15, weight=ft.FontWeight.BOLD)))),
            ft.Container(col={"xs": 12, "sm": 6}, alignment=ft.Alignment.CENTER, content=ft.Text(
                titulo, size=20, weight=ft.FontWeight.BOLD, color=cores.texto_principal)),
            ft.Container(col={"xs": 0, "sm": 3}),
        ])

    page.theme = tema_flet("claro")
    page.dark_theme = tema_flet("escuro")
    page.locale_configuration = configuracao_de_idioma()
    aplicar_tema(modulo_cores.TEMA_PADRAO)

    demonstracao = fluxos_codigo.modo_demonstracao()
    page.title = fluxos_codigo.TITULO_DEMONSTRACAO if demonstracao else "Sino"
    page.window.width = 380
    page.window.height = 760
    page.horizontal_alignment = ft.CrossAxisAlignment.CENTER
    page.padding = 24

    if not preparar_banco_ou_exibir_erro(page, cores):
        return

    # ======================================================
    #  BARRA DE NAVEGAÇÃO (reutilizável entre as telas)
    # ======================================================
    # 6.13 (E2-E4): peças visuais comuns às telas modernizadas (Início, Ver status,
    # Contas em atraso, Categorias e Gráfico). Só apresentação: nenhuma regra aqui.
    def foco_visivel(cor=None, largura=2):
        """Contorno do foco pelo teclado (mesmo padrão do seletor de mês)."""
        return {ft.ControlState.FOCUSED: ft.BorderSide(largura, cor or cores.acao_primaria)}

    def cartao_degrade(conteudo, data=None, padding=18, raio=18):
        """
        Cartão verde em degradê com duas formas decorativas discretas (círculos
        translúcidos recortados pelo cartão). `bgcolor` = o tom mais claro do degradê:
        a varredura de contraste dos testes mede os textos contra ele (pior caso).
        """
        return ft.Container(
            data=data, border_radius=raio, bgcolor=cores.degrade_fim,
            gradient=ft.LinearGradient(begin=ft.Alignment.TOP_LEFT, end=ft.Alignment.BOTTOM_RIGHT,
                                       colors=[cores.degrade_inicio, cores.degrade_fim]),
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            content=ft.Stack(controls=[
                ft.Container(right=-60, top=-90, width=220, height=220, border_radius=110,
                             bgcolor=ft.Colors.with_opacity(0.07, cores.decoracao_sobre_degrade)),
                ft.Container(right=40, bottom=-120, width=200, height=200, border_radius=100,
                             bgcolor=ft.Colors.with_opacity(0.05, cores.decoracao_sobre_degrade)),
                ft.Container(padding=padding, content=conteudo),
            ]),
        )

    def avatar_categoria(categoria, tamanho=36):
        """
        Ícone da categoria: emoji sobre a cor da categoria, com o centro clareado
        (degradê radial do branco para a cor) para o emoji se destacar (P2/P3 da E1)
        sem trocar o emoji nem a cor. Sem categoria ou sem emoji: círculo neutro com
        um ícone genérico, sem emoji inventado. Decorativo para leitores de tela (o
        nome da categoria já está no texto ao lado).
        """
        emoji = (categoria or {}).get("icone")
        cor = (categoria or {}).get("cor") or cores.categoria_cor_padrao
        if categoria is None:
            return ft.Container(
                width=tamanho, height=tamanho, border_radius=tamanho / 2, alignment=ft.Alignment.CENTER,
                bgcolor=cores.icone_neutro_fundo, data="avatar_sem_categoria",
                content=ft.Icon(ft.Icons.RECEIPT_LONG_OUTLINED, size=tamanho * 0.5, color=cores.texto_secundario),
            )
        if not emoji:
            # Categoria sem emoji: a inicial do nome sobre a cor (como a tela Categorias já fazia),
            # na cor de texto de maior contraste com ela.
            return ft.Container(
                width=tamanho, height=tamanho, border_radius=tamanho / 2, alignment=ft.Alignment.CENTER,
                bgcolor=cor, data="avatar_categoria",
                content=ft.Text((categoria.get("nome") or "?")[0].upper(), size=round(tamanho * 0.44),
                                weight=ft.FontWeight.BOLD,
                                color=texto_sobre_cor_de_categoria(cor, cores.texto_sobre_cor_categoria,
                                                                   cores.texto_escuro_sobre_cor_categoria)),
            )
        return ft.Container(
            width=tamanho, height=tamanho, border_radius=tamanho / 2, alignment=ft.Alignment.CENTER,
            bgcolor=cor, data="avatar_categoria",
            gradient=ft.RadialGradient(colors=[ft.Colors.with_opacity(0.92, cores.realce_avatar_categoria), cor], stops=[0.42, 1.0]),
            content=ft.Semantics(exclude_semantics=True,
                                 content=ft.Text(emoji, size=round(tamanho * 0.52))),
        )

    def barra_navegacao(aba_ativa):
        # 6.13 (E2, D4): cada aba é um botão (recebe foco pelo Tab e abre com Enter ou
        # Espaço), com contorno visível no foco e estado "selecionado" no próprio
        # botão (MergeSemantics, como no seletor de mês); a aba ativa ganha a pílula
        # verde. Mesmos destinos de antes, nas quatro telas.
        def item(nome_aba, icone, rotulo, on_click):
            ativa = aba_ativa == nome_aba
            cor = cores.nav_ativo if ativa else cores.nav_inativo
            return ft.MergeSemantics(
                expand=True,
                content=ft.Semantics(
                    selected=ativa,
                    content=ft.TextButton(
                        content=ft.Column(
                            controls=[
                                ft.Icon(icone, color=cor, size=22),
                                ft.Text(rotulo, size=11, color=cor,
                                        weight=ft.FontWeight.BOLD if ativa else None),
                            ],
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                            spacing=2, tight=True,
                        ),
                        data=("aba", nome_aba),
                        style=ft.ButtonStyle(
                            bgcolor=cores.nav_ativo_fundo if ativa else None,
                            color=cor,
                            shape=ft.RoundedRectangleBorder(radius=14),
                            padding=ft.Padding(0, 6, 0, 6),   # "Categorias" cabe inteiro a 320 px
                            side=foco_visivel(),
                        ),
                        on_click=on_click,
                    ),
                ),
            )

        return ft.Container(
            bgcolor=cores.fundo_card,
            border=ft.Border(top=ft.BorderSide(1, cores.borda_suave)),
            padding=ft.Padding(4, 4, 4, 4),
            data="barra_navegacao",
            content=ft.Row(
                spacing=2,
                controls=[
                    item("inicio", ft.Icons.HOME, "Início", lambda e: mostrar_tela_principal()),
                    item("categorias", ft.Icons.FOLDER, "Categorias", lambda e: mostrar_tela_categorias()),
                    item("grafico", ft.Icons.BAR_CHART, "Gráfico", lambda e: mostrar_tela_grafico()),
                    item("ajustes", ft.Icons.SETTINGS, "Ajustes", lambda e: mostrar_tela_ajustes()),
                ],
            ),
        )

    # ======================================================
    #  CONFIRMAÇÃO POR CÓDIGO (Etapa 8): apoio comum às telas
    # ======================================================
    estado_servico = {"criado": False, "instancia": None}
    operacoes_ativas = set()
    avisos_ajustes = {"email_alterado": False}

    def obter_servico():
        if not estado_servico["criado"]:
            estado_servico["criado"] = True
            estado_servico["instancia"] = criar_servico_codigos()
        return estado_servico["instancia"]

    def autorizacao_ja_usada(autorizacao, *_dados):
        """Nova tentativa (B1): a tentativa anterior com esta autorização chegou a gravar?"""
        return database.autorizacao_ja_usada(autorizacao)

    def novo_contador_reenvio(controle, servico, botao, travado):
        """
        Bloco 3: contador do botão de reenvio de uma tela. `travado()` diz se a
        tela está ocupada (envio, confirmação, gravação) ou em nova tentativa:
        nesses estados o botão fica desativado mesmo sem espera.
        """
        def mostrar(restante):
            botao.content = fluxos_codigo.texto_reenvio(restante)
            botao.disabled = restante > 0 or travado()
            page.update()
        return fluxos_codigo.ContadorReenvio(controle, servico.relogio, servico.esperar, mostrar)

    def iniciar_contador(contador, operacao):
        if contador.iniciar(operacao):
            page.run_task(contador.rodar, contador.geracao)

    def novo_controle():
        controle = fluxos_codigo.ControleOperacao(ao_encerrar=operacoes_ativas.discard, fechamento=fechamento)
        operacoes_ativas.add(controle)
        return controle

    def encerrar_operacoes():
        """Ao sair de uma tela: cancela pedidos em andamento e descarta as operações."""
        for controle in list(operacoes_ativas):
            controle.encerrar()

    # ------------------------------------------- fechamento seguro (Etapa 10, Bloco 2)
    def avisar_fechamento():
        """Bloqueia a página (diálogo modal sem ações) enquanto as gravações terminam."""
        page.show_dialog(ft.AlertDialog(
            modal=True, data="aviso_fechamento",
            title=ft.Text("Salvando…", color=cores.texto_principal),
            content=ft.Text("Salvando… a janela será fechada quando terminar.", color=cores.texto_principal),
            actions=[],
            bgcolor=cores.fundo_dialogo,
        ))
        page.update()

    async def fechar_transporte():
        if estado_servico["instancia"] is not None:
            await estado_servico["instancia"].fechar()

    fechamento = fluxos_codigo.Fechamento(
        avisar=avisar_fechamento, fechar_janela=lambda: page.window.destroy(),
        encerrar_operacoes=encerrar_operacoes, ao_terminar=fechar_transporte,
    )

    async def ao_evento_da_janela(e):
        """X da janela (com `prevent_close`): a rotina única fecha quando as gravações terminarem."""
        if e.type != ft.WindowEventType.CLOSE:
            return
        try:
            await fechamento.pedir(pela_janela=True)
        except Exception as erro:  # a janela nunca pode ficar impossível de fechar
            fluxos_codigo.registrar_falha("pedido de fechamento da janela", erro)
            await page.window.destroy()

    async def encerrar_sessao_da_pagina(e=None):
        """Fim da sessão do Flet (`on_close`/`on_disconnect`): a mesma rotina, sem fechar a janela."""
        await fechamento.pedir(pela_janela=False)

    page.window.prevent_close = True
    page.window.on_event = ao_evento_da_janela
    page.on_disconnect = encerrar_sessao_da_pagina
    page.on_close = encerrar_sessao_da_pagina

    def estilo_botao_primario(botao, habilitado=True):
        botao.disabled = not habilitado
        botao.bgcolor = cores.acao_primaria if habilitado else cores.botao_desabilitado_fundo
        botao.color = cores.texto_sobre_acao if habilitado else cores.botao_desabilitado_texto

    def mostrar_mensagem(controle_texto, conteudo):
        """`conteudo` = (texto, é_erro) ou None (limpa)."""
        if conteudo is None:
            controle_texto.value = ""
            return
        controle_texto.value, eh_erro = conteudo
        controle_texto.color = cores.texto_erro if eh_erro else cores.texto_sucesso
        controle_texto.visible = True

    def novo_campo_codigo():
        return ft.TextField(label="Código", hint_text="000000", max_length=6, width=330,
                            keyboard_type=ft.KeyboardType.NUMBER, color=cores.texto_principal,
                            **estilo_campo_texto())

    def codigo_digitado(campo):
        """O código digitado (sem espaços comuns nas bordas), ou None se não tiver 6 dígitos."""
        codigo = (campo.value or "").strip(" ")
        return codigo if RE_CODIGO.fullmatch(codigo) else None

    def aviso_demonstracao():
        """Faixa do modo de demonstração (lista vazia fora dele) no topo das telas com código."""
        if not demonstracao:
            return []
        return [ft.Container(
            data="aviso_demonstracao",
            content=ft.Text(fluxos_codigo.AVISO_DEMONSTRACAO, size=12, weight=ft.FontWeight.BOLD,
                            color=cores.texto_sobre_destaque, text_align=ft.TextAlign.CENTER),
            bgcolor=cores.fundo_cabecalho_destaque, padding=8, border_radius=8,
        )]

    def logotipo_sino(lado, data="logotipo_sino"):
        """6.13 (logotipo): a imagem aprovada, enquadrada no quadrado arredondado (ver
        LOGOTIPO_*). Sem o arquivo, volta à marca em texto anterior."""
        imagem = origem_do_logotipo()
        if imagem is None:
            return ft.Container(
                data=data, content=ft.Text("$ino", size=round(lado * 0.3), weight=ft.FontWeight.BOLD,
                                           color=cores.texto_marca),
                bgcolor=cores.fundo_marca, width=lado, height=lado, border_radius=lado / 2,
                alignment=ft.Alignment.CENTER,
            )
        escala = lado / LOGOTIPO_RECORTE_LADO
        inteira = LOGOTIPO_LADO_ORIGINAL * escala
        return ft.Container(
            data=data, width=lado, height=lado, bgcolor=cores.fundo_marca,
            border_radius=round(lado * LOGOTIPO_RAIO_RELATIVO, 1), clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            content=ft.Stack(width=lado, height=lado, controls=[ft.Image(
                src=imagem, width=inteira, height=inteira, fit=ft.BoxFit.FILL,
                left=-LOGOTIPO_RECORTE_INICIO * escala, top=-LOGOTIPO_RECORTE_INICIO * escala,
                filter_quality=ft.FilterQuality.HIGH, anti_alias=True,
                cache_width=round(inteira * 3), cache_height=round(inteira * 3),
                semantics_label="Sino",
            )]),
        )

    class EtapaCodigo:
        """
        Etapa "digite o código" de tela inteira (cadastro e recuperação). As
        ações rodam via page.run_task; Voltar fica disponível enquanto o
        pedido ou a validação estão em andamento (cancela a tarefa e descarta
        a operação) e só é desativado durante a gravação local.

        Nova tentativa (Etapa 10, B1): depois de uma falha transitória da
        gravação, `pedir_nova_tentativa` troca o botão por "Tentar novamente"
        (repete só a gravação, sem o código), desativa o campo e esconde
        "Reenviar código"; `sair_da_nova_tentativa` volta ao normal.

        Bloco 3: enquanto confirma, reenvia ou grava, o campo do código fica
        desativado; o reenvio segue o `contador` (ContadorReenvio).
        """

        def __init__(self, controle, servico, titulo, explicacao, ao_confirmar, ao_reenviar, ao_voltar,
                     rotulo_voltar, rotulo_confirmar="Confirmar"):
            self.controle = controle
            self._ocupada = False
            self._ao_confirmar = ao_confirmar
            self._ao_reenviar = ao_reenviar
            self._ao_tentar_novamente = None
            self._rotulo_confirmar = rotulo_confirmar
            self.titulo = ft.Text(titulo, size=20, weight=ft.FontWeight.BOLD, color=cores.texto_principal)
            self.explicacao = ft.Text(explicacao, size=13, color=cores.texto_secundario, width=330,
                                      text_align=ft.TextAlign.CENTER)
            self.campo = novo_campo_codigo()
            self.mensagem = ft.Text("", width=330, text_align=ft.TextAlign.CENTER, color=cores.texto_sucesso)
            self.botao_confirmar = ft.Button(content=rotulo_confirmar, width=330, on_click=self._clique_confirmar)
            estilo_botao_primario(self.botao_confirmar, True)
            self.botao_reenviar = ft.TextButton(content=fluxos_codigo.TEXTO_REENVIAR, data="reenviar_codigo",
                                                on_click=self._clique_reenviar,
                                                style=ft.ButtonStyle(color=cores.acao_primaria))
            self.botao_voltar = ft.TextButton(content=rotulo_voltar, on_click=lambda e: ao_voltar(),
                                              style=ft.ButtonStyle(color=cores.texto_principal))
            self.contador = novo_contador_reenvio(
                controle, servico, self.botao_reenviar,
                travado=lambda: self._ocupada or self._ao_tentar_novamente is not None)

        def tela(self, cabecalho):
            return ft.Column(
                horizontal_alignment=ft.CrossAxisAlignment.CENTER, **ROLAGEM_DE_TELA,
                controls=[*aviso_demonstracao(), ft.Container(height=20), cabecalho, ft.Container(height=16), self.titulo,
                          self.explicacao, ft.Container(height=16), self.campo, ft.Container(height=8),
                          self.botao_confirmar, self.mensagem, self.botao_reenviar, self.botao_voltar],
            )

        def ocupar(self, texto, permitir_voltar=True):
            self._ocupada = True
            self.campo.disabled = True
            self.botao_reenviar.disabled = True
            self.botao_voltar.disabled = not permitir_voltar
            estilo_botao_primario(self.botao_confirmar, False)
            mostrar_mensagem(self.mensagem, (texto, False))
            page.update()

        def terminar(self, conteudo):
            self._ocupada = False
            self.campo.disabled = self._ao_tentar_novamente is not None
            self.botao_reenviar.disabled = False
            self.contador.mostrar()  # o reenvio só volta se não houver espera
            self.botao_voltar.disabled = False
            estilo_botao_primario(self.botao_confirmar, True)
            mostrar_mensagem(self.mensagem, conteudo)
            page.update()

        def pedir_nova_tentativa(self, conteudo, ao_tentar):
            self._ao_tentar_novamente = ao_tentar
            self.campo.disabled = True
            self.botao_reenviar.visible = False
            self.botao_confirmar.content = "Tentar novamente"
            self.terminar(conteudo)

        def sair_da_nova_tentativa(self):
            self._ao_tentar_novamente = None
            self.campo.disabled = False
            self.botao_reenviar.visible = True
            self.botao_confirmar.content = self._rotulo_confirmar

        def _clique_confirmar(self, e):
            if self._ao_tentar_novamente is not None:
                if self.controle.gravacao_pendente is None or not self.controle.reservar():
                    return
                self.ocupar("Salvando…", permitir_voltar=False)
                page.run_task(self.controle.executar, self._ao_tentar_novamente)
                return
            codigo = codigo_digitado(self.campo)
            if codigo is None:
                mostrar_mensagem(self.mensagem, (fluxos_codigo.MENSAGEM_CODIGO_FORMATO, True))
                page.update()
                return
            if not self.controle.reservar():
                return  # clique repetido ou tela já encerrada
            self.ocupar("Confirmando…")
            page.run_task(self.controle.executar, self._ao_confirmar, codigo)

        def _clique_reenviar(self, e):
            if self._ao_tentar_novamente is not None or self.contador.restante() > 0:
                return  # nova tentativa ou ainda em espera: sem reenvio
            if not self.controle.reservar():
                return
            self.ocupar("Enviando novo código…")
            page.run_task(self.controle.executar, self._ao_reenviar)

    # ======================================================
    #  DOCUMENTOS: TERMOS DE USO E POLÍTICA DE PRIVACIDADE
    # ======================================================
    def mostrar_documento(chave, ao_voltar):
        """
        RF15/RF41, 5.37: exibe um documento de `documentos.DOCUMENTOS` dentro
        do Sino, com rolagem e botão Voltar (que chama `ao_voltar`). É a mesma
        tela, com o mesmo texto, no cadastro e em Ajustes; as cores vêm da
        Paleta da sessão (no cadastro, sempre o Claro).
        """
        _, texto = documentos.DOCUMENTOS[chave]
        versao = documentos.versao_atual(chave)["versao"]
        page.controls.clear()
        page.padding = 0

        estilo_texto = ft.TextStyle(color=cores.texto_principal, size=14)
        folha_de_estilo = ft.MarkdownStyleSheet(
            p_text_style=estilo_texto,
            h1_text_style=ft.TextStyle(color=cores.texto_principal, size=24, weight=ft.FontWeight.BOLD),
            h2_text_style=ft.TextStyle(color=cores.texto_principal, size=17, weight=ft.FontWeight.BOLD),
            strong_text_style=ft.TextStyle(color=cores.texto_principal, weight=ft.FontWeight.BOLD),
            em_text_style=ft.TextStyle(color=cores.texto_principal, italic=True),
            a_text_style=estilo_texto,
            list_bullet_text_style=estilo_texto,
            code_text_style=ft.TextStyle(color=cores.texto_principal, bgcolor=cores.fundo_pagina, size=13,
                                         font_family="monospace"),
        )
        documento = ft.Markdown(value=texto, selectable=True, md_style_sheet=folha_de_estilo)

        barra_topo = ft.Container(
            padding=ft.Padding(8, 12, 8, 4),
            content=ft.Row(controls=[
                ft.TextButton(
                    content="Voltar", icon=ft.Icons.ARROW_BACK, on_click=lambda e: ao_voltar(),
                    style=ft.ButtonStyle(color=cores.texto_principal, icon_color=cores.acao_primaria),
                ),
            ]),
        )
        conteudo = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, controls=[
            ft.Container(padding=ft.Padding(16, 4, 16, 24), content=ft.ResponsiveRow(
                alignment=ft.MainAxisAlignment.CENTER,
                controls=[
                    # 5.53: versão vigente identificada pela data, fora do texto aprovado.
                    ft.Container(
                        col={"xs": 12, "md": 10, "xl": 8}, padding=ft.Padding(4, 0, 4, 8),
                        content=ft.Text(documentos.rotulo_versao(versao), data=f"versao_{chave}", size=13,
                                        color=cores.texto_secundario),
                    ),
                    ft.Container(
                        data=f"documento_{chave}", col={"xs": 12, "md": 10, "xl": 8},
                        bgcolor=cores.fundo_card, border_radius=16, padding=20,
                        border=ft.Border.all(1, cores.borda_suave), content=documento,
                    ),
                ],
            )),
        ])
        page.add(ft.Column(expand=True, controls=[barra_topo, conteudo]))
        page.update()

    # ======================================================
    #  VERSÕES DOS DOCUMENTOS NO LOGIN (ERS v7.0, 5.53)
    # ======================================================
    def entrar_conferindo_documentos(usuario):
        """
        Depois de `verificar_login`: com versão relevante pendente, a sessão
        só abre depois do novo aceite; com ajuste menor ainda não lido, entra
        e mostra o aviso, sem bloquear. Quem aceitou antes do versionamento
        não precisa aceitar de novo só por causa da versão inicial.
        """
        pendentes = documentos.pendencias(database.registros_de_documentos(usuario["id"]))
        if pendentes["aceite"]:
            mostrar_tela_novo_aceite(usuario, pendentes)
            return
        sessao.autenticar(usuario)  # tema do usuário (5.36) + sessão
        mostrar_tela_principal()
        if pendentes["aviso"]:
            mostrar_aviso_documentos(pendentes["aviso"])

    def linhas_de_mudancas(item):
        """Resumo das versões novas de um documento, com a data de cada uma."""
        linhas = [ft.Text(f"{item['rotulo']} — {documentos.rotulo_versao(item['versao'])}", size=14,
                          weight=ft.FontWeight.BOLD, color=cores.texto_principal)]
        for mudanca in item["mudancas"]:
            if mudanca.get("resumo"):
                linhas.append(ft.Text(f"• {documentos.rotulo_versao(mudanca['versao'])}: {mudanca['resumo']}",
                                      size=13, color=cores.texto_principal))
        return linhas

    def mostrar_tela_novo_aceite(usuario, pendentes):
        """
        5.53: tela de novo aceite no login (tema Claro, P8), com o resumo das
        mudanças, a leitura dos documentos, "Aceitar" e "Sair". Sem aceite, a
        sessão não abre. Aceitar grava o aceite das versões pendentes (e a
        ciência dos ajustes menores mostrados junto) numa única transação.
        """
        encerrar_operacoes()
        aplicar_tema(modulo_cores.TEMA_PADRAO)
        page.controls.clear()
        page.padding = 24
        itens = pendentes["aceite"] + pendentes["aviso"]
        mensagem = ft.Text("", width=330, text_align=ft.TextAlign.CENTER, color=cores.texto_erro, visible=False)

        def voltar_a_esta_tela():
            page.controls.clear()
            page.padding = 24
            page.add(tela)
            page.update()

        def link_documento(chave, rotulo):
            return ft.TextButton(
                content=f"Ler {rotulo}", data=f"ler_{chave}",
                on_click=lambda e: mostrar_documento(chave, voltar_a_esta_tela),
                style=ft.ButtonStyle(color=cores.acao_primaria),
            )

        def aceitar(e):
            try:
                database.registrar_documentos(
                    usuario["id"],
                    aceites={i["documento"]: i["versao"] for i in pendentes["aceite"]},
                    ciencias={i["documento"]: i["versao"] for i in pendentes["aviso"]},
                )
            except database.ContaNaoEncontradaError:
                mostrar_tela_login(("Não foi possível entrar: a conta não foi encontrada.", True))
                return
            except Exception as erro:
                fluxos_codigo.registrar_falha("registro do novo aceite", erro)
                mostrar_mensagem(mensagem, ("Não foi possível registrar o aceite. Tente novamente.", True))
                page.update()
                return
            sessao.autenticar(usuario)
            mostrar_tela_principal()

        botao_aceitar = ft.Button(content="Aceitar", width=330, data="aceitar_documentos", on_click=aceitar)
        estilo_botao_primario(botao_aceitar, True)
        botao_sair = ft.TextButton(content="Sair", data="sair_novo_aceite", on_click=lambda e: mostrar_tela_login(),
                                   style=ft.ButtonStyle(color=cores.texto_principal))

        blocos = []
        for item in itens:
            blocos.append(ft.Container(
                width=330, bgcolor=cores.fundo_card, border_radius=12, padding=14,
                border=ft.Border.all(1, cores.borda_suave),
                content=ft.Column(spacing=6, controls=[
                    *linhas_de_mudancas(item), link_documento(item["documento"], item["rotulo"]),
                ]),
            ))
        tela = ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.CENTER, **ROLAGEM_DE_TELA,
            controls=[
                *aviso_demonstracao(), ft.Container(height=20),
                ft.Text("Os documentos do Sino mudaram", size=20, weight=ft.FontWeight.BOLD,
                        color=cores.texto_principal, data="titulo_novo_aceite"),
                ft.Text("Para continuar, leia o resumo das mudanças e aceite as novas versões. "
                        "Sem o aceite, não é possível entrar.", size=13, width=330,
                        text_align=ft.TextAlign.CENTER, color=cores.texto_secundario),
                ft.Container(height=12), *blocos, ft.Container(height=12),
                botao_aceitar, mensagem, botao_sair,
            ],
        )
        page.add(tela)
        page.update()

    def mostrar_aviso_documentos(itens):
        """5.53: ajuste menor -- aviso com o resumo, sem bloquear. "Entendi"
        grava a ciência; se a gravação falhar, o aviso volta no próximo login."""
        def entendi(e):
            try:
                database.registrar_documentos(usuario_atual["id"],
                                              ciencias={i["documento"]: i["versao"] for i in itens})
            except Exception as erro:
                fluxos_codigo.registrar_falha("registro da ciência dos documentos", erro)
            page.pop_dialog()
            page.update()

        conteudo = [linha for item in itens for linha in linhas_de_mudancas(item)]
        conteudo.append(ft.Text("Os textos completos estão em Ajustes > Sobre e privacidade.", size=13,
                                color=cores.texto_secundario))
        page.show_dialog(ft.AlertDialog(
            modal=True, data="aviso_documentos",
            title=ft.Text("Documentos atualizados", color=cores.texto_principal),
            content=ft.Column(tight=True, spacing=8, controls=conteudo),
            actions=[ft.TextButton(content="Entendi", data="entendi_documentos", on_click=entendi,
                                   style=ft.ButtonStyle(color=cores.acao_primaria))],
            bgcolor=cores.fundo_dialogo,
        ))
        page.update()

    # ======================================================
    #  TELA DE LOGIN / CADASTRO
    # ======================================================
    def mostrar_tela_login(mensagem_inicial=None):
        encerrar_operacoes()
        aplicar_tema(modulo_cores.TEMA_PADRAO)  # autenticação sempre em Claro (5.36, P8)
        page.controls.clear()
        page.padding = 24
        modo_cadastro = [False]
        estado_cadastro = {"controle": None}

        logo = logotipo_sino(LOGOTIPO_LADO_LOGIN, data="logotipo_login")  # 6.13 (logotipo)

        titulo = ft.Text("Bem-vindo de volta", size=20, weight=ft.FontWeight.BOLD, color=cores.texto_principal)
        subtitulo = ft.Text("Suas contas, sob controle.", size=13, color=cores.texto_secundario)

        campo_nome = ft.TextField(label="Nome completo", hint_text="Seu nome", width=330, visible=False,
                                   color=cores.texto_principal)
        # 5.46 (M5): contador do nome sempre oculto; limite, aviso e som mantidos.
        limite_nome_cadastro = ligar_contador_de_limite(campo_nome, "nome_usuario", limites.LIMITE_NOME_USUARIO,
                                                        mostrar_contador=False)
        campo_email = ft.TextField(label="E-mail", hint_text="voce@email.com", width=330, color=cores.texto_principal)
        campo_senha = ft.TextField(label="Senha", hint_text="********", password=True,
                                    can_reveal_password=True, width=330, color=cores.texto_principal)
        # Etapa 10, Bloco 4: confirmação da senha só no Cadastro (mesmo padrão
        # do campo Senha; visível e esvaziada em alternar_modo).
        campo_confirmar_senha = ft.TextField(label="Confirmar senha", hint_text="********", password=True,
                                             can_reveal_password=True, width=330, visible=False,
                                             color=cores.texto_principal)
        # RF15: aceite dos Termos de Uso/Política de Privacidade, exigido só no
        # Cadastro (mesmo padrão de visibilidade de campo_nome -- alternado em
        # alternar_modo, resetado a cada troca de modo).
        campo_aceite_termos = ft.Checkbox(
            label="Li e aceito os Termos de Uso e a Política de Privacidade.",
            value=False, visible=False, width=330,
        )
        mensagem = ft.Text(value="", color=cores.texto_sucesso)

        # RF15/5.37: os documentos podem ser lidos antes do aceite. A tela do
        # formulário é guardada e reexibida ao voltar, com os campos (e o
        # aceite) exatamente como estavam; ler não marca o aceite.
        def voltar_ao_formulario():
            page.controls.clear()
            page.padding = 24
            page.add(tela_autenticacao)
            page.update()

        def travar_formulario(travado):
            """
            Bloco 3 (B3): durante o envio do código, os campos capturados no
            clique não podem ser editados. Os links dos documentos e a troca de
            modo continuam ativos: eles cancelam o pedido.
            """
            for campo in (campo_nome, campo_email, campo_senha, campo_confirmar_senha, campo_aceite_termos):
                campo.disabled = travado

        def cancelar_pedido_cadastro():
            """Sair do formulário (trocar de modo, ler um documento) cancela o pedido de código em andamento."""
            controle = estado_cadastro["controle"]
            if controle is not None and controle.ativo:
                controle.encerrar()
                estilo_botao_primario(botao_principal, True)
                mensagem.value = ""
            travar_formulario(False)

        def abrir_documento_do_cadastro(chave):
            cancelar_pedido_cadastro()
            mostrar_documento(chave, voltar_ao_formulario)

        def link_documento(chave):
            rotulo, _ = documentos.DOCUMENTOS[chave]
            return ft.TextButton(
                content=f"Ler {rotulo}", on_click=lambda e: abrir_documento_do_cadastro(chave),
                style=ft.ButtonStyle(color=cores.acao_primaria),
            )

        links_documentos = ft.Row(
            visible=False, width=330, wrap=True, spacing=0, alignment=ft.MainAxisAlignment.CENTER,
            controls=[link_documento("termos"), link_documento("politica")],
        )

        def ao_clicar_botao_principal(e):
            # A senha nunca é transformada (5.33): sem strip nem limite máximo;
            # uma nova senha com espaços é recusada como veio. No login, as
            # regras de nova senha não se aplicam (senhas anteriores, mesmo
            # curtas ou com espaços, continuam entrando, CT82).
            email = ler_email_digitado(campo_email)  # v7.0 5.41: limpeza única
            senha = campo_senha.value if campo_senha.value else ""

            if modo_cadastro[0]:
                nome = campo_nome.value.strip() if campo_nome.value else ""
                erro_nome = erro_de_limite("nome_usuario", nome, limites.LIMITE_NOME_USUARIO)
                erro_senha = erro_de_nova_senha(senha)
                if not nome or not email or not senha:
                    mensagem.value = "Preencha nome, e-mail e senha."
                    mensagem.color = cores.texto_erro
                elif erro_nome:
                    mensagem.value = erro_nome
                    mensagem.color = cores.texto_erro
                elif erro_senha:
                    # 5.33/RF37: mesma regra do banco (database.validar_nova_senha);
                    # campos e aceite ficam como estão para a correção.
                    mensagem.value = erro_senha
                    mensagem.color = cores.texto_erro
                elif (campo_confirmar_senha.value or "") != senha:
                    # Bloco 4: comparação exata (a senha nunca é transformada);
                    # nada é pedido ao serviço nem gravado.
                    mensagem.value = "As senhas não coincidem."
                    mensagem.color = cores.texto_erro
                elif not campo_aceite_termos.value:
                    # RF15: aceite é obrigatório para prosseguir -- o código nem
                    # chega a ser pedido sem ele.
                    mensagem.value = (
                        "Você precisa aceitar os Termos de Uso e a Política de "
                        "Privacidade para criar sua conta."
                    )
                    mensagem.color = cores.texto_erro
                else:
                    # Etapa 8 (RF01/5.31): a conta só é criada depois de confirmar
                    # o e-mail por código. O formato vale para todo novo endereço.
                    email_cadastro, erro_email = validar_email_digitado(email)
                    if erro_email:
                        mensagem.value = erro_email
                        mensagem.color = cores.texto_erro
                    else:
                        iniciar_pedido_cadastro(nome, email_cadastro, senha)
                        return

            else:
                if not email or not senha:
                    mensagem.value = "Preencha e-mail e senha."
                    mensagem.color = cores.texto_erro
                else:
                    usuario = database.verificar_login(email, senha)
                    if usuario:
                        entrar_conferindo_documentos(usuario)
                        return
                    else:
                        # v7.0 5.41 (E3) e 5.42 (S1): consulta com o e-mail limpo
                        # só nas extremidades e senha exata; as orientações só
                        # aparecem depois da recusa.
                        mensagem.value = mensagem_de_senha_recusada("E-mail ou senha incorretos.", senha, email)
                        mensagem.color = cores.texto_erro

            page.update()

        # ---------------------------------------------- cadastro com código
        def iniciar_pedido_cadastro(nome, email, senha):
            servico = obter_servico()
            if servico is None:
                mostrar_mensagem(mensagem, (fluxos_codigo.MENSAGEM_NAO_CONFIGURADO, True))
                page.update()
                return
            anterior = estado_cadastro["controle"]
            if anterior is not None and anterior.ativo and anterior.ocupado:
                return  # clique repetido
            controle = novo_controle()
            estado_cadastro["controle"] = controle

            def liberar_formulario(conteudo):
                travar_formulario(False)
                estilo_botao_primario(botao_principal, True)
                mostrar_mensagem(mensagem, conteudo)
                page.update()

            controle.ao_falhar = liberar_formulario
            controle.reservar()
            travar_formulario(True)
            estilo_botao_primario(botao_principal, False)
            mostrar_mensagem(mensagem, ("Enviando código…", False))
            page.update()
            page.run_task(controle.executar, pedir_codigo_cadastro, controle, servico, nome, email, senha)

        async def pedir_codigo_cadastro(controle, servico, nome, email, senha):
            conteudo = None
            foi_para_o_codigo = False
            try:
                if await controle.em_thread(database.email_em_uso, email):
                    conteudo = ("Já existe uma conta com esse e-mail.", True)
                    return
                senha_validada = await controle.em_thread(database.hash_de_nova_senha, senha)
                if not controle.ativo:
                    return
                operacao = servico.cliente.nova_operacao("cadastro", email)
                controle.operacao = operacao
                resultado = await servico.cliente.pedir_codigo(operacao)
                if not controle.ativo:
                    return
                if type(resultado).__name__ == "CodigoSolicitado":
                    campo_senha.value = ""  # o cadastro pendente guarda só a SenhaValidada
                    campo_confirmar_senha.value = ""
                    foi_para_o_codigo = True
                    mostrar_etapa_codigo_cadastro(controle, servico, operacao, nome, email, senha_validada)
                    return
                operacao.descartar()
                controle.operacao = None
                conteudo = fluxos_codigo.mensagem_do_pedido(resultado)
            except database.SenhaInvalidaError as ex:
                conteudo = (str(ex), True)
            except Exception as ex:
                fluxos_codigo.registrar_falha("pedido de código do cadastro", ex)
                conteudo = (fluxos_codigo.MENSAGEM_FALHA_GENERICA, True)
            finally:
                if controle.ativo and not foi_para_o_codigo:
                    travar_formulario(False)
                    estilo_botao_primario(botao_principal, True)
                    mostrar_mensagem(mensagem, conteudo)
                    page.update()

        def mostrar_etapa_codigo_cadastro(controle, servico, operacao, nome, email, senha_validada):
            def voltar(e=None):
                if controle.em_gravacao:
                    return  # gravando: o resultado real será mostrado
                controle.encerrar()
                travar_formulario(False)
                estilo_botao_primario(botao_principal, True)
                mensagem.value = ""
                voltar_ao_formulario()

            async def confirmar(codigo):
                resultado = await servico.cliente.validar_codigo(operacao, codigo)
                if not controle.ativo:
                    return
                if type(resultado).__name__ != "AutorizacaoVerificada":
                    etapa.terminar(fluxos_codigo.mensagem_da_validacao(resultado))
                    return
                etapa.ocupar("Salvando…", permitir_voltar=False)
                # 5.53: o aceite do cadastro vale para as versões vigentes exibidas.
                await concluir(controle.gravar_com_nova_tentativa(
                    database.concluir_cadastro, resultado, nome, email, senha_validada, servico.relogio,
                    documentos.versoes_atuais()))

            async def tentar_novamente():
                await concluir(controle.repetir_gravacao(autorizacao_ja_usada))

            async def concluir(gravacao):
                """Primeira gravação ou nova tentativa (B1): mesma autorização e mesmos dados."""
                try:
                    await gravacao
                except (database.EmailEmUsoError, database.EmailInvalidoError,
                        database.AutorizacaoRecusadaError) as ex:  # definitivas: inclui expirada e já usada
                    if controle.ativo:
                        etapa.sair_da_nova_tentativa()
                        etapa.terminar((str(ex), True))
                    return
                except Exception as ex:
                    fluxos_codigo.registrar_falha("conclusão do cadastro", ex)
                    if controle.ativo:
                        if controle.gravacao_pendente is not None:
                            etapa.pedir_nova_tentativa((fluxos_codigo.MENSAGEM_NOVA_TENTATIVA, True),
                                                       tentar_novamente)
                        else:
                            etapa.sair_da_nova_tentativa()
                            etapa.terminar((fluxos_codigo.MENSAGEM_FALHA_GENERICA, True))
                    return
                if controle.ativo:  # gravado: nunca apresentado como cancelado
                    mostrar_tela_login(("Conta criada com sucesso! Faça login para continuar.", False))

            async def reenviar():
                resultado = await servico.cliente.pedir_codigo(operacao)
                if not controle.ativo:
                    return
                if type(resultado).__name__ == "CodigoSolicitado":
                    etapa.terminar((f"Enviamos um novo código para {email}.", False))
                else:
                    etapa.terminar(fluxos_codigo.mensagem_do_pedido(resultado))  # inclusive a recusa "Aguarde"
                iniciar_contador(etapa.contador, operacao)

            etapa = EtapaCodigo(
                controle, servico, titulo="Confirme seu e-mail",
                explicacao=f"Enviamos um código de 6 dígitos para {email}. Digite-o abaixo para concluir o cadastro.",
                ao_confirmar=confirmar, ao_reenviar=reenviar, ao_voltar=voltar, rotulo_voltar="Voltar",
            )
            controle.ao_falhar = etapa.terminar
            page.controls.clear()
            page.add(etapa.tela(logotipo_sino(LOGOTIPO_LADO_LOGIN, data="logotipo_codigo")))  # 6.13 (logotipo, opção A)
            page.update()
            iniciar_contador(etapa.contador, operacao)

        botao_principal = ft.Button(
            content="Entrar",
            width=330,
            bgcolor=cores.acao_primaria,
            color=cores.texto_sobre_acao,
            on_click=ao_clicar_botao_principal,
        )

        def alternar_modo(e):
            cancelar_pedido_cadastro()
            modo_cadastro[0] = not modo_cadastro[0]
            campo_nome.value = ""
            limite_nome_cadastro.sincronizar()
            campo_email.value = ""
            campo_senha.value = ""
            campo_confirmar_senha.value = ""
            campo_aceite_termos.value = False
            if modo_cadastro[0]:
                titulo.value = "Crie sua conta"
                subtitulo.value = "Leva menos de um minuto"
                campo_senha.helper = f"Mínimo de {database.SENHA_MINIMO} caracteres"
                campo_confirmar_senha.visible = True
                campo_nome.visible = True
                links_documentos.visible = True
                campo_aceite_termos.visible = True
                link_esqueci.visible = False
                botao_principal.content = "Criar conta"
                texto_alternar.content = "Já tem conta? Entrar"
            else:
                titulo.value = "Bem-vindo de volta"
                subtitulo.value = "Suas contas, sob controle."
                campo_senha.helper = None
                campo_confirmar_senha.visible = False
                campo_nome.visible = False
                links_documentos.visible = False
                campo_aceite_termos.visible = False
                link_esqueci.visible = True
                botao_principal.content = "Entrar"
                texto_alternar.content = "Não tem conta? Criar conta"
            mensagem.value = ""
            page.update()

        texto_alternar = ft.TextButton(content="Não tem conta? Criar conta", on_click=alternar_modo)
        # Etapa 8 (RF39/5.35): recuperação a partir do login.
        link_esqueci = ft.TextButton(content="Esqueci minha senha", on_click=lambda e: mostrar_tela_recuperacao(),
                                     style=ft.ButtonStyle(color=cores.acao_primaria))

        tela_autenticacao = ft.Column(
            controls=[
                *aviso_demonstracao(),
                ft.Container(height=20),
                logo,
                ft.Container(height=16),
                titulo,
                subtitulo,
                ft.Container(height=24),
                campo_nome,
                campo_email,
                campo_senha,
                campo_confirmar_senha,
                links_documentos,
                campo_aceite_termos,
                ft.Container(height=8),
                botao_principal,
                mensagem,
                link_esqueci,
                texto_alternar,
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            **ROLAGEM_DE_TELA,
        )
        if mensagem_inicial is not None:
            mostrar_mensagem(mensagem, mensagem_inicial)
        page.add(tela_autenticacao)
        page.update()

    # ======================================================
    #  RECUPERAÇÃO DE SENHA (Etapa 8: RF39, 5.35)
    # ======================================================
    def mostrar_tela_recuperacao():
        """
        Login -> Esqueci minha senha -> e-mail -> código -> nova senha ->
        login. Sempre no tema Claro (P8). A resposta ao pedido é neutra: a tela
        segue para o código com a mesma mensagem, exista ou não conta
        verificada com o e-mail (sem conta, o pedido vai com `sem_envio` e
        nenhum código chega). O formato do e-mail é conferido antes de
        qualquer consulta à conta.
        """
        encerrar_operacoes()
        aplicar_tema(modulo_cores.TEMA_PADRAO)
        page.controls.clear()
        page.overlay.clear()
        page.padding = 24
        controle = novo_controle()
        estado = {"passo": 1, "email": None, "sem_envio": False, "autorizacao": None,
                  "ocupada": False, "contador": None}

        def campo_senha_nova(rotulo, ajuda=None):
            return ft.TextField(label=rotulo, helper=ajuda, password=True, can_reveal_password=True, width=330,
                                visible=False, color=cores.texto_principal, **estilo_campo_texto())

        titulo = ft.Text("Redefinir senha", size=20, weight=ft.FontWeight.BOLD, color=cores.texto_principal)
        explicacao = ft.Text("Informe o e-mail da sua conta para receber um código.", size=13, width=330,
                             color=cores.texto_secundario, text_align=ft.TextAlign.CENTER)
        campo_email = ft.TextField(label="E-mail", hint_text="voce@email.com", width=330,
                                   color=cores.texto_principal, **estilo_campo_texto())
        campo_cod = novo_campo_codigo()
        campo_cod.visible = False
        campo_nova = campo_senha_nova("Nova senha", ajuda=f"Mínimo de {database.SENHA_MINIMO} caracteres")
        campo_confirmacao = campo_senha_nova("Confirmar nova senha")
        mensagem = ft.Text("", width=330, text_align=ft.TextAlign.CENTER, color=cores.texto_sucesso)
        botao = ft.Button(content="Enviar código", width=330)
        estilo_botao_primario(botao, True)
        botao_reenviar = ft.TextButton(content=fluxos_codigo.TEXTO_REENVIAR, visible=False, data="reenviar_codigo",
                                       style=ft.ButtonStyle(color=cores.acao_primaria))
        botao_voltar = ft.TextButton(content="Voltar ao login", style=ft.ButtonStyle(color=cores.texto_principal))

        def contador(servico):
            if estado["contador"] is None:
                estado["contador"] = novo_contador_reenvio(controle, servico, botao_reenviar,
                                                           travado=lambda: estado["ocupada"])
            return estado["contador"]

        def limpar_senhas():
            campo_nova.value = ""
            campo_confirmacao.value = ""

        def ir_para(passo, conteudo=None):
            estado["passo"] = passo
            campo_email.visible = passo == 1
            campo_cod.visible = passo == 2
            campo_nova.visible = campo_confirmacao.visible = passo == 3
            botao_reenviar.visible = passo == 2
            botao.content = {1: "Enviar código", 2: "Confirmar código", 3: "Redefinir senha"}[passo]
            explicacao.value = {
                1: "Informe o e-mail da sua conta para receber um código.",
                2: f"Digite o código de 6 dígitos enviado para {estado['email']}.",
                3: "Defina a nova senha da sua conta.",
            }[passo]
            if passo == 1:
                estado["autorizacao"] = None
                campo_cod.value = ""
                limpar_senhas()
            if passo != 2 and estado["contador"] is not None:
                estado["contador"].parar()
            liberar(conteudo)

        def ocupar(texto, permitir_voltar=True):
            estado["ocupada"] = True
            # B3: os dados capturados no clique não mudam enquanto a ação roda.
            for campo in (campo_email, campo_cod, campo_nova, campo_confirmacao):
                campo.disabled = True
            estilo_botao_primario(botao, False)
            botao_reenviar.disabled = True
            botao_voltar.disabled = not permitir_voltar
            mostrar_mensagem(mensagem, (texto, False))
            page.update()

        def liberar(conteudo=None):
            estado["ocupada"] = False
            campo_email.disabled = campo_cod.disabled = False
            campo_nova.disabled = campo_confirmacao.disabled = controle.gravacao_pendente is not None  # B1
            estilo_botao_primario(botao, True)
            botao_reenviar.disabled = False
            if estado["contador"] is not None:
                estado["contador"].mostrar()  # o reenvio só volta se não houver espera
            botao_voltar.disabled = False
            mostrar_mensagem(mensagem, conteudo)
            page.update()

        def modo_nova_tentativa(ativo):
            """B1: "Tentar novamente" repete a mesma gravação; as senhas ficam travadas."""
            campo_nova.disabled = campo_confirmacao.disabled = ativo
            botao.content = "Tentar novamente" if ativo else "Redefinir senha"

        def recomecar(conteudo):
            controle.gravacao_pendente = None
            modo_nova_tentativa(False)
            if controle.operacao is not None:
                controle.operacao.descartar()
                controle.operacao = None
            ir_para(1, conteudo)

        def voltar(e=None):
            if controle.em_gravacao:
                return  # gravando: o resultado real será mostrado
            controle.encerrar()  # descarta também a gravação pendente
            estado["autorizacao"] = None
            limpar_senhas()
            mostrar_tela_login()

        async def pedir(servico, email):
            try:
                conta_verificada = await controle.em_thread(database.existe_conta_verificada, email)
            except Exception as ex:
                fluxos_codigo.registrar_falha("consulta da recuperação", ex)
                liberar((fluxos_codigo.MENSAGEM_FALHA_GENERICA, True))
                return
            if not controle.ativo:
                return
            operacao = servico.cliente.nova_operacao("recuperacao_senha", email)
            controle.operacao = operacao
            estado["email"], estado["sem_envio"] = email, not conta_verificada
            resultado = await servico.cliente.pedir_codigo(operacao, sem_envio=estado["sem_envio"])
            if not controle.ativo:
                return
            if type(resultado).__name__ == "CodigoSolicitado":
                contador(servico)
                ir_para(2, fluxos_codigo.mensagem_do_pedido(resultado, recuperacao=True))
                iniciar_contador(contador(servico), operacao)
                return
            operacao.descartar()
            controle.operacao = None
            liberar(fluxos_codigo.mensagem_do_pedido(resultado, recuperacao=True))

        async def reenviar(servico):
            resultado = await servico.cliente.pedir_codigo(controle.operacao, sem_envio=estado["sem_envio"])
            if controle.ativo:
                liberar(fluxos_codigo.mensagem_do_pedido(resultado, recuperacao=True))  # inclusive "Aguarde"
                iniciar_contador(contador(servico), controle.operacao)

        async def confirmar_codigo(servico, codigo):
            resultado = await servico.cliente.validar_codigo(controle.operacao, codigo)
            if not controle.ativo:
                return
            if type(resultado).__name__ == "AutorizacaoVerificada":
                estado["autorizacao"] = resultado
                ir_para(3, ("Código confirmado. Defina a nova senha.", False))
                return
            liberar(fluxos_codigo.mensagem_da_validacao(resultado))

        async def redefinir(servico, nova):
            autorizacao = estado["autorizacao"]
            if autorizacao is None or not autorizacao.vigente(servico.relogio()):
                recomecar((fluxos_codigo.MENSAGEM_EXPIRADA, True))
                return
            ocupar("Salvando…", permitir_voltar=False)
            await concluir(controle.gravar_com_nova_tentativa(
                database.redefinir_senha_por_autorizacao, autorizacao, estado["email"], nova, servico.relogio))

        async def tentar_novamente():
            ocupar("Salvando…", permitir_voltar=False)
            await concluir(controle.repetir_gravacao(autorizacao_ja_usada))

        async def concluir(gravacao):
            """Primeira gravação ou nova tentativa (B1): mesma autorização, e-mail e nova senha."""
            try:
                await gravacao
            except database.SenhaInvalidaError as ex:  # inválida ou igual à atual: a autorização segue válida
                if controle.ativo:
                    modo_nova_tentativa(False)
                    liberar((str(ex), True))
                return
            except database.AutorizacaoExpiradaError:
                if controle.ativo:
                    recomecar((fluxos_codigo.MENSAGEM_EXPIRADA, True))
                return
            except (database.AutorizacaoRecusadaError, database.ContaNaoEncontradaError,
                    database.SenhaAlteradaDuranteOperacaoError, database.EmailInvalidoError):
                if controle.ativo:
                    recomecar(("Não foi possível redefinir a senha. Comece de novo.", True))
                return
            except Exception as ex:
                fluxos_codigo.registrar_falha("redefinição de senha", ex)
                if controle.ativo:
                    if controle.gravacao_pendente is not None:
                        modo_nova_tentativa(True)
                        liberar((fluxos_codigo.MENSAGEM_NOVA_TENTATIVA, True))
                    else:
                        recomecar((fluxos_codigo.MENSAGEM_FALHA_GENERICA, True))
                return
            limpar_senhas()
            if controle.ativo:  # gravado: nunca apresentado como cancelado
                mostrar_tela_login(("Senha redefinida. Entre com a nova senha.", False))

        def clique_principal(e):
            servico = obter_servico()
            passo = estado["passo"]
            if passo == 1:
                # v7.0 5.41: limpeza única e formato antes de consultar a conta.
                email, erro_email = validar_email_digitado(ler_email_digitado(campo_email))
                if erro_email:
                    liberar((erro_email, True))
                    return
                if servico is None:
                    liberar((fluxos_codigo.MENSAGEM_NAO_CONFIGURADO, True))
                    return
                if not controle.reservar():
                    return
                ocupar("Enviando código…")
                page.run_task(controle.executar, pedir, servico, email)
            elif passo == 2:
                codigo = codigo_digitado(campo_cod)
                if codigo is None:
                    liberar((fluxos_codigo.MENSAGEM_CODIGO_FORMATO, True))
                    return
                if not controle.reservar():
                    return
                ocupar("Confirmando…")
                page.run_task(controle.executar, confirmar_codigo, servico, codigo)
            elif controle.gravacao_pendente is not None:
                if not controle.reservar():
                    return
                page.run_task(controle.executar, tentar_novamente)
            else:
                nova, confirmacao = campo_nova.value or "", campo_confirmacao.value or ""
                if not nova or not confirmacao:
                    liberar(("Preencha a nova senha e a confirmação.", True))
                    return
                if nova != confirmacao:
                    liberar(("A confirmação não confere com a nova senha.", True))
                    return
                mensagem_nova = erro_de_nova_senha(nova)
                if mensagem_nova:
                    liberar((mensagem_nova, True))
                    return
                if not controle.reservar():
                    return
                ocupar("Salvando…", permitir_voltar=False)
                page.run_task(controle.executar, redefinir, servico, nova)

        def clique_reenviar(e):
            if estado["contador"] is not None and estado["contador"].restante() > 0:
                return  # ainda em espera
            if not controle.reservar():
                return
            ocupar("Enviando novo código…")
            page.run_task(controle.executar, reenviar, obter_servico())

        botao.on_click = clique_principal
        botao_reenviar.on_click = clique_reenviar
        botao_voltar.on_click = voltar
        controle.ao_falhar = liberar

        page.add(ft.Column(
            data="tela_recuperacao",
            horizontal_alignment=ft.CrossAxisAlignment.CENTER, **ROLAGEM_DE_TELA,
            controls=[*aviso_demonstracao(), ft.Container(height=20),
                      logotipo_sino(LOGOTIPO_LADO_LOGIN, data="logotipo_recuperacao"), ft.Container(height=16),
                      titulo, explicacao, ft.Container(height=16), campo_email, campo_cod, campo_nova, campo_confirmacao,
                      ft.Container(height=8), botao, mensagem, botao_reenviar, botao_voltar],
        ))
        page.update()

    # ======================================================
    #  PAGAMENTOS PARCIAIS (diálogos compartilhados)
    # ======================================================
    def mostrar_aviso_pagamentos(mensagem, titulo="Ainda não disponível"):
        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=ft.Text(titulo, color=cores.texto_principal),
            content=ft.Text(mensagem, color=cores.texto_principal),
            actions=[ft.Button(content="Entendi", bgcolor=cores.acao_primaria, color=cores.texto_sobre_acao,
                               on_click=lambda e: page.pop_dialog())],
            bgcolor=cores.fundo_dialogo,
        ))

    def confirmar_pagamento_do_saldo(conta_id, pago_centavos, valor_centavos, ao_concluir, marcar=None):
        """"Marcar como paga" numa conta com pagamentos parciais: registra só o
        saldo restante, com a data de hoje, depois de confirmar."""
        saldo = valor_centavos - pago_centavos

        def confirmar(e):
            e.control.disabled = True  # um clique só (o banco também recusa repetir)
            page.pop_dialog()
            try:
                (marcar or database.marcar_conta_como_paga)(conta_id)  # F1: a fatura passa pelas regras da F1
            except supercontas.SupercontaError as recusa:
                mostrar_aviso_pagamentos(str(recusa), titulo="Nada foi registrado")
                return
            ao_concluir()

        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=ft.Text("Marcar como paga?", color=cores.texto_principal),
            content=ft.Text(
                f"Já foram pagos {formatar_moeda(pagamentos.reais(pago_centavos))} de "
                f"{formatar_moeda(pagamentos.reais(valor_centavos))}. Será registrado só o saldo devedor, "
                f"{formatar_moeda(pagamentos.reais(saldo))}, com a data de hoje. "
                "Os pagamentos anteriores são mantidos.",
                color=cores.texto_principal,
            ),
            actions=[
                ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                              style=ft.ButtonStyle(color=cores.acao_primaria)),
                ft.Button(content=f"Pagar {formatar_moeda(pagamentos.reais(saldo))}",
                          bgcolor=cores.acao_primaria, color=cores.texto_sobre_acao, on_click=confirmar),
            ],
            bgcolor=cores.fundo_dialogo,
        ))

    def mostrar_dialogo_pagamento_parcial(conta_id, nome, situacao, ao_concluir, registrar_pagamento=None,
                                          descricao_opcional=False, maximo_centavos=None, motivo_do_maximo=None,
                                          quitacao_incompleta=None):
        """Registra um pagamento parcial: valor e data (hoje por padrão). O
        limite fica no `helper`, visível com ou sem foco no campo. F1: `maximo_centavos` abaixo do saldo
        (D4: fatura com compras acima do total informado -- o parcial não pode quitá-la).
        `quitacao_incompleta` (F1, C1): ver `f1_quitacao_incompleta`; sem ele, a mensagem oficial."""
        saldo = situacao["saldo_centavos"]
        maximo = saldo if maximo_centavos is None else min(saldo, maximo_centavos)
        campo_valor = ft.TextField(label="Valor a pagar",
                                   helper=f"Valor máximo: {formatar_moeda(pagamentos.reais(maximo))}"
                                   + (f" ({motivo_do_maximo})" if motivo_do_maximo else ""),
                                   keyboard_type=ft.KeyboardType.NUMBER, color=cores.texto_principal,
                                   autofocus=True, **estilo_campo_texto())
        campo_data = ft.TextField(label="Data do pagamento", value=date.today().strftime("%d/%m/%Y"),
                                  hint_text="dd/mm/aaaa", color=cores.texto_principal, **estilo_campo_texto())
        campo_descricao = f1_campo_descricao_do_pagamento() if descricao_opcional else None
        erro = ft.Text("", color=cores.texto_erro, size=12)

        def linha(rotulo, valor, negrito=False):
            return ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
                ft.Text(rotulo, size=14, color=cores.texto_secundario),
                ft.Text(valor, size=14, color=cores.texto_principal,
                        weight=ft.FontWeight.BOLD if negrito else None),
            ])

        def registrar(e):
            centavos = pagamentos.centavos_do_texto(campo_valor.value)
            try:
                data = datetime.strptime((campo_data.value or "").strip(), "%d/%m/%Y").date()
            except ValueError:
                data = None
            if centavos is None:
                erro.value = "Informe um valor maior que zero, com no máximo dois decimais."
            elif centavos > saldo:
                erro.value = f"O valor é maior que o saldo devedor ({formatar_moeda(pagamentos.reais(saldo))})."
            elif centavos > maximo:
                erro.value = f"O valor máximo agora é {formatar_moeda(pagamentos.reais(maximo))} ({motivo_do_maximo})."
            elif data is None:
                erro.value = "Informe a data no formato dd/mm/aaaa."
            elif data > date.today():
                erro.value = "A data de pagamento não pode ser no futuro."
            else:
                botao_registrar.disabled = True
                try:
                    extra = {} if campo_descricao is None else {"descricao": campo_descricao.value}
                    nova = (registrar_pagamento or pagamentos.registrar_pagamento_parcial)(
                        conta_id, centavos, data.isoformat(), **extra,
                                                                  saldo_esperado_centavos=saldo)
                except (pagamentos.PagamentoError, supercontas.SupercontaError,
                        limites.LimiteDeCaracteresError) as recusa:
                    erro.value = str(recusa)
                    botao_registrar.disabled = False
                else:
                    page.pop_dialog()
                    if nova["status"] == "pago" and quitacao_incompleta:  # F1 (C1): paga, mas não regularizada
                        mensagem = (f"Pagamento de {formatar_moeda(pagamentos.reais(centavos))} registrado. "
                                    f"{quitacao_incompleta[0]}. {quitacao_incompleta[1]}")
                    elif nova["status"] == "pago":
                        mensagem = (f"Pagamento de {formatar_moeda(pagamentos.reais(centavos))} registrado. "
                                    f"Com ele, '{nome}' foi paga por completo.")
                    else:
                        mensagem = (f"Pagamento de {formatar_moeda(pagamentos.reais(centavos))} registrado. "
                                    f"Pago até agora: {formatar_moeda(pagamentos.reais(nova['pago_centavos']))} "
                                    f"de {formatar_moeda(pagamentos.reais(nova['valor_centavos']))}. "
                                    f"Saldo devedor: {formatar_moeda(pagamentos.reais(nova['saldo_centavos']))}.")
                    ao_concluir()
                    mostrar_aviso_pagamentos(mensagem, titulo="Pagamento registrado")
                    return
            page.update()

        botao_registrar = ft.Button(content="Registrar pagamento", bgcolor=cores.acao_primaria,
                                    color=cores.texto_sobre_acao, on_click=registrar)
        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=ft.Text("Registrar pagamento parcial", color=cores.texto_principal),
            content=ft.Column(tight=True, spacing=12, width=340, controls=[
                linha("Valor da conta", formatar_moeda(pagamentos.reais(situacao["valor_centavos"]))),
                linha("Já pago", formatar_moeda(pagamentos.reais(situacao["pago_centavos"]))),
                linha("Saldo devedor", formatar_moeda(pagamentos.reais(saldo)), negrito=True),
                campo_valor,
                campo_data,
                *([] if campo_descricao is None else [campo_descricao]),  # F1
                erro,
            ]),
            actions=[
                ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                              style=ft.ButtonStyle(color=cores.acao_primaria)),
                botao_registrar,
            ],
            bgcolor=cores.fundo_dialogo,
        ))

    def linhas_dos_pagamentos(situacao, largo, ao_alterar=None, quitou_id=None, quitacao_incompleta=None):
        """Uma linha por pagamento (data, tipo, valor), separadas, na ordem do
        histórico; estornados riscados, com a data do estorno. Com
        `ao_alterar`: lápis e lixeira discretos nos ativos e só a lixeira de
        exclusão definitiva nos estornados. `quitou_id`: o
        pagamento que completou o valor recebe a indicação discreta "Conta
        quitada" (F1, C1: com `quitacao_incompleta`, o rótulo dela, p. ex. "Total conhecido pago")."""
        def acao(icone_acao, nome, dica, dado, abrir):
            return ft.IconButton(
                icon=icone_com_nome(icone_acao, nome, cores.texto_secundario, 20),
                icon_size=20, icon_color=cores.texto_secundario, tooltip=dica, data=dado,
                on_click=lambda e: abrir(),
            )

        rotulos = pagamentos.rotulos_para_exibir(situacao)
        linhas = []
        if not situacao["pagamentos"]:
            vazio = ("Conta paga sem pagamentos individuais registrados." if situacao["paga_sem_registros"]
                     else "Nenhum pagamento registrado.")
            linhas += [ft.Divider(height=1, color=cores.divisor),
                       ft.Container(padding=ft.Padding(0, 12, 0, 12),
                                    content=ft.Text(vazio, size=14, color=cores.texto_secundario,
                                                    data="pp_historico_vazio"))]
        for p in situacao["pagamentos"]:
            ativo = p["ativo"]
            cor = cores.texto_principal if ativo else cores.texto_secundario
            data_br = date.fromisoformat(p["data_pagamento"]).strftime("%d/%m/%Y")
            texto_valor = formatar_moeda(pagamentos.reais(p["valor_centavos"]))
            detalhes = [ft.Text(rotulos[p["id"]], size=13, color=cores.texto_secundario)]
            if p.get("descricao"):  # F1 (05/11): só aparece quando preenchida
                detalhes.insert(0, ft.Text(p["descricao"], size=13, color=cores.texto_principal,
                                           data=f"pp_descricao_{p['id']}"))
            if p["id"] == quitou_id:
                detalhes.append(ft.Text(quitacao_incompleta[0] if quitacao_incompleta else "Conta quitada", size=13,
                                        color=cores.detalhes_icone, data="pp_quitou"))
            if not ativo:
                detalhes.append(ft.Text(
                    f"Estornado em {date.fromisoformat(p['estornado_em']).strftime('%d/%m/%Y')}",
                    size=13, weight=ft.FontWeight.BOLD, color=cores.texto_secundario))
            valor = ft.Text(texto_valor, size=15, weight=ft.FontWeight.BOLD, color=cor,
                            style=None if ativo else ft.TextStyle(decoration=ft.TextDecoration.LINE_THROUGH))
            if ativo and ao_alterar is not None:
                descricao = f"pagamento de {texto_valor} em {data_br}"
                botoes = [
                    acao(ft.Icons.EDIT_OUTLINED, f"Editar {descricao}", "Editar pagamento", f"pp_editar_{p['id']}",
                         lambda pg=p: mostrar_dialogo_editar_pagamento(pg, situacao, ao_alterar,
                                                                       quitacao_incompleta)),
                    acao(ft.Icons.DELETE_OUTLINE, f"Desfazer {descricao}", "Desfazer pagamento",
                         f"pp_desfazer_{p['id']}",
                         lambda pg=p: mostrar_dialogo_estornar_pagamento(pg, situacao, ao_alterar,
                                                                         quitacao_incompleta)),
                ]
                lado_direito = (ft.Row(spacing=0, tight=True, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                       controls=[ft.Container(width=8), valor, ft.Container(width=8), *botoes])
                                if largo else
                                ft.Column(spacing=0, horizontal_alignment=ft.CrossAxisAlignment.END,
                                          controls=[valor, ft.Row(spacing=0, tight=True, controls=botoes)]))
            elif ao_alterar is not None:
                # Etapa 3: estornado só tem a lixeira de exclusão
                # definitiva (nunca o lápis), no mesmo lugar dos ícones dos ativos.
                botoes = [acao(ft.Icons.DELETE_OUTLINE,
                               f"Excluir registro estornado de {texto_valor} em {data_br}",
                               "Excluir registro estornado", f"pp_excluir_{p['id']}",
                               lambda pg=p: mostrar_dialogo_excluir_estornado(pg, situacao, ao_alterar))]
                lado_direito = (ft.Row(spacing=0, tight=True, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                       controls=[ft.Container(width=8), valor, ft.Container(width=8), *botoes])
                                if largo else
                                ft.Column(spacing=0, horizontal_alignment=ft.CrossAxisAlignment.END,
                                          controls=[valor, ft.Row(spacing=0, tight=True, controls=botoes)]))
            else:
                lado_direito = valor
            linhas += [
                ft.Divider(height=1, color=cores.divisor),
                ft.Container(
                    data=f"pp_pagamento_{p['id']}",
                    padding=ft.Padding(0, 8, 0, 8),
                    content=ft.Row(spacing=14, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                        ft.Container(
                            width=44, alignment=ft.Alignment.CENTER,
                            content=ft.Icon(ft.Icons.CHECK_CIRCLE_OUTLINE if ativo else ft.Icons.UNDO, size=20,
                                            color=cores.detalhes_icone if ativo else cores.texto_secundario),
                        ),
                        ft.Column(expand=True, spacing=2, controls=[
                            ft.Text(data_br, size=15, weight=ft.FontWeight.BOLD, color=cor),
                            *detalhes,
                        ]),
                        lado_direito,
                    ]),
                ),
            ]
        return linhas

    def secao_pagamentos_registrados(situacao, largo, ao_alterar=None, quitacao_incompleta=None):
        """Detalhes: histórico dos pagamentos no estilo dos cartões, sempre
        presente, com o total pago no cabeçalho. Reorganização, etapa 1: com
        `ao_alterar`, lápis e lixeira nos ativos (gravando na hora, com as
        confirmações) e `ao_alterar()` redesenha os Detalhes depois. Numa conta
        quitada, o último ativo lançado (o que completou o valor e dá a data da
        quitação) leva "Conta quitada" (F1, C1: `quitacao_incompleta` -- ver linhas_dos_pagamentos)."""
        icone = ft.Container(
            width=44, height=44, border_radius=22,
            bgcolor=ft.Colors.with_opacity(0.12, cores.detalhes_icone), alignment=ft.Alignment.CENTER,
            content=ft.Icon(ft.Icons.RECEIPT_LONG_OUTLINED, size=22, color=cores.detalhes_icone),
        )
        quitou_id = pagamentos.pagamento_que_quitou(situacao)
        titulo = ft.Text("Pagamentos registrados", size=15, weight=ft.FontWeight.BOLD, color=cores.texto_principal)
        texto_total = ft.Text(f"Total pago: {formatar_moeda(pagamentos.reais(situacao['pago_centavos']))}",
                              size=15 if largo else 14, weight=ft.FontWeight.BOLD,
                              color=cores.texto_principal, data="pp_total_pago")
        # Exclusão integral da parcelada (10/12/2026): pago acima do total da fatura, só informado
        # (nunca aparece numa conta comum, em que o pago não passa do valor).
        excedente = situacao.get("pago_acima_do_total_centavos", 0)
        if excedente > 0:
            texto_total = ft.Column(spacing=2, horizontal_alignment=ft.CrossAxisAlignment.END if largo else None,
                                    controls=[texto_total, ft.Text(
                                        f"Valor pago excedente: {formatar_moeda(pagamentos.reais(excedente))}",
                                        size=13, color=cores.texto_secundario, data="pp_valor_pago_excedente")])
        if largo:
            cabecalho = ft.Row(spacing=14, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                               controls=[icone, ft.Container(expand=True, content=titulo), texto_total])
        else:
            cabecalho = ft.Row(spacing=14, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                icone, ft.Column(expand=True, spacing=2, controls=[titulo, texto_total])])
        return ft.Container(
            data="pp_historico",
            bgcolor=cores.fundo_card,
            border=ft.Border.all(1, cores.borda_suave),
            border_radius=12,
            padding=ft.Padding(14, 14, 14, 4),
            content=ft.Column(spacing=0, controls=[ft.Container(padding=ft.Padding(0, 0, 0, 12), content=cabecalho),
                                                   *linhas_dos_pagamentos(situacao, largo, ao_alterar=ao_alterar,
                                                                          quitou_id=quitou_id,
                                                                          quitacao_incompleta=quitacao_incompleta)]),
        )

    def data_digitada(campo):
        try:
            return datetime.strptime((campo.value or "").strip(), "%d/%m/%Y").date()
        except ValueError:
            return None

    def resumo_sem_quebra(*partes, separador=" · "):
        """Resumo "Total pago: R$ X · Saldo devedor: R$ Y" que, em janela
        estreita, só quebra entre as partes (espaço não separável dentro delas)."""
        return separador.join(parte.replace(" ", "\u00a0") for parte in partes)

    def frase_pago_e_aberto(situacao, quitacao_incompleta=None):
        moeda = lambda c: formatar_moeda(pagamentos.reais(c))  # noqa: E731
        if situacao["saldo_centavos"] == 0 and quitacao_incompleta:  # F1 (C1): paga, mas não regularizada
            return f"{quitacao_incompleta[0]}, com {moeda(situacao['pago_centavos'])} pagos. {quitacao_incompleta[1]}"
        if situacao["saldo_centavos"] == 0:
            return f"A conta ficou quitada, com {moeda(situacao['pago_centavos'])} pagos."
        return (f"A conta ficou com {moeda(situacao['pago_centavos'])} pagos e "
                f"{moeda(situacao['saldo_centavos'])} em aberto.")

    def frase_da_edicao(pagamento, centavos, data):
        """Título e frase da confirmação conforme o que mudou de fato (sem
        mudança, o diálogo fecha sem confirmação)."""
        data_br = data.strftime("%d/%m/%Y")
        novo_valor = formatar_moeda(pagamentos.reais(centavos))
        if centavos == pagamento["valor_centavos"]:
            return "Data do pagamento alterada", f"A data do pagamento foi alterada para {data_br}."
        if data.isoformat() == pagamento["data_pagamento"]:
            return ("Valor do pagamento alterado",
                    f"O valor do pagamento foi alterado de "
                    f"{formatar_moeda(pagamentos.reais(pagamento['valor_centavos']))} para {novo_valor}.")
        return "Pagamento atualizado", f"O pagamento foi alterado para {novo_valor}, em {data_br}."

    def mostrar_dialogo_editar_pagamento(pagamento, situacao, ao_concluir, quitacao_incompleta=None):
        """Corrige valor e data de um pagamento ativo, no próprio registro."""
        outros = situacao["pago_centavos"] - pagamento["valor_centavos"] if situacao["ativos"] else 0
        limite = situacao["valor_centavos"] - outros
        campo_valor = ft.TextField(label="Valor do pagamento",
                                   value=f"{pagamentos.reais(pagamento['valor_centavos']):.2f}".replace(".", ","),
                                   hint_text=f"Até {formatar_moeda(pagamentos.reais(limite))}",
                                   keyboard_type=ft.KeyboardType.NUMBER, color=cores.texto_principal,
                                   **estilo_campo_texto())
        campo_data = ft.TextField(label="Data do pagamento",
                                  value=date.fromisoformat(pagamento["data_pagamento"]).strftime("%d/%m/%Y"),
                                  hint_text="dd/mm/aaaa", color=cores.texto_principal, **estilo_campo_texto())
        erro = ft.Text("", color=cores.texto_erro, size=12)

        def linha(rotulo, valor, negrito=False):
            return ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
                ft.Text(rotulo, size=14, color=cores.texto_secundario),
                ft.Text(valor, size=14, color=cores.texto_principal,
                        weight=ft.FontWeight.BOLD if negrito else None),
            ])

        def salvar(e):
            centavos = pagamentos.centavos_do_texto(campo_valor.value)
            data = data_digitada(campo_data)
            if centavos is None:
                erro.value = "Informe um valor maior que zero, com no máximo dois decimais."
            elif centavos > limite:
                erro.value = ("Com este valor, os pagamentos somariam mais que o valor da conta "
                              f"(máximo {formatar_moeda(pagamentos.reais(limite))}).")
            elif data is None:
                erro.value = "Informe a data no formato dd/mm/aaaa."
            elif data > date.today():
                erro.value = "A data de pagamento não pode ser no futuro."
            elif centavos == pagamento["valor_centavos"] and data.isoformat() == pagamento["data_pagamento"]:
                page.pop_dialog()  # nada mudou
                return
            else:
                botao_salvar.disabled = True
                try:
                    nova = pagamentos.editar_pagamento(pagamento["id"], centavos, data.isoformat(),
                                                       (pagamento["valor_centavos"], pagamento["data_pagamento"]))
                except pagamentos.PagamentoError as recusa:
                    erro.value = str(recusa)
                    botao_salvar.disabled = False
                else:
                    page.pop_dialog()
                    ao_concluir()
                    titulo, frase = frase_da_edicao(pagamento, centavos, data)
                    mostrar_aviso_pagamentos(f"{frase}\n\n{frase_pago_e_aberto(nova, quitacao_incompleta)}",
                                             titulo=titulo)
                    return
            page.update()

        botao_salvar = ft.Button(content="Salvar", bgcolor=cores.acao_primaria, color=cores.texto_sobre_acao,
                                 on_click=salvar)
        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=ft.Text("Editar pagamento", color=cores.texto_principal),
            content=ft.Column(tight=True, spacing=12, width=340, controls=[
                linha("Valor da conta", formatar_moeda(pagamentos.reais(situacao["valor_centavos"]))),
                linha("Outros pagamentos", formatar_moeda(pagamentos.reais(outros))),
                linha("Máximo permitido", formatar_moeda(pagamentos.reais(limite)), negrito=True),
                campo_valor,
                campo_data,
                erro,
            ]),
            actions=[
                ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                              style=ft.ButtonStyle(color=cores.acao_primaria)),
                botao_salvar,
            ],
            bgcolor=cores.fundo_dialogo,
        ))

    def mostrar_dialogo_estornar_pagamento(pagamento, situacao, ao_concluir, quitacao_incompleta=None):
        """Desfaz um pagamento ativo (estorno rastreável), com confirmação."""
        moeda = lambda c: formatar_moeda(pagamentos.reais(c))  # noqa: E731
        continua = situacao["pago_centavos"] - pagamento["valor_centavos"]
        aberto = situacao["valor_centavos"] - continua

        def confirmar(e):
            e.control.disabled = True  # um clique só (o banco também recusa repetir)
            page.pop_dialog()
            try:
                nova = pagamentos.estornar_pagamento(pagamento["id"],
                                                     (pagamento["valor_centavos"], pagamento["data_pagamento"]))
            except pagamentos.PagamentoError as recusa:
                ao_concluir()
                mostrar_aviso_pagamentos(str(recusa), titulo="Nada foi desfeito")
                return
            ao_concluir()
            mostrar_aviso_pagamentos(
                f"{frase_pago_e_aberto(nova, quitacao_incompleta)} O pagamento desfeito continua no histórico, "
                "marcado como estornado.",
                titulo="Pagamento desfeito")

        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=ft.Text("Desfazer este pagamento?", color=cores.texto_principal),
            content=ft.Column(tight=True, spacing=12, width=340, controls=[
                ft.Text(f"Você está prestes a desfazer o pagamento de {moeda(pagamento['valor_centavos'])} "
                        f"realizado em {date.fromisoformat(pagamento['data_pagamento']).strftime('%d/%m/%Y')}.",
                        size=14, color=cores.texto_principal),
                ft.Text(f"Após a confirmação, esta conta ficará com {moeda(continua)} pagos e "
                        f"{moeda(aberto)} em aberto.", size=14, color=cores.texto_principal),
            ]),
            actions=[
                ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                              style=ft.ButtonStyle(color=cores.acao_primaria)),
                ft.Button(content="Desfazer pagamento", bgcolor=cores.acao_destrutiva,
                          color=cores.texto_sobre_acao, on_click=confirmar),
            ],
            bgcolor=cores.fundo_dialogo,
        ))

    def mostrar_dialogo_excluir_estornado(pagamento, situacao, ao_concluir):
        """Etapa 3: exclusão definitiva de um registro estornado, com confirmação
        (H1: sem aviso extra). Não muda total pago, saldo nem status."""
        def confirmar(e):
            e.control.disabled = True  # um clique só (o banco também recusa repetir)
            page.pop_dialog()
            try:
                pagamentos.excluir_estornado(pagamento["id"], situacao["conta_id"])
            except pagamentos.PagamentoError as recusa:
                ao_concluir()
                mostrar_aviso_pagamentos(str(recusa), titulo="Nada foi excluído")
                return
            ao_concluir()

        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=ft.Text("Excluir registro estornado?", color=cores.texto_principal),
            content=ft.Text("Este registro será excluído permanentemente do histórico de pagamentos. "
                            "A exclusão não alterará o saldo da conta.", color=cores.texto_principal),
            actions=[
                ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                              style=ft.ButtonStyle(color=cores.acao_primaria)),
                ft.Button(content="Excluir definitivamente", bgcolor=cores.acao_destrutiva,
                          color=cores.texto_sobre_acao, on_click=confirmar),
            ],
            bgcolor=cores.fundo_dialogo,
        ))

    def quantidade_de_pagamentos(n):
        extenso = {1: "um", 2: "dois", 3: "três", 4: "quatro", 5: "cinco", 6: "seis", 7: "sete", 8: "oito",
                   9: "nove", 10: "dez"}.get(n, str(n))
        return f"{extenso} pagamento registrado" if n == 1 else f"{extenso} pagamentos registrados"

    def mostrar_dialogo_desfazer_pagamentos(conta_id, ao_concluir):
        """"Desmarcar como paga" numa conta quitada com pagamentos registrados:
        escolher entre desfazer o último pagamento ativo ou todos. Nada é
        gravado antes de Confirmar; os desfeitos ficam no histórico como
        estornados."""
        situacao = pagamentos.obter_situacao(conta_id)
        ativos = situacao["ativos"]
        ids = [p["id"] for p in ativos]
        escolha = {"modo": None}

        def moeda(centavos):
            return formatar_moeda(pagamentos.reais(centavos))

        opcoes = []
        if len(ativos) > 1:
            revertido, continua, aberto = pagamentos.previa_da_reversao(situacao, "ultimo")
            opcoes.append(("ultimo", f"Desfazer o último pagamento ({moeda(revertido)})",
                           f"Os pagamentos anteriores serão mantidos. A conta ficará com {moeda(continua)} "
                           f"pagos e {moeda(aberto)} em aberto."))
        revertido, _, aberto = pagamentos.previa_da_reversao(situacao, "todos")
        opcoes.append(("todos",
                       f"Desfazer todos os pagamentos ({moeda(revertido)})" if len(ativos) > 1
                       else f"Desfazer o pagamento ({moeda(revertido)})",
                       ("Todos os pagamentos registrados serão revertidos." if len(ativos) > 1
                        else "O pagamento registrado será revertido.")
                       + f" A conta ficará com {moeda(aberto)} em aberto."))

        cartoes = ft.Column(spacing=10)
        resumo = ft.Text("Escolha uma opção.", size=14, color=cores.texto_secundario, data="pp_resumo_reversao")

        def montar():
            cartoes.controls = [
                ft.Container(
                    data=f"pp_opcao_{modo}",
                    border=ft.Border.all(2 if escolha["modo"] == modo else 1,
                                         cores.acao_primaria if escolha["modo"] == modo else cores.borda_suave),
                    border_radius=10,
                    padding=12,
                    on_click=lambda e, m=modo: selecionar(m),
                    content=ft.Row(spacing=10, vertical_alignment=ft.CrossAxisAlignment.START, controls=[
                        ft.Icon(ft.Icons.RADIO_BUTTON_CHECKED if escolha["modo"] == modo
                                else ft.Icons.RADIO_BUTTON_UNCHECKED, size=20,
                                color=cores.acao_primaria if escolha["modo"] == modo else cores.texto_secundario),
                        ft.Column(expand=True, spacing=4, controls=[
                            ft.Text(titulo, size=14, weight=ft.FontWeight.BOLD, color=cores.texto_principal),
                            ft.Text(explicacao, size=13, color=cores.texto_secundario),
                        ]),
                    ]),
                )
                for modo, titulo, explicacao in opcoes
            ]

        def selecionar(modo):
            escolha["modo"] = modo
            _, continua, aberto = pagamentos.previa_da_reversao(situacao, modo)
            resumo.value = f"Continuará pago: {moeda(continua)}  ·  Em aberto: {moeda(aberto)}"
            resumo.color = cores.texto_principal
            resumo.weight = ft.FontWeight.BOLD
            botao_confirmar.disabled = False
            botao_confirmar.bgcolor = cores.acao_primaria
            botao_confirmar.color = cores.texto_sobre_acao
            montar()
            page.update()

        def confirmar(e):
            if escolha["modo"] is None:
                return
            botao_confirmar.disabled = True  # um clique só (o banco também recusa repetir)
            page.pop_dialog()
            try:
                nova = pagamentos.desfazer_pagamentos(conta_id, escolha["modo"], ids)
            except pagamentos.PagamentoError as recusa:
                ao_concluir()
                mostrar_aviso_pagamentos(str(recusa), titulo="Nada foi desfeito")
                return
            ao_concluir()
            mostrar_aviso_pagamentos(
                f"A conta ficou com {moeda(nova['pago_centavos'])} pagos e {moeda(nova['saldo_centavos'])} em "
                "aberto. Os pagamentos desfeitos continuam no histórico, marcados como estornados.",
                titulo="Pagamento desfeito" if escolha["modo"] == "ultimo" or len(ids) == 1
                else "Pagamentos desfeitos")

        botao_confirmar = ft.Button(content="Confirmar", disabled=True, on_click=confirmar,
                                    bgcolor=cores.botao_desabilitado_fundo, color=cores.botao_desabilitado_texto)
        montar()
        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=ft.Text("Desfazer pagamentos desta conta?", color=cores.texto_principal),
            content=ft.Column(tight=True, spacing=12, width=340, controls=[
                ft.Text(f"Esta conta possui {quantidade_de_pagamentos(len(ativos))}, totalizando "
                        f"{moeda(situacao['pago_centavos'])}. Escolha como deseja desfazer o pagamento.",
                        size=14, color=cores.texto_principal),
                cartoes,
                resumo,
            ]),
            actions=[
                ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                              style=ft.ButtonStyle(color=cores.acao_primaria)),
                botao_confirmar,
            ],
            bgcolor=cores.fundo_dialogo,
        ))

    # ======================================================
    #  TELA PRINCIPAL
    # ======================================================
    def mostrar_tela_principal(mes_inicial=None):
        """`mes_inicial` = (ano, mes) a manter selecionado (ex.: ao voltar da
        edição aberta pelo lápis); sem ele, o mês atual."""
        encerrar_operacoes()  # sai de qualquer operação com código em andamento
        page.controls.clear()
        page.padding = 0

        hoje = date.today()
        mes_atual = list(mes_inicial) if mes_inicial else [hoje.year, hoje.month]

        avatar = logotipo_sino(LOGOTIPO_LADO_INICIO, data="logotipo_inicio")  # 6.13 (logotipo)

        nome_usuario = ft.Text(usuario_atual["nome"] or "", size=16, weight=ft.FontWeight.BOLD, color=cores.texto_principal)

        sino = ft.Stack(
            controls=[
                ft.Icon(ft.Icons.NOTIFICATIONS_NONE, size=24, color=cores.texto_principal),
                ft.Container(width=8, height=8, bgcolor=cores.indicador_notificacao, border_radius=4, right=0, top=0),
            ],
            width=28,
            height=28,
        )

        cabecalho_topo = ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            controls=[
                ft.Row(
                    controls=[
                        avatar,
                        ft.Container(width=10),
                        ft.Column(
                            controls=[
                                ft.Text("Olá,", size=13, color=cores.texto_secundario),
                                nome_usuario,
                            ],
                            spacing=0,
                        ),
                    ]
                ),
                sino,
            ],
        )

        texto_mes = ft.Text("", size=14, weight=ft.FontWeight.BOLD, color=cores.texto_principal)

        def mudar_mes(delta):
            mes_atual[1] += delta
            if mes_atual[1] > 12:
                mes_atual[1] = 1
                mes_atual[0] += 1
            elif mes_atual[1] < 1:
                mes_atual[1] = 12
                mes_atual[0] -= 1
            atualizar_dados()

        def ir_para_mes(ano, mes):
            # v7.0 5.44 (M3): navegação pelo seletor -- mesmo caminho das setas
            # (mes_atual alterado no lugar, lido por Ver status e pela volta da
            # edição; geração sob demanda dentro de atualizar_dados).
            page.pop_dialog()
            mes_atual[0], mes_atual[1] = ano, mes
            atualizar_dados()

        def abrir_seletor_de_mes(e=None):
            """
            v7.0 5.44 (M3-1 a M3-4): diálogo com o ano (setas, dentro da faixa)
            e a grade dos 12 meses. Abrir, trocar o ano e cancelar não navegam
            nem geram ocorrências; só a escolha de um mês (ou "Mês atual").
            """
            hoje_seletor = date.today()
            primeiro_ano, ultimo_ano = faixa_de_anos(
                database.anos_com_contas(usuario_atual["id"]), hoje_seletor.year, mes_atual[0])
            ano_no_dialogo = {"valor": mes_atual[0]}
            foco = ft.BorderSide(3, cores.texto_principal)

            def botao_do_mes(mes):
                ano = ano_no_dialogo["valor"]
                exibido = (ano, mes) == tuple(mes_atual)
                de_hoje = (ano, mes) == (hoje_seletor.year, hoje_seletor.month)
                lado = {ft.ControlState.FOCUSED: foco}
                if de_hoje:
                    # Contorno do mês de hoje na cor de ação; sobre o fundo
                    # preenchido (mesma cor) ele sumiria, então, quando os dois
                    # coincidem, o contorno usa a cor do texto principal.
                    lado[ft.ControlState.DEFAULT] = ft.BorderSide(
                        2, cores.texto_principal if exibido else cores.acao_primaria)
                # Sino 6.9 (E11, variante EB): nome acessível e estado
                # "selecionado" no próprio botão focável -- MergeSemantics junta
                # o `selected` do Semantics interno, o papel de botão do Button e
                # o semantics_label do texto num único elemento (sem um pai com
                # o nome repetido). O texto herda o estilo do botão (tamanho e
                # peso); só a cor é explícita.
                cor_do_texto = cores.texto_sobre_acao if exibido else cores.texto_principal
                return ft.MergeSemantics(
                    expand=True,   # a largura vem da linha
                    content=ft.Semantics(
                        selected=exibido,
                        content=ft.Button(
                            content=ft.Text(MESES_PT[mes - 1][:3], color=cor_do_texto,
                                            semantics_label=nome_do_mes_no_seletor(ano, mes, exibido, de_hoje)),
                            elevation=0,
                            bgcolor=cores.acao_primaria if exibido else cores.fundo_dialogo,
                            color=cor_do_texto,
                            style=ft.ButtonStyle(
                                side=lado, padding=0,
                                shape=ft.RoundedRectangleBorder(radius=8),
                            ),
                            data=("mes_do_seletor", ano, mes),
                            on_click=lambda e, mes=mes: ir_para_mes(ano_no_dialogo["valor"], mes),
                        ),
                    ),
                )

            def seta_de_ano(icone, nome, desabilitada, passo):
                # RNF14: o tooltip não dá nome acessível no Linux (AT-SPI), então
                # o nome vai no semantics_label do ícone, como nas setas de mês de
                # Início; a dica do mouse continua. Cor do ícone igual à de antes
                # (na janela real o disabled_color não chegava ao ícone e a seta
                # desabilitada já aparecia na cor do texto principal).
                return ft.IconButton(
                    icon=ft.Icon(icone, semantics_label=nome, color=cores.texto_principal),
                    tooltip=nome, icon_color=cores.texto_principal,
                    disabled_color=cores.botao_desabilitado_texto,
                    disabled=desabilitada, on_click=lambda e: trocar_ano(passo),
                )

            def conteudo():
                ano = ano_no_dialogo["valor"]
                return ft.Column(
                    tight=True, spacing=8, width=260,
                    controls=[
                        ft.Row(
                            alignment=ft.MainAxisAlignment.CENTER,
                            controls=[
                                seta_de_ano(ft.Icons.CHEVRON_LEFT, "Ano anterior", ano <= primeiro_ano, -1),
                                ft.Text(str(ano), size=16, weight=ft.FontWeight.BOLD, color=cores.texto_principal),
                                seta_de_ano(ft.Icons.CHEVRON_RIGHT, "Próximo ano", ano >= ultimo_ano, 1),
                            ],
                        ),
                        *[ft.Row(spacing=8, controls=[botao_do_mes(linha * 3 + coluna) for coluna in (1, 2, 3)])
                          for linha in range(4)],
                    ],
                )

            def trocar_ano(delta):
                novo = ano_no_dialogo["valor"] + delta
                if primeiro_ano <= novo <= ultimo_ano:
                    ano_no_dialogo["valor"] = novo
                    dialogo.content = conteudo()
                    page.update()

            mes_de_hoje_exibido = tuple(mes_atual) == (hoje_seletor.year, hoje_seletor.month)
            dialogo = ft.AlertDialog(
                title=ft.Text("Escolher mês e ano", color=cores.texto_principal),
                content=conteudo(),
                actions=[
                    ft.TextButton(
                        content="Mês atual", disabled=mes_de_hoje_exibido,
                        style=ft.ButtonStyle(color=cores.botao_desabilitado_texto if mes_de_hoje_exibido
                                             else cores.acao_primaria),
                        on_click=lambda e: ir_para_mes(date.today().year, date.today().month),
                    ),
                    ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                                  style=ft.ButtonStyle(color=cores.acao_primaria)),
                ],
                bgcolor=cores.fundo_dialogo,
            )
            page.show_dialog(dialogo)

        # v7.0 5.44 (M3-3): mês e ano com seta para baixo, uma única área
        # clicável (botão: recebe foco pelo Tab e abre com Enter ou Espaço),
        # separada das setas; contorno visível no foco; nome acessível com o
        # período no próprio botão (Sino 6.9: semantics_label de texto_mes,
        # atualizado em atualizar_dados; sem Semantics externo duplicado).
        # 6.13 (E2): o mesmo botão, como pílula verde-clara (protótipo aprovado).
        abrir_periodo = ft.TextButton(
            content=ft.Row(
                tight=True, spacing=0,
                controls=[texto_mes,
                          ft.Icon(ft.Icons.ARROW_DROP_DOWN, size=20, color=cores.texto_principal)],
            ),
            tooltip="Escolher mês e ano",
            style=ft.ButtonStyle(
                color=cores.texto_principal,
                bgcolor=cores.seletor_mes_fundo,
                shape=ft.StadiumBorder(),
                side={ft.ControlState.FOCUSED: ft.BorderSide(2, cores.acao_primaria)},
                padding=ft.Padding(16, 6, 10, 6),
            ),
            data="escolher_mes_e_ano",
            on_click=abrir_seletor_de_mes,
        )

        # RNF14: nome acessível das setas no próprio botão focável (semantics_label
        # do ícone, mesmo padrão do texto_mes acima), sem dica visível nem
        # mudança de aparência; cor e tamanho repetidos no ícone de propósito.
        def seta_de_mes(icone, nome, data, passo):
            return ft.IconButton(
                icon=ft.Icon(icone, size=18, color=cores.texto_secundario, semantics_label=nome),
                icon_size=18, icon_color=cores.texto_secundario, data=data,
                on_click=lambda e: mudar_mes(passo),
            )

        seletor_mes = ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            controls=[
                seta_de_mes(ft.Icons.CHEVRON_LEFT, "Mês anterior", "mes_anterior", -1),
                abrir_periodo,
                seta_de_mes(ft.Icons.CHEVRON_RIGHT, "Próximo mês", "proximo_mes", 1),
            ],
        )

        # 6.13 (E2, D1): rótulos "Total do mês", "Pago" e "Pendente" com os valores logo
        # abaixo, num cartão verde em degradê. Os valores vêm de atualizar_dados, pelas
        # mesmas funções de antes (resumo_do_mes etc.); nada é calculado aqui.
        valor_total = ft.Text("R$ 0,00", size=28, weight=ft.FontWeight.BOLD, color=cores.texto_sobre_degrade,
                              data="valor_total_mes")
        valor_pago = ft.Text("R$ 0,00", size=17, weight=ft.FontWeight.BOLD, color=cores.texto_sobre_degrade,
                             data="valor_pago_mes")
        valor_pendente = ft.Text("R$ 0,00", size=17, weight=ft.FontWeight.BOLD, color=cores.texto_sobre_degrade,
                                 data="valor_pendente_mes")
        # Sino 6.12 (Etapa 8, V7): contas do mês com valor pendente, fora do total.
        aviso_valores_pendentes = ft.Text("", size=12, color=cores.texto_secundario_degrade, visible=False,
                                          data="aviso_valores_pendentes_mes")

        def bloco_do_resumo(icone, cor_icone, rotulo, valor):
            """Ícone, rótulo e valor; `compacto` (duas colunas): ícone pequeno ao lado do
            rótulo e o valor embaixo, com a largura toda da coluna."""
            def quadrado(tamanho, tamanho_icone):
                return ft.Container(width=tamanho, height=tamanho, border_radius=tamanho / 3,
                                    alignment=ft.Alignment.CENTER,
                                    bgcolor=ft.Colors.with_opacity(0.22, cores.sombra_icone_resumo),
                                    content=ft.Icon(icone, size=tamanho_icone, color=cor_icone))
            bloco = ft.Container()

            def dispor(compacto):
                rotulo_texto = ft.Text(rotulo, size=13, color=cores.texto_secundario_degrade)
                if compacto:
                    bloco.content = ft.Column(spacing=4, controls=[
                        ft.Row(spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                               controls=[quadrado(26, 16), rotulo_texto]),
                        valor,
                    ])
                else:
                    bloco.content = ft.Row(
                        spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[quadrado(38, 22), ft.Column(expand=True, spacing=0, controls=[rotulo_texto, valor])])
            dispor(False)
            return bloco, dispor

        bloco_pago, dispor_pago = bloco_do_resumo(ft.Icons.TASK_ALT, cores.pago_sobre_degrade, "Pago",
                                                  valor_pago)
        bloco_pendente, dispor_pendente = bloco_do_resumo(ft.Icons.SCHEDULE, cores.pendente_sobre_degrade,
                                                          "Pendente", valor_pendente)
        bloco_total = ft.Column(spacing=2, controls=[
            ft.Text("Total do mês", size=14, color=cores.texto_secundario_degrade),
            valor_total,
            aviso_valores_pendentes,
        ])
        conteudo_resumo = ft.Container()

        def divisor_do_resumo():
            return ft.Container(width=1, height=48, bgcolor=ft.Colors.with_opacity(0.28, cores.decoracao_sobre_degrade))

        def montar_resumo():
            """Disposição do cartão pela largura (disposicao_do_resumo); os textos são os mesmos."""
            disposicao = disposicao_do_resumo(page.width)
            for bloco in (bloco_total, bloco_pago, bloco_pendente):
                bloco.expand = None
            for dispor in (dispor_pago, dispor_pendente):
                dispor(disposicao == "duas_colunas")
            if disposicao == "linha":
                bloco_total.expand, bloco_pago.expand, bloco_pendente.expand = 5, 3, 3
                conteudo_resumo.content = ft.Row(
                    spacing=18, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[bloco_total, divisor_do_resumo(), bloco_pago, divisor_do_resumo(), bloco_pendente])
            elif disposicao == "duas_colunas":
                bloco_pago.expand = bloco_pendente.expand = 1
                conteudo_resumo.content = ft.Column(spacing=14, controls=[
                    bloco_total, ft.Row(spacing=12, controls=[bloco_pago, bloco_pendente])])
            else:
                conteudo_resumo.content = ft.Column(spacing=12, controls=[bloco_total, bloco_pago, bloco_pendente])
            conteudo_resumo.data = ("disposicao_resumo", disposicao)

        montar_resumo()
        # RF12/5.16 (Etapa 3): sem filtros -- o total é sempre a soma de todas
        # as contas do mês; pago/pendente continuam como informação complementar.
        card_total = cartao_degrade(conteudo_resumo, data="cartao_resumo_inicio")

        banner_semana = ft.Container(visible=False)

        bloco_atrasadas = ft.Container()

        def construir_bloco_atrasadas(atrasadas, sem_contas=False):
            # RF25/9: aviso compacto -- nunca a lista expandida de antes (Fase 3.9).
            # "Ver essas contas" abre a tela dedicada (mostrar_tela_atrasadas), que
            # busca TODAS as atrasadas do usuário via database.listar_contas_atrasadas,
            # sem depender do mês selecionado aqui.
            if sem_contas:
                # v7.0 5.43 (M2, U2/U4): usuário sem nenhuma conta, em nenhum
                # mês -- orientação informativa no lugar de "Suas contas estão
                # em dia!": ícone de adicionar na cor de ação, texto na cor
                # principal, sem aparência de sucesso e sem ação de clique.
                bloco_atrasadas.data = "sem_contas"
                bloco_atrasadas.bgcolor = "transparent"
                bloco_atrasadas.border_radius = 0
                bloco_atrasadas.padding = ft.Padding(0, 4, 0, 4)
                bloco_atrasadas.content = ft.Row(
                    controls=[
                        ft.Icon(ft.Icons.ADD_CIRCLE_OUTLINE, size=16, color=cores.acao_primaria),
                        ft.Container(width=6),
                        # expand: quebra a linha em janela estreita, sem cortar.
                        ft.Text(TEXTO_USUARIO_SEM_CONTAS, size=13, expand=True,
                                 weight=ft.FontWeight.BOLD, color=cores.texto_principal),
                    ],
                )
            elif atrasadas:
                bloco_atrasadas.data = "alerta_atrasadas"
                bloco_atrasadas.bgcolor = cores.alerta_atraso_fundo
                bloco_atrasadas.border_radius = 14
                bloco_atrasadas.padding = ft.Padding(14, 10, 10, 10)
                em_linha = alerta_em_linha(page.width)
                bloco_atrasadas.content = (ft.Row if em_linha else ft.Column)(
                    data="atraso_em_linha" if em_linha else "atraso_empilhado",
                    **(dict(alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER) if em_linha
                       else dict(spacing=8, horizontal_alignment=ft.CrossAxisAlignment.END)),
                    controls=[
                        ft.Row(
                            # Sino 6.12 (Etapa 11): em janela estreita o título quebra linha e "Ver essas
                            # contas" continua visível à direita (é o caminho para as atrasadas, inclusive
                            # as com valor pendente); em janela larga, igual à 6.11.
                            expand=True if em_linha else None,
                            controls=[
                                ft.Icon(ft.Icons.ERROR_OUTLINE, size=18, color=cores.alerta_atraso_texto),
                                ft.Container(width=8),
                                ft.Text("Você possui contas em atraso!", size=13, expand=True,
                                         weight=ft.FontWeight.BOLD, color=cores.alerta_atraso_texto),
                            ],
                        ),
                        # 6.13 (E2, D4): botão (foco pelo Tab, Enter/Espaço), em pílula; mesmo destino.
                        ft.TextButton(
                            content=ft.Text("Ver essas contas", size=12, weight=ft.FontWeight.BOLD,
                                            color=cores.alerta_atraso_texto),
                            data="ver_essas_contas",
                            style=ft.ButtonStyle(bgcolor=cores.alerta_botao_fundo, color=cores.alerta_atraso_texto,
                                                 shape=ft.StadiumBorder(), padding=ft.Padding(12, 6, 12, 6),
                                                 side=foco_visivel(cores.alerta_atraso_texto)),
                            on_click=lambda e: mostrar_tela_atrasadas(),
                        ),
                    ],
                )
            else:
                bloco_atrasadas.data = "contas_em_dia"
                bloco_atrasadas.bgcolor = "transparent"
                bloco_atrasadas.border_radius = 0
                bloco_atrasadas.padding = ft.Padding(0, 4, 0, 4)
                bloco_atrasadas.content = ft.Row(
                    controls=[
                        ft.Icon(ft.Icons.CHECK_CIRCLE_OUTLINE, size=16, color=cores.texto_sucesso),
                        ft.Container(width=6),
                        ft.Text("Suas contas estão em dia!", size=13,
                                 weight=ft.FontWeight.BOLD, color=cores.texto_sucesso),
                    ],
                )

        def ao_clicar_ver_status(e):
            ano_mes_atual = f"{mes_atual[0]:04d}-{mes_atual[1]:02d}"
            mostrar_tela_ver_status(ano_mes_atual)

        titulo_contas = ft.Text("Suas contas", size=18, weight=ft.FontWeight.BOLD, color=cores.texto_principal,
                                expand=True)

        # RF09/5.21 (Etapa 3): "Ver status" substitui "Ver todas", ao lado do título.
        # 6.13 (E2, D4): botão de texto (foco pelo Tab, Enter/Espaço); mesmo destino.
        cabecalho_contas = ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                titulo_contas,
                ft.TextButton(
                    content=ft.Text("Ver status", size=14, weight=ft.FontWeight.BOLD, color=cores.acao_primaria),
                    data="ver_status",
                    style=ft.ButtonStyle(color=cores.acao_primaria, padding=ft.Padding(8, 4, 8, 4),
                                         side=foco_visivel()),
                    on_click=ao_clicar_ver_status,
                ),
            ],
        )

        lista_contas = ft.Column(controls=[], spacing=8)

        def abrir_detalhe_conta(conta, abrir_em_edicao=False):
            """
            Detalhes da conta; `abrir_em_edicao=True` (lápis da Tela
            Principal, RF30) abre direto o formulário Editar. Voltar dos
            Detalhes, exclusão concluída e o "Entendi" depois de salvar
            retornam à Tela Principal no mês de referência (`mes_atual`). No
            formulário, Voltar/Cancelar retornam à Tela Principal (mesmo mês)
            quando aberto pelo lápis, e aos Detalhes quando aberto por eles.
            """
            page.controls.clear()
            page.overlay.clear()
            page.padding = 0

            def voltar_do_formulario():
                if abrir_em_edicao:
                    mostrar_tela_principal(tuple(mes_atual))
                else:
                    mostrar_visualizacao()

            lista_categorias = database.listar_categorias(usuario_atual["id"])
            categorias_atuais = {c["id"]: c["nome"] for c in lista_categorias}
            categoria_da_conta = next((c for c in lista_categorias if c["id"] == conta.get("categoria_id")), None)

            # Correção D1/D2 (auditoria pós-Fase 3): serie_id sozinho não basta --
            # uma série removida (RF29, ativa=0) continua com serie_id preenchido
            # em suas ocorrências (preserva histórico/RF26), mas elas devem se
            # comportar como conta individual daqui em diante (5.8). Computado uma
            # vez aqui porque nenhuma mutação de recorrência (RF27/28/29) deixa o
            # usuário na mesma tela sem recarregar via mostrar_tela_principal().
            serie_ativa = (
                conta.get("serie_id") is not None
                and database.serie_esta_ativa(conta["serie_id"])
            )

            # RF29 revisado (D7): frase contextual da seção "Recorrência" em
            # Editar (substitui "Recorrente: Sim") e mensagem de confirmação
            # de "Encerrar recorrência" -- calculado uma vez aqui pelo mesmo
            # motivo de serie_ativa acima. None para conta avulsa.
            info_serie = (
                database.obter_info_serie(conta["serie_id"])
                if conta.get("serie_id") is not None else None
            )
            # Sino 6.12 (Etapa 6): conta parcelada -- frase própria e sem as ações de recorrência.
            identificacao_parcelada = (database.obter_identificacao(conta["serie_id"], conta["id"])
                                       if serie_ativa else None)
            eh_parcelada = bool(identificacao_parcelada and identificacao_parcelada["tipo"] == "parcela")
            # Sino 6.12 (Etapa 8): recorrência de valor variável (frase própria; sem "Alterar frequência", R6).
            eh_variavel = bool(serie_ativa and database.serie_variavel(conta["serie_id"]))

            # Sino 6.10 (visual de Editar, duas colunas): todos os campos com o
            # mesmo raio, bordas e fonte; ícone de identificação à esquerda (só
            # decorativo -- o nome acessível é o rótulo) e lápis à direita.
            def estilo_edicao(icone=None):
                estilo = dict(**estilo_campo_texto(), border_radius=RAIO_EDICAO, border_width=1,
                              focused_border_width=2, text_size=15)
                if icone is not None:
                    estilo["prefix_icon"] = ft.Icon(icone, size=20, color=cores.texto_secundario)
                return estilo

            def icone_lapis(nome):
                return icone_com_nome(ft.Icons.EDIT_OUTLINED, nome, cores.texto_secundario, 20)

            # O lápis é só um atalho: o campo continua editável por si; o lápis
            # chama a MESMA ação do campo (foco, calendário, lista) e nunca salva.
            def botao_lapis(nome, ao_clicar):
                return ft.IconButton(icon=icone_lapis(nome), icon_size=20, icon_color=cores.texto_secundario,
                                     tooltip=nome, data="pp_lapis", on_click=ao_clicar)

            # Indireção: atualizar_estado_botao_salvar() (o que liga cinza/verde)
            # vive dentro de mostrar_formulario_edicao, porque depende de widgets
            # recriados a cada vez que essa função roda; os diálogos de
            # Recorrência (irmãos dela) só chamam este gatilho.
            gatilho_estado_salvar = {"chamar": lambda: None, "ha_alteracao": lambda: False}

            # RF27/RF28/RF29 (etapa "Recorrência como rascunho"):
            # Transformar em recorrente/Alterar
            # frequência/Encerrar recorrência deixam de escrever no banco ao
            # serem escolhidas; viram uma ÚNICA decisão estrutural pendente,
            # só aplicada de fato no Salvar. `acao` é o slot único (None =
            # nada pendente); escolher de novo qualquer uma das três ações
            # SUBSTITUI o rascunho inteiro -- nunca acumula operações (D5/D6/
            # D7 continuam vivendo inteiramente em database/db.py, só
            # chamadas mais tarde). O estado real (`serie_ativa`/`info_serie`,
            # já existentes) nunca é mutado por essas escolhas -- só por uma
            # aplicação de verdade no Salvar (que, de qualquer forma, sai
            # desta tela logo em seguida).
            rascunho_recorrencia = {"acao": None, "frequencia": None, "data_termino": None,
                                    "variavel": False}  # Sino 6.12 (Etapa 8): Fixo/Variável

            # Vencimento (Nome/Valor/Categoria não entram aqui) já é pendente
            # até Salvar desde o RF07 -- mas os diálogos de Transformar/
            # Alterar frequência/Encerrar (definidos abaixo, no escopo de
            # abrir_detalhe_conta) não têm acesso direto a
            # data_selecionada["valor"] (local de mostrar_formulario_edicao).
            # vencimento_pendente é o ponto de contato: mostrar_formulario_
            # edicao mantém isso sincronizado (reset ao abrir, atualizado a
            # cada escolha de data); os três diálogos de recorrência usam
            # SEMPRE este valor -- nunca conta["data_vencimento"] direto --
            # para validar término/calcular a referência, garantindo que a
            # âncora considerada seja a mesma que será realmente salva.
            vencimento_pendente = {"valor": date.fromisoformat(conta["data_vencimento"])}

            # Pagamentos parciais: situação lida do banco a cada
            # desenho dos Detalhes e de Editar (valor, pago, saldo, histórico).
            situacao_pagamento = {"atual": pagamentos.obter_situacao(conta["id"])}

            def recarregar_situacao():
                situacao = pagamentos.obter_situacao(conta["id"])
                if situacao is not None:
                    situacao_pagamento["atual"] = situacao
                    conta["status"] = situacao["status"]
                    conta["data_pagamento"] = situacao["data_pagamento"]
                return situacao

            # UX (RF29 revisado -- D7) + Recorrência como rascunho: bloco
            # "Recorrência" -- ver
            # rascunho_recorrencia (definido antes) para o porquê de ser um
            # slot único, e construir_conteudo_recorrencia() logo abaixo para
            # como a prévia é decidida.
            def limpar_rascunho_recorrencia():
                # "Desfazer esta alteração" (seção 4 do pedido): restaura a
                # configuração original sem executar nenhuma operação de
                # banco -- nada foi persistido, então não há o que reverter,
                # só o rascunho em memória a esquecer.
                rascunho_recorrencia["acao"] = None
                rascunho_recorrencia["frequencia"] = None
                rascunho_recorrencia["data_termino"] = None
                rascunho_recorrencia["variavel"] = False
                atualizar_bloco_recorrencia()
                gatilho_estado_salvar["chamar"]()

            def voltar_aos_detalhes_atualizados():
                """Sino 6.12 (ajustes pós-validação manual): depois de uma alteração aplicada a
                partir de Editar (parcelamento, tipo de valor), os Detalhes desta conta com os
                dados relidos do banco; se ela não existir mais, a Tela Principal."""
                atualizada = next((c for c in database.listar_contas(usuario_atual["id"])
                                   if c["id"] == conta["id"]), None)
                if atualizada is None:
                    mostrar_tela_principal(tuple(mes_atual))
                else:
                    abrir_detalhe_conta(atualizada)

            def acao_imediata_de_recorrencia(abrir_dialogo):
                """Sino 6.12 (ajustes): "Alterar parcelamento"/"Alterar tipo de valor" gravam ao
                confirmar o próprio diálogo (não no Salvar) e saem de Editar; com outra alteração
                ainda não salva no formulário, nada é aberto -- ela se perderia."""
                if gatilho_estado_salvar["ha_alteracao"]():
                    mostrar_aviso_pagamentos(TEXTO_SALVE_ANTES_DA_ACAO, titulo="Há alterações não salvas")
                    page.update()
                    return
                abrir_dialogo()

            def construir_conteudo_recorrencia():
                if eh_parcelada:
                    # Sino 6.12: parcelada não muda de tipo -- sem "Alterar frequência" nem "Encerrar".
                    # Ajustes pós-validação manual (A): "Alterar parcelamento" fica aqui, não nos Detalhes.
                    return ft.TextField(
                        label="Recorrência", data="pp_recorrencia_edicao", read_only=True, can_request_focus=False,
                        value=resumo_curto_recorrencia("parcelada", parcelas=identificacao_parcelada["total"]),
                        multiline=True, min_lines=1, max_lines=3, color=cores.texto_principal,
                        suffix_icon=ft.PopupMenuButton(
                            content=icone_lapis("Editar recorrência"), tooltip="Editar recorrência",
                            data="pp_menu_recorrencia", menu_position=ft.PopupMenuPosition.UNDER,
                            bgcolor=cores.fundo_dialogo,
                            items=[item_recorrencia("Alterar parcelamento", lambda e: acao_imediata_de_recorrencia(
                                mostrar_dialogo_alterar_parcelamento))],
                        ),
                        **estilo_edicao(ft.Icons.REPEAT),
                    )
                acao_pendente = rascunho_recorrencia["acao"]
                # Enquanto há uma decisão pendente, o bloco mostra a PRÉVIA
                # dessa decisão (nunca o estado real ainda salvo) -- inclusive
                # oferecendo as mesmas ações de uma recorrência já ativa
                # quando a decisão pendente é "transformar"/"alterar
                # frequência", para permitir editar a própria escolha pendente
                # (ex.: Transformar -> Mensal, depois mudar para Anual) sem
                # que o sistema aja como se já existisse uma série no banco.
                if acao_pendente == "encerrar":
                    ativa_exibida = False
                elif acao_pendente == "transformar":
                    ativa_exibida = True
                else:
                    ativa_exibida = serie_ativa

                if ativa_exibida:
                    if acao_pendente == "transformar":
                        frequencia_exibida = rascunho_recorrencia["frequencia"]
                        termino_exibido = rascunho_recorrencia["data_termino"]
                    else:
                        frequencia_exibida = info_serie["frequencia"]
                        termino_exibido = (rascunho_recorrencia["data_termino"]  # 6.13 (B): prévia do rascunho
                                           if acao_pendente == "alterar_termino" else info_serie["data_termino"])
                    variavel_exibida = (rascunho_recorrencia["variavel"] if acao_pendente == "transformar"
                                        else eh_variavel)
                    texto_recorrencia = resumo_curto_recorrencia(frequencia_exibida, variavel_exibida,
                                                                 termino_exibido)
                    # Sino 6.12 (Etapa 10, R6): sem "Alterar frequência" -- a frequência não muda.
                    # Uma transformação pendente só pode ser desfeita (e escolhida de novo).
                    # Ajustes pós-validação manual (D): "Alterar tipo de valor" (R3/R4) é uma ação
                    # separada de "Encerrar" e só aparece sem nenhuma decisão pendente (nunca as duas
                    # na mesma gravação).
                    # 6.13 (melhoria B, B5/B6): "Alterar término da recorrência" só numa série ativa
                    # (parcelada tem o próprio ramo acima) e sem nenhuma decisão pendente; com um
                    # término pendente, só "Desfazer" (nada de tipo de valor nem Encerrar junto).
                    acoes_recorrencia = [] if acao_pendente is not None else [
                        item_recorrencia("Alterar tipo de valor", lambda e: acao_imediata_de_recorrencia(
                            lambda: mostrar_dialogo_comportamento_valor(ao_concluir=voltar_aos_detalhes_atualizados))),
                        item_recorrencia("Alterar término da recorrência", lambda e: mostrar_dialogo_alterar_termino()),
                        item_recorrencia("Encerrar recorrência", lambda e: mostrar_dialogo_encerrar_recorrencia()),
                    ]
                else:
                    texto_recorrencia = resumo_curto_recorrencia("unica")
                    acoes_recorrencia = [
                        item_recorrencia("Transformar em recorrente",
                                         lambda e: mostrar_dialogo_transformar_recorrente()),
                    ]
                    if situacao_pagamento["atual"] and situacao_pagamento["atual"].get("valor_pendente"):
                        acoes_recorrencia = []  # Sino 6.12 (Etapa 8): a primeira ocorrência precisa ter valor
                    if acao_pendente is None and not serie_ativa:
                        # 6.13: "Parcelar esta conta" saiu dos Detalhes e fica aqui, logo abaixo de
                        # "Transformar em recorrente". Mesma regra da 6.12 nos Detalhes (toda conta que
                        # não é de série ativa); a elegibilidade (R1) é do banco e, se recusada, o
                        # diálogo explica o motivo. Grava ao confirmar, como "Alterar parcelamento".
                        acoes_recorrencia.append(item_recorrencia(
                            "Parcelar esta conta",
                            lambda e: acao_imediata_de_recorrencia(mostrar_dialogo_parcelar)))
                    if acao_pendente == "encerrar":
                        # Sino 6.12 (Etapa 10, X1/X2): encerrar e transformar são duas ações
                        # explícitas -- "Transformar" só depois que o encerramento estiver salvo.
                        acoes_recorrencia = []

                if acao_pendente is not None:
                    acoes_recorrencia.append(
                        item_recorrencia("Desfazer esta alteração", lambda e: limpar_rascunho_recorrencia())
                    )

                # Visual de Editar: Recorrência com a mesma aparência dos campos
                # (somente leitura, fora da ordem do Tab -- quem recebe o foco é o
                # lápis). O lápis abre um menu com as MESMAS ações de antes, que
                # seguem para os mesmos diálogos (escopos, confirmações e
                # proteções intactos). Com decisão pendente, a frase é a prévia e
                # o aviso lembra que só será aplicada ao salvar.
                return ft.TextField(
                    label="Recorrência", value=texto_recorrencia, data="pp_recorrencia_edicao",
                    read_only=True, can_request_focus=False, multiline=True, min_lines=1, max_lines=3,
                    color=cores.texto_principal,
                    helper="Alteração pendente: será aplicada ao salvar." if acao_pendente is not None else None,
                    suffix_icon=ft.PopupMenuButton(
                        content=icone_lapis("Editar recorrência"), tooltip="Editar recorrência",
                        data="pp_menu_recorrencia", items=acoes_recorrencia,
                        menu_position=ft.PopupMenuPosition.UNDER, bgcolor=cores.fundo_dialogo,
                    ),
                    **estilo_edicao(ft.Icons.REPEAT),
                )

            def mostrar_dialogo_comportamento_valor(ao_concluir=None):
                """Sino 6.12 (Etapa 9): R3 (Fixo -> Variável) e R4 (Variável -> Fixo, com o valor
                sugerido) a partir desta ocorrência, com prévia; recusas no próprio diálogo.
                Ajustes pós-validação manual (D/D1): só em Editar ("Alterar tipo de valor"), que
                volta aos Detalhes (`ao_concluir`); sem `ao_concluir`, à Tela Principal."""
                erro = ft.Text(value="", color=cores.texto_erro, size=12, data="erro_comportamento")
                bloqueado = {"recusa": False}

                def plural(n):
                    return f"{n} {'ocorrência' if n == 1 else 'ocorrências'}"

                def concluir():
                    page.pop_dialog()
                    if ao_concluir is not None:
                        ao_concluir()
                    else:
                        mostrar_tela_principal(tuple(mes_atual))

                try:
                    previa = (database.previa_tornar_fixa(conta["id"]) if eh_variavel
                              else database.previa_tornar_variavel(conta["id"]))
                except database.ValorVariavelRecusadoError as recusa:
                    mostrar_aviso_pagamentos(str(recusa), titulo="Não é possível mudar")
                    return
                if eh_variavel:
                    campo = ft.TextField(label="Valor fixo", data="valor_fixo_comportamento",
                                         value=f"{previa['sugestao']:.2f}".replace(".", ","),
                                         helper="Sugestão: o último valor informado.",
                                         keyboard_type=ft.KeyboardType.NUMBER, color=cores.texto_principal,
                                         prefix=ft.Text("R$ ", size=15, color=cores.texto_secundario),
                                         **estilo_campo_texto())
                    explicacao = (f"Esta ocorrência e as próximas com valor pendente "
                                  f"({plural(len(previa['preencher']))}) receberão este valor. Valores já "
                                  "informados e ocorrências com pagamentos não mudam. A frequência continua a mesma.")
                    erro.value = previa["recusa"] or ""
                    # Validação final (R4-A): a recusa já é conhecida ao abrir (mesma prévia do banco,
                    # nenhuma regra nova) -- o botão fica cinza e desabilitado; o banco continua recusando.
                    bloqueado["recusa"] = bool(previa["recusa"])
                    controles = [ft.Text(explicacao, color=cores.texto_principal), campo, erro]

                    def confirmar(e):
                        if bloqueado["recusa"]:
                            return  # bloqueio funcional, não só visual
                        valor = parse_valor(campo.value)
                        if valor is None:
                            erro.value = database.MENSAGEM_VALOR_INVALIDO
                            page.update()
                            return
                        try:
                            database.tornar_fixa(conta["id"], valor)
                        except database.ValorVariavelRecusadoError as recusa:
                            erro.value = str(recusa)
                            page.update()
                            return
                        concluir()
                    titulo, rotulo = "Mudar para valor fixo", "Mudar para fixo"
                else:
                    explicacao = (f"Esta ocorrência mantém o valor. As próximas sem pagamentos e sem edição "
                                  f"individual ({plural(len(previa['pendentes']))}) ficarão com “Valor "
                                  "pendente”")
                    explicacao += (f"; {plural(len(previa['mantidas']))} com pagamentos ou editadas mantêm o valor."
                                   if previa["mantidas"] else ".")
                    controles = [ft.Text(explicacao, color=cores.texto_principal),
                                 ft.Text("A frequência continua a mesma.", size=12, color=cores.texto_secundario),
                                 erro]

                    def confirmar(e):
                        try:
                            database.tornar_variavel(conta["id"])
                        except database.ValorVariavelRecusadoError as recusa:
                            erro.value = str(recusa)
                            page.update()
                            return
                        concluir()
                    titulo, rotulo = "Mudar para valor variável", "Mudar para variável"
                page.show_dialog(ft.AlertDialog(
                    modal=True, bgcolor=cores.fundo_dialogo, data="dialogo_comportamento_valor",
                    title=ft.Text(titulo, color=cores.texto_principal),
                    content=ft.Column(tight=True, spacing=12, width=480, controls=controles),
                    actions=[
                        ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                                      style=ft.ButtonStyle(color=cores.acao_primaria)),
                        ft.Button(content=rotulo, on_click=confirmar, data="confirmar_comportamento_valor",
                                  disabled=bloqueado["recusa"],
                                  bgcolor=(cores.botao_desabilitado_fundo if bloqueado["recusa"]
                                           else cores.acao_primaria),
                                  color=(cores.botao_desabilitado_texto if bloqueado["recusa"]
                                         else cores.texto_sobre_acao)),
                    ],
                ))

            def mostrar_dialogo_parcelar():
                """Sino 6.12 (Etapa 6): Única -> Parcelada. R1: com qualquer registro de
                pagamento, só o motivo; senão, quantidade, prévia e confirmação (uma transação)."""
                def fechar(e=None):
                    page.pop_dialog()
                    page.update()

                try:
                    valor, vencimento = database.conferir_unica_para_parcelar(conta["id"])
                except database.ParcelamentoRecusadoError as recusa:
                    page.show_dialog(ft.AlertDialog(
                        modal=True, bgcolor=cores.fundo_dialogo, data="dialogo_parcelar_recusado",
                        title=ft.Text("Não é possível parcelar", color=cores.texto_principal),
                        content=ft.Text(str(recusa), color=cores.texto_principal),
                        actions=[ft.Button(content="Entendi", bgcolor=cores.acao_primaria,
                                           color=cores.texto_sobre_acao, on_click=fechar)],
                    ))
                    page.update()
                    return

                escolha = {"quantidade": OPCOES_DE_PARCELAS[0]}
                lista_previa = ft.Column(spacing=6, height=300, scroll=ft.ScrollMode.AUTO)
                erro_parcelar = ft.Text(value="", color=cores.texto_erro, size=12)

                def atualizar_previa():
                    try:
                        previa = database.previa_parcelamento(valor, int(escolha["quantidade"]), vencimento)
                        lista_previa.controls = [ft.Text(linha, size=14, color=cores.texto_principal)
                                                 for linha in linhas_da_previa_de_parcelas(previa)]
                        # 6.13: em janelas estreitas cada linha da prévia quebra em duas.
                        estreita = isinstance(page.width, (int, float)) and 0 < page.width < 420
                        lista_previa.height = min(300, (46 if estreita else 26) * len(previa))
                        erro_parcelar.value = ""
                    except database.ParcelamentoRecusadoError as recusa:
                        lista_previa.controls = []
                        erro_parcelar.value = str(recusa)

                def ao_mudar_quantidade(e):
                    # 6.13 (melhoria A): digitada ou pelas setas; fora de 2 a 36, sem prévia e com o aviso.
                    if quantidade_de_parcelas(campo_quantidade.value) is None:
                        lista_previa.controls = []
                        erro_parcelar.value = database.MENSAGEM_QUANTIDADE_DE_PARCELAS
                    else:
                        atualizar_previa()
                    if e is not None:
                        page.update()

                campo_quantidade = controle_quantidade_de_parcelas(
                    escolha, "quantidade", ao_mudar_quantidade, "quantidade_parcelas_parcelar",
                    **estilo_campo_texto())

                def confirmar(e):
                    if quantidade_de_parcelas(campo_quantidade.value) is None:
                        erro_parcelar.value = database.MENSAGEM_QUANTIDADE_DE_PARCELAS
                        page.update()
                        return  # nada é gravado com a quantidade digitada fora de 2 a 36
                    try:
                        database.transformar_unica_em_parcelada(conta["id"], int(escolha["quantidade"]))
                    except database.ParcelamentoRecusadoError as recusa:
                        erro_parcelar.value = str(recusa)
                        page.update()
                        return
                    page.pop_dialog()
                    # 6.13: aberto de Editar (campo Recorrência), volta aos Detalhes já como parcela 1.
                    voltar_aos_detalhes_atualizados()

                atualizar_previa()
                page.show_dialog(ft.AlertDialog(
                    modal=True, bgcolor=cores.fundo_dialogo, data="dialogo_parcelar",
                    title=ft.Text("Parcelar esta conta", color=cores.texto_principal),
                    content=ft.Column(tight=True, spacing=12, width=548, controls=[
                        ft.Text(f"O valor de {formatar_moeda(valor)} será dividido em parcelas mensais; "
                                "esta conta passa a ser a primeira.", color=cores.texto_principal),
                        campo_quantidade, lista_previa, erro_parcelar,
                    ]),
                    actions=[
                        ft.TextButton(content="Cancelar", on_click=fechar,
                                      style=ft.ButtonStyle(color=cores.acao_primaria)),
                        ft.Button(content="Parcelar", bgcolor=cores.acao_primaria, color=cores.texto_sobre_acao,
                                  on_click=confirmar),
                    ],
                ))
                page.update()

            def mostrar_dialogo_alterar_parcelamento():
                """Sino 6.12 (Etapa 7): novo valor total e/ou quantidade. Só as parcelas livres
                são recalculadas; com pagamentos e editadas ficam como estão (prévia antes)."""
                situacao_atual = database.situacao_das_parcelas(conta["id"])
                rotulos = {"recalculada": "", "nova": " · nova", "com_pagamentos": " · com pagamentos (mantida)",
                           "editada": " · editada (mantida)"}
                escolha = {"quantidade": str(len(situacao_atual["parcelas"]))}
                campo_total = ft.TextField(
                    label="Valor total", value=formatar_moeda(situacao_atual["total_centavos"] / 100)[3:],
                    prefix=ft.Text("R$ ", color=cores.texto_secundario), keyboard_type=ft.KeyboardType.NUMBER,
                    color=cores.texto_principal, data="total_alterar_parcelamento", **estilo_campo_texto(),
                )
                # 6.13 (melhoria A): o mesmo controle digitável com setas da Nova conta.
                campo_quantidade = controle_quantidade_de_parcelas(
                    escolha, "quantidade", lambda e: atualizar_previa(e), "quantidade_alterar_parcelamento",
                    **estilo_campo_texto())
                lista_previa = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO)
                erro_alterar = ft.Text(value="", color=cores.texto_erro, size=12)
                # Ajustes pós-validação manual (B): "Aplicar" cinza e desabilitado enquanto a prévia
                # for recusada (a mesma recusa do banco, nunca uma segunda regra).
                botao_aplicar = ft.Button(content="Aplicar", data="aplicar_alterar_parcelamento")

                def atualizar_botao_aplicar():
                    valido = not erro_alterar.value
                    botao_aplicar.disabled = not valido
                    botao_aplicar.bgcolor = cores.acao_primaria if valido else cores.botao_desabilitado_fundo
                    botao_aplicar.color = cores.texto_sobre_acao if valido else cores.botao_desabilitado_texto

                def atualizar_previa(e=None):
                    total = parse_valor(campo_total.value)
                    lista_previa.controls = []
                    if total is None:
                        erro_alterar.value = database.MENSAGEM_VALOR_TOTAL_INVALIDO
                    elif quantidade_de_parcelas(campo_quantidade.value) is None:
                        erro_alterar.value = database.MENSAGEM_QUANTIDADE_DE_PARCELAS  # 6.13 (A)
                    else:
                        try:
                            resultado = database.previa_alteracao_parcelamento(
                                conta["id"], novo_total=total, nova_quantidade=int(escolha["quantidade"]))
                        except database.ParcelamentoRecusadoError as recusa:
                            erro_alterar.value = str(recusa)
                        else:
                            erro_alterar.value = ""
                            n = len(resultado["parcelas"])
                            for posicao, parcela in enumerate(resultado["parcelas"], start=1):
                                ano, mes, dia = parcela["vencimento"].split("-")
                                lista_previa.controls.append(ft.Text(
                                    f"Parcela {posicao} de {n} · {dia}/{mes}/{ano} · "
                                    f"{formatar_moeda(parcela['depois_centavos'] / 100)}{rotulos[parcela['situacao']]}",
                                    size=14, color=cores.texto_principal))
                            if resultado["removidas"]:
                                lista_previa.controls.append(ft.Text(
                                    f"{len(resultado['removidas'])} parcela(s) sem pagamentos do fim serão excluídas.",
                                    size=13, color=cores.texto_secundario))
                    lista_previa.height = min(300, 26 * max(1, len(lista_previa.controls)))
                    atualizar_botao_aplicar()
                    if e is not None:
                        page.update()

                campo_total.on_change = atualizar_previa

                def fechar(e=None):
                    page.pop_dialog()
                    page.update()

                def aplicar(e):
                    if botao_aplicar.disabled:
                        return  # bloqueio funcional, não só visual
                    total = parse_valor(campo_total.value)
                    if total is None or quantidade_de_parcelas(campo_quantidade.value) is None:
                        erro_alterar.value = (database.MENSAGEM_VALOR_TOTAL_INVALIDO if total is None
                                              else database.MENSAGEM_QUANTIDADE_DE_PARCELAS)
                        atualizar_botao_aplicar()
                        page.update()
                        return
                    try:
                        database.alterar_parcelamento(conta["id"], novo_total=total,
                                                      nova_quantidade=int(escolha["quantidade"]))
                    except database.ParcelamentoRecusadoError as recusa:
                        erro_alterar.value = str(recusa)
                        atualizar_botao_aplicar()
                        page.update()
                        return
                    page.pop_dialog()
                    voltar_aos_detalhes_atualizados()  # ajuste A: aberto de Editar, volta aos Detalhes

                botao_aplicar.on_click = aplicar

                atualizar_previa()
                page.show_dialog(ft.AlertDialog(
                    modal=True, bgcolor=cores.fundo_dialogo, data="dialogo_alterar_parcelamento",
                    title=ft.Text("Alterar parcelamento", color=cores.texto_principal),
                    content=ft.Column(tight=True, spacing=12, width=548, controls=[
                        ft.Text("Só as parcelas sem pagamentos e sem edição individual são recalculadas; "
                                "as demais ficam como estão.", color=cores.texto_principal),
                        campo_total, campo_quantidade, lista_previa, erro_alterar,
                    ]),
                    actions=[
                        ft.TextButton(content="Cancelar", on_click=fechar,
                                      style=ft.ButtonStyle(color=cores.acao_primaria)),
                        botao_aplicar,
                    ],
                ))
                page.update()

            def item_recorrencia(rotulo, ao_clicar):
                return ft.PopupMenuItem(content=rotulo, on_click=ao_clicar,
                                        label_text_style=ft.TextStyle(color=cores.texto_principal, size=14))

            bloco_recorrencia = ft.Container(content=construir_conteudo_recorrencia())

            def atualizar_bloco_recorrencia():
                # Recorrência agora só altera rascunho_recorrencia em memória
                # -- aqui só recompomos o bloco a partir dele (serie_ativa/
                # info_serie reais não são mais tocados aqui; só voltam a ser
                # lidos do banco quando o Salvar de verdade aplicar a
                # operação, e nesse ponto a tela já está de saída).
                bloco_recorrencia.content = construir_conteudo_recorrencia()
                page.update()

            # Rolagem: Detalhes e Editar dividiam uma só
            # coluna rolável, e trocar só o conteúdo mantinha a posição da
            # rolagem -- Detalhes rolado até "Editar" abria o formulário rolado.
            # Cada troca entre as duas telas usa agora uma coluna nova (começa
            # no topo); redesenhar os próprios Detalhes mantém a coluna vigente.
            corpo = {"area": None, "tela": None}

            # `rodape` (Editar): fica abaixo da coluna rolável, sempre visível, e
            # nunca cobre o conteúdo -- a coluna só ocupa o espaço que sobra.
            def exibir_no_corpo(conteudo, tela, rodape=None):
                if corpo["tela"] != tela:
                    corpo["area"] = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, controls=[])
                    corpo["tela"] = tela
                    page.controls.clear()
                    if rodape is None:
                        page.controls.append(corpo["area"])
                    else:
                        page.controls.append(ft.Column(
                            data="pp_editar_com_rodape", expand=True, spacing=0,
                            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                            controls=[corpo["area"], rodape],
                        ))
                corpo["area"].controls = [conteudo]

            def construir_seletor_frequencia(estado, opcoes=(("mensal", "Mensal"), ("anual", "Anual")), data=None,
                                             ao_mudar=None):
                # RF27/RF28: chips Mensal/Anual reutilizáveis nos diálogos de
                # transformar em recorrente e alterar frequência -- mesmo estilo
                # visual dos chips de tipo da tela Nova conta. Sino 6.12 (Etapa 8):
                # as mesmas peças para Valor fixo/Valor variável (`opcoes`).
                linha = ft.Row(spacing=8, controls=[], data=data)

                def montar():
                    linha.controls.clear()
                    for valor, rotulo in opcoes:
                        ativo = estado["valor"] == valor
                        linha.controls.append(
                            ft.Container(
                                content=ft.Text(rotulo, size=13, weight=ft.FontWeight.BOLD,
                                                 color=cores.chip_ativo_texto if ativo else cores.chip_inativo_texto),
                                bgcolor=cores.chip_ativo_fundo if ativo else cores.chip_inativo_fundo,
                                border=None if ativo else ft.Border.all(1, cores.borda_suave),
                                border_radius=10,
                                padding=ft.Padding(0, 12, 0, 12),
                                alignment=ft.Alignment.CENTER,
                                expand=True,
                                on_click=lambda e, v=valor: selecionar(v),
                            )
                        )

                def selecionar(valor):
                    estado["valor"] = valor
                    montar()
                    if ao_mudar is not None:
                        ao_mudar(valor)
                    page.update()

                montar()
                return linha

            def mostrar_visualizacao():
                # Etapa 4 (ERS 8.4, protótipo 13): identificação pela categoria
                # (emoji e cor), status ao lado da ação de pagamento perto do
                # topo, grade Valor/Vencimento/Categoria/Parcela, Recorrência,
                # Descrição (campos fixos, P12) e Editar/Excluir no rodapé.
                page.overlay.clear()
                hoje = date.today()
                if recarregar_situacao() is None:
                    mostrar_tela_principal(tuple(mes_atual))
                    return
                situacao = situacao_pagamento["atual"]
                data_venc = date.fromisoformat(conta["data_vencimento"])
                status = status_para_detalhes(conta, hoje)
                categoria = identificacao_categoria(categoria_da_conta)

                def marcar_como_paga_detalhes(e):
                    # RF06/RF24: só esta ocorrência; status nunca tem escopo de série.
                    if situacao["ativos"]:
                        # Pagamentos parciais: com pagamentos parciais, registra só o saldo.
                        confirmar_pagamento_do_saldo(conta["id"], situacao["pago_centavos"],
                                                     situacao["valor_centavos"], mostrar_visualizacao)
                        return
                    database.marcar_conta_como_paga(conta["id"])
                    conta["status"] = "pago"
                    conta["data_pagamento"] = hoje.isoformat()
                    mostrar_visualizacao()

                def desmarcar_como_paga_detalhes(e):
                    # 8.4/CT56: volta a ficar em aberto só esta ocorrência, sem
                    # data de pagamento; pendente ou atrasada pelo vencimento real.
                    if situacao["ativos"]:
                        # Pagamentos parciais: quitada com pagamentos registrados -> escolher
                        # o que desfazer (estorno rastreável, nada é apagado).
                        mostrar_dialogo_desfazer_pagamentos(conta["id"], mostrar_visualizacao)
                        return
                    try:
                        database.marcar_conta_como_pendente(conta["id"])
                    except database.PagamentosRegistradosError as recusa:
                        mostrar_aviso_pagamentos(str(recusa))
                        return
                    conta["status"] = status_ao_desmarcar(conta, hoje)
                    conta["data_pagamento"] = None
                    mostrar_visualizacao()

                def pago_parcialmente_detalhes(e):
                    mostrar_dialogo_pagamento_parcial(conta["id"], conta["nome"], situacao, mostrar_visualizacao)

                # --- Identificação (emoji e cor da categoria) ---------------
                if categoria["sem_categoria"]:
                    fundo_circulo = ft.Colors.with_opacity(0.18, cores.sem_categoria)
                    cor_subtitulo = cores.texto_sem_categoria
                elif categoria["cor"]:
                    fundo_circulo = ft.Colors.with_opacity(0.18, categoria["cor"])
                    cor_subtitulo = cores.texto_secundario
                else:
                    fundo_circulo = cores.categoria_sem_cor
                    cor_subtitulo = cores.texto_secundario
                circulo = ft.Container(
                    width=64, height=64, border_radius=32, bgcolor=fundo_circulo,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Text(categoria["emoji"], size=30) if categoria["emoji"] else None,
                )
                identificacao = ft.Row(
                    spacing=16,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        circulo,
                        ft.Column(
                            expand=True, spacing=2,
                            controls=[
                                ft.Text(conta["nome"], size=22, weight=ft.FontWeight.BOLD,
                                        color=cores.texto_principal),
                                ft.Text(categoria["nome"], size=14, color=cor_subtitulo),
                            ],
                        ),
                    ],
                )

                # --- Status ao lado da ação de pagamento (quebra em janela estreita)
                cor_status, cor_texto_status = {
                    "pago": (cores.status_pago, cores.texto_pilula_pago),
                    "atrasado": (cores.status_atrasado, cores.status_atrasado),
                    "pendente": (cores.status_pendente, cores.texto_pilula_pendente),
                }[status["status"]]
                chip_status = ft.Container(
                    bgcolor=ft.Colors.with_opacity(0.12, cor_status),
                    border_radius=10,
                    padding=ft.Padding(14, 10, 14, 10),
                    content=ft.Text(status["rotulo"], size=14, weight=ft.FontWeight.BOLD, color=cor_texto_status),
                )
                if status["status"] == "pago":
                    botao_pagamento = ft.OutlinedButton(
                        content=status["acao"], icon=ft.Icons.UNDO, on_click=desmarcar_como_paga_detalhes,
                        style=ft.ButtonStyle(color=cores.acao_primaria),
                    )
                else:
                    botao_pagamento = ft.Button(
                        content=status["acao"], icon=ft.Icons.CHECK,
                        bgcolor=cores.acao_pagamento, color=cores.texto_sobre_pagamento,
                        on_click=marcar_como_paga_detalhes,
                    )
                # Pagamentos parciais: status principal, "Marcar como paga" e "Registrar
                # pagamento parcial" (o pago e o saldo aparecem nos cartões e no
                # histórico, sem selo no cabeçalho).
                controles_status = [chip_status, botao_pagamento]
                if status["status"] != "pago":
                    controles_status.append(ft.OutlinedButton(
                        content="Registrar pagamento parcial", icon=ft.Icons.PAYMENTS_OUTLINED,
                        on_click=pago_parcialmente_detalhes,
                        style=ft.ButtonStyle(color=cores.acao_primaria),
                    ))
                if situacao.get("valor_pendente"):
                    # Sino 6.12 (Etapa 8, V8): pagamentos desativados, com o motivo (o banco também recusa).
                    for botao in controles_status[1:]:
                        botao.disabled = True
                        # Aparência de desativado (as cores próprias dos botões a esconderiam).
                        botao.bgcolor = cores.botao_desabilitado_fundo
                        botao.color = cores.botao_desabilitado_texto
                        botao.style = ft.ButtonStyle(color=cores.botao_desabilitado_texto)
                    controles_status.append(ft.Text(database.MENSAGEM_PAGAMENTO_COM_VALOR_PENDENTE, size=13,
                                                    color=cores.texto_secundario, data="motivo_pagamento_bloqueado"))
                    # Sino 6.12 (Etapa 9): informar o valor em Editar.
                    controles_status.append(ft.TextButton(
                        content="Informar valor", icon=ft.Icons.EDIT_OUTLINED, data="informar_valor",
                        style=ft.ButtonStyle(color=cores.acao_primaria),
                        on_click=lambda e: mostrar_formulario_edicao(focar_valor=True)))
                linha_status = ft.Row(
                    wrap=True, spacing=10, run_spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=controles_status,
                )

                # --- Grade de informações ----------------------------------
                # Ícones informativos: um único verde (detalhes_icone) com o mesmo
                # fundo suave; status e cor da categoria ficam no cabeçalho.
                # Rótulo à esquerda do conteúdo em janela larga; acima dele em
                # janela estreita (redesenha ao redimensionar, ver abaixo).
                rotulo_ao_lado = rotulo_ao_lado_em_detalhes(page.width)

                def celula(icone, rotulo, valor, complemento=None, cor_valor=cores.texto_principal,
                           largura_total=False, texto_longo=False):
                    conteudo = [
                        # Texto longo (Descrição): mesmo tamanho dos demais valores,
                        # sem negrito, com as quebras de linha do usuário.
                        ft.Text(valor, size=17, color=cor_valor) if texto_longo else
                        ft.Text(valor, size=17, weight=ft.FontWeight.BOLD, color=cor_valor),
                    ]
                    if complemento:
                        conteudo.append(ft.Text(complemento, size=12, color=cores.texto_secundario))
                    texto_rotulo = ft.Text(rotulo, size=14, color=cores.texto_secundario)
                    if rotulo_ao_lado:
                        textos = ft.Row(
                            expand=True, spacing=12,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Container(width=LARGURA_ROTULO_DETALHES, content=texto_rotulo),
                                ft.Column(expand=True, spacing=2, controls=conteudo),
                            ],
                        )
                    else:
                        textos = ft.Column(expand=True, spacing=2, controls=[texto_rotulo, *conteudo])
                    return ft.Container(
                        # Duas colunas só com folga para o valor ao lado do rótulo.
                        col={"xs": 12} if largura_total else {"xs": 12, "lg": 6},
                        bgcolor=cores.fundo_card,
                        border=ft.Border.all(1, cores.borda_suave),
                        border_radius=12,
                        padding=14,
                        content=ft.Row(
                            spacing=14,
                            # Ícone e rótulo centralizados na altura da célula, que
                            # cresce com o texto (Recorrência e Descrição quebram linha).
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Container(
                                    width=44, height=44, border_radius=22,
                                    bgcolor=ft.Colors.with_opacity(0.12, cores.detalhes_icone),
                                    alignment=ft.Alignment.CENTER,
                                    content=ft.Icon(icone, size=22, color=cores.detalhes_icone),
                                ),
                                textos,
                            ],
                        ),
                    )

                # Pagamentos parciais: estrutura fixa, em qualquer situação de pagamento --
                # Valor/Vencimento, Total pago/Saldo devedor, Categoria/Parcela,
                # Recorrência, Descrição e Pagamentos registrados, sempre nessa ordem.
                # Sino 6.12 (Etapa 8, V8): valor pendente no lugar do valor (nunca "R$ 0,00") e sem saldo.
                pendente = situacao.get("valor_pendente")
                celulas = [
                    celula(ft.Icons.PAYMENTS_OUTLINED, "Valor da conta",
                           TEXTO_VALOR_PENDENTE if pendente else formatar_moeda(conta["valor"]),
                           complemento=TEXTO_INFORMAR_VALOR if pendente else None),
                    celula(ft.Icons.CALENDAR_MONTH, "Vencimento", data_venc.strftime("%d/%m/%Y"),
                           complemento="Vence hoje" if status["vence_hoje"] else None),
                    celula(ft.Icons.PRICE_CHECK, "Total pago",
                           formatar_moeda(pagamentos.reais(situacao["pago_centavos"]))),
                    celula(ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED, "Saldo devedor",
                           "—" if pendente else formatar_moeda(pagamentos.reais(situacao["saldo_centavos"]))),
                ]
                # Etapa 10 (8.4): sempre os seis campos, nesta ordem; sem
                # informação, o campo continua com o texto de ausência.
                parcela_texto = None
                identificacao_serie = None
                if serie_ativa:
                    # Sino 6.12 (D1): "Parcela X de Y" só em parcelamento; recorrência = "Ocorrência X de Y".
                    identificacao_serie = database.obter_identificacao(conta["serie_id"], conta["id"])
                    if identificacao_serie:
                        parcela_texto = texto_identificacao(identificacao_serie)
                celulas += [
                    celula(ft.Icons.FOLDER_OUTLINED, "Categoria", categoria["nome"],
                           cor_valor=cores.texto_sem_categoria if categoria["sem_categoria"] else cores.texto_principal),
                    celula(ft.Icons.LAYERS_OUTLINED, rotulo_identificacao(identificacao_serie),
                           parcela_texto or TEXTO_SEM_PARCELAS,
                           cor_valor=cores.texto_principal if parcela_texto else cores.texto_secundario),
                    celula(ft.Icons.REPEAT, "Recorrência",
                           frase_parcelamento(identificacao_parcelada["total"], info_serie["data_termino"])
                           if eh_parcelada else texto_recorrencia_detalhes(serie_ativa, info_serie, eh_variavel),
                           largura_total=True),
                    # 5.22: completa, com as quebras de linha; linha inteira.
                    celula(ft.Icons.NOTES, "Descrição", conta.get("descricao") or TEXTO_SEM_DESCRICAO,
                           cor_valor=cores.texto_principal if conta.get("descricao") else cores.texto_secundario,
                           largura_total=True, texto_longo=True),
                ]
                grade = ft.ResponsiveRow(spacing=12, run_spacing=12, controls=celulas)
                historico = secao_pagamentos_registrados(situacao, rotulo_ao_lado, mostrar_visualizacao)

                # --- Rodapé: Editar e Excluir, menores, iguais e centralizados
                botoes_rodape = ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=16,
                    controls=[
                        ft.Button(content="Editar", icon=ft.Icons.EDIT_OUTLINED, width=140,
                                  bgcolor=cores.acao_primaria, color=cores.texto_sobre_acao,
                                  on_click=lambda e: mostrar_formulario_edicao()),
                        ft.Button(content="Excluir", icon=ft.Icons.DELETE_OUTLINE, width=140,
                                  bgcolor=cores.acao_destrutiva, color=cores.texto_sobre_acao,
                                  on_click=lambda e: confirmar_exclusao_conta()),
                    ],
                )

                cabecalho = ft.Row(controls=[
                    ft.TextButton(content="Voltar", icon=ft.Icons.ARROW_BACK,
                                  on_click=lambda e: mostrar_tela_principal(tuple(mes_atual)),
                                  style=ft.ButtonStyle(color=cores.acao_primaria)),
                ])

                tela = ft.Container(
                    padding=ft.Padding(20, 32, 20, 24),
                    content=ft.Column(
                        data="tela_detalhes",  # identificação da tela (testes)
                        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                        spacing=16,
                        controls=[
                            cabecalho,
                            identificacao,
                            linha_status,
                            grade,
                            historico,
                            ft.Divider(color=cores.divisor),
                            botoes_rodape,
                            # 6.13: "Parcelar esta conta" (Única -> Parcelada) saiu daqui -- fica no campo
                            # Recorrência de Editar, abaixo de "Transformar em recorrente".
                            # Sino 6.12 (ajustes pós-validação manual, D1): a conversão Fixo <-> Variável
                            # (R3/R4) saiu daqui -- só em Editar, "Alterar tipo de valor" no campo Recorrência.
                            # Sino 6.12 (ajustes pós-validação manual, A): "Alterar parcelamento" saiu
                            # daqui -- fica no campo Recorrência de Editar (só para parceladas).
                        ],
                    ),
                )
                exibir_no_corpo(tela, "detalhes")

                def ao_redimensionar(e):
                    # Redesenha só se o rótulo mudar de posição e só enquanto
                    # estes Detalhes estiverem na tela (não em Editar nem em outra tela).
                    if (corpo["area"] in page.controls and tela in corpo["area"].controls
                            and rotulo_ao_lado_em_detalhes(page.width) != rotulo_ao_lado):
                        mostrar_visualizacao()

                page.on_resize = ao_redimensionar
                page.update()

            def confirmar_exclusao_conta():
                if conta.get("serie_id") is not None and serie_ativa:
                    mostrar_dialogo_exclusao_serie()
                else:
                    mostrar_dialogo_exclusao_simples()

            def mostrar_erro_exclusao():
                dialogo_erro = ft.AlertDialog(
                    modal=True,
                    title=ft.Text("Não foi possível excluir", color=cores.texto_principal),
                    content=ft.Text(f"Não foi possível excluir '{conta['nome']}'.", color=cores.texto_principal),
                    actions=[
                        ft.Button(content="Entendi", bgcolor=cores.acao_primaria, color=cores.texto_sobre_acao,
                                  on_click=lambda e: page.pop_dialog()),
                    ],
                    bgcolor=cores.fundo_dialogo,
                )
                page.show_dialog(dialogo_erro)

            def mostrar_dialogo_exclusao_simples():
                def excluir(e):
                    page.pop_dialog()
                    try:
                        sucesso = database.excluir_conta(conta["id"])
                    except database.PagamentosRegistradosError as recusa:
                        mostrar_aviso_pagamentos(str(recusa))
                        return
                    except database.ParcelamentoRecusadoError as recusa:  # Sino 6.12: C4/E4/P1
                        mostrar_aviso_pagamentos(str(recusa), titulo="Não é possível excluir")
                        return
                    if sucesso:
                        mostrar_tela_principal(tuple(mes_atual))
                    else:
                        mostrar_erro_exclusao()

                dialogo = ft.AlertDialog(
                    modal=True,
                    title=ft.Text("Excluir conta", color=cores.texto_principal),
                    content=ft.Text(f"Deseja realmente excluir a conta '{conta['nome']}'?",
                                    color=cores.texto_principal),
                    actions=[
                        ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                                      style=ft.ButtonStyle(color=cores.acao_primaria)),
                        ft.Button(content="Excluir", bgcolor=cores.acao_destrutiva, color=cores.texto_sobre_acao, on_click=excluir),
                    ],
                    bgcolor=cores.fundo_dialogo,
                )
                page.show_dialog(dialogo)

            def mostrar_dialogo_exclusao_serie():
                def excluir_somente_este_mes(e):
                    page.pop_dialog()
                    try:
                        sucesso = database.excluir_conta(conta["id"])
                    except database.PagamentosRegistradosError as recusa:
                        mostrar_aviso_pagamentos(str(recusa))
                        return
                    except database.ParcelamentoRecusadoError as recusa:  # Sino 6.12: C4/E4/P1
                        mostrar_aviso_pagamentos(str(recusa), titulo="Não é possível excluir")
                        return
                    if sucesso:
                        mostrar_tela_principal(tuple(mes_atual))
                    else:
                        mostrar_erro_exclusao()

                def excluir_este_mes_em_diante(e):
                    page.pop_dialog()
                    try:
                        sucesso = database.excluir_conta_serie(conta["id"])
                    except database.PagamentosRegistradosError as recusa:
                        mostrar_aviso_pagamentos(str(recusa))
                        return
                    except database.ParcelamentoRecusadoError as recusa:  # Sino 6.12: C4/E4/P1
                        mostrar_aviso_pagamentos(str(recusa), titulo="Não é possível excluir")
                        return
                    if sucesso:
                        mostrar_tela_principal(tuple(mes_atual))
                    else:
                        mostrar_erro_exclusao()

                acoes = [
                    ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                                  style=ft.ButtonStyle(color=cores.acao_primaria)),
                    ft.TextButton(content="Somente este mês", on_click=excluir_somente_este_mes,
                                  style=ft.ButtonStyle(color=cores.acao_primaria)),
                    ft.Button(content="Este mês em diante", bgcolor=cores.acao_destrutiva, color=cores.texto_sobre_acao,
                              on_click=excluir_este_mes_em_diante),
                ]

                dialogo = ft.AlertDialog(
                    modal=True,
                    title=ft.Text("Como deseja excluir esta conta?", color=cores.texto_principal),
                    content=ft.Text(
                        f"'{conta['nome']}' se repete todos os meses. Você pode excluir apenas "
                        "esta ocorrência, ou esta e todas as futuras.",
                        color=cores.texto_principal,
                    ),
                    actions=acoes,
                    bgcolor=cores.fundo_dialogo,
                )
                page.show_dialog(dialogo)

            def mostrar_dialogo_transformar_recorrente():
                # RF28: conta avulsa de verdade (serie_id None) OU com recorrência já
                # encerrada (serie_id aponta pra série inativa) -- tratadas da mesma
                # forma, botão condicionado a "not serie_ativa" na seção Recorrência
                # de mostrar_formulario_edicao. database.transformar_em_recorrente já
                # aceita os dois casos, só rejeita série ativa.
                frequencia_transf = {"valor": "mensal"}
                linha_frequencia_transf = construir_seletor_frequencia(frequencia_transf)
                # Sino 6.12 (Etapa 8, R2): valor Fixo (padrão, como na 6.11) ou Variável.
                comportamento_transf = {"valor": "fixo"}
                # Etapa 11: a ajuda só aparece com "Valor variável" (como em Nova conta).
                ajuda_variavel_transf = ft.Text(TEXTO_AJUDA_VARIAVEL, size=12, color=cores.texto_secundario,
                                                visible=False, data="ajuda_variavel_transformar")
                linha_comportamento_transf = construir_seletor_frequencia(
                    comportamento_transf, (("fixo", "Valor fixo"), ("variavel", "Valor variável")),
                    data="comportamento_transformar",
                    ao_mudar=lambda v: setattr(ajuda_variavel_transf, "visible", v == "variavel"))

                # 6.13: "Sem data de término" começa ATIVADO, como na Nova conta. Mês e Ano ficam
                # visíveis, mas desabilitados e esmaecidos até a opção ser desativada.
                sem_termino_transf = ft.Switch(value=True, active_color=cores.acao_primaria,
                                               data="sem_termino_transformar")
                ano_atual_transf = date.today().year
                campo_mes_termino_transf = ft.Dropdown(
                    label="Mês", color=cores.texto_principal, expand=True,
                    value=str(date.today().month),
                    options=[ft.dropdown.Option(key=str(i), text=MESES_PT[i - 1]) for i in range(1, 13)],
                    **estilo_lista(),
                )
                campo_ano_termino_transf = ft.Dropdown(
                    label="Ano", color=cores.texto_principal, expand=True,
                    value=str(ano_atual_transf),
                    options=[ft.dropdown.Option(key=str(a), text=str(a))
                             for a in range(ano_atual_transf, ano_atual_transf + 11)],
                    **estilo_lista(),
                )
                # Em telas estreitas, Mês e Ano um sobre o outro (como no diálogo da Nova conta).
                if isinstance(page.width, (int, float)) and 0 < page.width < 600:
                    campo_mes_termino_transf.expand = campo_ano_termino_transf.expand = False
                    linha_termino_transf = ft.Column(
                        spacing=12, controls=[campo_mes_termino_transf, campo_ano_termino_transf],
                        horizontal_alignment=ft.CrossAxisAlignment.STRETCH, data="termino_transformar")
                else:
                    linha_termino_transf = ft.Row(
                        spacing=8, controls=[campo_mes_termino_transf, campo_ano_termino_transf],
                        data="termino_transformar")
                erro_transf = ft.Text(value="", color=cores.texto_erro, size=12)

                def habilitar_mes_ano_transf():
                    inativos = bool(sem_termino_transf.value)
                    campo_mes_termino_transf.disabled = campo_ano_termino_transf.disabled = inativos
                    linha_termino_transf.opacity = 0.45 if inativos else 1.0

                habilitar_mes_ano_transf()

                def ao_mudar_sem_termino_transf(e):
                    habilitar_mes_ano_transf()
                    page.update()

                sem_termino_transf.on_change = ao_mudar_sem_termino_transf

                def confirmar_transformacao(e):
                    data_termino = None
                    if not sem_termino_transf.value:
                        mes_termino = int(campo_mes_termino_transf.value)
                        ano_termino = int(campo_ano_termino_transf.value)
                        # Vencimento pendente (RF07, já existente): valida contra
                        # o que está sendo editado nesta sessão, não contra o
                        # valor ainda salvo -- garante que a âncora considerada
                        # aqui seja a mesma que vai para o banco no Salvar.
                        data_venc = vencimento_pendente["valor"]
                        if (ano_termino, mes_termino) < (data_venc.year, data_venc.month):
                            erro_transf.value = "O término não pode ser anterior à data de vencimento desta conta."
                            page.update()
                            return
                        data_termino = f"{ano_termino:04d}-{mes_termino:02d}"

                    # Recorrência como rascunho: nenhuma chamada a
                    # database.transformar_em_recorrente aqui -- só grava a
                    # decisão pendente. A operação de verdade só acontece
                    # dentro do fluxo de Salvar (aplicar_recorrencia_pendente).
                    rascunho_recorrencia["acao"] = "transformar"
                    rascunho_recorrencia["frequencia"] = frequencia_transf["valor"]
                    rascunho_recorrencia["data_termino"] = data_termino
                    rascunho_recorrencia["variavel"] = comportamento_transf["valor"] == "variavel"
                    page.pop_dialog()
                    atualizar_bloco_recorrencia()
                    gatilho_estado_salvar["chamar"]()

                dialogo = ft.AlertDialog(
                    modal=True,
                    bgcolor=cores.fundo_dialogo,
                    title=ft.Text("Transformar em recorrente", color=cores.texto_principal),
                    content=ft.Column(
                        tight=True,
                        spacing=12,
                        controls=[
                            ft.Text(
                                "A partir de agora, esta conta passa a se repetir automaticamente. "
                                "Escolha a frequência:",
                                color=cores.texto_principal,
                            ),
                            linha_frequencia_transf,
                            ft.Row(
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                controls=[
                                    ft.Text("Sem data de término", size=13, color=cores.texto_principal),
                                    sem_termino_transf,
                                ],
                            ),
                            linha_termino_transf,
                            # Sino 6.12 (Etapa 8, R2): Valor fixo | Valor variável.
                            linha_comportamento_transf,
                            ajuda_variavel_transf,
                            erro_transf,
                        ],
                    ),
                    actions=[
                        ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                                      style=ft.ButtonStyle(color=cores.acao_primaria)),
                        ft.Button(content="Transformar", bgcolor=cores.acao_primaria, color=cores.texto_sobre_acao,
                                  on_click=confirmar_transformacao),
                    ],
                )
                page.show_dialog(dialogo)

            def mostrar_dialogo_alterar_termino():
                """6.13 (melhoria B): término da série ativa (mensal ou anual, fixa ou variável), com
                a configuração salva; Confirmar só guarda o rascunho, gravado no Salvar por
                `database.alterar_termino_recorrencia`. A prévia (B1/B3/B4) é a do próprio banco."""
                referencia = vencimento_pendente["valor"].isoformat()
                try:
                    inicial = database.previa_alteracao_termino(conta["id"], None, referencia)
                except database.TerminoRecusadoError as recusa:
                    mostrar_aviso_pagamentos(str(recusa), titulo="Não é possível alterar o término")
                    return
                atual = inicial["atual"]
                ano_min, mes_min = map(int, inicial["minimo"].split("-"))
                ano_ini, mes_ini = map(int, (atual or inicial["minimo"]).split("-"))
                sem_termino = ft.Switch(value=atual is None, active_color=cores.acao_primaria,
                                        data="sem_termino_alterar")
                campo_mes = ft.Dropdown(
                    label="Mês", color=cores.texto_principal, expand=True, value=str(mes_ini),
                    options=[ft.dropdown.Option(key=str(i), text=MESES_PT[i - 1]) for i in range(1, 13)],
                    data="mes_termino_alterar", **estilo_lista(),
                )
                campo_ano = ft.Dropdown(
                    label="Ano", color=cores.texto_principal, expand=True, value=str(ano_ini),
                    options=[ft.dropdown.Option(key=str(a), text=str(a))
                             for a in range(min(ano_min, ano_ini), max(ano_min + 10, ano_ini) + 1)],
                    data="ano_termino_alterar", **estilo_lista(),
                )
                # Em telas estreitas, Mês e Ano um sobre o outro (como em Transformar e na Nova conta).
                if isinstance(page.width, (int, float)) and 0 < page.width < 600:
                    campo_mes.expand = campo_ano.expand = False
                    linha_termino = ft.Column(spacing=12, controls=[campo_mes, campo_ano],
                                              horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                                              data="termino_alterar")
                else:
                    linha_termino = ft.Row(spacing=8, controls=[campo_mes, campo_ano], data="termino_alterar")

                def caixa_de_aviso(dado):
                    return ft.Container(data=dado, bgcolor=cores.aviso_fundo, border_radius=10, padding=12,
                                        visible=False, content=ft.Text("", size=13, color=cores.aviso_texto))

                aviso_exclusao = ft.Text("", size=13, color=cores.texto_secundario, visible=False,
                                         data="aviso_exclusao_termino")
                aviso_preservadas = caixa_de_aviso("aviso_preservadas_termino")   # B3
                aviso_recriacao = caixa_de_aviso("aviso_recriacao_termino")       # B4
                erro = ft.Text("", size=12, color=cores.texto_erro, data="erro_termino")
                botao_confirmar = ft.Button(content="Confirmar", data="confirmar_alterar_termino")

                def termino_escolhido():
                    if sem_termino.value:
                        return None
                    return f"{int(campo_ano.value):04d}-{int(campo_mes.value):02d}"

                def atualizar(e=None):
                    inativos = bool(sem_termino.value)
                    campo_mes.disabled = campo_ano.disabled = inativos
                    linha_termino.opacity = 0.45 if inativos else 1.0
                    try:
                        previa = database.previa_alteracao_termino(conta["id"], termino_escolhido(), referencia)
                        erro.value = ""
                    except database.TerminoRecusadoError as recusa:
                        previa = None
                        erro.value = str(recusa)
                    aviso_exclusao.visible = bool(previa and previa["removidas"])
                    if aviso_exclusao.visible:
                        aviso_exclusao.value = texto_ocorrencias_excluidas_no_termino(previa["removidas"])
                    aviso_preservadas.visible = bool(previa and previa["preservadas"])
                    if aviso_preservadas.visible:
                        aviso_preservadas.content.value = texto_ocorrencias_preservadas_no_termino(previa["preservadas"])
                    aviso_recriacao.visible = bool(previa and previa["recriacao"])
                    aviso_recriacao.content.value = TEXTO_AVISO_RECRIACAO_TERMINO
                    # Recusado: "Confirmar" cinza e desabilitado (a mesma recusa do banco).
                    botao_confirmar.disabled = previa is None
                    botao_confirmar.bgcolor = cores.botao_desabilitado_fundo if previa is None else cores.acao_primaria
                    botao_confirmar.color = cores.botao_desabilitado_texto if previa is None else cores.texto_sobre_acao
                    if e is not None:
                        page.update()

                sem_termino.on_change = atualizar
                campo_mes.on_select = atualizar
                campo_ano.on_select = atualizar

                def confirmar(e):
                    if botao_confirmar.disabled:
                        return  # bloqueio funcional, não só visual
                    novo = termino_escolhido()
                    # Recorrência como rascunho: nada é gravado aqui; o mesmo término salvo = nada pendente.
                    rascunho_recorrencia["acao"] = None if novo == atual else "alterar_termino"
                    rascunho_recorrencia["frequencia"] = None
                    rascunho_recorrencia["data_termino"] = None if novo == atual else novo
                    rascunho_recorrencia["variavel"] = False
                    page.pop_dialog()
                    atualizar_bloco_recorrencia()
                    gatilho_estado_salvar["chamar"]()

                botao_confirmar.on_click = confirmar
                atualizar()
                page.show_dialog(ft.AlertDialog(
                    modal=True, bgcolor=cores.fundo_dialogo, data="dialogo_alterar_termino",
                    title=ft.Text("Alterar término da recorrência", color=cores.texto_principal),
                    # Sem rolagem própria (como Transformar): uma Column rolável faria o diálogo
                    # ocupar a altura toda da janela.
                    content=ft.Column(tight=True, spacing=12, width=480, controls=[
                        ft.Text(f"O término pode ser a partir de {MESES_PT[mes_min - 1].lower()} de {ano_min}. "
                                "As ocorrências que já venceram não mudam.", color=cores.texto_principal,
                                data="minimo_termino_alterar"),
                        ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
                            ft.Text("Sem data de término", size=13, color=cores.texto_principal),
                            sem_termino,
                        ]),
                        linha_termino, aviso_exclusao, aviso_preservadas, aviso_recriacao, erro,
                    ]),
                    actions=[
                        ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                                      style=ft.ButtonStyle(color=cores.acao_primaria)),
                        botao_confirmar,
                    ],
                ))
                page.update()

            def mostrar_dialogo_encerrar_recorrencia():
                # RF29 revisado (5.8, D7): contextual à ocorrência sendo editada
                # (conta["data_vencimento"]), nunca à data atual do sistema --
                # database.encerrar_recorrencia decide sozinha, a partir da
                # própria referência e de hoje, o que preservar (regra fechada
                # em D7: nunca apaga o que já aconteceu, nem a ocorrência
                # selecionada).
                erro_encerramento = ft.Text(value="", color=cores.texto_erro, size=12)
                # Vencimento pendente (RF07, já existente): mesma razão dos
                # outros dois diálogos -- referência calculada a partir do que
                # está sendo editado nesta sessão, não do valor ainda salvo.
                data_venc_referencia = vencimento_pendente["valor"]
                mes_referencia_texto = (
                    f"{MESES_PT[data_venc_referencia.month - 1].lower()} de {data_venc_referencia.year}"
                )
                frase_estado = (
                    frase_recorrencia(info_serie["frequencia"], info_serie["data_termino"])
                    if info_serie else ""
                )

                def confirmar_encerramento(e):
                    # Recorrência como rascunho: nenhuma chamada a
                    # database.encerrar_recorrencia aqui -- só grava a decisão
                    # pendente. D7 (corte max(referência, hoje), proteção de
                    # ocorrências pagas/editadas) só é recalculado dentro da
                    # própria função, no momento em que o Salvar a chamar de
                    # verdade.
                    #
                    # Este diálogo também pode ser aberto quando a "prévia
                    # ativa" é só uma transformação ainda pendente (conta sem
                    # série real -- ver construir_conteudo_recorrencia). Nesse
                    # caso não existe nada de verdade para encerrar no banco;
                    # "Encerrar" só pode significar desistir da transformação
                    # pendente, então o efeito correto é limpar o rascunho
                    # (equivalente a "Desfazer esta alteração"), nunca marcar
                    # "encerrar" -- isso evitaria uma falha no Salvar
                    # (encerrar_recorrencia rejeitaria uma conta avulsa).
                    # `serie_ativa` aqui é sempre o estado REAL original,
                    # nunca mutado por rascunhos -- é o jeito seguro de saber
                    # se existe mesmo uma série para encerrar.
                    if serie_ativa:
                        rascunho_recorrencia["acao"] = "encerrar"
                        rascunho_recorrencia["frequencia"] = None
                        rascunho_recorrencia["data_termino"] = None
                    else:
                        rascunho_recorrencia["acao"] = None
                        rascunho_recorrencia["frequencia"] = None
                        rascunho_recorrencia["data_termino"] = None
                    page.pop_dialog()
                    atualizar_bloco_recorrencia()
                    gatilho_estado_salvar["chamar"]()

                dialogo = ft.AlertDialog(
                    modal=True,
                    title=ft.Text("Encerrar recorrência", color=cores.texto_principal),
                    content=ft.Column(
                        tight=True,
                        spacing=12,
                        controls=[
                            ft.Text(
                                f"{frase_estado} Ao salvar as alterações, a recorrência será "
                                f"encerrada a partir de {mes_referencia_texto}: as contas que já "
                                "aconteceram serão mantidas, e as próximas ainda não realizadas "
                                "serão removidas.",
                                color=cores.texto_principal,
                            ),
                            erro_encerramento,
                        ],
                    ),
                    actions=[
                        ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                                      style=ft.ButtonStyle(color=cores.acao_primaria)),
                        ft.Button(content="Encerrar recorrência", bgcolor=cores.acao_destrutiva, color=cores.texto_sobre_acao,
                                  on_click=confirmar_encerramento),
                    ],
                    bgcolor=cores.fundo_dialogo,
                )
                page.show_dialog(dialogo)

            def mostrar_formulario_edicao(focar_valor=False):
                """Editar conta. UX01 (Sino 6.16): `focar_valor` só vem de "Informar valor" (Detalhes) e
                vale só para esta abertura: depois de montada a tela, o foco vai para o campo Valor, como
                no lápis dele. Nada é gravado nem muda nos campos."""
                # Evita empilhar um DatePicker novo no overlay a cada vez que o
                # formulário é reaberto (visualização -> Editar -> voltar -> Editar...).
                page.overlay.clear()

                data_venc_atual = date.fromisoformat(conta["data_vencimento"])
                data_selecionada = {"valor": data_venc_atual}
                # Recorrência como rascunho: mantém vencimento_pendente (lido
                # pelos diálogos de Transformar/Alterar frequência/Encerrar,
                # que vivem fora desta função) sincronizado com o valor real
                # sendo editado aqui -- reset a cada abertura de Editar.
                vencimento_pendente["valor"] = data_venc_atual

                def seta_e_lapis(seta):
                    return ft.Row(tight=True, spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                        ft.Icon(seta, size=24, color=cores.texto_secundario),
                        ft.Container(width=1, height=24, bgcolor=cores.divisor),
                        icone_lapis("Editar categoria"),
                    ])

                # 5.23/P4: sem max_length -- dados antigos acima do limite
                # aparecem inteiros; contador e mensagem explicam o excesso e
                # Salvar só é aceito depois de ajustados.
                campo_nome_edit = ft.TextField(
                    label="Nome da conta", value=conta["nome"], color=cores.texto_principal,
                    **estilo_edicao(ft.Icons.DESCRIPTION_OUTLINED),
                )
                # RF07/RF32 (5.22): descrição pode ser adicionada, editada ou
                # removida (campo vazio = remover). v7.0 5.45 (M4-2): 2 a 8
                # linhas, com rolagem interna depois.
                descricao_original = conta.get("descricao")
                campo_descricao_edit = ft.TextField(
                    label="Descrição (opcional)", value=descricao_original or "",
                    hint_text=f"Até {limites.LIMITE_DESCRICAO} caracteres",
                    multiline=True, min_lines=2, max_lines=8, color=cores.texto_principal,
                    **estilo_edicao(ft.Icons.NOTES),
                )
                # Pagamentos parciais: o valor continua editável; só não pode ficar abaixo
                # da soma dos pagamentos ativos (conferido no Salvar e no banco).
                recarregar_situacao()
                # Sino 6.12 (Etapa 8, V8; Etapa 9): ocorrência com valor pendente -- campo vazio com
                # "Valor pendente"; digitar um valor (inclusive 0,00) é informar o valor.
                valor_pendente_edit = bool(situacao_pagamento["atual"]
                                           and situacao_pagamento["atual"].get("valor_pendente"))
                campo_valor_edit = ft.TextField(
                    label="Valor",
                    value=f"{conta['valor']:.2f}".replace(".", ","),
                    keyboard_type=ft.KeyboardType.NUMBER,
                    color=cores.texto_principal,
                    # Só visual: o valor do campo continua "300,00" (parse_valor
                    # também aceitaria o "R$").
                    prefix=ft.Text("R$ ", size=15, color=cores.texto_secundario),
                    **estilo_edicao(ft.Icons.PAYMENTS_OUTLINED),
                )
                if valor_pendente_edit:
                    campo_valor_edit.value = ""
                    campo_valor_edit.hint_text = TEXTO_VALOR_PENDENTE
                    campo_valor_edit.helper = TEXTO_DIGITE_O_VALOR
                    campo_valor_edit.data = "valor_pendente_edicao"
                # Valor "antes" da edição: None = pendente (qualquer valor digitado é uma alteração).
                valor_original_edit = None if valor_pendente_edit else conta["valor"]

                def campo_valor_vazio():
                    return not (campo_valor_edit.value or "").strip()

                def valor_do_campo():
                    """Valor digitado; numa pendente com o campo vazio, None (continua pendente)."""
                    if valor_pendente_edit and campo_valor_vazio():
                        return None
                    if valor_pendente_edit:
                        return parse_valor_informado(campo_valor_edit.value)
                    return parse_valor(campo_valor_edit.value)
                # Somente leitura como antes: a data muda pelo calendário, que agora
                # abre pelo lápis ou por um clique no próprio campo.
                campo_data_edit = ft.TextField(
                    label="Data de vencimento",
                    value=data_venc_atual.strftime("%d/%m/%Y"),
                    read_only=True, color=cores.texto_principal,
                    **estilo_edicao(ft.Icons.CALENDAR_MONTH_OUTLINED),
                )
                # RF07/5.11: categoria agora editável -- mesmo Dropdown/opções de
                # Nova Conta (montar_opcoes_categoria, promovida a main()),
                # incluindo "+ Nova categoria". Valor inicial reflete a
                # categoria atual da conta ("" quando não tem nenhuma).
                categoria_id_original = conta.get("categoria_id")
                campo_categoria_edit = ft.Dropdown(
                    label="Categoria",
                    value=str(categoria_id_original) if categoria_id_original is not None else "",
                    options=montar_opcoes_categoria(categoria_id_original), color=cores.texto_principal,
                    expand=True, border_radius=RAIO_EDICAO, border_width=1, focused_border_width=2,
                    text_size=15,
                    leading_icon=ft.Icon(ft.Icons.SELL_OUTLINED, size=20, color=cores.texto_secundario),
                    # A lista não aceita outro botão dentro dela: o lápis entra no
                    # botão da seta, que já abre e fecha a mesma lista de opções.
                    trailing_icon=seta_e_lapis(ft.Icons.ARROW_DROP_DOWN),
                    selected_trailing_icon=seta_e_lapis(ft.Icons.ARROW_DROP_UP),
                    **estilo_lista(),
                )
                ultima_categoria_valida_edit = {"valor": campo_categoria_edit.value}

                def ao_mudar_categoria_edit(e):
                    if campo_categoria_edit.value != SENTINELA_NOVA_CATEGORIA:
                        ultima_categoria_valida_edit["valor"] = campo_categoria_edit.value
                        atualizar_estado_botao_salvar()
                        return

                    # "+ Nova categoria": restaura a seleção anterior antes de
                    # abrir o formulário compartilhado -- mesmo padrão de Nova
                    # Conta, para nunca deixar a sentinela "selecionada".
                    campo_categoria_edit.value = ultima_categoria_valida_edit["valor"]
                    page.update()

                    def ao_criar_categoria_edit(categoria_id):
                        # Criar uma categoria por si só NÃO conta como alteração
                        # da conta -- só o valor final do Dropdown importa
                        # (ha_alteracao_pendente compara por valor, nunca pelo
                        # evento "categoria foi criada"). categorias_atuais é
                        # atualizado em conjunto para que a nova categoria
                        # resolva corretamente pelo nome na mensagem do RF20.
                        categorias_atuais.clear()
                        categorias_atuais.update(
                            {c["id"]: c["nome"] for c in database.listar_categorias(usuario_atual["id"])}
                        )
                        campo_categoria_edit.options = montar_opcoes_categoria(categoria_id_original)
                        campo_categoria_edit.value = str(categoria_id)
                        ultima_categoria_valida_edit["valor"] = campo_categoria_edit.value
                        page.update()
                        atualizar_estado_botao_salvar()

                    abrir_criacao_categoria(ao_criar_categoria_edit)

                # Flet 0.86.5: ft.Dropdown NÃO tem evento `on_change` (confirmado
                # por introspecção -- só TextField/DatePicker têm). O evento real
                # de seleção é `on_select`; `on_change` seria só um atributo Python
                # solto, nunca ligado a nenhum evento, e o handler nunca dispararia.
                campo_categoria_edit.on_select = ao_mudar_categoria_edit

                def ao_escolher_data(e):
                    if e.control.value:
                        data_selecionada["valor"] = e.control.value.date()
                        vencimento_pendente["valor"] = data_selecionada["valor"]
                        campo_data_edit.value = data_selecionada["valor"].strftime("%d/%m/%Y")
                        page.update()
                        atualizar_estado_botao_salvar()

                seletor_data = criar_seletor_data(
                    first_date=date(2000, 1, 1),
                    last_date=date(2100, 12, 31),
                    on_change=ao_escolher_data,
                )
                page.overlay.append(seletor_data)

                def abrir_seletor_data(e):
                    page.show_dialog(seletor_data)

                def focar(campo):
                    async def ao_clicar(e):
                        await campo.focus()
                    return ao_clicar

                campo_nome_edit.suffix_icon = botao_lapis("Editar nome da conta", focar(campo_nome_edit))
                campo_valor_edit.suffix_icon = botao_lapis("Editar valor", focar(campo_valor_edit))
                campo_data_edit.suffix_icon = botao_lapis("Editar data de vencimento", abrir_seletor_data)
                campo_data_edit.on_click = abrir_seletor_data
                campo_descricao_edit.suffix_icon = botao_lapis("Editar descrição", focar(campo_descricao_edit))

                def ha_alteracao_pendente():
                    # RF07 (5.11) + RF20 (5.6) + Recorrência como rascunho: mesma
                    # comparação usada para montar a mensagem natural, mas só o
                    # booleano -- usada para habilitar/desabilitar "Salvar
                    # alterações" em tempo real. Valor sempre comparado já
                    # parseado (nunca a string bruta do campo) para não falsear
                    # positivo por formatação ("150,00" vs "150,0"); um valor
                    # temporariamente inválido (parse_valor -> None) ainda conta
                    # como alteração -- apenas a validação em salvar_edicao
                    # explica o erro. Voltar ao estado original desabilita
                    # Salvar de novo automaticamente.
                    nome_atual = campo_nome_edit.value.strip() if campo_nome_edit.value else ""
                    valor_atual = valor_do_campo()
                    categoria_atual = (
                        int(campo_categoria_edit.value) if campo_categoria_edit.value else None
                    )
                    return (
                        nome_atual != conta["nome"]
                        or valor_atual != valor_original_edit
                        or (valor_pendente_edit and not campo_valor_vazio())
                        or data_selecionada["valor"] != data_venc_atual
                        or categoria_atual != categoria_id_original
                        or limites.normalizar_descricao(campo_descricao_edit.value)
                        != limites.normalizar_descricao(descricao_original)
                        or rascunho_recorrencia["acao"] is not None
                    )

                def atualizar_estado_botao_salvar():
                    # Estado visual sempre derivado da mesma ha_alteracao_pendente()
                    # -- nunca uma segunda lógica de detecção só para a cor.
                    tem_alteracao = ha_alteracao_pendente()
                    botao_salvar.disabled = not tem_alteracao
                    botao_salvar.bgcolor = cores.acao_primaria if tem_alteracao else cores.botao_desabilitado_fundo
                    botao_salvar.color = cores.texto_sobre_acao if tem_alteracao else cores.botao_desabilitado_texto
                    page.update()

                # Registra a função real no gatilho compartilhado com os
                # diálogos de Recorrência (ver gatilho_estado_salvar).
                gatilho_estado_salvar["chamar"] = atualizar_estado_botao_salvar
                gatilho_estado_salvar["ha_alteracao"] = ha_alteracao_pendente  # Sino 6.12 (ajustes A/D)
                # Pagamentos parciais: escolha feita no diálogo "Como deseja
                # registrar a diferença?" -- None até a usuária escolher; nada é
                # gravado antes disso. Recomeça a cada abertura de Editar.
                escolha_diferenca = {"valor": None}
                # 6.13 (correção 1): com um término pendente, campos e término vão juntos numa só
                # transação (database.salvar_edicao_com_termino); depois disso, nada a aplicar.
                termino_gravado_com_campos = {"valor": False}

                def gravar_campos(escopo, campos):
                    """Grava os campos do formulário no `escopo` ("somente_este_mes" ou
                    "este_mes_em_diante"). Sem término pendente: as mesmas chamadas de sempre."""
                    if rascunho_recorrencia["acao"] == "alterar_termino":
                        resultado = database.salvar_edicao_com_termino(
                            conta["id"], escopo, rascunho_recorrencia["data_termino"], **campos)
                        termino_gravado_com_campos["valor"] = bool(resultado)
                        return bool(resultado)
                    if escopo == "este_mes_em_diante":
                        return database.editar_conta_serie(conta["id"], **campos)
                    return database.editar_conta_ocorrencia(conta["id"], **campos)
                # Recorrência: reseta o rascunho e recompõe o bloco na hora, para
                # que Cancelar (reabrir Editar) nunca mostre uma decisão pendente de uma sessão já cancelada.
                rascunho_recorrencia["acao"] = None
                rascunho_recorrencia["frequencia"] = None
                rascunho_recorrencia["data_termino"] = None
                bloco_recorrencia.content = construir_conteudo_recorrencia()

                # Pagamentos parciais: Editar só cuida dos dados
                # gerais; pagamentos são geridos nos Detalhes. Fica um resumo só de
                # leitura, num contêiner discreto: o total pago é sempre o GRAVADO;
                # com o Valor alterado e ainda não salvo, o saldo vira "previsto"
                # (valor digitado menos o pago, em centavos), com nota dizendo que
                # nada foi salvo. Nenhuma gravação acontece aqui.
                situacao_gravada = situacao_pagamento["atual"]
                pago_gravado = situacao_gravada["pago_centavos"]
                rotulo_saldo = ft.Text("", size=13, color=cores.texto_secundario, data="pp_rotulo_saldo_edicao")
                valor_saldo = ft.Text("", size=17, weight=ft.FontWeight.BOLD, color=cores.texto_principal,
                                      data="pp_valor_saldo_edicao")
                nota_resumo = ft.Text("", size=12, color=cores.texto_secundario, visible=False,
                                      data="pp_nota_resumo_edicao")

                # Visual de Editar: Total pago e Saldo lado a lado, com um traço
                # entre eles, quando há largura (sm, como as colunas dos Detalhes
                # usam lg); empilhados na janela estreita, para nenhum valor ser
                # cortado ou quebrado. Ícones iguais aos dos Detalhes.
                def item_resumo(icone, rotulo, valor):
                    return ft.Container(
                        col={"xs": 25, "sm": 12},
                        content=ft.Row(spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                            ft.Container(
                                width=40, height=40, border_radius=20,
                                bgcolor=ft.Colors.with_opacity(0.12, cores.detalhes_icone),
                                alignment=ft.Alignment.CENTER,
                                content=ft.Icon(icone, size=20, color=cores.detalhes_icone),
                            ),
                            ft.Column(expand=True, spacing=0, controls=[rotulo, valor]),
                        ]),
                    )

                def atualizar_resumo():
                    """Resumo conforme o campo Valor: igual ao gravado (ou vazio/
                    inválido) mostra o saldo gravado; outro valor válido, a prévia."""
                    digitado = valor_do_campo()
                    novo = database.centavos_de(digitado) if digitado is not None else None
                    nota_resumo.visible = True
                    if novo is None:
                        saldo, previsto = situacao_gravada["saldo_centavos"], False
                        nota_resumo.value = "Informe um valor válido para ver o saldo devedor previsto."
                    elif novo == situacao_gravada["valor_centavos"]:
                        saldo, previsto = situacao_gravada["saldo_centavos"], False
                        nota_resumo.visible = False
                    elif novo < pago_gravado:
                        saldo, previsto = None, True
                        nota_resumo.value = (f"O novo valor é menor que o total pago "
                                             f"({formatar_moeda(pagamentos.reais(pago_gravado))}) e não poderá "
                                             "ser salvo.")
                    else:
                        saldo, previsto = novo - pago_gravado, True
                        nota_resumo.value = "Prévia considerando o novo valor. Nenhuma alteração foi salva."
                    rotulo_saldo.value = "Saldo devedor previsto" if previsto else "Saldo devedor"
                    valor_saldo.value = "—" if saldo is None else formatar_moeda(pagamentos.reais(saldo))
                    if valor_pendente_edit and campo_valor_vazio():  # Sino 6.12: sem saldo enquanto pendente
                        valor_saldo.value = "—"
                        nota_resumo.visible = False

                atualizar_resumo()
                # Mês e ano da ocorrência editada (vencimento gravado); o traço e
                # o mês ficam juntos (espaços inseparáveis) se o título quebrar.
                competencia = competencia_da_ocorrencia(conta["data_vencimento"])
                titulo_resumo = ft.Text(
                    "Resumo dos pagamentos", size=14, weight=ft.FontWeight.BOLD, color=cores.texto_principal,
                    data="pp_titulo_resumo_edicao",
                    semantics_label=f"Resumo dos pagamentos — {competencia}",
                    spans=[ft.TextSpan(" —\u00a0" + competencia.replace(" ", "\u00a0"),
                                       style=ft.TextStyle(color=cores.detalhes_icone, weight=ft.FontWeight.BOLD),
                                       data="pp_competencia_edicao")],
                )
                resumo_pagamentos = ft.Container(
                    data="pp_resumo_edicao",
                    bgcolor=cores.grafico_total_fundo,
                    border=ft.Border.all(1, cores.grafico_total_borda),
                    border_radius=RAIO_EDICAO,
                    padding=ft.Padding(16, 12, 16, 12),
                    content=ft.Column(spacing=10, controls=[
                        titulo_resumo,
                        ft.ResponsiveRow(
                            columns=25, spacing=0, run_spacing=10,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                item_resumo(ft.Icons.PRICE_CHECK,
                                            ft.Text("Total pago", size=13, color=cores.texto_secundario),
                                            ft.Text(formatar_moeda(pagamentos.reais(pago_gravado)), size=17,
                                                    weight=ft.FontWeight.BOLD, color=cores.texto_principal,
                                                    data="pp_valor_pago_edicao")),
                                ft.Container(col={"xs": 0, "sm": 1}, alignment=ft.Alignment.CENTER,
                                             content=ft.Container(width=1, height=40,
                                                                  bgcolor=cores.grafico_total_borda)),
                                ft.Container(col={"xs": 25, "sm": 0}, height=1, bgcolor=cores.grafico_total_borda),
                                item_resumo(ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED, rotulo_saldo, valor_saldo),
                            ],
                        ),
                        nota_resumo,
                    ]),
                )

                def ligar_contador_interno_edicao(campo, chave, limite):
                    """6.13: contador dentro do campo, à direita, antes do lápis (mesmo padrão da Nova
                    conta); nenhuma linha reservada embaixo. Limite, recusa, "Limite atingido", som e
                    a mensagem de excesso de um dado antigo continuam os de `LimiteDoCampo`."""
                    contador = ft.Text(texto_contador(campo.value, limite), size=12, color=cores.texto_secundario,
                                       data=f"contador_{chave}_edicao", text_align=ft.TextAlign.RIGHT,
                                       width=8 * len(f"{limite}/{limite}"))
                    campo.suffix_icon = ft.Row(tight=True, spacing=0,
                                               vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                               controls=[contador, campo.suffix_icon])

                    def ao_mudar(e):
                        contador.value = texto_contador(campo.value, limite)
                        atualizar_estado_botao_salvar()

                    ligar_contador_de_limite(campo, chave, limite, ao_mudar=ao_mudar, mostrar_contador=False)

                ligar_contador_interno_edicao(campo_nome_edit, "nome_conta", limites.LIMITE_NOME_CONTA)
                ligar_contador_interno_edicao(campo_descricao_edit, "descricao", limites.LIMITE_DESCRICAO)
                def ao_mudar_valor_edit(e):
                    escolha_diferenca["valor"] = None  # Pagamentos parciais: valor novo pede nova escolha
                    atualizar_resumo()
                    atualizar_estado_botao_salvar()

                campo_valor_edit.on_change = ao_mudar_valor_edit


                erro_edit = ft.Text(value="", color=cores.texto_erro, size=12)

                def concluir_salvamento(mensagem_alteracao, dialogo_alvo=None):
                    # Recorrência, depois dos campos (já gravados, quando alterados).
                    if not aplicar_recorrencia_pendente():
                        if dialogo_alvo is not None:
                            page.pop_dialog()
                        erro_edit.value = "Não foi possível aplicar a alteração de recorrência."
                        page.update()
                        return
                    mostrar_confirmacao_edicao(mensagem_alteracao, dialogo_alvo=dialogo_alvo)

                def aplicar_recorrencia_pendente():
                    # Só chamada dentro do fluxo de Salvar, nunca ao configurar
                    # o rascunho (ver os três diálogos de Transformar/Alterar
                    # frequência/Encerrar). A ordem em que quem chama esta
                    # função a invoca (sempre depois dos campos comuns)
                    # garante que a linha de `contas` já reflita nome/valor/
                    # vencimento/categoria definitivos quando
                    # transformar_em_recorrente/alterar_frequencia_serie lerem
                    # a conta para usar como âncora. Retorna True quando
                    # aplicada com sucesso (ou quando não havia nada
                    # pendente); False só se a operação estrutural falhar de
                    # verdade (ValueError) -- caso raro, sem rollback do que já
                    # foi salvo antes (nome/valor), só um aviso claro.
                    acao = rascunho_recorrencia["acao"]
                    if acao is None:
                        return True
                    try:
                        if acao == "transformar":
                            # "Mudar de ideia" (Encerrar -> depois Transformar,
                            # na mesma sessão): se a série REAL original ainda
                            # está ativa (nada foi persistido até aqui, então
                            # ela continua ativa de verdade no banco),
                            # transformar_em_recorrente rejeitaria de cara --
                            # ela só aceita conta avulsa ou com recorrência já
                            # encerrada. Encerramos a série real primeiro
                            # (preserva o histórico dela, D7) e só então
                            # criamos a nova -- as duas operações estruturais
                            # de sempre, só que em sequência, para entregar o
                            # resultado que o usuário via como UMA decisão só.
                            # Sino 6.12 (Etapa 10, X1/X2): nunca encerrar e transformar na mesma
                            # gravação (permitiria Mensal <-> Anual); série ativa não é transformada.
                            if serie_ativa:
                                return False
                            novo_serie_id, _ = database.transformar_em_recorrente(
                                conta["id"], rascunho_recorrencia["frequencia"],
                                data_termino=rascunho_recorrencia["data_termino"],
                                variavel=rascunho_recorrencia["variavel"],  # Sino 6.12 (Etapa 8, R2)
                            )
                            conta["serie_id"] = novo_serie_id
                        elif acao == "encerrar":
                            database.encerrar_recorrencia(conta["id"])
                        elif acao == "alterar_termino" and not termino_gravado_com_campos["valor"]:
                            # 6.13 (B): só o término (sem campos alterados) -- uma transação, rollback integral.
                            database.alterar_termino_recorrencia(conta["id"], rascunho_recorrencia["data_termino"])
                    except ValueError:
                        return False
                    return True

                def salvar_edicao(e):
                    nome = campo_nome_edit.value.strip() if campo_nome_edit.value else ""
                    valor = valor_do_campo()
                    descricao = limites.normalizar_descricao(campo_descricao_edit.value)
                    # P4 (decisão da Etapa 2): TODOS os textos do formulário
                    # precisam estar dentro do limite, mesmo que o usuário só
                    # tenha mudado outro campo (valor, status...). Nada é
                    # cortado: o usuário ajusta e salva de novo.
                    erro_textos = (
                        erro_de_limite("nome_conta", nome, limites.LIMITE_NOME_CONTA)
                        or erro_de_limite("descricao", descricao, limites.LIMITE_DESCRICAO)
                    )

                    if not nome:
                        erro_edit.value = "Digite um nome para a conta."
                    elif erro_textos:
                        erro_edit.value = erro_textos
                    elif valor is None and not (valor_pendente_edit and campo_valor_vazio()):
                        erro_edit.value = "Informe um valor válido."
                    elif data_selecionada["valor"] is None:
                        erro_edit.value = "Escolha a data de vencimento."
                    else:
                        erro_edit.value = ""

                    if erro_edit.value:
                        page.update()
                        return

                    if rascunho_recorrencia["acao"] == "alterar_termino":
                        # 6.13 (B5): a mesma conferência do banco (B1 com o vencimento que será salvo),
                        # antes de gravar qualquer campo -- recusada, nada é gravado.
                        try:
                            database.previa_alteracao_termino(conta["id"], rascunho_recorrencia["data_termino"],
                                                              data_selecionada["valor"].isoformat())
                        except database.TerminoRecusadoError as recusa:
                            erro_edit.value = str(recusa)
                            page.update()
                            return

                    situacao_edit = situacao_pagamento["atual"]
                    if (valor != valor_original_edit and situacao_edit and situacao_edit["ativos"]
                            and database.centavos_de(valor) < situacao_edit["pago_centavos"]):
                        # Pagamentos parciais: nada é gravado; o formulário fica como está.
                        recusa = database.ValorMenorQuePagoError(situacao_edit["pago_centavos"])
                        mostrar_aviso_pagamentos(str(recusa), titulo=recusa.titulo)
                        return
                    if (valor != valor_original_edit and conta["status"] == "pago"
                            and situacao_edit
                            and situacao_edit["ativos"]
                            and database.centavos_de(valor) > situacao_edit["pago_centavos"]):
                        if escolha_diferenca["valor"] is None:
                            mostrar_dialogo_diferenca(nome, valor, situacao_edit)
                            return
                    else:
                        escolha_diferenca["valor"] = None

                    nova_data = data_selecionada["valor"]

                    # RF07/5.11: "" no Dropdown = Sem categoria. Quando a
                    # categoria é removida, campos_alterados_edicao() envia
                    # remover_categoria=True ao db.py (None sozinho
                    # significaria "não mexer").
                    categoria_id_novo = (
                        int(campo_categoria_edit.value) if campo_categoria_edit.value else None
                    )

                    # RF20/5.6 (+ RF07): frase em linguagem natural
                    # descrevendo só os campos realmente alterados -- comparada
                    # aqui, antes de qualquer escopo ser escolhido, porque é o
                    # único ponto em que os valores antigos e os novos (recém
                    # validados) estão os dois disponíveis lado a lado. `None`
                    # quando nada mudou -- nesse caso nenhuma confirmação é
                    # exibida (e, defensivamente, nem o diálogo de escopo é
                    # aberto -- ver guarda abaixo).
                    mensagem_alteracao = montar_mensagem_alteracao(
                        conta["nome"], nome, valor_original_edit, valor, data_venc_atual, nova_data,
                        categoria_nome_antiga=categorias_atuais.get(categoria_id_original),
                        categoria_nome_nova=categorias_atuais.get(categoria_id_novo),
                        recorrencia_acao=rascunho_recorrencia["acao"],
                        recorrencia_frequencia=rascunho_recorrencia["frequencia"],
                        recorrencia_data_termino=rascunho_recorrencia["data_termino"],
                        descricao_antiga=descricao_original, descricao_nova=descricao,
                    )
                    if mensagem_alteracao is None:
                        # Nada mudou de fato -- não deveria ser alcançável com
                        # "Salvar alterações" desabilitado, mas serve de guarda
                        # defensiva contra o diálogo de escopo abrir à toa.
                        return

                    # "Há alguma alteração?" (mensagem_alteracao acima, também usada
                    # por ha_alteracao_pendente/Salvar) é uma pergunta DIFERENTE de
                    # "essa alteração precisa de escolha de escopo?" -- uma alteração
                    # só de Recorrência nunca justifica sozinha o diálogo "Somente este
                    # mês/Este mês em diante". Só Nome/Valor/Vencimento/Categoria/
                    # Descrição (v6, 5.6) entram nesta checagem -- de propósito, não
                    # volte a juntar as duas perguntas numa só.
                    # Correção v6.0 (Etapa 0): só os campos realmente alterados
                    # seguem para o db.py -- um campo não alterado (sobretudo a
                    # data) nunca é reenviado, para não redefinir a âncora da
                    # série nem sobrescrever ocorrências futuras.
                    campos_alterados = campos_alterados_edicao(
                        conta["nome"], nome, valor_original_edit, valor,
                        data_venc_atual, nova_data, categoria_id_original, categoria_id_novo,
                        descricao_original, descricao,
                    )
                    ha_alteracao_propagavel = bool(campos_alterados)
                    if escolha_diferenca["valor"] is not None and "valor" in campos_alterados:
                        campos_alterados["pp_diferenca"] = escolha_diferenca["valor"]

                    if (eh_variavel and ha_alteracao_propagavel
                            and set(campos_alterados) - {"pp_diferenca"} == {"valor"}):
                        # Sino 6.12 (ajustes pós-validação manual, C): numa recorrência de valor
                        # variável, mudar SÓ o valor (inclusive informar o de uma pendente) grava
                        # somente esta ocorrência, sem o diálogo de abrangência -- o valor de
                        # referência da série e as próximas ocorrências não mudam. Com qualquer outro
                        # campo junto, segue o diálogo de sempre (abaixo). Fixas: sem mudança.
                        salvar_somente_esta_sem_dialogo(campos_alterados, mensagem_alteracao)
                    elif conta.get("serie_id") is not None and serie_ativa and ha_alteracao_propagavel:
                        # RF20 (5.6): só pergunta o escopo quando existe algo
                        # propagável de fato (Nome/Valor/Vencimento/Categoria/
                        # Descrição -- um único diálogo para todos, CT107) --
                        # uma alteração só de Recorrência nunca chega aqui, mesmo
                        # numa série ativa. Sem restrição de mês/ano
                        # (removida na Fase 2.6); a nova data pode cair em
                        # qualquer mês/ano. Série já removida (RF29) cai direto no
                        # ramo de baixo, como conta avulsa.
                        mostrar_dialogo_escopo_edicao(campos_alterados, mensagem_alteracao)
                    else:
                        if ha_alteracao_propagavel:
                            # Só grava Nome/Valor/Vencimento/Categoria/Descrição quando algo
                            # deles de fato mudou -- uma alteração só de Recorrência
                            # não deve gerar uma reescrita sem propósito destes campos
                            # (nem marcar editado_individualmente=1 à toa).
                            try:
                                database.editar_conta_ocorrencia(conta["id"], **campos_alterados)
                            except limites.LimiteDeCaracteresError as erro_limite:
                                erro_edit.value = str(erro_limite)
                                page.update()
                                return
                            except database.ValorMenorQuePagoError as recusa:
                                mostrar_aviso_pagamentos(str(recusa), titulo=recusa.titulo)
                                return
                            except database.DadosDesatualizadosError as recusa:
                                escolha_diferenca["valor"] = None
                                mostrar_aviso_pagamentos(str(recusa), titulo="Nada foi alterado")
                                return
                        # RF20/5.6 (conta avulsa ou recorrência já encerrada -- sem
                        # diálogo de escopo, decisão de produto): só exibe a
                        # confirmação quando algo realmente mudou; sem alteração real,
                        # mantém o comportamento de sempre (volta direto à Principal).
                        concluir_salvamento(mensagem_alteracao)

                def mostrar_dialogo_diferenca(nome, valor_novo, situacao_edit):
                    """Conta quitada com valor maior: registrar a diferença como paga
                    ou mantê-la em aberto. Nada é gravado antes de Confirmar; depois
                    da escolha, o Salvar segue o fluxo de sempre (inclusive o
                    diálogo de escopo numa série), e a alteração do valor e o
                    eventual pagamento são gravados juntos."""
                    def moeda(centavos):
                        return formatar_moeda(pagamentos.reais(centavos))

                    novo = database.centavos_de(valor_novo)
                    pago = situacao_edit["pago_centavos"]
                    diferenca = novo - pago
                    vencida = data_selecionada["valor"] < date.today()
                    escolha = {"modo": None}
                    opcoes = [
                        ("registrar", f"Registrar {moeda(diferenca)} como pagos",
                         f"Um novo pagamento de {moeda(diferenca)} é registrado com a data de hoje. "
                         "O pagamento anterior é mantido."),
                        ("aberto", f"Manter {moeda(diferenca)} em aberto",
                         "Nenhum pagamento novo. A conta volta a ficar "
                         + ("atrasada" if vencida else "pendente") + " até a diferença ser paga."),
                    ]
                    cartoes = ft.Column(spacing=10)
                    resumo = ft.Text("Escolha uma opção.", size=14, color=cores.texto_secundario,
                                     data="pp_resumo_diferenca")

                    def montar():
                        cartoes.controls = [
                            ft.Container(
                                data=f"pp_diferenca_{modo}",
                                border=ft.Border.all(2 if escolha["modo"] == modo else 1,
                                                     cores.acao_primaria if escolha["modo"] == modo
                                                     else cores.borda_suave),
                                border_radius=10, padding=12,
                                on_click=lambda e, m=modo: selecionar(m),
                                content=ft.Row(spacing=10, vertical_alignment=ft.CrossAxisAlignment.START, controls=[
                                    ft.Icon(ft.Icons.RADIO_BUTTON_CHECKED if escolha["modo"] == modo
                                            else ft.Icons.RADIO_BUTTON_UNCHECKED, size=20,
                                            color=cores.acao_primaria if escolha["modo"] == modo
                                            else cores.texto_secundario),
                                    ft.Column(expand=True, spacing=4, controls=[
                                        ft.Text(titulo, size=14, weight=ft.FontWeight.BOLD,
                                                color=cores.texto_principal),
                                        ft.Text(explicacao, size=13, color=cores.texto_secundario),
                                    ]),
                                ]),
                            )
                            for modo, titulo, explicacao in opcoes
                        ]

                    def selecionar(modo):
                        escolha["modo"] = modo
                        if modo == "registrar":
                            resumo.value = resumo_sem_quebra(f"Total pago: {moeda(novo)}", "Saldo devedor: R$ 0,00",
                                                             "Paga", separador="  ·  ")
                        else:
                            resumo.value = resumo_sem_quebra(f"Total pago: {moeda(pago)}",
                                                             f"Saldo devedor: {moeda(diferenca)}",
                                                             "Atrasada" if vencida else "Pendente", separador="  ·  ")
                        resumo.color = cores.texto_principal
                        resumo.weight = ft.FontWeight.BOLD
                        botao_confirmar.disabled = False
                        botao_confirmar.bgcolor = cores.acao_primaria
                        botao_confirmar.color = cores.texto_sobre_acao
                        montar()
                        page.update()

                    def confirmar(e):
                        if escolha["modo"] is None or escolha_diferenca["valor"] is not None:
                            return  # sem escolha, ou já confirmada (clique repetido)
                        botao_confirmar.disabled = True
                        escolha_diferenca["valor"] = {"registrar": escolha["modo"] == "registrar",
                                                      "esperado": (situacao_edit["valor_centavos"], pago)}
                        page.pop_dialog()
                        salvar_edicao(e)

                    botao_confirmar = ft.Button(content="Confirmar", disabled=True, on_click=confirmar,
                                                bgcolor=cores.botao_desabilitado_fundo,
                                                color=cores.botao_desabilitado_texto)
                    montar()
                    page.show_dialog(ft.AlertDialog(
                        modal=True,
                        title=ft.Text("Como deseja registrar a diferença?", color=cores.texto_principal),
                        content=ft.Column(tight=True, spacing=12, width=340, controls=[
                            ft.Text(f"A conta {nome} já possui {moeda(pago)} pagos. Com a alteração, seu valor "
                                    f"total será de {moeda(novo)}.", size=14, color=cores.texto_principal),
                            ft.Text(f"O que deseja fazer com os {moeda(diferenca)} adicionais?", size=14,
                                    color=cores.texto_principal),
                            cartoes,
                            resumo,
                        ]),
                        actions=[
                            ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                                          style=ft.ButtonStyle(color=cores.acao_primaria)),
                            botao_confirmar,
                        ],
                        bgcolor=cores.fundo_dialogo,
                    ))

                def mostrar_confirmacao_edicao(mensagem_alteracao, dialogo_alvo=None, titulo="Alteração salva"):
                    # RF20/5.6: feedback em linguagem natural exibido DEPOIS que a
                    # alteração já foi salva com sucesso -- nunca uma confirmação
                    # prévia. Reaproveita o AlertDialog de
                    # escopo já aberto quando houver um (série ativa, `dialogo_alvo`);
                    # cria um novo, só com "Entendi", quando não há diálogo em aberto
                    # (conta avulsa ou série encerrada, `dialogo_alvo=None`).
                    def fechar_confirmacao(e):
                        page.pop_dialog()
                        mostrar_tela_principal(tuple(mes_atual))

                    acao_entendi = ft.Button(content="Entendi", bgcolor=cores.acao_primaria, color=cores.texto_sobre_acao,
                                              on_click=fechar_confirmacao)

                    if dialogo_alvo is not None:
                        dialogo_alvo.title = ft.Text(titulo, color=cores.texto_principal)
                        dialogo_alvo.content = ft.Text(mensagem_alteracao, color=cores.texto_principal)
                        dialogo_alvo.actions = [acao_entendi]
                        page.update()
                    else:
                        page.show_dialog(
                            ft.AlertDialog(
                                modal=True,
                                title=ft.Text(titulo, color=cores.texto_principal),
                                content=ft.Text(mensagem_alteracao, color=cores.texto_principal),
                                actions=[acao_entendi],
                                bgcolor=cores.fundo_dialogo,
                            )
                        )

                def salvar_somente_esta_sem_dialogo(campos_alterados, mensagem_alteracao):
                    """Ajuste C: a mesma gravação de "Somente este mês" (editar_conta_ocorrencia),
                    com as mesmas recusas, mas sem diálogo de abrangência aberto."""
                    try:
                        sucesso = gravar_campos("somente_este_mes", campos_alterados)
                    except (limites.LimiteDeCaracteresError, database.ParcelamentoRecusadoError,
                            database.ValorVariavelRecusadoError, database.TerminoRecusadoError) as recusa:
                        erro_edit.value = str(recusa)
                        page.update()
                        return
                    except database.ValorMenorQuePagoError as recusa:
                        mostrar_aviso_pagamentos(str(recusa), titulo=recusa.titulo)
                        return
                    except database.DadosDesatualizadosError as recusa:
                        escolha_diferenca["valor"] = None
                        mostrar_aviso_pagamentos(str(recusa), titulo="Nada foi alterado")
                        return
                    if not sucesso:
                        erro_edit.value = "Não foi possível salvar esta alteração."
                        page.update()
                        return
                    concluir_salvamento(mensagem_alteracao)

                def mostrar_dialogo_escopo_edicao(campos_alterados, mensagem_alteracao):
                    def mostrar_recusa(erro):
                        # 5.23 (limite de caracteres) e D5 (mês não posterior
                        # ao da parcela anterior): mensagem própria, nunca
                        # "ultrapassaria o término" nem falha genérica. A
                        # recusa acontece antes de qualquer gravação, e
                        # a Recorrência (aplicada só depois) também
                        # não é gravada.
                        page.pop_dialog()
                        erro_edit.value = str(erro)
                        page.update()

                    def aplicar_somente_esta(e):
                        try:
                            sucesso = gravar_campos("somente_este_mes", campos_alterados)
                        except (limites.LimiteDeCaracteresError, database.ParcelamentoRecusadoError,
                                database.ValorVariavelRecusadoError,
                                database.TerminoRecusadoError) as erro_limite:  # Sino 6.12; 6.13 (B)
                            mostrar_recusa(erro_limite)
                            return
                        except database.ValorMenorQuePagoError as recusa:
                            page.pop_dialog()
                            mostrar_aviso_pagamentos(str(recusa), titulo=recusa.titulo)
                            return
                        except database.DadosDesatualizadosError as recusa:
                            page.pop_dialog()
                            escolha_diferenca["valor"] = None
                            mostrar_aviso_pagamentos(str(recusa), titulo="Nada foi alterado")
                            return
                        if not sucesso:
                            page.pop_dialog()
                            erro_edit.value = "Não foi possível salvar esta alteração."
                            page.update()
                            return
                        concluir_salvamento(mensagem_alteracao, dialogo_alvo=dialogo)

                    def aplicar_este_mes_em_diante(e):
                        if rascunho_recorrencia["acao"] == "alterar_termino" and "data_vencimento" in campos_alterados:
                            # 6.13 (B5): novo vencimento em "Este mês em diante" redefine a grade da série --
                            # não combina com um término pendente na mesma gravação. Nada é gravado.
                            mostrar_recusa(TEXTO_TERMINO_COM_VENCIMENTO_EM_DIANTE)
                            return
                        try:
                            sucesso = gravar_campos("este_mes_em_diante", campos_alterados)
                        except (limites.LimiteDeCaracteresError,
                                database.VencimentoAntesDaParcelaAnteriorError,
                                database.CompetenciaComPagamentosError,
                                database.ParcelamentoRecusadoError,
                                database.ValorVariavelRecusadoError,
                                database.TerminoRecusadoError) as erro:  # I4; Sino 6.12; 6.13 (B)
                            mostrar_recusa(erro)
                            return
                        except database.ValorMenorQuePagoError as recusa:
                            page.pop_dialog()
                            mostrar_aviso_pagamentos(str(recusa), titulo=recusa.titulo)
                            return
                        except database.DadosDesatualizadosError as recusa:
                            page.pop_dialog()
                            escolha_diferenca["valor"] = None
                            mostrar_aviso_pagamentos(str(recusa), titulo="Nada foi alterado")
                            return
                        if not sucesso:
                            page.pop_dialog()
                            erro_edit.value = (
                                "Não foi possível salvar: a nova data ultrapassaria o "
                                "término definido para esta recorrência."
                            )
                            page.update()
                            return
                        concluir_salvamento(mensagem_alteracao, dialogo_alvo=dialogo)

                    texto_escopo = ft.Text(
                        "Esta conta faz parte de uma recorrência. Você pode alterar "
                        "apenas esta ocorrência ou também as próximas da mesma recorrência.",
                        color=cores.texto_principal,
                    )
                    # Pagamentos parciais (opção D): em "Este mês em diante", as
                    # ocorrências seguintes com histórico de pagamentos mantêm o valor.
                    protegidas = (database.ocorrencias_protegidas_no_valor(conta["id"])
                                  if "valor" in campos_alterados and not eh_variavel else [])
                    # I3: com um novo vencimento, as seguintes com pagamentos que só
                    # não mudam de mês por causa da proteção (H2). Mudar só o dia não
                    # conta, a selecionada nunca conta, e uma alteração que seria
                    # recusada (D5, I4, término) não tem aviso.
                    mantidas = (database.ocorrencias_mantidas_no_vencimento(conta["id"],
                                                                             campos_alterados["data_vencimento"])
                                if "data_vencimento" in campos_alterados else [])

                    def aviso_do_escopo(dado, texto):
                        return ft.Container(data=dado, bgcolor=cores.aviso_fundo, border_radius=10, padding=12,
                                            content=ft.Text(texto, size=13, color=cores.aviso_texto))

                    def ocorrencias(n):
                        return f"{n} {'ocorrência' if n == 1 else 'ocorrências'}"

                    avisos_escopo = []
                    if protegidas:
                        avisos_escopo.append(aviso_do_escopo(
                            "pp_aviso_protegidas",
                            "Em \"Este mês em diante\", algumas ocorrências possuem histórico de "
                            f"pagamentos e manterão seus valores atuais ({ocorrencias(len(protegidas))}). "
                            "As demais serão atualizadas."))
                    if eh_variavel and "valor" in campos_alterados:  # Sino 6.12 (Etapa 9): R5
                        avisos_escopo.append(aviso_do_escopo("aviso_valor_variavel", TEXTO_AVISO_R5))
                    if mantidas:
                        avisos_escopo.append(aviso_do_escopo(
                            "pp_aviso_vencimento",
                            "Ocorrências com pagamentos registrados manterão seus meses originais "
                            f"({ocorrencias(len(mantidas))})."))
                    conteudo_escopo = texto_escopo
                    if avisos_escopo:
                        conteudo_escopo = ft.Column(tight=True, spacing=12, controls=[texto_escopo, *avisos_escopo],
                                                    horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
                    dialogo = ft.AlertDialog(
                        modal=True,
                        title=ft.Text("Como deseja aplicar esta alteração?", color=cores.texto_principal),
                        content=conteudo_escopo,
                        actions=[
                            ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                                          style=ft.ButtonStyle(color=cores.acao_primaria)),
                            ft.Button(content="Somente este mês", bgcolor=cores.acao_primaria, color=cores.texto_sobre_acao,
                                      on_click=aplicar_somente_esta),
                            ft.TextButton(content="Este mês em diante", on_click=aplicar_este_mes_em_diante,
                                          style=ft.ButtonStyle(color=cores.acao_primaria)),
                        ],
                        bgcolor=cores.fundo_dialogo,
                    )
                    page.show_dialog(dialogo)

                cabecalho_edicao = ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.IconButton(icon=icone_com_nome(ft.Icons.ARROW_BACK, "Voltar", cores.texto_principal, 20),
                                      icon_size=20, icon_color=cores.texto_principal,
                                      on_click=lambda e: voltar_do_formulario()),
                        ft.Text("Editar conta", size=18, weight=ft.FontWeight.BOLD, color=cores.texto_principal),
                        ft.Container(width=40),
                    ],
                )


                # RF07/RF20 (5.6/5.11) + padronização visual pós-validação manual:
                # "Salvar alterações" começa desabilitado (cinza -- #E5E4DE/#888780,
                # mesmas cores já usadas no app para estado inativo) e só habilita
                # (verde -- #1D9E75, mesma cor de toda ação principal do Sino)
                # quando nome/valor/vencimento/categoria/descrição realmente diferirem do
                # estado original (ha_alteracao_pendente, já conectada via
                # on_change em cada campo -- ver atualizar_estado_botao_salvar
                # acima). Larguras fixas para os dois pararem de ocupar a tela
                # inteira e formarem um grupo coerente alinhado à direita, com
                # Salvar (ação principal) um pouco maior que Cancelar (secundário).
                # "Cancelar" nunca salva, nunca abre o diálogo de escopo, nunca
                # mostra "Alteração salva" -- mesmo destino que a seta de voltar do
                # cabeçalho já usa, preservado sem nenhuma mudança.
                botao_cancelar_edicao = ft.Button(
                    content="Cancelar",
                    bgcolor=cores.botao_secundario_fundo,
                    color=cores.botao_secundario_texto,
                    # 6.13 (correção 2): recuo lateral de 4 (era 8) -- em 320 px "Cancelar" cabe numa
                    # linha só; a largura continua vindo da coluna (380/1000 px sem mudança).
                    style=ft.ButtonStyle(side=ft.BorderSide(1, cores.borda_suave),
                                         shape=ft.RoundedRectangleBorder(radius=RAIO_EDICAO),
                                         padding=ft.Padding(4, 0, 4, 0)),
                    col={"xs": 4, "sm": 3, "md": 2}, height=44,
                    on_click=lambda e: voltar_do_formulario(),
                )
                botao_salvar = ft.Button(
                    content="Salvar alterações",
                    icon=ft.Icons.SAVE_OUTLINED,
                    bgcolor=cores.botao_desabilitado_fundo,
                    color=cores.botao_desabilitado_texto,
                    style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=RAIO_EDICAO),
                                         padding=ft.Padding(8, 0, 8, 0)),
                    disabled=True,
                    col={"xs": 8, "sm": 5, "md": 3}, height=44,
                    on_click=salvar_edicao,
                )

                # Sino 6.10 (visual de Editar): Cancelar e Salvar numa barra fixa
                # abaixo da área rolável (exibir_no_corpo, `rodape`) -- sempre
                # visíveis, sem cobrir o último campo, e depois dos campos na ordem
                # do Tab. A mensagem de erro do Salvar fica nela, junto dos botões;
                # vazia, serve de respiro. Botões à direita; na janela estreita
                # (xs) dividem a largura, para caberem lado a lado sem cortar.
                rodape_edicao = ft.Container(
                    data="pp_rodape_edicao",
                    bgcolor=cores.fundo_pagina,
                    border=ft.Border(top=ft.BorderSide(1, cores.divisor)),
                    padding=ft.Padding(20, 2, 20, 14),
                    content=ft.Column(spacing=4, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, controls=[
                        erro_edit,
                        ft.ResponsiveRow(
                            alignment=ft.MainAxisAlignment.END, spacing=10,
                            controls=[botao_cancelar_edicao, botao_salvar],
                        ),
                    ]),
                )

                exibir_no_corpo(
                    ft.Container(
                        padding=ft.Padding(20, 32, 20, 20),
                        content=ft.Column(
                            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                            spacing=12,
                            controls=[
                                cabecalho_edicao,
                                ft.Container(height=8),
                                # Duas colunas a partir de md (como as grades dos
                                # Detalhes); abaixo disso, uma só, na mesma ordem.
                                ft.ResponsiveRow(
                                    data="pp_grade_edicao", spacing=12, run_spacing=12,
                                    vertical_alignment=ft.CrossAxisAlignment.START,
                                    controls=[
                                        ft.Container(col=12, content=campo_nome_edit),
                                        ft.Container(col={"xs": 12, "md": 6}, content=campo_valor_edit),
                                        ft.Container(col={"xs": 12, "md": 6}, content=campo_data_edit),
                                        ft.Container(col={"xs": 12, "md": 6},
                                                     content=ft.Row(controls=[campo_categoria_edit])),
                                        ft.Container(col={"xs": 12, "md": 6}, content=bloco_recorrencia),
                                        ft.Container(col=12, content=campo_descricao_edit),
                                        ft.Container(col=12, content=resumo_pagamentos),
                                    ],
                                ),
                            ],
                        ),
                    ),
                    "editar",
                    rodape=rodape_edicao,
                )
                page.update()

                async def focar_valor_ao_abrir():
                    await asyncio.sleep(0.05)  # a tela nova precisa estar montada (como nos outros focos)
                    if corpo["tela"] != "editar":
                        return
                    try:
                        await campo_valor_edit.focus()
                    except Exception:  # noqa: BLE001 -- foco é só conveniência do teclado
                        pass

                if focar_valor:
                    page.run_task(focar_valor_ao_abrir)

            if abrir_em_edicao:
                mostrar_formulario_edicao()
            else:
                mostrar_visualizacao()

        def linha_conta(conta, nome_categoria, acao_rapida_pagamento=False, acao_editar=False,
                        posicao_entre_iguais=None, categoria=None):
            """6.13 (E2, D2/D3): `categoria` = a categoria da conta ({icone, cor}) ou None
            (sem categoria) -- só para o ícone, que aparece quando cabe; o nome dela
            continua no subtítulo."""
            data_venc = date.fromisoformat(conta["data_vencimento"])
            dias_delta = (data_venc - date.today()).days
            # F1: a linha de uma superconta é a fatura do mês; abre os Detalhes da
            # superconta, e o lápis, Editar superconta.
            # E3 (D02): mês sem fatura -> linha montada na hora (`virtual`): R$ 0,00, "Sem compras", sem
            # vencimento e sem os botões de pagamento e de edição; o toque abre os Detalhes do mês.
            virtual = bool(conta.get("virtual"))
            # Botões ausentes deixam o espaço reservado: a coluna de valores fica alinhada com as outras linhas.
            espaco_pagamento = espaco_editar = False
            if virtual:
                espaco_pagamento, espaco_editar = acao_rapida_pagamento, acao_editar
                acao_rapida_pagamento = acao_editar = False
                categoria_sc = f1_categorias().get(conta["categoria_id"])
                f1 = {"superconta_id": conta["superconta_id"], "competencia": conta["competencia"],
                      "modalidade": conta.get("modalidade"),
                      "categoria": categoria_sc["nome"] if categoria_sc else None,
                      "categoria_completa": categoria_sc, "compras_com_valor_pendente": 0}
            else:
                f1 = f1_dados_da_linha(conta) if conta.get("superconta") else None
            if f1 is not None:
                nome_categoria, categoria = f1["categoria"], f1["categoria_completa"]
            avista = f1 is not None and f1.get("modalidade") == "avista"
            if avista and acao_rapida_pagamento:  # E5: compras já pagas -- sem pagamento (nem desfazer)
                espaco_pagamento, acao_rapida_pagamento = True, False

            if conta["status"] == "sem_compras":
                cor, rotulo_status = cores.texto_secundario, "Sem compras"
                frase = None
            elif conta["status"] == "pago":
                cor, rotulo_status = cores.status_pago, "Pago"
                frase = None
            elif conta["status"] == "atrasado":
                cor, rotulo_status = cores.status_atrasado, "Atrasado"
                frase = frase_vencimento_passado(abs(dias_delta))
            else:
                # Três status (Atrasado, Pendente, Pago): vencer hoje continua
                # Pendente -- "vence hoje" é só a mensagem de vencimento (5.17).
                cor, rotulo_status = cores.status_pendente, "Pendente"
                frase = frase_vencimento_futuro(dias_delta)

            partes_subtitulo = [p for p in (nome_categoria, frase) if p]
            if f1 is not None:
                partes_subtitulo.insert(1 if nome_categoria else 0, "Superconta à vista" if avista else "Superconta")
                if conta.get("estimativa") and not avista:
                    partes_subtitulo.append("Estimativa")
                if conta.get("conciliacao_pendente"):
                    partes_subtitulo.append("Compras acima do total")
                # D2: paga pelo total conhecido, mas com compras ainda sem valor -- aviso discreto (sem a lista).
                quantidade_pendentes = f1["compras_com_valor_pendente"]
                if conta["status"] == "pago" and quantidade_pendentes:
                    partes_subtitulo.append("1 compra com valor pendente" if quantidade_pendentes == 1
                                            else f"{quantidade_pendentes} compras com valor pendente")
            if conta.get("pago_parcialmente"):  # Pagamentos parciais: informação complementar
                partes_subtitulo.append("Pago parcialmente")
            if conta.get("serie_id") is not None:
                # Sino 6.12 (D1): "Parcela X de Y" só em parcelamento; recorrência = "Ocorrência X de Y".
                identificacao_serie = database.obter_identificacao(conta["serie_id"], conta["id"])
                if identificacao_serie:
                    partes_subtitulo.append(texto_identificacao(identificacao_serie))
            subtitulo = " · ".join(partes_subtitulo)

            # v7.0 5.52 (M11): nome sempre inteiro (sem reticências nem limite
            # de linhas), quebrando entre palavras; uma palavra que não caiba
            # quebra entre caracteres percebidos (quebra de linha do Flutter).
            quantidade_de_acoes = (int(acao_editar) + int(acao_rapida_pagamento) + int(espaco_editar)
                                   + int(espaco_pagamento))
            # M03 (25/11/2026): a coluna de valor tem a largura do próprio valor ("Valor pendente" e
            # valores acima de 99.999,99 numa linha só), e a decisão de empilhar e de mostrar o ícone
            # considera essa largura -- o nome continua com o mínimo de sempre.
            texto_valor = texto_do_valor(conta)
            largura_valor = largura_do_valor_na_linha(texto_valor)
            empilhada = linha_de_conta_empilhada(page.width, quantidade_de_acoes, largura_valor)
            com_icone = not empilhada and linha_com_icone_de_categoria(page.width, quantidade_de_acoes,
                                                                       largura_valor)
            nome_e_subtitulo = ft.Column(
                controls=[
                    ft.Text(conta["nome"], size=15, weight=ft.FontWeight.BOLD, color=cores.texto_principal),
                    ft.Text(subtitulo, size=12, color=cores.texto_secundario),
                ],
                spacing=2,
            )
            if com_icone:
                nome_e_subtitulo.expand = True
                nome_e_subtitulo = ft.Row(spacing=_ESPACO_NA_LINHA, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                          controls=[avatar_categoria(categoria, _LARGURA_ICONE_NA_LINHA),
                                                    nome_e_subtitulo])
            controles_linha = [
                nome_e_subtitulo,
                ft.Column(
                    controls=[
                        # Sino 6.12 (Etapa 8, V5): "Valor pendente" no lugar do valor, nunca "R$ 0,00".
                        # M03: alinhado à direita como os demais valores (também se, num caso extremo,
                        # o texto ainda precisar quebrar); na linha empilhada, à esquerda, como antes.
                        ft.Text(texto_valor, size=15, weight=ft.FontWeight.BOLD,
                                color=cores.texto_principal, data="valor_da_linha",
                                text_align=ft.TextAlign.LEFT if empilhada else ft.TextAlign.RIGHT),
                        ft.Text(rotulo_status, size=12, color=cor, weight=ft.FontWeight.W_500),
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.START if empilhada else ft.CrossAxisAlignment.END,
                    spacing=2,
                ),
            ]

            # Layout: colunas de largura fixa para valor/status e para a ação, para
            # que o texto do status não se desloque conforme o tamanho do valor --
            # a coluna da esquerda (nome/subtítulo) absorve o espaço restante.
            # Empilhada, o nome ocupa a primeira linha inteira e valor/status
            # ficam à esquerda da segunda, com os botões à direita.
            controles_linha[0].expand = True
            if not empilhada:
                controles_linha[1].width = largura_valor  # M03: antes, sempre _LARGURA_VALOR_STATUS
            if com_icone and quantidade_de_acoes:
                # 6.13 (E2): divisor fino entre o valor e os botões (protótipo aprovado). E5: sem nenhum botão
                # (linha "Sem compras"), só o espaço do divisor, sem o traço.
                tem_botao = acao_editar or acao_rapida_pagamento
                controles_linha.append(ft.Container(width=1, height=34, bgcolor=cores.divisor if tem_botao else None))

            # RNF14 (Sino 6.9.1, grupo A): nome acessível dos dois botões com o
            # nome e o vencimento da ocorrência exibida (e a posição, se houver
            # outra conta com o mesmo nome e vencimento na lista).
            conta_no_nome = f"{conta['nome']}, vencimento {data_venc.strftime('%d/%m/%Y')}"
            if posicao_entre_iguais:
                conta_no_nome += f", {posicao_entre_iguais}"

            if acao_editar:
                # RF30/5.15 (Etapa 3): atalho para Editar conta, só na Tela
                # Principal -- mesmas dimensões do controle de pagamento (os dois
                # são IconButton de ícone 22, que medem 40 x 40). O clique no
                # botão não abre os Detalhes (o botão consome o toque, como o de
                # pagamento).
                controles_linha.append(
                    ft.IconButton(
                        icon=icone_com_nome(ft.Icons.EDIT_OUTLINED, f"Editar conta {conta_no_nome}",
                                            cores.texto_secundario, 22),
                        icon_color=cores.texto_secundario,
                        icon_size=22,
                        tooltip="Editar conta",
                        on_click=(lambda e, c=conta: abrir_detalhe_conta(c, abrir_em_edicao=True)) if f1 is None
                        else (lambda e: mostrar_editar_superconta(
                            f1["superconta_id"], f1["competencia"], tuple(mes_atual),
                            ao_voltar=lambda: mostrar_tela_principal(tuple(mes_atual)))),
                    )
                )

            if espaco_editar:
                controles_linha.append(ft.Container(width=40, height=40, data="espaco_de_botao"))
            if espaco_pagamento:
                controles_linha.append(ft.Container(width=40, height=40, data="espaco_de_botao"))
            if acao_rapida_pagamento:
                # Ação rápida em "Suas contas": reutiliza database.marcar_conta_como_paga
                # (mesma função e mesma validação já usada no detalhe -- RF06/5.10), sem
                # pedir data -- a data efetiva é sempre hoje aqui, exatamente como o botão
                # "Marcar como paga" do detalhe já faz. Corrigir a data depois é pelo lápis
                # de cada pagamento, nos Detalhes (Sino 6.10, D4: Editar não altera mais
                # a data de pagamento).
                if conta["status"] == "pago":
                    # Toggle: reverter pelo quick-pay reaproveita
                    # database.marcar_conta_como_pendente (mesma função dos Detalhes) --
                    # nenhuma regra nova. atualizar_dados() recarrega a lista pela
                    # mesma listagem de sempre, então Pendente/Atrasado é recalculado
                    # pela lógica já existente (data de vencimento vs. hoje), não por
                    # um cálculo paralelo aqui.
                    def marcar_como_pendente_rapido(e):
                        try:
                            database.marcar_conta_como_pendente(conta["id"])
                        except database.PagamentosRegistradosError:  # Pagamentos parciais: escolher o que desfazer
                            mostrar_dialogo_desfazer_pagamentos(conta["id"], atualizar_dados)
                            return
                        atualizar_dados()

                    icone_pagamento = ft.IconButton(
                        icon=icone_com_nome(ft.Icons.CHECK_CIRCLE, f"Marcar {conta_no_nome}, como pendente",
                                            cores.controle_pago, 22),
                        icon_color=cores.controle_pago,
                        icon_size=22,
                        tooltip="Marcar como pendente",
                        on_click=marcar_como_pendente_rapido,
                    )
                else:
                    def marcar_como_paga_rapido(e):
                        if f1 is not None:  # F1: a fatura passa pelas regras da F1
                            f1_pagar_fatura_inteira(f1["superconta_id"], f1["competencia"], atualizar_dados,
                                                    tuple(mes_atual))
                            return
                        if conta.get("pago_parcialmente"):  # Pagamentos parciais: só o saldo, com confirmação
                            confirmar_pagamento_do_saldo(
                                conta["id"], database.centavos_de(conta["total_pago"]),
                                database.centavos_de(conta["valor"]), atualizar_dados)
                            return
                        database.marcar_conta_como_paga(conta["id"])
                        atualizar_dados()

                    icone_pagamento = ft.IconButton(
                        icon=icone_com_nome(ft.Icons.CHECK_CIRCLE_OUTLINE, f"Marcar {conta_no_nome}, como paga",
                                            cores.controle_pendente, 22),
                        icon_color=cores.controle_pendente,
                        icon_size=22,
                        tooltip="Marcar como paga",
                        on_click=marcar_como_paga_rapido,
                    )
                    # Sino 6.12 (Etapa 8, V8): sem pagamento até informar o valor. F1 (D1, 4.4): a fatura só com
                    # compras pendentes continua com o botão, que abre só "Verificar valor pendente".
                    if conta.get("valor_pendente") and f1 is None:
                        icone_pagamento.disabled = True
                        icone_pagamento.icon = icone_com_nome(
                            ft.Icons.CHECK_CIRCLE_OUTLINE, f"Marcar {conta_no_nome}, como paga: indisponível, "
                            "valor pendente", cores.botao_desabilitado_texto, 22)
                        icone_pagamento.icon_color = cores.botao_desabilitado_texto
                        # Etapa 11: no tema claro a cor do desativado é a mesma do ativo; a opacidade
                        # reduzida (padrão do Material para desativado) diferencia os dois estados.
                        icone_pagamento.opacity = OPACIDADE_DESATIVADO
                        icone_pagamento.tooltip = database.MENSAGEM_PAGAMENTO_COM_VALOR_PENDENTE
                        icone_pagamento.data = "pagamento_bloqueado_valor_pendente"
                controles_linha.append(icone_pagamento)

            if empilhada:
                nome_e_subtitulo, valor_e_status, *acoes = controles_linha
                nome_e_subtitulo.expand = False
                conteudo_linha = ft.Column(
                    spacing=8,
                    horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                    controls=[
                        nome_e_subtitulo,
                        ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[valor_e_status, ft.Row(spacing=_ESPACO_NA_LINHA, tight=True, controls=acoes)],
                        ),
                    ],
                )
            else:
                conteudo_linha = ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=controles_linha,
                )
            return ft.Container(
                bgcolor=cores.fundo_card,
                border_radius=12,
                padding=ft.Padding(12, 10, 12, 10),
                border=ft.Border(left=ft.BorderSide(4, cor)),
                on_click=(lambda e, c=conta: abrir_detalhe_conta(c)) if f1 is None
                else (lambda e: mostrar_detalhes_superconta(f1["superconta_id"], f1["competencia"], tuple(mes_atual))),
                data="linha_conta_empilhada" if empilhada else "linha_conta",
                content=conteudo_linha,
            )

        def garantir_ocorrencias_geradas(ano_mes):
            # RF10/5.20 (Fase 3.10): geração sob demanda ao navegar para um mês
            # ainda não gerado. database.gerar_ocorrencias_sob_demanda já decide
            # sozinha se há algo a fazer (série inativa, com término, ou já
            # coberta -- não faz nada nesses casos) e é idempotente; aqui só
            # descobrimos quais séries o usuário tem (via qualquer ocorrência já
            # existente, de qualquer mês) e pedimos ao banco que cubra até o mês
            # navegado. Nenhuma regra de calendário/geração é duplicada aqui --
            # inclusive chamar com um mês passado é inofensivo (a função não gera
            # nada nesse caso).
            series_do_usuario = {
                c["serie_id"] for c in database.listar_contas(usuario_atual["id"])
                if c["serie_id"] is not None
            }
            for serie_id in series_do_usuario:
                database.gerar_ocorrencias_sob_demanda(serie_id, ano_mes)
            # F1: as compras das supercontas não aparecem em Início (listar_contas
            # as filtra); suas séries são geradas e as faturas sincronizadas aqui.
            supercontas.gerar_e_sincronizar(usuario_atual["id"], ano_mes)

        def atualizar_dados():
            texto_mes.value = f"{MESES_PT[mes_atual[1] - 1]} {mes_atual[0]}"
            texto_mes.semantics_label = f"Escolher mês e ano, {rotulo_periodo('mensal', *mes_atual)}"
            # RF05 (5.15): título da lista acompanha o mês selecionado no
            # seletor -- "Suas contas de setembro" -- sem alterar texto_mes
            # (seletor continua "Setembro 2026", tela separada).
            titulo_contas.value = f"Suas contas de {MESES_PT[mes_atual[1] - 1].lower()}"
            ano_mes = f"{mes_atual[0]:04d}-{mes_atual[1]:02d}"

            garantir_ocorrencias_geradas(ano_mes)

            contas_mes = database.listar_contas(usuario_atual["id"], ano_mes)
            categorias_do_usuario = {c["id"]: c for c in database.listar_categorias(usuario_atual["id"])}
            categorias = {i: c["nome"] for i, c in categorias_do_usuario.items()}

            total, pago, pendente = resumo_do_mes(contas_mes)
            valor_total.value = formatar_moeda(total)
            valor_pago.value = formatar_moeda(pago)        # 6.13 (E2, D1): rótulo "Pago" acima
            valor_pendente.value = formatar_moeda(pendente)  # rótulo "Pendente" acima
            pendentes_do_mes = database.quantidade_com_valor_pendente(contas_mes)
            aviso_valores_pendentes.value = f"{frase_valores_pendentes(pendentes_do_mes)}, fora do total"
            aviso_valores_pendentes.visible = pendentes_do_mes > 0
            if pendentes_do_mes and pendentes_do_mes == len(contas_mes):  # mês só com pendentes: não "R$ 0,00"
                valor_total.value = TEXTO_VALOR_PENDENTE
                aviso_valores_pendentes.value = frase_valores_pendentes(pendentes_do_mes)

            proximas = database.listar_contas_proximas(usuario_atual["id"], dias=7)
            if proximas:
                banner_semana.bgcolor = cores.aviso_fundo
                banner_semana.border_radius = 14
                banner_semana.padding = ft.Padding(14, 10, 14, 10)
                banner_semana.content = ft.Row(
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Icon(ft.Icons.WARNING_AMBER, size=18, color=cores.aviso_icone),
                        ft.Container(width=8),
                        ft.Column(
                            expand=True,  # Sino 6.12 (Etapa 11): quebra linha em vez de cortar o texto
                            controls=[
                                ft.Text(frase_resumo_proximas(len(proximas)), size=13,
                                         weight=ft.FontWeight.BOLD, color=cores.aviso_texto),
                                # Pagamentos parciais: o saldo; Sino 6.12 (V6): pendentes só contadas.
                                ft.Text(texto_total_proximas(proximas), size=12, color=cores.aviso_texto),
                            ],
                            spacing=0,
                        ),
                    ],
                )
                banner_semana.visible = True
            else:
                banner_semana.visible = False

            # F1 À Vista, E3 (D02/D08): as supercontas ativas neste mês e sem fatura entram SÓ na lista exibida
            # (R$ 0,00, "Sem compras"), depois dos totais e indicadores acima -- nada é somado nem gravado.
            sem_fatura = supercontas.linhas_sem_fatura(usuario_atual["id"], ano_mes)

            # v7.0 5.43 (M2, U1): "sem contas" pelos dados atuais, depois da
            # geração sob demanda acima; nunca por uma marca de primeiro acesso.
            sem_contas = not database.usuario_tem_contas(usuario_atual["id"]) and not sem_fatura
            construir_bloco_atrasadas(database.listar_contas_atrasadas(usuario_atual["id"]), sem_contas=sem_contas)

            # RF05/5.15 (Etapa 3): TODAS as contas do mês (sem o antigo corte
            # em 5), na rolagem normal da página (`conteudo`); ordem mantida.
            contas_ordenadas = ordenar_contas_do_mes(contas_mes + sem_fatura)

            lista_contas.controls.clear()
            if not contas_ordenadas and not sem_contas:   # U2: só a orientação basta
                lista_contas.controls.append(
                    ft.Container(
                        content=ft.Text("Nenhuma conta neste mês.", color=cores.texto_secundario, size=13),
                        padding=16,
                    )
                )
            else:
                for c, posicao in zip(contas_ordenadas, posicoes_de_contas_iguais(contas_ordenadas)):
                    lista_contas.controls.append(
                        linha_conta(c, categorias.get(c["categoria_id"], ""), acao_rapida_pagamento=True,
                                    acao_editar=True, posicao_entre_iguais=posicao,
                                    categoria=categorias_do_usuario.get(c["categoria_id"]))
                    )

            montar_resumo()
            montar_alertas()
            page.update()

        def refazer_linhas_ao_redimensionar(tela, lista, recompor):
            """v7.0 5.52 (M11): em Ver status e Contas em atraso (linhas sem
            botões), recompõe a lista só se o empilhamento mudar e só enquanto
            a tela estiver aberta."""
            linhas = [c for c in lista.controls
                      if getattr(c, "data", None) in ("linha_conta", "linha_conta_empilhada")]
            if tela not in page.controls or not linhas:
                return
            empilha = linha_de_conta_empilhada(page.width, 0)
            com_icone = not empilha and linha_com_icone_de_categoria(page.width, 0)   # 6.13 (E2, D3)
            tem_icone = any(getattr(c, "data", None) in ("avatar_categoria", "avatar_sem_categoria")
                            for c in _controles_de(linhas[0]))
            if (linhas[0].data == "linha_conta_empilhada") != empilha or tem_icone != com_icone:
                recompor()
                page.update()

        def mostrar_tela_ver_status(ano_mes):
            # RF09/5.21 (Etapa 3): "Ver status" -- consulta das contas do mês de
            # referência por status (Todas | Pendentes | Pagas | Atrasadas). O
            # mês é o do vencimento real (database.listar_contas), mesma lista e
            # mesma ordem da Tela Principal. Reaproveita linha_conta()/
            # abrir_detalhe_conta() por estar aninhada em mostrar_tela_principal();
            # o filtro vive só nesta tela (recriado a cada abertura).
            page.controls.clear()
            page.padding = 0

            ano, mes = (int(p) for p in ano_mes.split("-"))
            categorias_completas = {c["id"]: c for c in database.listar_categorias(usuario_atual["id"])}
            categorias_atuais = {i: c["nome"] for i, c in categorias_completas.items()}
            contas_do_mes_ordenadas = ordenar_contas_do_mes(database.listar_contas(usuario_atual["id"], ano_mes))
            filtro_status = {"valor": "todas"}

            lista_ver_status = ft.ListView(expand=True, spacing=8, padding=ft.Padding(20, 0, 20, 24))

            def recompor_lista():
                lista_ver_status.controls.clear()
                if not contas_do_mes_ordenadas:
                    lista_ver_status.controls.append(
                        ft.Container(
                            content=ft.Text("Nenhuma conta cadastrada neste mês.", color=cores.texto_secundario, size=13),
                            padding=16,
                        )
                    )
                    return
                filtradas = filtrar_por_status(contas_do_mes_ordenadas, filtro_status["valor"])
                if not filtradas:
                    lista_ver_status.controls.append(
                        ft.Container(
                            content=ft.Text("Nenhuma conta encontrada com os filtros selecionados.",
                                             color=cores.texto_secundario, size=13),
                            padding=16,
                        )
                    )
                else:
                    for c in filtradas:
                        lista_ver_status.controls.append(linha_conta(
                            c, categorias_atuais.get(c["categoria_id"], ""),
                            categoria=categorias_completas.get(c["categoria_id"])))

            linha_filtros = ft.Row(spacing=8, controls=[])

            def botao_filtro(valor, rotulo):
                # 8.2: botões maiores e mais destacados que os chips antigos
                # (mesmo padrão dos chips "Única/Mensal/Anual" de Nova Conta).
                ativo = filtro_status["valor"] == valor
                return ft.Container(
                    content=ft.Text(rotulo, size=13, weight=ft.FontWeight.BOLD,
                                     color=cores.chip_ativo_texto if ativo else cores.chip_inativo_texto),
                    bgcolor=cores.chip_ativo_fundo if ativo else cores.chip_inativo_fundo,
                    border=None if ativo else ft.Border.all(1, cores.borda_suave),
                    border_radius=10,
                    padding=ft.Padding(0, 12, 0, 12),
                    alignment=ft.Alignment.CENTER,
                    expand=True,
                    on_click=lambda e, v=valor: selecionar_filtro(v),
                )

            def montar_filtros():
                linha_filtros.controls = [botao_filtro(valor, rotulo) for valor, rotulo in FILTROS_DE_STATUS]

            def selecionar_filtro(valor):
                filtro_status["valor"] = valor
                montar_filtros()
                recompor_lista()
                page.update()

            montar_filtros()
            recompor_lista()

            cabecalho_ver_status = ft.Container(
                padding=ft.Padding(20, 40, 20, 0),
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.IconButton(icon=icone_com_nome(ft.Icons.ARROW_BACK, "Voltar", cores.texto_principal, 20),
                                      icon_size=20, icon_color=cores.texto_principal,
                                      on_click=lambda e: mostrar_tela_principal((ano, mes))),
                        ft.Column(
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                            spacing=0,
                            controls=[
                                ft.Text("Ver status", size=13, color=cores.texto_secundario),
                                ft.Text(f"{MESES_PT[mes - 1]} de {ano}", size=18, weight=ft.FontWeight.BOLD,
                                        color=cores.texto_principal),
                            ],
                        ),
                        ft.Container(width=40),
                    ],
                ),
            )

            tela_ver_status = ft.Column(
                expand=True,
                controls=[
                    cabecalho_ver_status,
                    ft.Container(padding=ft.Padding(20, 16, 20, 8), content=linha_filtros),
                    lista_ver_status,
                ],
            )
            page.add(tela_ver_status)
            page.on_resize = lambda e: refazer_linhas_ao_redimensionar(tela_ver_status, lista_ver_status,
                                                                       recompor_lista)
            page.update()

        def mostrar_tela_atrasadas():
            # RF25 (Fase 3.9): tela dedicada, sempre com TODAS as contas atrasadas
            # do usuário -- database.listar_contas_atrasadas já ignora o mês
            # selecionado na Tela Principal, então esta tela não filtra por
            # mes_atual. Reaproveita linha_conta()/abrir_detalhe_conta() por estar
            # aninhada no mesmo escopo de mostrar_tela_principal() (mesmo padrão de
            # mostrar_tela_ver_status).
            page.controls.clear()
            page.padding = 0

            categorias_completas = {c["id"]: c for c in database.listar_categorias(usuario_atual["id"])}
            categorias_atuais = {i: c["nome"] for i, c in categorias_completas.items()}
            atrasadas_todas = database.listar_contas_atrasadas(usuario_atual["id"])

            lista_atrasadas_tela = ft.ListView(expand=True, spacing=8, padding=ft.Padding(20, 0, 20, 24))

            def compor_atrasadas():
                lista_atrasadas_tela.controls.clear()
                if not atrasadas_todas:
                    lista_atrasadas_tela.controls.append(
                        ft.Container(
                            content=ft.Text("Nenhuma conta atrasada.", color=cores.texto_secundario, size=13),
                            padding=16,
                        )
                    )
                else:
                    for c in atrasadas_todas:
                        lista_atrasadas_tela.controls.append(
                            linha_conta(c, categorias_atuais.get(c["categoria_id"], ""),
                                        categoria=categorias_completas.get(c["categoria_id"]))
                        )

            compor_atrasadas()

            cabecalho_atrasadas_tela = ft.Container(
                padding=ft.Padding(20, 40, 20, 0),
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.IconButton(icon=icone_com_nome(ft.Icons.ARROW_BACK, "Voltar", cores.texto_principal, 20),
                                      icon_size=20, icon_color=cores.texto_principal,
                                      on_click=lambda e: mostrar_tela_principal()),
                        ft.Text("Contas em atraso", size=18, weight=ft.FontWeight.BOLD, color=cores.texto_principal),
                        ft.Container(width=40),
                    ],
                ),
            )

            tela_atrasadas = ft.Column(
                expand=True,
                controls=[cabecalho_atrasadas_tela, ft.Container(height=8), lista_atrasadas_tela],
            )
            page.add(tela_atrasadas)
            page.on_resize = lambda e: refazer_linhas_ao_redimensionar(tela_atrasadas, lista_atrasadas_tela,
                                                                       compor_atrasadas)
            page.update()

        # 6.13 (E2, D4): o "+" é um botão (foco pelo Tab, Enter/Espaço, nome acessível
        # "Nova conta"), no mesmo lugar e com o mesmo destino.
        fab = ft.IconButton(
            icon=icone_com_nome(ft.Icons.ADD, "Nova conta", cores.texto_sobre_acao, 26),
            icon_color=cores.texto_sobre_acao, icon_size=26,
            width=52, height=52,
            tooltip="Nova conta",
            style=ft.ButtonStyle(bgcolor=cores.acao_primaria, shape=ft.CircleBorder(),
                                 side=foco_visivel(cores.texto_principal, 3)),
            data="nova_conta",
            on_click=lambda e: mostrar_tela_nova_conta(competencia=tuple(mes_atual)),  # M01
        )
        # O círculo verde também no Container (mesmo tamanho): o fundo real do ícone
        # fica explícito para a verificação de contraste (RNF09).
        circulo_nova_conta = ft.Container(width=52, height=52, border_radius=26, bgcolor=cores.acao_primaria,
                                          content=fab)

        # 6.13 (E2): os dois alertas lado a lado em janela larga (quando os dois são
        # avisos); em janela estreita, um embaixo do outro. Mesmos textos e ações.
        faixa_alertas = ft.Container(data="alertas_inicio")

        def montar_alertas():
            lado_a_lado = (alertas_lado_a_lado(page.width) and banner_semana.visible
                           and bloco_atrasadas.data == "alerta_atrasadas")
            for bloco in (banner_semana, bloco_atrasadas):
                bloco.expand = 1 if lado_a_lado else None
                bloco.height = 68 if lado_a_lado else None
            faixa_alertas.content = (ft.Row(spacing=14, controls=[banner_semana, bloco_atrasadas]) if lado_a_lado
                                     else ft.Column(spacing=12, controls=[banner_semana, bloco_atrasadas]))
            faixa_alertas.data = ("alertas_inicio", "lado_a_lado" if lado_a_lado else "empilhados")

        conteudo = ft.Column(
            scroll=ft.ScrollMode.AUTO,
            expand=True,
            controls=[
                ft.Container(
                    padding=ft.Padding(20, 32, 20, 16),
                    content=ft.Column(
                        spacing=0,
                        controls=[
                            cabecalho_topo,
                            ft.Container(height=12),
                            seletor_mes,
                            ft.Container(height=14),
                            card_total,
                            ft.Container(height=14),
                            faixa_alertas,
                            ft.Container(height=18),
                            cabecalho_contas,
                            ft.Container(height=8),
                            lista_contas,
                            ft.Container(height=8),
                        ],
                    ),
                ),
            ],
        )

        # Etapa 10: o "+" fica numa faixa própria acima da barra de navegação
        # (mesmo lugar e estilo), e não mais sobre a área que rola -- assim
        # nunca cobre "Ver status" nem as ações das linhas.
        corpo = ft.Column(
            expand=True,
            spacing=0,
            controls=[
                conteudo,
                ft.Container(padding=ft.Padding(0, 8, 20, 8), alignment=ft.Alignment.CENTER_RIGHT,
                             data="faixa_nova_conta", content=circulo_nova_conta),
            ],
        )

        tela_inicio = ft.Column(
            expand=True,
            controls=[corpo, barra_navegacao("inicio")],
        )
        page.add(tela_inicio)

        def ao_redimensionar_inicio(e):
            # v7.0 5.52 (M11): refaz as linhas só se o empilhamento mudar e só
            # enquanto Início estiver na tela.
            if tela_inicio not in page.controls:
                return
            # 6.13 (E2): também quando muda a disposição do cartão, dos alertas ou do ícone.
            linhas = [linha for linha in lista_contas.controls
                      if getattr(linha, "data", None) in ("linha_conta", "linha_conta_empilhada")]
            mudou_linha = any((linha.data == "linha_conta_empilhada") != linha_de_conta_empilhada(page.width, 2)
                              for linha in linhas)
            mudou_icone = bool(linhas) and (
                any(getattr(c, "data", None) in ("avatar_categoria", "avatar_sem_categoria")
                    for c in _controles_de(linhas[0])) != (
                    not linha_de_conta_empilhada(page.width, 2) and linha_com_icone_de_categoria(page.width, 2)))
            lado_a_lado = (alertas_lado_a_lado(page.width) and banner_semana.visible
                           and bloco_atrasadas.data == "alerta_atrasadas")
            mudou_alertas = faixa_alertas.data != ("alertas_inicio", "lado_a_lado" if lado_a_lado else "empilhados")
            mudou_resumo = conteudo_resumo.data != ("disposicao_resumo", disposicao_do_resumo(page.width))
            mudou_atraso = (bloco_atrasadas.data == "alerta_atrasadas" and getattr(bloco_atrasadas.content, "data", None)
                            != ("atraso_em_linha" if alerta_em_linha(page.width) else "atraso_empilhado"))
            if mudou_linha or mudou_icone or mudou_alertas or mudou_resumo or mudou_atraso:
                atualizar_dados()

        page.on_resize = ao_redimensionar_inicio
        atualizar_dados()

    # ======================================================
    #  FORMULÁRIO COMPARTILHADO DE CATEGORIA (RF14/RF18)
    #  Usado pela tela Categorias, por Nova Conta e por Editar
    #  Conta ("+ Nova categoria") -- uma única implementação,
    #  parametrizada pelo callback ao_salvar.
    # ======================================================
    def abrir_dialogo_categoria(cat=None, ao_salvar=None):
        # 5.23: sem max_length -- um nome antigo acima de 30 caracteres é
        # exibido inteiro; o contador (por grafemas) e a mensagem explicam o
        # excesso, e Salvar só é aceito depois de ajustado (P4).
        campo_nome = ft.TextField(label="Nome da categoria", value=cat["nome"] if cat else "", width=280,
                                  color=cores.texto_principal,
                                  **estilo_campo_texto())
        campo_icone = ft.TextField(label="Ícone (emoji, opcional)",
                                    value=cat["icone"] if cat else "", width=280, color=cores.texto_principal,
                                   **estilo_campo_texto())
        erro = ft.Text(value="", color=cores.texto_erro, size=12)

        # RF18/5.12 (Fase D4): sugestões de emoji contextuais ao nome digitado.
        # emoji_sugerido_selecionado rastreia qual sugestão foi clicada (mesmo
        # papel de cor_selecionada para a paleta de cores, abaixo) -- não é a
        # mesma coisa que "o texto atual de campo_icone", porque o campo livre
        # continua editável e não deve ser observado/sobrescrito por digitação.
        emoji_sugerido_selecionado = {"valor": cat["icone"] if cat and cat.get("icone") else None}
        linha_sugestoes_emoji = ft.Row(spacing=8, run_spacing=8, wrap=True, width=280)
        bloco_sugestoes_emoji = ft.Column(
            spacing=6,
            visible=False,
            controls=[
                ft.Text("Sugestões", size=12, color=cores.texto_secundario),
                linha_sugestoes_emoji,
            ],
        )

        def montar_sugestoes_emoji():
            sugestoes = sugestoes_emoji_para(campo_nome.value)
            bloco_sugestoes_emoji.visible = bool(sugestoes)
            linha_sugestoes_emoji.controls.clear()
            for emoji in sugestoes:
                selecionado = emoji_sugerido_selecionado["valor"] == emoji
                linha_sugestoes_emoji.controls.append(
                    ft.Container(
                        content=ft.Text(emoji, size=16),
                        width=36,
                        height=36,
                        border_radius=18,
                        bgcolor=cores.fundo_sugestao_emoji,
                        alignment=ft.Alignment.CENTER,
                        border=ft.Border.all(2, cores.borda_selecao) if selecionado else None,
                        on_click=lambda e, em=emoji: selecionar_emoji_sugerido(em),
                    )
                )

        def selecionar_emoji_sugerido(emoji):
            # Ação explícita do usuário -- só aqui o campo de ícone é
            # preenchido. Trocar o nome (ao_mudar_nome) nunca faz isso.
            campo_icone.value = emoji
            emoji_sugerido_selecionado["valor"] = emoji
            montar_sugestoes_emoji()
            page.update()

        def ao_mudar_nome(e):
            montar_sugestoes_emoji()
            page.update()

        ligar_contador_de_limite(campo_nome, "nome_categoria", limites.LIMITE_NOME_CATEGORIA,
                                 ao_mudar=ao_mudar_nome)
        montar_sugestoes_emoji()

        # Melhoria de UX pós-Bloco 1: seletor geral de emojis, sempre visível
        # (com ou sem sugestões para o nome digitado) -- usa só ft.GridView,
        # recurso nativo do Flet, sem lib externa. Reaproveita o mesmo
        # mecanismo de seleção das sugestões (emoji_sugerido_selecionado +
        # montar_sugestoes_emoji) para manter a borda de destaque coerente
        # caso o emoji escolhido aqui coincida com uma sugestão.
        def escolher_emoji_geral(emoji):
            campo_icone.value = emoji
            emoji_sugerido_selecionado["valor"] = emoji
            montar_sugestoes_emoji()
            page.pop_dialog()
            page.update()

        def abrir_seletor_emoji_geral(e):
            # Catálogo próprio do Sino em 20 grupos (GRUPOS_EMOJI_CATEGORIA,
            # topo do arquivo) -- esta função só renderiza a partir dele, sem
            # nenhum emoji hardcoded aqui. Só um grupo expandido por vez
            # (grupo_expandido guarda um único índice ou None), mesmo padrão
            # de "estado num dict mutável + função de remontagem" já usado
            # em cor_selecionada/montar_paleta acima.
            grupo_expandido = {"indice": None}
            coluna_grupos = ft.Column(spacing=18, scroll=ft.ScrollMode.AUTO, height=420, width=300)

            def celula_emoji(emoji):
                return ft.Container(
                    content=ft.Text(emoji, size=17),
                    width=34,
                    height=34,
                    border_radius=8,
                    alignment=ft.Alignment.CENTER,
                    on_click=lambda ev, em=emoji: escolher_emoji_geral(em),
                )

            def alternar_grupo(indice):
                grupo_expandido["indice"] = None if grupo_expandido["indice"] == indice else indice
                montar_grupos()
                page.update()

            def construir_grupo(indice, dados):
                expandido = grupo_expandido["indice"] == indice

                linha_principais = ft.Row(
                    spacing=6, run_spacing=6, wrap=True,
                    controls=[celula_emoji(emoji) for emoji in dados["principais"]] + [
                        ft.Container(
                            content=ft.Icon(
                                ft.Icons.REMOVE if expandido else ft.Icons.ADD,
                                size=16, color=cores.texto_secundario,
                            ),
                            width=34, height=34, border_radius=8,
                            alignment=ft.Alignment.CENTER,
                            tooltip="Recolher" if expandido else "Mais emojis deste grupo",
                            on_click=lambda ev, i=indice: alternar_grupo(i),
                        )
                    ],
                )

                conteudo = [linha_principais]
                if expandido:
                    conteudo.append(
                        ft.Container(
                            padding=ft.Padding(0, 10, 0, 0),
                            content=ft.Row(
                                spacing=6, run_spacing=6, wrap=True,
                                controls=[celula_emoji(emoji) for emoji in dados["adicionais"]],
                            ),
                        )
                    )

                # Contorno fino com o nome do grupo integrado à borda, no
                # mesmo espírito visual do label flutuante dos campos do
                # Sino (ex.: "Categoria") -- Stack com clip NONE para o
                # rótulo poder "recortar" a linha superior sem ser cortado.
                caixa = ft.Container(
                    border=ft.Border.all(1, cores.borda_suave),
                    border_radius=8,
                    padding=ft.Padding(12, 16, 12, 12),
                    content=ft.Column(spacing=0, controls=conteudo),
                )
                rotulo = ft.Container(
                    content=ft.Text(dados["nome"], size=11, color=cores.texto_secundario),
                    bgcolor=cores.fundo_dialogo,
                    padding=ft.Padding(4, 0, 4, 0),
                    left=10,
                    top=-8,
                )
                return ft.Container(
                    margin=ft.Margin(0, 6, 0, 0),
                    content=ft.Stack(controls=[caixa, rotulo], clip_behavior=ft.ClipBehavior.NONE),
                )

            def montar_grupos():
                coluna_grupos.controls.clear()
                for indice, dados in enumerate(GRUPOS_EMOJI_CATEGORIA):
                    coluna_grupos.controls.append(construir_grupo(indice, dados))

            montar_grupos()

            dialogo_emoji = ft.AlertDialog(
                modal=True,
                title=ft.Text("Escolher emoji"),
                content=coluna_grupos,
                actions=[
                    ft.TextButton(content="Fechar", on_click=lambda ev: page.pop_dialog(),
                                  style=ft.ButtonStyle(color=cores.acao_primaria)),
                ],
                bgcolor=cores.fundo_dialogo,
            )
            page.show_dialog(dialogo_emoji)

        botao_mais_emojis = ft.TextButton(
            content=ft.Row(
                controls=[
                    ft.Icon(ft.Icons.ADD_CIRCLE_OUTLINE, size=16, color=cores.acao_primaria),
                    ft.Text("Mais emojis", size=12, color=cores.acao_primaria),
                ],
                spacing=4,
                tight=True,
            ),
            on_click=abrir_seletor_emoji_geral,
            style=ft.ButtonStyle(color=cores.acao_primaria),
        )

        # RF18/5.13 (Fase 3.11; revisado pós-Bloco 1): paleta já existente em
        # database.py -- nenhuma cor nova é inventada aqui. Cores já usadas
        # por OUTRA categoria deste usuário deixam de ser oferecidas como
        # opção (em vez de aparecerem esmaecidas/desabilitadas), para não dar
        # a impressão de disponibilidade -- a regra de unicidade em si
        # continua vivendo inteiramente no db.py, isto é só a apresentação.
        categorias_do_usuario = database.listar_categorias(usuario_atual["id"])
        cores_em_uso = {
            c["cor"] for c in categorias_do_usuario
            if c["cor"] and (cat is None or c["id"] != cat["id"])
        }
        cor_selecionada = {"valor": cat["cor"] if cat and cat.get("cor") else None}

        linha_cores = ft.Row(spacing=8, run_spacing=8, wrap=True, width=280)

        def montar_paleta():
            linha_cores.controls.clear()
            cores_disponiveis = [
                cor for cor in database.PALETA_CORES_CATEGORIAS
                if cor not in cores_em_uso
            ]
            # Caso de borda (diagnóstico prévio): a cor já pertencente à
            # categoria em edição deve continuar visível e selecionável mesmo
            # se, por uma futura revisão de PALETA_CORES_CATEGORIAS, ela não
            # fizer mais parte da paleta vigente.
            if cor_selecionada["valor"] and cor_selecionada["valor"] not in cores_disponiveis:
                cores_disponiveis.append(cor_selecionada["valor"])
            for cor in cores_disponiveis:
                selecionada = cor_selecionada["valor"] == cor
                linha_cores.controls.append(
                    ft.Container(
                        width=28,
                        height=28,
                        border_radius=14,
                        bgcolor=cor,
                        border=ft.Border.all(2, cores.borda_selecao_cor) if selecionada else None,
                        on_click=lambda e, c=cor: selecionar_cor(c),
                    )
                )

        def selecionar_cor(cor):
            cor_selecionada["valor"] = cor
            montar_paleta()
            page.update()

        montar_paleta()

        def salvar(e):
            nome = campo_nome.value.strip() if campo_nome.value else ""
            if not nome:
                erro.value = "Digite um nome para a categoria."
                page.update()
                return
            erro_nome = erro_de_limite("nome_categoria", nome, limites.LIMITE_NOME_CATEGORIA)
            if erro_nome:
                erro.value = erro_nome
                page.update()
                return

            # Segunda barreira do limite de 30 categorias -- só para
            # CRIAÇÃO (cat is None); nunca bloqueia a edição de uma
            # categoria já existente, mesmo com o limite atingido. Cobre o
            # caso do limite ter sido alcançado por outra via entre a
            # abertura do diálogo e o clique em Salvar.
            if not cat:
                total_categorias = database.contar_categorias_personalizaveis(usuario_atual["id"])
                if total_categorias >= database.LIMITE_CATEGORIAS_POR_USUARIO:
                    erro.value = (
                        f"Você atingiu o limite máximo de "
                        f"{database.LIMITE_CATEGORIAS_POR_USUARIO} categorias."
                    )
                    page.update()
                    return

            icone = campo_icone.value.strip() if campo_icone.value else None
            cor = cor_selecionada["valor"]

            try:
                if cat:
                    database.editar_categoria(usuario_atual["id"], cat["id"], nome=nome, icone=icone, cor=cor)
                    categoria_id_resultante = cat["id"]
                else:
                    categoria_id_resultante = database.criar_categoria(usuario_atual["id"], nome, icone, cor)
            except limites.LimiteDeCaracteresError as erro_limite:
                # Checado antes do ValueError genérico (é subclasse dele):
                # nunca confundir com cor em uso ou limite de categorias.
                erro.value = str(erro_limite)
                page.update()
                return
            except database.CorReservadaError:
                # 5.13: o cinza é reservado a "Sem categoria" (a paleta não o
                # oferece; esta é a barreira da gravação).
                erro.value = "Essa cor é reservada para “Sem categoria”. Escolha outra."
                page.update()
                return
            except (database.NomeReservadoError, database.CategoriaProtegidaError) as recusa:
                # E2 (D03): nomes das categorias padrão das supercontas são reservados.
                erro.value = str(recusa)
                page.update()
                return
            except ValueError as erro_valor:
                if "cor" in str(erro_valor):
                    erro.value = "Essa cor já está em uso por outra categoria sua. Escolha outra."
                else:
                    # Defesa técnica de database.py (limite ou paleta
                    # esgotada fora do fluxo normal da UI) -- mesma
                    # mensagem apresentada ao usuário, para consistência.
                    erro.value = (
                        f"Você atingiu o limite máximo de "
                        f"{database.LIMITE_CATEGORIAS_POR_USUARIO} categorias."
                    )
                page.update()
                return

            page.pop_dialog()
            # Callback explícito em vez de um "atualizar_lista()" fixo -- é o
            # que permite este mesmo formulário ser reutilizado pela tela
            # Categorias, por Nova Conta e por Editar Conta, cada um
            # decidindo o que fazer com o id resultante (recarregar a lista,
            # ou recarregar+selecionar a categoria no seletor da conta).
            if ao_salvar:
                ao_salvar(categoria_id_resultante)

        dialogo = ft.AlertDialog(
            modal=True,
            title=ft.Text("Editar categoria" if cat else "Nova categoria", color=cores.texto_principal),
            content=ft.Column(
                controls=[
                    campo_nome,
                    campo_icone,
                    bloco_sugestoes_emoji,
                    botao_mais_emojis,
                    ft.Text("Cor", size=12, color=cores.texto_secundario),
                    linha_cores,
                    erro,
                ],
                tight=True,
                spacing=10,
            ),
            actions=[
                ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                              style=ft.ButtonStyle(color=cores.acao_primaria)),
                ft.Button(content="Salvar", bgcolor=cores.acao_primaria, color=cores.texto_sobre_acao, on_click=salvar),
            ],
            bgcolor=cores.fundo_dialogo,
        )
        page.show_dialog(dialogo)

    def mostrar_limite_categorias():
        dialogo_limite = ft.AlertDialog(
            modal=True,
            title=ft.Text("Limite atingido", color=cores.texto_principal),
            content=ft.Text(
                f"Você atingiu o limite máximo de "
                f"{database.LIMITE_CATEGORIAS_POR_USUARIO} categorias.",
                color=cores.texto_principal,
            ),
            actions=[
                ft.Button(content="Entendi", bgcolor=cores.acao_primaria, color=cores.texto_sobre_acao,
                          on_click=lambda e: page.pop_dialog()),
            ],
            bgcolor=cores.fundo_dialogo,
        )
        page.show_dialog(dialogo_limite)

    def ponto_cor_categoria(cor):
        return ft.Container(width=10, height=10, border_radius=5, bgcolor=cor or cores.categoria_sem_cor)

    # RF04/RF07 (5.11) + "+ Nova categoria": função reutilizável para montar
    # as opções do seletor de categoria de uma conta -- usada tanto por Nova
    # Conta quanto por Editar Conta, e remontada sempre que a lista de
    # categorias mudar (ex.: depois de criar uma categoria sem sair da
    # tela). SENTINELA_NOVA_CATEGORIA nunca colide com um categoria_id real
    # (sempre str(int)) nem com "" (Sem categoria).
    # E2 (D03): as categorias padrão das supercontas não são oferecidas; só a
    # que já está na conta ou compra em edição (`manter_id`) continua na lista,
    # para a associação existente ser preservada.
    def montar_opcoes_categoria(manter_id=None):
        categorias_atuais = [c for c in database.listar_categorias(usuario_atual["id"])
                             if not c["padrao"] or c["id"] == manter_id]
        return (
            [ft.dropdown.Option(key="", text="Sem categoria")]
            + [
                ft.dropdown.Option(
                    key=str(c["id"]),
                    text=f"{c['icone'] + ' ' if c['icone'] else ''}{c['nome']}",
                    leading_icon=ponto_cor_categoria(c["cor"]),
                )
                for c in categorias_atuais
            ]
            + [
                ft.dropdown.Option(
                    key=SENTINELA_NOVA_CATEGORIA, text="+ Nova categoria",
                    leading_icon=ft.Icon(ft.Icons.ADD_CIRCLE_OUTLINE, color=cores.acao_primaria, size=16),
                )
            ]
        )

    def abrir_criacao_categoria(ao_salvar):
        # Checagem de limite ANTES de abrir o formulário (5.11) -- reaproveitada
        # por qualquer ponto de entrada de "+ Nova categoria" (Categorias, Nova
        # Conta, Editar Conta), preservando a mesma "primeira barreira" que já
        # existia só para a tela Categorias: o usuário nem chega a ver a grade
        # de cores/emoji quando o limite já foi atingido, só a mensagem de
        # limite. A segunda barreira (dentro de abrir_dialogo_categoria/salvar)
        # continua intacta para o caso de o limite ser atingido por outra via
        # entre a abertura do formulário e o clique em Salvar.
        total_categorias = database.contar_categorias_personalizaveis(usuario_atual["id"])  # E2: sem as padrão
        if total_categorias >= database.LIMITE_CATEGORIAS_POR_USUARIO:
            mostrar_limite_categorias()
            return
        abrir_dialogo_categoria(None, ao_salvar=ao_salvar)

    # ======================================================
    #  TELA DE CATEGORIAS (CRUD)
    # ======================================================
    # ======================================================
    #  TELA GRÁFICO (ERS v6.0, Etapa 5: RF21-RF23, RF34)
    #  Protótipo 10. Somente consulta: nunca gera ocorrências (5.26).
    # ======================================================
    def mostrar_tela_grafico():
        encerrar_operacoes()  # sai de qualquer operação com código em andamento
        page.controls.clear()
        page.overlay.clear()
        page.padding = 0

        hoje = date.today()
        anos = database.anos_com_contas(usuario_atual["id"])
        estado = {
            "modo": "mensal",                               # período geral (Mensal | Anual)
            "ano": hoje.year, "mes": hoje.month,            # período mensal
            "ano_anual": ano_inicial_anual(anos, hoje.year),  # período anual
            "perspectiva": "seis_meses",                    # só RF21 (6 meses | Anual)
        }
        # STRETCH: cada bloco ocupa toda a largura (ex.: cartão de comparação).
        corpo = ft.Column(spacing=16, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, controls=[])
        ALTURA_CARTOES_TOTAIS = 190  # Total do mês/ano e Total pago com a mesma altura (protótipo 10)

        # ---------------------------------------------------------- auxiliares
        def cartao(conteudo, bgcolor=None, borda=None, col=None, padding=18, height=None):
            return ft.Container(
                col=col, height=height, bgcolor=bgcolor or cores.fundo_card, border_radius=16, padding=padding,
                border=ft.Border.all(1, borda or cores.borda_suave), content=conteudo,
            )

        def circulo_icone(icone, cor, tamanho=52):
            return ft.Container(
                width=tamanho, height=tamanho, border_radius=tamanho / 2,
                bgcolor=ft.Colors.with_opacity(0.14, cor), alignment=ft.Alignment.CENTER,
                content=ft.Icon(icone, color=cor, size=tamanho * 0.5),
            )

        def alternador(opcoes, selecionada, ao_escolher):
            # 6.13 (E4): cada opção é um botão (foco pelo Tab, Enter/Espaço, contorno no
            # foco e estado "selecionado"); mesma aparência de pílula e mesmas ações.
            def opcao(valor, rotulo):
                ativa = valor == selecionada
                return ft.MergeSemantics(content=ft.Semantics(selected=ativa, content=ft.TextButton(
                    content=ft.Text(rotulo, size=13, weight=ft.FontWeight.BOLD,
                                    color=cores.texto_sobre_acao if ativa else cores.texto_secundario),
                    data=("alternador", valor),
                    style=ft.ButtonStyle(color=cores.texto_sobre_acao if ativa else cores.texto_secundario,
                                         bgcolor=cores.grafico_barra_destaque if ativa else None,
                                         shape=ft.StadiumBorder(), padding=ft.Padding(16, 7, 16, 7),
                                         side=foco_visivel(cores.texto_principal)),
                    on_click=lambda e, v=valor: ao_escolher(v),
                )))
            return ft.Container(
                bgcolor=cores.grafico_comparacao_fundo, border_radius=20, padding=3,
                content=ft.Row(tight=True, spacing=0, controls=[opcao(v, r) for v, r in opcoes]),
            )

        def periodo_atual():
            if estado["modo"] == "anual":
                return "anual", estado["ano_anual"], None
            return "mensal", estado["ano"], estado["mes"]

        # ---------------------------------------------------------- ações
        def escolher_modo(modo):
            estado["modo"] = modo
            estado["perspectiva"] = "anual" if modo == "anual" else "seis_meses"
            atualizar()

        def escolher_perspectiva(perspectiva):
            estado["perspectiva"] = perspectiva
            atualizar()

        def navegar(delta):
            if estado["modo"] == "anual":
                if estado["ano_anual"] in anos:
                    indice = anos.index(estado["ano_anual"]) + delta
                    if 0 <= indice < len(anos):
                        estado["ano_anual"] = anos[indice]
            else:
                ano, mes = estado["ano"], estado["mes"] + delta
                if mes == 0:
                    ano, mes = ano - 1, 12
                elif mes == 13:
                    ano, mes = ano + 1, 1
                estado["ano"], estado["mes"] = ano, mes
            atualizar()

        # ---------------------------------------------------------- blocos
        def bloco_navegacao():
            modo, ano, mes = periodo_atual()
            if modo == "anual":
                pode_voltar = estado["ano_anual"] in anos and anos.index(estado["ano_anual"]) > 0
                pode_avancar = estado["ano_anual"] in anos and anos.index(estado["ano_anual"]) < len(anos) - 1
            else:
                pode_voltar = pode_avancar = True
            estreito = not layout_do_grafico(page.width)["cabecalho_em_linha"] and \
                (largura_util(page.width) or 10_000) < 420
            return ft.Row(
                alignment=ft.MainAxisAlignment.CENTER, spacing=8, tight=not estreito,
                controls=[
                    # RNF14 (6.9.1): nome no ícone, na mesma cor do botão também
                    # quando desabilitado (como a seta já aparecia na janela real).
                    ft.IconButton(icon=icone_com_nome(ft.Icons.CHEVRON_LEFT, "Período anterior",
                                                      cores.texto_principal),
                                  icon_color=cores.texto_principal,
                                  disabled=not pode_voltar, tooltip="Período anterior",
                                  on_click=lambda e: navegar(-1)),
                    # 6.13 (E4): o período numa pílula verde-clara, como em Início.
                    ft.Container(
                        width=None if estreito else 220, expand=estreito,
                        padding=ft.Padding(12, 9, 12, 9), border_radius=24,
                        bgcolor=cores.seletor_mes_fundo, alignment=ft.Alignment.CENTER,
                        # Estreita: só o texto, centralizado, quebrando linha se precisar (nunca cortado).
                        content=ft.Text(rotulo_periodo(modo, ano, mes), size=14, weight=ft.FontWeight.BOLD,
                                        color=cores.texto_principal, text_align=ft.TextAlign.CENTER) if estreito
                        else ft.Row(tight=True, spacing=8, controls=[
                            ft.Icon(ft.Icons.CALENDAR_MONTH_OUTLINED, size=18, color=cores.texto_principal),
                            ft.Text(rotulo_periodo(modo, ano, mes), size=15, weight=ft.FontWeight.BOLD,
                                    color=cores.texto_principal),
                        ]),
                    ),
                    ft.IconButton(icon=icone_com_nome(ft.Icons.CHEVRON_RIGHT, "Próximo período",
                                                      cores.texto_principal),
                                  icon_color=cores.texto_principal,
                                  disabled=not pode_avancar, tooltip="Próximo período",
                                  on_click=lambda e: navegar(1)),
                ],
            )

        def bloco_resumo(total, pago, pendentes=0):
            """
            6.13 (E4): cartão verde em degradê com Total do mês (ou do ano), Total pago,
            Pendente e a barra do pago. Mesmos números de antes (resumo_do_periodo); o
            Pendente é total - pago, a mesma definição do cartão de Início (RF12/5.16).
            Período só com valores pendentes: "Valor pendente" no total, como antes.
            """
            modo, ano, _ = periodo_atual()
            rotulo_total = "Total do ano" if modo == "anual" else "Total do mês"
            explicacao = (f"Valor total das contas cadastradas em {ano} (pagas, pendentes e atrasadas)."
                          if modo == "anual" else
                          "Todas as contas cadastradas neste mês (pagas, pendentes e atrasadas).")
            if pendentes:  # Sino 6.12 (Etapa 8, V7): contadas à parte, fora do total
                explicacao += f" {frase_valores_pendentes(pendentes)}, fora do total."
            layout = layout_do_grafico(page.width)
            fracao = 0 if not total else min(pago / total, 1)

            def bloco(icone, cor_icone, rotulo, valor, tamanho=22):
                return ft.Row(spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                    ft.Container(width=44, height=44, border_radius=22, alignment=ft.Alignment.CENTER,
                                 bgcolor=ft.Colors.with_opacity(0.22, cores.sombra_icone_resumo),
                                 content=ft.Icon(icone, size=24, color=cor_icone)),
                    ft.Column(expand=True, spacing=0, controls=[
                        ft.Text(rotulo, size=14, color=cores.texto_secundario_degrade),
                        ft.Text(valor, size=tamanho, weight=ft.FontWeight.BOLD, color=cores.texto_sobre_degrade),
                    ]),
                ])

            em_linha = layout["resumo_em_linha"]
            bloco_total = bloco(ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED, cores.texto_sobre_degrade, rotulo_total,
                                TEXTO_VALOR_PENDENTE if pendentes and not total else formatar_moeda(total),
                                22 if em_linha or layout["estreito"] else 26)
            bloco_pago = bloco(ft.Icons.CHECK_CIRCLE_OUTLINE, cores.pago_sobre_degrade, "Total pago",
                               formatar_moeda(pago), 18 if em_linha else 22)
            bloco_pendente = bloco(ft.Icons.SCHEDULE, cores.pendente_sobre_degrade, "Pendente",
                                   formatar_moeda(total - pago), 18 if em_linha else 22)
            progresso = ft.Column(spacing=6, controls=[
                ft.Row(spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                    ft.ProgressBar(value=fracao, expand=True, height=10, border_radius=5,
                                   color=cores.pago_sobre_degrade,
                                   bgcolor=ft.Colors.with_opacity(0.25, cores.sombra_icone_resumo)),
                    ft.Text(formatar_percentual(percentual_de(pago, total)), size=13, weight=ft.FontWeight.BOLD,
                            color=cores.texto_sobre_degrade),
                ]),
                ft.Text(f"{formatar_moeda(pago)} de {formatar_moeda(total)} pagos", size=13,
                        color=cores.texto_secundario_degrade),
            ])
            nota = ft.Text(explicacao, size=12, color=cores.texto_secundario_degrade, data="explicacao_total")
            if em_linha:
                for c, e in ((bloco_total, 4), (bloco_pago, 3), (bloco_pendente, 3), (progresso, 3)):
                    c.expand = e
                divisor = lambda: ft.Container(width=1, height=48,  # noqa: E731
                                               bgcolor=ft.Colors.with_opacity(0.28, cores.decoracao_sobre_degrade))
                conteudo = ft.Column(spacing=10, controls=[
                    ft.Row(spacing=18, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                           controls=[bloco_total, divisor(), bloco_pago, divisor(), bloco_pendente, progresso]),
                    nota,
                ])
            else:
                conteudo = ft.Column(spacing=14, controls=[bloco_total, bloco_pago, bloco_pendente, progresso, nota])
            return cartao_degrade(conteudo, data="resumo_do_grafico", padding=20)

        def grafico_barras(pontos, estreito=False, larga=False):
            """pontos: [(rótulo, valor, destaque, texto)] -- texto do valor logo acima de cada barra
            (Sino 6.12, V7: "Valor pendente" ou a contagem das pendentes, nunca "R$ 0,00" por elas)."""
            maior = max((valor for _, valor, _, _ in pontos), default=0) or 1
            grupos = [
                fch.BarChartGroup(x=i, rods=[fch.BarChartRod(
                    from_y=0, to_y=valor, width=26 if estreito else (56 if larga else 46),
                    color=cores.grafico_barra_destaque if destaque else cores.grafico_barra,
                    border_radius=ft.BorderRadius.only(top_left=6, top_right=6),
                    selected=True,  # rótulo fixo acima da barra (gráfico não interativo)
                    tooltip=fch.BarChartRodTooltip(
                        text=texto,
                        text_style=ft.TextStyle(
                            size=9 if estreito else 13, weight=ft.FontWeight.BOLD,
                            color=cores.grafico_barra_destaque if destaque else cores.texto_secundario),
                    ),
                )])
                for i, (_, valor, destaque, texto) in enumerate(pontos)
            ]
            return fch.BarChart(
                groups=grupos, height=260 if larga else 230, interactive=False,
                min_y=0, max_y=maior * 1.3,
                group_alignment=ft.MainAxisAlignment.SPACE_AROUND,
                tooltip=fch.BarChartTooltip(bgcolor=ft.Colors.TRANSPARENT, padding=0, margin=4),
                bottom_axis=fch.ChartAxis(label_size=30, labels=[
                    fch.ChartAxisLabel(value=i, label=ft.Text(
                        rotulo, size=14,
                        weight=ft.FontWeight.BOLD if destaque else None,
                        color=cores.grafico_barra_destaque if destaque else cores.texto_principal))
                    for i, (rotulo, _, destaque, _) in enumerate(pontos)
                ]),
                left_axis=fch.ChartAxis(show_labels=False),
                right_axis=fch.ChartAxis(show_labels=False),
                top_axis=fch.ChartAxis(show_labels=False),
                horizontal_grid_lines=fch.ChartGridLines(interval=maior * 1.3, color=cores.divisor, width=1),
            )

        def bloco_evolucao():
            modo, ano, mes = periodo_atual()
            if estado["perspectiva"] == "anual":
                subtitulo = "Total das contas cadastradas por ano"
                ano_destacado = ano
                pendentes = database.pendentes_por_ano(usuario_atual["id"])
                pontos = [(str(a), total, a == ano_destacado, texto_valor_do_periodo(total, pendentes.get(a, 0)))
                          for a, total in database.totais_por_ano(usuario_atual["id"])]
            else:
                subtitulo = "Total de contas cadastradas nos últimos 6 meses"
                fim = (ano, 12) if modo == "anual" else (ano, mes)
                meses = janela_seis_meses(*fim)
                intervalo = (f"{meses[0][0]:04d}-{meses[0][1]:02d}", f"{meses[-1][0]:04d}-{meses[-1][1]:02d}")
                totais = database.totais_por_mes(usuario_atual["id"], *intervalo)
                pendentes = database.pendentes_por_mes(usuario_atual["id"], *intervalo)
                pontos = [(MESES_ABREVIADOS[m - 1], totais.get(f"{a:04d}-{m:02d}", 0.0),
                           modo == "mensal" and (a, m) == (ano, mes),
                           texto_valor_do_periodo(totais.get(f"{a:04d}-{m:02d}", 0.0),
                                                  pendentes.get(f"{a:04d}-{m:02d}", 0)))
                          for a, m in meses]
            cabecalho = ft.ResponsiveRow(vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                ft.Column(col={"xs": 12, "sm": 7}, spacing=2, controls=[
                    ft.Text("Evolução dos gastos", size=20, weight=ft.FontWeight.BOLD, color=cores.texto_principal),
                    ft.Text(subtitulo, size=14, color=cores.texto_secundario),
                ]),
                ft.Row(col={"xs": 12, "sm": 5}, alignment=ft.MainAxisAlignment.END, controls=[
                    alternador((("seis_meses", "6 meses"), ("anual", "Anual")), estado["perspectiva"],
                               escolher_perspectiva),
                ]),
            ])
            # GR02 (27/11/2026): em largura total, colunas e área um pouco maiores quando há espaço.
            layout = layout_do_grafico(page.width)
            conteudo = (grafico_barras(pontos, layout["estreito"], layout["evolucao_larga"]) if pontos else
                        ft.Text("Ainda não há dados para exibir.", size=13, color=cores.texto_secundario))
            return cartao(ft.Column(spacing=16, controls=[cabecalho, conteudo]))

        def marcador_da_categoria(item, tamanho=30):
            """Ícone da categoria na cor de exibição (a mesma da fatia); "Sem categoria", só a cor."""
            sem_categoria = item["categoria_id"] is None
            return ft.Container(width=tamanho, height=tamanho, border_radius=tamanho / 2, bgcolor=item["cor_exibicao"],
                                alignment=ft.Alignment.CENTER,
                                content=None if sem_categoria or not item["icone"]
                                else ft.Text(item["icone"], size=tamanho / 2))

        def linha_da_categoria(item, total, maior, estreito=False):
            """
            GR01 (27/11/2026): uma categoria da lista comparativa -- ícone, nome inteiro (quebra linha, nunca
            cortado), valor, percentual do TOTAL do período e a barra horizontal na cor da categoria, na escala
            comum (o maior valor do período = barra cheia). Os textos são os de antes (texto_valor_do_periodo,
            formatar_percentual); nada é recalculado do gráfico.
            """
            sem_categoria = item["categoria_id"] is None
            valor_texto = texto_valor_do_periodo(item["total"], item.get("pendentes", 0))
            percentual_texto = percentual_da_categoria(item["total"], total)
            barra = ft.ProgressBar(value=fracao_da_barra(item["total"], maior), height=8, border_radius=4,
                                   color=item["cor_exibicao"], bgcolor=cores.grafico_comparacao_fundo,
                                   data=("barra_da_categoria", item["categoria_id"]))
            nome = ft.Text(item["nome"], size=14, expand=True,
                           color=cores.texto_sem_categoria if sem_categoria else cores.texto_principal)
            valor = ft.Text(valor_texto, size=14, text_align=ft.TextAlign.RIGHT, color=cores.texto_principal)
            percentual = ft.Text(percentual_texto, size=14, width=56, text_align=ft.TextAlign.RIGHT,
                                 weight=ft.FontWeight.BOLD, color=cores.texto_principal)
            if estreito:
                # Cartão estreito: ícone e nome na primeira linha (o nome sem quebrar no meio da palavra); valor
                # e percentual embaixo, com a largura toda (valores elevados sem quebra em 320 px); a barra na
                # largura toda -- a mesma trilha em todas as linhas: a escala comum se mantém.
                valor.expand = True
                return ft.Container(
                    padding=ft.Padding(0, 8, GRAFICO_FOLGA_DA_BARRA_DE_ROLAGEM, 8),
                    data=("linha_categoria", item["categoria_id"]),
                    content=ft.Column(spacing=6, controls=[
                        ft.Row(spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                               controls=[marcador_da_categoria(item, 26), nome]),
                        ft.Row(spacing=10, vertical_alignment=ft.CrossAxisAlignment.START,
                               controls=[valor, percentual]),
                        barra,
                    ]),
                )
            return ft.Container(
                padding=ft.Padding(0, 7, GRAFICO_FOLGA_DA_BARRA_DE_ROLAGEM, 7),
                data=("linha_categoria", item["categoria_id"]),
                content=ft.Row(spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                    marcador_da_categoria(item),
                    ft.Column(expand=True, spacing=6, controls=[
                        ft.Row(spacing=10, vertical_alignment=ft.CrossAxisAlignment.START,
                               controls=[nome, valor, percentual]),
                        barra,
                    ]),
                ]),
            )

        def bloco_categorias(total, distribuicao, pendentes=0):
            """
            GR01-GR04 (27/11/2026): "Gastos por categoria" unificado -- a rosca (com o total no centro e a dica
            das fatias) e a lista comparativa de TODAS as categorias do período, com barras horizontais, numa
            área de altura controlada e rolagem própria. Substitui a legenda compacta ("Outras" e "Ver todas")
            e o antigo "Comparativo por categoria". `distribuicao`: distribuicao_por_categoria do período.
            """
            modo, ano, mes = periodo_atual()
            quantidade = len(distribuicao)
            layout = layout_do_grafico(page.width)
            titulo = ft.Row(spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                ft.Container(width=44, height=44, border_radius=22, alignment=ft.Alignment.CENTER,
                             bgcolor=ft.Colors.with_opacity(0.14, cores.grafico_total_icone),
                             content=ft.Icon(ft.Icons.DONUT_LARGE, size=24, color=cores.grafico_total_icone)),
                ft.Column(expand=True, spacing=2, controls=[
                    ft.Text("Gastos por categoria", size=19, weight=ft.FontWeight.BOLD, color=cores.texto_principal),
                    ft.Text("Distribuição e comparação do total do ano" if modo == "anual"
                            else "Distribuição e comparação do total do mês",
                            size=13, color=cores.texto_secundario),
                ]),
                *([ft.Container(bgcolor=cores.seletor_mes_fundo, border_radius=14, padding=ft.Padding(12, 5, 12, 5),
                                data="quantidade_de_categorias",
                                content=ft.Text(f"{quantidade} categoria{'s' if quantidade != 1 else ''}", size=12,
                                                weight=ft.FontWeight.BOLD, color=cores.texto_principal))]
                  if total else []),
            ])
            if layout["estreito"] and total:   # o selo desce para baixo do título (o título não quebra letra a letra)
                selo = titulo.controls.pop()
                titulo = ft.Column(spacing=10, controls=[titulo, ft.Row(controls=[selo])])
            if not total:
                # Sino 6.12 (Etapa 8, V7): período só com valores pendentes mostra esse estado.
                return cartao(ft.Column(spacing=16, data="gastos_por_categoria", controls=[
                    titulo,
                    ft.Text(f"{frase_valores_pendentes(pendentes)}: a distribuição aparece quando os valores "
                            "forem informados." if pendentes else "Ainda não há dados para exibir neste período.",
                            size=14, color=cores.texto_secundario),
                ]))
            tamanho = layout["tamanho_rosca"]
            maior = max((item["total"] for item in distribuicao), default=0)

            # Uma fatia por categoria com valor, na ordem e nas cores da lista (sem títulos nas fatias).
            com_fatia = [item for item in distribuicao if item["total"]]   # Sino 6.12: pendentes não têm fatia
            secoes = [fch.PieChartSection(value=item["total"], color=item["cor_exibicao"], radius=tamanho * 0.2,
                                          title="") for item in com_fatia]

            # ---- GR03: dica da fatia sob o cursor (ou tocada), perto do ponteiro e dentro do cartão.
            nome_da_dica = ft.Text("", size=13, weight=ft.FontWeight.BOLD, color=cores.texto_principal, expand=True)
            cor_da_dica = ft.Container(width=12, height=12, border_radius=6, margin=ft.Margin(0, 3, 0, 0))
            valor_da_dica = ft.Text("", size=13, color=cores.texto_principal)
            dica = ft.Container(
                width=GRAFICO_DICA_LARGURA, padding=ft.Padding(12, 10, 12, 10), border_radius=10,
                bgcolor=cores.fundo_dialogo,
                border=ft.Border.all(1, cores.borda_suave),
                shadow=ft.BoxShadow(blur_radius=10, spread_radius=0, offset=ft.Offset(0, 2),
                                    color=ft.Colors.with_opacity(0.25, cores.sombra_icone_resumo)),
                content=ft.Column(tight=True, spacing=4, controls=[
                    ft.Row(spacing=8, vertical_alignment=ft.CrossAxisAlignment.START,
                           controls=[cor_da_dica, nome_da_dica]),
                    valor_da_dica,
                ]),
            )
            # A caixa posicionada na camada; deixa passar o ponteiro (não interfere na rosca nem na lista).
            caixa_da_dica = ft.TransparentPointer(visible=False, left=0, top=0, data="dica_da_fatia", content=dica)
            # Área (em coordenadas da camada da dica) e posição da rosca nela; ajustadas pela medição real.
            geometria = {"largura": None, "altura": None}

            def origem_da_rosca():
                largura = geometria["largura"] or tamanho
                altura = geometria["altura"] or tamanho
                if layout["legenda_ao_lado"]:
                    return 0.0, max(0.0, (altura - tamanho) / 2)   # rosca à esquerda, centrada na vertical
                return max(0.0, (largura - tamanho) / 2), 0.0      # rosca centrada, no alto

            def area_da_dica():
                largura = geometria["largura"] or tamanho
                altura = geometria["altura"] or tamanho
                return 0.0, 0.0, float(largura), float(altura)

            def mostrar_dica(indice, x, y):
                item = com_fatia[indice]
                nome_da_dica.value = item["nome"]
                cor_da_dica.bgcolor = item["cor_exibicao"]
                valor_da_dica.value = (f"{formatar_moeda(item['total'])} · "
                                       f"{percentual_da_categoria(item['total'], total)}")
                dx, dy = origem_da_rosca()
                caixa_da_dica.left, caixa_da_dica.top = posicao_da_dica(x + dx, y + dy, GRAFICO_DICA_LARGURA,
                                                      altura_estimada_da_dica(item["nome"]), area_da_dica())
                caixa_da_dica.data = ("dica_da_fatia", item["categoria_id"])
                caixa_da_dica.visible = True

            def ao_interagir_com_a_rosca(e):
                # Passar o mouse (desktop) ou tocar (toque): mostra; sair da rosca, o furo central ou fora
                # das fatias: esconde. Só a dica muda; a rosca não é redesenhada.
                saiu = e.type in (fch.ChartEventType.POINTER_EXIT, fch.ChartEventType.TAP_CANCEL)
                indice = e.section_index
                visivel_antes = caixa_da_dica.visible
                if saiu or indice is None or not 0 <= indice < len(com_fatia) or e.local_x is None:
                    caixa_da_dica.visible = False
                    if not visivel_antes:
                        return
                else:
                    mostrar_dica(indice, e.local_x, e.local_y)
                page.update()

            rosca = ft.Stack(width=tamanho, height=tamanho, data="rosca_do_grafico", controls=[
                fch.PieChart(width=tamanho, height=tamanho, sections=secoes, center_space_radius=tamanho * 0.28,
                             sections_space=2, start_degree_offset=-90, on_event=ao_interagir_com_a_rosca),
                ft.TransparentPointer(content=ft.Container(
                    width=tamanho, height=tamanho, alignment=ft.Alignment.CENTER, content=ft.Column(
                        tight=True, spacing=2, horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                            ft.Text("Total do ano" if modo == "anual" else "Total do mês", size=12,
                                    color=cores.texto_secundario),
                            # Rosca pequena (janela estreita): o total um pouco menor, para caber no furo.
                            ft.Text(formatar_moeda(total), size=16 if tamanho >= 220 else 14,
                                    weight=ft.FontWeight.BOLD, color=cores.texto_principal),
                        ]))),
            ])

            # ---- GR04: lista com altura controlada e rolagem própria (barra visível e arrastável, roda do
            # mouse e toque). Só a lista desliza; a rosca fica parada.
            linhas = [linha_da_categoria(item, total, maior, layout["estreito"]) for item in distribuicao]
            altura_lista = altura_da_lista_de_categorias(quantidade, layout["estreito"])
            lista = ft.Column(
                data="lista_de_categorias", spacing=0, controls=linhas,
                scroll=ft.Scrollbar(thumb_visibility=True, interactive=True, thickness=8, radius=4),
            )
            area_lista = ft.Container(data="area_da_lista_de_categorias", height=altura_lista, content=lista)

            if layout["legenda_ao_lado"]:
                area_lista.expand = True
                disposicao = ft.Row(spacing=GRAFICO_ESPACO_ROSCA_LISTA,
                                    vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[rosca, area_lista])
            else:
                disposicao = ft.Column(spacing=14, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, controls=[
                    ft.Row(alignment=ft.MainAxisAlignment.CENTER, controls=[rosca]), area_lista])

            def ao_medir(e):
                # Largura real da camada e, ao lado, a altura da linha (centro vertical da rosca).
                geometria["largura"] = e.width
                geometria["altura"] = e.height if layout["legenda_ao_lado"] else tamanho
            # A dica fica numa camada por cima da rosca e da lista (pintada por último), nunca sob o cursor.
            camada = ft.Stack(data="camada_da_dica", controls=[disposicao, caixa_da_dica],
                              on_size_change=ao_medir)
            periodo = str(ano) if modo == "anual" else f"{MESES_PT[mes - 1].lower()} de {ano}"
            nota = ft.Container(
                bgcolor=cores.grafico_comparacao_fundo, border_radius=10, padding=10,
                content=ft.Row(spacing=8, controls=[
                    ft.Icon(ft.Icons.INFO_OUTLINE, size=16, color=cores.texto_secundario),
                    ft.Text(f"Apenas categorias com contas em {periodo} são exibidas. Contas sem categoria "
                            "são agrupadas como “Sem categoria”. Percentuais sobre o total do período; as barras "
                            "comparam cada categoria com a de maior valor.",
                            size=12, color=cores.texto_secundario, expand=True),
                ]),
            )
            return cartao(ft.Column(spacing=16, data="gastos_por_categoria", controls=[titulo, camada, nota]))

        def bloco_comparacao(total):
            modo, ano, mes = periodo_atual()
            if modo == "anual":
                anterior_rotulo = str(ano - 1)
                total_anterior, _ = database.resumo_do_periodo(usuario_atual["id"], *intervalo_do_periodo("anual", ano - 1))
                sujeito = "O total do ano"
            else:
                a, m = mes_anterior(ano, mes)
                anterior_rotulo = MESES_PT[m - 1].lower()
                total_anterior, _ = database.resumo_do_periodo(usuario_atual["id"], *intervalo_do_periodo("mensal", a, m))
                sujeito = "O total do mês"
            comparacao = comparacao_com_anterior(total, total_anterior)
            frase = {"aumento": f"{sujeito} aumentou em", "reducao": f"{sujeito} diminuiu em",
                     "igual": f"{sujeito} não mudou", "sem_base": f"Sem gastos em {anterior_rotulo}",
                     "sem_gastos": "Nenhuma conta nos dois períodos"}[comparacao["tipo"]]
            cor = {"aumento": cores.variacao_aumento, "reducao": cores.variacao_reducao}.get(
                comparacao["tipo"], cores.texto_principal)
            seta = {"aumento": ft.Icons.TRENDING_UP, "reducao": ft.Icons.TRENDING_DOWN}.get(comparacao["tipo"],
                                                                                         ft.Icons.TRENDING_FLAT)
            destaque = ft.Row(tight=True, spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                ft.Text(comparacao["destaque"], size=24 if comparacao["tipo"] in ("aumento", "reducao") else 16,
                        weight=ft.FontWeight.BOLD, color=cor),
                *([ft.Icon(seta, size=26, color=cor)] if comparacao["tipo"] in ("aumento", "reducao") else []),
            ])
            complemento = (ft.Text(f"({comparacao['complemento']})", size=14, color=cor)
                           if comparacao["complemento"] else None)
            titulo = ft.Row(spacing=14, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                circulo_icone(seta, cor if comparacao["tipo"] in ("aumento", "reducao") else cores.texto_secundario,
                              tamanho=46),
                ft.Column(expand=True, spacing=2, controls=[
                    ft.Text(f"Comparado a {anterior_rotulo}", size=17, weight=ft.FontWeight.BOLD,
                            color=cores.texto_principal),
                    ft.Text(frase, size=14, color=cores.texto_secundario),
                ]),
            ])
            # 6.13 (E4): faixa horizontal compacta em janela larga (título | variação |
            # complemento); em janela estreita, um embaixo do outro. Mesmos textos.
            if layout_do_grafico(page.width)["resumo_em_linha"]:
                titulo.expand = 4
                divisor = lambda: ft.Container(width=1, height=40, bgcolor=cores.divisor)  # noqa: E731
                conteudo = ft.Row(spacing=18, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                    titulo, divisor(), ft.Container(expand=3, alignment=ft.Alignment.CENTER, content=destaque),
                    *([divisor(), ft.Container(expand=3, content=complemento)] if complemento else []),
                ])
            else:
                conteudo = ft.Column(spacing=8, controls=[titulo, destaque, *([complemento] if complemento else [])])
            return cartao(bgcolor=cores.grafico_comparacao_fundo, borda=cores.grafico_comparacao_fundo, padding=16,
                          conteudo=ft.Container(data="comparacao_com_anterior", content=conteudo))

        def atualizar():
            modo, ano, mes = periodo_atual()
            inicio, fim = intervalo_do_periodo(modo, ano, mes)
            total, pago = database.resumo_do_periodo(usuario_atual["id"], inicio, fim)
            # Sino 6.12 (Etapa 8, V7): contas com valor pendente, contadas à parte.
            pendentes = database.pendentes_do_periodo(usuario_atual["id"], inicio, fim)
            # Rosca e lista comparativa (GR01) com os mesmos dados, ordem e cores.
            distribuicao = distribuicao_por_categoria(
                database.gastos_por_categoria(usuario_atual["id"], inicio, fim),
                database.cores_de_exibicao(database.listar_categorias(usuario_atual["id"])),
                cores.sem_categoria,
            ) if total else []
            pendentes_por_categoria = database.pendentes_por_categoria(usuario_atual["id"], inicio, fim)
            for item in distribuicao:
                item["pendentes"] = pendentes_por_categoria.get(item["categoria_id"], 0)
            # 6.13 (E4): cabeçalho com Mensal/Anual e o período; resumo em degradê; comparação com o
            # período anterior numa faixa compacta. GR01/GR02 (27/11/2026): "Gastos por categoria"
            # (rosca + lista comparativa) e, logo abaixo, "Evolução dos gastos", ambos em largura total.
            layout = layout_do_grafico(page.width)
            controles_do_periodo = [
                alternador((("mensal", "Mensal"), ("anual", "Anual")), estado["modo"], escolher_modo),
                bloco_navegacao(),
            ]
            cabecalho.content = (
                ft.Row(spacing=16, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                       controls=[titulo_da_tela, *controles_do_periodo]) if layout["cabecalho_em_linha"] else
                ft.Column(spacing=14, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, controls=[
                    titulo_da_tela,
                    ft.Row(alignment=ft.MainAxisAlignment.CENTER, controls=[controles_do_periodo[0]]),
                    controles_do_periodo[1],
                ]))
            corpo.controls = [
                bloco_resumo(total, pago, pendentes),
                bloco_categorias(total, distribuicao, pendentes),
                bloco_evolucao(),
                bloco_comparacao(total),
            ]
            if not total and not pendentes:
                corpo.controls.insert(0, ft.Text("Ainda não há dados para exibir neste período.", size=14,
                                                 color=cores.texto_secundario, text_align=ft.TextAlign.CENTER))
            layout_desenhado["valor"] = layout
            page.update()

        titulo_da_tela = ft.Row(spacing=14, expand=True, vertical_alignment=ft.CrossAxisAlignment.START, controls=[
            ft.Icon(ft.Icons.BAR_CHART, size=40, color=cores.grafico_barra_destaque),
            ft.Column(expand=True, spacing=2, controls=[
                ft.Text("Gráfico", size=28, weight=ft.FontWeight.BOLD, color=cores.texto_principal),
                ft.Text("Veja um resumo dos seus gastos e para onde seu dinheiro está indo.", size=14,
                        color=cores.texto_secundario),
            ]),
        ])
        cabecalho = ft.Container(data="cabecalho_do_grafico")
        conteudo = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, controls=[
            ft.Container(padding=ft.Padding(20, 32, 20, 24), content=ft.Column(
                data="tela_grafico", spacing=16, controls=[cabecalho, corpo])),
        ])
        raiz = ft.Column(expand=True, controls=[conteudo, barra_navegacao("grafico")])
        layout_desenhado = {"valor": None}

        def ao_redimensionar(e):
            # Redesenha só se a disposição mudar (layout_do_grafico) e só enquanto o
            # Gráfico estiver na tela.
            if raiz not in page.controls:
                return
            if layout_do_grafico(page.width) != layout_desenhado["valor"]:
                atualizar()

        page.on_resize = ao_redimensionar
        page.add(raiz)
        atualizar()

    def mostrar_tela_categorias():
        encerrar_operacoes()  # sai de qualquer operação com código em andamento
        page.controls.clear()
        page.padding = 0

        lista = ft.ListView(expand=True, spacing=10, padding=ft.Padding(16, 4, 16, 16))

        def atualizar_lista():
            lista.controls.clear()
            # AV02 (27/11/2026): "Cartão de crédito", "Compras à vista" e as demais em ordem alfabética.
            categorias = database.ordenar_categorias_da_tela(database.listar_categorias(usuario_atual["id"]))

            if not categorias:
                lista.controls.append(
                    ft.Container(
                        content=ft.Text("Nenhuma categoria ainda. Use “Nova categoria” para criar.",
                                         color=cores.texto_secundario, size=13),
                        padding=16,
                    )
                )
            else:
                for cat in categorias:
                    lista.controls.append(linha_categoria(cat))
            page.update()

        def botao_da_categoria(icone, nome, cor, fundo, ao_clicar, tooltip=None):
            # 6.13 (E3): os mesmos três botões, em quadrados suaves (protótipo aprovado),
            # com 40 x 40 e contorno no foco; nome acessível com o da categoria (RNF14).
            return ft.IconButton(
                icon=icone_com_nome(icone, nome, cor, 20), icon_size=20, icon_color=cor,
                width=40, height=40, tooltip=tooltip,
                style=ft.ButtonStyle(bgcolor=fundo, shape=ft.RoundedRectangleBorder(radius=10),
                                     padding=0, side=foco_visivel()),
                on_click=ao_clicar,
            )

        def linha_categoria(cat):
            # RNF14 (6.9.1): nomes com o da categoria, refeitos por atualizar_lista()
            # quando ela é renomeada.
            # E2 (D03): categoria padrão das supercontas -- sem "+", editar e excluir (não é oferecida
            # para contas e não pode ser alterada); só um cadeado com a explicação.
            acoes = ft.Row(spacing=8, tight=True, data="categoria_padrao", controls=[
                ft.Container(width=40, height=40, alignment=ft.Alignment.CENTER,
                             tooltip="Categoria padrão das supercontas: não pode ser editada nem excluída.",
                             content=icone_com_nome(ft.Icons.LOCK_OUTLINE,
                                                    f"{cat['nome']}: categoria padrão das supercontas, "
                                                    "não pode ser editada nem excluída",
                                                    cores.texto_secundario, 20)),
            ]) if cat.get("padrao") else ft.Row(spacing=8, tight=True, controls=[
                botao_da_categoria(ft.Icons.ADD, f"Nova conta na categoria {cat['nome']}", cores.acao_primaria,
                                   cores.acao_suave_fundo,
                                   lambda e, c=cat: mostrar_tela_nova_conta(categoria_pre_selecionada=c["id"]),
                                   tooltip="Nova conta nesta categoria"),
                botao_da_categoria(ft.Icons.EDIT, f"Editar categoria {cat['nome']}", cores.texto_secundario,
                                   cores.edicao_suave_fundo,
                                   lambda e, c=cat: abrir_dialogo_categoria(
                                       c, ao_salvar=lambda categoria_id: atualizar_lista())),
                botao_da_categoria(ft.Icons.DELETE, f"Excluir categoria {cat['nome']}", cores.acao_destrutiva,
                                   cores.exclusao_suave_fundo, lambda e, c=cat: confirmar_exclusao(c)),
            ])
            # Nome inteiro, quebrando entre palavras (nunca cortado nem com reticências).
            nome = ft.Text(cat["nome"], size=16, weight=ft.FontWeight.BOLD, color=cores.texto_principal, expand=True)
            identificacao = ft.Row(spacing=14, expand=True, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                   controls=[avatar_categoria(cat, 44), nome])
            em_linha = categoria_em_linha(page.width)
            return ft.Container(
                bgcolor=cores.fundo_card, border_radius=14, padding=ft.Padding(14, 10, 12, 10),
                border=ft.Border.all(1, cores.borda_suave),
                data="linha_categoria" if em_linha else "linha_categoria_empilhada",
                content=(ft.Row(spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                controls=[identificacao, acoes]) if em_linha
                         else ft.Column(spacing=8, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, controls=[
                             identificacao, ft.Row(alignment=ft.MainAxisAlignment.END, controls=[acoes])])),
            )

        def mostrar_erro_exclusao_categoria(cat):
            dialogo_erro = ft.AlertDialog(
                modal=True,
                title=ft.Text("Não foi possível excluir", color=cores.texto_principal),
                content=ft.Text(f"Não foi possível excluir '{cat['nome']}'.", color=cores.texto_principal),
                actions=[
                    ft.Button(content="Entendi", bgcolor=cores.acao_primaria, color=cores.texto_sobre_acao,
                              on_click=lambda e: page.pop_dialog()),
                ],
                bgcolor=cores.fundo_dialogo,
            )
            page.show_dialog(dialogo_erro)

        def confirmar_exclusao(cat):
            def excluir(e):
                page.pop_dialog()
                try:
                    database.excluir_categoria(usuario_atual["id"], cat["id"])
                except Exception:
                    mostrar_erro_exclusao_categoria(cat)
                    return
                atualizar_lista()

            dialogo = ft.AlertDialog(
                modal=True,
                title=ft.Text("Excluir categoria", color=cores.texto_principal),
                content=ft.Text(
                    f"Excluir '{cat['nome']}'? As contas associadas não serão excluídas, "
                    "apenas ficarão sem categoria.",
                    color=cores.texto_principal,
                ),
                actions=[
                    ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                                  style=ft.ButtonStyle(color=cores.acao_primaria)),
                    ft.Button(content="Excluir", bgcolor=cores.acao_destrutiva, color=cores.texto_sobre_acao, on_click=excluir),
                ],
                bgcolor=cores.fundo_dialogo,
            )
            page.show_dialog(dialogo)

        def ao_clicar_nova_categoria(e):
            # Checagem de limite + abertura do formulário agora vivem no
            # helper compartilhado abrir_criacao_categoria (promovido para
            # main(), reaproveitado também por Nova Conta/Editar Conta).
            abrir_criacao_categoria(ao_salvar=lambda categoria_id: atualizar_lista())

        # 6.13 (E3): banner verde em degradê, com o ícone, o título, a explicação e o
        # botão "Nova categoria" (rótulo visível; mesma ação e mesmo limite de antes).
        botao_nova_categoria = ft.Button(
            content=ft.Row(tight=True, spacing=6, controls=[
                ft.Icon(ft.Icons.ADD, size=20, color=cores.nav_ativo),
                ft.Text("Nova categoria", size=14, weight=ft.FontWeight.BOLD, color=cores.nav_ativo),
            ]),
            data="nova_categoria", elevation=0, bgcolor=cores.nav_ativo_fundo, color=cores.nav_ativo,
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=12), padding=ft.Padding(14, 10, 16, 10),
                                 side=foco_visivel(cores.texto_sobre_degrade)),
            on_click=ao_clicar_nova_categoria,
        )
        titulo = ft.Row(spacing=14, expand=True, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
            ft.Container(width=52, height=52, border_radius=26, alignment=ft.Alignment.CENTER,
                         bgcolor=ft.Colors.with_opacity(0.14, cores.decoracao_sobre_degrade),
                         content=ft.Icon(ft.Icons.SELL_OUTLINED, size=26, color=cores.texto_sobre_degrade)),
            ft.Column(expand=True, spacing=2, controls=[
                ft.Text("Categorias", size=22, weight=ft.FontWeight.BOLD, color=cores.texto_sobre_degrade),
                ft.Text("Gerencie as categorias das suas contas", size=13, color=cores.texto_secundario_degrade),
            ]),
        ])
        conteudo_banner = ft.Container()

        def montar_banner():
            em_linha = (largura_util(page.width) or 10_000) >= LARGURA_UTIL_BANNER_EM_LINHA
            conteudo_banner.content = (
                ft.Row(spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[titulo, botao_nova_categoria])
                if em_linha else
                ft.Column(spacing=12, horizontal_alignment=ft.CrossAxisAlignment.START,
                          controls=[titulo, botao_nova_categoria]))
            conteudo_banner.data = ("banner_categorias", em_linha)

        montar_banner()
        cabecalho = ft.Container(padding=ft.Padding(16, 24, 16, 6),
                                 content=cartao_degrade(conteudo_banner, data="banner_categorias", padding=18))

        tela_categorias = ft.Column(
            expand=True,
            controls=[cabecalho, lista, barra_navegacao("categorias")],
        )
        page.add(tela_categorias)

        def ao_redimensionar_categorias(e):
            # P1: refaz as linhas (e o banner) quando muda a disposição, só com a tela aberta.
            if tela_categorias not in page.controls:
                return
            linhas = [c for c in lista.controls if getattr(c, "data", "") in ("linha_categoria",
                                                                               "linha_categoria_empilhada")]
            em_linha = (largura_util(page.width) or 10_000) >= LARGURA_UTIL_BANNER_EM_LINHA
            if (linhas and (linhas[0].data == "linha_categoria") != categoria_em_linha(page.width)) or \
                    conteudo_banner.data != ("banner_categorias", em_linha):
                montar_banner()
                atualizar_lista()

        page.on_resize = ao_redimensionar_categorias
        atualizar_lista()

    # ======================================================
    #  TELA AJUSTES (ERS v6.0, 8.7; RF35, RF38, RF40, RF41, RF42)
    # ======================================================
    def mostrar_tela_ajustes():
        """
        Protótipo 12: Conta (nome
        editável; e-mail com selo "Verificado" quando confirmado e Editar, que
        exige a senha atual e o código no novo endereço), Segurança (Alterar senha),
        Aparência (Claro | Escuro), Sobre e privacidade (Termos de Uso e
        Política de Privacidade), Sair da conta, com confirmação, e Excluir
        conta (Etapa 9), com aviso, senha atual e confirmação final.
        """
        encerrar_operacoes()  # sai de qualquer operação com código em andamento
        page.controls.clear()
        page.overlay.clear()
        page.padding = 0

        dados = database.obter_usuario(usuario_atual["id"]) or {}
        nome = dados.get("nome", usuario_atual["nome"] or "")
        email = dados.get("email", "")
        email_verificado = bool(dados.get("email_verificado"))

        # ---------------------------------------------------------- auxiliares
        def circulo_icone(icone):
            return ft.Container(
                width=52, height=52, border_radius=26, alignment=ft.Alignment.CENTER,
                bgcolor=ft.Colors.with_opacity(0.14, cores.acao_primaria),
                content=ft.Icon(icone, color=cores.acao_primaria, size=26),
            )

        def secao(icone, titulo, subtitulo, linhas):
            itens = []
            for linha in linhas:
                itens += [ft.Divider(height=1, color=cores.divisor), linha]
            return ft.Container(
                bgcolor=cores.fundo_card, border_radius=16, padding=16,
                border=ft.Border.all(1, cores.borda_suave),
                content=ft.Row(spacing=16, vertical_alignment=ft.CrossAxisAlignment.START, controls=[
                    circulo_icone(icone),
                    ft.Column(expand=True, spacing=8, controls=[
                        ft.Column(spacing=2, controls=[
                            ft.Text(titulo, size=18, weight=ft.FontWeight.BOLD, color=cores.texto_principal),
                            ft.Text(subtitulo, size=13, color=cores.texto_secundario),
                        ]),
                        *itens,
                    ]),
                ]),
            )

        def rotulo_e_valor(rotulo, valor, descricao=False):
            return ft.Column(expand=True, spacing=2, controls=[
                ft.Text(rotulo, size=14, weight=ft.FontWeight.BOLD, color=cores.texto_principal),
                ft.Text(valor, size=14 if not descricao else 13,
                        color=cores.texto_secundario if descricao else cores.texto_principal,
                        selectable=not descricao),
            ])

        def estilo_botao_texto():
            return ft.ButtonStyle(color=cores.texto_principal)

        # ---------------------------------------------------------- nome (RF35)
        def abrir_dialogo_nome(e=None):
            nome_atual = usuario_atual["nome"] or ""
            campo = ft.TextField(
                label="Nome", value=nome_atual, autofocus=True, width=320,
                color=cores.texto_principal, cursor_color=cores.acao_primaria,
                border_color=cores.borda_campo, focused_border_color=cores.acao_primaria,
                label_style=ft.TextStyle(color=cores.texto_secundario),
                counter_style=ft.TextStyle(color=cores.texto_secundario),
                helper_style=ft.TextStyle(color=cores.texto_secundario),
                error_style=ft.TextStyle(color=cores.texto_erro),
            )
            erro = ft.Text("", size=12, color=cores.texto_erro, visible=False)
            botao_salvar = ft.Button(content="Salvar")

            def nome_normalizado():
                return texto_para_limite("nome_usuario", campo.value)

            def atualizar_botao_salvar():
                habilitado = nome_normalizado() != nome_atual
                botao_salvar.disabled = not habilitado
                botao_salvar.bgcolor = cores.acao_primaria if habilitado else cores.botao_desabilitado_fundo
                botao_salvar.color = cores.texto_sobre_acao if habilitado else cores.botao_desabilitado_texto

            def mostrar_erro(mensagem):
                erro.value = mensagem
                erro.visible = True
                page.update()

            def ao_mudar(ev):
                erro.visible = False
                atualizar_botao_salvar()

            def salvar(ev):
                novo = nome_normalizado()
                if novo == nome_atual:
                    return
                if not novo:
                    mostrar_erro("O nome é obrigatório.")
                    return
                mensagem_limite = erro_de_limite("nome_usuario", novo, limites.LIMITE_NOME_USUARIO)
                if mensagem_limite:
                    mostrar_erro(mensagem_limite)
                    return
                try:
                    gravado = database.alterar_nome_usuario(usuario_atual["id"], novo)
                except ValueError as ex:  # nome vazio ou LimiteDeCaracteresError (5.23)
                    mostrar_erro(str(ex))
                    return
                except Exception:
                    traceback.print_exc()
                    mostrar_erro("Não foi possível salvar o nome. Tente novamente.")
                    return
                if gravado is None:
                    mostrar_erro("Não encontramos a sua conta. Saia e entre novamente.")
                    return
                usuario_atual["nome"] = gravado  # só o valor devolvido pelo banco
                page.pop_dialog()
                mostrar_tela_ajustes()

            botao_salvar.on_click = salvar
            # 5.46 (M5): contador do nome sempre oculto; limite, aviso e som mantidos.
            ligar_contador_de_limite(campo, "nome_usuario", limites.LIMITE_NOME_USUARIO, ao_mudar=ao_mudar,
                                     mostrar_contador=False)
            atualizar_botao_salvar()

            page.show_dialog(ft.AlertDialog(
                modal=True,
                title=ft.Text("Editar nome", color=cores.texto_principal),
                content=ft.Column(tight=True, spacing=8, controls=[campo, erro]),
                actions=[
                    ft.TextButton(content="Cancelar", style=estilo_botao_texto(),
                                  on_click=lambda ev: page.pop_dialog()),
                    botao_salvar,
                ],
                bgcolor=cores.fundo_dialogo,
            ))

        # ---------------------------------------------------------- senha (RF38)
        aviso_senha = ft.Row(visible=False, spacing=6, controls=[
            ft.Icon(ft.Icons.CHECK_CIRCLE, size=18, color=cores.acao_primaria),
            ft.Text("Senha alterada com sucesso.", size=13, color=cores.texto_principal),
        ])

        def abrir_dialogo_senha(e=None):
            """
            5.34: senha atual, nova senha e confirmação, ocultas e com opção de
            mostrar. As senhas nunca são transformadas (a atual pode ser antiga
            e conter espaços) e nunca aparecem em mensagens ou no terminal. Cada abertura cria campos
            novos; Cancelar e o sucesso também os esvaziam.
            """
            def campo_senha(rotulo, ajuda=None, autofocus=False):
                return ft.TextField(
                    label=rotulo, helper=ajuda, password=True, can_reveal_password=True,
                    autofocus=autofocus, width=320, color=cores.texto_principal,
                    **estilo_campo_texto(),
                )

            campo_atual = campo_senha("Senha atual", autofocus=True)
            campo_nova = campo_senha("Nova senha", ajuda=f"Mínimo de {database.SENHA_MINIMO} caracteres")
            campo_confirmacao = campo_senha("Confirmar nova senha")
            campos = (campo_atual, campo_nova, campo_confirmacao)
            erro = ft.Text("", size=12, color=cores.texto_erro, visible=False)
            botao_salvar = ft.Button(content="Salvar")

            def atualizar_botao_salvar():
                habilitado = all(c.value for c in campos)
                botao_salvar.disabled = not habilitado
                botao_salvar.bgcolor = cores.acao_primaria if habilitado else cores.botao_desabilitado_fundo
                botao_salvar.color = cores.texto_sobre_acao if habilitado else cores.botao_desabilitado_texto

            def ao_mudar(ev):
                erro.visible = False
                atualizar_botao_salvar()
                page.update()

            def mostrar_erro(mensagem):
                erro.value = mensagem
                erro.visible = True
                page.update()

            def descartar_campos():
                for campo in campos:
                    campo.value = ""

            def cancelar(ev):
                descartar_campos()
                page.pop_dialog()

            def salvar(ev):
                atual, nova, confirmacao = (c.value or "" for c in campos)
                if not (atual and nova and confirmacao):
                    return
                if nova != confirmacao:
                    mostrar_erro("A confirmação não confere com a nova senha.")
                    return
                mensagem_nova = erro_de_nova_senha(nova)
                if mensagem_nova:
                    mostrar_erro(mensagem_nova)
                    return
                try:
                    alterada = database.alterar_senha(usuario_atual["id"], atual, nova)
                except database.SenhaAtualIncorretaError as ex:
                    mostrar_erro(mensagem_de_senha_recusada(str(ex), atual))  # v7.0 5.42 (S1)
                    return
                except database.SenhaInvalidaError as ex:
                    mostrar_erro(str(ex))  # nova inválida ou igual à atual
                    return
                except Exception as ex:
                    # Só o tipo da falha vai para o terminal: nenhuma senha em logs.
                    print(f"Sino: falha ao alterar a senha ({type(ex).__name__}).", file=sys.stderr)
                    mostrar_erro("Não foi possível alterar a senha. Tente novamente.")
                    return
                if not alterada:
                    mostrar_erro("Não encontramos a sua conta. Saia e entre novamente.")
                    return
                descartar_campos()
                page.pop_dialog()
                aviso_senha.visible = True
                page.update()

            for campo in campos:
                campo.on_change = ao_mudar
            botao_salvar.on_click = salvar
            atualizar_botao_salvar()
            aviso_senha.visible = False

            page.show_dialog(ft.AlertDialog(
                modal=True,
                title=ft.Text("Alterar senha", color=cores.texto_principal),
                content=ft.Column(tight=True, spacing=8, controls=[*campos, erro]),
                actions=[
                    ft.TextButton(content="Cancelar", style=estilo_botao_texto(), on_click=cancelar),
                    botao_salvar,
                ],
                on_dismiss=lambda ev: descartar_campos(),
                bgcolor=cores.fundo_dialogo,
            ))

        # ---------------------------------------------------------- e-mail (RF36)
        aviso_email = ft.Row(visible=avisos_ajustes["email_alterado"], spacing=6, controls=[
            ft.Icon(ft.Icons.CHECK_CIRCLE, size=18, color=cores.acao_primaria),
            ft.Text("E-mail alterado com sucesso.", size=13, color=cores.texto_principal),
        ])
        avisos_ajustes["email_alterado"] = False

        def abrir_dialogo_email(e=None):
            """
            5.31/RF36: senha atual + novo e-mail -> código enviado ao novo
            endereço -> conclusão. O e-mail atual vale até a conclusão. A senha
            atual só é usada na conferência (sai do campo logo depois).
            """
            usuario_id = usuario_atual["id"]
            controle = novo_controle()
            estado = {"passo": 1, "pendencia": None, "novo": None, "ocupada": False, "contador": None}

            campo_atual = ft.TextField(label="Senha atual", password=True, can_reveal_password=True, autofocus=True,
                                       width=320, color=cores.texto_principal, **estilo_campo_texto())
            campo_novo = ft.TextField(label="Novo e-mail", hint_text="voce@email.com", width=320,
                                      color=cores.texto_principal, **estilo_campo_texto())
            campo_cod = novo_campo_codigo()
            campo_cod.width = 320
            campo_cod.visible = False
            explicacao = ft.Text("", size=13, color=cores.texto_secundario, visible=False, width=320)
            mensagem = ft.Text("", size=12, visible=False, width=320, color=cores.texto_sucesso)
            botao_principal = ft.Button(content="Enviar código")
            estilo_botao_primario(botao_principal, True)
            botao_reenviar = ft.TextButton(content=fluxos_codigo.TEXTO_REENVIAR, visible=False,
                                           data="reenviar_codigo", style=ft.ButtonStyle(color=cores.acao_primaria))
            botao_cancelar = ft.TextButton(content="Cancelar", style=estilo_botao_texto())

            def contador(servico):
                if estado["contador"] is None:
                    estado["contador"] = novo_contador_reenvio(
                        controle, servico, botao_reenviar,
                        travado=lambda: estado["ocupada"] or controle.gravacao_pendente is not None)
                return estado["contador"]

            def ocupar(texto, permitir_cancelar=True):
                estado["ocupada"] = True
                # B3: senha, novo e-mail e código capturados não mudam enquanto a ação roda.
                campo_atual.disabled = campo_novo.disabled = campo_cod.disabled = True
                estilo_botao_primario(botao_principal, False)
                botao_reenviar.disabled = True
                botao_cancelar.disabled = not permitir_cancelar
                mostrar_mensagem(mensagem, (texto, False))
                page.update()

            def liberar(conteudo=None):
                estado["ocupada"] = False
                campo_atual.disabled = campo_novo.disabled = False
                campo_cod.disabled = controle.gravacao_pendente is not None  # B1: nova tentativa sem código
                estilo_botao_primario(botao_principal, True)
                botao_reenviar.disabled = False
                if estado["contador"] is not None:
                    estado["contador"].mostrar()  # o reenvio só volta se não houver espera
                botao_cancelar.disabled = False
                mostrar_mensagem(mensagem, conteudo)
                mensagem.visible = conteudo is not None
                page.update()

            def ir_para_codigo(conteudo):
                estado["passo"] = 2
                campo_atual.visible = campo_novo.visible = False
                campo_cod.visible = botao_reenviar.visible = explicacao.visible = True
                explicacao.value = f"Digite o código de 6 dígitos enviado para {estado['novo']}."
                botao_principal.content = "Confirmar"
                liberar(conteudo)

            def modo_nova_tentativa(ativo):
                """B1: "Tentar novamente" repete só a gravação, sem o código."""
                campo_cod.disabled = ativo
                botao_reenviar.visible = not ativo
                botao_principal.content = "Tentar novamente" if ativo else "Confirmar"

            def cancelar(ev=None):
                if controle.em_gravacao:
                    return  # gravando: o resultado real será mostrado
                controle.encerrar()  # descarta também a gravação pendente (autorização)
                campo_atual.value = ""
                page.pop_dialog()

            async def pedir(servico, senha, novo):
                try:
                    pendencia = await controle.em_thread(database.conferir_senha_atual, usuario_id, senha)
                except database.SenhaAtualIncorretaError as ex:
                    if controle.ativo:
                        liberar((mensagem_de_senha_recusada(str(ex), senha), True))  # v7.0 5.42 (S1)
                    return
                except database.ContaNaoEncontradaError as ex:
                    if controle.ativo:
                        liberar((str(ex), True))
                    return
                except Exception as ex:
                    fluxos_codigo.registrar_falha("conferência da senha atual", ex)
                    if controle.ativo:
                        liberar((fluxos_codigo.MENSAGEM_FALHA_GENERICA, True))
                    return
                if not controle.ativo:
                    return
                campo_atual.value = ""  # a senha não fica guardada: a pendência tem só a impressão
                if novo.lower() == pendencia.email_original.lower():
                    liberar((str(database.MesmoEmailError()), True))
                    return
                if await controle.em_thread(database.email_em_uso, novo, usuario_id):
                    if controle.ativo:
                        liberar((str(database.EmailEmUsoError()), True))
                    return
                if not controle.ativo:
                    return
                operacao = servico.cliente.nova_operacao("alteracao_email", novo)
                controle.operacao = operacao
                estado["pendencia"], estado["novo"] = pendencia, novo
                resultado = await servico.cliente.pedir_codigo(operacao)
                if not controle.ativo:
                    return
                if type(resultado).__name__ == "CodigoSolicitado":
                    contador(servico)
                    ir_para_codigo(fluxos_codigo.mensagem_do_pedido(resultado, email=novo))
                    iniciar_contador(contador(servico), operacao)
                    return
                operacao.descartar()
                controle.operacao = None
                liberar(fluxos_codigo.mensagem_do_pedido(resultado))

            async def reenviar(servico):
                resultado = await servico.cliente.pedir_codigo(controle.operacao)
                if not controle.ativo:
                    return
                if type(resultado).__name__ == "CodigoSolicitado":
                    liberar((f"Enviamos um novo código para {estado['novo']}.", False))
                else:
                    liberar(fluxos_codigo.mensagem_do_pedido(resultado))  # inclusive a recusa "Aguarde"
                iniciar_contador(contador(servico), controle.operacao)

            async def confirmar(servico, codigo):
                resultado = await servico.cliente.validar_codigo(controle.operacao, codigo)
                if not controle.ativo:
                    return
                if type(resultado).__name__ != "AutorizacaoVerificada":
                    liberar(fluxos_codigo.mensagem_da_validacao(resultado))
                    return
                ocupar("Salvando…", permitir_cancelar=False)
                await concluir(controle.gravar_com_nova_tentativa(
                    database.alterar_email_verificado, resultado, estado["pendencia"], estado["novo"],
                    servico.relogio))

            async def tentar_novamente():
                ocupar("Salvando…", permitir_cancelar=False)
                await concluir(controle.repetir_gravacao(autorizacao_ja_usada))

            async def concluir(gravacao):
                """Primeira gravação ou nova tentativa (B1): mesma autorização, pendência e e-mail."""
                try:
                    await gravacao
                except (database.EmailEmUsoError, database.MesmoEmailError, database.EmailInvalidoError,
                        database.EmailAlteradoDuranteOperacaoError, database.SenhaAlteradaDuranteOperacaoError,
                        database.ContaNaoEncontradaError, database.AutorizacaoRecusadaError) as ex:
                    if controle.ativo:
                        modo_nova_tentativa(False)
                        liberar((str(ex), True))
                    return
                except Exception as ex:
                    fluxos_codigo.registrar_falha("alteração de e-mail", ex)
                    if controle.ativo:
                        if controle.gravacao_pendente is not None:
                            modo_nova_tentativa(True)
                            liberar((fluxos_codigo.MENSAGEM_NOVA_TENTATIVA, True))
                        else:
                            modo_nova_tentativa(False)
                            liberar((fluxos_codigo.MENSAGEM_FALHA_GENERICA, True))
                    return
                # Gravado: nunca apresentado como cancelado; só atualiza a tela
                # se ela ainda é deste usuário.
                if controle.ativo and usuario_atual["id"] == usuario_id:
                    controle.encerrar()
                    page.pop_dialog()
                    avisos_ajustes["email_alterado"] = True
                    mostrar_tela_ajustes()

            def clique_principal(ev):
                servico = obter_servico()
                if estado["passo"] == 1:
                    senha, novo_digitado = campo_atual.value or "", ler_email_digitado(campo_novo)  # v7.0 5.41
                    if not senha or not novo_digitado:
                        liberar(("Preencha a senha atual e o novo e-mail.", True))
                        return
                    novo, erro_email = validar_email_digitado(novo_digitado)
                    if erro_email:
                        liberar((erro_email, True))
                        return
                    if servico is None:
                        liberar((fluxos_codigo.MENSAGEM_NAO_CONFIGURADO, True))
                        return
                    if not controle.reservar():
                        return
                    ocupar("Enviando código…")
                    page.run_task(controle.executar, pedir, servico, senha, novo)
                elif controle.gravacao_pendente is not None:
                    if not controle.reservar():
                        return
                    page.run_task(controle.executar, tentar_novamente)
                else:
                    codigo = codigo_digitado(campo_cod)
                    if codigo is None:
                        liberar((fluxos_codigo.MENSAGEM_CODIGO_FORMATO, True))
                        return
                    if not controle.reservar():
                        return
                    ocupar("Confirmando…")
                    page.run_task(controle.executar, confirmar, servico, codigo)

            def clique_reenviar(ev):
                if controle.gravacao_pendente is not None or (
                        estado["contador"] is not None and estado["contador"].restante() > 0):
                    return  # nova tentativa (B1) ou ainda em espera: sem reenvio
                if not controle.reservar():
                    return
                ocupar("Enviando novo código…")
                page.run_task(controle.executar, reenviar, obter_servico())

            botao_principal.on_click = clique_principal
            botao_reenviar.on_click = clique_reenviar
            botao_cancelar.on_click = cancelar
            controle.ao_falhar = liberar
            aviso_email.visible = False

            page.show_dialog(ft.AlertDialog(
                modal=True,
                title=ft.Text("Alterar e-mail", color=cores.texto_principal),
                content=ft.Column(tight=True, spacing=8,
                                  controls=[*aviso_demonstracao(), campo_atual, campo_novo, explicacao,
                                            campo_cod, mensagem]),
                actions=[botao_cancelar, botao_reenviar, botao_principal],
                bgcolor=cores.fundo_dialogo,
            ))

        # ---------------------------------------------------------- tema (RF40)
        aviso_tema = ft.Text("", size=12, color=cores.texto_erro, visible=False)

        def escolher_tema(tema):
            if tema == cores.tema:
                return
            try:
                gravou = database.definir_tema(usuario_atual["id"], tema)
            except Exception:
                traceback.print_exc()
                gravou = False
            if not gravou:
                # Nada foi aplicado: a página continua no tema anterior.
                aviso_tema.value = "Não foi possível salvar o tema. O tema atual foi mantido."
                aviso_tema.visible = True
                page.update()
                return
            aplicar_tema(tema)
            mostrar_tela_ajustes()

        def opcao_tema(valor, rotulo, icone):
            selecionada = cores.tema == valor
            return ft.Container(
                data=f"tema_{valor}",
                padding=ft.Padding(14, 8, 16, 8),
                border_radius=10,
                border=ft.Border.all(2 if selecionada else 1,
                                     cores.acao_primaria if selecionada else cores.borda_campo),
                bgcolor=ft.Colors.with_opacity(0.12, cores.acao_primaria) if selecionada else None,
                on_click=lambda e: escolher_tema(valor),
                content=ft.Row(tight=True, spacing=8, controls=[
                    ft.Icon(ft.Icons.CHECK if selecionada else icone, size=18,
                            color=cores.acao_primaria if selecionada else cores.texto_secundario),
                    ft.Text(rotulo, size=14, color=cores.texto_principal,
                            weight=ft.FontWeight.BOLD if selecionada else ft.FontWeight.NORMAL),
                ]),
            )

        # ---------------------------------------------------------- sair (RF42)
        def confirmar_saida(e=None):
            page.show_dialog(ft.AlertDialog(
                modal=True,
                title=ft.Text("Sair da conta?", color=cores.texto_principal),
                content=ft.Text("Sua sessão será encerrada. Seus dados continuarão salvos no Sino.",
                                color=cores.texto_principal),
                actions=[
                    ft.TextButton(content="Cancelar", style=estilo_botao_texto(),
                                  on_click=lambda ev: page.pop_dialog()),
                    ft.Button(content="Sair", bgcolor=cores.acao_primaria, color=cores.texto_sobre_acao,
                              on_click=lambda ev: sessao.encerrar()),
                ],
                bgcolor=cores.fundo_dialogo,
            ))

        # ---------------------------------------------------------- excluir conta (RF43)
        def abrir_exclusao(e=None):
            """
            5.39: aviso (com as quantidades) -> senha atual -> confirmação
            final. Cancelar em qualquer passo não altera nada. A senha não
            fica guardada: a pendência tem só a impressão do hash, conferida
            de novo na transação da exclusão. Nenhuma senha em mensagens ou
            no terminal.
            """
            usuario_id = usuario_atual["id"]
            resumo = database.resumo_dados_do_usuario(usuario_id)

            def botao_cancelar(ao_cancelar=None):
                return ft.TextButton(content="Cancelar", style=estilo_botao_texto(),
                                     on_click=ao_cancelar or (lambda ev: page.pop_dialog()))

            def texto(valor):
                return ft.Text(valor, size=14, color=cores.texto_principal)

            if resumo is None:
                page.show_dialog(ft.AlertDialog(
                    modal=True,
                    title=ft.Text("Excluir conta", color=cores.texto_principal),
                    content=texto("Não encontramos a sua conta. Saia e entre novamente."),
                    actions=[botao_cancelar()],
                    bgcolor=cores.fundo_dialogo,
                ))
                return

            # ---- passo 1: aviso
            page.show_dialog(ft.AlertDialog(
                modal=True, data="exclusao_aviso",
                title=ft.Text("Excluir sua conta do Sino?", color=cores.texto_principal),
                content=ft.Column(tight=True, spacing=8, width=400, controls=[
                    texto("Sua conta de usuário e todos os dados ligados a ela serão apagados "
                          "permanentemente do banco de dados atual do Sino:"),
                    *[texto(f"• {linha}") for linha in linhas_dados_da_exclusao(resumo)],
                    texto("As contas incluem os meses futuros já gerados das recorrências."),
                    texto("Não é possível desfazer a exclusão. Cópias de segurança (backups) "
                          "já existentes não são apagadas."),
                ]),
                actions=[
                    botao_cancelar(),
                    ft.TextButton(content="Continuar", style=estilo_botao_texto(),
                                  on_click=lambda ev: pedir_senha()),
                ],
                bgcolor=cores.fundo_dialogo,
            ))

            # ---- passo 2: senha atual
            def pedir_senha():
                campo = ft.TextField(
                    label="Senha atual", password=True, can_reveal_password=True, autofocus=True,
                    width=320, color=cores.texto_principal, **estilo_campo_texto(),
                )
                erro = ft.Text("", size=12, color=cores.texto_erro, visible=False)
                botao_continuar = ft.Button(content="Continuar")

                def atualizar_botao():
                    habilitado = bool(campo.value)
                    botao_continuar.disabled = not habilitado
                    botao_continuar.bgcolor = cores.acao_primaria if habilitado else cores.botao_desabilitado_fundo
                    botao_continuar.color = cores.texto_sobre_acao if habilitado else cores.botao_desabilitado_texto

                def ao_mudar(ev):
                    erro.visible = False
                    atualizar_botao()
                    page.update()

                def mostrar_erro(mensagem):
                    erro.value = mensagem
                    erro.visible = True
                    page.update()

                def cancelar(ev):
                    campo.value = ""
                    page.pop_dialog()

                def continuar(ev):
                    senha = campo.value or ""
                    if not senha:
                        return
                    try:
                        pendencia = database.conferir_senha_para_exclusao(usuario_id, senha)
                    except database.SenhaAtualIncorretaError as ex:
                        mostrar_erro(mensagem_de_senha_recusada(str(ex), senha))  # v7.0 5.42 (S1)
                        return
                    except database.ContaNaoEncontradaError:
                        mostrar_erro("Não encontramos a sua conta. Saia e entre novamente.")
                        return
                    except Exception as ex:
                        print(f"Sino: falha ao conferir a senha ({type(ex).__name__}).", file=sys.stderr)
                        mostrar_erro("Não foi possível conferir a senha. Tente novamente.")
                        return
                    campo.value = ""
                    confirmar_exclusao(pendencia)

                campo.on_change = ao_mudar
                botao_continuar.on_click = continuar
                atualizar_botao()
                page.pop_dialog()
                page.show_dialog(ft.AlertDialog(
                    modal=True, data="exclusao_senha",
                    title=ft.Text("Confirme sua senha", color=cores.texto_principal),
                    content=ft.Column(tight=True, spacing=8, controls=[
                        texto("Para continuar, informe a senha atual da sua conta."), campo, erro,
                    ]),
                    actions=[botao_cancelar(cancelar), botao_continuar],
                    on_dismiss=lambda ev: setattr(campo, "value", ""),
                    bgcolor=cores.fundo_dialogo,
                ))

            # ---- passo 3: confirmação final
            def confirmar_exclusao(pendencia):
                erro = ft.Text("", size=12, color=cores.texto_erro, visible=False)
                botao_excluir = ft.Button(content="Excluir conta", icon=ft.Icons.DELETE_FOREVER,
                                          bgcolor=cores.acao_destrutiva, color=cores.texto_sobre_acao,
                                          icon_color=cores.texto_sobre_acao)

                def mostrar_erro(mensagem):
                    erro.value = mensagem
                    erro.visible = True
                    page.update()

                def excluir(ev):
                    if botao_excluir.disabled:
                        return  # recusa definitiva anterior: esta pendência não serve mais
                    try:
                        database.excluir_usuario(pendencia)
                    except (database.SenhaAlteradaDuranteOperacaoError, database.ContaNaoEncontradaError) as ex:
                        # Recusa definitiva: esta pendência não serve mais; só Cancelar.
                        botao_excluir.disabled = True
                        botao_excluir.bgcolor = cores.botao_desabilitado_fundo
                        botao_excluir.color = botao_excluir.icon_color = cores.botao_desabilitado_texto
                        mostrar_erro(str(ex))
                        return
                    except Exception as ex:
                        # Falha com rollback (nada apagado): a mesma confirmação pode ser repetida.
                        print(f"Sino: falha ao excluir a conta ({type(ex).__name__}).", file=sys.stderr)
                        mostrar_erro("Não foi possível excluir a conta. Nada foi apagado. Tente novamente.")
                        return
                    sessao.encerrar(("Sua conta foi excluída.", False))

                botao_excluir.on_click = excluir
                page.pop_dialog()
                page.show_dialog(ft.AlertDialog(
                    modal=True, data="exclusao_confirmacao",
                    title=ft.Text("Excluir conta definitivamente?", color=cores.texto_principal),
                    content=ft.Column(tight=True, spacing=8, width=400, controls=[
                        texto("Esta é a última etapa. Ao confirmar, sua conta e os seus dados serão "
                              "apagados do banco de dados atual e a sessão será encerrada."),
                        texto("Não é possível desfazer."),
                        erro,
                    ]),
                    actions=[
                        botao_cancelar(),
                        botao_excluir,
                    ],
                    bgcolor=cores.fundo_dialogo,
                ))

        # ---------------------------------------------------------- montagem
        secao_conta = secao(ft.Icons.PERSON, "Conta", "Suas informações pessoais.", [
            ft.Row(controls=[
                rotulo_e_valor("Nome", nome),
                # RNF14 (6.9.1): texto visível "Editar" e nome acessível próprio
                # (semantics_label do texto, padrão da E11); cor igual à do estilo.
                ft.OutlinedButton(
                    content=ft.Text("Editar", color=cores.texto_principal, semantics_label="Editar nome"),
                    icon=ft.Icons.EDIT, on_click=abrir_dialogo_nome,
                    style=ft.ButtonStyle(color=cores.texto_principal, icon_color=cores.acao_primaria,
                                         side=ft.BorderSide(1, cores.acao_primaria)),
                ),
            ]),
            ft.Row(controls=[
                ft.Column(expand=True, spacing=2, controls=[
                    ft.Text("E-mail", size=14, weight=ft.FontWeight.BOLD, color=cores.texto_principal),
                    ft.Row(wrap=True, spacing=8, controls=[
                        ft.Text(email, size=14, color=cores.texto_principal, selectable=True),
                        *([ft.Row(data="selo_verificado", tight=True, spacing=4, controls=[
                            ft.Icon(ft.Icons.CHECK_CIRCLE, size=16, color=cores.acao_primaria),
                            ft.Text("Verificado", size=13, color=cores.texto_sucesso),
                        ])] if email_verificado else []),
                    ]),
                ]),
                ft.OutlinedButton(
                    content=ft.Text("Editar", color=cores.texto_principal, semantics_label="Editar e-mail"),
                    icon=ft.Icons.EDIT, data="editar_email", on_click=abrir_dialogo_email,
                    style=ft.ButtonStyle(color=cores.texto_principal, icon_color=cores.acao_primaria,
                                         side=ft.BorderSide(1, cores.acao_primaria)),
                ),
            ]),
            aviso_email,
        ])
        item_alterar_senha = ft.Container(
            data="abrir_alterar_senha", border_radius=10, padding=ft.Padding(0, 6, 0, 6),
            on_click=abrir_dialogo_senha, ink=True,
            content=ft.Row(spacing=12, controls=[
                rotulo_e_valor("Alterar senha", "Defina uma nova senha para sua conta.", descricao=True),
                ft.Icon(ft.Icons.CHEVRON_RIGHT, size=22, color=cores.texto_secundario),
            ]),
        )
        secao_seguranca = secao(ft.Icons.LOCK, "Segurança", "Mantenha sua conta protegida.", [
            ft.Column(spacing=6, controls=[item_alterar_senha, aviso_senha]),
        ])
        secao_aparencia = secao(ft.Icons.PALETTE, "Aparência", "Escolha o tema do aplicativo.", [
            ft.Row(wrap=True, run_spacing=8, alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
                ft.Column(spacing=2, controls=[
                    ft.Text("Tema", size=14, weight=ft.FontWeight.BOLD, color=cores.texto_principal),
                    ft.Text("Selecione o modo de cor do Sino.", size=13, color=cores.texto_secundario),
                ]),
                ft.Row(tight=True, spacing=8, controls=[
                    opcao_tema("claro", "Claro", ft.Icons.LIGHT_MODE_OUTLINED),
                    opcao_tema("escuro", "Escuro", ft.Icons.DARK_MODE_OUTLINED),
                ]),
            ]),
            aviso_tema,
        ])
        item_sair = ft.Container(
            border_radius=10, padding=ft.Padding(0, 6, 0, 6), on_click=confirmar_saida, ink=True,
            content=ft.Row(spacing=12, controls=[
                ft.Icon(ft.Icons.LOGOUT, size=22, color=cores.acao_primaria),
                rotulo_e_valor("Sair da conta", "Encerre sua sessão atual. Seus dados serão mantidos.",
                               descricao=True),
                ft.Icon(ft.Icons.CHEVRON_RIGHT, size=22, color=cores.texto_secundario),
            ]),
        )
        item_excluir = ft.Container(
            data="abrir_excluir_conta", border_radius=10, padding=ft.Padding(0, 6, 0, 6),
            on_click=abrir_exclusao, ink=True,
            content=ft.Row(spacing=12, controls=[
                ft.Icon(ft.Icons.DELETE_FOREVER, size=22, color=cores.acao_destrutiva),
                ft.Column(expand=True, spacing=2, controls=[
                    ft.Text("Excluir conta", size=14, weight=ft.FontWeight.BOLD, color=cores.acao_destrutiva),
                    ft.Text("Apague sua conta de usuário e todos os seus dados.", size=13,
                            color=cores.texto_secundario),
                ]),
                ft.Icon(ft.Icons.CHEVRON_RIGHT, size=22, color=cores.texto_secundario),
            ]),
        )
        secao_sessao = secao(ft.Icons.LOGOUT, "Conta e sessão", "Gerencie sua sessão.", [item_sair, item_excluir])

        # RF41/5.37: documentos dentro do Sino; Voltar retorna a Ajustes.
        def item_documento(chave):
            rotulo, _ = documentos.DOCUMENTOS[chave]
            return ft.Container(
                data=f"abrir_{chave}", border_radius=10, padding=ft.Padding(0, 6, 0, 6), ink=True,
                on_click=lambda e: mostrar_documento(chave, mostrar_tela_ajustes),
                content=ft.Row(controls=[
                    ft.Text(rotulo, size=14, weight=ft.FontWeight.BOLD, color=cores.texto_principal, expand=True),
                    ft.Icon(ft.Icons.CHEVRON_RIGHT, size=22, color=cores.texto_secundario),
                ]),
            )

        secao_documentos = secao(ft.Icons.DESCRIPTION, "Sobre e privacidade",
                                 "Consulte os documentos e informações do aplicativo.",
                                 [item_documento("termos"), item_documento("politica")])

        cabecalho = ft.Column(spacing=2, controls=[
            ft.Text("Ajustes", size=28, weight=ft.FontWeight.BOLD, color=cores.texto_principal),
            ft.Text("Gerencie suas informações, preferências e configurações do Sino.", size=14,
                    color=cores.texto_secundario),
        ])
        # Centralizado e adaptável: largura total em telas estreitas, 10/12 e
        # depois 8/12 da largura em telas maiores (protótipo 12).
        conteudo = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, controls=[
            ft.Container(padding=ft.Padding(16, 32, 16, 24), content=ft.ResponsiveRow(
                alignment=ft.MainAxisAlignment.CENTER,
                controls=[ft.Column(
                    data="tela_ajustes", col={"xs": 12, "md": 10, "xl": 8}, spacing=12,
                    controls=[cabecalho, secao_conta, secao_seguranca, secao_aparencia, secao_documentos,
                              secao_sessao],
                )],
            )),
        ])
        page.add(ft.Column(expand=True, controls=[conteudo, barra_navegacao("ajustes")]))
        page.update()

    # ======================================================
    #  TELA DE NOVA CONTA
    # ======================================================
    # ======================================================
    #  F1 — SUPERCONTAS (desenvolvida em ambiente isolado; integrada na Sino 6.14)
    #
    #  Detalhes da superconta, Editar superconta, Registrar compra, Editar
    #  compra e diálogos (exclusão por competência, parcelas futuras, excedente,
    #  valor não detalhado). Visual da Sino 6.11 (Detalhes, Editar e Nova
    #  conta). Dados e regras em database/supercontas.py; pagamentos da fatura
    #  só pelas funções da F1 (B3), que chamam as oficiais.
    # ======================================================
    def f1_nome_competencia(competencia):
        ano, mes = map(int, competencia.split("-"))
        return f"{MESES_PT[mes - 1]} de {ano}"

    def f1_data_br(data_iso):
        return date.fromisoformat(data_iso).strftime("%d/%m/%Y")

    def f1_estilo(icone=None):
        estilo = dict(**estilo_campo_texto(), border_radius=RAIO_EDICAO, border_width=1,
                      focused_border_width=2, text_size=15)
        if icone is not None:
            estilo["prefix_icon"] = ft.Icon(icone, size=20, color=cores.texto_secundario)
        return estilo

    F1_DICA_CATEGORIA_FIXA = ("Categoria atribuída automaticamente à superconta, conforme a modalidade. "
                              "Não pode ser alterada.")

    def f1_campo_categoria_fixa(modalidade, data="f1_categoria_fixa"):
        """AV03/AV05 (27/11/2026): a categoria automática da superconta, visível antes de salvar e na edição,
        no padrão dos demais campos (borda, raio, texto 15): nome e ícone da categoria, somente leitura, com
        um cadeado -- sem seletor. Crédito: "Cartão de crédito"; À vista: "Compras à vista"."""
        categoria = database.categoria_padrao_da_modalidade(usuario_atual["id"], modalidade)
        if categoria is None:  # banco antes da rotina das categorias padrão: só o nome e o ícone do catálogo
            nome, icone, cor = database.CATEGORIAS_PADRAO[database.CATEGORIA_DA_MODALIDADE[modalidade]]
            categoria = {"nome": nome, "icone": icone, "cor": cor}
        estilo = f1_estilo()
        # O avatar centrado numa caixa do tamanho do ícone dos outros campos (sem esticar), e o texto começa na
        # mesma coluna do texto dos demais campos.
        estilo["prefix_icon"] = ft.Container(width=40, height=40, alignment=ft.Alignment.CENTER,
                                             data=f"{data}_icone", content=avatar_categoria(categoria, 26))
        return ft.TextField(
            label="Categoria", value=categoria["nome"], read_only=True, can_request_focus=False,
            color=cores.texto_principal, data=data, tooltip=F1_DICA_CATEGORIA_FIXA,
            suffix_icon=ft.Container(
                padding=ft.Padding(0, 0, 12, 0), tooltip=F1_DICA_CATEGORIA_FIXA, data=f"{data}_cadeado",
                content=icone_com_nome(ft.Icons.LOCK_OUTLINE,
                                       f"Categoria {categoria['nome']}: atribuída automaticamente, não pode ser "
                                       "alterada", cores.texto_secundario, 20)),
            **estilo)

    def f1_cabecalho(titulo, ao_voltar):
        return ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
            ft.IconButton(icon=icone_com_nome(ft.Icons.ARROW_BACK, "Voltar", cores.texto_principal, 20),
                          icon_size=20, icon_color=cores.texto_principal, on_click=lambda e: ao_voltar()),
            ft.Text(titulo, size=18, weight=ft.FontWeight.BOLD, color=cores.texto_principal),
            ft.Container(width=40),
        ])

    def f1_botao_cancelar(ao_clicar, col=None):
        return ft.Button(
            content="Cancelar", bgcolor=cores.botao_secundario_fundo, color=cores.botao_secundario_texto,
            style=ft.ButtonStyle(side=ft.BorderSide(1, cores.borda_suave),
                                 shape=ft.RoundedRectangleBorder(radius=RAIO_EDICAO), padding=ft.Padding(8, 0, 8, 0)),
            col=col or {"xs": 4, "sm": 3, "md": 2}, height=44, on_click=lambda e: ao_clicar(),
        )

    def f1_botao_contorno(texto, icone, ao_clicar, col, data=None):
        # Ação secundária com destaque ("Salvar e adicionar compra", "Gerenciar
        # compras"): fundo do botão secundário, texto e borda na cor da ação.
        return ft.Button(
            content=texto, icon=icone, bgcolor=cores.fundo_pagina, color=cores.acao_primaria,
            style=ft.ButtonStyle(side=ft.BorderSide(1, cores.acao_primaria),
                                 shape=ft.RoundedRectangleBorder(radius=RAIO_EDICAO), padding=ft.Padding(8, 0, 8, 0)),
            col=col, height=44, data=data, on_click=lambda e: ao_clicar(),
        )

    def f1_botao_principal(texto, icone, ao_clicar, col, data=None):
        return ft.Button(
            content=texto, icon=icone, bgcolor=cores.acao_primaria, color=cores.texto_sobre_acao,
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=RAIO_EDICAO), padding=ft.Padding(8, 0, 8, 0)),
            col=col, height=44, data=data, on_click=lambda e: ao_clicar(),
        )

    def f1_campo_monetario(campo, aceita_zero=False):
        """Etapa 1C (Observação 15.4): campo de valor da F1. Ao receber o foco, o texto todo fica
        selecionado -- digitar SUBSTITUI o valor anterior ("0,00" + "500" era "0,00500"); ao sair, um
        valor válido é reescrito no formato do Sino ("500" -> "500,00", "1234,5" -> "1.234,50"). Não muda
        o que é gravado (a leitura continua por parse_valor) e não remonta nada durante a digitação (a
        correção de foco da Etapa 1A continua valendo)."""
        def ao_focar(e):
            texto = campo.value or ""
            if texto:
                campo.selection = ft.TextSelection(base_offset=0, extent_offset=len(texto))
                page.update()

        def ao_sair(e):
            aceita = aceita_zero() if callable(aceita_zero) else aceita_zero  # D3: muda com o tipo da compra
            valor = (parse_valor_informado if aceita else parse_valor)(campo.value)
            if valor is not None:
                formatado = formatar_moeda(valor)[len("R$ "):]
                if formatado != campo.value:
                    campo.value = formatado
                    page.update()

        campo.on_focus = ao_focar
        campo.on_blur = ao_sair
        return campo

    def f1_habilitar(botao, habilitado):
        botao.disabled = not habilitado
        botao.bgcolor = cores.acao_primaria if habilitado else cores.botao_desabilitado_fundo
        botao.color = cores.texto_sobre_acao if habilitado else cores.botao_desabilitado_texto

    def f1_rodape(erro, botoes, data):
        return ft.Container(
            data=data, bgcolor=cores.fundo_pagina, border=ft.Border(top=ft.BorderSide(1, cores.divisor)),
            padding=ft.Padding(20, 2, 20, 14),
            content=ft.Column(spacing=4, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, controls=[
                erro, ft.ResponsiveRow(alignment=ft.MainAxisAlignment.END, spacing=10, run_spacing=8, controls=botoes),
            ]),
        )

    def f1_mostrar_formulario(cabecalho, controles, rodape, data):
        """Tela de formulário no padrão de Nova conta/Editar: área rolável com
        cabeçalho e grade, rodapé fixo embaixo."""
        page.controls.clear()
        page.on_resize = None
        area = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, controls=[
            ft.Container(padding=ft.Padding(20, 32, 20, 20), content=ft.Column(
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH, spacing=12,
                controls=[cabecalho, ft.Container(height=8), *controles])),
        ])
        page.add(ft.Column(data=data, expand=True, spacing=0, horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                           controls=[area, rodape]))

    def f1_circulo(icone, tamanho=44, cor=None):
        cor = cor or cores.detalhes_icone
        return ft.Container(width=tamanho, height=tamanho, border_radius=tamanho / 2,
                            bgcolor=ft.Colors.with_opacity(0.12, cor), alignment=ft.Alignment.CENTER,
                            content=ft.Icon(icone, size=tamanho / 2, color=cor))

    def f1_aviso(texto, data=None, controles_extras=()):
        return ft.Container(
            data=data, bgcolor=cores.aviso_fundo, border_radius=10, padding=12,
            content=ft.Column(spacing=8, controls=[ft.Text(texto, size=13, color=cores.aviso_texto),
                                                    *controles_extras]),
        )

    def f1_faixa_de_valores(itens, data, titulo=None, colunas_md=None):
        """Faixa verde-clara de resumo (Resumo da fatura, contexto da compra):
        [(ícone, rótulo, valor)], lado a lado em janela larga, empilhados na estreita. `colunas_md` = 6: dois
        por linha também na janela larga (painel do cadastro de compra, AC06)."""
        colunas = {"xs": 12, "sm": 6,
                   "md": colunas_md or (12 // len(itens) if len(itens) in (2, 3, 4) else 6)}
        celulas = [
            ft.Container(col=colunas, content=ft.Row(spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                                      controls=[f1_circulo(icone, 40),
                                                                ft.Column(expand=True, spacing=0, controls=[
                                                                    ft.Text(rotulo, size=13, color=cores.texto_secundario),
                                                                    valor if isinstance(valor, ft.Control) else
                                                                    ft.Text(valor, size=17, weight=ft.FontWeight.BOLD,
                                                                            color=cores.texto_principal)])]))
            for icone, rotulo, valor in itens
        ]
        conteudo = [ft.ResponsiveRow(spacing=12, run_spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                     controls=celulas)]
        if titulo is not None:
            conteudo.insert(0, titulo)
        return ft.Container(data=data, bgcolor=cores.grafico_total_fundo, border=ft.Border.all(1, cores.grafico_total_borda),
                            border_radius=RAIO_EDICAO, padding=ft.Padding(16, 12, 16, 12),
                            content=ft.Column(spacing=10, controls=conteudo))

    def f1_titulo_com_mes(texto, competencia, data):
        mes = f1_nome_competencia(competencia)
        return ft.Text(texto, size=14, weight=ft.FontWeight.BOLD, color=cores.texto_principal, data=data,
                       semantics_label=f"{texto} — {mes}",
                       spans=[ft.TextSpan(" — " + mes.replace(" ", " "),
                                          style=ft.TextStyle(color=cores.detalhes_icone, weight=ft.FontWeight.BOLD))])

    def f1_categorias():
        return {c["id"]: c for c in database.listar_categorias(usuario_atual["id"])}

    def f1_dados_da_linha(conta):
        """Superconta, competência e nome da categoria da linha de fatura de Início."""
        superconta_id, competencia = supercontas.fatura_da_conta(conta["id"])
        sc = supercontas.obter_superconta(superconta_id)
        categoria = f1_categorias().get(sc["categoria_id"])
        return {"superconta_id": superconta_id, "competencia": competencia, "modalidade": sc["modalidade"],
                "categoria": categoria["nome"] if categoria else None,
                "categoria_completa": categoria,  # 6.13: ícone da categoria na linha de Início
                # D2: quantas compras da fatura estão com "Valor pendente" (só o número, nunca a lista)
                "compras_com_valor_pendente": supercontas.quantidade_com_valor_pendente(superconta_id, competencia)}

    def f1_campo_descricao_do_pagamento():
        """"Descrição (opcional)" dos pagamentos da fatura (05/11): texto livre,
        até 30 caracteres, com o contador e o bloqueio do limite do Sino."""
        limite = supercontas.LIMITE_DESCRICAO_PAGAMENTO
        campo = ft.TextField(label="Descrição (opcional)", hint_text="Ex.: Adiantamento", color=cores.texto_principal,
                             data="f1_descricao_pagamento", **estilo_campo_texto())
        # Etapa 1B (Observação 08): contador dentro do campo, como na Nova conta.
        ligar_contador_interno(campo, "descricao", limite, "f1_contador_descricao_pagamento")
        return campo

    def f1_erro_da_descricao_do_pagamento(campo):
        return erro_de_limite("descricao", (campo.value or "").strip(), supercontas.LIMITE_DESCRICAO_PAGAMENTO)

    def f1_verificar_valor_pendente(pendentes, mes_inicio=None):
        """D1 (4.2), "Verificar valor pendente": não registra nada. Uma compra pendente -> abre Editar compra
        dela direto; várias -> lista para escolher (cada uma abre a própria compra; as outras não mudam)."""
        if len(pendentes) == 1:
            mostrar_editar_compra(pendentes[0]["id"], mes_inicio)
            return

        def abrir(conta_id):
            page.pop_dialog()
            mostrar_editar_compra(conta_id, mes_inicio)

        page.show_dialog(ft.AlertDialog(
            modal=True, bgcolor=cores.fundo_dialogo, data="f1_dialogo_escolher_pendente", scrollable=True,
            title=ft.Text("Compras com valor pendente", color=cores.texto_principal),
            content=ft.Column(tight=True, spacing=4, width=380, controls=[
                ft.Text("Escolha a compra para informar o valor.", size=14, color=cores.texto_secundario),
                *[ft.ListTile(title=ft.Text(p["nome"], color=cores.texto_principal),
                              subtitle=ft.Text(TEXTO_VALOR_PENDENTE, color=cores.texto_secundario),
                              trailing=ft.Icon(ft.Icons.CHEVRON_RIGHT, color=cores.texto_secundario),
                              data=f"f1_escolher_pendente_{p['id']}",
                              on_click=lambda e, cid=p["id"]: abrir(cid)) for p in pendentes],
            ]),
            actions=[ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                                   style=ft.ButtonStyle(color=cores.acao_primaria))],
        ))

    def f1_dialogo_so_verificar(pendentes, competencia, mes_inicio=None):
        """D1 (4.4): total conhecido R$ 0,00 com compras pendentes -- nenhum pagamento (nem de R$ 0,00);
        só "Verificar valor pendente"."""
        def verificar(e):
            page.pop_dialog()
            f1_verificar_valor_pendente(pendentes, mes_inicio)

        page.show_dialog(ft.AlertDialog(
            modal=True, bgcolor=cores.fundo_dialogo, data="f1_dialogo_so_verificar",
            title=ft.Text("Compras com valor pendente", color=cores.texto_principal),
            content=ft.Column(tight=True, spacing=12, width=360, controls=[
                ft.Text(f"Fatura de {f1_nome_competencia(competencia).lower()}", size=14,
                        color=cores.texto_secundario),
                ft.Text(str(supercontas.FaturaComValorPendenteError([p["nome"] for p in pendentes])), size=14,
                        color=cores.texto_principal),
            ]),
            actions=[
                ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                              style=ft.ButtonStyle(color=cores.acao_primaria)),
                ft.Button(content="Verificar valor pendente", bgcolor=cores.acao_primaria,
                          color=cores.texto_sobre_acao, data="f1_verificar_valor_pendente", on_click=verificar),
            ],
        ))

    def f1_quitacao_incompleta(f):
        """C1 (13/11/2026): fatura que pode ficar Paga sem estar integralmente regularizada (compras com
        valor pendente -- D1/D2 -- ou compras acima do total informado -- D4, 7.4). Devolve (rótulo, frase)
        para as mensagens de pagamento no lugar de "Conta quitada"/"paga por completo"; None quando não há
        pendência nem excedente (mensagens normais). Só textos: status, saldo e pagamentos não mudam."""
        pendentes = bool(f["compras_com_valor_pendente"])
        excedente = bool(f["pendente_conciliacao"])
        if pendentes and excedente:
            return ("Total informado pago",
                    "Existem compras com valor pendente e compras acima do total informado.")
        if excedente:
            return "Total informado pago", "Existem compras acima do total informado."
        if pendentes:
            return "Total conhecido pago", "Existem compras com valor pendente."
        return None

    def f1_pagar_fatura_inteira(superconta_id, competencia, ao_concluir, mes_inicio=None):
        """"Marcar como paga" da fatura (Detalhes e ação rápida de Início),
        sempre pela F1 e só na fatura: com compras acima do total (D4), só o aviso;
        senão, o formulário "Marcar como paga" (05/11) com o valor que será
        registrado (o saldo, com a data de hoje, como na regra oficial) e a
        "Descrição (opcional)". D1: com compras de "Valor pendente", o formulário
        oferece "Pagar total da fatura — R$ X" (o saldo do total conhecido; a
        pendência continua) e "Verificar valor pendente" (nada é registrado); com
        total conhecido R$ 0,00, só "Verificar"."""
        f = supercontas.obter_fatura(superconta_id, competencia)
        if f["pendente_conciliacao"]:
            mostrar_aviso_pagamentos(str(supercontas.FaturaPendenteDeConciliacaoError(f["excedente"])),
                                     titulo="Compras acima do total")
            return
        pendentes = f["compras_com_valor_pendente"]
        situacao = supercontas.situacao_da_fatura(superconta_id, competencia)
        saldo = situacao["saldo_centavos"]
        if pendentes and saldo <= 0:
            f1_dialogo_so_verificar(pendentes, competencia, mes_inicio)
            return
        moeda = lambda c: formatar_moeda(pagamentos.reais(c))  # noqa: E731
        campo_descricao = f1_campo_descricao_do_pagamento()
        erro = ft.Text("", color=cores.texto_erro, size=12, data="f1_erro_pagamento_integral")

        def linha(rotulo, valor, negrito=False):
            return ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
                ft.Text(rotulo, size=14, color=cores.texto_secundario),
                ft.Text(valor, size=14, color=cores.texto_principal, weight=ft.FontWeight.BOLD if negrito else None)])

        if situacao["ativos"]:
            explicacao = (f"Já foram pagos {moeda(situacao['pago_centavos'])}. Será registrado só o saldo devedor, "
                          f"{moeda(saldo)}, com a data de hoje. Os pagamentos anteriores são mantidos.")
        else:
            explicacao = f"Será registrado o pagamento de {moeda(saldo)}, com a data de hoje."

        def confirmar(e):
            mensagem = f1_erro_da_descricao_do_pagamento(campo_descricao)
            if mensagem:
                erro.value = mensagem
                page.update()
                return
            e.control.disabled = True  # um clique só (o banco também recusa repetir)
            try:
                supercontas.marcar_fatura_como_paga(superconta_id, competencia, descricao=campo_descricao.value)
            except (supercontas.SupercontaError, limites.LimiteDeCaracteresError) as recusa:
                page.pop_dialog()
                mostrar_aviso_pagamentos(str(recusa), titulo="Nada foi registrado")
                return
            page.pop_dialog()
            ao_concluir()

        def verificar(e):
            page.pop_dialog()
            f1_verificar_valor_pendente(pendentes, mes_inicio)

        aviso_pendentes = []
        if pendentes:  # D1: o total conhecido pode ser pago; a pendência continua (status Paga, sem ✓)
            quantidade = len(pendentes)
            aviso_pendentes = [ft.Container(
                bgcolor=cores.aviso_fundo, border_radius=10, padding=10, data="f1_aviso_pagamento_com_pendente",
                content=ft.Text(
                    f"{'1 compra está' if quantidade == 1 else f'{quantidade} compras estão'} com valor pendente "
                    f"({', '.join(chr(8220) + p['nome'] + chr(8221) for p in pendentes)}). O pagamento cobre só o "
                    "total conhecido; quando o valor for informado, o saldo é recalculado.",
                    size=13, color=cores.aviso_texto))]
        acoes = [ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                               style=ft.ButtonStyle(color=cores.acao_primaria))]
        if pendentes:
            acoes.append(ft.OutlinedButton(content="Verificar valor pendente", data="f1_verificar_valor_pendente",
                                           on_click=verificar, style=ft.ButtonStyle(color=cores.acao_primaria)))
        acoes.append(ft.Button(
            # "R$" e o valor na mesma linha também na janela estreita (o rótulo quebra em 380 px).
            content=f1_sem_quebrar_moeda(f"Pagar total da fatura — {moeda(saldo)}") if pendentes else f"Pagar {moeda(saldo)}",
            bgcolor=cores.acao_primaria, color=cores.texto_sobre_acao,
            data="f1_confirmar_pagamento_integral", on_click=confirmar))
        page.show_dialog(ft.AlertDialog(
            modal=True, bgcolor=cores.fundo_dialogo, data="f1_dialogo_pagamento_integral", scrollable=True,
            title=ft.Text("Marcar fatura como paga", color=cores.texto_principal),
            content=ft.Column(tight=True, spacing=12, width=340, controls=[
                ft.Text(f"Fatura de {f1_nome_competencia(competencia).lower()}", size=14,
                        color=cores.texto_secundario),
                linha("Total conhecido" if pendentes else "Valor da fatura", moeda(situacao["valor_centavos"])),
                linha("Já pago", moeda(situacao["pago_centavos"])),
                linha("Saldo devedor", moeda(saldo), negrito=True),
                *aviso_pendentes,
                ft.Text(f1_sem_quebrar_moeda(explicacao), size=13, color=cores.texto_principal),
                campo_descricao,
                erro,
            ]),
            actions=acoes,
        ))

    def f1_texto_recorrencia(tipo, termino):
        """"Mensal até Mai/2027", "Anual, sem término": recorrência nunca é
        descrita como parcela (com ou sem término)."""
        frequencia = "Mensal" if tipo == "mensal" else "Anual"
        if termino is None:
            return f"{frequencia}, sem término"
        ano, mes = termino.split("-")
        return f"{frequencia} até {MESES_ABREVIADOS[int(mes) - 1]}/{ano}"

    def f1_mes_ano(competencia):
        """Competência curta da janela Compras futuras: "dezembro/2026". Os
        separadores invisíveis (U+2060) impedem que o mês e o ano se separem na
        barra quando a linha quebra em janelas estreitas."""
        ano, mes = map(int, competencia.split("-"))
        return f"{MESES_PT[mes - 1].lower()}\u2060/\u2060{ano}"

    def f1_tipo_da_compra_futura(c):
        """Linha de apoio na janela Compras futuras: o tipo, na parcelada a
        próxima parcela, e o mês/ano da próxima parcela ou ocorrência (a
        competência que o Sino já registra; recorrência nunca é descrita como
        parcela)."""
        if c["tipo"] == "parcelada":
            posicao, total = c["parcela"]
            partes = ["Parcelada", f"{posicao}/{total}" if total is not None else f"parcela {posicao}"]
        else:
            partes = ["Recorrente mensal" if c["tipo"] == "mensal" else "Recorrente anual"]
            if c["termino"] is None:
                partes.append("sem término")
        return " · ".join(partes + [f1_mes_ano(c["proxima_competencia"])])

    def f1_mostrar_compras_futuras(superconta_id, competencia):
        """Janela Compras futuras (06/11; substitui Parcelas futuras e Recorrências
        futuras): uma linha por compra com parcela ou ocorrência depois da fatura
        visualizada, com o valor da PRÓXIMA parcela ou ocorrência -- nunca um
        total. Decisão desta etapa: a janela é somente de consulta (linhas sem
        lupa, sem abrir detalhes e sem editar)."""
        lista = supercontas.compras_futuras(superconta_id, competencia)
        linhas = []
        for c in lista:
            linhas += [ft.Divider(height=1, color=cores.divisor), ft.Row(
                spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER, data=f"f1_compra_futura_{c['serie_id']}",
                controls=[
                    ft.Column(expand=True, spacing=2, controls=[
                        ft.Text(c["nome"], size=14, weight=ft.FontWeight.BOLD, color=cores.texto_principal),
                        ft.Text(f1_tipo_da_compra_futura(c), size=13, color=cores.texto_secundario)]),
                    ft.Text(TEXTO_VALOR_PENDENTE if c.get("pendente") else formatar_moeda(c["valor_proximo"]), size=14,
                            weight=ft.FontWeight.BOLD,
                            color=cores.texto_principal, no_wrap=True)])]
        if not lista:
            linhas = [ft.Text("Não há compras futuras depois desta fatura.", size=14, color=cores.texto_secundario)]
        f1_dialogo_de_lista(
            "Compras futuras", "f1_dialogo_compras_futuras",
            f"Próximas parcelas e recorrências após {f1_nome_competencia(competencia).lower()}.",
            linhas, len(lista))

    def f1_dialogo_de_lista(titulo, data, introducao, linhas, quantidade):
        """Diálogo de consulta com altura pelo conteúdo: lista curta sem rolagem
        (sem espaço vazio); longa, com rolagem numa altura limitada."""
        conteudo = ft.Column(tight=True, spacing=8, width=420, controls=[
            ft.Text(introducao, size=13, color=cores.texto_secundario), *linhas])
        page.show_dialog(ft.AlertDialog(
            modal=True, bgcolor=cores.fundo_dialogo, data=data, scrollable=quantidade > 6,
            title=ft.Text(titulo, color=cores.texto_principal), content=conteudo,
            actions=[ft.Button(content="Fechar", bgcolor=cores.acao_primaria, color=cores.texto_sobre_acao,
                               on_click=lambda e: page.pop_dialog())],
        ))

    def f1_salvar_com_excedente(superconta_id, operacao, ao_salvo, ao_recusar):
        """Grava uma compra EDITADA (F1-07/D4; compra nova: f1_salvar_compra_nova). `operacao()` chama
        `supercontas.editar_lancamento`. Antes, simula (mesma conexão, desfeita no fim; nada é copiado):
        se as compras passarem do total informado de alguma fatura, nada é gravado e o diálogo "A
        alteração passa do total da fatura" explica o motivo e orienta a revisar o total em Editar
        superconta. D4 (13/11/2026): não existe mais "Acrescentar R$ X" -- nenhuma operação manual
        aumenta o total. `ao_salvo(efeitos)` recebe o que mudou em cada fatura; recusas das regras
        chegam a `ao_recusar(erro)`."""
        erros = (supercontas.SupercontaError, database.ValorMenorQuePagoError, limites.LimiteDeCaracteresError,
                 database.ValorVariavelRecusadoError)

        try:
            efeitos = supercontas.simular(superconta_id, operacao)
        except supercontas.CompraAcimaDoTotalError as acima:
            faturas = acima.faturas
        except erros as erro:
            ao_recusar(erro)
            return
        else:
            try:
                operacao()
            except erros as erro:
                ao_recusar(erro)
                return
            ao_salvo(efeitos)
            return

        linhas = [ft.Text(f1_sem_quebrar_moeda(
            f"Fatura de {f1_nome_competencia(f['competencia']).lower()}: total {formatar_moeda(f['total'])}; "
            f"as compras passariam a {formatar_moeda(f['compras_depois'])} ({formatar_moeda(f['excedente'])} acima)."),
            size=14, color=cores.texto_principal, data=f"f1_excedente_{f['competencia']}")
            for f in faturas]
        page.show_dialog(ft.AlertDialog(
            modal=True, bgcolor=cores.fundo_dialogo, data="f1_dialogo_excedente",
            title=ft.Text("A alteração passa do total da fatura", color=cores.texto_principal),
            content=ft.Column(tight=True, spacing=10, width=460, controls=[
                *linhas,
                ft.Text("Nada foi salvo. As compras não podem passar do total informado da fatura. Corrija a "
                        "compra ou, se o total da fatura mudou, revise-o em Editar superconta.", size=13,
                        color=cores.texto_secundario, data="f1_orientacao_excedente"),
            ]), scrollable=True,
            actions=[
                ft.Button(content="Revisar compra", on_click=lambda e: page.pop_dialog(), bgcolor=cores.acao_primaria,
                          color=cores.texto_sobre_acao, data="f1_revisar_edicao"),
            ],
        ))

    def f1_lista_de_meses(faturas):
        meses = [f1_nome_competencia(f["competencia"]).lower() for f in faturas]
        if len(meses) > 3:
            return f"{len(meses)} faturas, de {meses[0]} a {meses[-1]}"
        return meses[0] if len(meses) == 1 else f"{', '.join(meses[:-1])} e {meses[-1]}"

    def f1_sem_quebrar_moeda(texto):
        """"R$" e o número na mesma linha (janelas estreitas)."""
        return texto.replace("R$ ", "R$\u00a0")

    def f1_efeito_na_fatura(e, feito=False):
        """Uma frase sobre o que uma operação faz com uma fatura (item de
        supercontas.simular/efeitos). `feito`: depois de gravar ("passou");
        senão, prévia ("passa"). Revisão de usabilidade, 03/11."""
        verbo = "passou" if feito else "passa"
        mes = f1_nome_competencia(e["competencia"]).lower()
        total_antes = e["informado_antes"] if e["informado_antes"] is not None else e["antes"]
        total_depois = e["informado"] if e["informado"] is not None else e["depois"]
        if e["informado"] is None:
            frase = (f"Fatura de {mes} (previsão): o total {verbo} de {formatar_moeda(total_antes)} para "
                     f"{formatar_moeda(total_depois)}.")
        elif e["excedente_depois"] > 0 and database.centavos_de(total_antes) == database.centavos_de(total_depois):
            frase = (f"Fatura de {mes}: as compras {'passaram' if feito else 'passam'} a "
                     f"{formatar_moeda(e['depois'])}, {formatar_moeda(e['excedente_depois'])} acima do total "
                     f"({formatar_moeda(total_depois)}).")
        elif database.centavos_de(total_antes) == database.centavos_de(total_depois):
            frase = (f"Fatura de {mes}: o total continua {formatar_moeda(total_depois)}; o valor não detalhado "
                     f"{verbo} de {formatar_moeda(max(0.0, total_antes - e['antes']))} para "
                     f"{formatar_moeda(max(0.0, total_depois - e['depois']))}.")
        else:
            frase = (f"Fatura de {mes}: o total {verbo} de {formatar_moeda(total_antes)} para "
                     f"{formatar_moeda(total_depois)}.")
        if e["pago"] and database.centavos_de(total_depois) > database.centavos_de(total_antes):
            frase += (" Ela estava paga e volta a Pendente pelo saldo; os pagamentos continuam." if feito else
                      " Ela já está paga: volta a Pendente pelo saldo; os pagamentos continuam.")
        return frase

    def f1_frases_de_efeito(efeitos, feito=False, maximo=3):
        """Frases de f1_efeito_na_fatura para as primeiras faturas e um resumo das demais."""
        frases = [f1_efeito_na_fatura(e, feito) for e in efeitos[:maximo]]
        resto = efeitos[maximo:]
        if resto:
            n = len(resto)
            frases.append(f"{'Mudaram' if feito else 'Mudam'} também {n} {'fatura seguinte' if n == 1 else 'faturas seguintes'}"
                          f", até {f1_nome_competencia(resto[-1]['competencia']).lower()}.")
        return frases

    def f1_motivo_da_recusa(recusa):
        """Motivo em linguagem do dia a dia para uma operação recusada pelas regras."""
        if isinstance(recusa, database.ValorMenorQuePagoError):
            return (f"a fatura já tem {formatar_moeda(recusa.pago_centavos / 100)} em pagamentos e o total ficaria "
                    "abaixo disso. Para continuar, estorne o pagamento ou edite a compra.")
        return f1_mensagem_de_recusa(recusa)

    def f1_mensagem_da_edicao(antes, depois, rotulo_valor, escopo, competencia, efeitos):
        """Confirmação depois de salvar uma compra, no padrão de Editar conta
        (montar_mensagem_alteracao): só os campos alterados, com o valor
        anterior e o novo, o alcance (compras de mais de uma fatura) e o efeito
        nas faturas. [frases]"""
        categorias = {c_id: c["nome"] for c_id, c in f1_categorias().items()}
        mensagem = montar_mensagem_alteracao(
            antes["nome"], depois["nome"], antes["valor"], depois["valor"], None, None,
            categoria_nome_antiga=categorias.get(antes["categoria_id"]),
            categoria_nome_nova=categorias.get(depois["categoria_id"]),
            descricao_antiga=antes["descricao"], descricao_nova=depois["descricao"])
        if mensagem:
            mensagem = mensagem.replace("o valor de ", f"{rotulo_valor} de ", 1)
        frases = [mensagem] if mensagem else []
        if antes["data_compra"] != depois["data_compra"]:
            if depois["data_compra"] is None:
                frases.append("Você removeu a data da compra.")
            elif antes["data_compra"] is None:
                frases.append(f"Você informou a data da compra: {f1_data_br(depois['data_compra'])}.")
            else:
                frases.append(f"Você alterou a data da compra de {f1_data_br(antes['data_compra'])} para "
                              f"{f1_data_br(depois['data_compra'])}.")
        mes = f1_nome_competencia(competencia).lower()
        if escopo == "somente":
            frases.append(f"Vale só para a fatura de {mes}.")
        elif escopo == "em_diante":
            frases.append(f"Vale para a fatura de {mes} e as próximas.")
        return frases + f1_frases_de_efeito(efeitos, feito=True)

    def f1_dialogo_alteracao_salva(frases, ao_fechar):
        """"Alteração salva" (padrão de Editar conta): a primeira frase em destaque, as demais menores."""
        page.show_dialog(ft.AlertDialog(
            modal=True, bgcolor=cores.fundo_dialogo, data="f1_dialogo_alteracao_salva",
            title=ft.Text("Alteração salva", color=cores.texto_principal),
            content=ft.Column(tight=True, spacing=8, width=420, controls=[
                ft.Text(f1_sem_quebrar_moeda(frase), size=14 if n == 0 else 13, data=f"f1_frase_alteracao_{n}",
                        color=cores.texto_principal if n == 0 else cores.texto_secundario)
                for n, frase in enumerate(frases)]),
            actions=[ft.Button(content="Entendi", bgcolor=cores.acao_primaria, color=cores.texto_sobre_acao,
                               on_click=lambda e: (page.pop_dialog(), ao_fechar()))]))

    def f1_efeito_do_plano(plano):
        """Uma frase sobre o que a compra faz com os totais (formulário de
        compra), a partir de supercontas.planejar_compra. "" sem plano."""
        if plano is None:
            return ""
        # Etapa 1C (Obs. 15): numa recorrência variável, as ocorrências seguintes entram com "Valor pendente"
        # (valor 0 no plano) -- não somam a nenhum total nem "entram na previsão".
        pendentes_no_plano = [f for f in plano["faturas"] if not f["valor"]]
        faturas = [f for f in plano["faturas"] if f["valor"]]
        informadas = [f for f in faturas if not f["estimativa"]]
        estimativas = [f for f in faturas if f["estimativa"]]
        adicionar = plano["modo"] == "adicionar"
        partes = []
        if len(faturas) == 1 and informadas:
            f = informadas[0]
            mes = f1_nome_competencia(f["competencia"]).lower()
            if adicionar:
                partes.append(f"Compra nova: o total da fatura de {mes} passa de {formatar_moeda(f['total_antes'])} "
                              f"para {formatar_moeda(f['total_depois'])}. As compras não detalhadas continuam "
                              f"{formatar_moeda(f['livre'])}.")
            elif not f["diferenca"]:
                partes.append(f"Usa {formatar_moeda(f['usa'])} das compras não detalhadas "
                              f"({formatar_moeda(f['livre'])}). O total da fatura continua "
                              f"{formatar_moeda(f['total_antes'])}.")
            else:
                partes.append(f"A compra é maior que as compras não detalhadas desta fatura "
                              f"({formatar_moeda(f['livre'])}). Detalhar não aumenta o total: corrija o valor ou, "
                              "se o total da fatura mudou, revise-o em Editar superconta.")
        elif informadas:
            lista = f1_lista_de_meses(informadas)
            if adicionar:
                partes.append(f"Compra nova: soma {formatar_moeda(sum(f['acrescimo'] for f in informadas))} ao total "
                              f"{'da fatura' if len(informadas) == 1 else 'das faturas'} de {lista}. As compras não "
                              "detalhadas não mudam.")
            else:
                com_diferenca = [f for f in informadas if f["diferenca"]]
                if not com_diferenca:
                    partes.append(f"Usa as compras não detalhadas {'da fatura' if len(informadas) == 1 else 'de cada fatura'}"
                                  f" ({lista}). O total não muda.")
                else:
                    n = len(com_diferenca)
                    partes.append(f"A compra não cabe nas compras não detalhadas de {n} "
                                  f"{'fatura' if n == 1 else 'faturas'} ({f1_lista_de_meses(com_diferenca)}). "
                                  "Detalhar não aumenta o total: corrija o valor ou, se o total mudou, revise-o em "
                                  "Editar superconta.")
        if estimativas:
            if len(estimativas) == 1:
                f = estimativas[0]
                partes.append(f"A fatura de {f1_nome_competencia(f['competencia']).lower()} ainda não tem total "
                              f"informado: {formatar_moeda(f['valor'])} entram na previsão dela.")
            else:
                partes.append(f"Nas faturas ainda sem total informado ({f1_lista_de_meses(estimativas)}), a compra "
                              "entra na previsão.")
        if pendentes_no_plano:
            lista = f1_lista_de_meses(pendentes_no_plano)
            onde = (f"Na fatura de {lista}" if len(pendentes_no_plano) == 1 else
                    f"Nas {lista}" if len(pendentes_no_plano) > 3 else f"Nas faturas de {lista}")
            partes.append(f"{onde}, a compra entra com “Valor pendente” (conta zero até ser informada).")
        reabertas = [f for f in informadas if f["paga"] and f["acrescimo"] and adicionar]
        if reabertas:
            partes.append(f"A fatura de {f1_lista_de_meses(reabertas)} já está paga: com o acréscimo, volta a ficar "
                          "pendente pelo novo saldo. Os pagamentos continuam.")
        return " ".join(partes)

    def f1_linha_de_valor(rotulo, valor, negrito=False, data=None, complemento=None):
        """Rótulo à esquerda e valor à direita (diálogos de compra, 05/11)."""
        esquerda = [ft.Text(rotulo, size=14, color=cores.texto_principal,
                            weight=ft.FontWeight.BOLD if negrito else None)]
        if complemento:
            esquerda.append(ft.Text(complemento, size=12, color=cores.texto_secundario))
        return ft.Row(spacing=12, data=data, vertical_alignment=ft.CrossAxisAlignment.START, controls=[
            ft.Column(expand=True, spacing=0, controls=esquerda),
            ft.Text(f1_sem_quebrar_moeda(valor), size=14, color=cores.texto_principal,
                    weight=ft.FontWeight.BOLD if negrito else None)])

    def f1_dialogo_valor_maior(faturas, ocorrencias):
        """"Valor maior que o total da fatura" (título escolhido pela autora,
        05/11). O limite que vale é o das compras não detalhadas de cada fatura;
        o texto diz isso. `faturas`: as que não comportam a compra
        [{"competencia", "valor", "livre"}]; `ocorrencias`: quantas faturas a
        compra alcança. Nada foi gravado. D4 (13/11/2026): só "Revisar compra" -- sem "Adicionar como nova"
        (nenhuma confirmação aumenta o total durante o detalhamento)."""
        texto = lambda t, **k: ft.Text(f1_sem_quebrar_moeda(t), size=14,  # noqa: E731
                                       color=k.pop("cor", cores.texto_principal), **k)
        if len(faturas) == 1:
            f = faturas[0]
            if ocorrencias == 1:
                frase = (f"Esta fatura possui {formatar_moeda(f['livre'])} em compras não detalhadas, mas a compra "
                         f"informada é de {formatar_moeda(f['valor'])}.")
            else:
                frase = (f"A fatura de {f1_nome_competencia(f['competencia']).lower()} possui "
                         f"{formatar_moeda(f['livre'])} em compras não detalhadas, mas esta compra põe "
                         f"{formatar_moeda(f['valor'])} nela.")
            corpo = [texto(frase, data="f1_texto_valor_maior")]
        else:
            corpo = [texto(f"A compra não cabe nas compras não detalhadas de {len(faturas)} faturas:",
                           data="f1_texto_valor_maior")]
            for f in faturas:
                corpo.append(f1_linha_de_valor(
                    f"Fatura de {f1_nome_competencia(f['competencia']).lower()}", formatar_moeda(f["valor"]),
                    complemento=f1_sem_quebrar_moeda(f"Compras não detalhadas: {formatar_moeda(f['livre'])}"),
                    data=f"f1_fatura_sem_espaco_{f['competencia']}"))
        corpo.append(texto("Nada foi salvo. Detalhar não aumenta o total da fatura. Corrija o valor ou, se o total "
                           "da fatura mudou, revise-o em Editar superconta.", cor=cores.texto_secundario,
                           data="f1_orientacao_valor_maior"))

        page.show_dialog(ft.AlertDialog(
            modal=True, bgcolor=cores.fundo_dialogo, data="f1_dialogo_valor_maior",
            title=ft.Text("Valor maior que o total da fatura", color=cores.texto_principal),
            content=ft.Column(tight=True, spacing=10, width=420, controls=corpo), scrollable=len(faturas) > 6,
            actions=[
                ft.Button(content="Revisar compra", on_click=lambda e: page.pop_dialog(), bgcolor=cores.acao_primaria,
                          color=cores.texto_sobre_acao, data="f1_revisar_compra"),
            ],
        ))

    def f1_salvar_compra_nova(superconta_id, modo, gravar, planejar, ao_salvo, ao_recusar):
        """Grava a compra do formulário (simplificação de 05/11).
        Adicionar: grava direto (valor integral no total).
        Detalhar: só grava se couber nas compras não detalhadas de todas as
        faturas com total informado; senão, nada é gravado e o diálogo "Valor
        maior que o total da fatura" orienta a corrigir o valor ou revisar o
        total em Editar superconta (D4: sem "Adicionar como nova").
        `gravar(modo)` grava; `planejar(modo)` só lê."""
        erros = (supercontas.SupercontaError, database.ValorMenorQuePagoError, limites.LimiteDeCaracteresError)

        def executar(modo_da_gravacao):
            try:
                gravar(modo_da_gravacao)
            except supercontas.DetalhamentoAcimaDoDisponivelError as recusa:  # mudou entre o plano e a gravação
                f1_dialogo_valor_maior(recusa.faturas, len(recusa.faturas))
                return
            except erros as recusa:
                ao_recusar(recusa)
                return
            ao_salvo()

        if modo == "adicionar":
            executar("adicionar")
            return
        try:
            plano = planejar("detalhar")
        except erros as recusa:
            ao_recusar(recusa)
            return
        sem_espaco = [{"competencia": f["competencia"], "valor": f["valor"], "livre": f["livre"]}
                      for f in plano["faturas"] if f["diferenca"]]
        if sem_espaco:
            f1_dialogo_valor_maior(sem_espaco, len(plano["faturas"]))
            return
        executar("detalhar")

    def f1_mensagem_de_recusa(erro):
        if isinstance(erro, supercontas.TotalMenorQueLancamentosError):
            return (f"O total não pode ser menor que as compras desta fatura "
                    f"({formatar_moeda(erro.lancamentos)}).")
        return str(erro)

    # --------------------------------------------------------------
    #  Detalhes da superconta
    # --------------------------------------------------------------
    f1_estado = {"compras_recolhidas": False}

    # ==================================================================================================
    #  F1 À Vista, E5 (26/11/2026): telas da Superconta À Vista (referências prototipo_detalhes_avista.png e
    #  prototipo_adicionaravista.png; as regras prevalecem sobre as imagens). Peças reaproveitadas da F1:
    #  f1_exibir_detalhes, f1_faixa_de_valores, f1_mostrar_formulario, f1_rodape, os botões e os campos.
    # ==================================================================================================
    F1_FORMAS_VISUAL = {  # forma de pagamento: (rótulo, ícone, papel da cor do chip no módulo de cores)
        "debito": ("Débito", ft.Icons.CREDIT_CARD, "forma_debito"),
        "pix": ("Pix", ft.Icons.PIX, "forma_pix"),
        "dinheiro": ("Dinheiro", ft.Icons.LOCAL_ATM, "forma_dinheiro"),
    }

    def f1_chip_forma(forma):
        rotulo, icone, papel = F1_FORMAS_VISUAL.get(forma, ("—", ft.Icons.HELP_OUTLINE, "texto_secundario"))
        cor = getattr(cores, papel)
        return ft.Container(
            bgcolor=ft.Colors.with_opacity(0.18, cor), border_radius=10, padding=ft.Padding(8, 3, 10, 3),
            data="f1_chip_forma", content=ft.Row(tight=True, spacing=4, controls=[
                ft.Icon(icone, size=16, color=cores.texto_principal),
                ft.Text(rotulo, size=12, weight=ft.FontWeight.BOLD, color=cores.texto_principal)]))

    def f1_chip_avista():
        return ft.Container(
            bgcolor=ft.Colors.with_opacity(0.16, cores.acao_primaria), border_radius=10,
            padding=ft.Padding(10, 3, 10, 3), data="f1_chip_avista",
            content=ft.Text("À vista", size=13, weight=ft.FontWeight.BOLD, color=cores.acao_primaria))

    def f1_mes_aceita_compra(competencia):
        """D06: só há data válida para uma compra à vista num mês que já começou (nunca futura)."""
        return competencia <= date.today().isoformat()[:7]

    def f1_mostrar_detalhes_avista(sc, f, competencia, mes_inicio, periodo, largo):
        """Detalhes da Superconta À Vista numa competência: Pago (ou Sem compras), total e quantidade de
        compras, categoria e descrição, e a lista de compras (data, forma de pagamento, categoria, valor) com
        editar/excluir; Adicionar compra; Editar (nome e descrição) e Excluir a agrupadora."""
        superconta_id = sc["id"]
        categorias = f1_categorias()
        categoria = identificacao_categoria(categorias.get(sc["categoria_id"]))
        mes = f1_nome_competencia(competencia)
        compras = [l for l in f["lancamentos"] if not l["nao_detalhado"]]
        excluida = supercontas.situacao_da_competencia(superconta_id, competencia) == "excluida"

        def redesenhar():
            mostrar_detalhes_superconta(superconta_id, competencia, mes_inicio)

        def ir(delta):
            mostrar_detalhes_superconta(superconta_id, supercontas.somar_meses(competencia, delta), mes_inicio)

        def adicionar():
            f1_formulario_compra_avista(superconta_id, competencia, mes_inicio)

        cabecalho = ft.Row(controls=[ft.TextButton(
            content="Voltar", icon=ft.Icons.ARROW_BACK, on_click=lambda e: mostrar_tela_principal(mes_inicio),
            style=ft.ButtonStyle(color=cores.acao_primaria))])
        identificacao = ft.Row(spacing=16, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
            ft.Container(data="f1_avatar_superconta", content=avatar_categoria(categorias.get(sc["categoria_id"]), 64)),
            ft.Column(expand=True, spacing=4, controls=[
                ft.Row(wrap=True, spacing=10, run_spacing=4, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                       controls=[ft.Text(sc["nome"], size=22, weight=ft.FontWeight.BOLD, color=cores.texto_principal),
                                 f1_chip_avista()]),
                ft.Text(resumo_sem_quebra("Superconta", "Despesas já pagas", separador="  •  "), size=14,
                        color=cores.texto_secundario)])])
        sem_anterior = competencia <= periodo["inicial"]
        sem_proxima = periodo["ultima"] is not None and competencia >= periodo["ultima"]
        navegacao = ft.Row(alignment=ft.MainAxisAlignment.CENTER, data="f1_navegacao_faturas", controls=[
            ft.IconButton(icon=icone_com_nome(ft.Icons.CHEVRON_LEFT, "Mês anterior", cores.texto_secundario, 22),
                          icon_size=22, icon_color=cores.texto_secundario, data="f1_fatura_anterior",
                          disabled=sem_anterior, opacity=OPACIDADE_DESATIVADO if sem_anterior else 1.0,
                          tooltip="Primeira competência desta superconta" if sem_anterior else None,
                          on_click=lambda e: ir(-1)),
            ft.Text(mes, size=15, weight=ft.FontWeight.BOLD, color=cores.texto_principal, data="f1_competencia"),
            ft.IconButton(icon=icone_com_nome(ft.Icons.CHEVRON_RIGHT, "Próximo mês", cores.texto_secundario, 22),
                          icon_size=22, icon_color=cores.texto_secundario, data="f1_proxima_fatura",
                          disabled=sem_proxima, opacity=OPACIDADE_DESATIVADO if sem_proxima else 1.0,
                          tooltip="Superconta encerrada depois desta competência" if sem_proxima else None,
                          on_click=lambda e: ir(1)),
        ])
        if compras:
            chip = ft.Container(
                bgcolor=ft.Colors.with_opacity(0.12, cores.status_pago), border_radius=10,
                padding=ft.Padding(12, 8, 14, 8), data="f1_status_avista",
                content=ft.Row(tight=True, spacing=6, controls=[
                    ft.Icon(ft.Icons.CHECK, size=18, color=cores.texto_pilula_pago),
                    ft.Text("Pago", size=14, weight=ft.FontWeight.BOLD, color=cores.texto_pilula_pago)]))
        else:
            chip = ft.Container(
                bgcolor=ft.Colors.with_opacity(0.12, cores.texto_secundario), border_radius=10,
                padding=ft.Padding(14, 10, 14, 10), data="f1_status_sem_compras",
                content=ft.Text("Sem compras", size=14, weight=ft.FontWeight.BOLD, color=cores.texto_principal))

        def cartao(icone, rotulo, valor, data=None, largura_total=False, cor_valor=None):
            texto_rotulo = ft.Text(rotulo, size=14, color=cores.texto_secundario)
            texto_valor = ft.Text(valor, size=17, weight=ft.FontWeight.BOLD, color=cor_valor or cores.texto_principal,
                                  data=f"{data}_valor" if data else None)
            textos = (ft.Row(expand=True, spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                ft.Container(width=LARGURA_ROTULO_DETALHES, content=texto_rotulo),
                ft.Column(expand=True, spacing=2, controls=[texto_valor])]) if largo
                else ft.Column(expand=True, spacing=2, controls=[texto_rotulo, texto_valor]))
            return ft.Container(
                col={"xs": 12} if largura_total else {"xs": 12, "lg": 6}, data=data, bgcolor=cores.fundo_card,
                border=ft.Border.all(1, cores.borda_suave), border_radius=12, padding=14,
                content=ft.Row(spacing=14, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                               controls=[f1_circulo(icone), textos]))

        quantidade = len(compras)
        grade = ft.ResponsiveRow(spacing=12, run_spacing=12, data="f1_grade_avista", controls=[
            cartao(ft.Icons.SHOPPING_CART_OUTLINED, "Total das compras", formatar_moeda(f["total"]),
                   data="f1_cartao_total"),
            cartao(ft.Icons.FORMAT_LIST_BULLETED, "Quantidade de compras", str(quantidade),
                   data="f1_cartao_quantidade"),
            cartao(ft.Icons.FOLDER_OUTLINED, "Categoria", categoria["nome"], data="f1_cartao_categoria",
                   largura_total=True),
            cartao(ft.Icons.NOTES, "Descrição", sc["descricao"] or TEXTO_SEM_DESCRICAO, largura_total=True,
                   cor_valor=None if sc["descricao"] else cores.texto_secundario),
        ])
        avisos = []
        if excluida:
            avisos.append(f1_aviso(
                f"{mes} foi excluído desta superconta: ela não aparece em Início neste mês. Uma compra registrada "
                "aqui volta a mostrá-la.", data="f1_aviso_mes_excluido"))

        def chip_categoria(lancamento):
            cat = categorias.get(lancamento["categoria_efetiva_id"])
            cor = (cat or {}).get("cor") or cores.sem_categoria
            texto = f"{(cat or {}).get('icone') or ''} {cat['nome'] if cat else 'Sem categoria'}".strip()
            return ft.Container(
                bgcolor=ft.Colors.with_opacity(0.18, cor), border_radius=10, padding=ft.Padding(10, 3, 10, 3),
                tooltip="Categoria herdada da superconta" if lancamento["categoria_herdada"] else None,
                data="f1_chip_categoria_avista",
                content=ft.Text(texto, size=12, weight=ft.FontWeight.BOLD, color=cores.texto_principal))

        def acoes(l):
            return ft.Row(tight=True, spacing=0, data=f"f1_acoes_compra_{l['id']}", controls=[
                ft.IconButton(icon=icone_com_nome(ft.Icons.EDIT_OUTLINED, f"Editar compra {l['nome']}",
                                                  cores.texto_secundario, 20),
                              icon_size=20, icon_color=cores.texto_secundario, tooltip="Editar compra",
                              data=f"f1_editar_compra_{l['id']}",
                              on_click=lambda e, i=l["id"]: f1_formulario_compra_avista(
                                  superconta_id, competencia, mes_inicio, conta_id=i)),
                ft.IconButton(icon=icone_com_nome(ft.Icons.DELETE_OUTLINE, f"Excluir compra {l['nome']}",
                                                  cores.texto_secundario, 20),
                              icon_size=20, icon_color=cores.texto_secundario, tooltip="Excluir compra",
                              data=f"f1_excluir_compra_{l['id']}",
                              on_click=lambda e, c=l: f1_excluir_compra_avista(c, redesenhar)),
            ])

        tabela = f1_cabecalho_em_uma_linha(page.width)  # tabela a partir de 960 px, como a lista do crédito

        def rotulo(texto, peso, alinhamento=ft.TextAlign.LEFT):
            return ft.Container(expand=peso, content=ft.Text(texto, size=12, weight=ft.FontWeight.BOLD,
                                                             color=cores.texto_secundario, text_align=alinhamento))

        linhas = []
        for l in compras:
            nome = ft.Text(l["nome"], size=14, weight=ft.FontWeight.BOLD, color=cores.texto_principal)
            data_txt = ft.Text(f1_data_br(l["data_compra"]) if l["data_compra"] else "—", size=13,
                               color=cores.texto_principal, data="f1_data_compra_avista")
            valor = ft.Text(formatar_moeda(l["valor"]), size=14, weight=ft.FontWeight.BOLD,
                            color=cores.texto_principal, text_align=ft.TextAlign.RIGHT, data="f1_valor_compra_avista")
            if tabela:
                conteudo = ft.Row(spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                    ft.Container(expand=3, content=ft.Row(spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                                          controls=[avatar_categoria(categorias.get(l["categoria_efetiva_id"]), 36),
                                                                    ft.Container(expand=True, content=nome)])),
                    ft.Container(expand=2, content=data_txt),
                    ft.Container(expand=2, content=ft.Row(controls=[f1_chip_forma(l["forma_pagamento"])])),
                    ft.Container(expand=2, content=ft.Row(controls=[chip_categoria(l)])),
                    ft.Container(expand=2, alignment=ft.Alignment.CENTER_RIGHT, content=valor),
                    ft.Container(expand=1, alignment=ft.Alignment.CENTER, content=acoes(l))])
            else:
                conteudo = ft.Column(spacing=6, controls=[
                    ft.Row(spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                        avatar_categoria(categorias.get(l["categoria_efetiva_id"]), 36),
                        ft.Container(expand=True, content=nome), valor]),
                    # Os chips quebram linha dentro da própria área; os botões ficam à direita, fora dela
                    # (um `expand` dentro de uma linha com `wrap` não tem tamanho definido no Flutter).
                    ft.Row(spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                        ft.Container(expand=True, content=ft.Row(
                            wrap=True, spacing=8, run_spacing=4, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[data_txt, f1_chip_forma(l["forma_pagamento"]), chip_categoria(l)])),
                        acoes(l)])])
            # AV04 (27/11/2026): o toque na linha abre a edição da compra (que também serve para consultar
            # os detalhes, inclusive a descrição), como na lista da superconta em crédito; o lápis continua
            # como alternativa e a lixeira segue independente (o toque nos botões não chega à linha).
            linhas.append(ft.Container(data=f"f1_compra_{l['id']}", padding=ft.Padding(4, 8, 4, 8),
                                       on_click=lambda e, i=l["id"]: f1_formulario_compra_avista(
                                           superconta_id, competencia, mes_inicio, conta_id=i),
                                       border=ft.Border(top=ft.BorderSide(1, cores.divisor)), content=conteudo))
        if not compras:
            linhas.append(ft.Container(padding=ft.Padding(4, 10, 4, 4), content=ft.Text(
                f"Nenhuma compra em {mes.lower()}.", size=13, color=cores.texto_secundario, data="f1_sem_fatura")))
        if f1_mes_aceita_compra(competencia):
            botao_adicionar = ft.OutlinedButton(content="Adicionar compra", icon=ft.Icons.ADD,
                                                data="f1_adicionar_compra", on_click=lambda e: adicionar(),
                                                style=ft.ButtonStyle(color=cores.acao_primaria,
                                                                     side=ft.BorderSide(1, cores.acao_primaria)))
        else:  # D06: um mês que ainda não começou não tem data de compra válida
            botao_adicionar = ft.Text("Compras à vista são registradas a partir do dia da compra.", size=12,
                                      color=cores.texto_secundario, data="f1_avista_mes_futuro")
        titulo_compras = ft.Column(spacing=0, tight=True, controls=[
            ft.Text("Compras relacionadas", size=17, weight=ft.FontWeight.BOLD, color=cores.texto_principal,
                    data="f1_titulo_compras"),
            ft.Text(f"{quantidade} {'compra' if quantidade == 1 else 'compras'}", size=13,
                    color=cores.texto_secundario, data="f1_quantidade_compras")])
        # Janela larga: título à esquerda e o botão na outra ponta (referência); estreita: o botão embaixo.
        cabecalho_compras = (ft.Row(spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[titulo_compras, botao_adicionar])
                             if tabela else ft.Column(spacing=8, controls=[titulo_compras, botao_adicionar]))
        cabecalho_colunas = ft.Container(padding=ft.Padding(4, 8, 4, 6), data="f1_cabecalho_colunas_avista",
                                         content=ft.Row(spacing=8, controls=[
            rotulo("Nome da compra", 3), rotulo("Data", 2), rotulo("Forma de pagamento", 2), rotulo("Categoria", 2),
            rotulo("Valor", 2, ft.TextAlign.RIGHT), rotulo("Ações", 1, ft.TextAlign.CENTER)]))
        cartao_compras = ft.Container(
            data="f1_compras_relacionadas", bgcolor=cores.fundo_card, border=ft.Border.all(1, cores.borda_suave),
            border_radius=12, padding=ft.Padding(14, 10, 14, 10),
            content=ft.Column(spacing=0, controls=[
                ft.Container(padding=ft.Padding(0, 0, 0, 8), content=cabecalho_compras),
                *([cabecalho_colunas] if tabela and compras else []), *linhas]))
        botoes = ft.Row(alignment=ft.MainAxisAlignment.CENTER, spacing=16, controls=[
            ft.Button(content="Editar", icon=ft.Icons.EDIT_OUTLINED, width=140, bgcolor=cores.acao_primaria,
                      color=cores.texto_sobre_acao, data="f1_editar_superconta",
                      on_click=lambda e: f1_editar_informacoes_gerais(superconta_id, competencia, mes_inicio)),
            ft.Button(content="Excluir", icon=ft.Icons.DELETE_OUTLINE, width=140, bgcolor=cores.acao_destrutiva,
                      color=cores.texto_sobre_acao, data="f1_excluir_superconta",
                      on_click=lambda e: f1_excluir_superconta(superconta_id, competencia, sc["nome"], mes_inicio)),
        ])
        f1_exibir_detalhes(superconta_id, competencia, mes_inicio, [
            cabecalho, identificacao, navegacao, ft.Row(controls=[chip]), *avisos, grade, cartao_compras,
            ft.Divider(color=cores.divisor), botoes], largo)

    def f1_formulario_compra_avista(superconta_id, competencia, mes_inicio=None, conta_id=None):
        """Adicionar compra / Editar compra da Superconta À Vista (referência prototipo_adicionaravista.png):
        Nome, Valor, Categoria (opcional; sem ela, herda "Compras à vista"), Data da compra (dentro do mês e
        até hoje, D06), Forma de pagamento (Débito, Pix ou Dinheiro; Débito já escolhido, D05) e Descrição."""
        page.overlay.clear()
        page.padding = 0
        mes_inicio = mes_inicio or tuple(map(int, competencia.split("-")))
        sc = supercontas.obter_superconta(superconta_id)
        f = supercontas.obter_fatura(superconta_id, competencia)
        lancamento = supercontas.obter_lancamento(conta_id) if conta_id is not None else None
        editando = lancamento is not None

        def voltar():
            mostrar_detalhes_superconta(superconta_id, competencia, mes_inicio)

        ano, mes = map(int, competencia.split("-"))
        primeiro = date(ano, mes, 1)
        ultimo = min(date(ano, mes, monthrange(ano, mes)[1]), date.today())
        inicial = (date.fromisoformat(lancamento["data_compra"]) if editando and lancamento["data_compra"]
                   else ultimo)
        data_escolhida = {"valor": inicial}

        campo_nome = ft.TextField(label="Nome da compra", hint_text="Ex.: Supermercado",
                                  value=lancamento["nome"] if editando else "", color=cores.texto_principal,
                                  data="f1_nome_compra_avista", **estilo_campo_criacao(ft.Icons.DESCRIPTION_OUTLINED))
        campo_valor = ft.TextField(label="Valor da compra", hint_text="0,00", keyboard_type=ft.KeyboardType.NUMBER,
                                   value=f"{lancamento['valor']:.2f}".replace(".", ",") if editando else "",
                                   color=cores.texto_principal, prefix=ft.Text("R$ ", size=15, color=cores.texto_secundario),
                                   data="f1_valor_compra_avista", **estilo_campo_criacao(ft.Icons.PAYMENTS_OUTLINED))
        f1_campo_monetario(campo_valor)
        campo_descricao = ft.TextField(label="Descrição (opcional)", hint_text=f"Até {limites.LIMITE_DESCRICAO} caracteres",
                                       value=(lancamento["descricao"] or "") if editando else "", multiline=True,
                                       min_lines=2, max_lines=8, color=cores.texto_principal,
                                       data="f1_descricao_compra_avista", **estilo_campo_criacao(ft.Icons.NOTES))
        ligar_contador_interno(campo_nome, "nome_conta", limites.LIMITE_NOME_CONTA, "f1_contador_nome_compra_avista")
        ligar_contador_interno(campo_descricao, "descricao", limites.LIMITE_DESCRICAO,
                               "f1_contador_descricao_compra_avista")
        categoria_original = lancamento["categoria_id"] if editando else None
        campo_categoria = ft.Dropdown(
            label="Categoria", value=str(categoria_original) if categoria_original is not None else "",
            options=[o for o in montar_opcoes_categoria(categoria_original) if o.key != SENTINELA_NOVA_CATEGORIA],
            color=cores.texto_principal, expand=True, border_radius=RAIO_EDICAO, border_width=1,
            focused_border_width=2, text_size=15,
            leading_icon=ft.Icon(ft.Icons.SELL_OUTLINED, size=20, color=cores.texto_secundario),
            data="f1_categoria_compra_avista", **estilo_lista())
        categoria_com_info = f1_categoria_com_informacao(sc, campo_categoria)
        campo_forma = ft.Dropdown(
            label="Forma de pagamento", value=lancamento["forma_pagamento"] if editando else
            supercontas.FORMA_PAGAMENTO_INICIAL,
            options=[ft.dropdown.Option(key=chave, text=rotulo)
                     for chave, (rotulo, _, _) in F1_FORMAS_VISUAL.items()],
            color=cores.texto_principal, expand=True, border_radius=RAIO_EDICAO, border_width=1,
            focused_border_width=2, text_size=15,
            leading_icon=ft.Icon(ft.Icons.CREDIT_CARD, size=20, color=cores.texto_secundario),
            data="f1_forma_pagamento", **estilo_lista())

        def ao_escolher_data(e):
            if e.control.value:
                data_escolhida["valor"] = e.control.value.date()
                campo_data.value = data_escolhida["valor"].strftime("%d/%m/%Y")
                page.update()

        seletor = criar_seletor_data(first_date=primeiro, last_date=ultimo, on_change=ao_escolher_data)
        page.overlay.append(seletor)

        def abrir_calendario(e):
            seletor.value = min(max(data_escolhida["valor"], primeiro), ultimo)
            page.show_dialog(seletor)

        campo_data = ft.TextField(
            label="Data da compra", read_only=True, can_request_focus=False, color=cores.texto_principal,
            value=data_escolhida["valor"].strftime("%d/%m/%Y"), on_click=abrir_calendario, data="f1_data_compra_avista",
            suffix_icon=ft.IconButton(icon=icone_com_nome(ft.Icons.CALENDAR_MONTH, "Escolher data da compra",
                                                          cores.acao_primaria),
                                      icon_color=cores.acao_primaria, data="f1_escolher_data_compra_avista",
                                      on_click=abrir_calendario),
            **estilo_campo_criacao(ft.Icons.EVENT_OUTLINED))
        quantidade = len([l for l in f["lancamentos"] if not l["nao_detalhado"]])
        contexto = f1_faixa_de_valores([
            (ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED, "Superconta", sc["nome"]),
            (ft.Icons.CALENDAR_MONTH, "Mês", f1_nome_competencia(competencia)),
            (ft.Icons.SHOPPING_CART_OUTLINED, "Compras no mês", str(quantidade)),
            (ft.Icons.PAYMENTS_OUTLINED, "Total das compras", formatar_moeda(f["total"])),
        ], data="f1_contexto_compra_avista")
        erro = ft.Text("", color=cores.texto_erro, size=12, data="f1_erro_compra_avista")

        def salvar():
            nome = (campo_nome.value or "").strip()
            valor = parse_valor(campo_valor.value)
            descricao = limites.normalizar_descricao(campo_descricao.value)
            categoria_id = int(campo_categoria.value) if campo_categoria.value else None
            erro.value = ("Digite um nome para a compra." if not nome else
                          erro_de_limite("nome_conta", nome, limites.LIMITE_NOME_CONTA)
                          or erro_de_limite("descricao", descricao, limites.LIMITE_DESCRICAO)
                          or ("Informe um valor válido." if valor is None else "")
                          or ("Escolha a forma de pagamento." if not campo_forma.value else ""))
            if erro.value:
                page.update()
                return
            data_iso = data_escolhida["valor"].isoformat()
            try:
                if editando:
                    supercontas.editar_compra_avista(conta_id, nome, valor, data_iso, campo_forma.value,
                                                     categoria_id=categoria_id, descricao=descricao)
                else:
                    supercontas.adicionar_compra_avista(superconta_id, competencia, nome, valor, data_iso,
                                                        campo_forma.value, categoria_id=categoria_id,
                                                        descricao=descricao)
            except (supercontas.SupercontaError, limites.LimiteDeCaracteresError) as recusa:
                erro.value = str(recusa)
                page.update()
                return
            voltar()

        meia = {"xs": 12, "sm": 6}
        grade = ft.ResponsiveRow(data="f1_grade_compra_avista", spacing=12, run_spacing=12,
                                 vertical_alignment=ft.CrossAxisAlignment.START, controls=[
            ft.Container(col=12, content=contexto),
            ft.Container(col=12, content=campo_nome),
            ft.Container(col=meia, content=campo_valor),
            ft.Container(col=meia, content=categoria_com_info),
            ft.Container(col=meia, content=campo_data),
            ft.Container(col=meia, content=ft.Row(controls=[campo_forma])),
            ft.Container(col=12, content=campo_descricao),
        ])
        rodape = f1_rodape(erro, [
            f1_botao_cancelar(voltar, {"xs": 5, "sm": 4, "md": 3}),
            f1_botao_principal("Salvar alterações" if editando else "Salvar compra", ft.Icons.SAVE_OUTLINED, salvar,
                               {"xs": 7, "sm": 6, "md": 4}, data="f1_salvar_compra_avista"),
        ], "f1_rodape_compra_avista")
        f1_mostrar_formulario(f1_cabecalho_613("Editar compra" if editando else "Adicionar compra", voltar,
                                               "f1_cabecalho_compra_avista"),
                              [grade], rodape, "f1_compra_avista")

    def f1_editar_informacoes_gerais(superconta_id, competencia, mes_inicio=None, ao_voltar=None):
        """Editar superconta só com as informações gerais (nome e descrição), no padrão da edição em crédito
        (campos na largura toda, contador e lápis, categoria fixa com cadeado, acesso às compras, resumo no
        painel verde-claro, "Salvar alterações" só com alteração válida):
          * AV05 (27/11/2026): a edição da Superconta À Vista -- sem vencimento, total manual, saldo devedor,
            parcelamento, recorrência, compras não detalhadas ou pagamentos;
          * E3-3 revista (27/11/2026): a superconta em crédito numa competência sem fatura -- a agrupadora é
            permanente, então nome e descrição se editam também no mês vazio. Só a superconta muda (nome e
            descrição valem para todas as competências): nenhuma fatura, valor ou vencimento é criado ou
            alterado."""
        page.overlay.clear()
        page.padding = 0
        mes_inicio = mes_inicio or tuple(map(int, competencia.split("-")))
        sc = supercontas.obter_superconta(superconta_id)
        f = supercontas.obter_fatura(superconta_id, competencia)
        avista = sc["modalidade"] == "avista"
        compras = [l for l in f["lancamentos"] if not l["nao_detalhado"]] if f["existe"] else []
        total = f["total"] if f["existe"] else 0.0
        mes = f1_nome_competencia(competencia).lower()

        def detalhes():
            mostrar_detalhes_superconta(superconta_id, competencia, mes_inicio)

        def voltar():
            (ao_voltar or detalhes)()

        def botao_lapis(nome, ao_clicar):
            return ft.IconButton(icon=icone_com_nome(ft.Icons.EDIT_OUTLINED, nome, cores.texto_secundario, 20),
                                 icon_size=20, icon_color=cores.texto_secundario, tooltip=nome, on_click=ao_clicar)

        def focar(campo):
            async def ao_clicar(e):
                await campo.focus()
            return ao_clicar

        campo_nome = ft.TextField(label="Nome da superconta", value=sc["nome"], color=cores.texto_principal,
                                  data="f1_nome_edicao_superconta", **f1_estilo(ft.Icons.DESCRIPTION_OUTLINED))
        descricao_original = sc["descricao"]
        campo_descricao = ft.TextField(label="Descrição (opcional)", value=descricao_original or "",
                                       hint_text=f"Até {limites.LIMITE_DESCRICAO} caracteres", multiline=True,
                                       min_lines=2, max_lines=8, color=cores.texto_principal,
                                       data="f1_descricao_edicao_superconta", **f1_estilo(ft.Icons.NOTES))
        campo_categoria = f1_campo_categoria_fixa(sc["modalidade"], "f1_categoria_edicao_superconta")
        quantidade = len(compras)
        texto_quantidade = f"{quantidade} {'compra' if quantidade == 1 else 'compras'}"
        campo_compras = ft.TextField(
            label="Compras relacionadas", read_only=True, can_request_focus=False, multiline=True, min_lines=1,
            max_lines=3, color=cores.texto_principal, data="f1_compras_edicao_superconta",
            value=(resumo_sem_quebra(texto_quantidade, f"Total: {formatar_moeda(total)}", separador="  •  ")
                   if compras else f"Nenhuma compra em {mes}"),
            suffix_icon=ft.IconButton(
                icon=icone_com_nome(ft.Icons.CHEVRON_RIGHT, "Gerenciar compras", cores.acao_primaria, 24),
                icon_size=24, icon_color=cores.acao_primaria, tooltip="Gerenciar compras",
                data="f1_gerenciar_compras_campo", on_click=lambda e: detalhes()),
            on_click=lambda e: detalhes(), **f1_estilo(ft.Icons.LAYERS_OUTLINED))
        nota = ft.Text(
            "Na superconta à vista, o total do mês é sempre a soma das compras, já pagas. Nome e descrição valem "
            "para todas as competências." if avista else
            f"Sem compras em {mes}: não há fatura, vencimento nem pagamento neste mês. Nome e descrição valem "
            "para todas as faturas.", size=12, color=cores.texto_secundario, data="f1_nota_resumo_edicao")
        resumo = f1_faixa_de_valores([
            (ft.Icons.FORMAT_LIST_BULLETED, "Quantidade de compras", str(quantidade)),
            (ft.Icons.SHOPPING_CART_OUTLINED, "Total das compras", formatar_moeda(total)) if avista else
            (ft.Icons.PAYMENTS_OUTLINED, "Valor total da fatura", formatar_moeda(total)),
        ], data="f1_resumo_edicao_superconta",
            titulo=f1_titulo_com_mes("Resumo da competência", competencia, "f1_titulo_resumo_edicao"))
        resumo.content.controls.append(nota)
        erro = ft.Text("", color=cores.texto_erro, size=12)

        def ha_alteracao():
            # Mesma lógica da edição em crédito: só nome e descrição contam; voltar ao original desabilita.
            return ((campo_nome.value or "").strip() != sc["nome"]
                    or limites.normalizar_descricao(campo_descricao.value)
                    != limites.normalizar_descricao(descricao_original))

        def atualizar(e=None):
            f1_habilitar(botao_salvar, ha_alteracao())
            page.update()

        def salvar():
            if not ha_alteracao():  # nada a gravar (o botão já fica desabilitado)
                return
            nome = (campo_nome.value or "").strip()
            descricao = limites.normalizar_descricao(campo_descricao.value)
            erro.value = ("Digite um nome para a superconta." if not nome else
                          erro_de_limite("nome_conta", nome, limites.LIMITE_NOME_CONTA)
                          or erro_de_limite("descricao", descricao, limites.LIMITE_DESCRICAO) or "")
            if erro.value:
                page.update()
                return
            try:
                supercontas.editar_superconta(superconta_id, competencia, nome, descricao=descricao)
            except (supercontas.SupercontaError, limites.LimiteDeCaracteresError) as recusa:
                erro.value = f1_mensagem_de_recusa(recusa)
                page.update()
                return
            hoje = date.today()
            mensagem = montar_mensagem_alteracao(sc["nome"], nome, total, total, hoje, hoje,
                                                 descricao_antiga=descricao_original, descricao_nova=descricao) or ""
            f1_dialogo_alteracao_salva([frase for frase in (
                mensagem, "Nome e descrição valem para todas as competências." if avista else
                "Nome e descrição valem para todas as faturas.") if frase], detalhes)

        ligar_contador_interno(campo_nome, "nome_conta", limites.LIMITE_NOME_CONTA, "f1_contador_nome_superconta",
                               ao_mudar=atualizar,
                               extras=[botao_lapis("Editar nome da superconta", focar(campo_nome))])
        ligar_contador_interno(campo_descricao, "descricao", limites.LIMITE_DESCRICAO,
                               "f1_contador_descricao_superconta", ao_mudar=atualizar,
                               extras=[botao_lapis("Editar descrição", focar(campo_descricao))])
        botao_salvar = f1_botao_principal("Salvar alterações", ft.Icons.SAVE_OUTLINED, salvar,
                                          {"xs": 12, "sm": 4, "md": 3}, data="f1_salvar_superconta")
        rodape = f1_rodape(erro, [
            f1_botao_cancelar(voltar, {"xs": 6, "sm": 3, "md": 2}),
            f1_botao_contorno("Gerenciar compras", ft.Icons.LAYERS_OUTLINED, detalhes, {"xs": 6, "sm": 5, "md": 3},
                              data="f1_gerenciar_compras"),
            botao_salvar,
        ], "f1_rodape_editar_superconta")
        f1_mostrar_formulario(f1_cabecalho("Editar superconta", voltar), [
            ft.ResponsiveRow(data="f1_grade_editar_superconta", spacing=12, run_spacing=12,
                             vertical_alignment=ft.CrossAxisAlignment.START, controls=[
                ft.Container(col=12, content=campo_nome),
                ft.Container(col={"xs": 12, "md": 6}, content=campo_categoria),
                ft.Container(col={"xs": 12, "md": 6}, content=campo_compras),
                ft.Container(col=12, content=campo_descricao),
                ft.Container(col=12, content=resumo),
            ]),
        ], rodape, "f1_editar_superconta")
        atualizar()

    def f1_excluir_compra_avista(lancamento, ao_concluir):
        """D07: exclusão definitiva da compra à vista; o total do mês é recalculado, sem estorno."""
        identificacao = (f"{lancamento['nome']}: {formatar_moeda(lancamento['valor'])}"
                         f"{', ' + f1_data_br(lancamento['data_compra']) if lancamento.get('data_compra') else ''}.")

        def excluir(e):
            page.pop_dialog()
            try:
                supercontas.excluir_lancamento(lancamento["id"], "somente")
            except supercontas.SupercontaError as recusa:
                mostrar_aviso_pagamentos(f"Não foi possível excluir: {recusa}", titulo="Nada foi excluído")
                return
            ao_concluir()

        page.show_dialog(ft.AlertDialog(
            modal=True, bgcolor=cores.fundo_dialogo, data="f1_dialogo_excluir_compra_avista",
            title=ft.Text("Excluir compra", color=cores.texto_principal),
            content=ft.Column(tight=True, spacing=8, width=400, controls=[
                ft.Text(identificacao, size=14, weight=ft.FontWeight.BOLD, color=cores.texto_principal),
                ft.Text("A exclusão é definitiva: a compra sai e o total do mês é recalculado. Não há estorno.",
                        size=13, color=cores.texto_secundario)]),
            actions=[
                ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                              style=ft.ButtonStyle(color=cores.acao_primaria)),
                ft.Button(content="Excluir", bgcolor=cores.acao_destrutiva, color=cores.texto_sobre_acao,
                          data="f1_confirmar_excluir_compra_avista", on_click=excluir)]))

    def f1_cartoes_previstos(cartao, f):
        """AC05.9 (11/12/2026): no mês de crédito ainda sem fatura, Fechamento e Vencimento PREVISTOS pela regra
        única da competência -- só calendário: nenhuma fatura é criada e nenhum valor aparece. Sem padrão
        vigente no mês, o fechamento fica "Não informado"."""
        if f["modalidade"] != "credito":
            return []
        fechamento = f["fechamento"]
        situacao = F1_SITUACAO_DO_CICLO.get(fechamento.get("situacao"))
        return [
            cartao(ft.Icons.EVENT_AVAILABLE_OUTLINED, "Fechamento",
                   f1_data_br(fechamento["data"]) if fechamento["data"] else "Não informado",
                   data="f1_cartao_fechamento",
                   cor_valor=None if fechamento["data"] else cores.texto_secundario,
                   complemento=" · ".join(t for t in ("Previsto", situacao) if t) if fechamento["data"] else
                   "Sem fechamento configurado para este mês"),
            cartao(ft.Icons.CALENDAR_MONTH, "Vencimento", f1_data_br(f["data_vencimento"]),
                   data="f1_cartao_vencimento_previsto", complemento="Previsto"),
        ]

    def f1_mostrar_mes_sem_compras(sc, f, competencia, mes_inicio, categorias, categoria, largo, topo,
                                   adicionar_compra):
        """E3 (D02/D08): competência do período sem fatura -- R$ 0,00, "Sem compras", sem vencimento e sem
        pagamentos, com "Adicionar compra", Editar (só nome e descrição; E3-3 revista em 27/11) e a exclusão.
        Numa competência excluída ("Somente este mês"), o
        mesmo cartão e o aviso de que a superconta não aparece em Início nesse mês até um novo registro (D09)."""
        mes = f1_nome_competencia(competencia).lower()
        excluida = supercontas.situacao_da_competencia(sc["id"], competencia) == "excluida"
        chip = ft.Container(
            bgcolor=ft.Colors.with_opacity(0.12, cores.texto_secundario), border_radius=10,
            padding=ft.Padding(14, 10, 14, 10), data="f1_status_sem_compras",
            content=ft.Text("Sem compras", size=14, weight=ft.FontWeight.BOLD, color=cores.texto_principal))

        def cartao(icone, rotulo, valor, data=None, largura_total=False, cor_valor=None, complemento=None):
            texto_rotulo = ft.Text(rotulo, size=14, color=cores.texto_secundario)
            conteudo = [ft.Text(valor, size=17, weight=ft.FontWeight.BOLD, color=cor_valor or cores.texto_principal)]
            if complemento:
                conteudo.append(ft.Text(complemento, size=12, color=cores.texto_secundario))
            textos = (ft.Row(expand=True, spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                ft.Container(width=LARGURA_ROTULO_DETALHES, content=texto_rotulo),
                ft.Column(expand=True, spacing=2, controls=conteudo)]) if largo
                else ft.Column(expand=True, spacing=2, controls=[texto_rotulo, *conteudo]))
            return ft.Container(
                col={"xs": 12} if largura_total else {"xs": 12, "lg": 6}, data=data, bgcolor=cores.fundo_card,
                border=ft.Border.all(1, cores.borda_suave), border_radius=12, padding=14,
                content=ft.Row(spacing=14, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                               controls=[f1_circulo(icone), textos]))

        grade = ft.ResponsiveRow(spacing=12, run_spacing=12, data="f1_grade_sem_compras", controls=[
            cartao(ft.Icons.PAYMENTS_OUTLINED, "Valor total da fatura", formatar_moeda(0), data="f1_cartao_total",
                   complemento="Sem compras neste mês"),
            cartao(ft.Icons.FOLDER_OUTLINED, "Categoria", categoria["nome"], data="f1_cartao_categoria",
                   cor_valor=cores.texto_sem_categoria if categoria["sem_categoria"] else None),
            *f1_cartoes_previstos(cartao, f),
            cartao(ft.Icons.NOTES, "Descrição", sc["descricao"] or TEXTO_SEM_DESCRICAO, largura_total=True,
                   cor_valor=None if sc["descricao"] else cores.texto_secundario),
        ])
        avisos = []
        if excluida:
            avisos.append(f1_aviso(
                f"{mes.capitalize()} foi excluído desta superconta: ela não aparece em Início neste mês. "
                "Uma compra registrada aqui volta a mostrá-la.", data="f1_aviso_mes_excluido"))
        compras = ft.Container(
            data="f1_compras_relacionadas", bgcolor=cores.fundo_card, border=ft.Border.all(1, cores.borda_suave),
            border_radius=12, padding=14,
            content=ft.Column(spacing=10, horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                ft.Text("Compras relacionadas", size=17, weight=ft.FontWeight.BOLD, color=cores.texto_principal,
                        data="f1_titulo_compras"),
                ft.Text(f"Nenhuma compra em {mes}.", size=13, color=cores.texto_secundario, data="f1_sem_fatura"),
                ft.OutlinedButton(content="Adicionar compra", icon=ft.Icons.ADD, data="f1_adicionar_compra",
                                  on_click=lambda e: adicionar_compra(),
                                  style=ft.ButtonStyle(color=cores.acao_primaria))]))
        # E3-3 revista (27/11/2026): Editar também no mês vazio -- só nome e descrição, sem criar fatura.
        botoes = ft.Row(alignment=ft.MainAxisAlignment.CENTER, spacing=16, controls=[
            ft.Button(content="Editar", icon=ft.Icons.EDIT_OUTLINED, width=140, bgcolor=cores.acao_primaria,
                      color=cores.texto_sobre_acao, data="f1_editar_superconta",
                      on_click=lambda e: f1_editar_informacoes_gerais(sc["id"], competencia, mes_inicio)),
            ft.Button(content="Excluir", icon=ft.Icons.DELETE_OUTLINE, width=140, bgcolor=cores.acao_destrutiva,
                      color=cores.texto_sobre_acao, data="f1_excluir_superconta",
                      on_click=lambda e: f1_excluir_superconta(sc["id"], competencia, sc["nome"], mes_inicio))])
        f1_exibir_detalhes(sc["id"], competencia, mes_inicio, [
            *topo, ft.Row(controls=[chip]), *avisos, grade, compras, ft.Divider(color=cores.divisor), botoes], largo)

    def mostrar_detalhes_superconta(superconta_id, competencia, mes_inicio=None):
        """Detalhes da superconta numa competência (decisões 7 e 8): padrão dos
        Detalhes de conta comum da 6.11 + navegação entre faturas, compras
        relacionadas, resumo detalhado/não detalhado/total e parcelas futuras."""
        page.controls.clear()
        page.overlay.clear()
        page.padding = 0
        mes_inicio = mes_inicio or tuple(map(int, competencia.split("-")))
        supercontas.gerar_e_sincronizar(usuario_atual["id"], competencia)
        try:
            sc = supercontas.obter_superconta(superconta_id)
        except supercontas.SupercontaNaoEncontradaError:
            mostrar_tela_principal(mes_inicio)
            return
        # E3 (D08/D10): a navegação vai da competência inicial até a última ativa (com encerramento); um mês
        # fora desse período abre o limite mais próximo.
        periodo = supercontas.periodo_da_superconta(superconta_id)
        if competencia < periodo["inicial"]:
            competencia = periodo["inicial"]
        elif periodo["ultima"] and competencia > periodo["ultima"]:
            competencia = periodo["ultima"]
        f = supercontas.obter_fatura(superconta_id, competencia)
        if sc["modalidade"] == "avista":  # E5: Detalhes da Superconta À Vista
            f1_mostrar_detalhes_avista(sc, f, competencia, mes_inicio, periodo, rotulo_ao_lado_em_detalhes(page.width))
            return
        categorias = f1_categorias()
        categoria = identificacao_categoria(categorias.get(sc["categoria_id"]))
        largo = rotulo_ao_lado_em_detalhes(page.width)
        # Tabela de quatro colunas a partir de 960 px (06/11): é quando os 10% da
        # coluna Ações (>= 83 px) comportam os dois botões de ícone (2 x 40 px).
        # Abaixo, a apresentação compacta (nome e valor em cima; categoria e
        # ações embaixo).
        lista_larga = f1_cabecalho_em_uma_linha(page.width)

        def redesenhar():
            mostrar_detalhes_superconta(superconta_id, competencia, mes_inicio)

        def ir(delta):
            mostrar_detalhes_superconta(superconta_id, supercontas.somar_meses(competencia, delta), mes_inicio)

        def voltar():
            mostrar_tela_principal(mes_inicio)

        def adicionar_compra():
            mostrar_registrar_compra(superconta_id, competencia, mes_inicio, modo="adicionar")

        def detalhar_compra():
            """A MESMA ação do botão "Detalhar compra" e da linha "Compras não
            detalhadas" (05/11): o formulário de compra no modo detalhar; sem
            compras não detalhadas, só a orientação."""
            if database.centavos_de(f["nao_detalhado"]) <= 0:
                f1_dialogo_sem_nao_detalhado(competencia, f, adicionar_compra)
                return
            mostrar_registrar_compra(superconta_id, competencia, mes_inicio, modo="detalhar")

        # --- Identificação ------------------------------------------------
        # Etapa 1B (Observação 12): o MESMO avatar da linha da superconta em Início (avatar_categoria, com a
        # categoria completa de f1_dados_da_linha): emoji, cor, realce e o círculo neutro sem categoria.
        circulo = ft.Container(data="f1_avatar_superconta",
                               content=avatar_categoria(categorias.get(sc["categoria_id"]), 64))
        identificacao = ft.Row(spacing=16, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
            circulo,
            ft.Column(expand=True, spacing=2, controls=[
                ft.Text(sc["nome"], size=22, weight=ft.FontWeight.BOLD, color=cores.texto_principal),
                ft.Text(resumo_sem_quebra(categoria["nome"], "Superconta", separador="  •  "), size=14,
                        color=cores.texto_sem_categoria if categoria["sem_categoria"] else cores.texto_secundario),
            ]),
        ])

        # --- Navegação entre faturas (decisão 7) -------------------------
        sem_anterior = competencia <= periodo["inicial"]
        sem_proxima = periodo["ultima"] is not None and competencia >= periodo["ultima"]
        navegacao = ft.Row(alignment=ft.MainAxisAlignment.CENTER, data="f1_navegacao_faturas", controls=[
            ft.IconButton(icon=icone_com_nome(ft.Icons.CHEVRON_LEFT, "Fatura anterior", cores.texto_secundario, 22),
                          icon_size=22, icon_color=cores.texto_secundario, data="f1_fatura_anterior",
                          disabled=sem_anterior, opacity=OPACIDADE_DESATIVADO if sem_anterior else 1.0,
                          tooltip="Primeira competência desta superconta" if sem_anterior else None,
                          on_click=lambda e: ir(-1)),
            ft.Text(f"Fatura de {f1_nome_competencia(competencia).lower()}", size=15, weight=ft.FontWeight.BOLD,
                    color=cores.texto_principal, data="f1_competencia"),
            ft.IconButton(icon=icone_com_nome(ft.Icons.CHEVRON_RIGHT, "Próxima fatura", cores.texto_secundario, 22),
                          icon_size=22, icon_color=cores.texto_secundario, data="f1_proxima_fatura",
                          disabled=sem_proxima, opacity=OPACIDADE_DESATIVADO if sem_proxima else 1.0,
                          tooltip="Superconta encerrada depois desta competência" if sem_proxima else None,
                          on_click=lambda e: ir(1)),
        ])
        cabecalho = ft.Row(controls=[
            ft.TextButton(content="Voltar", icon=ft.Icons.ARROW_BACK, on_click=lambda e: voltar(),
                          style=ft.ButtonStyle(color=cores.acao_primaria)),
        ])

        if not f["existe"]:
            f1_mostrar_mes_sem_compras(sc, f, competencia, mes_inicio, categorias, categoria, largo,
                                       [cabecalho, identificacao, navegacao], adicionar_compra)
            return

        situacao = supercontas.situacao_da_fatura(superconta_id, competencia)

        # --- Status e pagamento (só as funções da F1, B3) -----------------
        conta_status = {"status": f["status"], "data_pagamento": f["data_pagamento"],
                        "data_vencimento": f["data_vencimento"]}
        status = status_para_detalhes(conta_status, date.today())
        cor_status, cor_texto_status = {
            "pago": (cores.status_pago, cores.texto_pilula_pago),
            "atrasado": (cores.status_atrasado, cores.status_atrasado),
            "pendente": (cores.status_pendente, cores.texto_pilula_pendente),
        }[status["status"]]
        chip_status = ft.Container(
            bgcolor=ft.Colors.with_opacity(0.12, cor_status), border_radius=10, padding=ft.Padding(14, 10, 14, 10),
            content=ft.Text(status["rotulo"], size=14, weight=ft.FontWeight.BOLD, color=cor_texto_status),
        )

        def recusar_por_conciliacao(parcial=False):
            mostrar_aviso_pagamentos(str(supercontas.FaturaPendenteDeConciliacaoError(f["excedente"], parcial=parcial)),
                                     titulo="Compras acima do total")

        pendentes = f["compras_com_valor_pendente"]

        def pagamento_parcial(e):
            # D4 (7.3/7.5): com compras acima do total, só parciais MENORES que o saldo (nenhuma quitação
            # integral). D1 (4.3/4.4): com valor pendente, parciais até o saldo conhecido, inclusive igual;
            # sem saldo conhecido (total R$ 0,00), só "Verificar valor pendente".
            saldo = situacao["saldo_centavos"]
            if f["pendente_conciliacao"] and saldo <= 1:
                recusar_por_conciliacao(parcial=True)
                return
            if pendentes and saldo <= 0:
                f1_dialogo_so_verificar(pendentes, competencia, mes_inicio)
                return
            mostrar_dialogo_pagamento_parcial(
                f["conta_id"], sc["nome"], situacao, redesenhar, descricao_opcional=True,
                maximo_centavos=saldo - 1 if f["pendente_conciliacao"] else None,
                motivo_do_maximo="há compras acima do total informado" if f["pendente_conciliacao"] else None,
                quitacao_incompleta=f1_quitacao_incompleta(f),
                registrar_pagamento=lambda _conta_id, centavos, data, saldo_esperado_centavos=None, descricao=None:
                supercontas.registrar_pagamento_da_fatura(superconta_id, competencia, centavos, data,
                                                          saldo_esperado_centavos, descricao=descricao))

        def desmarcar(e):
            if situacao["ativos"]:
                mostrar_dialogo_desfazer_pagamentos(f["conta_id"], redesenhar)
                return
            try:
                database.marcar_conta_como_pendente(f["conta_id"])
            except database.PagamentosRegistradosError as recusa:
                mostrar_aviso_pagamentos(str(recusa))
                return
            redesenhar()

        if status["status"] == "pago":
            controles_status = [chip_status, ft.OutlinedButton(
                content=status["acao"], icon=ft.Icons.UNDO, on_click=desmarcar,
                style=ft.ButtonStyle(color=cores.acao_primaria))]
        else:
            controles_status = [
                chip_status,
                ft.Button(content=status["acao"], icon=ft.Icons.CHECK, bgcolor=cores.acao_pagamento,
                          color=cores.texto_sobre_pagamento, data="f1_marcar_como_paga",
                          on_click=lambda e: f1_pagar_fatura_inteira(superconta_id, competencia, redesenhar,
                                                                     mes_inicio)),
                ft.OutlinedButton(content="Registrar pagamento parcial", icon=ft.Icons.PAYMENTS_OUTLINED,
                                  data="f1_pagamento_parcial", on_click=pagamento_parcial,
                                  style=ft.ButtonStyle(color=cores.acao_primaria)),
            ]
        linha_status = ft.Row(wrap=True, spacing=10, run_spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                              controls=controles_status)

        # --- Compras acima do total (decisão 9; D4, 13/11/2026) --------------
        # Só por ocorrência gerada depois (D4, 7.2): a compra fica na competência, o total não sobe sozinho e
        # nada vira "não detalhado" negativo. A regularização é a edição explícita do total (Editar
        # superconta) ou a revisão das compras -- sem o atalho "Acrescentar a diferença ao total".
        conciliacao = []
        if f["pendente_conciliacao"]:
            def editar_total(e):
                mostrar_editar_superconta(superconta_id, competencia, mes_inicio)

            def revisar(e):
                f1_estado["compras_recolhidas"] = False
                redesenhar()  # a lista de compras fica aberta para a revisão
                mostrar_aviso_pagamentos(
                    f"As compras somam {formatar_moeda(f['total_lancamentos'])} e o total informado é "
                    f"{formatar_moeda(f['total'])}. Use o lápis para corrigir o valor ou a lixeira para excluir as "
                    "compras que já estavam incluídas, em \"Compras relacionadas\". Se o total da fatura mudou, "
                    "revise-o em Editar superconta.", titulo="Revisar as compras")

            if f["status"] == "pago":  # D4 (7.4): continua paga em relação ao total informado
                consequencia = ("A fatura continua paga em relação ao total informado. Ao corrigir o total, o saldo "
                                "e o status são recalculados; os pagamentos registrados são mantidos.")
            else:  # D4 (7.3)
                consequencia = ("Enquanto a diferença não for resolvida, a fatura não pode ser quitada por inteiro; "
                                "pagamentos parciais menores que o saldo continuam possíveis.")
            conciliacao = [f1_aviso(
                f"Compras acima do total: as compras somam {formatar_moeda(f['total_lancamentos'])}, "
                f"{formatar_moeda(f['excedente'])} acima do total informado ({formatar_moeda(f['total'])}). "
                f"O total não foi alterado. {consequencia}",
                data="f1_aviso_conciliacao",
                controles_extras=[ft.Row(wrap=True, spacing=10, run_spacing=8, controls=[
                    ft.Button(content="Editar total da fatura", bgcolor=cores.acao_primaria,
                              color=cores.texto_sobre_acao, on_click=editar_total, data="f1_editar_total_excedente"),
                    ft.OutlinedButton(content="Revisar as compras", on_click=revisar,
                                      style=ft.ButtonStyle(color=cores.aviso_texto,
                                                           side=ft.BorderSide(1, cores.aviso_texto))),
                ])])]

        # --- Compras com valor pendente (Etapa 1C, Obs. 15; R8 da 6.12) -----
        aviso_pendentes = []
        if pendentes:
            nomes = ", ".join(f"“{p['nome']}”" for p in pendentes)
            quantidade_p = len(pendentes)
            # D1/D2: o total conhecido pode ser pago; paga, a fatura continua com este aviso (e sem ✓) até
            # o último valor ser informado.
            if f["status"] == "pago":
                complemento_p = ("Os pagamentos cobrem o total conhecido; quando o valor for informado, o saldo "
                                 "é recalculado e os pagamentos registrados são mantidos.")
            elif f["pendente_conciliacao"]:  # C2 (13/11/2026): com excedente, nada de oferecer a quitação (D4)
                complemento_p = ("Esta fatura também tem valores detalhados acima do total informado: revise o "
                                 "total da fatura antes de realizar a quitação integral.")
            elif database.centavos_de(f["total"]) == 0:
                complemento_p = "Ainda não há valor conhecido a pagar."
            else:
                complemento_p = "A fatura pode ser paga pelo total conhecido; a pendência continua até o valor ser informado."
            aviso_pendentes = [f1_aviso(
                (f"{'1 compra desta fatura está' if quantidade_p == 1 else f'{quantidade_p} compras desta fatura estão'}"
                 f" com valor pendente: {nomes}. O total mostra só os valores já informados. Informe "
                 f"{'o valor' if quantidade_p == 1 else 'os valores'} pelo lápis da compra. {complemento_p}"),
                data="f1_aviso_valores_pendentes")]

        # --- Cartões -------------------------------------------------------
        def celula(icone, rotulo, valor, complemento=None, largura_total=False, texto_longo=False,
                   cor_valor=None, acao=None, data=None):
            conteudo = [] if valor is None else [ft.Text(valor, size=17, color=cor_valor or cores.texto_principal,
                                                         weight=None if texto_longo else ft.FontWeight.BOLD)]
            if complemento:
                conteudo.append(ft.Text(complemento, size=12, color=cores.texto_secundario,
                                        data=f"{data}_complemento" if data else None))
            texto_rotulo = ft.Text(rotulo, size=14, color=cores.texto_secundario)
            if largo:
                textos = ft.Row(expand=True, spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                    ft.Container(width=LARGURA_ROTULO_DETALHES, content=texto_rotulo),
                    ft.Column(expand=True, spacing=2, controls=conteudo)])
            else:
                textos = ft.Column(expand=True, spacing=2, controls=[texto_rotulo, *conteudo])
            controles = [f1_circulo(icone), textos]
            if acao is not None:
                controles.append(acao)
            return ft.Container(
                col={"xs": 12} if largura_total else {"xs": 12, "lg": 6}, data=data,
                bgcolor=cores.fundo_card, border=ft.Border.all(1, cores.borda_suave), border_radius=12, padding=14,
                content=ft.Row(spacing=14, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=controles),
            )

        lupa_compras_futuras = ft.IconButton(
            icon=icone_com_nome(ft.Icons.SEARCH, "Ver compras futuras", cores.acao_primaria, 22),
            icon_size=22, icon_color=cores.acao_primaria, tooltip="Ver compras futuras", data="f1_ver_compras_futuras",
            style=ft.ButtonStyle(side=ft.BorderSide(1, cores.acao_primaria)),
            on_click=lambda e: f1_mostrar_compras_futuras(superconta_id, competencia))
        # Compras futuras (06/11): compras distintas -- não parcelas nem ocorrências
        # -- com parcela ou ocorrência depois desta fatura. Os três números já vêm
        # de obter_fatura (parceladas e recorrentes são conjuntos disjuntos).
        quantidade_futuras = (f["compras_com_parcelas_futuras"] + f["recorrencias_com_termino"]
                              + f["recorrencias_sem_termino"])
        grade = ft.ResponsiveRow(spacing=12, run_spacing=12, controls=[
            celula(ft.Icons.PAYMENTS_OUTLINED, "Valor total da fatura",
                   TEXTO_VALOR_PENDENTE if pendentes and not database.centavos_de(f["total"])
                   else formatar_moeda(f["total"]),
                   complemento=" · ".join(texto for texto in (
                       "Estimativa: soma das compras previstas" if f["estimativa"] else None,
                       (f"+{len(pendentes)} {'compra' if len(pendentes) == 1 else 'compras'} com valor pendente"
                        if pendentes else None)) if texto) or None, data="f1_cartao_total"),
            # Sino 6.16 (grade aprovada): Valor | Saldo; Fechamento | Vencimento. O "Total pago" sai daqui -- ele
            # continua no cabeçalho de "Pagamentos registrados".
            celula(ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED, "Saldo devedor",
                   formatar_moeda(pagamentos.reais(situacao["saldo_centavos"]))),
            f1_cartao_do_fechamento(celula, f["fechamento"]),
            celula(ft.Icons.CALENDAR_MONTH, "Vencimento", f1_data_br(f["data_vencimento"]),
                   complemento="Vence hoje" if status["vence_hoje"] else None),
            # 06/11: Categoria (à esquerda) e Compras futuras (à direita) na terceira
            # linha; a Descrição continua em largura total.
            celula(ft.Icons.FOLDER_OUTLINED, "Categoria", categoria["nome"], data="f1_cartao_categoria",
                   cor_valor=cores.texto_sem_categoria if categoria["sem_categoria"] else None),
            celula(ft.Icons.UPCOMING_OUTLINED, "Compras futuras", None,
                   complemento=f"{quantidade_futuras} {'compra futura' if quantidade_futuras == 1 else 'compras futuras'}",
                   acao=lupa_compras_futuras, data="f1_compras_futuras"),
            celula(ft.Icons.NOTES, "Descrição", sc["descricao"] or TEXTO_SEM_DESCRICAO, largura_total=True,
                   texto_longo=True, cor_valor=None if sc["descricao"] else cores.texto_secundario),
        ])

        # --- Compras relacionadas -----------------------------------------
        compras = [l for l in f["lancamentos"] if not l["nao_detalhado"]]

        def chip_categoria(categoria_id, nome_padrao="Sem categoria", herdada=False):
            cat = categorias.get(categoria_id)
            cor = (cat or {}).get("cor") or cores.sem_categoria
            return ft.Container(
                bgcolor=ft.Colors.with_opacity(0.18, cor), border_radius=10, padding=ft.Padding(10, 3, 10, 3),
                tooltip="Categoria herdada da superconta" if herdada else None,
                content=ft.Text(cat["nome"] if cat else nome_padrao, size=12, weight=ft.FontWeight.BOLD,
                                color=cores.texto_principal, data="f1_texto_categoria"))

        def botao_de_linha(icone, nome, dica, data, ao_clicar):
            return ft.IconButton(icon=icone_com_nome(icone, nome, cores.texto_secundario, 20), icon_size=20,
                                 icon_color=cores.texto_secundario, tooltip=dica, data=data,
                                 on_click=lambda e: ao_clicar())

        def acoes_da_compra(l):
            # Lápis e lixeira visíveis na linha (pedido de 03/11), no lugar do menu ⋮.
            return ft.Row(tight=True, spacing=0, data=f"f1_acoes_compra_{l['id']}", controls=[
                botao_de_linha(ft.Icons.EDIT_OUTLINED, f"Editar compra {l['nome']}", "Editar compra",
                               f"f1_editar_compra_{l['id']}", lambda: mostrar_editar_compra(l["id"], mes_inicio)),
                botao_de_linha(ft.Icons.DELETE_OUTLINE, f"Excluir compra {l['nome']}", "Excluir compra",
                               f"f1_excluir_compra_{l['id']}", lambda: f1_excluir_compra(l, redesenhar)),
            ])

        # Colunas da lista (06/11, aprovado pela autora): Nome da compra |
        # Categoria | Valor | Ações = 30% | 30% | 30% | 10% da largura útil
        # (pesos 3 : 3 : 3 : 1, sem espaço entre as colunas), as mesmas no
        # cabeçalho e em todas as linhas. O tipo de conta saiu só desta lista
        # (continua nos formulários e nas lupas de parcelas e recorrências).
        # Conteúdo alinhado ao início de cada coluna; Ações (ícones e rótulo)
        # centralizadas. No Valor, o bloco "R$ + número" tem largura constante
        # na lista (LARGURA_VALOR), alinhado ao início da coluna.
        #
        # Valor em duas áreas (aprovado em 06/11): "R$" numa área de largura
        # fixa e o número alinhado à direita numa área que comporta até
        # 9.999,99, de modo que, nessa faixa, o "R$" fica sempre na mesma
        # posição e os centavos terminam juntos. Acima disso, a área do número
        # cresce para a esquerda e empurra o "R$" (só naquela linha); na
        # janela larga, a folga à esquerda da coluna comporta até 999.999,99
        # sem alargar a coluna. Valores ainda maiores alargam a coluna da
        # lista toda (nunca cortam nem invadem a coluna vizinha). Na janela
        # estreita o valor fica ao lado do nome (flexível): só a linha do valor
        # acima de 9.999,99 cresce, para não apertar o nome das demais.
        # Larguras estimadas por excesso (Roboto, 15 px, negrito).
        PESO_NOME, PESO_CATEGORIA, PESO_VALOR, PESO_ACOES = 3, 3, 3, 1
        # Respiro à direita do nome e do chip: textos longos quebram antes da
        # borda da coluna, sem encostar na seguinte.
        RESPIRO_COLUNA = 12

        def coluna(conteudo, peso, data=None, alinhamento=ft.Alignment.CENTER_LEFT):
            return ft.Container(expand=peso, data=data, alignment=alinhamento, content=conteudo)

        LARGURA_RS, ESPACO_RS, LARGURA_MARCA, FOLGA_VALOR = 22, 6, 24, 24
        LARGURA_VALOR_PENDENTE = 112  # "Valor pendente" (14 px, itálico) inteiro na janela estreita (Etapa 1C)

        def largura_numero(texto):
            return sum(9.5 if c.isdigit() else 5.0 for c in texto)

        def so_numero(valor):
            return formatar_moeda(valor)[len("R$ "):]

        LARGURA_NUMERO = largura_numero("9.999,99")
        valores_da_lista = [l["valor"] for l in f["lancamentos"]] + [f["nao_detalhado"]]
        maior_numero = max([LARGURA_NUMERO, *(largura_numero(so_numero(v)) for v in valores_da_lista)])
        tem_quitada = any(l["quitada"] for l in f["lancamentos"])
        largura_marca = LARGURA_MARCA if tem_quitada else 0
        LARGURA_VALOR = largura_marca + LARGURA_RS + ESPACO_RS + max(
            LARGURA_NUMERO + (FOLGA_VALOR if lista_larga else 0), maior_numero)
        def largura_estreita(valor):
            return largura_marca + LARGURA_RS + ESPACO_RS + max(LARGURA_NUMERO, largura_numero(so_numero(valor)))

        # Onde o "R$" começa nas linhas até 9.999,99 (o rótulo "Valor" fica em cima dele).
        INICIO_RS = LARGURA_VALOR - largura_marca - ESPACO_RS - LARGURA_NUMERO - LARGURA_RS

        def celula_de_valor(valor, quitada, pendente=False):
            if pendente:  # Etapa 1C (Obs. 15; V5 da 6.12): "Valor pendente", nunca "R$ 0,00"
                return ft.Container(width=None, alignment=ft.Alignment.CENTER_RIGHT, data="f1_valor_pendente",
                                    content=ft.Text(TEXTO_VALOR_PENDENTE, size=14, italic=True,
                                                    color=cores.texto_secundario, no_wrap=True))
            numero = so_numero(valor)
            marca = (ft.Icon(ft.Icons.CHECK_CIRCLE, size=18, color=cores.controle_pago,
                             semantics_label="Quitada nesta fatura") if quitada else None)
            simbolo = ft.Semantics(exclude_semantics=True, content=ft.Container(
                width=LARGURA_RS, alignment=ft.Alignment.CENTER_LEFT, data="f1_valor_simbolo",
                content=ft.Text("R$", size=15, weight=ft.FontWeight.BOLD, color=cores.texto_principal, no_wrap=True)))
            area_numero = ft.Container(
                width=ESPACO_RS + max(LARGURA_NUMERO, largura_numero(numero)), alignment=ft.Alignment.CENTER_RIGHT,
                data="f1_valor_numero",
                content=ft.Text(numero, size=15, weight=ft.FontWeight.BOLD, color=cores.texto_principal,
                                text_align=ft.TextAlign.RIGHT, no_wrap=True, semantics_label=formatar_moeda(valor)))
            areas = [simbolo, area_numero]
            if largura_marca:
                areas.append(ft.Container(width=largura_marca, alignment=ft.Alignment.CENTER_RIGHT,
                                          data="f1_valor_marca", content=marca))
            return ft.Row(tight=True, spacing=0, alignment=ft.MainAxisAlignment.END,
                          vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=areas)

        def linha_compra(icone_ou_avatar, nome, chip, valor, quitada, menu, ao_clicar, data, dica=None, pendente=False):
            # M02 (25/11/2026): a compra (conta descendente) recebe o avatar pronto da categoria
            # (avatar_categoria, o mesmo das contas comuns em Início); só a linha "Compras não
            # detalhadas", que não é uma compra, continua com o ícone de ação no círculo neutro.
            avatar = icone_ou_avatar if isinstance(icone_ou_avatar, ft.Control) else ft.Container(
                width=36, height=36, border_radius=18, alignment=ft.Alignment.CENTER,
                bgcolor=ft.Colors.with_opacity(0.10, cores.detalhes_icone),
                content=ft.Icon(icone_ou_avatar, size=20, color=cores.texto_principal))
            celula_valor = celula_de_valor(valor, quitada, pendente)
            if lista_larga:
                conteudo = ft.Row(spacing=0, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                    coluna(ft.Row(spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                        avatar, ft.Container(expand=True, padding=ft.Padding(0, 0, RESPIRO_COLUNA, 0), content=nome)]),
                        PESO_NOME, "f1_coluna_nome"),
                    coluna(ft.Container(padding=ft.Padding(0, 0, RESPIRO_COLUNA, 0), content=chip),
                           PESO_CATEGORIA, "f1_coluna_categoria"),
                    coluna(ft.Container(width=LARGURA_VALOR, alignment=ft.Alignment.CENTER_RIGHT, content=celula_valor),
                           PESO_VALOR, "f1_coluna_valor"),
                    coluna(menu, PESO_ACOES, "f1_coluna_acoes", ft.Alignment.CENTER)])
            else:
                # Janela estreita (abaixo de 960 px): nome e valor em destaque na
                # primeira linha; categoria embaixo, com lápis e lixeira à direita.
                conteudo = ft.Row(spacing=10, vertical_alignment=ft.CrossAxisAlignment.START, controls=[
                    avatar,
                    ft.Column(expand=True, spacing=2, controls=[
                        ft.Row(spacing=8, vertical_alignment=ft.CrossAxisAlignment.START, controls=[
                            ft.Container(expand=True, padding=ft.Padding(0, 2, 0, 0), data="f1_coluna_nome",
                                         content=nome),
                            ft.Container(data="f1_coluna_valor",
                                         width=LARGURA_VALOR_PENDENTE if pendente else largura_estreita(valor),
                                         padding=ft.Padding(0, 2, 0, 0),
                                         alignment=ft.Alignment.CENTER_RIGHT, content=celula_valor)]),
                        ft.Row(spacing=4, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                            ft.Container(expand=True, content=ft.Row(
                                wrap=True, spacing=8, run_spacing=4, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                controls=[ft.Container(data="f1_coluna_categoria", content=chip)])),
                            ft.Container(data="f1_coluna_acoes", content=menu)])])])
            return ft.Container(data=data, padding=ft.Padding(4, 8, 4, 8), on_click=ao_clicar, tooltip=dica,
                                border=ft.Border(top=ft.BorderSide(1, cores.divisor)), content=conteudo)

        linhas_compras = []
        for l in f["lancamentos"]:
            nome = ft.Text(l["nome"], size=14, weight=ft.FontWeight.BOLD, color=cores.texto_principal)
            if l["nao_detalhado"]:
                nome = ft.Text(spans=[ft.TextSpan(l["nome"], style=ft.TextStyle(weight=ft.FontWeight.BOLD))],
                               value=None, size=14, color=cores.texto_principal)
            cat = categorias.get(l["categoria_efetiva_id"])
            # M02: categoria efetiva da compra -- a própria; sem ela, a herdada (regra da F1), a mesma do chip
            # ao lado; sem nenhuma, o avatar padrão de "sem categoria" (avatar_categoria(None)).
            linhas_compras.append(linha_compra(
                avatar_categoria(cat, 36), nome,
                chip_categoria(l["categoria_efetiva_id"], herdada=l["categoria_herdada"]), l["valor"], l["quitada"], acoes_da_compra(l),
                lambda e, cid=l["id"]: mostrar_editar_compra(cid, mes_inicio), f"f1_compra_{l['id']}",
                pendente=l["valor_pendente"]))

        # "Compras não detalhadas" (05/11; antes "+ <superconta>"): o saldo da
        # fatura ainda não identificado em compras. Só a apresentação mudou: o
        # valor, a categoria herdada nos gráficos e os identificadores são os
        # mesmos. A linha e o ícone abrem Detalhar compra (a mesma ação do botão).
        tem_nao_detalhado = database.centavos_de(f["nao_detalhado"]) > 0
        menu_mais = ft.Row(tight=True, spacing=0, controls=[botao_de_linha(
            ft.Icons.PLAYLIST_ADD, "Detalhar compras não detalhadas", "Detalhar compra",
            "f1_acoes_nao_detalhado", detalhar_compra),
            # Na tabela larga, o ícone fica centralizado na coluna Ações; na
            # compacta, continua na posição do lápis (o espaço de 40 px é o da lixeira).
            *([] if lista_larga else [ft.Container(width=40)])])
        nome_mais = ft.Text("Compras não detalhadas", size=14, weight=ft.FontWeight.BOLD,
                            color=cores.texto_principal, data="f1_nome_nao_detalhado")
        linhas_compras.append(linha_compra(
            ft.Icons.ADD_CIRCLE_OUTLINE, nome_mais,
            chip_categoria(sc["categoria_id"], nome_padrao="Sem categoria"),
            f["nao_detalhado"], False, menu_mais, lambda e: detalhar_compra(), "f1_linha_nao_detalhado",
            dica="Toque para detalhar" if tem_nao_detalhado else "Nada a detalhar nesta fatura"))

        recolhidas = f1_estado["compras_recolhidas"]

        def alternar_compras(e):
            f1_estado["compras_recolhidas"] = not f1_estado["compras_recolhidas"]
            redesenhar()

        quantidade = len(compras)
        # Cabeçalho (05/11): título à esquerda e os dois botões à direita, na
        # mesma linha. A frase que explicava a diferença saiu; as dicas dos
        # botões continuam. Em janela estreita, os botões descem para a linha
        # de baixo, alinhados à direita (Row com wrap, sem expand).
        titulo_compras = ft.Row(spacing=4, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
            ft.IconButton(icon=icone_com_nome(ft.Icons.EXPAND_MORE if not recolhidas else ft.Icons.CHEVRON_RIGHT,
                                              "Recolher compras" if not recolhidas else "Mostrar compras",
                                              cores.acao_primaria, 24),
                          icon_size=24, icon_color=cores.acao_primaria, data="f1_recolher_compras",
                          on_click=alternar_compras),
            ft.Column(spacing=0, tight=True, controls=[
                ft.Text("Compras relacionadas", size=17, weight=ft.FontWeight.BOLD, color=cores.texto_principal,
                        data="f1_titulo_compras"),
                ft.Text(f"{quantidade} {'compra detalhada' if quantidade == 1 else 'compras detalhadas'}", size=13,
                        color=cores.texto_secundario, data="f1_quantidade_compras")])])
        # Na janela estreita, os dois com a mesma largura: empilhados, ficam
        # alinhados (cabe o texto mais longo, "Adicionar compra", com o ícone).
        LARGURA_BOTAO_ESTREITO = 190
        ESPACO_ABAIXO_DOS_BOTOES = 12
        uma_linha = f1_cabecalho_em_uma_linha(page.width)
        botoes_compras = ft.Row(
            wrap=not uma_linha, tight=uma_linha, spacing=10, run_spacing=8, alignment=ft.MainAxisAlignment.CENTER,
            data="f1_botoes_compras",
            controls=[
                ft.OutlinedButton(content="Adicionar compra", icon=ft.Icons.ADD, data="f1_adicionar_compra",
                                  width=None if lista_larga else LARGURA_BOTAO_ESTREITO,
                                  tooltip="Despesa nova: o valor é somado ao total da fatura.",
                                  on_click=lambda e: adicionar_compra(),
                                  style=ft.ButtonStyle(color=cores.acao_primaria)),
                ft.OutlinedButton(content="Detalhar compra", icon=ft.Icons.PLAYLIST_ADD, data="f1_detalhar_compra",
                                  width=None if lista_larga else LARGURA_BOTAO_ESTREITO,
                                  tooltip="Compra que já está no total: usa as compras não detalhadas.",
                                  on_click=lambda e: detalhar_compra(),
                                  style=ft.ButtonStyle(color=cores.acao_primaria))])
        # Botões centralizados na largura total do cartão (06/11): com espaço,
        # na linha do título, entre duas áreas de mesma proporção (o título
        # ocupa a da esquerda, a da direita fica vazia), o que põe o centro dos
        # botões no centro do cartão. Sem espaço para o título caber na área
        # da esquerda, os botões descem para a linha de baixo, centralizados.
        if uma_linha:
            cabecalho_compras = ft.Row(spacing=0, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                       data="f1_cabecalho_compras", controls=[
                ft.Container(expand=1, content=titulo_compras, data="f1_area_titulo"),
                botoes_compras,
                ft.Container(expand=1, data="f1_area_simetrica")])
        else:
            cabecalho_compras = ft.Column(spacing=6, data="f1_cabecalho_compras", controls=[
                titulo_compras, ft.Container(alignment=ft.Alignment.CENTER, content=botoes_compras,
                                             data="f1_area_botoes")])

        def rotulo_coluna(texto, alinhamento=ft.TextAlign.LEFT):
            return ft.Text(texto, size=12, weight=ft.FontWeight.BOLD, color=cores.texto_secundario,
                           text_align=alinhamento)

        # Nomes das colunas, só em janela larga (na estreita, cada linha já
        # diz o que é cada informação pela posição).
        cabecalho_colunas = ft.Container(
            padding=ft.Padding(4, 6, 4, 6), data="f1_cabecalho_colunas",
            content=ft.Row(spacing=0, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                coluna(rotulo_coluna("Nome da compra"), PESO_NOME, "f1_rotulo_nome"),
                coluna(rotulo_coluna("Categoria"), PESO_CATEGORIA, "f1_rotulo_categoria"),
                coluna(ft.Container(width=LARGURA_VALOR, padding=ft.Padding(INICIO_RS, 0, 0, 0),
                                    content=rotulo_coluna("Valor")), PESO_VALOR, "f1_rotulo_valor"),
                coluna(rotulo_coluna("Ações", ft.TextAlign.CENTER), PESO_ACOES, "f1_rotulo_acoes",
                       ft.Alignment.CENTER)]))
        cartao_compras = ft.Container(
            data="f1_compras_relacionadas", bgcolor=cores.fundo_card, border=ft.Border.all(1, cores.borda_suave),
            border_radius=12, padding=ft.Padding(14, 8, 14, 8),
            content=ft.Column(spacing=0, controls=[
                # 06/11: 12 px abaixo dos botões (antes 8) + 6 px do cabeçalho das colunas;
                # medido nas capturas, ~20-25 px entre a borda dos botões e o texto dos
                # nomes das colunas. Recolhida, a seção mantém os 8 px de antes.
                ft.Container(padding=ft.Padding(0, 0, 0, 8 if recolhidas else ESPACO_ABAIXO_DOS_BOTOES),
                             content=cabecalho_compras, data="f1_area_cabecalho_compras"),
                *([] if recolhidas else ([cabecalho_colunas] if lista_larga else []) + linhas_compras)]),
        )

        # --- Resumo (fora da lista, decisão visual) ------------------------
        total_destaque = ft.Text(formatar_moeda(f["total"]), size=22, weight=ft.FontWeight.BOLD,
                                 color=cores.texto_principal, data="f1_total_da_fatura")
        resumo = f1_faixa_de_valores([
            (ft.Icons.DESCRIPTION_OUTLINED, "Valor detalhado das compras", formatar_moeda(f["detalhado"])),
            (ft.Icons.LAYERS_OUTLINED, "Compras não detalhadas", formatar_moeda(f["nao_detalhado"])),
            (ft.Icons.CREDIT_CARD, "Total da fatura", total_destaque),
        ], data="f1_resumo_fatura")

        historico = secao_pagamentos_registrados(situacao, largo, redesenhar, f1_quitacao_incompleta(f))
        botoes = ft.Row(alignment=ft.MainAxisAlignment.CENTER, spacing=16, controls=[
            ft.Button(content="Editar", icon=ft.Icons.EDIT_OUTLINED, width=140, bgcolor=cores.acao_primaria,
                      color=cores.texto_sobre_acao, data="f1_editar_superconta",
                      on_click=lambda e: mostrar_editar_superconta(superconta_id, competencia, mes_inicio)),
            ft.Button(content="Excluir", icon=ft.Icons.DELETE_OUTLINE, width=140, bgcolor=cores.acao_destrutiva,
                      color=cores.texto_sobre_acao, data="f1_excluir_superconta",
                      on_click=lambda e: f1_excluir_superconta(superconta_id, competencia, sc["nome"], mes_inicio)),
        ])
        f1_exibir_detalhes(superconta_id, competencia, mes_inicio, [
            cabecalho, identificacao, navegacao, linha_status, *conciliacao, *aviso_pendentes, grade, cartao_compras,
            resumo,
            historico, ft.Divider(color=cores.divisor), botoes], largo)

    def f1_cabecalho_em_uma_linha(largura):
        """Compras relacionadas (06/11): título e botões na mesma linha só
        quando o título cabe na área à esquerda dos botões centralizados
        (cartão de ~910 px em janela de 1000 px; título ~230 px, botões ~400 px).
        É também o limite da tabela de quatro colunas (30/30/30/10): a partir
        daqui os 10% de Ações comportam os dois ícones."""
        return largura is not None and largura >= 960

    def f1_exibir_detalhes(superconta_id, competencia, mes_inicio, controles, largo):
        tela = ft.Container(padding=ft.Padding(20, 32, 20, 24), content=ft.Column(
            data="f1_tela_detalhes_superconta", horizontal_alignment=ft.CrossAxisAlignment.STRETCH, spacing=16,
            controls=controles))
        area = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, controls=[tela])
        page.controls.clear()
        page.add(area)
        # A tabela de quatro colunas e o título na linha dos botões mudam no
        # mesmo limite (960 px): uma chave só.
        larguras = {"rotulo": largo, "cabecalho": f1_cabecalho_em_uma_linha(page.width)}

        def ao_redimensionar(e):
            if area not in page.controls:
                return
            if (rotulo_ao_lado_em_detalhes(page.width) != larguras["rotulo"]
                    or f1_cabecalho_em_uma_linha(page.width) != larguras["cabecalho"]):
                mostrar_detalhes_superconta(superconta_id, competencia, mes_inicio)

        page.on_resize = ao_redimensionar
        page.update()

    def f1_dialogo_sem_nao_detalhado(competencia, f, ao_adicionar):
        """Detalhar compra sem compras não detalhadas (05/11): nada a detalhar;
        orienta a usar Adicionar compra para uma despesa nova."""
        mes = f1_nome_competencia(competencia).lower()
        if f["estimativa"]:
            texto = (f"A fatura de {mes} ainda não tem total informado: o total é a soma das compras registradas, "
                     "então não há compras não detalhadas.")
        else:
            texto = (f"A fatura de {mes} tem {formatar_moeda(f['nao_detalhado'])} em compras não detalhadas: "
                     "todo o total já está identificado em compras.")

        def adicionar(e):
            page.pop_dialog()
            ao_adicionar()

        page.show_dialog(ft.AlertDialog(
            modal=True, bgcolor=cores.fundo_dialogo, data="f1_dialogo_sem_nao_detalhado",
            title=ft.Text("Não há compras para detalhar", color=cores.texto_principal),
            content=ft.Column(tight=True, spacing=10, width=380, controls=[
                ft.Text(f1_sem_quebrar_moeda(texto), size=14, color=cores.texto_principal),
                ft.Text("Para registrar uma despesa nova, use Adicionar compra.", size=13,
                        color=cores.texto_secundario)]),
            actions=[
                ft.TextButton(content="Fechar", on_click=lambda e: page.pop_dialog(), data="f1_fechar_sem_nao_detalhado",
                              style=ft.ButtonStyle(color=cores.acao_primaria)),
                ft.Button(content="Adicionar compra", icon=ft.Icons.ADD, bgcolor=cores.acao_primaria,
                          color=cores.texto_sobre_acao, data="f1_ir_para_adicionar", on_click=adicionar)],
        ))

    def f1_excluir_superconta(superconta_id, competencia, nome, mes_inicio):
        """Decisão 6: só "Somente este mês" e "Este mês em diante"; as faturas
        anteriores e seus pagamentos ficam."""
        so_este = supercontas.consequencias_exclusao(superconta_id, competencia, "somente")
        em_diante = supercontas.consequencias_exclusao(superconta_id, competencia, "em_diante")
        mes = f1_nome_competencia(competencia).lower()

        avista = supercontas.obter_superconta(superconta_id)["modalidade"] == "avista"

        def quantos(c):
            if avista:  # E5: na À Vista, só compras (a "fatura" do mês é a soma delas)
                return f"{c['lancamentos']} {'compra' if c['lancamentos'] == 1 else 'compras'}"
            return (f"{c['faturas']} {'fatura' if c['faturas'] == 1 else 'faturas'} e {c['lancamentos']} "
                    f"{'lançamento' if c['lancamentos'] == 1 else 'lançamentos'}")

        # E3 (D01/D10): "Somente este mês" tira a superconta de Início neste mês; "Este mês em diante" a encerra
        # (ou, a partir da competência inicial, exclui a superconta inteira).
        if em_diante["apaga_superconta"]:
            frase_em_diante = f"exclui a superconta inteira ({quantos(em_diante)})."
        else:
            frase_em_diante = (f"encerra a superconta a partir de {mes}; exclui {quantos(em_diante)} e nada pode "
                               "ser lançado depois.")
        textos = [
            ft.Text(f"Escolha o que excluir de '{nome}'. "
                    + (f"Os meses anteriores a {mes} continuam como estão." if avista else
                       f"As faturas anteriores a {mes} continuam como estão."), color=cores.texto_principal),
            ft.Text(f"Somente este mês: {quantos(so_este)}; a superconta deixa de aparecer em Início em {mes}.",
                    size=13, color=cores.texto_secundario, data="f1_efeito_excluir_somente"),
            ft.Text(f"Este mês em diante: {frase_em_diante}", size=13, color=cores.texto_secundario,
                    data="f1_efeito_excluir_em_diante"),
        ]
        # D5 (13/11/2026): alcance com fatura com pagamentos registrados (ativos ou estornados) -> a opção
        # aparece com o motivo e sem botão (recusa definitiva, nada é excluído). "Somente este mês" com
        # parcela: também recusa definitiva (C3, 13/11/2026), com o caminho disponível na tela.
        for rotulo, escopo, c in (("Somente este mês", "somente", so_este), ("Este mês em diante", "em_diante", em_diante)):
            if c["protegidas"]:
                recusa = supercontas.HistoricoProtegidoError(
                    "A exclusão", c["protegidas"],
                    None if escopo == "somente" else "Escolha um mês depois da última fatura paga ou exclua mês a "
                    "mês as faturas sem pagamentos.")
                textos.append(f1_aviso(f"{rotulo}: não é possível. {recusa}", data=f"f1_aviso_exclusao_protegida_{escopo}"))
            elif c["pendente"]:
                explicacao = supercontas.ExclusaoPendenteDeAutorizacaoError(c["pendente"]).explicacao
                textos.append(f1_aviso(f"{rotulo}: não é possível. {explicacao}", data="f1_aviso_exclusao_pendente"))

        def excluir(escopo):
            page.pop_dialog()
            try:
                supercontas.excluir_superconta(superconta_id, competencia, escopo)
            except (supercontas.SupercontaError, database.ValorMenorQuePagoError) as recusa:
                mostrar_aviso_pagamentos(f"Nada foi excluído: {f1_motivo_da_recusa(recusa)}",
                                         titulo="Exclusão não disponível")
                return
            mostrar_tela_principal(mes_inicio)

        acoes = [ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                               style=ft.ButtonStyle(color=cores.acao_primaria))]
        if not so_este["pendente"] and not so_este["protegidas"]:
            acoes.append(ft.TextButton(content="Somente este mês", on_click=lambda e: excluir("somente"),
                                       style=ft.ButtonStyle(color=cores.acao_primaria)))
        if not em_diante["pendente"] and not em_diante["protegidas"]:
            acoes.append(ft.Button(content="Este mês em diante", bgcolor=cores.acao_destrutiva,
                                   color=cores.texto_sobre_acao, on_click=lambda e: excluir("em_diante")))
        page.show_dialog(ft.AlertDialog(
            modal=True, bgcolor=cores.fundo_dialogo, data="f1_dialogo_excluir_superconta",
            title=ft.Text("Como deseja excluir esta superconta?", color=cores.texto_principal),
            content=ft.Column(tight=True, spacing=10, width=460, controls=textos),
            actions=acoes,
        ))

    def f1_valores_das_parcelas(valores):
        """"6 × R$ 100,00" ou, com diferença de centavos, "R$ 28,05 + 35 × R$ 27,77" (sequências iguais
        agrupadas, na ordem das parcelas)."""
        grupos = []
        for valor in valores:
            if grupos and database.centavos_de(grupos[-1][0]) == database.centavos_de(valor):
                grupos[-1][1] += 1
            else:
                grupos.append([valor, 1])
        return " + ".join(formatar_moeda(v) if n == 1 else f"{n} × {formatar_moeda(v)}" for v, n in grupos)

    F1_SITUACAO_DA_FATURA = {"pago": "Paga", "pendente": "Pendente", "atrasado": "Atrasada"}

    F1_SITUACAO_DO_CICLO = {"futura": "Fatura futura", "aberta": "Fatura aberta", "fechada": "Fatura fechada"}

    def f1_cartao_do_fechamento(celula, fechamento):
        """Sino 6.16: card "Fechamento" dos Detalhes da fatura de crédito, pela regra única da competência
        (exceção individual > padrão vigente nela): a data e a situação do ciclo (AC07: futura, aberta ou
        fechada -- calendário do Sino, não confirmação do banco nem situação de pagamento). Sem informação
        suficiente para a situação, só a data. Sem data: "Não informado" (ou removido só nesta fatura)."""
        if fechamento["data"] is None:
            removido = fechamento["origem"] == "removido"
            return celula(ft.Icons.EVENT_AVAILABLE_OUTLINED, "Fechamento", "Não informado",
                          complemento="Removido só nesta fatura" if removido else "Configure em Editar superconta",
                          data="f1_cartao_fechamento", cor_valor=cores.texto_secundario)
        partes = [F1_SITUACAO_DO_CICLO[fechamento["situacao"]]] if fechamento.get("situacao") else []
        if fechamento["origem"] == "ajuste":
            partes.append("ajuste desta fatura")
        return celula(ft.Icons.EVENT_AVAILABLE_OUTLINED, "Fechamento", f1_data_br(fechamento["data"]),
                      complemento=" · ".join(partes) or None, data="f1_cartao_fechamento")

    # Componentes das prévias de parcelada (P01 exclusão integral, P02 alteração da primeira fatura).
    def f1_texto_da_previa(valor, tamanho=13, cor=None, negrito=False, data=None):
        return ft.Text(valor, size=tamanho, color=cor or cores.texto_secundario, data=data,
                       weight=ft.FontWeight.BOLD if negrito else None)

    def f1_identificacao_da_parcelada(dados):
        """Cartão com o nome, a quantidade e o valor das parcelas (diferença de centavos) e o valor total."""
        moeda = lambda valor: f1_sem_quebrar_moeda(formatar_moeda(valor))  # noqa: E731
        quantidade = len(dados["parcelas"])
        valores = [p["valor"] for p in dados["parcelas"]]
        completa = quantidade == dados["quantidade"]
        if len({database.centavos_de(v) for v in valores}) == 1:
            # P02-AV01 (10/12/2026): valores iguais -- "6 parcelas de R$ 100,00" (sem "6 × R$ 100,00").
            texto_parcelas = (f"{quantidade} parcelas de {formatar_moeda(valores[0])}" if completa else
                              f"{quantidade} parcelas de {formatar_moeda(valores[0])} (restantes de "
                              f"{dados['quantidade']})")
        else:  # diferença de centavos: os valores individuais, como "R$ 28,05 + 35 × R$ 27,77"
            texto_parcelas = (f"{quantidade} parcelas" if completa else
                              f"{quantidade} parcelas restantes de {dados['quantidade']}")
            texto_parcelas += f": {f1_valores_das_parcelas(valores)}"
        return ft.Container(
            data="f1_identificacao_parcelada", border=ft.Border.all(1, cores.borda_suave), border_radius=10,
            padding=12, content=ft.Column(spacing=4, controls=[
                f1_texto_da_previa(dados["nome"], 15, cores.texto_principal, True),
                f1_texto_da_previa(f1_sem_quebrar_moeda(texto_parcelas), data="f1_parcelas_da_compra"),
                f1_texto_da_previa(f"Valor total: {moeda(dados['valor_total'])}", 13, cores.texto_principal, True,
                                   data="f1_valor_total_da_compra"),
            ]))

    def f1_linha_de_valor_da_previa(rotulo, valor, destaque=False, data=None):
        return ft.Row(spacing=8, data=data, vertical_alignment=ft.CrossAxisAlignment.START, controls=[
            ft.Text(rotulo, size=13, color=cores.texto_secundario, expand=True),
            ft.Text(valor, size=13, color=cores.texto_principal, weight=ft.FontWeight.BOLD if destaque else None)])

    def f1_selo_da_previa(texto_do_selo="Com registros de pagamento", icone=ft.Icons.RECEIPT_LONG_OUTLINED,
                          cor=None, data=None):
        cor = cor or cores.acao_primaria
        return ft.Row(spacing=4, data=data, controls=[
            ft.Icon(icone, size=16, color=cor),
            ft.Text(texto_do_selo, size=12, color=cor, weight=ft.FontWeight.BOLD, expand=True)])

    def f1_cartao_da_previa(competencia, cabecalho, corpo):
        return ft.Container(
            data=f"f1_fatura_afetada_{competencia}", border=ft.Border.all(1, cores.borda_suave),
            border_radius=10, padding=10,
            content=ft.Column(spacing=4, controls=cabecalho + ([ft.Divider(height=8, color=cores.borda_suave)]
                                                               + corpo if corpo else [])))

    def f1_excluir_parcelada(lancamento, ao_concluir):
        """Exclusão integral da compra parcelada (10/12/2026; diálogo aprovado pela autora): todas as
        parcelas saem; "Descontar do total" ou "Manter o total", sem opção pré-selecionada; prévia de
        cada fatura afetada (supercontas.previa_exclusao_parcelada, as duas opções calculadas ao abrir --
        a escolha só troca a lista); "Excluir compra" habilitado só com uma opção válida escolhida.
        Os pagamentos e estornos ficam como estão."""
        try:
            previa = supercontas.previa_exclusao_parcelada(lancamento["id"])
        except (supercontas.SupercontaError, database.ValorMenorQuePagoError) as recusa:
            mostrar_aviso_pagamentos(f"Não foi possível preparar a exclusão: {f1_motivo_da_recusa(recusa)}",
                                     titulo="Nada foi excluído")
            return
        escolha = {"ajuste": None}
        moeda = lambda valor: f1_sem_quebrar_moeda(formatar_moeda(valor))  # noqa: E731

        texto = f1_texto_da_previa
        identificacao = f1_identificacao_da_parcelada(previa)
        mensagem = texto("Uma parcela não pode ser excluída individualmente. Deseja excluir esta compra parcelada?",
                         14, cores.texto_principal, data="f1_mensagem_excluir_parcelada")

        # Opções (RadioGroup: teclado e leitor de tela; o cartão inteiro também seleciona).
        opcoes = (("descontar", "Descontar do total", "Exclui a compra e reduz o valor total das faturas afetadas."),
                  ("manter", "Manter o total", "Exclui apenas o detalhamento da compra, mantendo o valor total das "
                                               "faturas informadas."))
        cartoes = ft.Column(spacing=8)
        grupo = ft.RadioGroup(content=cartoes, data="f1_opcoes_excluir_parcelada",
                              on_change=lambda e: selecionar(e.control.value))

        def montar_opcoes():
            cartoes.controls = []
            for chave, titulo, explicacao in opcoes:
                recusa = previa["opcoes"][chave].get("recusa")
                marcada = escolha["ajuste"] == chave
                linhas = [texto(titulo, 14, cores.texto_principal if not recusa else cores.texto_secundario, True),
                          texto(explicacao)]
                if recusa:
                    linhas.append(texto(f"Não disponível: {recusa}", 12, cores.texto_erro,
                                        data=f"f1_recusa_{chave}"))
                cartoes.controls.append(ft.Container(
                    data=f"f1_opcao_{chave}", border_radius=10, padding=ft.Padding.only(left=4, top=8, right=12,
                                                                                         bottom=8),
                    border=ft.Border.all(2 if marcada else 1, cores.acao_primaria if marcada else cores.borda_suave),
                    on_click=None if recusa else (lambda e, c=chave: selecionar(c)),
                    content=ft.Row(spacing=4, vertical_alignment=ft.CrossAxisAlignment.START, controls=[
                        ft.Radio(value=chave, disabled=bool(recusa),
                                 fill_color=cores.texto_secundario if recusa else cores.acao_primaria,
                                 data=f"f1_radio_{chave}"),
                        ft.Column(expand=True, spacing=2, controls=linhas),
                    ])))

        # Faturas afetadas.
        lista = ft.Column(spacing=8, data="f1_faturas_afetadas", horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
        rodape_da_lista = texto("", 12, data="f1_competencia_inicial_exclusao")

        linha_de_valor = f1_linha_de_valor_da_previa

        def item_da_fatura(f, com_efeito):
            a, d = f["antes"], f["depois"]
            registros = a is not None and a["registros"]
            parcelas = ", ".join(f"{texto_parcela((pos, previa['quantidade']))} ({moeda(valor)})"
                                 for pos, valor in f["parcelas"])
            cabecalho = [texto(f1_nome_competencia(f["competencia"]), 14, cores.texto_principal, True),
                         texto(parcelas)]
            if registros:
                cabecalho.append(f1_selo_da_previa())
            corpo = []
            if not com_efeito or a is None:
                pass
            elif f["removida"]:
                corpo.append(texto("A fatura estimada fica vazia e é removida.", data="f1_efeito_removida"))
            elif registros:
                corpo += [
                    linha_de_valor("Total atual", moeda(a["total"])),
                    linha_de_valor("Total após a exclusão", moeda(d["total"]), True),
                    linha_de_valor("Total pago", moeda(d["pago"])),
                    linha_de_valor("Saldo devedor", moeda(d["saldo"])),
                ]
                if d["pago_acima_do_total"] > 0:
                    corpo.append(linha_de_valor("Valor pago excedente", moeda(d["pago_acima_do_total"]),
                                                data="f1_valor_pago_excedente"))
                corpo.append(linha_de_valor("Situação após a exclusão", F1_SITUACAO_DA_FATURA[d["status"]], True,
                                            data="f1_situacao_apos_exclusao"))
            elif a["estimativa"]:
                corpo.append(texto(f"Previsão: {moeda(a['total'])} → {moeda(d['total'])}."))
            else:
                corpo.append(texto(f"Total: {moeda(a['total'])} → {moeda(d['total'])}."))
            if com_efeito and a is not None and d is not None:
                if f["fixada"]:
                    corpo.append(texto(f"Fatura estimada com pagamento: o total fica fixado em {moeda(d['total'])}, "
                                       f"e {moeda(f['valor'])} passam para compras não detalhadas.",
                                       12, cores.texto_principal, data="f1_efeito_fixada"))
                elif f["voltou_a_estimativa"]:
                    corpo.append(texto("O total informado chega a R$ 0,00, e a fatura volta a ser estimada.", 12,
                                       cores.texto_principal, data="f1_efeito_voltou_a_estimativa"))
                elif (not a["estimativa"] and not d["estimativa"] and d["nao_detalhado"] is not None
                      and a["nao_detalhado"] is not None and d["nao_detalhado"] > a["nao_detalhado"]):
                    corpo.append(texto(f"{moeda(d['nao_detalhado'] - a['nao_detalhado'])} passam para compras "
                                       "não detalhadas.", 12, data="f1_efeito_nao_detalhado"))
            return f1_cartao_da_previa(f["competencia"], cabecalho, corpo)

        def montar_lista():
            dados = previa["opcoes"].get(escolha["ajuste"]) if escolha["ajuste"] else None
            faturas = dados["faturas"] if dados else previa["opcoes"]["manter"].get(
                "faturas", previa["opcoes"]["descontar"].get("faturas", []))
            # Antes da escolha: só competência, parcela, valor e registros de pagamento.
            lista.controls = [item_da_fatura(f, dados is not None) for f in faturas]
            if dados is None:
                lista.controls.insert(0, texto("Escolha uma opção para ver o efeito em cada fatura.", 12,
                                               data="f1_escolha_para_ver_efeito"))
            # AV01 (10/12/2026): a lista cresce com o conteúdo; a única rolagem é a do diálogo
            # (scrollable), com Cancelar e Excluir compra fixos no rodapé (actions do AlertDialog).
            inicial = dados["competencia_inicial"] if dados else None
            rodape_da_lista.value = (f"A superconta passa a começar em {f1_nome_competencia(inicial[1]).lower()}."
                                     if inicial and inicial[0] != inicial[1] else "")
            rodape_da_lista.visible = bool(rodape_da_lista.value)

        aviso = ft.Container(
            data="f1_aviso_excluir_parcelada", bgcolor=cores.fundo_pagina, border_radius=10, padding=10,
            content=ft.Row(spacing=8, vertical_alignment=ft.CrossAxisAlignment.START, controls=[
                ft.Icon(ft.Icons.INFO_OUTLINE, size=18, color=cores.texto_secundario),
                ft.Text("Todas as parcelas serão excluídas. Os pagamentos registrados nas faturas serão preservados. "
                        "As faturas estimadas que ficarem vazias e sem registros de pagamento serão removidas.",
                        size=12, color=cores.texto_principal, expand=True)]))

        def estilo_do_botao():
            pronto = escolha["ajuste"] is not None and "faturas" in previa["opcoes"][escolha["ajuste"]]
            botao_excluir.disabled = not pronto
            botao_excluir.bgcolor = cores.acao_destrutiva if pronto else cores.botao_desabilitado_fundo
            botao_excluir.color = cores.texto_sobre_acao if pronto else cores.botao_desabilitado_texto

        def selecionar(chave):
            if chave not in previa["opcoes"] or previa["opcoes"][chave].get("recusa"):
                return
            escolha["ajuste"] = chave
            grupo.value = chave
            montar_opcoes()
            montar_lista()
            estilo_do_botao()
            page.update()

        def excluir(e):
            if botao_excluir.disabled or escolha["ajuste"] is None:
                return
            botao_excluir.disabled = True  # um clique só
            page.pop_dialog()
            try:
                supercontas.excluir_parcelada(lancamento["id"], escolha["ajuste"])
            except (supercontas.SupercontaError, database.ValorMenorQuePagoError) as recusa:
                mostrar_aviso_pagamentos(f"Não foi possível excluir: {f1_motivo_da_recusa(recusa)}",
                                         titulo="Nada foi excluído")
                return
            ao_concluir()

        botao_excluir = ft.Button(content="Excluir compra", data="f1_confirmar_excluir_parcelada", on_click=excluir)
        cancelar = ft.TextButton(content="Cancelar", data="f1_cancelar_excluir_parcelada",
                                 on_click=lambda e: page.pop_dialog(),
                                 style=ft.ButtonStyle(color=cores.acao_primaria))
        montar_opcoes()
        montar_lista()
        estilo_do_botao()
        page.show_dialog(ft.AlertDialog(
            modal=True, bgcolor=cores.fundo_dialogo, data="f1_dialogo_excluir_parcelada", scrollable=True,
            title=ft.Text("Excluir compra parcelada?", color=cores.texto_principal),
            content=ft.Column(tight=True, spacing=12, width=460, horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                              controls=[
                identificacao, mensagem,
                texto("Como deseja ajustar as faturas?", 14, cores.texto_principal, True),
                grupo,
                texto("Faturas afetadas", 14, cores.texto_principal, True),
                lista, rodape_da_lista, aviso]),
            actions=[cancelar, botao_excluir]))

    def f1_sugestao_da_compra(superconta_id, lancamento, data_compra=None):
        """Sino 6.16: {"competencia", "fechamento"} sugerida pela data da compra (a do lançamento ou
        `data_compra`, a que está no campo) e pelo fechamento, quando é DIFERENTE da (primeira) fatura atual da
        compra; senão None. Só leitura."""
        data_compra = data_compra if data_compra is not None else lancamento.get("data_compra")
        if not data_compra:
            return None
        sugestao = supercontas.competencia_sugerida(superconta_id, data_compra)
        atual = lancamento["primeira_competencia"] if lancamento["serie_id"] is not None else lancamento["competencia"]
        return sugestao if sugestao and sugestao["competencia"] != atual else None

    def f1_aviso_da_sugestao(superconta_id, lancamento):
        """Sino 6.16 (Editar compra): aviso discreto, sem mudar nada, quando a data da compra sugere outra
        fatura. AC05.2 (11/12/2026): dinâmico -- `atualizar(data_iso)` refaz o aviso com a data do campo (some sem
        data, sem fechamento suficiente ou quando a sugestão é a própria fatura). Nunca move a compra."""
        aviso = ft.Container(visible=False, data="f1_aviso_sugestao_edicao")

        def atualizar(data_iso):
            sugestao = f1_sugestao_da_compra(superconta_id, lancamento, data_iso or "")
            aviso.visible = sugestao is not None
            if sugestao is None:
                aviso.content = None
                return
            texto = (f"A data da compra sugere a fatura de {f1_nome_competencia(sugestao['competencia']).lower()} "
                     f"(fecha em {f1_data_br(sugestao['fechamento'])}).")
            if lancamento["tipo"] == "parcelada":
                texto += " Para mudar, use o lápis."
            aviso.content = ft.Row(spacing=4, vertical_alignment=ft.CrossAxisAlignment.START, controls=[
                ft.Icon(ft.Icons.EVENT_AVAILABLE_OUTLINED, size=16, color=cores.texto_secundario),
                ft.Text(texto, size=12, color=cores.texto_secundario, expand=True, data="f1_texto_aviso_sugestao")])

        atualizar(lancamento.get("data_compra"))
        return aviso, atualizar

    F1_GRUPO_DA_FATURA = {"deixa": ("Deixa de receber parcela", ft.Icons.REMOVE_CIRCLE_OUTLINE),
                          "continua": ("Continua com parcela", ft.Icons.SWAP_HORIZ),
                          "recebe": ("Passa a receber parcela", ft.Icons.ADD_CIRCLE_OUTLINE)}

    def f1_alterar_primeira_fatura(conta_id, ao_concluir):
        """P02 (10/12/2026): "Alterar primeira fatura" da compra parcelada. Mês e Ano da nova primeira fatura;
        a cada escolha, a prévia (supercontas.previa_alteracao_primeira_fatura: a própria operação, desfeita)
        de cada fatura afetada; "Confirmar alteração" só com uma competência diferente e uma prévia sem recusa.
        Regra única: os totais informados não mudam. Uma só rolagem (AV01), botões no rodapé.
        `ao_concluir(nova)` depois de gravar."""
        atual = supercontas.obter_lancamento(conta_id)["primeira_competencia"]
        base = supercontas.previa_alteracao_primeira_fatura(conta_id, atual)  # recusa (mesma): só os dados
        escolha = {"nova": atual, "previa": None}
        moeda = lambda valor: f1_sem_quebrar_moeda(formatar_moeda(valor))  # noqa: E731
        texto = f1_texto_da_previa
        linha = f1_linha_de_valor_da_previa

        def parcelas_em(lista):
            return ", ".join(f"{texto_parcela((pos, base['quantidade']))} ({moeda(valor)})" for pos, valor in lista)

        def item_da_fatura(f):
            a, d = f["antes"], f["depois"]
            rotulo, icone = F1_GRUPO_DA_FATURA[f["grupo"]]
            cabecalho = [texto(f1_nome_competencia(f["competencia"]), 14, cores.texto_principal, True),
                         f1_selo_da_previa(rotulo, icone, cores.texto_secundario, data=f"f1_grupo_{f['grupo']}")]
            antes_p = parcelas_em(f["antes_parcelas"]) or "Sem parcela"
            depois_p = parcelas_em(f["depois_parcelas"]) or "sem parcela"
            cabecalho.append(texto(f1_sem_quebrar_moeda(f"{antes_p} → {depois_p}"), data="f1_parcelas_antes_depois"))
            if (a is not None and a["registros"]) or (d is not None and d["registros"]):
                cabecalho.append(f1_selo_da_previa())
            corpo = []
            if f["removida"]:
                corpo.append(texto("A fatura estimada fica vazia e é removida.", data="f1_efeito_removida"))
            elif f["criada"]:
                corpo.append(texto(f"Uma fatura estimada é criada: {moeda(d['total'])}.", data="f1_efeito_criada"))
            elif f["sem_alteracao_financeira"]:
                corpo.append(texto(f"Sem alteração financeira: total {moeda(d['total'])}, "
                                   f"{F1_SITUACAO_DA_FATURA[d['status']].lower()}.", data="f1_sem_alteracao"))
            elif a["registros"] or a["pago"] > 0 or d["pago"] > 0:
                corpo += [linha("Total atual", moeda(a["total"])),
                          linha("Total após a alteração", moeda(d["total"]), True),
                          linha("Valor detalhado", f"{moeda(a['compras'])} → {moeda(d['compras'])}")]
                if d["nao_detalhado"] is not None:
                    corpo.append(linha("Compras não detalhadas",
                                       f"{moeda(a['nao_detalhado'] or 0)} → {moeda(d['nao_detalhado'])}"))
                corpo += [linha("Total pago", moeda(d["pago"])), linha("Saldo devedor", moeda(d["saldo"]))]
                if d["pago_acima_do_total"] > 0:
                    corpo.append(linha("Valor pago excedente", moeda(d["pago_acima_do_total"]),
                                       data="f1_valor_pago_excedente"))
                corpo.append(linha("Situação após a alteração", F1_SITUACAO_DA_FATURA[d["status"]], True,
                                   data="f1_situacao_apos_alteracao"))
            elif a["estimativa"] and d["estimativa"]:
                corpo.append(texto(f"Previsão: {moeda(a['total'])} → {moeda(d['total'])}."))
            else:
                corpo += [linha("Total da fatura", f"{moeda(d['total'])} (não muda)"),
                          linha("Valor detalhado", f"{moeda(a['compras'])} → {moeda(d['compras'])}"),
                          linha("Compras não detalhadas", f"{moeda(a['nao_detalhado'] or 0)} → "
                                                          f"{moeda(d['nao_detalhado'] or 0)}")]
            if f["fixada"]:
                corpo.append(texto(f"Fatura estimada com pagamento: o total fica fixado em {moeda(d['total'])}, e o "
                                   "valor da parcela que sai passa para compras não detalhadas.", 12,
                                   cores.texto_principal, data="f1_efeito_fixada"))
            return f1_cartao_da_previa(f["competencia"], cabecalho, corpo)

        lista = ft.Column(spacing=8, data="f1_faturas_afetadas", horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
        recusa = texto("", 13, cores.texto_erro, data="f1_recusa_alteracao")
        rodape_da_lista = texto("", 12, data="f1_competencia_inicial_alteracao")

        def montar():
            previa = escolha["previa"]
            recusa.visible = bool(previa and "recusa" in previa)
            recusa.value = f"Não é possível: {previa['recusa']}" if recusa.visible else ""
            if previa is None:
                lista.controls = [texto("Escolha a nova primeira fatura para ver o efeito em cada fatura.", 12,
                                        data="f1_escolha_para_ver_efeito")]
            elif "recusa" in previa:
                lista.controls = []
            else:
                lista.controls = [item_da_fatura(f) for f in previa["faturas"]]
            inicial = previa.get("competencia_inicial") if previa else None
            rodape_da_lista.value = (f"A superconta passa a começar em {f1_nome_competencia(inicial[1]).lower()}."
                                     if inicial and inicial[0] != inicial[1] else "")
            rodape_da_lista.visible = bool(rodape_da_lista.value)
            pronto = previa is not None and "faturas" in previa
            botao_confirmar.disabled = not pronto
            botao_confirmar.bgcolor = cores.acao_primaria if pronto else cores.botao_desabilitado_fundo
            botao_confirmar.color = cores.texto_sobre_acao if pronto else cores.botao_desabilitado_texto

        def selecionar(nova):
            escolha["nova"] = nova
            if nova == atual:
                escolha["previa"] = None
            else:
                try:
                    escolha["previa"] = supercontas.previa_alteracao_primeira_fatura(conta_id, nova)
                except (supercontas.SupercontaError, database.ValorMenorQuePagoError) as erro_da_previa:
                    escolha["previa"] = {"recusa": f1_motivo_da_recusa(erro_da_previa)}
            atualizar_sugestao_p02()
            montar()
            page.update()

        def confirmar(e):
            if botao_confirmar.disabled or escolha["previa"] is None or "faturas" not in escolha["previa"]:
                return
            botao_confirmar.disabled = True  # um clique só
            page.pop_dialog()
            try:
                supercontas.alterar_primeira_fatura(conta_id, escolha["nova"])
            except (supercontas.SupercontaError, database.ValorMenorQuePagoError) as erro_ao_gravar:
                mostrar_aviso_pagamentos(f"Não foi possível alterar: {f1_motivo_da_recusa(erro_ao_gravar)}",
                                         titulo="Nada foi alterado")
                return
            ao_concluir(escolha["nova"])

        linha_mes_ano, campo_mes, campo_ano = f1_seletor_mes_ano(atual, ao_mudar=selecionar)
        # Sino 6.16: a sugestão pela data da compra e pelo fechamento, quando é outra fatura.
        lancamento = supercontas.obter_lancamento(conta_id)
        sugestao_p02 = f1_sugestao_da_compra(lancamento["superconta_id"], lancamento)

        def usar_sugestao_p02(e):
            ano, mes = sugestao_p02["competencia"].split("-")
            campo_ano.value, campo_mes.value = str(int(ano)), str(int(mes))
            selecionar(sugestao_p02["competencia"])

        linha_sugestao = ft.Container(visible=False, data="f1_sugestao_p02")
        texto_sugestao_p02 = ft.Text("", size=12, color=cores.texto_secundario, expand=True,
                                     data="f1_texto_sugestao_p02")
        botao_sugestao_p02 = ft.TextButton(content="Usar sugestão", data="f1_usar_sugestao_p02",
                                           on_click=usar_sugestao_p02, style=ft.ButtonStyle(color=cores.acao_primaria))

        def atualizar_sugestao_p02():
            """AC05.8 (11/12/2026): com a sugestão já escolhida, sem "Usar sugestão" (volta com outra escolha)."""
            if sugestao_p02 is None:
                return
            mes = f1_nome_competencia(sugestao_p02["competencia"]).lower()
            escolhida = escolha["nova"] == sugestao_p02["competencia"]
            botao_sugestao_p02.visible = not escolhida
            texto_sugestao_p02.value = (
                f"Sugerida pela data da compra (a fatura de {mes} fecha em {f1_data_br(sugestao_p02['fechamento'])})."
                if escolhida else f"Pela data da compra, a sugestão é {mes} (fecha em "
                f"{f1_data_br(sugestao_p02['fechamento'])}).")

        if sugestao_p02 is not None:
            linha_sugestao = ft.Row(spacing=4, data="f1_sugestao_p02", vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                    controls=[
                ft.Icon(ft.Icons.EVENT_AVAILABLE_OUTLINED, size=16, color=cores.texto_secundario),
                texto_sugestao_p02, botao_sugestao_p02])
            atualizar_sugestao_p02()
        aviso = ft.Container(
            data="f1_aviso_alterar_primeira_fatura", bgcolor=cores.fundo_pagina, border_radius=10, padding=10,
            content=ft.Row(spacing=8, vertical_alignment=ft.CrossAxisAlignment.START, controls=[
                ft.Icon(ft.Icons.INFO_OUTLINE, size=18, color=cores.texto_secundario),
                ft.Text("Todas as parcelas mudam de fatura juntas. Nome, categoria, descrição, data da compra, valores "
                        "e numeração continuam os mesmos. Os totais informados não mudam: a parcela que sai passa a "
                        "compras não detalhadas, e a que entra usa as compras não detalhadas da fatura. Os pagamentos "
                        "ficam nas faturas em que foram registrados.", size=12, color=cores.texto_principal,
                        expand=True)]))
        botao_confirmar = ft.Button(content="Confirmar alteração", data="f1_confirmar_alteracao_primeira_fatura",
                                    on_click=confirmar)
        cancelar = ft.TextButton(content="Cancelar", data="f1_cancelar_alteracao_primeira_fatura",
                                 on_click=lambda e: page.pop_dialog(), style=ft.ButtonStyle(color=cores.acao_primaria))
        montar()
        page.show_dialog(ft.AlertDialog(
            modal=True, bgcolor=cores.fundo_dialogo, data="f1_dialogo_alterar_primeira_fatura", scrollable=True,
            title=ft.Text("Alterar primeira fatura", color=cores.texto_principal),
            content=ft.Column(tight=True, spacing=12, width=460, horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                              controls=[
                f1_identificacao_da_parcelada(base),
                linha("Primeira fatura atual", f1_nome_competencia(atual), True, data="f1_primeira_fatura_atual"),
                texto("Nova primeira fatura", 14, cores.texto_principal, True),
                linha_mes_ano, linha_sugestao, recusa,
                texto("Faturas afetadas", 14, cores.texto_principal, True),
                lista, rodape_da_lista, aviso]),
            actions=[cancelar, botao_confirmar]))

    def f1_excluir_compra(lancamento, ao_concluir):
        """Excluir compra pela regra vigente (o total informado da fatura fica e
        o valor da compra passa a não detalhado; numa previsão, o total cai).
        Antes de confirmar, mostra a compra, o valor e o efeito de cada opção,
        simulado numa cópia do banco; a opção que as regras recusariam aparece
        com o motivo e sem botão (revisão de usabilidade, 03/11).
        Compra parcelada (10/12/2026): exclusão integral (f1_excluir_parcelada)."""
        if lancamento["tipo"] == "parcelada":
            f1_excluir_parcelada(lancamento, ao_concluir)
            return
        serie = lancamento["serie_id"] is not None
        parcelada = lancamento["tipo"] == "parcelada"
        escopos = ("somente", "em_diante") if serie else ("somente",)
        previas = {}
        for escopo in escopos:
            try:
                previas[escopo] = supercontas.simular(
                    lancamento["superconta_id"],
                    lambda esc=escopo: supercontas.excluir_lancamento(lancamento["id"], esc))
            except (supercontas.SupercontaError, database.ValorMenorQuePagoError) as recusa:
                previas[escopo] = recusa

        def excluir(escopo):
            page.pop_dialog()
            try:
                supercontas.excluir_lancamento(lancamento["id"], escopo)
            except (supercontas.SupercontaError, database.ValorMenorQuePagoError) as recusa:
                mostrar_aviso_pagamentos(f"Não foi possível excluir: {f1_motivo_da_recusa(recusa)}",
                                         titulo="Nada foi excluído")
                return
            ao_concluir()

        mes = f1_nome_competencia(lancamento["competencia"]).lower()
        identificacao = (f"{lancamento['nome']}: "
                         f"{TEXTO_VALOR_PENDENTE if lancamento.get('valor_pendente') else formatar_moeda(lancamento['valor'])}"
                         f" na fatura de {mes}")
        if parcelada and lancamento.get("parcela"):
            identificacao += f" ({texto_parcela(lancamento['parcela']).lower()})"
        elif serie:
            identificacao += f" ({f1_texto_recorrencia(lancamento['tipo'], lancamento['data_termino']).lower()})"
        controles = [ft.Text(f1_sem_quebrar_moeda(identificacao + "."), size=14, weight=ft.FontWeight.BOLD, color=cores.texto_principal,
                             data="f1_compra_a_excluir")]

        def descrever(escopo, rotulo):
            previa = previas[escopo]
            if isinstance(previa, Exception):
                frases = [f"Não é possível: {f1_motivo_da_recusa(previa)}"]
            else:
                removidas = sum(e["removidas"] for e in previa)
                valor = sum(database.centavos_de(e["antes"]) - database.centavos_de(e["depois"]) for e in previa) / 100
                frases = []
                if escopo == "em_diante":
                    unidade = ("parcela" if removidas == 1 else "parcelas") if parcelada else (
                        "ocorrência" if removidas == 1 else "ocorrências")
                    frases.append(f"Remove {removidas} {unidade} ({formatar_moeda(valor)}).")
                frases += f1_frases_de_efeito(previa, maximo=2)
            textos = [ft.Text(f1_sem_quebrar_moeda(frase), size=13, color=cores.texto_secundario) for frase in frases]
            if rotulo:
                textos.insert(0, ft.Text(rotulo, size=14, weight=ft.FontWeight.BOLD, color=cores.texto_principal))
            return ft.Column(spacing=2, controls=textos, data=f"f1_efeito_excluir_{escopo}")

        cancelar = ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                                 style=ft.ButtonStyle(color=cores.acao_primaria))

        def botao(texto, escopo, principal):
            if isinstance(previas[escopo], Exception):
                return None
            if principal:
                return ft.Button(content=texto, bgcolor=cores.acao_destrutiva, color=cores.texto_sobre_acao,
                                 data=f"f1_confirmar_excluir_{escopo}", on_click=lambda e: excluir(escopo))
            return ft.TextButton(content=texto, data=f"f1_confirmar_excluir_{escopo}", on_click=lambda e: excluir(escopo),
                                 style=ft.ButtonStyle(color=cores.acao_primaria))

        if not serie:
            titulo = "Excluir compra"
            controles.append(descrever("somente", None))
            acoes = [cancelar, botao("Excluir", "somente", True)]
        else:
            titulo = "Como deseja excluir esta compra?"
            controles += [descrever("somente", "Somente este mês"), descrever("em_diante", "Este mês em diante")]
            acoes = [cancelar, botao("Somente este mês", "somente", False),
                     botao("Este mês em diante", "em_diante", True)]
        page.show_dialog(ft.AlertDialog(modal=True, bgcolor=cores.fundo_dialogo, data="f1_dialogo_excluir_compra",
                                        title=ft.Text(titulo, color=cores.texto_principal), scrollable=True,
                                        content=ft.Column(tight=True, spacing=12, width=440, controls=controles),
                                        actions=[a for a in acoes if a is not None]))

    # --------------------------------------------------------------
    #  Editar superconta (decisão 5)
    # --------------------------------------------------------------
    def f1_compactar_icones_do_campo(linha):
        """AC05.7 (11/12/2026): nos campos de fechamento (limpar, "i" e calendário/lápis), os botões de ícone
        ficam compactos -- cerca de 32 px cada em vez de 48 --, para que a data (dd/mm/aaaa) caiba inteira em
        320 e 380 px. Solução localizada nesses dois campos (a limitação geral C6 continua registrada)."""
        for botao in linha.controls:
            if isinstance(botao, ft.IconButton):
                botao.visual_density = ft.VisualDensity.COMPACT
                botao.padding = ft.Padding.all(4)
        return linha

    def f1_lista_de_ajustes(ajustes):
        """"fevereiro de 2027 (02/02/2027) e abril de 2027 (removido só nessa fatura)"."""
        itens = [f"{f1_nome_competencia(a['competencia']).lower()} "
                 f"({f1_data_br(a['data']) if a['data'] else 'removido só nessa fatura'})" for a in ajustes]
        return itens[0] if len(itens) == 1 else ", ".join(itens[:-1]) + " e " + itens[-1]

    def f1_frases_do_fechamento(resultado, competencia):
        """AC05.1 (11/12/2026): frases da confirmação para o que foi GRAVADO (supercontas._aplicar_fechamento):
        alteração individual, novo padrão, remoção individual ou remoção desta fatura em diante."""
        mes = f1_nome_competencia(competencia).lower()
        operacao, data_nova, ajustes = resultado["operacao"], resultado["data"], resultado["ajustes"]
        if operacao == "ajuste":
            return [f"O fechamento da fatura de {mes} passou a ser {f1_data_br(data_nova)}, só nesta fatura. "
                    "O padrão das outras faturas não mudou."]
        if operacao == "remocao_individual":
            return [f"O fechamento da fatura de {mes} foi removido só nesta fatura. As outras faturas não mudaram."]
        if operacao == "padrao":
            dia = int(data_nova[8:10])
            quando = ("do mês anterior ao vencimento" if data_nova[:7] < competencia else "do mês do vencimento")
            frases = [f"A partir da fatura de {mes}, o fechamento passou a ser no dia {dia} {quando} "
                      f"({f1_data_br(data_nova)} nesta fatura). As faturas anteriores não mudaram."]
            if ajustes:
                frases.append(f"Continuam como estavam os fechamentos individuais de: {f1_lista_de_ajustes(ajustes)}.")
            return frases
        frases = [f"O fechamento foi removido a partir da fatura de {mes}: esta fatura e as seguintes ficam sem "
                  "fechamento. As faturas anteriores não mudaram."]
        if ajustes:
            frases.append(f"Também foram removidos os fechamentos individuais de: {f1_lista_de_ajustes(ajustes)}.")
        return frases

    def mostrar_editar_superconta(superconta_id, competencia, mes_inicio=None, ao_voltar=None):
        page.overlay.clear()
        page.padding = 0
        mes_inicio = mes_inicio or tuple(map(int, competencia.split("-")))
        sc = supercontas.obter_superconta(superconta_id)
        f = supercontas.obter_fatura(superconta_id, competencia)
        # AV05: à vista, só nome e descrição; E3-3 revista: crédito num mês sem fatura também (nada é criado).
        if sc["modalidade"] == "avista" or not f["existe"]:
            f1_editar_informacoes_gerais(superconta_id, competencia, mes_inicio, ao_voltar)
            return
        situacao = supercontas.situacao_da_fatura(superconta_id, competencia)

        def voltar():
            (ao_voltar or (lambda: mostrar_detalhes_superconta(superconta_id, competencia, mes_inicio)))()

        def detalhes():
            mostrar_detalhes_superconta(superconta_id, competencia, mes_inicio)

        def botao_lapis(nome, ao_clicar):
            return ft.IconButton(icon=icone_com_nome(ft.Icons.EDIT_OUTLINED, nome, cores.texto_secundario, 20),
                                 icon_size=20, icon_color=cores.texto_secundario, tooltip=nome, on_click=ao_clicar)

        def focar(campo):
            async def ao_clicar(e):
                await campo.focus()
            return ao_clicar

        campo_nome = ft.TextField(label="Nome da superconta", value=sc["nome"], color=cores.texto_principal,
                                  data="f1_nome_edicao_superconta", **f1_estilo(ft.Icons.DESCRIPTION_OUTLINED))
        campo_valor = ft.TextField(label="Valor total da fatura", value=f"{f['total']:.2f}".replace(".", ","),
                                   keyboard_type=ft.KeyboardType.NUMBER, color=cores.texto_principal,
                                   prefix=ft.Text("R$ ", size=15, color=cores.texto_secundario),
                                   data="f1_valor_edicao_superconta", **f1_estilo(ft.Icons.PAYMENTS_OUTLINED))
        f1_campo_monetario(campo_valor)  # Etapa 1C (Obs. 15.4): digitar substitui; formato do Sino ao sair
        vencimento_original = date.fromisoformat(f["data_vencimento"])
        data_escolhida = {"valor": vencimento_original}
        campo_data = ft.TextField(label="Data de vencimento da fatura", value=vencimento_original.strftime("%d/%m/%Y"),
                                  read_only=True, color=cores.texto_principal, data="f1_data_edicao_superconta",
                                  **f1_estilo(ft.Icons.CALENDAR_MONTH_OUTLINED))
        ano, mes = vencimento_original.year, vencimento_original.month

        def ao_escolher_data(e):
            if e.control.value:
                data_escolhida["valor"] = e.control.value.date()
                campo_data.value = data_escolhida["valor"].strftime("%d/%m/%Y")
                atualizar()

        # Só dias do mesmo mês da fatura (decisão de 02/11): o calendário não
        # oferece outro mês.
        seletor_data = criar_seletor_data(first_date=date(ano, mes, 1), last_date=date(ano, mes, monthrange(ano, mes)[1]),
                                          on_change=ao_escolher_data)
        page.overlay.append(seletor_data)

        def abrir_seletor(e):
            seletor_data.value = data_escolhida["valor"]
            page.show_dialog(seletor_data)

        campo_data.on_click = abrir_seletor

        # Sino 6.16: fechamento desta fatura. O calendário vai do início do mês anterior à véspera do vencimento
        # escolhido; ao salvar uma mudança, a pessoa escolhe "Somente esta fatura" ou "Esta fatura e as seguintes".
        fechamento_original = (date.fromisoformat(f["fechamento"]["data"]) if f["fechamento"]["data"] else None)
        fechamento_escolhido = {"valor": fechamento_original}

        def texto_do_fechamento():
            return fechamento_escolhido["valor"].strftime("%d/%m/%Y") if fechamento_escolhido["valor"] else ""

        # AC05.5 (11/12/2026): o calendário só oferece do dia seguinte ao vencimento anterior até a véspera do
        # vencimento escolhido (o DatePicker do Flet limita só o intervalo); a validação no campo cobre o que o
        # calendário não restringe (ex.: o vencimento mudou depois da escolha do fechamento).
        vencimento_anterior = date.fromisoformat(
            supercontas.vencimento_da_competencia(superconta_id, supercontas.somar_meses(competencia, -1)))

        def erro_do_fechamento():
            valor = fechamento_escolhido["valor"]
            if valor is None or valor == fechamento_original and data_escolhida["valor"] == vencimento_original:
                return None
            if valor >= data_escolhida["valor"]:
                return f"Escolha uma data antes do vencimento ({data_escolhida['valor'].strftime('%d/%m/%Y')})."
            if valor <= vencimento_anterior:
                return f"Escolha uma data depois do vencimento anterior ({vencimento_anterior.strftime('%d/%m/%Y')})."
            return None

        def ao_escolher_fechamento(e):
            if e.control.value:
                valor = e.control.value  # datetime do calendário (ou date, se o valor veio da abertura)
                fechamento_escolhido["valor"] = date(valor.year, valor.month, valor.day)
                campo_fechamento.value = texto_do_fechamento()
                botao_limpar_fechamento.visible = True
                atualizar()

        seletor_fechamento = criar_seletor_data(first_date=date(2000, 1, 1), last_date=date(2100, 12, 31),
                                                on_change=ao_escolher_fechamento)
        seletor_fechamento.data = "f1_seletor_fechamento_superconta"
        page.overlay.insert(page.overlay.index(seletor_data), seletor_fechamento)  # o do vencimento segue o último

        def abrir_seletor_fechamento(e):
            venc = data_escolhida["valor"]
            inicio = date.fromordinal(vencimento_anterior.toordinal() + 1)
            seletor_fechamento.first_date = inicio
            seletor_fechamento.last_date = date.fromordinal(venc.toordinal() - 1)
            atual = fechamento_escolhido["valor"]
            seletor_fechamento.value = (atual if atual and inicio <= atual < venc
                                        else date.fromordinal(venc.toordinal() - 7))
            page.show_dialog(seletor_fechamento)

        def limpar_fechamento(e):
            fechamento_escolhido["valor"] = None
            campo_fechamento.value = ""
            botao_limpar_fechamento.visible = False
            atualizar()

        botao_limpar_fechamento = ft.IconButton(
            icon=icone_com_nome(ft.Icons.CLOSE, "Limpar fechamento da fatura", cores.texto_secundario, 20),
            icon_size=20, icon_color=cores.texto_secundario, visible=fechamento_original is not None,
            data="f1_limpar_fechamento_superconta", on_click=limpar_fechamento)
        campo_fechamento = ft.TextField(label="Data de fechamento da fatura", value=texto_do_fechamento(),
                                        hint_text="Não informado", read_only=True, color=cores.texto_principal,
                                        on_click=abrir_seletor_fechamento, data="f1_fechamento_edicao_superconta",
                                        error_max_lines=3,
                                        **f1_estilo(ft.Icons.EVENT_AVAILABLE_OUTLINED))
        # E2 (D03): sem seletor de categoria -- a da superconta é a padrão da modalidade.
        compras = [l for l in f["lancamentos"] if not l["nao_detalhado"]]
        botao_gerenciar_campo = ft.IconButton(
            icon=icone_com_nome(ft.Icons.CHEVRON_RIGHT, "Gerenciar compras", cores.acao_primaria, 24),
            icon_size=24, icon_color=cores.acao_primaria, on_click=lambda e: detalhes())
        campo_detalhamento = ft.TextField(
            label="Detalhamento da fatura", read_only=True, can_request_focus=False, multiline=True, min_lines=1,
            max_lines=3, color=cores.texto_principal, data="f1_detalhamento_edicao",
            value=resumo_sem_quebra(f"{len(compras)} {'compra' if len(compras) == 1 else 'compras'}",
                                    f"Valor detalhado: {formatar_moeda(f['detalhado'])}", separador="  •  "),
            suffix_icon=botao_gerenciar_campo, on_click=lambda e: detalhes(), **f1_estilo(ft.Icons.LAYERS_OUTLINED))
        descricao_original = sc["descricao"]
        campo_descricao = ft.TextField(label="Descrição (opcional)", value=descricao_original or "",
                                       hint_text=f"Até {limites.LIMITE_DESCRICAO} caracteres", multiline=True,
                                       min_lines=2, max_lines=8, color=cores.texto_principal,
                                       data="f1_descricao_edicao_superconta", **f1_estilo(ft.Icons.NOTES))
        # Etapa 1B (Observação 08): as explicações que ficavam embaixo dos campos vão para o "i", antes do lápis.
        def info_e_lapis(mensagem, nome_info, data_info, lapis):
            return ft.Row(tight=True, spacing=0, controls=[
                botao_informacao(mensagem, nome_info, data_info, "f1_informacao_superconta"), lapis])

        campo_valor.suffix_icon = info_e_lapis(
            f"Só a fatura de {f1_nome_competencia(competencia).lower()}.", "Sobre o valor total da fatura",
            "f1_info_valor_superconta", botao_lapis("Editar valor total da fatura", focar(campo_valor)))
        campo_data.suffix_icon = info_e_lapis(
            "Vale para esta fatura e as seguintes sem pagamentos registrados.", "Sobre o vencimento da fatura",
            "f1_info_vencimento_superconta", botao_lapis("Editar data de vencimento da fatura", abrir_seletor))
        campo_fechamento.suffix_icon = f1_compactar_icones_do_campo(ft.Row(tight=True, spacing=0, controls=[
            botao_limpar_fechamento,
            botao_informacao(F1_INFO_FECHAMENTO + " Ao salvar, você escolhe se vale só para esta fatura ou também "
                             "para as seguintes.", "Sobre o fechamento da fatura", "f1_info_fechamento_superconta",
                             "f1_informacao_superconta"),
            botao_lapis("Editar data de fechamento da fatura", abrir_seletor_fechamento)]))

        # Resumo da fatura com a prévia do total digitado.
        texto_nao_detalhado = ft.Text("", size=17, weight=ft.FontWeight.BOLD, color=cores.texto_principal,
                                      data="f1_previa_nao_detalhado")
        texto_total = ft.Text("", size=17, weight=ft.FontWeight.BOLD, color=cores.texto_principal,
                              data="f1_previa_total")
        nota = ft.Text("", size=12, color=cores.texto_secundario, visible=False, data="f1_nota_resumo_edicao")
        resumo = f1_faixa_de_valores([
            (ft.Icons.LAYERS_OUTLINED, "Valor detalhado", formatar_moeda(f["detalhado"])),
            (ft.Icons.DESCRIPTION_OUTLINED, "Compras não detalhadas", texto_nao_detalhado),
            (ft.Icons.CREDIT_CARD, "Total da fatura", texto_total),
        ], data="f1_resumo_edicao_superconta",
            titulo=f1_titulo_com_mes("Resumo da fatura", competencia, "f1_titulo_resumo_edicao"))
        resumo.content.controls.append(nota)
        erro = ft.Text("", color=cores.texto_erro, size=12)

        def total_digitado():
            return parse_valor(campo_valor.value)

        def ha_alteracao():
            total = total_digitado()
            return (
                (campo_nome.value or "").strip() != sc["nome"]
                or total is None or database.centavos_de(total) != database.centavos_de(f["total"])
                or data_escolhida["valor"] != vencimento_original
                or fechamento_escolhido["valor"] != fechamento_original
                or limites.normalizar_descricao(campo_descricao.value) != limites.normalizar_descricao(descricao_original)
            )

        def atualizar(e=None):
            total = total_digitado()
            nota.visible = True
            if total is None:
                texto_nao_detalhado.value = texto_total.value = "—"
                nota.value = "Informe um valor válido para ver a prévia."
            else:
                centavos = database.centavos_de(total)
                texto_total.value = formatar_moeda(total)
                texto_nao_detalhado.value = formatar_moeda(max(0, centavos - database.centavos_de(f["detalhado"])) / 100)
                if centavos == database.centavos_de(f["total"]):
                    nota.visible = False
                    texto_nao_detalhado.value = formatar_moeda(f["nao_detalhado"])
                elif centavos < database.centavos_de(f["total_lancamentos"]):
                    nota.value = (f"O total não pode ser menor que as compras desta fatura "
                                  f"({formatar_moeda(f['total_lancamentos'])}).")
                elif centavos < situacao["pago_centavos"]:
                    nota.value = (f"O total não pode ser menor que o já pago "
                                  f"({formatar_moeda(pagamentos.reais(situacao['pago_centavos']))}).")
                else:
                    nota.value = "Prévia considerando o novo total. Nenhuma alteração foi salva."
            campo_fechamento.error = erro_do_fechamento()
            f1_habilitar(botao_salvar, ha_alteracao() and campo_fechamento.error is None)
            page.update()

        def salvar(escopo_fechamento=None):
            nome = (campo_nome.value or "").strip()
            descricao = limites.normalizar_descricao(campo_descricao.value)
            total = total_digitado()
            erro.value = (
                "Digite um nome para a superconta." if not nome else
                erro_de_limite("nome_conta", nome, limites.LIMITE_NOME_CONTA)
                or erro_de_limite("descricao", descricao, limites.LIMITE_DESCRICAO)
                or ("Informe um valor válido." if total is None else "")
            )
            if erro.value:
                page.update()
                return
            novo_total = total if database.centavos_de(total) != database.centavos_de(f["total"]) else None
            nova_data = data_escolhida["valor"].isoformat() if data_escolhida["valor"] != vencimento_original else None
            mudou_fechamento = fechamento_escolhido["valor"] != fechamento_original
            if mudou_fechamento and erro_do_fechamento():
                atualizar()
                return
            if mudou_fechamento and escopo_fechamento is None:  # Sino 6.16: só esta fatura ou daqui em diante
                perguntar_escopo_do_fechamento()
                return
            extras = {}
            if mudou_fechamento:
                extras = {"data_fechamento": (fechamento_escolhido["valor"].isoformat()
                                              if fechamento_escolhido["valor"] else None),
                          "escopo_fechamento": escopo_fechamento}
            try:
                gravado = supercontas.editar_superconta(
                    superconta_id, competencia, nome, descricao=descricao, total=novo_total, data_vencimento=nova_data,
                    **extras)
            except (supercontas.SupercontaError, database.ValorMenorQuePagoError,
                    limites.LimiteDeCaracteresError) as recusa:
                erro.value = f1_mensagem_de_recusa(recusa)
                page.update()
                return
            # Padrão de Editar conta: só os campos alterados, com o valor anterior e o novo.
            mensagem = montar_mensagem_alteracao(
                sc["nome"], nome, f["total"], total if novo_total is not None else f["total"],
                vencimento_original, data_escolhida["valor"],
                descricao_antiga=descricao_original, descricao_nova=descricao) or ""
            mes = f1_nome_competencia(competencia).lower()
            mensagem = mensagem.replace("o valor de ", f"o total da fatura de {mes} de ", 1)
            frases = [mensagem]
            if novo_total is not None:
                frases.append(f"O valor não detalhado passou de {formatar_moeda(f['nao_detalhado'])} para "
                              f"{formatar_moeda(max(0.0, total - f['detalhado']))}.")
            if nova_data is not None:
                frases.append(f"O novo vencimento vale para a fatura de {mes} e as próximas sem pagamentos.")
            if mudou_fechamento and gravado and gravado["fechamento"]:
                # AC05.1: a mensagem descreve exatamente o que foi gravado (4 casos; "padrão" só no novo padrão).
                frases.extend(f1_frases_do_fechamento(gravado["fechamento"], competencia))
                if not frases[0]:
                    frases[0] = ("Fechamento removido." if gravado["fechamento"]["data"] is None
                                 else "Fechamento salvo.")
            if nome != sc["nome"] or descricao != limites.normalizar_descricao(descricao_original):
                frases.append("Nome e descrição valem para todas as faturas.")
            f1_dialogo_alteracao_salva([frase for frase in frases if frase], detalhes)

        def f1_bloco_de_ajustes_removidos(ajustes):
            """AV06 (25/12/2026): "Ajustes individuais que serão removidos:", um por linha ("Fevereiro de 2027 —
            02/02/2027"), com rolagem interna (barra visível) a partir de 6."""
            linhas = [ft.Text(f"• {f1_nome_competencia(a['competencia'])} — "
                              f"{f1_data_br(a['data']) if a['data'] else 'removido só nessa fatura'}",
                              size=13, color=cores.aviso_texto, data="f1_escopo_ajuste_removido") for a in ajustes]
            rolagem = len(linhas) > 5
            return ft.Container(
                data="f1_escopo_ajustes_removidos", bgcolor=cores.aviso_fundo, border_radius=10, padding=12,
                width=460,  # a largura do conteúdo do diálogo (limitada por ela em janela estreita)
                content=ft.Column(spacing=6, tight=True, controls=[
                    ft.Text("Ajustes individuais que serão removidos:", size=13, weight=ft.FontWeight.BOLD,
                            color=cores.aviso_texto),
                    ft.Column(spacing=4, tight=True, controls=linhas, data="f1_escopo_lista_ajustes",
                              scroll=ft.ScrollMode.ALWAYS if rolagem else None, height=5 * 22 if rolagem else None)]))

        def perguntar_escopo_do_fechamento():
            """Sino 6.16 (AC01/AC05.1): alteração ou remoção, só nesta fatura ou desta em diante. Antes de
            confirmar, a pessoa vê o que cada opção faz -- inclusive os ajustes individuais seguintes que a
            remoção abrangente desfaz e os padrões futuros que um novo padrão substitui."""
            def escolher(escopo):
                page.pop_dialog()
                salvar(escopo)

            mes = f1_nome_competencia(competencia).lower()
            remocao = fechamento_escolhido["valor"] is None
            seguintes = supercontas.ajustes_depois_de(superconta_id, competencia)
            futuros = [p for p in sc["fechamento_padroes"] if p["desde"] > competencia]
            removidos = []  # AV06: só na remoção abrangente
            if remocao:
                titulo = "Como deseja remover o fechamento?"
                somente = (f"Somente esta fatura: a fatura de {mes} fica sem fechamento. As outras faturas não "
                           "mudam.")
                em_diante = (f"Esta fatura e as seguintes: nenhuma fatura terá fechamento a partir de {mes}. As "
                             "faturas anteriores não mudam.")
                consequencias = []
                # AV06 (25/12/2026): a remoção abrangente desfaz as exceções DESTA competência em diante
                # (supercontas._aplicar_fechamento); a lista é a mesma da mensagem depois de gravar.
                removidos = supercontas.ajustes_da_remocao_em_diante(superconta_id, competencia)
            else:
                nova = fechamento_escolhido["valor"].strftime("%d/%m/%Y")
                titulo = "Como deseja aplicar o novo fechamento?"
                somente = (f"Somente esta fatura: {nova} vale só para a fatura de {mes} (ajuste individual). "
                           "O padrão das outras faturas não muda.")
                em_diante = (f"Esta fatura e as seguintes: novo padrão a partir de {mes}. As faturas anteriores "
                             "não mudam.")
                consequencias = []
                if seguintes:
                    consequencias.append(f"Com o novo padrão, continuam como estão os fechamentos individuais de: "
                                         f"{f1_lista_de_ajustes(seguintes)}.")
                if futuros:
                    consequencias.append("Com o novo padrão, o fechamento configurado a partir de "
                                         f"{f1_nome_competencia(futuros[0]['desde']).lower()} é substituído.")
            page.show_dialog(ft.AlertDialog(
                modal=True, bgcolor=cores.fundo_dialogo, data="f1_dialogo_escopo_fechamento", scrollable=True,
                title=ft.Text(titulo, color=cores.texto_principal),
                content=ft.Column(tight=True, spacing=12, width=460, controls=[
                    ft.Text("O fechamento é só uma data de referência: nenhuma compra, valor ou pagamento muda.",
                            color=cores.texto_principal),
                    ft.Text(somente, size=13, color=cores.texto_secundario, data="f1_escopo_texto_somente"),
                    ft.Text(em_diante, size=13, color=cores.texto_secundario, data="f1_escopo_texto_em_diante"),
                    *[ft.Text(texto, size=13, color=cores.aviso_texto, data="f1_escopo_consequencia")
                      for texto in consequencias],
                    *([f1_bloco_de_ajustes_removidos(removidos)] if removidos else [])]),
                actions=[ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                                       style=ft.ButtonStyle(color=cores.acao_primaria)),
                         ft.TextButton(content="Somente esta fatura", data="f1_fechamento_somente",
                                       on_click=lambda e: escolher("somente"),
                                       style=ft.ButtonStyle(color=cores.acao_primaria)),
                         ft.Button(content="Esta fatura e as seguintes", bgcolor=cores.acao_primaria,
                                   color=cores.texto_sobre_acao, data="f1_fechamento_em_diante",
                                   on_click=lambda e: escolher("em_diante"))]))

        # Etapa 1B (Observação 08): contadores dentro dos campos, ao lado do lápis.
        ligar_contador_interno(campo_nome, "nome_conta", limites.LIMITE_NOME_CONTA, "f1_contador_nome_superconta",
                               ao_mudar=atualizar,
                               extras=[botao_lapis("Editar nome da superconta", focar(campo_nome))])
        ligar_contador_interno(campo_descricao, "descricao", limites.LIMITE_DESCRICAO,
                               "f1_contador_descricao_superconta", ao_mudar=atualizar,
                               extras=[botao_lapis("Editar descrição", focar(campo_descricao))])
        campo_valor.on_change = atualizar

        botao_salvar = f1_botao_principal("Salvar alterações", ft.Icons.SAVE_OUTLINED, salvar,
                                          {"xs": 12, "sm": 4, "md": 3}, data="f1_salvar_superconta")
        rodape = f1_rodape(erro, [
            f1_botao_cancelar(voltar, {"xs": 6, "sm": 3, "md": 2}),
            f1_botao_contorno("Gerenciar compras", ft.Icons.LAYERS_OUTLINED, detalhes, {"xs": 6, "sm": 5, "md": 3},
                              data="f1_gerenciar_compras"),
            botao_salvar,
        ], "f1_rodape_editar_superconta")
        f1_mostrar_formulario(f1_cabecalho("Editar superconta", voltar), [
            ft.ResponsiveRow(data="f1_grade_editar_superconta", spacing=12, run_spacing=12,
                             vertical_alignment=ft.CrossAxisAlignment.START, controls=[
                # Sino 6.16 (grade aprovada): Nome | Categoria; Valor | Detalhamento; Fechamento | Vencimento;
                # Descrição. Numa coluna, nessa ordem.
                ft.Container(col={"xs": 12, "md": 6}, content=campo_nome),
                # AV05: a categoria automática, somente leitura e com cadeado.
                ft.Container(col={"xs": 12, "md": 6},
                             content=f1_campo_categoria_fixa("credito", "f1_categoria_edicao_superconta")),
                ft.Container(col={"xs": 12, "md": 6}, content=campo_valor),
                ft.Container(col={"xs": 12, "md": 6}, content=campo_detalhamento),
                ft.Container(col={"xs": 12, "md": 6}, content=campo_fechamento),
                ft.Container(col={"xs": 12, "md": 6}, content=campo_data),
                ft.Container(col=12, content=campo_descricao),
                ft.Container(col=12, content=resumo),
            ]),
        ], rodape, "f1_editar_superconta")
        atualizar()

    # --------------------------------------------------------------
    #  Registrar compra / Editar compra
    # --------------------------------------------------------------
    TIPOS_DE_COMPRA = (("unica", "Única"), ("parcelada", "Parcelada"), ("mensal", "Mensal"), ("anual", "Anual"))

    def f1_texto_do_tipo(tipo):
        if tipo["tipo"] == "unica":
            return "Única"
        if tipo["tipo"] == "parcelada":
            return f"Parcelada em {tipo['parcelas']} vezes"
        frequencia = "Recorrência mensal" if tipo["tipo"] == "mensal" else "Recorrência anual"
        if tipo["sem_termino"]:
            return f"{frequencia}, sem término"
        return f"{frequencia} até {MESES_PT[int(tipo['mes']) - 1].lower()} de {tipo['ano']}"

    # Rótulos que mudam com o tipo (pedido de 03/11: parcelamento ≠ recorrência).
    F1_ROTULO_VALOR = {None: "Valor da compra", "unica": "Valor da compra", "parcelada": "Valor total da compra",
                       "mensal": "Valor por mês", "anual": "Valor por ano"}
    F1_ROTULO_PRIMEIRA = {"unica": "Fatura de destino", "parcelada": "Primeira fatura do parcelamento",
                          "mensal": "Primeira fatura da recorrência", "anual": "Primeira fatura da recorrência"}
    F1_EXPLICACAO_TIPO = {
        "unica": ("Compra única", "Entra numa só fatura, pelo valor da compra.", "Ex.: farmácia de R$ 80,00."),
        "parcelada": ("Compra parcelada", "Existe um valor total conhecido, dividido num número definido de "
                      "parcelas (de 2 a 36), uma por fatura. A diferença de centavos fica na primeira parcela.",
                      "Ex.: celular de R$ 1.200,00 em 12 vezes."),
        "mensal": ("Recorrência mensal", "Um valor por ocorrência, repetido todo mês, com ou sem data de "
                   "término. Não tem valor total de compra: cada mês é uma cobrança.",
                   "Ex.: academia de R$ 100,00 por mês até dezembro; internet de R$ 120,00 sem término."),
        "anual": ("Recorrência anual", "Um valor por ocorrência, repetido uma vez por ano (no mês da primeira "
                  "fatura), com ou sem data de término.", "Ex.: anuidade de R$ 400,00."),
    }

    def f1_termino_do_tipo(tipo):
        if tipo["tipo"] in ("mensal", "anual") and not tipo["sem_termino"]:
            return f"{int(tipo['ano']):04d}-{int(tipo['mes']):02d}"
        return None

    def f1_previa_do_tipo(superconta_id, tipo, primeira, valor):
        """Prévia de como a compra entra nas faturas: (título, [controles]).
        Só leitura: usa as mesmas regras de criação (divisão das parcelas e
        datas das ocorrências do Sino), sem gravar nada."""
        texto = lambda t, **k: ft.Text(t, size=13, color=k.pop("cor", cores.texto_principal), **k)  # noqa: E731
        mes = f1_nome_competencia(primeira).lower()
        if tipo["tipo"] == "parcelada":
            if valor is None or database.centavos_de(valor) < tipo["parcelas"]:
                return "Prévia das parcelas", [texto("Informe o valor total da compra para ver as parcelas.",
                                                     cor=cores.texto_secundario)]
            linhas = []
            for n, valor_parcela in enumerate(supercontas.dividir_em_parcelas(valor, tipo["parcelas"]), 1):
                comp = supercontas.somar_meses(primeira, n - 1)
                vencimento = supercontas.obter_fatura(superconta_id, comp)["data_vencimento"]
                linhas.append(ft.Row(spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                    ft.Text(f"{n} de {tipo['parcelas']}", size=13, weight=ft.FontWeight.BOLD, width=56,
                            color=cores.texto_principal),
                    ft.Column(expand=True, spacing=0, controls=[
                        ft.Text(f"Fatura de {f1_nome_competencia(comp).lower()}", size=13,
                                color=cores.texto_principal),
                        ft.Text(f"vence {f1_data_br(vencimento)}", size=12, color=cores.texto_secundario)]),
                    ft.Text(formatar_moeda(valor_parcela), size=13, weight=ft.FontWeight.BOLD,
                            color=cores.texto_principal)]))
            return "Prévia das parcelas", [
                texto(f"{tipo['parcelas']} parcelas de {formatar_moeda(valor)} no total. O vencimento de cada "
                      "parcela é o da fatura em que ela entra.", cor=cores.texto_secundario), *linhas]
        if tipo["tipo"] in ("mensal", "anual"):
            por = "mês" if tipo["tipo"] == "mensal" else "ano"
            termino = f1_termino_do_tipo(tipo)
            valor_txt = formatar_moeda(valor) if valor is not None else "o valor informado"
            if tipo.get("variavel"):
                # Etapa 1C (Obs. 15; F1-03/F1-04): valor VARIÁVEL -- só a primeira ocorrência tem valor; as
                # seguintes entram com "Valor pendente" (contam zero até serem informadas). Nunca uma soma.
                if termino is None:
                    alcance = "sem término"
                else:
                    dia = supercontas.obter_superconta(superconta_id)["dia_vencimento"]
                    n = len(database._gerar_datas_ocorrencias(
                        tipo["tipo"], supercontas.data_da_fatura(dia, primeira), termino)) if termino >= primeira else 0
                    alcance = (f"até a fatura de {f1_nome_competencia(termino).lower()} ({n} "
                               f"{'ocorrência' if n == 1 else 'ocorrências'})")
                return "Prévia da recorrência", [
                    texto(f"Valor variável, a cada {por}, a partir da fatura de {mes}, {alcance}. {valor_txt} só "
                          f"na fatura de {mes}.", data="f1_previa_variavel"),
                    texto("As próximas ocorrências entram com “Valor pendente”: contam zero no total até você "
                          "informar o valor de cada uma, e a fatura não pode ser quitada por inteiro enquanto isso. "
                          "Não existe um total definido.", cor=cores.texto_secundario)]
            if termino is None:
                return "Prévia da recorrência", [texto(
                    f"{valor_txt} por {por}, a partir da fatura de {mes}, sem término. Não é parcelamento: não "
                    "existe um total definido.")]
            dia = supercontas.obter_superconta(superconta_id)["dia_vencimento"]
            ocorrencias = len(database._gerar_datas_ocorrencias(
                tipo["tipo"], supercontas.data_da_fatura(dia, primeira), termino)) if termino >= primeira else 0
            linhas = [texto(f"{valor_txt} por {por}, da fatura de {mes} até a de "
                            f"{f1_nome_competencia(termino).lower()}: {ocorrencias} "
                            f"{'ocorrência' if ocorrencias == 1 else 'ocorrências'}.")]
            if valor is not None and ocorrencias:
                linhas.append(texto(f"Soma no período: {formatar_moeda(valor * ocorrencias)}. É uma recorrência com "
                                    "término, não um parcelamento: cada ocorrência é uma cobrança de mesmo valor.",
                                    cor=cores.texto_secundario))
            return "Prévia da recorrência", linhas
        return "Prévia", [texto(f"Entra só na fatura de {mes}.")]

    def f1_chips(opcoes, escolhido, ao_escolher, prefixo):
        def estilo(ativo):
            return ft.ButtonStyle(
                bgcolor=cores.chip_ativo_fundo if ativo else cores.chip_inativo_fundo,
                color=cores.chip_ativo_texto if ativo else cores.chip_inativo_texto,
                side=None if ativo else ft.BorderSide(1, cores.borda_suave),
                shape=ft.RoundedRectangleBorder(radius=10), elevation=0,
                text_style=ft.TextStyle(size=13, weight=ft.FontWeight.BOLD), padding=ft.Padding(4, 12, 4, 12))
        linha = ft.ResponsiveRow(spacing=8, run_spacing=8, controls=[
            ft.Button(content=rotulo, height=40, data=f"{prefixo}{valor}", col={"xs": 6, "sm": 12 // len(opcoes)},
                      on_click=lambda e, v=valor: ao_escolher(v)) for valor, rotulo in opcoes])

        def marcar(valor):
            for botao in linha.controls:
                botao.style = estilo(botao.data == f"{prefixo}{valor}")
        marcar(escolhido)
        return linha, marcar

    def f1_dialogo_tipo_da_compra(tipo, primeira, ao_confirmar, foco, campo_valor=None, superconta_id=None):
        """"Configurar tipo da compra" no padrão de "Configurar recorrência"
        (Nova conta 6.11): Única, Parcelada, Mensal e Anual, cada um com a sua
        explicação e exemplo; o valor (sincronizado com o formulário) tem o
        rótulo do tipo e a prévia mostra como a compra entra nas faturas."""
        rascunho = dict(tipo)
        if rascunho["tipo"] is None:
            rascunho["tipo"] = "unica"
        sem_termino = ft.Switch(value=rascunho["sem_termino"], active_color=cores.acao_primaria)
        ano_atual = date.today().year
        campo_valor_tipo = ft.TextField(
            value=(campo_valor.value if campo_valor is not None else "") or "", hint_text="0,00",
            keyboard_type=ft.KeyboardType.NUMBER, color=cores.texto_principal, data="f1_valor_no_tipo",
            prefix=ft.Text("R$ ", size=15, color=cores.texto_secundario), **f1_estilo(ft.Icons.PAYMENTS_OUTLINED))
        f1_campo_monetario(campo_valor_tipo)
        campo_parcelas = ft.Dropdown(label="Em quantas vezes deseja parcelar?", color=cores.texto_principal,
                                     expand=True, value=str(rascunho["parcelas"]), data="f1_numero_de_parcelas",
                                     options=[ft.dropdown.Option(key=str(n), text=f"{n} vezes")
                                              for n in range(supercontas.MINIMO_PARCELAS, supercontas.MAXIMO_PARCELAS + 1)],
                                     **estilo_lista())
        campo_mes = ft.Dropdown(label="Mês", color=cores.texto_principal, expand=True, value=rascunho["mes"],
                                options=[ft.dropdown.Option(key=str(i), text=MESES_PT[i - 1]) for i in range(1, 13)],
                                **estilo_lista())
        campo_ano = ft.Dropdown(label="Ano", color=cores.texto_principal, expand=True, value=rascunho["ano"],
                                options=[ft.dropdown.Option(key=str(a), text=str(a))
                                         for a in range(ano_atual - 1, ano_atual + 11)], **estilo_lista())
        linha_parcelas = ft.Row(controls=[campo_parcelas])
        linha_sem_termino = ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
            ft.Text("Sem data de término", size=13, color=cores.texto_principal), sem_termino])
        rotulo_termino = ft.Text("Última fatura da recorrência (término)", size=13, color=cores.texto_principal)
        linha_termino = ft.Column(spacing=6, controls=[rotulo_termino, ft.Row(spacing=8, controls=[campo_mes, campo_ano])])
        titulo_tipo = ft.Text("", size=14, weight=ft.FontWeight.BOLD, color=cores.texto_principal)
        explicacao = ft.Text("", size=13, color=cores.texto_principal)
        exemplo = ft.Text("", size=12, color=cores.texto_secundario, italic=True)
        cartao_explicacao = ft.Container(
            data="f1_explicacao_tipo", bgcolor=cores.fundo_card, border=ft.Border.all(1, cores.borda_suave),
            border_radius=12, padding=12, content=ft.Column(spacing=4, controls=[titulo_tipo, explicacao, exemplo]))
        primeira_texto = ft.Text("", size=13, color=cores.texto_secundario, data="f1_primeira_no_tipo")
        titulo_previa = ft.Text("", size=14, weight=ft.FontWeight.BOLD, color=cores.texto_principal)
        previa = ft.Column(spacing=6, data="f1_previa_no_tipo")

        def atualizar():
            t = rascunho["tipo"]
            marcar(t)
            titulo_tipo.value, explicacao.value, exemplo.value = F1_EXPLICACAO_TIPO[t]
            campo_valor_tipo.label = F1_ROTULO_VALOR[t]
            linha_parcelas.visible = t == "parcelada"
            linha_sem_termino.visible = t in ("mensal", "anual")
            linha_termino.visible = t in ("mensal", "anual") and not rascunho["sem_termino"]
            primeira_texto.value = f"{F1_ROTULO_PRIMEIRA[t]}: {f1_nome_competencia(primeira()).lower()} " \
                                   "(pode ser trocada no formulário)."
            if superconta_id is not None:
                titulo_previa.value, previa.controls = f1_previa_do_tipo(
                    superconta_id, rascunho, primeira(), parse_valor(campo_valor_tipo.value))

        def atualizar_e_redesenhar(e=None):
            atualizar()
            page.update()

        def escolher(valor):
            rascunho["tipo"] = valor
            atualizar_e_redesenhar()

        linha_tipo, marcar = f1_chips(TIPOS_DE_COMPRA, rascunho["tipo"], escolher, "f1_tipo_compra_")

        def ao_mudar_sem_termino(e):
            rascunho["sem_termino"] = sem_termino.value
            atualizar_e_redesenhar()

        def ao_escolher(chave, campo, conversao=str):
            def tratar(e):
                rascunho[chave] = conversao(campo.value)
                atualizar_e_redesenhar()
            return tratar

        sem_termino.on_change = ao_mudar_sem_termino
        campo_parcelas.on_select = ao_escolher("parcelas", campo_parcelas, int)
        campo_mes.on_select = ao_escolher("mes", campo_mes)
        campo_ano.on_select = ao_escolher("ano", campo_ano)
        campo_valor_tipo.on_change = atualizar_e_redesenhar
        erro = ft.Text("", color=cores.texto_erro, size=12)

        def confirmar(e):
            termino = f1_termino_do_tipo(rascunho)
            if termino is not None and termino < primeira():
                erro.value = "O término não pode ser anterior à primeira fatura."
                page.update()
                return
            tipo.update(rascunho)
            if campo_valor is not None:
                campo_valor.value = campo_valor_tipo.value  # valor sincronizado com o formulário
            page.pop_dialog()
            ao_confirmar()
            page.run_task(foco)

        atualizar()
        page.show_dialog(ft.AlertDialog(
            modal=True, bgcolor=cores.fundo_dialogo, data="f1_dialogo_tipo_compra",
            title=ft.Text("Configurar tipo da compra", color=cores.texto_principal),
            scrollable=True,
            content=ft.Column(tight=True, spacing=12, width=548, controls=[
                ft.Text("Escolha como esta compra entra nas faturas.", color=cores.texto_principal),
                linha_tipo, cartao_explicacao, campo_valor_tipo, linha_parcelas, linha_sem_termino, linha_termino,
                primeira_texto, ft.Container(
                    bgcolor=cores.grafico_total_fundo, border=ft.Border.all(1, cores.grafico_total_borda),
                    border_radius=RAIO_EDICAO, padding=12,
                    content=ft.Column(spacing=6, controls=[titulo_previa, previa])),
                erro]),
            actions=[ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                                   style=ft.ButtonStyle(color=cores.acao_primaria)),
                     ft.Button(content="Confirmar", bgcolor=cores.acao_primaria, color=cores.texto_sobre_acao,
                               on_click=confirmar)],
        ))

    def f1_seletor_mes_ano(competencia, ao_mudar=None):
        """Mês e Ano de uma competência ("AAAA-MM"): (linha, campo_mes, campo_ano). Etapa 1A: em janela
        estreita, um sobre o outro. Usado na primeira fatura do cadastro e na P02 (alteração)."""
        ano_atual = date.today().year
        ano, mes = competencia.split("-")
        campo_mes = ft.Dropdown(label="Mês", color=cores.texto_principal, expand=True, value=str(int(mes)),
                                options=[ft.dropdown.Option(key=str(i), text=MESES_PT[i - 1]) for i in range(1, 13)],
                                **estilo_lista())
        campo_ano = ft.Dropdown(label="Ano", color=cores.texto_principal, expand=True, value=str(int(ano)),
                                options=[ft.dropdown.Option(key=str(a), text=str(a))
                                         for a in range(min(ano_atual, int(ano)) - 2, max(ano_atual, int(ano)) + 11)],
                                **estilo_lista())
        if ao_mudar is not None:
            campo_mes.on_select = campo_ano.on_select = lambda e: ao_mudar(
                f"{int(campo_ano.value):04d}-{int(campo_mes.value):02d}")

        # Etapa 1A: em janela estreita, Mês e Ano um sobre o outro (como no diálogo de término da 6.13).
        estreita = isinstance(page.width, (int, float)) and 0 < page.width < 600
        if estreita:
            campo_mes.expand = campo_ano.expand = False
        linha_mes_ano = (ft.Column(spacing=12, controls=[campo_mes, campo_ano],
                                   horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
                         if estreita else ft.Row(spacing=8, controls=[campo_mes, campo_ano]))
        return linha_mes_ano, campo_mes, campo_ano

    def f1_dialogo_primeira_fatura(atual, ao_confirmar, foco, titulo="Primeira fatura"):
        linha_mes_ano, campo_mes, campo_ano = f1_seletor_mes_ano(atual["valor"])

        def confirmar(e):
            atual["valor"] = f"{int(campo_ano.value):04d}-{int(campo_mes.value):02d}"
            page.pop_dialog()
            ao_confirmar()
            page.run_task(foco)

        page.show_dialog(ft.AlertDialog(
            modal=True, bgcolor=cores.fundo_dialogo, data="f1_dialogo_primeira_fatura",
            title=ft.Text(titulo, color=cores.texto_principal),
            content=ft.Column(tight=True, spacing=12, width=420, controls=[
                ft.Text("Escolha a fatura (mês de competência) em que a compra entra. Com a data da compra e o "
                        "fechamento configurado, o Sino sugere uma fatura; se precisar, consulte o banco ou o "
                        "aplicativo do cartão.", color=cores.texto_principal),
                linha_mes_ano]),
            actions=[ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                                   style=ft.ButtonStyle(color=cores.acao_primaria)),
                     ft.Button(content="Confirmar", bgcolor=cores.acao_primaria, color=cores.texto_sobre_acao,
                               on_click=confirmar)],
        ))

    # AC05.3 (11/12/2026): com o fechamento configurado, a data da compra SUGERE a fatura (a escolha é da pessoa).
    F1_INFO_DATA_DA_COMPRA = ("Opcional. Com o fechamento da superconta configurado, a data da compra sugere a "
                              "fatura; a escolha final é sua. Pode ser de outro mês que o da fatura, mas não pode "
                              "ser posterior a hoje.")
    F1_INFO_FATURA = ("É a fatura que decide a cobrança. Com a data da compra e o fechamento configurado, o Sino "
                      "sugere uma fatura; você pode escolher outra.")
    # Sino 6.16: fechamento das faturas de crédito.
    F1_INFO_FECHAMENTO = ("Opcional. Data de referência informada por você, não confirmada pelo banco: as compras até "
                          "a véspera do fechamento entram nesta fatura, e as do dia do fechamento em diante, na "
                          "seguinte. Serve para sugerir a fatura das compras; não muda valores nem pagamentos.")
    F1_INFO_PRIMEIRA_FATURA_PARCELADA = ("A primeira fatura determina o início do parcelamento. Sua alteração "
                                         "redistribui todas as parcelas, sem modificar a data da compra.")

    def f1_erro_da_data_da_compra(data_escolhida):
        """Etapa 1B (Observação 10): a data da compra não pode ser posterior a hoje (data local)."""
        hoje = date.today()
        if data_escolhida is not None and data_escolhida > hoje:
            return f"A data da compra não pode ser posterior a hoje ({hoje.strftime('%d/%m/%Y')})."
        return ""

    def f1_campo_data_da_compra(valor_inicial, ao_mudar, lapis=False, padrao_613=False):
        """Data da compra (opcional): calendário dentro do campo, botão para limpar (só com data) e o
        "i" com a regra (Etapa 1B: antes, um texto de ajuda embaixo). `padrao_613` (Adicionar/Detalhar):
        o campo de data da Nova conta; `lapis` (Editar compra): o lápis no lugar do calendário.
        Etapa 1B (Observação 10): o calendário não oferece dias depois de hoje; quem salva confere com
        `f1_erro_da_data_da_compra` (e o banco recusa). Uma data antiga já gravada depois de hoje é
        mostrada como está e só é conferida se for trocada."""
        data = {"valor": date.fromisoformat(valor_inicial) if valor_inicial else None}

        def mostrar_limpar():
            botao_limpar.visible = data["valor"] is not None

        def ao_escolher(e):
            if e.control.value:
                data["valor"] = e.control.value.date()
                campo.value = data["valor"].strftime("%d/%m/%Y")
                mostrar_limpar()
                ao_mudar()

        hoje = date.today()
        seletor = criar_seletor_data(first_date=date(2000, 1, 1), last_date=hoje, on_change=ao_escolher)
        page.overlay.append(seletor)

        def abrir(e):
            # Etapa 1C (Observação 14): o limite é a data local de HOJE no momento em que o calendário abre
            # (não a da abertura do formulário): dias, meses e anos depois dela ficam indisponíveis, também no
            # modo de digitação ("Data fora do intervalo permitido."). Meses e anos anteriores continuam.
            agora = date.today()
            seletor.last_date = agora
            # O calendário não aceita um valor depois do último dia (hoje): uma data antiga futura abre em hoje.
            seletor.value = min(data["valor"], agora) if data["valor"] else None
            page.show_dialog(seletor)

        def limpar(e):
            data["valor"] = None
            campo.value = ""
            mostrar_limpar()
            ao_mudar()

        botao_limpar = ft.IconButton(icon=icone_com_nome(ft.Icons.CLOSE, "Limpar data da compra",
                                                         cores.texto_secundario, 20),
                                     icon_size=20, icon_color=cores.texto_secundario, on_click=limpar,
                                     data="f1_limpar_data_da_compra")
        info = botao_informacao(F1_INFO_DATA_DA_COMPRA, "Sobre a data da compra", "f1_info_data_da_compra",
                                "f1_informacao_compra")
        if lapis:
            escolher = ft.IconButton(icon=icone_com_nome(ft.Icons.EDIT_OUTLINED, "Escolher data da compra",
                                                         cores.texto_secundario, 20),
                                     icon_size=20, icon_color=cores.texto_secundario, on_click=abrir,
                                     data="f1_escolher_data_da_compra")
        else:
            escolher = ft.IconButton(icon=icone_com_nome(ft.Icons.CALENDAR_MONTH, "Escolher data da compra",
                                                         cores.acao_primaria),
                                     icon_color=cores.acao_primaria, data="f1_escolher_data_da_compra", on_click=abrir)
        campo = ft.TextField(
            label="Data da compra (opcional)", hint_text="dd/mm/aaaa", read_only=True, can_request_focus=False,
            value=data["valor"].strftime("%d/%m/%Y") if data["valor"] else "", color=cores.texto_principal,
            on_click=abrir, data="f1_data_da_compra",
            suffix_icon=ft.Row(tight=True, spacing=0, controls=[botao_limpar, info, escolher]),
            **estilo_campo_criacao(ft.Icons.EVENT_OUTLINED))
        mostrar_limpar()
        return campo, data

    def f1_texto_heranca_categoria(sc):
        """Herança dinâmica da categoria (03/11), o texto do "i" da Categoria da compra."""
        categoria_sc = f1_categorias().get(sc["categoria_id"])
        return (f"Sem categoria própria: nos gráficos, a compra entra em \"{categoria_sc['nome']}\", a categoria da "
                "superconta." if categoria_sc else
                "Sem categoria própria e superconta sem categoria: a compra fica em \"Sem categoria\".")

    # Etapa 1C (Observação 13): espaço, a partir da borda direita do seletor, ocupado pelo ícone de abrir
    # a lista (seta: 48 px) ou pela seta + lápis de Editar compra (~84 px). O "i" fica logo à esquerda dele.
    F1_RECUO_INFO_SETA, F1_RECUO_INFO_SETA_E_LAPIS = 40, 80

    def f1_categoria_com_informacao(sc, campo_categoria, recuo=None):
        """Categoria da compra com o "i" da herança DENTRO da borda do seletor (Etapa 1C, Observação 13;
        na 1B ficava ao lado). O "i" é um botão próprio sobreposto ao seletor (Stack), à esquerda da seta:
        o toque nele mostra o texto e não chega ao seletor, então a lista não abre; o resto do campo abre a
        lista como sempre. O seletor ocupa a largura toda, sem perder espaço para o "i"."""
        recuo = F1_RECUO_INFO_SETA if recuo is None else recuo
        return ft.Stack(data="f1_categoria_com_info", controls=[
            ft.Row(controls=[campo_categoria]),
            ft.Container(right=recuo, top=0, bottom=0, alignment=ft.Alignment.CENTER, content=botao_informacao(
                f1_texto_heranca_categoria(sc), "Sobre a categoria da compra", "f1_info_categoria",
                "f1_informacao_compra"))])

    def f1_colunas_do_painel(largura):
        """AV01.1 (25/12/2026): colunas das informações do painel do cadastro de compra pela largura da janela
        -- 4 lado a lado (a partir de 900 px), 2 × 2 (de 560 px) ou uma por linha (abaixo). Limites com folga
        para datas e valores de até R$ 100.000,00 em negrito: nada é partido nem cortado (em 420 px, duas
        colunas partiam "10/12/2026")."""
        largura = largura or 1000
        return 4 if largura >= 900 else 2 if largura >= 560 else 1

    def f1_faixa_da_compra(sc, f, competencia, modo="adicionar", disponivel=None, colunas=4):
        """AC06 (RV02, 11/12/2026) e AV01.1/AV02.1 (25/12/2026): painel da fatura selecionada no cadastro.
        Cabeçalho: ícone da superconta de crédito, nome e a competência em destaque verde. Informações pela
        regra única da competência (também para mês ainda sem fatura: datas previstas, nada é criado):
        Fechamento ("Não informado" sem fechamento), Vencimento, Valor total e -- em Adicionar -- Valor
        detalhado ou -- em Detalhar -- Disponível para detalhar (`disponivel`, de
        supercontas.disponivel_para_detalhar; None = fatura sem total informado: "Não se aplica"). `colunas`
        (f1_colunas_do_painel): 4 com divisórias verticais, 2 × 2, ou 1 (uma informação por linha)."""
        fechamento = f["fechamento"]["data"]
        if modo == "detalhar":
            quarto = (ft.Icons.LAYERS_OUTLINED, "Disponível para detalhar",
                      "Não se aplica" if disponivel is None else formatar_moeda(disponivel), "f1_painel_disponivel")
        else:
            quarto = (ft.Icons.DESCRIPTION_OUTLINED, "Valor detalhado", formatar_moeda(f["detalhado"]),
                      "f1_painel_detalhado")
        itens = [
            (ft.Icons.EVENT_AVAILABLE_OUTLINED, "Fechamento",
             f1_data_br(fechamento) if fechamento else "Não informado", "f1_painel_fechamento"),
            (ft.Icons.CALENDAR_MONTH, "Vencimento", f1_data_br(f["data_vencimento"]), "f1_painel_vencimento"),
            (ft.Icons.PAYMENTS_OUTLINED, "Valor total", formatar_moeda(f["total"]), "f1_painel_total"),
            quarto,
        ]
        mes = f1_nome_competencia(competencia)
        cabecalho = ft.Row(spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
            f1_circulo(ft.Icons.CREDIT_CARD, 36),
            ft.Row(expand=True, wrap=True, spacing=10, run_spacing=4,
                   vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                       ft.Text(sc["nome"], size=15, weight=ft.FontWeight.BOLD, color=cores.texto_principal,
                               data="f1_titulo_contexto_compra", semantics_label=f"{sc['nome']} — {mes}"),
                       # Selo da competência: fundo do cartão e contorno verde discreto (o verde translúcido
                       # sobre a faixa ficava abaixo de 4,5:1 no tema claro).
                       ft.Container(data="f1_competencia_contexto_compra", border_radius=999,
                                    bgcolor=cores.fundo_card,
                                    border=ft.Border.all(1, ft.Colors.with_opacity(0.45, cores.detalhes_icone)),
                                    padding=ft.Padding(10, 3, 10, 3),
                                    content=ft.Text(mes, size=13, weight=ft.FontWeight.BOLD,
                                                    color=cores.detalhes_icone))])])

        def celula(icone, rotulo, valor, data):
            texto_valor = ft.Text(valor, size=16, weight=ft.FontWeight.BOLD, color=cores.texto_principal, data=data)
            texto_rotulo = ft.Text(rotulo, size=13, color=cores.texto_secundario)
            # Em uma coluna (janela estreita), ícone menor; o rótulo fica sempre acima do valor -- lado a lado,
            # "Disponível para detalhar" e o valor não cabem em 320 px sem partir palavras.
            return ft.Row(spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                f1_circulo(icone, 32 if colunas == 1 else 36),
                ft.Column(expand=True, spacing=0, controls=[texto_rotulo, texto_valor])])

        celulas = [celula(*item) for item in itens]

        def linha(grupo):
            """Células lado a lado; divisória vertical discreta à esquerda de cada uma, menos a primeira."""
            return ft.Row(spacing=14, vertical_alignment=ft.CrossAxisAlignment.START, controls=[
                ft.Container(expand=True, content=c, padding=ft.Padding(14 if i else 0, 0, 0, 0),
                             border=ft.Border(left=ft.BorderSide(1, cores.grafico_total_borda)) if i else None)
                for i, c in enumerate(grupo)])

        if colunas == 4:
            informacoes = [linha(celulas)]
        elif colunas == 2:
            informacoes = [linha(celulas[:2]), linha(celulas[2:])]
        else:
            informacoes = celulas
        return ft.Container(data="f1_contexto_compra", bgcolor=cores.grafico_total_fundo,
                            border=ft.Border.all(1, cores.grafico_total_borda), border_radius=RAIO_EDICAO,
                            padding=ft.Padding(16, 12, 16, 12),
                            content=ft.Column(spacing=10 if colunas > 1 else 8, controls=[cabecalho, *informacoes]))

    F1_TIPOS_COMPRA = (("unica", "Única", ft.Icons.EVENT_OUTLINED), ("parcelada", "Parcelada", ft.Icons.LAYERS_OUTLINED),
                       ("mensal", "Recorrente mensal", ft.Icons.AUTORENEW),
                       ("anual", "Recorrente anual", ft.Icons.CALENDAR_MONTH_OUTLINED))

    def f1_cabecalho_613(titulo, ao_voltar, data):
        """Cabeçalho da Nova conta da 6.13: "Voltar" à esquerda e o título centralizado (a mesma peça)."""
        return cabecalho_do_formulario(titulo, ao_voltar, data, f"{data}_voltar")

    def mostrar_registrar_compra(superconta_id, competencia, mes_inicio=None, modo="adicionar"):
        """Adicionar compra / Detalhar compra (descendente). Regras e fluxos do protótipo F1: o caminho
        de origem decide o `modo` -- "adicionar" (despesa nova, soma ao total) ou "detalhar" (usa as
        compras não detalhadas; o total não muda) --, a prévia mostra o efeito em cada fatura e a
        gravação passa por `f1_salvar_compra_nova`.

        Etapa 1A (12/11/2026, Observação 07): o formulário é o da Nova conta da 6.13, com as MESMAS
        peças (`estilo_campo_criacao`, `ligar_contador_interno`, `desenhar_cartoes_de_tipo`,
        `campo_tipo_de_valor`, `mostrar_dialogo_termino_da_recorrencia`,
        `campo_valor_estimado_das_parcelas`, `cabecalho_do_formulario`, `estilo_botao_rodape`) e a
        mesma organização em duas colunas: Data da compra no lugar da Data de vencimento; a fatura
        (que é o que decide a cobrança) num campo próprio, na linha inteira. Única vem escolhida
        (Observação 05). A grade só é remontada quando o tipo ou a forma da tela mudam; digitar só
        atualiza valores, rótulos e prévia -- o campo em edição não é recriado e não perde o foco
        (Observação 04)."""
        page.controls.clear()
        page.overlay.clear()
        page.padding = 0
        mes_inicio = mes_inicio or tuple(map(int, competencia.split("-")))
        sc = supercontas.obter_superconta(superconta_id)
        if sc["modalidade"] == "avista":  # E5: formulário da compra à vista
            f1_formulario_compra_avista(superconta_id, competencia, mes_inicio)
            return
        meia = {"xs": 12, "sm": 6}  # lado a lado a partir de 576 px, como na conta comum da Nova conta

        def tela_aberta():
            return bool(page.controls) and getattr(page.controls[-1], "data", None) == "f1_registrar_compra"

        def voltar():
            mostrar_detalhes_superconta(superconta_id, competencia, mes_inicio)

        async def focar_depois(controle):
            await asyncio.sleep(0.05)
            if not tela_aberta():
                return
            try:
                await controle.focus()
            except Exception:  # noqa: BLE001 -- foco é só conveniência do teclado
                pass

        hoje = date.today()
        # Observação 05: Única escolhida na abertura. Recorrência: Fixo e "Sem data de término" (6.13).
        tipo = {"tipo": "unica", "parcelas": 2, "sem_termino": True, "mes": str(hoje.month), "ano": str(hoje.year),
                "variavel": False, "quantidade": "2"}
        primeira = {"valor": competencia}

        # ---- Nome | Categoria, Valor, Data da compra, Descrição (peças da Nova conta)
        campo_nome = ft.TextField(label="Nome da compra", hint_text="Ex: Mercado, Farmácia...",
                                  color=cores.texto_principal, data="f1_nome_compra",
                                  **estilo_campo_criacao(ft.Icons.DESCRIPTION_OUTLINED))
        campo_valor = ft.TextField(label="Valor da compra", hint_text="0,00", keyboard_type=ft.KeyboardType.NUMBER,
                                   color=cores.texto_principal, prefix=ft.Text("R$ ", size=15, color=cores.texto_secundario),
                                   data="f1_valor_compra", **estilo_campo_criacao(ft.Icons.PAYMENTS_OUTLINED))
        # Etapa 1C (Obs. 15.4); D3: na recorrência variável, R$ 0,00 informado é um valor (vazio não é).
        f1_campo_monetario(campo_valor, aceita_zero=lambda: tipo["tipo"] in ("mensal", "anual") and tipo["variavel"])

        def valor_digitado():
            """D3: valor do campo; na recorrência variável aceita R$ 0,00. Vazio é sempre None (obrigatório)."""
            variavel_agora = tipo["tipo"] in ("mensal", "anual") and tipo["variavel"]
            return (parse_valor_informado if variavel_agora else parse_valor)(campo_valor.value)
        campo_descricao = ft.TextField(label="Descrição (opcional)", hint_text=f"Até {limites.LIMITE_DESCRICAO} caracteres",
                                       multiline=True, min_lines=2, max_lines=8, color=cores.texto_principal,
                                       data="f1_descricao_compra", **estilo_campo_criacao(ft.Icons.NOTES))
        # Observação 03: contadores dentro dos campos (0/30 e 0/250), como na Nova conta.
        ligar_contador_interno(campo_nome, "nome_conta", limites.LIMITE_NOME_CONTA, "f1_contador_nome_compra")
        ligar_contador_interno(campo_descricao, "descricao", limites.LIMITE_DESCRICAO, "f1_contador_descricao_compra")
        # Sino 6.16: a data da compra, com o fechamento da superconta, sugere a fatura (sugestao_da_fatura).
        campo_data, data_compra = f1_campo_data_da_compra(None, lambda: aplicar_sugestao_da_fatura(), padrao_613=True)

        # Categoria: o seletor e o "+ Nova categoria" da Nova conta (Observação 02), com a nota da
        # herança da categoria da superconta numa linha própria (não desalinha a linha dos campos).
        campo_categoria = ft.Dropdown(
            label="Categoria", value="", options=montar_opcoes_categoria(), color=cores.texto_principal, expand=True,
            border_radius=RAIO_EDICAO, border_width=1, focused_border_width=2, text_size=15,
            leading_icon=ft.Icon(ft.Icons.SELL_OUTLINED, size=20, color=cores.texto_secundario),
            data="f1_categoria_compra", **estilo_lista())
        # Etapa 1B (Observação 08): a herança da categoria da superconta fica no "i" ao lado do seletor.
        categoria_com_info = f1_categoria_com_informacao(sc, campo_categoria)

        def atualizar_nota_categoria():
            pass  # o texto do "i" não depende da escolha (a herança só vale sem categoria própria)

        ultima_categoria = {"valor": ""}

        def ao_mudar_categoria(e):
            if campo_categoria.value != SENTINELA_NOVA_CATEGORIA:
                ultima_categoria["valor"] = campo_categoria.value
                atualizar_nota_categoria()
                page.update()
                return
            campo_categoria.value = ultima_categoria["valor"]
            page.update()

            def ao_criar(categoria_id):
                campo_categoria.options = montar_opcoes_categoria()
                campo_categoria.value = str(categoria_id)
                ultima_categoria["valor"] = campo_categoria.value
                atualizar_nota_categoria()
                page.update()
            abrir_criacao_categoria(ao_criar)

        campo_categoria.on_select = ao_mudar_categoria

        # ---- tipo da compra: os cartões da Nova conta
        cartoes_tipo = [ft.Button(col={"xs": 6, "md": 3}, data=f"f1_tipo_compra_{valor}",
                                  on_click=lambda e, v=valor: escolher_tipo(v)) for valor, _, _ in F1_TIPOS_COMPRA]
        bloco_tipos = ft.Column(spacing=8, data="f1_tipo_compra", controls=[
            texto_do_formulario("Tipo da compra", 17, True),
            ft.ResponsiveRow(spacing=10, run_spacing=10, controls=cartoes_tipo),
        ])
        faixa_tipo = ft.Container(data="f1_explicacao_tipo")

        def escolher_tipo(valor):
            tipo["tipo"] = valor
            erro.value = ""
            montar()
            page.update()

        # ---- fatura em que a compra entra (a data da compra é só informativa)
        botao_primeira = ft.IconButton(icon=icone_com_nome(ft.Icons.ARROW_DROP_DOWN, "Escolher a fatura",
                                                           cores.texto_secundario, 24),
                                       icon_color=cores.texto_secundario, data="f1_escolher_primeira_fatura")
        campo_primeira = ft.TextField(label="Primeira fatura", read_only=True, can_request_focus=False,
                                      color=cores.texto_principal, data="f1_primeira_fatura",
                                      # Etapa 1B: a regra fica no "i" (antes, texto de ajuda embaixo).
                                      suffix_icon=ft.Row(tight=True, spacing=0, controls=[
                                          botao_informacao(F1_INFO_FATURA, "Sobre a fatura da compra",
                                                           "f1_info_fatura", "f1_informacao_compra"),
                                          botao_primeira]),
                                      **estilo_campo_criacao(ft.Icons.CREDIT_CARD))

        async def focar_primeira():
            await focar_depois(botao_primeira)

        # ---- Sino 6.16: sugestão da fatura pela data da compra e pelo fechamento. Enquanto a pessoa não escolhe
        # a fatura, a sugerida é usada; depois de uma escolha manual, ela só aparece numa nota, com "Usar sugestão".
        sugestao = {"manual": False, "competencia": None, "fechamento": None}
        texto_sugestao = ft.Text("", size=12, color=cores.texto_secundario, expand=True, data="f1_texto_sugestao_fatura")
        botao_usar_sugestao = ft.TextButton(content="Usar sugestão", data="f1_usar_sugestao_fatura",
                                            style=ft.ButtonStyle(color=cores.acao_primaria),
                                            on_click=lambda e: usar_sugestao())
        nota_sugestao = ft.Row(spacing=4, visible=False, data="f1_sugestao_fatura",
                               vertical_alignment=ft.CrossAxisAlignment.CENTER,
                               controls=[ft.Icon(ft.Icons.EVENT_AVAILABLE_OUTLINED, size=16,
                                                 color=cores.texto_secundario), texto_sugestao, botao_usar_sugestao])

        def atualizar_nota_da_sugestao():
            s_comp = sugestao["competencia"]
            nota_sugestao.visible = s_comp is not None
            botao_usar_sugestao.visible = False
            if s_comp is None:
                return
            mes = f1_nome_competencia(s_comp).lower()
            fechamento = date.fromisoformat(sugestao["fechamento"]).strftime("%d/%m/%Y")
            if primeira["valor"] == s_comp:
                texto = f"Sugerida pela data da compra (a fatura de {mes} fecha em {fechamento})."
                if s_comp != competencia:  # AC05.3: a competência de onde a pessoa veio
                    texto += f" Competência consultada: {f1_nome_competencia(competencia).lower()}."
            else:
                texto = f"A data da compra sugere a fatura de {mes}."
                botao_usar_sugestao.visible = True
            texto_sugestao.value = texto

        def aplicar_sugestao_da_fatura():
            """A data da compra mudou: nova sugestão; a fatura acompanha só se não foi escolhida à mão."""
            data = data_compra["valor"].isoformat() if data_compra["valor"] else None
            resultado = supercontas.competencia_sugerida(superconta_id, data) if data else None
            anterior = sugestao["competencia"]
            sugestao["competencia"] = resultado["competencia"] if resultado else None
            sugestao["fechamento"] = resultado["fechamento"] if resultado else None
            # AC04 (11/12/2026): em Detalhar, a fatura consultada é mantida -- a sugestão só troca a fatura pelo
            # "Usar sugestão". Em Adicionar, como aprovado: acompanha a data enquanto não houver escolha manual.
            if not sugestao["manual"] and modo != "detalhar":
                if sugestao["competencia"] is not None:
                    primeira["valor"] = sugestao["competencia"]
                elif anterior is not None:  # a data saiu (ou não há sugestão): volta à fatura aberta
                    primeira["valor"] = competencia
            atualizar_nota_da_sugestao()
            recalcular()
            page.update()

        def usar_sugestao():
            if sugestao["competencia"] is None:
                return
            primeira["valor"] = sugestao["competencia"]
            sugestao["manual"] = False
            atualizar_nota_da_sugestao()
            recalcular()
            page.update()

        def primeira_escolhida_a_mao():
            sugestao["manual"] = True
            atualizar_nota_da_sugestao()
            recalcular()
            page.update()

        def abrir_primeira(e=None):
            f1_dialogo_primeira_fatura(primeira, primeira_escolhida_a_mao, focar_primeira,
                                       titulo=F1_ROTULO_PRIMEIRA.get(tipo["tipo"], "Primeira fatura"))

        campo_primeira.on_click = botao_primeira.on_click = abrir_primeira

        # ---- parcelada: quantidade (controle oficial) e valor por parcela estimado (peça da Nova conta)
        campo_parcelas = controle_quantidade_de_parcelas(
            tipo, "quantidade", lambda e: ao_digitar(e), "f1_numero_de_parcelas",
            **estilo_campo_criacao(ft.Icons.LAYERS_OUTLINED))
        campo_valor_parcela, frase_parcelas = campo_valor_estimado_das_parcelas(
            "f1_valor_por_parcela", "f1_info_parcelas", "f1_informacao_compra")

        # ---- recorrentes: Tipo de valor (Fixo | Variável) e término no diálogo da Nova conta
        def escolher_valor(valor):
            tipo["variavel"] = valor == "variavel"
            montar()
            page.update()

        botao_termino = ft.IconButton(
            icon=icone_com_nome(ft.Icons.ARROW_DROP_DOWN, "Escolher término da recorrência", cores.texto_secundario, 24),
            icon_color=cores.texto_secundario, data="f1_escolher_termino")
        campo_termino = ft.TextField(
            label="Término da recorrência", read_only=True, can_request_focus=False, multiline=True, min_lines=1,
            max_lines=3, error_max_lines=3, color=cores.texto_principal, data="f1_termino_compra", suffix_icon=botao_termino,
            **estilo_campo_criacao(ft.Icons.EVENT_REPEAT))

        def mostrar_dialogo_termino(e=None):
            mostrar_dialogo_termino_da_recorrencia(tipo, recalcular, focar_depois, botao_termino,
                                                   data="f1_dialogo_termino_compra", data_chave="f1_sem_termino_compra")

        campo_termino.on_click = botao_termino.on_click = mostrar_dialogo_termino

        # ---- contexto, efeito e prévia (só leitura)
        registros = {}  # controles criados mais adiante (o Salvar, que o término inválido desativa)
        contexto = ft.Container()
        efeito_texto = texto_do_formulario("", 13)
        efeito = ft.Container(col=12, data="f1_efeito_na_fatura", bgcolor=cores.grafico_total_fundo, border_radius=12,
                              padding=ft.Padding(16, 12, 16, 12), content=ft.Row(
            spacing=14, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                ft.Icon(ft.Icons.RECEIPT_LONG_OUTLINED, size=26, color=cores.grafico_total_icone),
                ft.Column(expand=True, spacing=2, controls=[
                    texto_do_formulario("Efeito na fatura", 15, True, cores.texto_sucesso), efeito_texto])]))
        previa = ft.Container(col=12, visible=False, data="f1_previa_parcelas")
        erro = ft.Text("", color=cores.texto_erro, size=12)
        grade = ft.ResponsiveRow(data="f1_grade_registrar_compra", spacing=12, run_spacing=12,
                                 vertical_alignment=ft.CrossAxisAlignment.START)

        def tipo_para_planejar():
            """O dicionário de tipo do protótipo (f1_previa_do_tipo, f1_termino_do_tipo) com a quantidade digitada."""
            quantidade = quantidade_de_parcelas(campo_parcelas.value)
            if quantidade is not None:
                tipo["parcelas"] = quantidade
            return tipo

        def plano_atual(valor):
            """Efeito da compra nas faturas (só leitura), ou None se ainda faltam dados."""
            if valor is None or tipo["tipo"] is None:
                return None
            if tipo["tipo"] == "parcelada" and quantidade_de_parcelas(campo_parcelas.value) is None:
                return None
            try:
                return supercontas.planejar_compra(
                    superconta_id, valor, tipo["tipo"], primeira["valor"],
                    parcelas=tipo_para_planejar()["parcelas"] if tipo["tipo"] == "parcelada" else None,
                    termino=f1_termino_do_tipo(tipo), modo=modo,
                    variavel=tipo["variavel"] if tipo["tipo"] in ("mensal", "anual") else False)
            except supercontas.SupercontaError:
                return None

        def recalcular():
            """Valores, rótulos, contexto, efeito e prévia. Não troca nenhum controle da grade (o campo em
            edição continua o mesmo, com o foco e o cursor onde estavam)."""
            t = tipo["tipo"]
            recorrente = t in ("mensal", "anual")
            campo_valor.label = (ROTULO_VALOR_RECORRENTE[t] if recorrente and tipo["variavel"] else F1_ROTULO_VALOR[t])
            campo_primeira.label = F1_ROTULO_PRIMEIRA.get(t, "Primeira fatura")
            campo_primeira.value = f1_nome_competencia(primeira["valor"])
            campo_termino.value = texto_do_termino_da_recorrencia(tipo)
            valor = valor_digitado()
            if t == "parcelada":
                quantidade = quantidade_de_parcelas(campo_parcelas.value)
                resumo = (resumo_estimado_das_parcelas(valor, quantidade) if quantidade is not None else
                          {"valor": None, "primeira": None, "frase": database.MENSAGEM_QUANTIDADE_DE_PARCELAS})
                campo_valor_parcela.value = valor_do_campo_estimado(resumo)
                frase_parcelas["valor"] = resumo["frase"]
            f = supercontas.obter_fatura(superconta_id, primeira["valor"])
            disponivel = (supercontas.disponivel_para_detalhar(superconta_id, primeira["valor"])
                          if modo == "detalhar" else None)  # AV02.1: a regra do próprio Detalhar
            painel = [f1_faixa_da_compra(sc, f, primeira["valor"], modo, disponivel, f1_colunas_do_painel(page.width))]
            if modo == "detalhar" and f["estimativa"]:  # AC04: estimada não tem compras não detalhadas a usar
                painel.append(ft.Text(
                    f"A fatura de {f1_nome_competencia(primeira['valor']).lower()} ainda não tem total informado: a "
                    "compra entra na previsão dela (soma das compras), sem usar compras não detalhadas.",
                    size=12, color=cores.texto_secundario, data="f1_nota_detalhar_estimada"))
            contexto.content = ft.Column(spacing=6, controls=painel)
            # AC05.4: término antes da primeira fatura -- aviso já no campo, sem prévia de 0 ocorrências e sem
            # Salvar até corrigir (o diálogo do término continua permitindo a correção).
            termino = f1_termino_do_tipo(tipo)
            termino_invalido = recorrente and termino is not None and termino < primeira["valor"]
            campo_termino.error = ("O término não pode ser anterior à primeira fatura "
                                   f"({f1_nome_competencia(primeira['valor']).lower()})." if termino_invalido else None)
            if "botao_salvar" in registros:  # botão do rodapé: a cor vem do estilo
                registros["botao_salvar"].disabled = termino_invalido
                registros["botao_salvar"].style = (
                    estilo_botao_rodape(cores.botao_desabilitado_fundo, cores.botao_desabilitado_texto)
                    if termino_invalido else estilo_botao_rodape(cores.acao_primaria, cores.texto_sobre_acao))
            efeito_texto.value = ("" if termino_invalido else
                                  f1_sem_quebrar_moeda(f1_efeito_do_plano(plano_atual(valor))))
            efeito.visible = bool(efeito_texto.value)
            previa.visible = t in ("parcelada", "mensal", "anual") and not termino_invalido
            if previa.visible:
                titulo, linhas = f1_previa_do_tipo(superconta_id, tipo_para_planejar(), primeira["valor"], valor)
                previa.content = ft.Container(
                    bgcolor=cores.fundo_card, border=ft.Border.all(1, cores.borda_suave), border_radius=12, padding=14,
                    content=ft.Column(spacing=8, controls=[
                        ft.Text(titulo, size=15, weight=ft.FontWeight.BOLD, color=cores.texto_principal), *linhas]))

        def ao_digitar(e=None):
            recalcular()
            if e is not None:
                page.update()

        def celula(controle, col=12):
            return ft.Container(col=col, content=controle)

        def montar():
            """Cartões, faixa do tipo e a grade do tipo escolhido (ordem da Nova conta da 6.13)."""
            t = tipo["tipo"]
            desenhar_cartoes_de_tipo(cartoes_tipo, F1_TIPOS_COMPRA, t, tipos_da_conta_empilhados(page.width))
            titulo, explicacao, exemplo = F1_EXPLICACAO_TIPO[t]
            icone_tipo = next(i for v, _, i in F1_TIPOS_COMPRA if v == t)
            faixa_tipo.content = faixa_do_formulario(icone_tipo, titulo, explicacao, exemplo=exemplo).content
            faixa_tipo.bgcolor, faixa_tipo.border_radius = cores.grafico_total_fundo, 12
            faixa_tipo.padding = ft.Padding(16, 12, 16, 12)
            controles = [celula(bloco_tipos), celula(faixa_tipo), celula(campo_nome, meia),
                         celula(categoria_com_info, meia)]
            if t == "unica":
                controles += [celula(campo_valor, meia), celula(campo_data, meia)]
            elif t == "parcelada":
                controles += [celula(campo_valor, meia), celula(campo_parcelas, meia),
                              celula(campo_data, meia), celula(campo_valor_parcela, meia)]
            else:
                linha_inteira, forma = disposicao_tipo_de_valor(page.width)
                tipo_de_valor = campo_tipo_de_valor(t, forma, tipo["variavel"], escolher_valor, prefixo="f1_",
                                                    data_informacao="f1_informacao_compra")
                if linha_inteira:
                    controles += [celula(tipo_de_valor), celula(campo_valor, meia), celula(campo_data, meia),
                                  celula(campo_termino)]
                else:
                    controles += [celula(tipo_de_valor, meia), celula(campo_valor, meia),
                                  celula(campo_data, meia), celula(campo_termino, meia)]
            controles += [celula(ft.Column(spacing=4, horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                                           controls=[campo_primeira, nota_sugestao])),
                          celula(campo_descricao), efeito, previa]
            grade.controls = controles
            recalcular()

        campo_valor.on_change = ao_digitar

        def salvar():
            nome = (campo_nome.value or "").strip()
            valor = valor_digitado()
            descricao = limites.normalizar_descricao(campo_descricao.value)
            parcelada = tipo["tipo"] == "parcelada"
            recorrente = tipo["tipo"] in ("mensal", "anual")
            quantidade = quantidade_de_parcelas(campo_parcelas.value) if parcelada else None
            termino = f1_termino_do_tipo(tipo)
            erro.value = (
                "Digite um nome para a compra." if not nome else
                erro_de_limite("nome_conta", nome, limites.LIMITE_NOME_CONTA)
                or erro_de_limite("descricao", descricao, limites.LIMITE_DESCRICAO)
                or ("Informe um valor válido." if valor is None else "")
                or f1_erro_da_data_da_compra(data_compra["valor"])
                or (database.MENSAGEM_QUANTIDADE_DE_PARCELAS if parcelada and quantidade is None else "")
                or ("O término não pode ser anterior à primeira fatura."
                    if termino is not None and termino < primeira["valor"] else "")
                or ("O valor total é pequeno demais para essa quantidade de parcelas."
                    if parcelada and database.centavos_de(valor) < quantidade else "")
            )
            if erro.value:
                page.update()
                return
            variavel = tipo["variavel"] if recorrente else False

            def gravar(modo_da_gravacao):
                # Os mesmos campos nos dois modos ("Adicionar como nova" só troca o modo).
                (supercontas.adicionar_compra if modo_da_gravacao == "adicionar" else supercontas.detalhar_compra)(
                    superconta_id, nome, valor, tipo["tipo"], primeira["valor"],
                    categoria_id=int(campo_categoria.value) if campo_categoria.value else None,
                    descricao=descricao,
                    data_compra=data_compra["valor"].isoformat() if data_compra["valor"] else None,
                    parcelas=quantidade, termino=termino, variavel=variavel)

            def recusar(recusa):
                erro.value = f1_mensagem_de_recusa(recusa)
                page.update()

            f1_salvar_compra_nova(
                superconta_id, modo, gravar,
                lambda modo_do_plano: supercontas.planejar_compra(
                    superconta_id, valor, tipo["tipo"], primeira["valor"], parcelas=quantidade, termino=termino,
                    modo=modo_do_plano, variavel=variavel),
                lambda: mostrar_detalhes_superconta(superconta_id, primeira["valor"], mes_inicio), recusar)

        # ---- rodapé e cabeçalho da Nova conta
        botao_cancelar = ft.Button(content="Cancelar", col={"xs": 5, "sm": 4, "md": 3}, height=44,
                                   on_click=lambda e: voltar(), data="f1_cancelar_compra",
                                   style=estilo_botao_rodape(cores.botao_secundario_fundo, cores.botao_secundario_texto,
                                                             ft.BorderSide(1, cores.borda_suave)))
        botao_salvar = ft.Button(content="Salvar compra", icon=ft.Icons.SAVE_OUTLINED, col={"xs": 7, "sm": 6, "md": 4},
                                 height=44, data="f1_salvar_compra", on_click=lambda e: salvar(),
                                 style=estilo_botao_rodape(cores.acao_primaria, cores.texto_sobre_acao))
        registros["botao_salvar"] = botao_salvar
        rodape = f1_rodape(erro, [botao_cancelar, botao_salvar], "f1_rodape_registrar_compra")
        if modo == "detalhar":
            orientacao = faixa_do_formulario(
                ft.Icons.PLAYLIST_ADD_CHECK, "Compra que já está no total",
                "Identifique uma compra que já faz parte do total da fatura. Ela usa as compras não detalhadas, "
                "e o total não muda.", data="f1_aviso_detalhar", aviso=True)
        else:
            orientacao = faixa_do_formulario(
                ft.Icons.ADD_CIRCLE_OUTLINE, "Compra nova",
                "Registre uma compra nova. O valor dela é somado ao total da fatura.", data="f1_aviso_adicionar",
                aviso=True)
        titulo = "Detalhar compra" if modo == "detalhar" else "Adicionar compra"
        cabecalho = f1_cabecalho_613(titulo, voltar, "f1_cabecalho_registrar_compra")
        montar()
        area = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, controls=[
            ft.Container(padding=ft.Padding(20, 16, 20, 20), content=ft.Column(
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH, spacing=14,
                controls=[cabecalho, orientacao, contexto, grade])),
        ])

        def forma_da_tela():
            return (tipos_da_conta_empilhados(page.width), disposicao_tipo_de_valor(page.width),
                    f1_colunas_do_painel(page.width))

        forma = {"valor": forma_da_tela()}

        def ao_redimensionar(e):
            # Como na Nova conta: só remonta se os cartões ou o Tipo de valor mudarem de forma. AV01.1: se só o
            # painel mudar de colunas, só ele é refeito (a grade e o campo em edição continuam os mesmos).
            if not tela_aberta():
                return
            nova = forma_da_tela()
            if nova != forma["valor"]:
                so_o_painel = nova[:2] == forma["valor"][:2]
                forma["valor"] = nova
                if so_o_painel:
                    recalcular()
                else:
                    montar()
                page.update()

        page.on_resize = ao_redimensionar
        page.add(ft.Column(data="f1_registrar_compra", expand=True, spacing=0,
                           horizontal_alignment=ft.CrossAxisAlignment.STRETCH, controls=[area, rodape]))

    def mostrar_editar_compra(conta_id, mes_inicio=None, rascunho=None):
        """Editar compra: padrão de Editar conta 6.11, com as regras da compra
        (sem vencimento próprio, tipo fixo, novo total da parcelada pela D6: todas
        as parcelas livres). P02: na parcelada, o lápis da primeira fatura abre
        "Alterar primeira fatura" (ação própria, gravada no diálogo); depois dela a
        tela é remontada com `rascunho` -- os valores ainda não salvos dos campos."""
        page.overlay.clear()
        page.padding = 0
        try:
            l = supercontas.obter_lancamento(conta_id)
        except supercontas.LancamentoNaoEncontradoError:
            mostrar_tela_principal(mes_inicio)
            return
        superconta_id, competencia = l["superconta_id"], l["competencia"]
        mes_inicio = mes_inicio or tuple(map(int, competencia.split("-")))
        if supercontas.obter_superconta(superconta_id)["modalidade"] == "avista":  # E5
            f1_formulario_compra_avista(superconta_id, competencia, mes_inicio, conta_id=conta_id)
            return
        sc = supercontas.obter_superconta(superconta_id)
        f = supercontas.obter_fatura(superconta_id, competencia)
        parcelada = l["tipo"] == "parcelada"
        # Etapa 1C (Obs. 15): ocorrência de valor variável ainda sem valor -- campo vazio com "Valor
        # pendente" (padrão da edição oficial, V8 da 6.12); digitar um valor, inclusive 0,00, é informá-lo.
        pendente = l["valor_pendente"]
        # Série variável: alterar SÓ o valor vale só para esta fatura, sem o diálogo de escopo (ajuste C /
        # D2 da 6.12: "Alterar só o valor numa série variável grava só aquela ocorrência").
        variavel = l["variavel"]
        valor_original = None if pendente else (l["valor_total"] if parcelada else l["valor"])
        meia = {"xs": 12, "sm": 6}

        def voltar():
            mostrar_detalhes_superconta(superconta_id, competencia, mes_inicio)

        def botao_lapis(nome, ao_clicar):
            return ft.IconButton(icon=icone_com_nome(ft.Icons.EDIT_OUTLINED, nome, cores.texto_secundario, 20),
                                 icon_size=20, icon_color=cores.texto_secundario, tooltip=nome, on_click=ao_clicar)

        def focar(campo):
            async def ao_clicar(e):
                await campo.focus()
            return ao_clicar

        campo_nome = ft.TextField(label="Nome da compra", value=rascunho["nome"] if rascunho else l["nome"],
                                  color=cores.texto_principal,
                                  data="f1_nome_edicao_compra", **f1_estilo(ft.Icons.DESCRIPTION_OUTLINED))
        ajuda_valor = None
        if parcelada:
            ajuda_valor = (f"{texto_parcela(l['parcela'])} nesta fatura: {formatar_moeda(l['valor'])}. Ao mudar o "
                           "total, o Resumo mostra como fica cada parcela.")
        elif variavel:
            ajuda_valor = ("Valor desta fatura. Informar ou mudar só o valor vale só para esta fatura; as outras "
                           "mantêm o próprio valor ou continuam com “Valor pendente”. R$ 0,00 também é um valor.")
        elif l["tipo"] in ("mensal", "anual"):
            ajuda_valor = "Valor nesta fatura. Ao salvar, você escolhe se vale também para as próximas."
        campo_valor = ft.TextField(label=F1_ROTULO_VALOR[l["tipo"]],
                                   value=(rascunho["valor"] if rascunho else
                                          "" if pendente else f"{valor_original:.2f}".replace(".", ",")),
                                   hint_text=TEXTO_VALOR_PENDENTE if pendente else None,
                                   keyboard_type=ft.KeyboardType.NUMBER,
                                   color=cores.texto_principal, data="f1_valor_edicao_compra",
                                   prefix=ft.Text("R$ ", size=15, color=cores.texto_secundario),
                                   **f1_estilo(ft.Icons.PAYMENTS_OUTLINED))
        categoria_original = l["categoria_id"]

        def seta_e_lapis(seta):
            return ft.Row(tight=True, spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                ft.Icon(seta, size=24, color=cores.texto_secundario),
                ft.Container(width=1, height=24, bgcolor=cores.divisor),
                icone_com_nome(ft.Icons.EDIT_OUTLINED, "Editar categoria", cores.texto_secundario, 20)])

        campo_categoria = ft.Dropdown(
            label="Categoria", value=(rascunho["categoria"] if rascunho else
                                      str(categoria_original) if categoria_original is not None else ""),
            options=montar_opcoes_categoria(categoria_original), color=cores.texto_principal, expand=True, border_radius=RAIO_EDICAO,
            border_width=1, focused_border_width=2, text_size=15, disabled=l["nao_detalhado"],
            leading_icon=ft.Icon(ft.Icons.SELL_OUTLINED, size=20, color=cores.texto_secundario),
            trailing_icon=seta_e_lapis(ft.Icons.ARROW_DROP_DOWN), selected_trailing_icon=seta_e_lapis(ft.Icons.ARROW_DROP_UP),
            **estilo_lista())
        ultima_categoria = {"valor": campo_categoria.value}
        # Etapa 1B (Observação 08): a herança da categoria fica no "i" ao lado do seletor (nas compras não
        # detalhadas, sem categoria editável, não há o "i").
        categoria_com_info = (ft.Row(controls=[campo_categoria]) if l["nao_detalhado"]
                              else f1_categoria_com_informacao(sc, campo_categoria, F1_RECUO_INFO_SETA_E_LAPIS))

        def atualizar_nota_categoria():
            pass
        campo_descricao = ft.TextField(label="Descrição (opcional)",
                                       value=rascunho["descricao"] if rascunho else (l["descricao"] or ""),
                                       hint_text=f"Até {limites.LIMITE_DESCRICAO} caracteres", multiline=True,
                                       min_lines=2, max_lines=8, color=cores.texto_principal,
                                       data="f1_descricao_edicao_compra", **f1_estilo(ft.Icons.NOTES))
        info_tipo = {"unica": "Única", "parcelada": f"Parcelada · {texto_parcela(l['parcela'])}" if l.get("parcela") else "Parcelada",
                     "mensal": "Recorrência mensal", "anual": "Recorrência anual"}[l["tipo"]]
        if l["tipo"] in ("mensal", "anual"):
            info_tipo += (f" até {f1_nome_competencia(l['data_termino']).lower()}" if l["data_termino"]
                          else ", sem término")
        campo_tipo = ft.TextField(label="Tipo da compra", value=info_tipo, read_only=True, can_request_focus=False,
                                  multiline=True, min_lines=1, max_lines=3, color=cores.texto_principal,
                                  data="f1_tipo_compra_edicao", suffix_icon=botao_informacao(
                                      "O tipo não muda depois de registrada.", "Sobre o tipo da compra",
                                      "f1_info_tipo_edicao", "f1_informacao_compra"),
                                  **f1_estilo(ft.Icons.REPEAT))
        if parcelada:
            # P02: o lápis abre "Alterar primeira fatura" (gravada no próprio diálogo). Depois, a tela é
            # remontada com o que já foi digitado nos outros campos e ainda não foi salvo.
            def primeira_fatura_alterada(nova):
                rascunho_atual = {"nome": campo_nome.value, "valor": campo_valor.value,
                                  "categoria": campo_categoria.value, "descricao": campo_descricao.value,
                                  "data_compra": data_compra["valor"].isoformat() if data_compra["valor"] else None}
                mostrar_editar_compra(conta_id, mes_inicio, rascunho=rascunho_atual)
                f1_dialogo_alteracao_salva(
                    [f"A primeira fatura passou a ser {f1_nome_competencia(nova).lower()}.",
                     "Todas as parcelas foram redistribuídas. A data da compra e os demais dados não mudaram."],
                    lambda: None)

            lapis_primeira = botao_lapis("Alterar primeira fatura",
                                         lambda e: f1_alterar_primeira_fatura(conta_id, primeira_fatura_alterada))
            lapis_primeira.data = "f1_alterar_primeira_fatura"
            sufixo_primeira = ft.Row(tight=True, spacing=0, controls=[
                botao_informacao(F1_INFO_PRIMEIRA_FATURA_PARCELADA, "Sobre a primeira fatura",
                                 "f1_info_fatura_edicao", "f1_informacao_compra"),
                lapis_primeira])
        else:
            sufixo_primeira = botao_informacao(F1_INFO_FATURA + " A fatura não muda depois de registrada.",
                                               "Sobre a fatura da compra", "f1_info_fatura_edicao",
                                               "f1_informacao_compra")
        campo_primeira = ft.TextField(label=F1_ROTULO_PRIMEIRA[l["tipo"]], value=f1_nome_competencia(l["primeira_competencia"]),
                                      read_only=True, can_request_focus=False, color=cores.texto_principal,
                                      data="f1_primeira_fatura_edicao", suffix_icon=sufixo_primeira,
                                      **f1_estilo(ft.Icons.CREDIT_CARD))
        erro = ft.Text("", color=cores.texto_erro, size=12)
        # Etapa 1B: a explicação do valor (parcelada/recorrente) fica no "i" do campo, antes do lápis.
        f1_campo_monetario(campo_valor, aceita_zero=variavel)

        def valor_do_campo():
            """Valor digitado; numa pendente com o campo vazio, None (continua pendente). Série variável
            aceita R$ 0,00 (valor conhecido)."""
            if pendente and not (campo_valor.value or "").strip():
                return None
            return (parse_valor_informado if variavel else parse_valor)(campo_valor.value)

        campo_valor.suffix_icon = (ft.Row(tight=True, spacing=0, controls=[
            botao_informacao(ajuda_valor, "Sobre o valor da compra", "f1_info_valor_edicao", "f1_informacao_compra"),
            botao_lapis("Editar valor", focar(campo_valor))]) if ajuda_valor
            else botao_lapis("Editar valor", focar(campo_valor)))

        def atualizar(e=None):
            atualizar_previa()
            f1_habilitar(botao_salvar, ha_alteracao())
            page.update()

        previa = ft.Column(spacing=4, visible=False, data="f1_previa_edicao_compra")

        def linha_previa(texto, data=None, cor=None, negrito=False):
            return ft.Text(f1_sem_quebrar_moeda(texto), size=13, data=data, color=cor or cores.texto_principal,
                           weight=ft.FontWeight.BOLD if negrito else None)

        def atualizar_previa():
            """Prévia do novo valor (padrão do Resumo de Editar conta): o que muda
            nesta fatura e, na parcelada, em cada parcela. Nada é gravado."""
            novo = valor_do_campo()
            if novo is None or (valor_original is not None
                                and database.centavos_de(novo) == database.centavos_de(valor_original)):
                previa.visible = False
                return
            previa.visible = True
            linhas = [ft.Divider(height=1, color=cores.grafico_total_borda),
                      linha_previa("Com o novo valor", negrito=True)]
            if parcelada:
                try:
                    parcelas = supercontas.previa_das_parcelas(conta_id, novo)
                except supercontas.SupercontaError as recusa:
                    linhas.append(linha_previa(f"Não é possível salvar. {f1_mensagem_de_recusa(recusa)}",
                                               data="f1_previa_recusa", cor=cores.texto_erro))
                    parcelas = []
                # D6: todas as parcelas livres são recalculadas (inclusive as anteriores à aberta, já vencidas
                # sem pagamento); só as em faturas com pagamentos (ativos ou estornados) não mudam.
                motivos = {"com_pagamentos": "fatura com pagamentos, não muda"}
                for p in parcelas:
                    rotulo = (f"Parcela {p['posicao']} de {p['parcelas']} · "
                              f"{f1_nome_competencia(p['competencia']).lower()}: ")
                    if p["situacao"] in motivos:
                        texto = f"{rotulo}{formatar_moeda(p['antes'])} ({motivos[p['situacao']]})"
                    elif database.centavos_de(p["antes"]) != database.centavos_de(p["depois"]):
                        texto = f"{rotulo}{formatar_moeda(p['antes'])} → {formatar_moeda(p['depois'])}"
                    else:
                        texto = f"{rotulo}{formatar_moeda(p['antes'])} (não muda)"
                    linhas.append(linha_previa(texto, data=f"f1_previa_parcela_{p['posicao']}",
                                               cor=cores.texto_principal if p["situacao"] == "recalculada"
                                               else cores.texto_secundario))
            else:
                delta = database.centavos_de(novo) - database.centavos_de(l["valor"])
                linhas.append(linha_previa(f"Nesta fatura: {TEXTO_VALOR_PENDENTE if pendente else formatar_moeda(l['valor'])}"
                                           f" → {formatar_moeda(novo)}", data="f1_previa_valor"))
                if f["estimativa"]:
                    efeito = (f"Total previsto da fatura: {formatar_moeda(f['total'])} → "
                              f"{formatar_moeda(f['total'] + delta / 100)}")
                else:
                    livre = database.centavos_de(f["nao_detalhado"]) - delta
                    efeito = (f"O total da fatura continua {formatar_moeda(f['total'])}; o valor não detalhado passa "
                              f"de {formatar_moeda(f['nao_detalhado'])} para {formatar_moeda(livre / 100)}."
                              if livre >= 0 else
                              f"As compras passariam do total da fatura em {formatar_moeda(-livre / 100)}: não é "
                              "possível salvar assim. Se o total da fatura mudou, revise-o em Editar superconta.")
                linhas.append(linha_previa(efeito, data="f1_previa_fatura"))
                if variavel:
                    linhas.append(linha_previa("Vale só para esta fatura; as outras não mudam.",
                                               cor=cores.texto_secundario, data="f1_previa_so_esta_fatura"))
                elif l["serie_id"] is not None:
                    linhas.append(linha_previa("Ao salvar, você escolhe se vale só para este mês ou também para os "
                                               "próximos.", cor=cores.texto_secundario))
            linhas.append(linha_previa("Prévia. Nenhuma alteração foi salva.", cor=cores.texto_secundario))
            previa.controls = linhas

        aviso_sugestao, atualizar_aviso_sugestao = f1_aviso_da_sugestao(superconta_id, l)

        def ao_mudar_data_da_compra():
            atualizar_aviso_sugestao(data_compra["valor"].isoformat() if data_compra["valor"] else None)
            atualizar()

        campo_data, data_compra = f1_campo_data_da_compra(rascunho["data_compra"] if rascunho else l["data_compra"],
                                                          ao_mudar_data_da_compra, lapis=True)
        atualizar_aviso_sugestao(data_compra["valor"].isoformat() if data_compra["valor"] else None)

        def ao_mudar_categoria(e):
            if campo_categoria.value != SENTINELA_NOVA_CATEGORIA:
                ultima_categoria["valor"] = campo_categoria.value
                atualizar_nota_categoria()
                atualizar()
                return
            campo_categoria.value = ultima_categoria["valor"]
            page.update()

            def ao_criar(categoria_id):
                campo_categoria.options = montar_opcoes_categoria(categoria_original)
                campo_categoria.value = str(categoria_id)
                ultima_categoria["valor"] = campo_categoria.value
                atualizar()
            abrir_criacao_categoria(ao_criar)

        campo_categoria.on_select = ao_mudar_categoria

        def alteracoes():
            valor = valor_do_campo()
            if pendente:  # pendente: qualquer valor digitado é uma alteração; vazio continua pendente
                mudou_valor = valor is not None or bool((campo_valor.value or "").strip())
            else:
                mudou_valor = valor is None or database.centavos_de(valor) != database.centavos_de(valor_original)
            return {
                "nome": (campo_nome.value or "").strip() != l["nome"],
                "valor": mudou_valor,
                "categoria": (int(campo_categoria.value) if campo_categoria.value else None) != categoria_original,
                "descricao": limites.normalizar_descricao(campo_descricao.value)
                != limites.normalizar_descricao(l["descricao"]),
                "data": (data_compra["valor"].isoformat() if data_compra["valor"] else None) != l["data_compra"],
            }

        def ha_alteracao():
            return any(alteracoes().values())

        def salvar():
            nome = (campo_nome.value or "").strip()
            valor = valor_do_campo()
            descricao = limites.normalizar_descricao(campo_descricao.value)
            valor_vazio_pendente = pendente and not (campo_valor.value or "").strip()
            erro.value = (
                "Digite um nome para a compra." if not nome else
                erro_de_limite("nome_conta", nome, limites.LIMITE_NOME_CONTA)
                or erro_de_limite("descricao", descricao, limites.LIMITE_DESCRICAO)
                or ("Informe um valor válido." if valor is None and not valor_vazio_pendente else "")
                # Etapa 1B (Observação 10): só a data nova é conferida; uma data antiga fica como está.
                or (f1_erro_da_data_da_compra(data_compra["valor"]) if alteracoes()["data"] else "")
            )
            if erro.value:
                page.update()
                return
            mudou = alteracoes()
            extras = {}
            if mudou["data"]:
                extras["data_compra"] = data_compra["valor"].isoformat() if data_compra["valor"] else None
            categoria_id = int(campo_categoria.value) if campo_categoria.value else None

            def gravar(escopo):
                def operacao(**opcoes):
                    return supercontas.editar_lancamento(conta_id, escopo, nome, valor, categoria_id, descricao,
                                                         **extras, **opcoes)

                def recusar(recusa):
                    erro.value = f1_mensagem_de_recusa(recusa)
                    page.update()

                def salvo(efeitos):
                    antes = {"nome": l["nome"], "valor": valor_original, "categoria_id": categoria_original,
                             "descricao": l["descricao"], "data_compra": l["data_compra"]}
                    depois = {"nome": nome, "valor": valor if mudou["valor"] and valor is not None else valor_original,
                              "categoria_id": categoria_id, "descricao": descricao,
                              "data_compra": extras.get("data_compra", l["data_compra"])}
                    f1_dialogo_alteracao_salva(f1_mensagem_da_edicao(
                        antes, depois, "o valor total" if parcelada else "o valor",
                        escopo if pede_escopo or (variavel and mudou["valor"]) else None, competencia, efeitos),
                        voltar)

                f1_salvar_com_excedente(superconta_id, operacao, salvo, recusar)

            # Escopo: só para o que segue a série (nome, categoria, descrição e,
            # fora da parcelada, o valor). Novo total da parcelada e data da
            # compra valem para a compra inteira.
            # Etapa 1C (Obs. 15.5; ajuste C da 6.12): numa série VARIÁVEL, informar ou mudar só o valor vale
            # só para esta fatura -- sem o diálogo; com outro campo junto, o diálogo de sempre.
            pede_escopo = l["serie_id"] is not None and (
                mudou["nome"] or mudou["categoria"] or mudou["descricao"]
                or (mudou["valor"] and not parcelada and not variavel))
            if not pede_escopo:
                gravar("em_diante" if parcelada else "somente")
                return

            def escolher(escopo):
                page.pop_dialog()
                gravar(escopo)

            # Cada opção é simulada (nada é gravado). D5 (13/11/2026): a que alcançaria uma fatura com
            # pagamentos registrados aparece com o motivo e sem botão; com valor, mostra também o efeito.
            avisos, recusadas = [], set()
            for escopo, rotulo in (("somente", "Somente este mês"), ("em_diante", "Este mês em diante")):
                try:
                    efeitos = supercontas.simular(superconta_id, lambda esc=escopo: supercontas.editar_lancamento(
                        conta_id, esc, nome, valor, categoria_id, descricao, **extras))
                    if not (mudou["valor"] and not parcelada):
                        continue
                    frases = f1_frases_de_efeito(efeitos, maximo=2) or ["Nenhum total muda."]
                except (supercontas.SupercontaError, database.ValorMenorQuePagoError,
                        limites.LimiteDeCaracteresError) as recusa:
                    recusadas.add(escopo)
                    frases = [f"Não é possível: {f1_motivo_da_recusa(recusa)}"]
                avisos.append(ft.Column(spacing=2, data=f"f1_efeito_escopo_{escopo}", controls=[
                    ft.Text(rotulo, size=14, weight=ft.FontWeight.BOLD, color=cores.texto_principal),
                    *[ft.Text(f1_sem_quebrar_moeda(frase), size=13, color=cores.texto_secundario)
                      for frase in frases]]))
            if parcelada and mudou["valor"]:
                avisos.append(f1_aviso("O novo valor total recalcula todas as parcelas livres da compra (parcelas em "
                                       "faturas com pagamentos mantêm o valor), qualquer que seja a escolha abaixo.",
                                       data="f1_aviso_total_parcelada"))
            page.show_dialog(ft.AlertDialog(
                modal=True, bgcolor=cores.fundo_dialogo, data="f1_dialogo_escopo_compra",
                title=ft.Text("Como deseja aplicar esta alteração?", color=cores.texto_principal),
                content=ft.Column(tight=True, spacing=12, width=460, controls=[
                    ft.Text("Esta compra entra em mais de uma fatura. Você pode alterar apenas esta ou também as "
                            "próximas.", color=cores.texto_principal), *avisos]), scrollable=True,
                actions=[a for a in (
                    ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog(),
                                  style=ft.ButtonStyle(color=cores.acao_primaria)),
                    None if "somente" in recusadas else ft.Button(
                        content="Somente este mês", bgcolor=cores.acao_primaria, color=cores.texto_sobre_acao,
                        data="f1_escopo_somente", on_click=lambda e: escolher("somente")),
                    None if "em_diante" in recusadas else ft.TextButton(
                        content="Este mês em diante", data="f1_escopo_em_diante", on_click=lambda e: escolher("em_diante"),
                        style=ft.ButtonStyle(color=cores.acao_primaria)),
                ) if a is not None]))

        # Etapa 1B (Observação 08): contadores dentro dos campos, ao lado do lápis.
        ligar_contador_interno(campo_nome, "nome_conta", limites.LIMITE_NOME_CONTA, "f1_contador_nome_edicao",
                               ao_mudar=atualizar, extras=[botao_lapis("Editar nome da compra", focar(campo_nome))])
        ligar_contador_interno(campo_descricao, "descricao", limites.LIMITE_DESCRICAO, "f1_contador_descricao_edicao",
                               ao_mudar=atualizar,
                               extras=[botao_lapis("Editar descrição", focar(campo_descricao))])
        campo_valor.on_change = atualizar
        botao_salvar = f1_botao_principal("Salvar alterações", ft.Icons.SAVE_OUTLINED, salvar,
                                          {"xs": 8, "sm": 5, "md": 3}, data="f1_salvar_edicao_compra")
        resumo_itens = [(ft.Icons.PAYMENTS_OUTLINED, "Nesta fatura",
                         TEXTO_VALOR_PENDENTE if pendente else formatar_moeda(l["valor"]))]
        if parcelada:
            resumo_itens.append((ft.Icons.LAYERS_OUTLINED, "Total da compra", formatar_moeda(l["valor_total"])))
        resumo_itens.append((ft.Icons.CREDIT_CARD, "Total da fatura", formatar_moeda(f["total"])))
        resumo = f1_faixa_de_valores(resumo_itens, data="f1_resumo_edicao_compra",
                                     titulo=f1_titulo_com_mes("Resumo da compra", competencia,
                                                              "f1_titulo_resumo_compra"))
        resumo.content.controls.append(previa)
        rodape = f1_rodape(erro, [f1_botao_cancelar(voltar, {"xs": 4, "sm": 3, "md": 2}), botao_salvar],
                           "f1_rodape_editar_compra")
        f1_mostrar_formulario(f1_cabecalho("Editar compra", voltar), [
            f1_faixa_da_compra(sc, f, competencia, colunas=f1_colunas_do_painel(page.width)),
            # Etapa 1B (Observação 11): Nome | Categoria, Valor | Tipo, Data | Fatura e Descrição na linha
            # toda; em janela estreita (abaixo de 576 px), um campo por linha, na mesma ordem.
            ft.ResponsiveRow(data="f1_grade_editar_compra", spacing=12, run_spacing=12,
                             vertical_alignment=ft.CrossAxisAlignment.START, controls=[
                ft.Container(col=meia, content=campo_nome),
                ft.Container(col=meia, content=categoria_com_info),
                ft.Container(col=meia, content=campo_valor),
                ft.Container(col=meia, content=campo_tipo),
                ft.Container(col=meia, content=campo_data),
                ft.Container(col=meia, content=ft.Column(spacing=4, horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                                                         controls=[campo_primeira, aviso_sugestao])),
                ft.Container(col=12, content=campo_descricao),
                ft.Container(col=12, content=resumo),
            ]),
        ], rodape, "f1_editar_compra")
        atualizar()

    def mostrar_tela_nova_conta(categoria_pre_selecionada=None, competencia=None):
        # M01 (25/11/2026): `competencia` = (ano, mês) exibido em Início, onde o calendário de
        # vencimento abre (Conta comum e Superconta) enquanto o campo está vazio; None = hoje.
        # PROTÓTIPO 6.13 (10/11/2026): Nova conta com os cartões Conta comum | Superconta, os quatro
        # tipos visíveis no formulário (R11), a faixa de cada modalidade, Valor fixo | Valor variável
        # no próprio formulário e o resumo estimado das parcelas. A lógica de salvar (validações,
        # mensagens, ordem, prévia "Confirmar parcelamento" e chamadas ao banco) é a mesma da 6.12.
        # A Superconta é só visual: nenhum botão dela grava, e nada da F1 é chamado.
        page.controls.clear()
        page.overlay.clear()
        page.padding = 0

        tela = {"ativa": True}  # P1: o foco só volta a um controle se esta tela ainda estiver aberta
        modo = {"valor": "comum"}
        data_selecionada = {"valor": None}
        hoje = date.today()
        # Valores iniciais: Única; Fixo; 2 parcelas. Decisão da 6.13: nova recorrência começa
        # "Sem data de término" (antes, término no mês e ano atuais). Mês/Ano continuam guardados
        # com o mês e ano atuais, como ponto de partida se a pessoa ativar um término no diálogo.
        recorrencia = {"tipo": "unica", "sem_termino": True, "mes": str(hoje.month), "ano": str(hoje.year),
                       "parcelas": OPCOES_DE_PARCELAS[0], "variavel": False}

        def sair():
            tela["ativa"] = False
            mostrar_tela_principal()

        # F1, Etapa 1A: as peças do formulário são as compartilhadas com Adicionar/Detalhar compra.
        estilo_criacao = estilo_campo_criacao
        texto = texto_do_formulario

        async def focar_depois(controle):
            await asyncio.sleep(0.05)
            if not tela["ativa"]:
                return
            try:
                await controle.focus()
            except Exception:  # noqa: BLE001 -- foco é só conveniência do teclado
                pass

        faixa = faixa_do_formulario

        # ------------------------------------------------------------------ conta comum
        def mostrar_informacao(mensagem):
            # Toque no "i" mostra o texto num aviso curto (mostrar_informacao_curta).
            mostrar_informacao_curta(mensagem, "informacao_nova_conta")

        def ligar_contador_interno_nova_conta(campo, chave, limite):
            return ligar_contador_interno(campo, chave, limite, f"contador_{chave}_nova_conta")

        campo_nome = ft.TextField(
            label="Nome da conta", hint_text="Ex: Aluguel, Internet...", color=cores.texto_principal,
            **estilo_criacao(ft.Icons.DESCRIPTION_OUTLINED),
        )
        campo_valor = ft.TextField(
            label="Valor da conta", hint_text="0,00", keyboard_type=ft.KeyboardType.NUMBER,
            color=cores.texto_principal, prefix=ft.Text("R$ ", size=15, color=cores.texto_secundario),
            data="valor_nova_conta", **estilo_criacao(ft.Icons.PAYMENTS_OUTLINED),
        )
        campo_descricao = ft.TextField(
            label="Descrição (opcional)", hint_text=f"Até {limites.LIMITE_DESCRICAO} caracteres",
            multiline=True, min_lines=2, max_lines=8, color=cores.texto_principal,
            **estilo_criacao(ft.Icons.NOTES),
        )
        ligar_contador_interno_nova_conta(campo_nome, "nome_conta", limites.LIMITE_NOME_CONTA)
        ligar_contador_interno_nova_conta(campo_descricao, "descricao", limites.LIMITE_DESCRICAO)

        def ao_escolher_data(e):
            if e.control.value:
                data_selecionada["valor"] = e.control.value.date()
                campo_data.value = data_selecionada["valor"].strftime("%d/%m/%Y")
                page.update()

        seletor_data = criar_seletor_data(first_date=date(2000, 1, 1), last_date=date(2100, 12, 31),
                                          on_change=ao_escolher_data)
        page.overlay.append(seletor_data)

        def abrir_seletor_data(e):
            # M01: a data já escolhida, se houver; senão, a da competência de Início.
            seletor_data.value = data_selecionada["valor"] or data_inicial_do_calendario(competencia, date.today())
            page.show_dialog(seletor_data)

        campo_data = ft.TextField(
            label="Data de vencimento", hint_text="dd/mm/aaaa", read_only=True, can_request_focus=False,
            color=cores.texto_principal, on_click=abrir_seletor_data, data="data_nova_conta",
            suffix_icon=ft.IconButton(
                icon=icone_com_nome(ft.Icons.CALENDAR_MONTH, "Escolher data", cores.acao_primaria),
                icon_color=cores.acao_primaria, data="escolher_data_nova_conta", on_click=abrir_seletor_data,
            ),
            **estilo_criacao(ft.Icons.EVENT_OUTLINED),
        )

        campo_categoria = ft.Dropdown(
            label="Categoria", value=str(categoria_pre_selecionada) if categoria_pre_selecionada else "",
            options=montar_opcoes_categoria(), color=cores.texto_principal, expand=True,
            border_radius=RAIO_EDICAO, border_width=1, focused_border_width=2, text_size=15,
            leading_icon=ft.Icon(ft.Icons.SELL_OUTLINED, size=20, color=cores.texto_secundario),
            **estilo_lista(),
        )
        ultima_categoria_valida = {"valor": campo_categoria.value}

        def ao_mudar_categoria(e):
            if campo_categoria.value != SENTINELA_NOVA_CATEGORIA:
                ultima_categoria_valida["valor"] = campo_categoria.value
                return
            campo_categoria.value = ultima_categoria_valida["valor"]
            page.update()

            def ao_criar_categoria(categoria_id):
                campo_categoria.options = montar_opcoes_categoria()
                campo_categoria.value = str(categoria_id)
                ultima_categoria_valida["valor"] = campo_categoria.value
                page.update()

            abrir_criacao_categoria(ao_criar_categoria)

        campo_categoria.on_select = ao_mudar_categoria

        # Parcelada: quantidade de 2 a 36 (D4), digitada ou pelas setas (referência novaconta_parcela.png).
        # `recorrencia["parcelas"]` guarda o último número válido; Salvar confere o que está digitado.
        # 6.13 (melhoria A): o controle é o mesmo de Parcelar esta conta e Alterar parcelamento.
        campo_parcelas = controle_quantidade_de_parcelas(
            recorrencia, "parcelas", lambda e: atualizar_resumo_parcelas(e), "quantidade_parcelas_nova_conta",
            **estilo_criacao(ft.Icons.LAYERS_OUTLINED))

        # Valor por parcela (estimado): campo informativo, do tamanho dos outros, com o mesmo cálculo
        # do banco (D3: a diferença de centavos fica na 1ª parcela). O "i" mostra a distribuição.
        campo_valor_parcela, frase_parcelas = campo_valor_estimado_das_parcelas(
            "valor_por_parcela_estimado", "info_parcelas_nova_conta")

        def atualizar_resumo_parcelas(e=None):
            quantidade = quantidade_de_parcelas(campo_parcelas.value)
            if quantidade is None:
                resumo = {"valor": None, "primeira": None, "frase": database.MENSAGEM_QUANTIDADE_DE_PARCELAS}
            else:
                resumo = resumo_estimado_das_parcelas(parse_valor(campo_valor.value), quantidade)
            campo_valor_parcela.value = valor_do_campo_estimado(resumo)
            frase_parcelas["valor"] = resumo["frase"]
            if e is not None:
                page.update()

        campo_valor.on_change = atualizar_resumo_parcelas

        # Recorrências: término num campo do formulário; Mês e Ano no diálogo central (padrão de
        # "Configurar recorrência" da 6.12), que só leva o rascunho para `recorrencia` no Confirmar.
        botao_termino = ft.IconButton(
            icon=icone_com_nome(ft.Icons.ARROW_DROP_DOWN, "Escolher término da recorrência", cores.texto_secundario, 24),
            icon_color=cores.texto_secundario, data="escolher_termino",
        )
        campo_termino = ft.TextField(
            label="Término da recorrência", read_only=True, can_request_focus=False, multiline=True,
            min_lines=1, max_lines=3, color=cores.texto_principal, data="termino_nova_conta",
            suffix_icon=botao_termino, **estilo_criacao(ft.Icons.EVENT_REPEAT),
        )

        def texto_do_termino():
            return texto_do_termino_da_recorrencia(recorrencia)

        def mostrar_dialogo_termino(e=None):
            def ao_confirmar():
                campo_termino.value = texto_do_termino()

            mostrar_dialogo_termino_da_recorrencia(recorrencia, ao_confirmar, focar_depois, botao_termino)

        campo_termino.on_click = mostrar_dialogo_termino
        botao_termino.on_click = mostrar_dialogo_termino

        def campo_tipo_de_valor_nova_conta(periodo, forma):
            return campo_tipo_de_valor(periodo, forma, recorrencia["variavel"], escolher_comportamento)

        def escolher_comportamento(valor):
            recorrencia["variavel"] = valor == "variavel"
            aplicar()
            page.update()

        # Seletor dos quatro tipos (botões focáveis; Enter ou Espaço escolhem).
        TIPOS = (("unica", "Única", ft.Icons.EVENT_OUTLINED), ("parcelada", "Parcelada", ft.Icons.LAYERS_OUTLINED),
                 ("mensal", "Recorrente mensal", ft.Icons.AUTORENEW),
                 ("anual", "Recorrente anual", ft.Icons.CALENDAR_MONTH_OUTLINED))
        # Cartões compactos: quatro na mesma linha a partir de md; abaixo disso, 2 × 2. Em janela muito
        # estreita o ícone fica acima do nome (ao lado, o nome quebraria letra por letra).
        cartoes_tipo = [ft.Button(col={"xs": 6, "md": 3}, data=f"tipo_conta_{valor}",
                                  on_click=lambda e, v=valor: escolher_tipo(v))
                        for valor, _, _ in TIPOS]
        bloco_tipos = ft.Column(spacing=8, data="tipo_da_conta", controls=[
            texto("Tipo da conta", 17, True),
            ft.ResponsiveRow(spacing=10, run_spacing=10, controls=cartoes_tipo),
        ])
        faixa_tipo = ft.Container(data="faixa_tipo_nova_conta")

        def escolher_tipo(valor):
            recorrencia["tipo"] = valor
            erro.value = ""
            aplicar()
            page.update()

        # ------------------------------------------------------------------ superconta (só visual)
        campo_nome_sc = ft.TextField(
            label="Nome da superconta", hint_text="Ex: Cartão de crédito", color=cores.texto_principal,
            data="nome_superconta",
            **estilo_criacao(ft.Icons.DESCRIPTION_OUTLINED),
        )
        campo_valor_sc = ft.TextField(
            label="Valor total da fatura", hint_text="0,00", keyboard_type=ft.KeyboardType.NUMBER,
            color=cores.texto_principal, prefix=ft.Text("R$ ", size=15, color=cores.texto_secundario),
            **estilo_criacao(ft.Icons.PAYMENTS_OUTLINED),
        )
        campo_descricao_sc = ft.TextField(
            label="Descrição (opcional)", hint_text=f"Até {limites.LIMITE_DESCRICAO} caracteres",
            multiline=True, min_lines=2, max_lines=8, color=cores.texto_principal,
            **estilo_criacao(ft.Icons.NOTES),
        )
        # F1, Etapa 1A (Observação 01): contadores dentro dos campos, como os da conta comum.
        ligar_contador_interno(campo_nome_sc, "nome_conta", limites.LIMITE_NOME_CONTA, "contador_nome_superconta")
        ligar_contador_interno(campo_descricao_sc, "descricao", limites.LIMITE_DESCRICAO,
                               "contador_descricao_superconta")

        def ao_escolher_data_sc(e):
            if e.control.value:
                campo_data_sc.value = e.control.value.date().strftime("%d/%m/%Y")
                validar_fechamento_sc()  # AC05.6: o erro do fechamento acompanha o vencimento
                page.update()

        seletor_data_sc = criar_seletor_data(first_date=date(2000, 1, 1), last_date=date(2100, 12, 31),
                                             on_change=ao_escolher_data_sc)
        page.overlay.append(seletor_data_sc)

        def abrir_seletor_data_sc(e):
            # M01: a data já escolhida (o campo guarda dd/mm/aaaa), se houver; senão, a da competência.
            try:
                escolhida = datetime.strptime(campo_data_sc.value or "", "%d/%m/%Y").date()
            except ValueError:
                escolhida = None
            seletor_data_sc.value = escolhida or data_inicial_do_calendario(competencia, date.today())
            page.show_dialog(seletor_data_sc)

        campo_data_sc = ft.TextField(
            label="Vencimento da fatura", hint_text="dd/mm/aaaa", read_only=True, can_request_focus=False,
            color=cores.texto_principal, on_click=abrir_seletor_data_sc,
            suffix_icon=ft.IconButton(
                icon=icone_com_nome(ft.Icons.CALENDAR_MONTH, "Escolher data da fatura", cores.acao_primaria),
                icon_color=cores.acao_primaria, data="escolher_data_superconta", on_click=abrir_seletor_data_sc,
            ),
            **estilo_criacao(ft.Icons.EVENT_OUTLINED),
        )
        # Sino 6.16: fechamento da fatura (opcional), no mesmo padrão do vencimento, com botão para limpar.
        def data_do_campo(campo):
            try:
                return datetime.strptime(campo.value or "", "%d/%m/%Y").date()
            except ValueError:
                return None

        def limites_do_fechamento_sc():
            """(vencimento anterior, vencimento) da primeira fatura, ou None sem vencimento escolhido."""
            vencimento = data_do_campo(campo_data_sc)
            if vencimento is None:
                return None
            anterior = supercontas.data_da_fatura(
                vencimento.day, supercontas.somar_meses(vencimento.isoformat()[:7], -1))
            return date.fromisoformat(anterior), vencimento

        def validar_fechamento_sc():
            """AC05.5/AC05.6 (11/12/2026): validação imediata, no próprio campo (TextField.error), com as regras
            de supercontas.criar_superconta; some ao corrigir ou limpar. Retorna a mensagem ou None."""
            fechamento, limites_sc = data_do_campo(campo_fechamento_sc), limites_do_fechamento_sc()
            mensagem = None
            if fechamento is not None and limites_sc is not None:
                anterior, vencimento = limites_sc
                if fechamento >= vencimento:
                    mensagem = f"O fechamento precisa ser antes do vencimento da fatura ({vencimento.strftime('%d/%m/%Y')})."
                elif fechamento <= anterior:
                    mensagem = f"O fechamento precisa ser depois do vencimento anterior ({anterior.strftime('%d/%m/%Y')})."
            campo_fechamento_sc.error = mensagem
            return mensagem

        def ao_escolher_fechamento_sc(e):
            if e.control.value:
                valor = e.control.value  # datetime do calendário (ou date, se o valor veio da abertura)
                campo_fechamento_sc.value = date(valor.year, valor.month, valor.day).strftime("%d/%m/%Y")
                botao_limpar_fechamento_sc.visible = True
                validar_fechamento_sc()
                page.update()

        seletor_fechamento_sc = criar_seletor_data(first_date=date(2000, 1, 1), last_date=date(2100, 12, 31),
                                                   on_change=ao_escolher_fechamento_sc)
        seletor_fechamento_sc.data = "seletor_fechamento_superconta"
        # Antes do calendário do vencimento no overlay (que continua o último, como antes).
        page.overlay.insert(page.overlay.index(seletor_data_sc), seletor_fechamento_sc)

        def abrir_seletor_fechamento_sc(e):
            # A data já escolhida; senão, uma semana antes do vencimento escolhido; senão, a da competência.
            # AC05.5: com o vencimento escolhido, o calendário só oferece do dia seguinte ao vencimento anterior
            # até a véspera do vencimento; sem ele, sem limites (a validação no campo cobre a escolha posterior).
            limites_sc = limites_do_fechamento_sc()
            if limites_sc is not None:
                inicio = date.fromordinal(limites_sc[0].toordinal() + 1)
                fim = date.fromordinal(limites_sc[1].toordinal() - 1)
                seletor_fechamento_sc.first_date, seletor_fechamento_sc.last_date = inicio, fim
            else:
                inicio, fim = date(2000, 1, 1), date(2100, 12, 31)
                seletor_fechamento_sc.first_date, seletor_fechamento_sc.last_date = inicio, fim
            sugerida = (data_do_campo(campo_fechamento_sc)
                        or (date.fromordinal(limites_sc[1].toordinal() - 7) if limites_sc else None)
                        or data_inicial_do_calendario(competencia, date.today()))
            seletor_fechamento_sc.value = min(max(sugerida, inicio), fim)
            page.show_dialog(seletor_fechamento_sc)

        def limpar_fechamento_sc(e):
            campo_fechamento_sc.value = ""
            botao_limpar_fechamento_sc.visible = False
            campo_fechamento_sc.error = None
            page.update()

        botao_limpar_fechamento_sc = ft.IconButton(
            icon=icone_com_nome(ft.Icons.CLOSE, "Limpar fechamento da fatura", cores.texto_secundario, 20),
            icon_size=20, icon_color=cores.texto_secundario, visible=False, data="limpar_fechamento_superconta",
            on_click=limpar_fechamento_sc)
        campo_fechamento_sc = ft.TextField(
            label="Fechamento da fatura", hint_text="dd/mm/aaaa (opcional)", read_only=True,
            can_request_focus=False, color=cores.texto_principal, on_click=abrir_seletor_fechamento_sc,
            data="fechamento_superconta", error_max_lines=3,  # AC05.6: o motivo inteiro também em 320 px
            suffix_icon=f1_compactar_icones_do_campo(ft.Row(tight=True, spacing=0, controls=[
                botao_limpar_fechamento_sc,
                botao_informacao(F1_INFO_FECHAMENTO, "Sobre o fechamento da fatura", "info_fechamento_superconta",
                                 "f1_informacao_superconta"),
                ft.IconButton(icon=icone_com_nome(ft.Icons.CALENDAR_MONTH, "Escolher data de fechamento",
                                                  cores.acao_primaria),
                              icon_color=cores.acao_primaria, data="escolher_fechamento_superconta",
                              on_click=abrir_seletor_fechamento_sc)])),
            **estilo_criacao(ft.Icons.EVENT_AVAILABLE_OUTLINED),
        )
        # E2 (D03): sem seletor de categoria na Superconta -- ela recebe a categoria padrão da modalidade.
        campo_detalhamento = ft.TextField(
            label="Detalhamento da fatura", value="Adicione suas compras depois de salvar.", read_only=True,
            can_request_focus=False, multiline=True, min_lines=1, max_lines=3, color=cores.texto_principal,
            data="detalhamento_superconta",
            suffix_icon=ft.Icon(ft.Icons.INFO_OUTLINE, size=20, color=cores.texto_secundario,
                                tooltip="As compras são registradas depois de criar a superconta."),
            **estilo_criacao(ft.Icons.LAYERS_OUTLINED),
        )
        # F1: a faixa "Supercontas em desenvolvimento" (6.13, só visual) saiu -- a Superconta grava.
        faixa_superconta = faixa(ft.Icons.INFO_OUTLINE, "Superconta", TEXTO_SUPERCONTA_FAIXA)
        nota_superconta = faixa(ft.Icons.INFO_OUTLINE, "Compras relacionadas", TEXTO_SUPERCONTA_NOTA)

        # ------------------------------------------------------------------ cartões Conta comum | Superconta
        def cartao_modo(valor, titulo, subtitulo, icone):
            return ft.Button(
                col={"xs": 12, "sm": 6}, data=f"modo_{valor}", on_click=lambda e: escolher_modo(valor),
                color=cores.texto_principal,
                content=ft.Row(spacing=14, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                    ft.Container(width=48, height=48, border_radius=24, alignment=ft.Alignment.CENTER,
                                 bgcolor=ft.Colors.with_opacity(0.12, cores.detalhes_icone),
                                 content=ft.Icon(icone, size=24, color=cores.detalhes_icone)),
                    ft.Column(expand=True, spacing=2, controls=[
                        texto(titulo, 16, True), texto(subtitulo, 13, cor=cores.texto_secundario)]),
                    ft.Icon(ft.Icons.RADIO_BUTTON_UNCHECKED, size=24, color=cores.texto_secundario),
                ]),
            )

        cartoes_modo = ft.ResponsiveRow(data="modo_da_conta", spacing=12, run_spacing=12, controls=[
            cartao_modo("comum", "Conta comum", "Cadastre uma despesa individual.", ft.Icons.DESCRIPTION_OUTLINED),
            # F1 À Vista (E5; ressalva 2 da E2): aberta pelo "+" de uma categoria, a Nova conta é de conta comum
            # -- uma superconta não usa a categoria escolhida (a dela é a padrão da modalidade).
            *([] if categoria_pre_selecionada else [cartao_modo(
                "superconta", "Superconta", "Agrupe compras e acompanhe suas faturas em um só lugar.",
                ft.Icons.LAYERS_OUTLINED)]),
        ])

        def escolher_modo(valor):
            modo["valor"] = valor
            erro.value = ""
            aplicar()
            page.update()

        # ------------------------------------------------------------------ Nova superconta (F1 À Vista, E5)
        # Fluxo aprovado (25/11): "Superconta" abre Nova superconta, com À vista | Em crédito e Voltar (de
        # volta à Nova conta). Em crédito: o formulário validado da F1, sem mudança. À vista (já escolhida, como
        # na referência): nome, competência inicial (mês e ano; padrão: o mês de Início) e descrição.
        modalidade_sc = {"valor": "avista"}
        caixa_cabecalho = ft.Container()  # Nova conta | Nova superconta (aplicar)
        caixa_topo = ft.Container()       # cartões Conta comum | Superconta, ou os de modalidade

        def cartao_modalidade(valor, titulo, subtitulo, icone):
            return ft.Button(
                col={"xs": 12, "sm": 6}, data=f"modalidade_{valor}", on_click=lambda e: escolher_modalidade(valor),
                color=cores.texto_principal,
                content=ft.Row(spacing=14, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                    ft.Container(width=48, height=48, border_radius=24, alignment=ft.Alignment.CENTER,
                                 bgcolor=ft.Colors.with_opacity(0.12, cores.detalhes_icone),
                                 content=ft.Icon(icone, size=24, color=cores.detalhes_icone)),
                    ft.Column(expand=True, spacing=2, controls=[
                        texto(titulo, 16, True), texto(subtitulo, 13, cor=cores.texto_secundario)]),
                    ft.Icon(ft.Icons.RADIO_BUTTON_UNCHECKED, size=24, color=cores.texto_secundario),
                ]),
            )

        cartoes_modalidade = ft.ResponsiveRow(data="modalidade_da_superconta", spacing=12, run_spacing=12, controls=[
            cartao_modalidade("avista", "À vista", "Agrupa compras já pagas (Débito, Pix ou Dinheiro).",
                              ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED),
            cartao_modalidade("credito", "Em crédito", "Agrupa compras no cartão de crédito, com fatura, parcelas e "
                              "recorrências.", ft.Icons.CREDIT_CARD),
        ])
        topo_superconta = ft.Column(spacing=10, controls=[
            ft.Text("Modalidade da superconta", size=16, weight=ft.FontWeight.BOLD, color=cores.texto_principal),
            cartoes_modalidade])

        def escolher_modalidade(valor):
            modalidade_sc["valor"] = valor
            erro.value = ""
            aplicar()
            page.update()

        ano_inicial, mes_inicial = competencia or (hoje.year, hoje.month)
        campo_mes_av = ft.Dropdown(
            label="Mês", value=str(mes_inicial), color=cores.texto_principal, expand=7,  # 7:5: "Novembro" inteiro
            options=[ft.dropdown.Option(key=str(i + 1), text=nome) for i, nome in enumerate(MESES_PT)],
            border_radius=RAIO_EDICAO, border_width=1, focused_border_width=2, text_size=15,
            data="mes_competencia_inicial", **estilo_lista())
        campo_ano_av = ft.Dropdown(
            label="Ano", value=str(ano_inicial), color=cores.texto_principal, expand=5,
            options=[ft.dropdown.Option(key=str(a), text=str(a)) for a in range(ano_inicial - 5, ano_inicial + 6)],
            border_radius=RAIO_EDICAO, border_width=1, focused_border_width=2, text_size=15,
            data="ano_competencia_inicial", **estilo_lista())
        # AV01 (27/11/2026): Nome, Mês e Ano na mesma linha e na mesma altura -- o rótulo "Competência
        # inicial", que ficava em cima de Mês e Ano e os descia, passa para os próprios campos.
        campo_mes_av.label, campo_ano_av.label = "Mês inicial", "Ano inicial"
        campo_mes_av.expand = campo_ano_av.expand = True
        campo_mes_av.tooltip = campo_ano_av.tooltip = "Competência inicial da superconta"
        # AV01 final (27/11/2026): grade 2 x 2 (Nome | Categoria / Mês inicial | Ano inicial). Mês e Ano ganham
        # o ícone à esquerda, como Nome e Categoria, para o texto dos quatro campos começar na mesma coluna.
        campo_mes_av.leading_icon = ft.Icon(ft.Icons.CALENDAR_MONTH_OUTLINED, size=20, color=cores.texto_secundario)
        campo_ano_av.leading_icon = ft.Icon(ft.Icons.EVENT_OUTLINED, size=20, color=cores.texto_secundario)
        celula_mes_av = ft.Container(data="competencia_inicial_avista", content=ft.Row(controls=[campo_mes_av]))
        celula_ano_av = ft.Container(data="ano_inicial_avista", content=ft.Row(controls=[campo_ano_av]))
        # AV03 (27/11/2026): a categoria automática de cada modalidade, visível antes de salvar.
        categoria_fixa_av = f1_campo_categoria_fixa("avista", "categoria_fixa_avista")
        categoria_fixa_credito = f1_campo_categoria_fixa("credito", "categoria_fixa_credito")
        faixa_avista = faixa(ft.Icons.INFO_OUTLINE, "Superconta à vista",
                             "Agrupe compras já pagas, como Débito, Pix ou Dinheiro. A categoria Compras à vista é "
                             "atribuída automaticamente.")

        def salvar_superconta_avista(adicionar_compra):
            nome = campo_nome_sc.value.strip() if campo_nome_sc.value else ""
            descricao = limites.normalizar_descricao(campo_descricao_sc.value)
            erro.value = (
                "Digite um nome para a superconta." if not nome else
                erro_de_limite("nome_conta", nome, limites.LIMITE_NOME_CONTA)
                or erro_de_limite("descricao", descricao, limites.LIMITE_DESCRICAO) or "")
            if erro.value:
                page.update()
                return
            competencia_av = f"{int(campo_ano_av.value):04d}-{int(campo_mes_av.value):02d}"
            try:
                superconta_id = supercontas.criar_superconta_avista(usuario_atual["id"], nome, competencia_av,
                                                                    descricao=descricao)
            except (supercontas.SupercontaError, limites.LimiteDeCaracteresError) as recusa:
                erro.value = str(recusa)
                page.update()
                return
            tela["ativa"] = False
            mes_av = (int(campo_ano_av.value), int(campo_mes_av.value))
            if adicionar_compra:
                f1_formulario_compra_avista(superconta_id, competencia_av, mes_av)
            else:
                mostrar_detalhes_superconta(superconta_id, competencia_av, mes_av)

        # ------------------------------------------------------------------ rodapé
        erro = ft.Text(value="", color=cores.texto_erro, size=12)

        estilo_rodape = estilo_botao_rodape

        def novo_cancelar(col):
            return ft.Button(content="Cancelar", col=col, height=44, on_click=lambda e: sair(),
                             style=estilo_rodape(cores.botao_secundario_fundo, cores.botao_secundario_texto,
                                                 ft.BorderSide(1, cores.borda_suave)))

        botao_cancelar = novo_cancelar({"xs": 5, "sm": 4, "md": 3})
        botao_salvar = ft.Button(content="Salvar conta", icon=ft.Icons.SAVE_OUTLINED, col={"xs": 7, "sm": 6, "md": 4},
                                 height=44, data="salvar_nova_conta",
                                 style=estilo_rodape(cores.acao_primaria, cores.texto_sobre_acao))
        # F1: a Superconta grava (supercontas.criar_superconta) e abre os Detalhes ou a 1ª compra.
        botao_cancelar_sc = novo_cancelar({"xs": 12, "sm": 4, "md": 3})

        def salvar_superconta(adicionar_compra):
            if modalidade_sc["valor"] == "avista":  # E5
                salvar_superconta_avista(adicionar_compra)
                return
            nome = campo_nome_sc.value.strip() if campo_nome_sc.value else ""
            valor = parse_valor(campo_valor_sc.value)
            descricao = limites.normalizar_descricao(campo_descricao_sc.value)
            try:
                vencimento = datetime.strptime(campo_data_sc.value or "", "%d/%m/%Y").date()
            except ValueError:
                vencimento = None
            erro.value = (
                "Digite um nome para a superconta." if not nome else
                erro_de_limite("nome_conta", nome, limites.LIMITE_NOME_CONTA)
                or erro_de_limite("descricao", descricao, limites.LIMITE_DESCRICAO)
                or ("Informe o valor total da fatura." if valor is None else "")
                or ("Escolha o vencimento da fatura." if vencimento is None else "")
            )
            if erro.value or validar_fechamento_sc():  # AC05.6: o erro do fechamento fica no campo
                page.update()
                return
            fechamento = data_do_campo(campo_fechamento_sc)  # Sino 6.16: fechamento opcional
            try:
                superconta_id = supercontas.criar_superconta(
                    usuario_atual["id"], nome, valor, vencimento.isoformat(), descricao=descricao,
                    data_fechamento=fechamento.isoformat() if fechamento else None)
            except supercontas.FechamentoInvalidoError as recusa:
                campo_fechamento_sc.error = str(recusa)
                page.update()
                return
            except (supercontas.SupercontaError, limites.LimiteDeCaracteresError) as recusa:
                erro.value = str(recusa)
                page.update()
                return
            competencia = vencimento.isoformat()[:7]
            if adicionar_compra:  # o total acabou de ser informado: as compras dele o detalham
                mostrar_registrar_compra(superconta_id, competencia, modo="detalhar")
            else:
                mostrar_detalhes_superconta(superconta_id, competencia)

        botao_salvar_e_adicionar = ft.Button(
            content="Salvar e adicionar compra", icon=ft.Icons.ADD, col={"xs": 12, "sm": 8, "md": 5},
            height=44, data="salvar_e_adicionar_compra", on_click=lambda e: salvar_superconta(True),
            style=estilo_rodape(cores.fundo_pagina, cores.acao_primaria,  # contorno, como no protótipo (4,5:1)
                                ft.BorderSide(1, cores.acao_primaria)))
        botao_salvar_sc = ft.Button(
            content="Salvar superconta", icon=ft.Icons.SAVE_OUTLINED, col={"xs": 12, "md": 4},
            height=44, data="salvar_superconta", on_click=lambda e: salvar_superconta(False),
            style=estilo_rodape(cores.acao_primaria, cores.texto_sobre_acao))
        linha_botoes = ft.ResponsiveRow(alignment=ft.MainAxisAlignment.END, spacing=10, run_spacing=8)

        # ------------------------------------------------------------------ montagem
        grade = ft.ResponsiveRow(data="grade_nova_conta", spacing=12, run_spacing=12,
                                 vertical_alignment=ft.CrossAxisAlignment.START)

        def celula(controle, col=12):
            return ft.Container(col=col, content=controle)

        meia = {"xs": 12, "sm": 6}       # conta comum: lado a lado a partir de 576 px
        meia_sc = {"xs": 12, "md": 6}    # Superconta: sem mudança nesta rodada

        def aplicar():
            """Mostra a modalidade escolhida. Só troca rótulos, visibilidade e estilos; nada é gravado."""
            superconta = modo["valor"] == "superconta"
            for cartao in cartoes_modo.controls:
                ativo = cartao.data == f"modo_{modo['valor']}"
                cartao.style = ft.ButtonStyle(
                    bgcolor=cores.grafico_total_fundo if ativo else cores.fundo_card,
                    side=ft.BorderSide(2 if ativo else 1, cores.acao_primaria if ativo else cores.borda_suave),
                    shape=ft.RoundedRectangleBorder(radius=14), padding=ft.Padding(14, 14, 14, 14), elevation=0)
                cartao.content.controls[-1] = ft.Icon(
                    ft.Icons.CHECK_CIRCLE if ativo else ft.Icons.RADIO_BUTTON_UNCHECKED, size=24,
                    color=cores.acao_primaria if ativo else cores.texto_secundario,
                    semantics_label="Selecionado" if ativo else "Não selecionado")
            # E5: em Superconta, a tela é a Nova superconta (título, Voltar e os cartões de modalidade).
            caixa_cabecalho.content = (
                cabecalho_do_formulario("Nova superconta", lambda: escolher_modo("comum"),
                                        "cabecalho_nova_superconta", "voltar_nova_superconta") if superconta
                else cabecalho_nova_conta)
            caixa_topo.content = topo_superconta if superconta else cartoes_modo
            for cartao in cartoes_modalidade.controls:
                ativo = cartao.data == f"modalidade_{modalidade_sc['valor']}"
                cartao.style = ft.ButtonStyle(
                    bgcolor=cores.grafico_total_fundo if ativo else cores.fundo_card,
                    side=ft.BorderSide(2 if ativo else 1, cores.acao_primaria if ativo else cores.borda_suave),
                    shape=ft.RoundedRectangleBorder(radius=14), padding=ft.Padding(14, 14, 14, 14), elevation=0)
                cartao.content.controls[-1] = ft.Icon(
                    ft.Icons.CHECK_CIRCLE if ativo else ft.Icons.RADIO_BUTTON_UNCHECKED, size=24,
                    color=cores.acao_primaria if ativo else cores.texto_secundario,
                    semantics_label="Selecionado" if ativo else "Não selecionado")
            if superconta and modalidade_sc["valor"] == "avista":
                # AV01 final (27/11/2026, prevalece sobre a linha Nome | Mês | Ano): grade simétrica 2 x 2 a partir
                # de 768 px -- Nome | Categoria, Mês inicial | Ano inicial --, as quatro células com a mesma
                # coluna (metade da largura), o mesmo espaçamento (12 px) e a mesma altura; abaixo de 768 px,
                # um campo por linha, na mesma ordem, como nos formulários da Superconta em Crédito.
                celula_mes_av.col = celula_ano_av.col = meia_sc
                grade.controls = [
                    celula(faixa_avista),
                    celula(campo_nome_sc, meia_sc), celula(categoria_fixa_av, meia_sc),
                    celula_mes_av, celula_ano_av,
                    celula(campo_descricao_sc),
                ]
                linha_botoes.controls = [botao_cancelar_sc, botao_salvar_e_adicionar, botao_salvar_sc]
                return
            if superconta:
                # AV03: a Categoria volta ao lado do Detalhamento (a linha que era dos dois antes da E2), agora
                # como campo fixo, sem seletor.
                grade.controls = [
                    # Sino 6.16 (grade aprovada): Nome | Categoria; Valor | Detalhamento; Fechamento | Vencimento;
                    # Descrição. Numa coluna, nessa mesma ordem.
                    celula(faixa_superconta),
                    celula(campo_nome_sc, meia_sc), celula(categoria_fixa_credito, meia_sc),
                    celula(campo_valor_sc, meia_sc), celula(campo_detalhamento, meia_sc),
                    celula(campo_fechamento_sc, meia_sc), celula(campo_data_sc, meia_sc),
                    celula(campo_descricao_sc), celula(nota_superconta),
                ]
                linha_botoes.controls = [botao_cancelar_sc, botao_salvar_e_adicionar, botao_salvar_sc]
                return

            tipo = recorrencia["tipo"]
            empilhado = tipos_da_conta_empilhados(page.width)
            desenhar_cartoes_de_tipo(cartoes_tipo, TIPOS, tipo, empilhado)
            titulo, conteudo = FAIXAS_NOVA_CONTA[tipo]
            icone_tipo = next(i for v, _, i in TIPOS if v == tipo)
            faixa_tipo.content = faixa(icone_tipo, titulo, conteudo).content
            faixa_tipo.bgcolor, faixa_tipo.border_radius = cores.grafico_total_fundo, 12
            faixa_tipo.padding = ft.Padding(16, 12, 16, 12)

            # 2ª rodada: "Valor do primeiro mês/ano" (fixo e variável); o valor continua obrigatório.
            campo_valor.label = {"unica": "Valor da conta", "parcelada": "Valor total da conta"}.get(
                tipo, ROTULO_VALOR_RECORRENTE.get(tipo))
            campo_data.label = "Data de vencimento" if tipo == "unica" else "Primeiro vencimento"
            campo_termino.value = texto_do_termino()
            atualizar_resumo_parcelas()

            # Ordem aprovada: tipos, faixa, Nome | Categoria e os campos da modalidade, em duas colunas,
            # sem meia coluna vazia; Descrição por último.
            controles = [celula(bloco_tipos), celula(faixa_tipo), celula(campo_nome, meia),
                         celula(ft.Row(controls=[campo_categoria]), meia)]
            if tipo == "unica":
                controles += [celula(campo_valor, meia), celula(campo_data, meia)]
            elif tipo == "parcelada":
                controles += [celula(campo_valor, meia), celula(campo_parcelas, meia),
                              celula(campo_data, meia), celula(campo_valor_parcela, meia)]
            else:
                linha_inteira, forma = disposicao_tipo_de_valor(page.width)
                if linha_inteira:
                    # Meia coluna estreita demais para as duas opções: Tipo de valor na linha toda,
                    # Valor | Primeiro vencimento e Término na linha toda (nenhuma meia coluna vazia).
                    controles += [celula(campo_tipo_de_valor_nova_conta(tipo, forma)), celula(campo_valor, meia),
                                  celula(campo_data, meia), celula(campo_termino)]
                else:
                    controles += [celula(campo_tipo_de_valor_nova_conta(tipo, forma), meia), celula(campo_valor, meia),
                                  celula(campo_data, meia), celula(campo_termino, meia)]
            grade.controls = controles + [celula(campo_descricao)]
            linha_botoes.controls = [botao_cancelar, botao_salvar]

        def salvar(e):
            # Mesma lógica da Sino 6.12; o tipo, a quantidade, o término e Fixo/Variável vêm do
            # formulário (antes, do diálogo "Configurar recorrência"). A Superconta nunca grava.
            if modo["valor"] != "comum":
                return
            nome = campo_nome.value.strip() if campo_nome.value else ""
            valor = parse_valor(campo_valor.value)
            categoria_id = int(campo_categoria.value) if campo_categoria.value else None
            tipo = recorrencia["tipo"]
            data_termino = None

            descricao = limites.normalizar_descricao(campo_descricao.value)
            erro_textos = (
                erro_de_limite("nome_conta", nome, limites.LIMITE_NOME_CONTA)
                or erro_de_limite("descricao", descricao, limites.LIMITE_DESCRICAO)
            )

            if not nome:
                erro.value = "Digite um nome para a conta."
            elif erro_textos:
                erro.value = erro_textos
            elif valor is None:
                erro.value = "Informe um valor válido."
            elif data_selecionada["valor"] is None:
                erro.value = "Escolha a data de vencimento."
            elif tipo == "parcelada" and quantidade_de_parcelas(campo_parcelas.value) is None:
                # 2ª rodada: o que está digitado é o que vale; vazio ou fora de 2 a 36 não segue.
                erro.value = database.MENSAGEM_QUANTIDADE_DE_PARCELAS
            elif tipo in ("mensal", "anual") and not recorrencia["sem_termino"]:
                mes_termino = int(recorrencia["mes"])
                ano_termino = int(recorrencia["ano"])
                data_venc = data_selecionada["valor"]
                if (ano_termino, mes_termino) < (data_venc.year, data_venc.month):
                    erro.value = "O término não pode ser anterior à data de vencimento inicial."
                else:
                    data_termino = f"{ano_termino:04d}-{mes_termino:02d}"
                    erro.value = ""
            else:
                erro.value = ""

            if erro.value:
                page.update()
                return

            if tipo == "parcelada":
                mostrar_previa_do_parcelamento(nome, valor, quantidade_de_parcelas(campo_parcelas.value),
                                               data_selecionada["valor"].isoformat(), categoria_id, descricao)
                return

            try:
                if tipo == "unica":
                    database.criar_conta_unica(
                        usuario_atual["id"], nome, valor, data_selecionada["valor"].isoformat(),
                        categoria_id=categoria_id, descricao=descricao,
                    )
                else:
                    database.criar_serie_recorrente(
                        usuario_atual["id"], nome, valor, data_selecionada["valor"].isoformat(),
                        "mensal" if tipo == "mensal" else "anual",
                        data_termino=data_termino, categoria_id=categoria_id, descricao=descricao,
                        variavel=recorrencia["variavel"],
                    )
            except (limites.LimiteDeCaracteresError, database.ValorVariavelRecusadoError) as erro_limite:
                erro.value = str(erro_limite)
                page.update()
                return
            sair()

        def mostrar_previa_do_parcelamento(nome, valor_total, quantidade, data_primeira, categoria_id, descricao):
            """Sino 6.12 (Etapa 6), sem mudança: prévia das parcelas; só o Confirmar grava (uma transação)."""
            try:
                previa = database.previa_parcelamento(valor_total, quantidade, data_primeira)
            except database.ParcelamentoRecusadoError as recusa:
                erro.value = str(recusa)
                page.update()
                return
            erro.value = ""
            erro_previa = ft.Text(value="", color=cores.texto_erro, size=12)

            def confirmar(ev):
                try:
                    database.criar_conta_parcelada(usuario_atual["id"], nome, valor_total, quantidade, data_primeira,
                                                   categoria_id=categoria_id, descricao=descricao)
                except (database.ParcelamentoRecusadoError, limites.LimiteDeCaracteresError) as recusa:
                    erro_previa.value = str(recusa)
                    page.update()
                    return
                page.pop_dialog()
                sair()

            def cancelar(ev):
                page.pop_dialog()
                page.update()

            page.show_dialog(ft.AlertDialog(
                modal=True, bgcolor=cores.fundo_dialogo, data="dialogo_previa_parcelamento",
                title=ft.Text("Confirmar parcelamento", color=cores.texto_principal),
                content=ft.Column(tight=True, spacing=12, width=548, controls=[
                    ft.Text(f"{nome}: {formatar_moeda(valor_total)} em {quantidade} parcelas mensais.",
                            color=cores.texto_principal),
                    ft.Column(spacing=6, height=min(300, 26 * quantidade), scroll=ft.ScrollMode.AUTO,
                              controls=[ft.Text(linha, size=14, color=cores.texto_principal)
                                        for linha in linhas_da_previa_de_parcelas(previa)]),
                    erro_previa,
                ]),
                actions=[
                    ft.TextButton(content="Cancelar", on_click=cancelar, style=ft.ButtonStyle(color=cores.acao_primaria)),
                    ft.Button(content="Salvar conta", bgcolor=cores.acao_primaria, color=cores.texto_sobre_acao,
                              on_click=confirmar),
                ],
            ))
            page.update()

        botao_salvar.on_click = salvar

        # Em janela estreita, Voltar fica numa linha própria (sem quebrar a palavra) e o título centralizado
        # embaixo; a partir de sm, os dois na mesma linha, com o título no centro.
        cabecalho_nova_conta = cabecalho_do_formulario("Nova conta", sair, "cabecalho_nova_conta", "voltar_nova_conta")
        rodape = ft.Container(
            data="rodape_nova_conta", bgcolor=cores.fundo_pagina,
            border=ft.Border(top=ft.BorderSide(1, cores.divisor)), padding=ft.Padding(20, 2, 20, 14),
            content=ft.Column(spacing=4, horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                              controls=[erro, linha_botoes]),
        )
        aplicar()
        area = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, controls=[
            ft.Container(padding=ft.Padding(20, 16, 20, 20), content=ft.Column(
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH, spacing=14,
                controls=[caixa_cabecalho, caixa_topo, grade],
            )),
        ])
        def forma_da_tela():
            # AV01: a Nova superconta à vista também muda de forma abaixo de 420 px (Mês e Ano empilhados).
            largura = page.width if isinstance(page.width, (int, float)) else 1000
            return tipos_da_conta_empilhados(page.width), disposicao_tipo_de_valor(page.width), largura < 420

        forma_dos_tipos = {"valor": forma_da_tela()}

        def ao_redimensionar(e):
            # Só redesenha se os cartões de tipo ou o Tipo de valor mudarem de forma, e só com esta tela aberta.
            if not tela["ativa"]:
                return
            nova = forma_da_tela()
            if nova != forma_dos_tipos["valor"]:
                forma_dos_tipos["valor"] = nova
                aplicar()
                page.update()

        page.on_resize = ao_redimensionar
        page.add(ft.Column(data="nova_conta_com_rodape", expand=True, spacing=0,
                           horizontal_alignment=ft.CrossAxisAlignment.STRETCH, controls=[area, rodape]))

    sessao.ao_encerrar = mostrar_tela_login  # Sair da conta (botão em Ajustes, passo 4)
    mostrar_tela_login()


if __name__ == "__main__":
    ft.run(main)
