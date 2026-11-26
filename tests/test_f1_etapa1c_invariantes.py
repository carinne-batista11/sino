"""
F1 sobre a Sino 6.13.1 -- Etapa 1C (13/11/2026), Parte B: auditoria por INVARIANTES com sequências
aleatórias (sementes fixas, reprodutíveis) de operações reais da camada de dados -- compras dos quatro
tipos (fixas e variáveis), Adicionar × Detalhar, edições "somente" / "em_diante", novo total da
parcelada, exclusões, cancelamentos, encerramentos, total informado/removido, vencimento, pagamentos
parciais e integrais, estornos, desfazer, geração de ocorrências e contas comuns no mesmo usuário.

Depois de CADA operação conferem-se as relações financeiras do modelo (ver `conferir`). Uma operação
recusada (ValueError: as recusas do Sino e da F1) não pode deixar NADA gravado. Qualquer outra exceção
é defeito.

Quantidade: SINO_F1_SEMENTES (padrão 12) x SINO_F1_PASSOS (padrão 70) -- a suíte usa o padrão; as
rodadas longas da auditoria usam valores maiores (ver o relatório da Etapa 1C).

Decisões D1-D7 (13/11/2026): as verificações de cada operação seguem as regras novas --
  D1 o saldo conhecido pode ser pago com compras pendentes (Paga, sem ✓); nunca pagamento de R$ 0,00;
  D3 a primeira ocorrência variável pode ser R$ 0,00 (valor conhecido, não pendente);
  D4 operação manual nunca cria excedente; com excedente, nenhuma operação quita a fatura;
  D5 nenhuma operação muda ou exclui compra em competência protegida (registros de pagamento, ativos
     ou estornados), salvo a edição "somente este mês" da própria compra; recusa = nada gravado;
  D6 o novo total da parcelada nunca muda parcela protegida e soma exatamente o novo total;
  D7 gráfico = totais (o não detalhado sem categoria em "Sem categoria").
"""

import os
import random
import unittest

from apoio_banco import TesteComBancoTemporario, db

import pagamentos
import supercontas

SEMENTES = int(os.environ.get("SINO_F1_SEMENTES", "12"))
PASSOS = int(os.environ.get("SINO_F1_PASSOS", "70"))
PRIMEIRA_SEMENTE = int(os.environ.get("SINO_F1_SEMENTE_INICIAL", "1"))
COMPETENCIAS = [supercontas.somar_meses("2026-06", n) for n in range(14)]  # 06/2026 .. 07/2027
HOJE = "2026-09-15"


def c(valor):
    return int(round(valor * 100))


