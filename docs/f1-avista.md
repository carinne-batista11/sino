# F1 — Superconta À Vista e evolução das agrupadoras

Ambiente isolado `/var/tmp/sino-f1-avista-20261125` (branch `f1-avista`, derivada de `b40723b`,
tag `f1-avista-base`). Não é o Sino oficial: sem remoto, sem publicação, só dados fictícios.

## 1. Decisões aprovadas (25/11/2026)

Os identificadores D01–D10 são desta etapa e não substituem as decisões D1–D7 da F1 original.

| | Decisão |
|---|---|
| D01 | Exclusão: "Somente este mês" apaga os registros da competência e tira a agrupadora de Início naquele mês (registro em `f1_competencias_excluidas`); "Este mês em diante" apaga dali em diante e encerra a permanência (`competencia_final`); excluir compras nunca tira a agrupadora. D5 e restrições de parcelas da F1 preservadas. |
| D02 | Competência vazia: R$ 0,00, status "Sem compras", sem vencimento, sem movimentação nem efeito nos indicadores, com "Adicionar compra"; aparece em Início salvo se excluída. |
| D03 | Categorias padrão exclusivas: Crédito → "Cartão de crédito" (a existente, mesmo ID/ícone/cor); À vista → "Compras à vista" (criada; reaproveitada se já existir). Atribuição automática, protegidas (nome, ícone, cor, exclusão), fora dos seletores e do limite de 30; sem seletor nos formulários das agrupadoras; compras escolhem a própria categoria, herança da M02 preservada. |
| D04 | Supercontas em crédito do banco fictício passam a "Cartão de crédito"; categorias próprias das compras preservadas; sem preservação histórica das herdadas. |
| D05 | Forma de pagamento das compras à vista: Débito, Pix, Dinheiro; obrigatória, Débito inicial. |
| D06 | Data da compra só dentro da competência original e não futura; sem transferência entre competências. |
| D07 | Exclusão de compra à vista: definitiva, recalcula o total, sem estorno; sem compras, R$ 0,00 e "Sem compras". |
| D08 | Navegação normal pelas competências excluídas (R$ 0,00, "Sem compras", "Adicionar compra"); a agrupadora segue ausente de Início nelas até a reativação. |
| D09 | Qualquer novo registro financeiro numa competência excluída a reativa (apaga o registro em `f1_competencias_excluidas`); vale para compras, parcelas e recorrências; sem botão de restauração; parcelas nunca são puladas. |
| D10 | Encerramento ("Este mês em diante"): anteriores preservadas, D5/regras de parcelas e recorrências preservadas, navegação até a última competência ativa, recusa (com mensagem) de lançamentos que ultrapassem a final, sem reabertura automática nem nova regra de cancelamento. |

Fluxo de criação: Nova conta mantida (Conta comum | Superconta); "Superconta" abre Nova superconta
com À vista | Em crédito e Voltar. À vista: nome, competência inicial, descrição; Cancelar, Salvar e
adicionar compra, Salvar superconta. Em crédito: o formulário validado da F1, só com as adaptações
necessárias. Imagens de referência não são especificação.

