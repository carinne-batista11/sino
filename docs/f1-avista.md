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

### Ressalvas para as próximas etapas (E1; aceitas em 25/11, ficam registradas)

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

## 5. E2 — categorias padrão e proteções (25/11/2026)

Implementa D03 e D04 sem nova versão de schema (usa `categorias.chave` da v13).

**Regras implementadas** (`database/db.py`, bloco "E2"):
- **Catálogo:** `CATEGORIAS_PADRAO` — `cartao_credito` = "Cartão de crédito" 💳 `#A990D8` (a do catálogo
  pré-criado); `compras_avista` = "Compras à vista" 💵 `#1976D2`. A cor é a preferida; se outra categoria do
  usuário já a usa, vale a primeira livre da paleta (sem cor livre: sem cor gravada, os gráficos atribuem uma).
- **Reaproveitamento:** a existente com o nome (ignorando maiúsculas e espaços, não acentos) é marcada, com o
  mesmo id, ícone e cor; havendo duplicadas, a de menor id (as outras seguem comuns, sem mescla). Vale mesmo sem
  superconta (o nome passa a ser reservado e a categoria, protegida).
- **Criação:** só quando falta e uma superconta da modalidade precisa dela. No cadastro, a "Cartão de crédito" do
  catálogo já nasce marcada; a "Compras à vista" não é criada para quem não tem superconta à vista (o catálogo
  continua com 16).
- **Atribuição automática:** `criar_superconta` grava a categoria da modalidade (crédito, nesta etapa); a rotina
  corrige qualquer superconta com outra categoria ou sem nenhuma (D04).
- **Rotina idempotente:** `db.garantir_categorias_padrao()`, para todos os usuários, numa transação
  (`BEGIN IMMEDIATE`; falha desfaz tudo), chamada pelo app logo depois de `preparar_banco()`. Sem nada a fazer,
  não grava nada (o arquivo não muda). Exige a v13.
- **Proteção:** `editar_categoria` e `excluir_categoria` recusam as padrão (`CategoriaProtegidaError`), inclusive
  nome, ícone e cor. A exclusão da conta do usuário apaga todas as categorias dele, inclusive as padrão.
- **Nomes reservados:** criar ou renomear para "Cartão de crédito" ou "Compras à vista" (maiúsculas e espaços
  ignorados) é recusado (`NomeReservadoError`); uma duplicada legada pode manter o próprio nome.
- **Limite de 30:** conta só as personalizáveis (`contar_categorias_personalizaveis`).
- **`listar_categorias`:** cada item ganhou `padrao` (bool). As padrão continuam listadas para gráficos, Início e
  Detalhes.
- **Supercontas:** `criar_superconta(..., *, descricao=None)` e `editar_superconta(..., *, descricao=None,
  total=None, data_vencimento=None)`: o parâmetro de categoria saiu (chamá-lo é erro), e a categoria não se edita.
  Herança da M02 (dinâmica, sem gravar na compra) inalterada.

**Interface** (`backend/main.py`), só o necessário:
- seletores de categoria (Nova conta, Editar conta, Adicionar e Editar compra) sem as padrão; a que já está na
  conta ou compra em edição continua na lista (associação preservada);
- Nova conta → Superconta e Editar superconta: sem o seletor de categoria (o Detalhamento ocupa a linha);
  mensagem de alteração "Nome e descrição valem para todas as faturas";