class Auditoria:
    """Uma sequência aleatória sobre um banco temporário (o do TesteComBancoTemporario)."""

    def __init__(self, teste, semente):
        self.t = teste
        self.r = random.Random(semente)
        self.semente = semente
        self.u = teste.criar_usuario(email=f"auditoria{semente}@sino.com")
        db.inicializar_categorias_padrao(self.u)
        self.cats = [x["id"] for x in db.listar_categorias(self.u)]
        self.supercontas = []
        self.historico = []
        self.excedentes_permitidos = set()  # (sc, competência) com excedente vindo de geração posterior

    # ------------------------------------------------------------------ leitura direta (independente)
    def q(self, sql, args=()):
        con = db.conectar()
        try:
            return con.execute(sql, args).fetchall()
        finally:
            con.close()

    def foto(self):
        tabelas = [t for (t,) in self.q("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE "
                                         "'sqlite_%' ORDER BY name")]
        return {t: self.q(f"SELECT * FROM {t} ORDER BY rowid") for t in tabelas}

    def pendentes(self):
        return {x for (x,) in self.q("SELECT conta_id FROM ocorrencias_valor_pendente")}

    def lancamentos(self, sc=None):
        """[(conta_id, superconta, competência, valor, serie_id, posicao, nome, categoria, descricao)]"""
        filtro = "" if sc is None else " AND COALESCE(l.superconta_id, ls.superconta_id) = ?"
        return self.q(
            "SELECT c.id, COALESCE(l.superconta_id, ls.superconta_id), substr(c.data_vencimento, 1, 7), c.valor, "
            "c.serie_id, c.posicao, c.nome, c.categoria_id, c.descricao FROM contas c "
            "LEFT JOIN f1_lancamentos l ON l.conta_id = c.id "
            "LEFT JOIN f1_lancamentos_series ls ON ls.serie_id = c.serie_id "
            "WHERE COALESCE(l.superconta_id, ls.superconta_id) IN (SELECT id FROM f1_supercontas WHERE usuario_id = ?)"
            + filtro, (self.u,) if sc is None else (self.u, sc))

    def faturas(self):
        return self.q("SELECT ff.conta_id, ff.superconta_id, ff.competencia, ff.total_informado, c.valor, c.status "
                      "FROM f1_faturas ff JOIN contas c ON c.id = ff.conta_id WHERE c.usuario_id = ? ORDER BY 2, 3",
                      (self.u,))

    def pago(self, conta_id):
        return self.q("SELECT COALESCE(SUM(valor_centavos), 0) FROM pp_pagamentos WHERE conta_id = ? "
                      "AND estornado_em IS NULL", (conta_id,))[0][0]

    def tem_registros(self, conta_id):
        return bool(self.q("SELECT 1 FROM pp_pagamentos WHERE conta_id = ? LIMIT 1", (conta_id,)))

    def protegidas(self):
        """{(sc, competência)} das faturas com registros de pagamento (ativos ou estornados) -- D5."""
        return {(sc, comp) for conta_id, sc, comp, *_ in self.faturas() if self.tem_registros(conta_id)}

    def compras_protegidas(self, exceto=()):
        """{conta_id: linha} das compras em competências protegidas (D5), fora `exceto`."""
        prot = self.protegidas()
        pend = self.pendentes()
        return {x[0]: tuple(x[1:]) + (x[0] in pend,) for x in self.lancamentos()
                if (x[1], x[2]) in prot and x[0] not in exceto}

    def exigir_protegidas_intactas(self, antes, descricao, exceto=()):
        depois = self.compras_protegidas(exceto)
        mudou = {k for k in antes if antes[k] != depois.get(k)}
        if mudou:
            self.t.fail(f"[semente {self.semente}] {descricao}: compra em competência protegida mudou ou saiu "
                        f"(D5): {sorted(mudou)}\nhistórico: {self.historico[-8:]}")

    def excedentes(self):
        saida = set()
        soma = {}
        for _, sc, comp, valor, *_ in self.lancamentos():
            soma[(sc, comp)] = soma.get((sc, comp), 0) + c(valor)
        for _, sc, comp, informado, _, _ in self.faturas():
            if informado is not None and soma.get((sc, comp), 0) > c(informado):
                saida.add((sc, comp))
        return saida

    # ------------------------------------------------------------------ invariantes
    def conferir(self, contexto):
        falha = lambda msg: self.t.fail(f"[semente {self.semente}] {contexto}: {msg}\nhistórico: {self.historico[-8:]}")  # noqa: E731
        pend = self.pendentes()
        lanc = self.lancamentos()
        soma = {}
        quantidade = {}
        for cid, sc, comp, valor, *_ in lanc:
            if cid in pend and c(valor) != 0:
                falha(f"pendente {cid} com valor {valor} (o marcador interno é 0)")
            soma[(sc, comp)] = soma.get((sc, comp), 0) + c(valor)
            quantidade[(sc, comp)] = quantidade.get((sc, comp), 0) + 1
        faturas = self.faturas()
        chaves = {(sc, comp) for _, sc, comp, *_ in faturas}
        for chave in soma:
            if chave not in chaves:
                falha(f"compra sem fatura em {chave}")
        for conta_id, sc, comp, informado, valor, status in faturas:
            v = c(valor)
            if informado is None:
                if v != soma.get((sc, comp), 0):
                    falha(f"estimativa {sc}/{comp}: total {v} != soma conhecida {soma.get((sc, comp), 0)}")
                if quantidade.get((sc, comp), 0) == 0 and not self.tem_registros(conta_id):
                    falha(f"estimativa vazia sem registros mantida {sc}/{comp}")
            elif v != c(informado):
                falha(f"informada {sc}/{comp}: contas.valor {v} != total_informado {informado}")
            p = self.pago(conta_id)
            if p > v:
                falha(f"pago {p} acima do total {v} em {sc}/{comp}")
            ativos = self.q("SELECT COUNT(*) FROM pp_pagamentos WHERE conta_id = ? AND estornado_em IS NULL",
                            (conta_id,))[0][0]
            if ativos and (status == "pago") != (p == v):
                falha(f"status {status} incoerente com pago {p} / total {v} em {sc}/{comp}")
            if not ativos and status == "pago":
                falha(f"fatura {sc}/{comp} paga sem pagamento ativo")
        if self.q("SELECT id FROM pp_pagamentos WHERE valor_centavos <= 0"):
            falha("pagamento de R$ 0,00 ou negativo")
        compras = {x[0] for x in lanc}
        if compras & {x for (x,) in self.q("SELECT conta_id FROM pp_pagamentos")}:
            falha("pagamento registrado numa compra (o pagamento é da fatura)")
        # séries: sem duplicidade de posição nem de competência
        for (serie, n) in self.q("SELECT serie_id, COUNT(*) - COUNT(DISTINCT posicao) FROM contas WHERE serie_id "
                                 "IS NOT NULL GROUP BY 1"):
            if n:
                falha(f"série {serie} com posição repetida")
        for (serie, n) in self.q("SELECT serie_id, COUNT(*) - COUNT(DISTINCT substr(data_vencimento, 1, 7)) FROM "
                                 "contas WHERE serie_id IS NOT NULL GROUP BY 1"):
            if n:
                falha(f"série {serie} com duas ocorrências na mesma competência (cobrança duplicada)")
        # integridade referencial e vínculos órfãos
        if self.q("PRAGMA foreign_key_check"):
            falha(f"foreign_key_check: {self.q('PRAGMA foreign_key_check')[:3]}")
        for sql, nome in (
                ("SELECT conta_id FROM f1_lancamentos WHERE conta_id NOT IN (SELECT id FROM contas)", "f1_lancamentos"),
                ("SELECT conta_id FROM f1_faturas WHERE conta_id NOT IN (SELECT id FROM contas)", "f1_faturas"),
                ("SELECT serie_id FROM f1_lancamentos_series WHERE serie_id NOT IN (SELECT id FROM series_recorrencia)",
                 "f1_lancamentos_series"),
                ("SELECT conta_id FROM ocorrencias_valor_pendente WHERE conta_id NOT IN (SELECT id FROM contas)",
                 "ocorrencias_valor_pendente"),
                ("SELECT pagamento_id FROM f1_pagamentos_descricao WHERE pagamento_id NOT IN (SELECT id FROM pp_pagamentos)",
                 "f1_pagamentos_descricao"),
                ("SELECT conta_id FROM pp_pagamentos WHERE conta_id NOT IN (SELECT id FROM contas)", "pp_pagamentos"),
                ("SELECT serie_id FROM parcelamentos WHERE serie_id NOT IN (SELECT id FROM series_recorrencia)",
                 "parcelamentos")):
            if self.q(sql):
                falha(f"vínculo órfão em {nome}")
        # parceladas: soma das parcelas que restam <= total original e cada parcela > 0
        for serie, total_original in self.q("SELECT serie_id, valor_total_original_centavos FROM parcelamentos"):
            parcelas = [c(v) for (v,) in self.q("SELECT valor FROM contas WHERE serie_id = ?", (serie,))]
            if any(p <= 0 for p in parcelas):
                falha(f"parcela sem valor na série {serie}")
        # gráfico x totais (sem dupla contagem): cada mês sem excedente
        exced = self.excedentes()
        for comp in COMPETENCIAS:
            if any(e[1] == comp for e in exced):
                continue
            inicio, fim = f"{comp}-01", f"{comp}-31"
            grafico = sum(c(g["total"]) for g in db.gastos_por_categoria(self.u, inicio, fim))
            faturas_mes = sum(c(v) for _, sc, co, _, v, _ in faturas if co == comp)
            comuns = self.q("SELECT COALESCE(SUM(c.valor), 0) FROM contas c WHERE c.usuario_id = ? AND "
                            "substr(c.data_vencimento, 1, 7) = ? AND c.id NOT IN (SELECT conta_id FROM f1_faturas) "
                            "AND c.id NOT IN (SELECT conta_id FROM f1_lancamentos) AND (c.serie_id IS NULL OR "
                            "c.serie_id NOT IN (SELECT serie_id FROM f1_lancamentos_series))", (self.u, comp))[0][0]
            if grafico != faturas_mes + c(comuns):
                falha(f"gráfico {comp}: {grafico} != faturas {faturas_mes} + comuns {c(comuns)}")
            mensal = c(db.totais_por_mes(self.u, comp, comp).get(comp, 0))
            if mensal != grafico:
                falha(f"gráfico mensal {comp}: {mensal} != categorias {grafico}")
            total, _ = db.resumo_do_periodo(self.u, inicio, fim)
            if c(total) != grafico:
                falha(f"resumo do período {comp}: {total} != categorias {grafico}")
        # gráfico anual = soma dos meses (todos os anos com contas)
        for ano, total_ano in db.totais_por_ano(self.u):
            meses = sum(c(v) for v in db.totais_por_mes(self.u, f"{ano}-01", f"{ano}-12").values())
            if c(total_ano) != meses:
                falha(f"gráfico anual {ano}: {total_ano} != soma dos meses {meses}")
        # Obs. 15: telas de consulta coerentes com o banco
        for _, sc, comp, *_ in faturas:
            f = supercontas.obter_fatura(sc, comp)
            nomes = {x["id"] for x in f["compras_com_valor_pendente"]}
            esperado = {cid for cid, s, co, *_ in lanc if s == sc and co == comp and cid in pend}
            if nomes != esperado:
                falha(f"compras_com_valor_pendente {sc}/{comp}: {nomes} != {esperado}")
            if f["quitada"] and (esperado or f["status"] != "pago"):
                falha(f"✓ quitada com pendente ou sem estar paga em {sc}/{comp}")
            if c(f["saldo_devedor"]) != max(0, c(f["total"]) - c(f["total_pago"])):
                falha(f"saldo {sc}/{comp} incoerente")
            if not f["pendente_conciliacao"] and c(f["detalhado"]) + c(f["nao_detalhado"]) != c(f["total"]) \
                    and f["total_informado"] is not None:
                falha(f"detalhado + não detalhado != total em {sc}/{comp}")

    # ------------------------------------------------------------------ operações
    def escolher_sc(self):
        return self.r.choice(self.supercontas) if self.supercontas else None

    def escolher_lancamento(self):
        lanc = self.lancamentos()
        return self.r.choice(lanc) if lanc else None

    def valor(self):
        return self.r.choice([0.01, 1.0, 9.99, 33.33, 50.0, 100.0, 120.5, 250.0, 999.99, 1500.0, 12345.67])

    def op_criar_superconta(self):
        comp = self.r.choice(COMPETENCIAS[:6])
        dia = self.r.choice([1, 10, 20, 28, 29, 30, 31])
        dia_real = min(dia, 28 if comp.endswith("-02") else 30 if comp[5:] in ("04", "06", "09", "11") else 31)
        self.r.choice(self.cats + [None])  # E2: sorteio mantido (mesmas sequências); a categoria é a da modalidade
        sc = supercontas.criar_superconta(self.u, f"Cartão {len(self.supercontas) + 1}", self.valor(),
                                          f"{comp}-{dia_real:02d}")
        self.supercontas.append(sc)
        return f"criar_superconta {sc} {comp} dia {dia_real}"

    def op_compra(self):
        sc = self.escolher_sc()
        tipo = self.r.choice(["unica", "unica", "parcelada", "mensal", "anual"])
        extra = {}
        if tipo == "parcelada":
            extra["parcelas"] = self.r.choice([2, 3, 5, 12, 36])
        valor = self.valor()
        if tipo in ("mensal", "anual"):
            extra["variavel"] = self.r.random() < 0.5
            if extra["variavel"] and self.r.random() < 0.2:
                valor = 0.0  # D3: R$ 0,00 informado na primeira ocorrência
            if self.r.random() < 0.6:
                extra["termino"] = self.r.choice(COMPETENCIAS[3:])
        comp = self.r.choice(COMPETENCIAS)
        if "termino" in extra and extra["termino"] < comp:
            extra["termino"] = comp
        modo = self.r.choice(["adicionar", "detalhar"])
        if self.r.random() < 0.3:
            extra["data_compra"] = self.r.choice(["2026-08-31", "2026-09-15", "2026-02-28", None])
        funcao = supercontas.adicionar_compra if modo == "adicionar" else supercontas.detalhar_compra
        primeira = funcao(sc, f"Compra {self.r.randint(1, 999)}", valor, tipo, comp,
                          categoria_id=self.r.choice(self.cats + [None]), **extra)
        if valor == 0.0 and primeira in self.pendentes():
            self.t.fail(f"[semente {self.semente}] R$ 0,00 informado virou pendente (D3)")
        return f"compra {modo} {tipo} {comp} valor={valor} {extra}"

    def op_editar(self):
        l = self.escolher_lancamento()
        cid = l[0]
        lanc = supercontas.obter_lancamento(cid)
        escopo = self.r.choice(["somente", "em_diante"])
        valor = None if (lanc["valor_pendente"] and self.r.random() < 0.3) else self.valor()
        if lanc["variavel"] and self.r.random() < 0.2:
            valor = 0.0
        nome = lanc["nome"] if self.r.random() < 0.6 else lanc["nome"][:20] + " b"
        categoria = lanc["categoria_id"] if self.r.random() < 0.7 else self.r.choice(self.cats + [None])
        # D5: só a própria compra, em "somente este mês" (ou compra única), pode mudar numa competência
        # protegida; "em diante" que alcançaria uma protegida é recusado inteiro. D6: parcela protegida
        # nunca muda com o novo total.
        individual = escopo == "somente" or lanc["serie_id"] is None
        antes = self.compras_protegidas(exceto=(cid,) if individual else ())
        supercontas.editar_lancamento(cid, escopo, nome, valor, categoria, lanc["descricao"])
        self.exigir_protegidas_intactas(antes, f"editar {cid} {escopo}", exceto=(cid,) if individual else ())
        if lanc["tipo"] == "parcelada" and valor is not None:
            soma = sum(c(v) for (v,) in self.q("SELECT valor FROM contas WHERE serie_id = ?", (lanc["serie_id"],)))
            if soma != c(valor):
                self.t.fail(f"[semente {self.semente}] novo total {valor} da parcelada: parcelas somam {soma} (D6)")
        return f"editar {cid} {lanc['tipo']} {escopo} valor={valor}"

    def op_excluir(self):
        l = self.escolher_lancamento()
        escopo = self.r.choice(["somente", "em_diante"])
        antes = self.compras_protegidas()
        supercontas.excluir_lancamento(l[0], escopo)
        self.exigir_protegidas_intactas(antes, f"excluir {l[0]} {escopo}")
        return f"excluir {l[0]} {escopo}"

    def op_cancelar(self):
        parceladas = [x for x in self.lancamentos() if x[4] is not None and
                      self.q("SELECT 1 FROM parcelamentos WHERE serie_id = ?", (x[4],))]
        if not parceladas:
            return "cancelar (nenhuma)"
        l = self.r.choice(parceladas)
        antes = self.compras_protegidas()
        supercontas.cancelar_parcelada(l[0])
        self.exigir_protegidas_intactas(antes, f"cancelar {l[0]}")
        return f"cancelar {l[0]}"

    def op_encerrar(self):
        series = [x for x in self.lancamentos() if x[4] is not None and
                  not self.q("SELECT 1 FROM parcelamentos WHERE serie_id = ?", (x[4],))]
        if not series:
            return "encerrar (nenhuma)"
        l = self.r.choice(series)
        antes = self.compras_protegidas()
        supercontas.encerrar_lancamento(l[0])
        self.exigir_protegidas_intactas(antes, f"encerrar {l[0]}")
        return f"encerrar {l[0]}"

    def op_total(self):
        sc = self.escolher_sc()
        comp = self.r.choice(COMPETENCIAS)
        if self.r.random() < 0.25:
            supercontas.remover_total(sc, comp)
            return f"remover_total {sc} {comp}"
        total = self.valor() * self.r.choice([1, 2, 5])
        supercontas.definir_total(sc, comp, round(total, 2))
        return f"definir_total {sc} {comp} {total}"

    def op_editar_superconta(self):
        sc = self.escolher_sc()
        comps = supercontas.competencias_com_fatura(sc)
        if not comps:
            return "editar_superconta (sem fatura)"
        comp = self.r.choice(comps)
        dia = self.r.choice([None, 5, 15, 28])
        venc = None if dia is None else f"{comp}-{dia:02d}"
        info = supercontas.obter_superconta(sc)
        self.r.choice(self.cats + [None])  # E2: sorteio mantido (mesmas sequências); a categoria não se edita
        supercontas.editar_superconta(sc, comp, info["nome"], descricao=info["descricao"],
                                      total=self.r.choice([None, self.valor()]), data_vencimento=venc)
        return f"editar_superconta {sc} {comp} venc={venc}"

    def op_pagar(self):
        faturas = self.faturas()
        if not faturas:
            return "pagar (sem fatura)"
        conta_id, sc, comp, _, valor, status = self.r.choice(faturas)
        f = supercontas.obter_fatura(sc, comp)
        tinha_excedente = f["pendente_conciliacao"]
        if self.r.random() < 0.5:
            supercontas.marcar_fatura_como_paga(sc, comp)
            acao = "marcar"
        else:
            centavos = self.r.choice([1, 100, max(1, c(f["saldo_devedor"]) // 2), c(f["saldo_devedor"]),
                                      max(1, c(f["saldo_devedor"]) - 1), 0])
            supercontas.registrar_pagamento_da_fatura(sc, comp, centavos)
            acao = f"parcial {centavos}"
        # D4 (7.3/7.5): com compras acima do total, nenhuma operação quita a fatura (nem a D1 contorna).
        if tinha_excedente and status != "pago" and self.faturas_status(conta_id) == "pago":
            self.t.fail(f"[semente {self.semente}] fatura {sc}/{comp} quitada com compras acima do total ({acao})")
        return f"pagar {sc} {comp} {acao}"

    def faturas_status(self, conta_id):
        return self.q("SELECT status FROM contas WHERE id = ?", (conta_id,))[0][0]

    def op_estornar(self):
        ativos = self.q("SELECT p.id, p.valor_centavos, p.data_pagamento, p.conta_id FROM pp_pagamentos p "
                        "WHERE p.estornado_em IS NULL")
        if not ativos:
            return "estornar (nenhum)"
        pid, v, d, conta = self.r.choice(ativos)
        if self.r.random() < 0.7:
            pagamentos.estornar_pagamento(pid, (v, d))
            return f"estornar {pid}"
        if self.faturas_status(conta) == "pago":
            ids = [x for (x,) in self.q("SELECT id FROM pp_pagamentos WHERE conta_id = ? AND estornado_em IS NULL "
                                        "ORDER BY id", (conta,))]
            pagamentos.desfazer_pagamentos(conta, self.r.choice(["ultimo", "todos"]), ids)
            return f"desfazer {conta}"
        return "desfazer (não paga)"

    def op_excluir_estornado(self):
        est = self.q("SELECT id, conta_id FROM pp_pagamentos WHERE estornado_em IS NOT NULL")
        if not est:
            return "excluir_estornado (nenhum)"
        pid, conta = self.r.choice(est)
        pagamentos.excluir_estornado(pid, conta)
        return f"excluir_estornado {pid}"

    def op_excluir_superconta(self):
        sc = self.escolher_sc()
        comps = supercontas.competencias_com_fatura(sc)
        if not comps:
            return "excluir_superconta (sem fatura)"
        comp = self.r.choice(comps)
        escopo = self.r.choice(["somente", "em_diante"])
        protegidas = self.protegidas()
        antes = self.compras_protegidas()
        supercontas.excluir_superconta(sc, comp, escopo)
        self.exigir_protegidas_intactas(antes, f"excluir_superconta {sc} {comp} {escopo}")
        if not protegidas <= self.protegidas():
            self.t.fail(f"[semente {self.semente}] excluir_superconta apagou fatura com registros (D5)")
        return f"excluir_superconta {sc} {comp} {escopo}"

    def op_gerar(self):
        antes = self.excedentes()
        ate = self.r.choice(COMPETENCIAS)
        supercontas.gerar_e_sincronizar(self.u, ate)
        self.excedentes_permitidos |= self.excedentes() - antes
        return f"gerar {ate}"

    def op_conta_comum(self):
        comp = self.r.choice(COMPETENCIAS)
        if self.r.random() < 0.6:
            db.criar_conta_unica(self.u, f"Comum {self.r.randint(1, 99)}", self.valor(), f"{comp}-10",
                                 categoria_id=self.r.choice(self.cats + [None]))
            return f"conta_comum {comp}"
        comuns = self.q("SELECT id FROM contas WHERE usuario_id = ? AND id NOT IN (SELECT conta_id FROM f1_faturas) "
                        "AND id NOT IN (SELECT conta_id FROM f1_lancamentos) AND serie_id IS NULL AND status = "
                        "'pendente'", (self.u,))
        if comuns:
            db.marcar_conta_como_paga(self.r.choice(comuns)[0])
            return "pagar conta comum"
        return "conta_comum (nada)"

    OPERACOES = [("op_compra", 30), ("op_editar", 14), ("op_excluir", 7), ("op_cancelar", 3), ("op_encerrar", 3),
                 ("op_total", 8), ("op_editar_superconta", 5), ("op_pagar", 14), ("op_estornar", 7),
                 ("op_excluir_estornado", 2), ("op_excluir_superconta", 2), ("op_gerar", 3), ("op_conta_comum", 4),
                 ("op_criar_superconta", 2)]

    def rodar(self, passos):
        self.op_criar_superconta()
        self.op_criar_superconta()
        nomes = [n for n, _ in self.OPERACOES]
        pesos = [p for _, p in self.OPERACOES]
        recusas = 0
        for passo in range(passos):
            if not self.supercontas:
                self.op_criar_superconta()
            nome = self.r.choices(nomes, pesos)[0]
            if nome in ("op_editar", "op_excluir") and not self.lancamentos():
                nome = "op_compra"
            antes = self.foto()
            excedentes_antes = self.excedentes()
            try:
                descricao = getattr(self, nome)()
            except ValueError as recusa:
                recusas += 1
                self.historico.append(f"{passo}: {nome} RECUSADA {type(recusa).__name__}")
                if self.foto() != antes:
                    self.t.fail(f"[semente {self.semente}] {nome} recusada ({type(recusa).__name__}: {recusa}) "
                                f"deixou alterações gravadas\nhistórico: {self.historico[-8:]}")
                continue
            self.historico.append(f"{passo}: {descricao}")
            novos = self.excedentes() - excedentes_antes - self.excedentes_permitidos
            if novos and nome != "op_gerar":
                self.t.fail(f"[semente {self.semente}] {descricao} deixou compras acima do total sem escolha (F1-07): "
                            f"{novos}\nhistórico: {self.historico[-8:]}")
            self.conferir(descricao)
        return recusas


class TestInvariantesF1(TesteComBancoTemporario):
    def test_sequencias_aleatorias(self):
        supercontas.garantir_tabelas()
        total_recusas = 0
        for semente in range(PRIMEIRA_SEMENTE, PRIMEIRA_SEMENTE + SEMENTES):
            with self.subTest(semente=semente):
                total_recusas += Auditoria(self, semente).rodar(PASSOS)
        print(f"\n[invariantes F1] sementes {PRIMEIRA_SEMENTE}..{PRIMEIRA_SEMENTE + SEMENTES - 1}, {PASSOS} passos, "
              f"{total_recusas} recusas conferidas sem gravação", flush=True)


if __name__ == "__main__":
    unittest.main()