Comportamento atual confirmado por leitura (25/11): "Este mês em diante" a partir da 9ª parcela de
10, com as faturas 9 e 10 sem registros de pagamento, é permitido; as duas parcelas e suas faturas são
excluídas, a série para na 8ª, as oito anteriores e seus pagamentos ficam intactos (numeração "8 de
10"); a D5 só recusaria se alguma fatura do alcance tivesse registros de pagamento.

## 2. Plano

E0 ambiente isolado → E1 schema v13 → E2 categorias padrão → E3 permanência, exclusões e reativações
→ E4 À Vista (dados) → E5 interfaces e novo fluxo → E6 validação final. Cada etapa só com autorização.

## 3. E0 — ambiente (25/11/2026)

Clone sem hardlinks do protótipo consolidado em `b40723b` (protótipo intocado), branch `f1-avista`,
sem remoto, gancho `pre-push` que recusa envio. Banco fictício copiado (`fb2f0af6…`, v12, 149 contas,
3 supercontas). Sandboxes sem rede, pasta pessoal invisível, `SINO_SERVICO_URL=desativado`.
Ponto de recuperação: `recuperacao/ponto_e0_20261125/` (bundle + banco, SHA256SUMS conferido,
restauração de prova idêntica).

## 4. E1 — schema v13 (25/11/2026)

Migração aditiva v12 → v13 (`db.migrar_schema_v13`), no roteiro da v11/v12: `BEGIN IMMEDIATE`,
recusas antes de qualquer escrita, backup com integrity_check, alterações, `user_version = 13`,
validação (schema, contagens, dados da v12 idênticos, colunas novas como esperado) e COMMIT; qualquer
falha (inclusive interrupção) reverte tudo. Nenhuma tabela é reconstruída.

| Objeto | Definição |
|---|---|
| `f1_supercontas.modalidade` | `TEXT NOT NULL DEFAULT 'credito' CHECK (modalidade IN ('credito', 'avista'))` |
| `f1_supercontas.competencia_inicial` | `TEXT` — obrigatória pela validação (AAAA-MM) |
| `f1_supercontas.competencia_final` | `TEXT` — vazia = ativa; se houver, AAAA-MM posterior à inicial |
| `f1_lancamentos.forma_pagamento` | `TEXT CHECK (forma_pagamento IN ('debito', 'pix', 'dinheiro'))` — só em superconta à vista |
| `categorias.chave` | `TEXT CHECK (chave IN ('cartao_credito', 'compras_avista'))` |
| `idx_categorias_chave` | `UNIQUE (usuario_id, chave) WHERE chave IS NOT NULL` |
| `f1_competencias_excluidas` | `(superconta_id → f1_supercontas, competencia)`, chave primária composta; competência AAAA-MM dentro do período da superconta |
| `f1_modalidade_fixa` | gatilho: a modalidade não muda depois da criação |

- Supercontas existentes: `credito`, ativas, `competencia_inicial` = menor competência conhecida
  (faturas, compras, ocorrências e início das séries). Superconta sem nenhuma delas: migração recusada
  (não inferível; nada é presumido nem apagado).
- Banco novo: nasce v13 com o mesmo DDL que a migração grava (`_aplicar_v13`).
- Validação por versão: num banco v13, as tabelas da v12 são conferidas com o DDL que o
  `ALTER TABLE` grava e `categorias.chave` é aceita (só com user_version ≥ 13).
- Adaptações mínimas fora do schema: `criar_superconta` grava a competência inicial (a da primeira
  fatura); `excluir_superconta` e `excluir_usuario` apagam as competências excluídas antes da
  superconta (exclusão explícita, sem cascata). Nenhuma regra de negócio nova.
- Nesta etapa `chave`, `forma_pagamento`, `competencia_final` e `f1_competencias_excluidas` ficam
  vazias; as regras que as usam são da E2–E5.

Testes: `tests/test_f1_avista_v13.py` (28) + testes de versão atualizados para a v13, no mesmo padrão da
introdução da v12. Evidências: `provas/e1_20261125/` e `logs/` do ambiente; relatório em
`notas/RELATORIO_E1.md`.

### Ressalvas para as próximas etapas

1. Competências apagadas por "Somente este mês" antes da v13 não têm registro (não são inferíveis);
   com a permanência (E3), aparecerão como meses vazios. Só dados fictícios (o banco pessoal não tem
   supercontas).
2. A validação ainda não exige "nenhuma fatura antes da competência inicial": o código atual da F1
   permite lançar antes dela; a E3 limita a navegação e acrescenta a regra.
3. Categorias padrão (marcação da "Cartão de crédito" existente e criação da "Compras à vista") são da
   E2, por rotina idempotente, sem nova versão de schema.
4. Ensaio da cadeia v11 → v12 → v13 sobre cópia do banco pessoal: não feito (E1 autorizou só bases de
   teste); recomendado antes de qualquer integração.
5. A integração local anterior (`2a33390`) ficou desatualizada em relação a esta etapa.