- tela Categorias: as padrão aparecem sem "+", editar e excluir, com um cadeado ("Categoria padrão das
  supercontas: não pode ser editada nem excluída");
- limite de 30 na interface conta só as personalizáveis; o diálogo de categoria mostra a mensagem de nome reservado;
- inicialização: `garantir_categorias_padrao()` depois de `preparar_banco()` (falha = tela de erro, como a migração).

**Banco fictício:** "Cartão de crédito" (id 7) marcada; "teste D4" passou de Esportes para Cartão de crédito;
compras com categoria própria (3) e contas comuns inalteradas; 7 compras sem categoria própria seguem herdando
(agora "Cartão de crédito"). Única fatia alterada: 11/2026, R$ 100,00 de Esportes para Cartão de crédito; totais
iguais em todos os meses. Segunda inicialização sem gravação. SHA `9250228d…`.

**Testes:** `tests/test_f1_avista_e2_categorias.py` (39) e os testes que dependiam da categoria escolhida ou de
"Sem categoria" para supercontas, atualizados para a regra nova (lista em `notas/RELATORIO_E2.md`).

### Ressalvas da E2

1. **Paleta e limite — resolvida em 26/11/2026 (alternativa C aprovada):** a paleta passou de 30 para 32
   cores. As 30 anteriores ficam, com os mesmos valores e a mesma ordem entre si; entram fúcsia `#E040FB`
   (depois do lilás) e marrom `#795548` (entre os laranjas), escolhidas pela distância perceptual às demais e
   ao cinza de "Sem categoria" e pelo contraste do texto (6,3:1 e 6,55:1). O limite continua 30
   personalizáveis, sem as 2 padrão; as cores continuam distintas por usuário; cores e vínculos existentes não
   mudam (nada é gravado no banco). Antes, a 30ª personalizável não tinha cor livre (a tela recusava com "cor
   em uso"); agora as 30 + 2 recebem cores distintas da paleta. As novas cores podem ser revistas na sua
   conferência visual. As categorias padrão continuam protegidas.
2. **Nova conta aberta pelo "+" de uma categoria:** a opção Superconta continua visível (a superconta ignora a
   categoria pré-selecionada e recebe a "Cartão de crédito"). Esconder a opção fica para o novo fluxo da E5.
3. **Conferência visual** da tela Categorias (cadeado) e dos formulários sem seletor: feita por testes de
   interface (página simulada); a verificação na interface real fica para a sua validação ou para a E6.
4. **Banco pessoal:** já tem "Cartão de crédito" (id 7, sem uso); com a E2 integrada ela seria marcada na
   primeira inicialização. Nada foi feito nele.

## 6. E3 — permanência, exclusões e reativações (26/11/2026)

Feita sob a autorização de continuidade autônoma de 26/11. Sem nova versão de schema (usa
`competencia_inicial`, `competencia_final` e `f1_competencias_excluidas` da v13).

**Regras implementadas** (`database/supercontas.py`, bloco "E3"):
- **Período:** a superconta existe de `competencia_inicial` até antes de `competencia_final` (vazia = sem
  fim), menos as competências excluídas. `periodo_da_superconta`, `situacao_da_competencia`
  ("antes_do_inicio", "ativa", "excluida", "encerrada").
- **Permanência (D02):** `linhas_sem_fatura(usuario, competência)` monta na hora as linhas das supercontas
  ativas e sem fatura no mês: R$ 0,00, status "sem_compras", sem vencimento exibido. Nada é gravado; nada
  entra em totais, indicadores, "próximas", "em atraso" nem gráficos. `obter_fatura` de um mês sem fatura tem
  status "sem_compras" (nunca pendente/atrasado).
- **"Somente este mês" (D01):** apaga os registros do mês (D5 e C3 como antes), grava a competência em
  `f1_competencias_excluidas` e tira a superconta de Início nesse mês. Vale também para mês vazio. Repetir não
  muda nada. A superconta nunca some por ficar vazia (a autoexclusão saiu).
- **Reativação (D09):** em `_sincronizar`, toda competência que volta a ter fatura (qualquer compra, parcela,
  ocorrência gerada ou total informado) sai de `f1_competencias_excluidas`.
- **"Este mês em diante" (D01/D10):** apaga dali em diante (D5 como antes), interrompe as séries do alcance e
  limita o término de TODAS as séries da superconta ao mês anterior, grava `competencia_final` e apaga as
  marcas de exclusão a partir dele. A partir da competência inicial, a superconta sai inteira.
- **Encerramento (D10):** compras, parcelas, recorrências (sem término ou com término além) e total
  informado a partir da competência final são recusados (`ForaDoPeriodoError`, com o mês limite na mensagem);
  a prévia (`planejar_compra`) recusa igual. Exclusão fora do período também.
- **Validação:** `_dados_v13_invalidos` passa a acusar fatura fora do período (ressalva 2 da E1).

**Interface** (`backend/main.py`):
- Início: as linhas "Sem compras" entram só na lista do mês, depois do cálculo dos totais; sem os botões de
  pagamento e de edição; o toque abre os Detalhes do mês. Mês excluído: a superconta não aparece.
- Detalhes: navegação limitada ao período (setas desativadas na competência inicial e na última ativa); mês
  sem fatura (ou excluído) mostra "Sem compras", R$ 0,00, Categoria, Descrição, "Nenhuma compra em …",
  Adicionar compra e Excluir (sem vencimento, pagamentos nem Editar); no mês excluído, um aviso explica que a
  superconta não aparece em Início até um novo registro. O "Não há fatura … Ir para …" saiu.
- Diálogo de exclusão: explica que "Somente este mês" tira a superconta de Início no mês e que "Este mês em
  diante" a encerra (ou a exclui inteira, a partir da competência inicial).

**Banco fictício:** nenhuma alteração necessária; validação OK; as 3 supercontas começam em 2026-11, sem
encerramento; "teste D4" passa a aparecer como "Sem compras" nos meses sem fatura
(`provas/e3_20261126/conferencia_ficticio.json`).

### Decisões complementares da E3 (autônomas; para sua validação)

| # | Contradição ou lacuna | Alternativas | Adotada e por quê | Impacto |
|---|---|---|---|---|
| E3-1 | Ressalva 2 da E1 previa recusar lançamentos antes da competência inicial, mas a F1 sempre permitiu compras e parcelas anteriores à primeira fatura (17 testes dependem disso). | (a) recusar; (b) recuar a inicial. | (b) em crédito: um registro anterior recua a inicial (a mesma regra da migração: a primeira competência conhecida). Na À Vista, recusa (a inicial é escolhida e a compra fica no mês, D06). | Nenhum comportamento da F1 perdido; a navegação começa no registro mais antigo. |
| E3-2 | D02 não diz se as linhas "Sem compras" entram em Ver status, próximas e em atraso. | incluir ou não. | Só na lista "Suas contas" de Início: as outras listas são de status/vencimento, e o mês vazio não tem nenhum. | Totais e alertas intactos. |
| E3-3 | Editar superconta depende de uma fatura (total e vencimento do mês). | oferecer Editar no mês vazio ou não. | Não oferecer no mês vazio de crédito; nome e descrição se editam num mês com fatura. (Na À Vista, E5 trata.) | Menos ações no mês vazio. |
| E3-4 | D09 + geração sob demanda: um mês excluído além do horizonte gerado de uma recorrência sem término volta a ter a ocorrência quando a navegação chega lá. | impedir a geração ou reativar. | Reativar: D09 diz que recorrências reativam e que parcelas/ocorrências nunca são puladas. | O mês volta a aparecer com a ocorrência. |
| E3-5 | D10 exige recusar lançamentos além da final, mas séries sem ocorrência no alcance continuariam gerando. | limitar só as do alcance ou todas. | Todas as séries da superconta passam a terminar no mês anterior ao encerramento. | A geração nunca passa do encerramento. |

**Verificado nesta etapa:** o cenário "8 de 10 pagas, 'Este mês em diante' a partir da 9ª" (confirmado em
25/11) — permitido, 9ª e 10ª excluídas, pagamentos intactos, numeração original "8 de 10" nos Detalhes.

**Testes:** `tests/test_f1_avista_e3_permanencia.py` (28) e 5 testes atualizados para a regra nova (lista em
`notas/RELATORIO_E3.md`).

## 7. E4 — Superconta À Vista: camada de dados (26/11/2026)

`database/supercontas.py` (bloco "E4") e `database/db.py`:
- `criar_superconta_avista(usuario, nome, competência inicial, *, descricao)`: modalidade `avista`, dia técnico
  31 (último dia do mês; só para competência e ordem, nunca exibido), categoria "Compras à vista" (criada ou
  reaproveitada, D03). Nenhuma fatura até a primeira compra (mês "Sem compras", E3).
- `adicionar_compra_avista(sc, competência, nome, valor, data, forma, categoria, descrição)` e
  `editar_compra_avista(conta, ...)`: data obrigatória, dentro da competência e nunca futura (D06); forma de
  pagamento obrigatória entre Débito, Pix e Dinheiro (D05; `FORMA_PAGAMENTO_INICIAL = "debito"` para a tela);
  categoria própria opcional (sem ela, herda "Compras à vista", M02). Uma transação cada.
- Fatura do mês: total = soma das compras (estimativa); `_sincronizar` a deixa `pago`, com a data da compra
  mais recente, SEM nenhum registro em `pp_pagamentos` (P09: a D5 nunca a protege). As compras também nascem
  `pago` (data = data da compra).
- Excluir compra: `excluir_lancamento` de sempre (definitiva, recalcula, sem estorno, D07); sem compras, o mês
  volta a "Sem compras".
- Recusas na camada de dados (`OperacaoNaoDisponivelNaAvistaError`): pagamento parcial e "Marcar como paga"
  da fatura, total informado, voltar à estimativa, não detalhado, compras de crédito (única, parcelada,
  recorrente, detalhar, despesa não detalhada), prévia de crédito, total e vencimento em Editar superconta,
  edição de crédito de uma compra à vista. Em `db.py` (`OperacaoDaAvistaError`): "Marcar como pendente"
  (desfazer pagamento) e editar a data de pagamento da fatura ou das compras à vista. O pagamento parcial
  genérico já recusa (conta paga).
- Editar superconta à vista: só nome e descrição. Exclusão da agrupadora: as regras da E3 (nunca protegida
  pela D5, porque não há registros de pagamento). Antes da competência inicial: recusado (não recua).

### Decisões complementares da E4 (autônomas; para sua validação)

| # | Questão | Adotada | Motivo e impacto |
|---|---|---|---|
| E4-1 | `_validar_data_da_compra` usava `date.today()` do módulo; o resto de `supercontas` usa `db.date.today()`. | Uniformizado em `db.date.today()`. | Mesmo relógio em todo o módulo (em produção, idêntico). Um teste antigo que misturava os dois relógios foi ajustado (`test_f1_etapa1b`). |
| E4-2 | As compras à vista ficam com qual status? | `pago`, com a data da compra. | Coerência: "compras já pagas". Não entram em totais (a F1 só soma a fatura). |
| E4-3 | Vencimento técnico. | Dia 31 (último dia do mês), nunca exibido. | Como no diagnóstico de 25/11; a linha de Início fica no fim do mês. |

## 8. E5 — interfaces e novo fluxo de criação (26/11/2026)

`backend/main.py` (+ 3 papéis de cor em `backend/cores.py`). Referências: `supercontaavistaecredito.png`,
`prototipo_detalhes_avista.png`, `prototipo_adicionaravista.png` (as regras prevaleceram sobre as imagens).

- **Nova conta → "Superconta" → Nova superconta** (mesma tela, outro estado): título "Nova superconta", Voltar
  (de volta à Nova conta), "Modalidade da superconta" com os cartões **À vista** (já escolhida) | **Em
  crédito**. À vista: faixa explicativa, Nome, Competência inicial (Mês e Ano; padrão: o mês aberto em Início;
  empilhados abaixo de 420 px), Descrição; Cancelar, Salvar e adicionar compra, Salvar superconta. Em crédito:
  o formulário validado da F1, sem mudança. Aberta pelo "+" de uma categoria, a Nova conta só oferece Conta
  comum (ressalva 2 da E2).
- **Detalhes à vista:** avatar e nome com o selo "À vista", "Superconta • Despesas já pagas"; navegação por mês
  ("Novembro de 2026"), limitada ao período (E3); "Pago" (ou "Sem compras"); Total das compras, Quantidade de
  compras, Categoria ("Compras à vista"), Descrição; Compras relacionadas com Nome, Data, Forma de pagamento
  (chip), Categoria (chip; herdada com dica), Valor e Ações (editar, excluir) — tabela a partir de 960 px,
  compacta abaixo; Adicionar compra (num mês que ainda não começou, uma orientação no lugar, D06); Editar e
  Excluir. Sem vencimento, pagamentos, "não detalhado" ou "Detalhar compra".
- **Adicionar/Editar compra à vista:** faixa com a superconta, o mês, as compras do mês e o total; Nome (0/30),
  Valor, Categoria (opcional, sem as padrão; o "i" explica a herança), Data da compra (calendário só do dia 1
  do mês até o menor entre o fim do mês e hoje; abre em hoje ou no último dia possível), Forma de pagamento
  (Débito, Pix, Dinheiro; Débito escolhido), Descrição (0/250); Cancelar e Salvar.
- **Editar superconta à vista:** só nome e descrição, com uma nota.
- **Excluir compra à vista:** confirmação com nome, valor e data; "definitiva… não há estorno" (D07).
- **Início:** a linha à vista mostra "Pago", "Compras à vista · Superconta à vista", só o lápis (o espaço do
  botão de pagamento fica reservado, para os valores ficarem alinhados); as linhas "Sem compras" também
  reservam o espaço dos botões, sem o traço divisor.
- **Exclusão da agrupadora à vista:** o diálogo fala em compras e meses (não em faturas).

### Decisões complementares da E5 (autônomas; para sua validação)

| # | Questão | Adotada | Motivo |
|---|---|---|---|
| E5-1 | Nova superconta como tela separada ou estado da Nova conta. | Estado da mesma tela (título, Voltar e cartões trocados). | O formulário de crédito validado fica exatamente o mesmo código; o comportamento visível é o do fluxo aprovado. |
| E5-2 | Forma de pagamento: chips ou lista. | Lista (Dropdown), como na referência de Adicionar compra; chips coloridos só na lista de compras. | Fidelidade à referência; mesmo componente dos outros seletores. |
| E5-3 | Cores dos chips de forma de pagamento. | Débito verde `#43A047`, Pix roxo `#7E57C2`, Dinheiro amarelo `#FBC02D` (cores da paleta), novos papéis `forma_*` em `cores.py`. | Regra do projeto: nenhuma cor fixa em `main.py`. Revisáveis na conferência visual. |
| E5-4 | Adicionar compra num mês futuro. | Botão substituído por "Compras à vista são registradas a partir do dia da compra." | D06: não há data válida num mês que não começou. |
| E5-5 | Data inicial do formulário. | Hoje (no mês atual) ou o último dia do mês (mês passado). | Menos toques no caso comum. |

## 9. E6 — validação final (26/11/2026)

- **Suíte completa:** 2.827 OK em 2.258 s sobre `f1-avista-e5` (`logs/suite_final_20261126.txt`). Evolução:
  E1 2.720 → E2 2.759 → paleta 2.762 → E3 2.790 → E4 2.810 → E5/E6 2.827. Nenhum teste removido ou
  desativado; os ajustados têm a justificativa no próprio teste e nos relatórios de cada etapa.
- **App real** (Xephyr, banco descartável): 20 capturas em claro/escuro e 1000/380/320 px, fluxo real de criar
  a superconta à vista e adicionar compra conferido no banco; cinco defeitos visuais encontrados e corrigidos
  (`provas/e6_20261126/CAPTURAS.md`).
- **Banco fictício do ambiente** (com o código final, numa cópia): validação OK, integridade OK, 0 violações de
  FK, rotina das categorias sem gravação, gráfico = total do mês em todos os meses conferidos
  (`provas/e6_20261126/conferencia_ficticio_final.json`). SHA `9250228d…` (o mesmo da E2: E3–E5 não exigiram
  alteração de dados).
- **Pontos de recuperação:** E0, E1, E2, paleta, E3, E4 e o final — todos com SHA256SUMS conferido.

## 10. Ajustes da conferência manual — AV01 a AV05 (27/11/2026)

Autorizados pela autora em 27/11/2026, só no ambiente isolado, depois da conferência visual e funcional do
protótipo. Base: `f1-avista-final` (`dae495d`). Checkpoint de partida: `recuperacao/checkpoint_pre_av_20261127/`
(bundle + banco fictício com os dados da conferência, SHA `168c6e74…`).

| # | Ajuste | Implementação |
|---|---|---|
| AV01 | Nome, Mês e Ano alinhados na criação à vista | O rótulo "Competência inicial", que descia Mês e Ano, passou para os campos ("Mês inicial", "Ano inicial", com a dica "Competência inicial da superconta"). Grade 6 : 3 : 3 a partir de 768 px; abaixo, Nome na linha toda e Mês : Ano 7 : 5; abaixo de 420 px, Mês e Ano empilhados (decisão da E6 mantida), também ao redimensionar. Mesmo estilo e altura dos campos. |
| AV02 | Categorias padrão permanentes e ordem fixa | `_garantir_categorias_padrao_no_cursor` cria/marca as duas sempre (antes: "Compras à vista" só com superconta à vista). Cadastro: as 16 do catálogo + "Compras à vista". Usuários existentes: a rotina de inicialização cria a que falta (idempotente; sem nada a fazer, não grava). Reaproveitamento, proteções, nomes reservados, limite de 30 personalizáveis, paleta de 32 e cores distintas: sem mudança. Tela Categorias: `db.ordenar_categorias_da_tela` — "Cartão de crédito", "Compras à vista" e as demais em ordem alfabética. |
| AV03 | Categoria automática visível na criação | `f1_campo_categoria_fixa`: campo somente leitura no padrão dos demais (nome, ícone da categoria, cadeado, dica), sem seletor. À vista: linha própria depois de Nome/Mês/Ano. Em crédito: ao lado do Detalhamento (a posição de antes da E2). Troca ao alternar a modalidade. |
| AV04 | Toque na compra à vista abre a edição | A linha da compra recebe o mesmo `on_click` da lista em crédito (Editar compra, que também mostra a descrição). Lápis mantido; lixeira independente (o toque nos botões não chega à linha — conferido com cliques reais). |
| AV05 | Edição da Superconta À Vista no padrão do crédito | `f1_editar_informacoes_gerais` (substitui `f1_editar_superconta_avista`): Nome e Descrição na largura toda com contador e lápis; Categoria fixa (cadeado) ao lado de Compras relacionadas (resumo + seta para gerenciar); "Resumo da competência" no painel verde-claro (quantidade e total, com a nota que antes ficava no aviso amarelo); rodapé Cancelar, Gerenciar compras, Salvar alterações — cinza e desabilitado até haver alteração válida, como no crédito; "Alteração salva" ao salvar. Sem vencimento, total manual, saldo, parcelas, recorrência, não detalhadas ou pagamentos. A edição em crédito também ganhou a Categoria fixa. |
| E3-3 | Editar no mês vazio em crédito (revista) | Os Detalhes do mês sem fatura passam a ter Editar, que abre a mesma tela de informações gerais (só nome e descrição). `editar_superconta` sem total e vencimento: nenhuma fatura é criada, nenhum valor, vencimento, status ou pagamento muda (o nome das faturas já existentes acompanha o da superconta, como sempre). |

### Decisões complementares (para validação da autora)

| # | Questão | Adotada | Motivo e impacto |
|---|---|---|---|
| AV-1 | Onde fica a informação "Competência inicial" | Nos rótulos ("Mês inicial", "Ano inicial") e na dica dos campos. | Era o rótulo de cima que desalinhava a linha. Os testes passaram a procurar os novos rótulos. |
| AV-2 | Ordem "alfabética" da tela Categorias | Sem distinguir maiúsculas nem acentos ("Água" junto de "Animais"). | O `ORDER BY nome` do banco é binário (acentuadas e minúsculas iam para o fim). Só a tela Categorias usa a nova ordem; seletores e gráficos ficam como estavam. |
| AV-3 | Posição da Categoria na criação | À vista: linha própria (largura toda); crédito: ao lado do Detalhamento. | Sem meia coluna vazia; em crédito é o lugar que a categoria ocupava antes da E2. |
| AV-4 | Acesso às compras na edição | Campo "Compras relacionadas" (como o "Detalhamento da fatura" do crédito) com seta, e "Gerenciar compras" no rodapé. | Mesmo padrão do crédito; os dois levam aos Detalhes, onde as compras são geridas. |
| AV-5 | Depois de salvar a edição à vista | Diálogo "Alteração salva" (como no crédito) e volta aos Detalhes. | Antes, voltava direto. Consistência entre as modalidades. |
| AV-6 | Ícone da categoria no campo fixo | O avatar da categoria (o mesmo de Início/Detalhes), 26 px, no lugar do ícone do campo. | "Nome e ícone da categoria" com a identidade visual já usada no Sino. |

### Contradições encontradas e soluções

1. **AV02 × E2/D03** ("criação só quando falta e uma superconta da modalidade precisa"): substituída
   expressamente pela autora. Testes da regra antiga atualizados para a nova (lista no relatório), sem remover
   nenhuma verificação; o teste de cores da 30ª personalizável passou de 2 para 1 cor livre (32 − 29 − 2).
2. **AV05/E3-3 × E3-3 original** (sem Editar no mês vazio de crédito): revista conforme o pedido; a edição do
   mês vazio só grava nome e descrição.
3. **Nota "Nome e descrição valem para todas as faturas"**: na À Vista diz "todas as competências" (não há fatura).

### Verificação delegada — Superconta em Crédito (6.1 a 6.3)

- 6.1 formulário de criação em crédito: campos, alternância, categoria automática, botões e regras de criação
  conferidos (testes e capturas `av03_*`).
- 6.2 competência vazia: superconta de teste num banco DESCARTÁVEL (`provas/av_20261127/bancos/`), com parcelada 2x
  e mensal até dez/2026: jan/2027 e fev/2027 vazios (R$ 0,00, "Sem compras", sem compras herdadas, sem vencimento,
  saldo, atraso ou pagamento; fora de "em atraso"), compra adicionada em jan/2027 cria só a fatura de jan (nov e
  dez intactos), fevereiro continua vazio; exclusão do mês vazio com o diálogo de "0 faturas e 0 lançamentos";
  pagamento em mês vazio recusado (teste). Capturas `s62_*`.
- 6.3: ver E3-3 acima (capturas `e33_*`).

Testes: `tests/test_f1_avista_av_ajustes.py` (32). Capturas: `provas/av_20261127/CAPTURAS.md`.

## 11. Encerramento das Supercontas — AV01 final (27/11/2026)

**Aprovações registradas** (autora, 27/11/2026, depois da conferência manual): as funcionalidades das Supercontas
em Crédito e À Vista são satisfatórias; AV02, AV03, AV04 e AV05 aprovados; decisões AV-1 a AV-6 e a E3-3 revista
aprovadas, com a ressalva de que a organização dos campos da criação à vista passa a ser a do AV01 final abaixo
(prevalece sobre a linha Nome | Mês | Ano e sobre a AV-3 na modalidade à vista). Todas as regras funcionais
ficam como estavam. Checkpoint de partida: `recuperacao/checkpoint_pre_gr_20261127/` (bundle + banco da
conferência com os registros feitos até 23:12, SHA `25e35714…`).

| # | Ajuste | Implementação |
|---|---|---|
| AV01 final | Criação à vista em grade simétrica 2 × 2 | Nome da superconta \| Categoria, Mês inicial \| Ano inicial, as quatro células com a mesma coluna (`{"xs": 12, "md": 6}`), espaçamento de 12 px nos dois sentidos, a mesma altura (mesmo padrão de campo, sem altura própria) e o texto começando na mesma coluna: Mês e Ano ganharam ícone à esquerda (calendário), e a caixa do avatar da Categoria passou de 44 para 40 px (o texto ficava 4 px à direita). Descrição abaixo, na largura toda. Abaixo de 768 px, um campo por linha na mesma ordem (como os pares da Superconta em Crédito); vale também ao redimensionar. Faixa informativa, modalidades, cabeçalho e botões sem mudança. Categoria continua somente leitura, com ícone e cadeado. |

### Decisões complementares (AV01 final)

| # | Questão | Adotada | Motivo e impacto |
|---|---|---|---|
| AF-1 | Ícones de Mês e Ano | Calendário do mês e evento (20 px, cor secundária), como os ícones dos demais campos. | Sem eles o texto de Mês/Ano começava mais à esquerda que o de Nome/Categoria; com eles, as duas colunas ficam alinhadas. |
| AF-2 | Janelas entre 420 e 768 px | Um campo por linha (antes: Mês \| Ano 7 : 5 embaixo do Nome). | Mantém a simetria (nenhuma linha com campos de larguras diferentes) e segue o ponto de quebra dos pares da Superconta em Crédito. A regra antiga dos 420 px deixou de ser necessária. |
| AF-3 | Caixa do avatar da Categoria | 40 px (era 44) — também na edição, onde o campo é o mesmo. | Alinhamento do texto com os campos de ícone comum, medido na captura (x = 550 nas duas colunas). |

Testes: `test_av01_grade_simetrica_dois_por_dois` e `test_av01_responsivo` (substituem os dois do AV01 anterior,
cuja disposição a autora trocou). Capturas: `provas/refino_20261127/capturas/A*`.

**Encerramento:** Supercontas encerradas no protótipo isolado (commit e tag `f1-avista-supercontas-final`,
checkpoint `recuperacao/checkpoint_supercontas_final_20261127/`). Integração, migração e publicação continuam
dependendo de autorização expressa.

## 12. Refinamento da tela Gráfico — GR01 a GR04 (27/11/2026)

Autorizado pela autora em 27/11/2026, só no ambiente isolado, depois do encerramento das Supercontas
(`f1-avista-supercontas-final`). Só apresentação e interação: nenhuma consulta, regra ou cálculo mudou
(`database/` sem nenhuma linha alterada; a tela usa as mesmas `resumo_do_periodo`, `gastos_por_categoria`,
`pendentes_por_categoria`, `distribuicao_por_categoria`, `texto_valor_do_periodo` e `formatar_moeda`).

Ordem da tela: cabeçalho e período; resumo verde; **Gastos por categoria**; **Evolução dos gastos**;
comparação com o período anterior; navegação inferior.

| # | Ajuste | Implementação |
|---|---|---|
| GR01 | Painel único "Gastos por categoria" | Rosca à esquerda (total no centro) e lista comparativa à direita, com TODAS as categorias do período: ícone (cor de exibição + emoji cadastrados), nome inteiro (quebra linha, nunca cortado), valor, percentual sobre o TOTAL do período e barra horizontal (`ProgressBar`) na cor da categoria, na escala comum (`fracao_da_barra`: o maior valor = barra cheia). Ordem de RF22 (maior para menor; "Sem categoria" sempre por último, cinza). Uma fatia por categoria com valor, na mesma ordem e cor das linhas. Saem o "Comparativo por categoria" (5.48), a legenda compacta ("Outras (N)") e o diálogo "Ver todas as categorias". Cartão estreito (< 340 px internos): ícone e nome; valor e percentual; barra na largura toda (a mesma trilha em todas as linhas). |
| GR02 | Evolução logo abaixo, em largura total | Os dois cartões não ficam mais lado a lado. Mesmo gráfico, períodos, cores, destaque e rótulos; com espaço (≥ 700 px internos), colunas de 56 px e área de 260 px (antes 46 e 230). |
| GR03 | Dica das fatias | `PieChart.on_event` (recurso nativo do flet-charts 0.86.5; nenhuma dependência nova): passar o mouse (ou tocar) numa fatia mostra cor, nome, valor e percentual perto do ponteiro; trocar de fatia atualiza; furo central, fora das fatias ou sair da rosca esconde. A dica fica numa camada por cima da rosca e da lista, dentro de `TransparentPointer` (não intercepta o mouse), posicionada por `posicao_da_dica`: à direita/abaixo do cursor, senão à esquerda, senão abaixo/acima — sempre dentro do cartão (logo, da janela) e nunca sob o ponteiro. Temas claro e escuro (fundo de diálogo, texto principal, contraste verificado). |
| GR04 | Rolagem independente da lista | Lista numa `Column` com `ft.Scrollbar(thumb_visibility=True, interactive=True)`: barra sempre visível à direita quando há excedente, arrastável, roda do mouse e toque. Área de 344 px (cerca de 7 categorias no largo, 4 no estreito); com menos linhas, altura natural (`altura_da_lista_de_categorias`). A rosca fica fora da rolagem, parada e centrada na vertical da área (medido: centros em y = 554,5 nas duas). Todas as categorias acessíveis, sem limite. A rolagem geral da tela continua. |

### Decisões complementares (para validação da autora)

| # | Questão | Adotada | Motivo e impacto |
|---|---|---|---|
| GR-1 | "Outras" na rosca | Removido: uma fatia por categoria. | A dica identifica cada fatia; com "Outras", fatia e linha não corresponderiam. A função `legenda_compacta` (e seus testes) ficou no código, sem uso pela tela, até a limpeza da §13. |
| GR-2 | "Ver todas as categorias" | Removido. | A lista rolável já mostra todas; o diálogo seria redundante. |
| GR-3 | "Sem categoria" na ordem | Sempre por último (RF22), mesmo que o valor seja maior que o de outras. | "Preservar a apresentação do agrupamento Sem categoria"; é a regra vigente desde a 5.25. |
| GR-4 | Percentual muito pequeno | "< 0,1%" quando o valor existe mas arredondaria para 0% (`percentual_da_categoria`); categoria só com pendentes: "—" e barra vazia (como antes). | "0%" sugeria gasto nulo. Demais percentuais com o formato de sempre (5.28). |
| GR-5 | Contorno das barras | Sem contorno (as colunas do comparativo tinham, F8). | Valor e percentual estão sempre em texto ao lado (contraste 4,5:1 verificado pela varredura), como nas fatias da rosca; a barra é complemento visual. Reversível: o contorno pode voltar se preferir. |
| GR-6 | Rolagem encadeada | Com o cursor sobre a lista, a roda rola a lista; ao chegar ao início/fim, a roda passa a rolar a tela (comportamento padrão do Flutter/navegadores). Sobre a rosca ou fora da lista, rola a tela. | Evita "prender" a tela; nenhum conflito observado (capturas B05/B06). |
| GR-7 | Acesso por teclado | Os rótulos-botão do comparativo (foco pelo Tab e aviso) saíram com ele; nome, valor e percentual de cada categoria agora são texto da lista (leitores de tela). A dica é de mouse/toque. | A informação da dica está toda na lista. |
| GR-8 | Total no centro da rosca pequena | Fonte 14 (em vez de 16) quando a rosca tem menos de 220 px (janelas estreitas). | O total não encostava mais na borda do furo a 320 px. |
| GR-9 | Altura da área | 344 px. | Equilíbrio entre a rosca (240 px) e a lista na janela de 1000 px; ajustável. |

### Limitações técnicas

- O `PieChart` do flet-charts não tem dica própria; a dica é um controle do Sino posicionado pelas coordenadas do
  evento. Sua altura é estimada pelo tamanho do nome (`altura_estimada_da_dica`); com nomes de três linhas, a
  posição pode ficar alguns pixels acima/abaixo do ideal (continua dentro do cartão).
- A posição da rosca na camada da dica usa a medição real da camada (`on_size_change`); antes da primeira medição,
  usa a área da rosca.

### Testes

- `tests/test_grafico.py`: 13 testes novos (GR01–GR04, funções puras, posição da dica em grade de centenas de cursores) e
  4 reescritos (legenda larga/estreita, valores extremos, evolução). **Removidos com o painel eliminado (27):**
  os testes de tela do "Comparativo por categoria" (colunas, rótulos-botão, aviso, medição invisível, largura por
  categoria, rolagem horizontal híbrida e foco). O que continua valendo deles foi reescrito sobre a lista
  (dados/ordem/cores da rosca, totais do mês e do ano, escala comum, sumiço sem contas, muitas categorias, nomes
  longos, valores extremos). As funções puras do comparativo e seus 23 testes (`test_comparativo_categoria.py`)
  ficam intactos (até a limpeza da §13: 11 deles são da base comum `distribuicao_por_categoria` e continuam).
- Atualizados: `test_613_telas_e2_e4_prototipo.py` (disposição, lista completa no lugar de "Outras"/"Ver todas",
  estreito), `test_legibilidade_temas.py` (dica da fatia nas vistas e com contraste verificado; nenhuma subárvore
  ignorada), `test_legibilidade_rnf09.py` (linhas da lista), `test_612_variavel_telas.py` ("Valor pendente" na lista).
- Cenário de conferência: `iniciar_cenario_categorias.sh` (banco separado, usuária `categorias@exemplo.invalid`).
  Capturas: `provas/refino_20261127/capturas/B*`; cálculos: `provas/refino_20261127/logs/conferencia_calculos.txt`.

## 13. Encerramento do protótipo — aprovações definitivas e limpeza do código sem uso (28/11/2026)

**Aprovações definitivas** (autora, 28/11/2026, depois da conferência visual e dos esclarecimentos técnicos):
todas as melhorias das Supercontas em Crédito e À Vista; os refinamentos AV01 a AV05; as decisões AF-1 a AF-3; as
melhorias GR01 a GR04; as decisões GR-1 a GR-9; a remoção dos 27 testes do antigo comparativo (§12), pela
correspondência de cobertura apresentada. Autorizada a remoção do código que ficou sem uso por causa do GR01.
Checkpoint de partida: `recuperacao/checkpoint_pre_limpeza_20261128/` (bundle + banco da conferência com os
registros feitos até 28/11 08:50, SHA `378fe92d…`).

**Critério:** sai só o que (a) era usado pelo comparativo, pela legenda compacta ou pela faixa de medição
invisível e (b) não tem nenhum uso por funcionalidade vigente — conferido nome a nome em todo o código (`backend/`,
`database/`, `servidor/`, `frontend/`) e nos testes antes da remoção. Nenhuma mudança de aparência, regra,
cálculo, banco ou schema; nenhuma refatoração.

### Componentes removidos

| Arquivo | Removido | Por que estava sem uso |
|---|---|---|
| `backend/main.py` | `legenda_compacta`, `LEGENDA_COMPACTA_PRINCIPAIS`, `ID_OUTRAS_DA_LEGENDA` | "Outras (N)" saiu da tela (GR-1). |
| `backend/main.py` | `geometria_do_comparativo`, `deslocamento_para_mostrar` | Colunas e rolagem horizontal híbrida do comparativo (5.48, F6/F7-A2), eliminado no GR01. |
| `backend/main.py` | `chaves_de_medicao_do_comparativo`, `largura_do_rotulo`, `largura_estimada_do_rotulo`, `palavras_do_nome`, `texto_do_total_da_categoria` | Auxiliares chamadas só pelas duas funções acima. A regra "Valor pendente" da categoria continua na lista do Gráfico (aplicada na própria linha) e testada na tela (`test_612_variavel_telas.py`). |
| `backend/main.py` | 11 constantes `COMPARATIVO_*` e os comentários da fórmula da largura e da rolagem híbrida | Medidas do comparativo. |
| `backend/main.py` | `MARCA_MEDICAO_INVISIVEL` | Marca da faixa invisível de medição (DF3), que só o comparativo criava. |
| `backend/main.py` | Referências ao comparativo em dois comentários (aviso curto do "i") e na docstring de `distribuicao_por_categoria` | Descreviam elementos eliminados. |
| `backend/cores.py` | Token `grafico_outras` (claro e escuro) | Cor da fatia "Outras", usada só na chamada de `legenda_compacta`. |
| `tests/test_legibilidade_temas.py` | `e_medicao_invisivel` e a exceção correspondente em `percorrer_com_fundo` | Exceção de contraste da faixa invisível: a varredura agora não ignora nenhuma subárvore. |

**Mantidos** (uso vigente, embora ligados ao comparativo na origem): `distribuicao_por_categoria` e
`ordenar_distribuicao` (base da rosca e da lista); as regras gerais da varredura de contraste criadas para o
comparativo (contorno 3:1 das colunas, valores 4,5:1, foco de botão 3:1, aviso) — valem para o gráfico da Evolução,
botões e avisos (`TestContrasteDoComparativo`: sete testes de regra e um com as vistas reais); `TEXTO_VALOR_PENDENTE`; `limites`.
**Não tocados** (já estavam sem uso antes do refino do Gráfico; fora do escopo): `layout_gastos_por_categoria`,
`texto_total_pago`, `TITULO_SUPERCONTA_EM_DESENVOLVIMENTO`, `TEXTO_SUPERCONTA_EM_DESENVOLVIMENTO`.

### Testes removidos (20) e mantidos

| Arquivo | Removidos | Motivo |
|---|---|---|
| `test_613_telas_e2_e4_prototipo.py` | `TestLegendaCompacta` (3: até sete sem agrupar, agrupar em "Outras", entrada não alterada) e o auxiliar `item` | Função removida. |
| `test_comparativo_categoria.py` | `TestLarguraDoComparativo` (7: fórmula, palavras, grafemas, chaves de medição, três de geometria) e `TestDeslocamentoParaMostrar` (5) | Funções removidas. |
| `test_legibilidade_temas.py` | `TestMedicaoInvisivel` (faixa ignorada, texto visível verificado, faixa visível, faixa na acessibilidade/sem marca) e `test_botao_visivel_marcado_como_medicao_nao_escapa` (5) | Exceção removida. |
| `test_612_variavel_telas.py` | Duas asserções de `texto_do_total_da_categoria` (o teste `test_valor_do_periodo` continua) | Função removida; regra testada na tela. |
| `test_grafico.py` | Exclusão da faixa em `percorrer` e a marca na lista do `test_gr01_um_painel_sem_comparativo_separado` | Marca removida (o teste continua conferindo que o comparativo, "Outras" e "Ver todas" não voltam). |

Mantido com outro nome: `test_faixa_do_comparativo_no_app` → `test_varredura_percorre_todo_o_grafico` (em
`TestContrasteDoComparativo`): a varredura de contraste percorre toda a tela do Gráfico. Ficam os 11 testes de
`distribuicao_por_categoria` em `test_comparativo_categoria.py` (8 de função pura e 3 com consultas mensais e anuais).
O nome `test_legenda_compacta_e_detalhamento_completo` (`test_613`) foi mantido: o teste é vigente (lista com todas
as categorias) e renomeá-lo seria refatoração.

Suíte completa esperada: 2.845 − 20 = 2.825.

**Encerramento:** o desenvolvimento das Supercontas e do refinamento do Gráfico está encerrado no protótipo isolado
(commit da limpeza, tag `f1-prototipo-encerrado` e checkpoint `recuperacao/checkpoint_encerramento_20261128/`). A
preparação da migração e da integração oficial aguarda autorização expressa da autora; a migração do banco pessoal,
a integração e a publicação continuam sem autorização.
