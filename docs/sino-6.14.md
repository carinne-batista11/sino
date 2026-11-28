# Sino 6.14 — Supercontas (Em crédito e À vista), categorias padrão e Gráfico

Anexo da [ERS v7.0](ERS_Controle_de_Contas_v7.0.md), seção 5.57. Registra as Supercontas (F1), as categorias padrão, o refinamento da tela Gráfico, as migrações v11 → v12 → v13, os ensaios de migração e recuperação, a conferência visual com dados reais e o procedimento da migração assistida.

**Situação (28/11/2026):** **implantada localmente e publicada no GitHub em 28/11/2026**, com a etiqueta anotada `sino-6.14`.
- **Concluídas:**
  - I0: cópia de proteção do banco pessoal;
  - I1: integração isolada;
  - I2: ensaio de migração;
  - D10: conferência visual com uma cópia migrada do banco pessoal;
  - I3: documentação;
  - I4: validação final, com **2.825 testes aprovados** no commit `043415d` (seção 8);
  - I5: migração oficial do banco pessoal, implantação local e aprovação visual da autora (seção 7.1);
  - I6: publicação.
- **Pendente:** o encerramento formal da implantação (I7), que depende de autorização da autora.
- O banco pessoal está na **v13**.
- *Registro anterior, preservado:* a primeira versão deste anexo (commit `043415d`, I3) dizia "versão candidata… ainda não feitas: I4, I5, I6, I7", e que a `main` estava em `12ed8c8` e o banco pessoal na v11. Era a situação daquele momento.

## 1. Origem e histórico

As Supercontas são a entrega F1 (15.1, relacionada à M13, candidata). Foram desenvolvidas fora do repositório oficial, em protótipos isolados, sem remoto e só com dados fictícios. Cada etapa foi autorizada pela autora.

| Período | Ambiente | Resultado |
|---|---|---|
| 26/10 a 06/11/2026 | primeiros protótipos (bases 6.9.1 e 6.11) | modelo da superconta, das faturas e das compras; decisões F1-01 a F1-16 |
| 12 e 13/11/2026 | F1 sobre a Sino 6.13.1 (branch `f1-613`, a partir de `12ed8c8`) | migração formal **v12**, telas e regras no padrão da 6.13; decisões **D1–D7** e correções **C1–C3**; encerramento da etapa isolada ([f1-supercontas-etapa-isolada.md](f1-supercontas-etapa-isolada.md)) |
| 25/11/2026 | mesmo protótipo | melhorias **M01–M03** (commit `b40723b`) |
| 25 a 28/11/2026 | F1 À Vista (branch `f1-avista`, a partir de `b40723b`) | schema **v13**, categorias padrão, permanência das supercontas, **Superconta À Vista**, ajustes **AV01–AV05**, refinamento do Gráfico **GR01–GR04** e limpeza do código sem uso ([f1-avista.md](f1-avista.md)) |
| 28/11/2026 | protótipo encerrado | aprovação definitiva da autora; commit `357881f`, suíte completa **2.825** aprovada |
| 28/11/2026 | integração (`integracao/sino-6.14`) | **I0:** cópia de proteção do banco pessoal. **I1:** fast-forward de `12ed8c8` até `357881f`, sem as etiquetas do protótipo (D8), e o commit `8a7012d`, que só tira a marca experimental do comentário de cabeçalho das Supercontas. **I2:** ensaio de migração. **D10:** conferência visual. **I3:** esta documentação |

Os dois documentos do protótipo ficam no repositório como **histórico**, sem alterações: [f1-supercontas-etapa-isolada.md](f1-supercontas-etapa-isolada.md) (F1 sobre a 6.13.1) e [f1-avista.md](f1-avista.md) (À Vista, AV e GR). Eles detalham cada etapa, decisão e teste. Este anexo é a referência da versão e não repete esses detalhes.

**Decisões da integração (28/11/2026, D1–D10 da 6.14):**
- D1: fast-forward a partir de `12ed8c8`.
- D2: versão Sino 6.14, com a futura etiqueta `sino-6.14`.
- D3: os Comprovantes passam à **v14** (seção 9).
- D4: regra D03 mantida, com avaliação no ensaio das contas comuns antigas em "Cartão de crédito". **Encerrada** depois da I2 (seção 5).
- D5: migração assistida (seção 7).
- D6: autorização etapa por etapa; o ensaio com backups históricos (E7) foi dispensado.
- D7: janela de reversão até a aprovação da implantação local, sem novos registros financeiros reais durante a conferência.
- D8: as etiquetas do protótipo não vêm para o repositório oficial.
- D9: as pendências futuras ficam preservadas.
- D10: conferência visual sobre uma cópia migrada antes da implantação.

## 2. O que muda para quem usa

### 2.1 Superconta Em crédito

- **O que é:** uma conta que agrupa compras e gera uma **fatura por competência** (o mês de vencimento).
- **Total da fatura:** pode ser **estimado** (a soma das compras) ou **informado**. Com o total informado, a diferença aparece como "Compras não detalhadas".
- **Compras:**
  - tipos: única, recorrente mensal ou anual (com término opcional) e parcelada, pelo parcelamento oficial do Sino, com "X de Y";
  - "Adicionar compra" soma ao total; "Detalhar compra" consome o não detalhado;
  - recorrências variáveis aceitam "Valor pendente";
  - a categoria pode ser própria ou herdada da superconta.
- **Pagamentos da fatura:** pelas regras da 6.10 (integral, parcial, edição, estorno e histórico), com descrição opcional. O valor nunca fica abaixo do total pago ativo.
- **Exclusões:** por competência ("Somente este mês" / "Este mês em diante"), sempre definitivas e numa transação. Uma parcela nunca é excluída sozinha.
- **Telas:** Detalhes da fatura (navegação entre meses, compras relacionadas, resumo, compras futuras e pagamentos), Editar superconta e Editar compra (com prévia das parcelas), além de indicadores em Início e no Gráfico.

### 2.2 Superconta À vista

- **O que é:** agrupa **despesas já pagas** (Débito, Pix ou Dinheiro) por competência, sem fatura a pagar.
- **Criação:** pede nome, competência inicial e descrição. A categoria "Compras à vista" é atribuída automaticamente.
- **Compras:** nome, valor, categoria própria opcional (sem ela, herda "Compras à vista"), data da compra e forma de pagamento (Débito, que já vem marcado, Pix ou Dinheiro).
  - A data fica **dentro da competência** e nunca no futuro.
  - Não há transferência entre competências.
- **Total do mês:** é a soma das compras, sempre "Pago", **sem registros de pagamento**. Pagamentos parciais, "Marcar como paga" ou como pendente, total informado, não detalhado e compras de crédito são recusados.
- **Excluir compra:** é definitivo, recalcula o total e não tem estorno. Sem compras, o mês volta a "Sem compras".
- **Detalhes:** selo "À vista", "Superconta • Despesas já pagas" e a tabela de compras (nome, data, forma de pagamento, categoria, valor e ações). Tocar numa compra abre a edição.
- **Edição da superconta:** só nome e descrição, no mesmo padrão da edição em crédito.

### 2.3 Permanência das duas modalidades

- **Competência vazia:** mostra R$ 0,00, "Sem compras" e "Adicionar compra", sem vencimento. Não entra nos totais, nos indicadores, em "próximas" nem em "em atraso". A superconta continua aparecendo em Início.
- **"Somente este mês":** apaga os registros do mês e tira a superconta de Início naquele mês.
- **Reativação:** um novo registro financeiro na competência excluída a traz de volta.
- **"Este mês em diante":** encerra a superconta. As competências anteriores ficam preservadas, a navegação vai até a última competência ativa, e lançamentos além dela são recusados.

### 2.4 Nova conta e Nova superconta

- **Nova conta:** mantém os cartões Conta comum | Superconta.
- **"Superconta":** abre a **Nova superconta**, com Voltar e os cartões **À vista** (já marcado) | **Em crédito**.
- **À vista:** grade simétrica 2 × 2 (Nome | Categoria, Mês inicial | Ano inicial) e Descrição abaixo. Abaixo de 768 px, um campo por linha. Botões: Cancelar, "Salvar e adicionar compra" e "Salvar superconta".
- **Em crédito:** o formulário validado da F1, com a categoria fixa ao lado do Detalhamento.
- **Categoria nos formulários das supercontas:** só leitura, com o ícone e um cadeado, sem seletor.
- **Nova conta aberta pelo "+" de uma categoria:** só oferece Conta comum.

### 2.5 Categorias padrão

- Duas categorias padrão, **sempre presentes** para todos os usuários:
  - **"Cartão de crédito"** 💳: a existente, com o mesmo id, ícone e cor, é reaproveitada e marcada;
  - **"Compras à vista"** 💵: criada se faltar.
- **Cadastro novo:** as 16 categorias predefinidas mais "Compras à vista".
- **Proteções:**
  - nome, ícone e cor não se editam, e a categoria não se exclui;
  - os nomes ficam reservados: criar ou renomear outra categoria com eles é recusado;
  - as padrão não contam no limite de 30 categorias personalizáveis;
  - na tela Categorias, aparecem primeiro, com um cadeado e sem "+", editar ou excluir. As demais seguem em ordem alfabética, sem distinguir maiúsculas nem acentos.
- **Seletores (regra D03):** as categorias padrão **não são oferecidas** em Nova conta, Editar conta, Adicionar compra ou Editar compra. Uma conta ou compra que **já está** numa delas continua com ela na lista, então a associação é preservada ao editar outros campos.
- **Atribuição:** automática. Em crédito → "Cartão de crédito"; À vista → "Compras à vista".
- **Paleta:** passa de 30 para **32 cores**. As 30 anteriores mantêm os valores e a ordem; entram fúcsia `#E040FB` e marrom `#795548`. Nenhuma cor gravada muda.

### 2.6 Início e Detalhes (M01–M03)

- **M01:** o calendário de vencimento da criação abre na competência exibida em Início.
- **M02:** as compras nos Detalhes usam o ícone da categoria própria, ou da herdada.
- **M03:** "Valor pendente" e valores grandes ficam numa linha só em Início.

### 2.7 Gráfico (GR01–GR04)

- **GR01, painel único "Gastos por categoria":**
  - rosca com o total no centro e uma fatia por categoria;
  - lista com **todas** as categorias do período: ícone, nome inteiro, valor, percentual sobre o total e barra na escala comum;
  - ordem do maior para o menor, com "Sem categoria" por último;
  - saem o "Comparativo por categoria" (5.48), a legenda compacta ("Outras") e "Ver todas as categorias".
- **GR02:** a "Evolução dos gastos" fica logo abaixo, em largura total.
- **GR03:** passar o mouse ou tocar numa fatia mostra uma dica com cor, nome, valor e percentual.
- **GR04:** a lista tem rolagem própria, com a barra sempre visível quando há excedente.
- **Consultas e cálculos:** nenhuma consulta, regra ou cálculo mudou.

## 3. Regras e decisões

Todas foram aprovadas pela autora e estão detalhadas nos documentos históricos.

- **F1 sobre a 6.13.1** ([f1-supercontas-etapa-isolada.md](f1-supercontas-etapa-isolada.md), seções 2, 3 e 8):
  - decisões F1-01 a F1-16 dos primeiros protótipos, registradas no cabeçalho de `database/supercontas.py`;
  - **D1–D7:** pagamento do total conhecido com valor pendente, fatura paga com pendência, primeiro valor obrigatório nas variáveis, nenhuma operação manual acima do total informado, competência protegida, redistribuição da parcelada e "Sem categoria" no Gráfico;
  - **C1–C3:** correções de apresentação;
  - **M01–M03:** melhorias de Início e Detalhes.
- **À Vista** ([f1-avista.md](f1-avista.md), seção 1):
  - **D01–D10:** exclusões e permanência, competência vazia, categorias padrão exclusivas, forma de pagamento, data da compra, exclusão de compra à vista, navegação, reativação e encerramento.
  - Os identificadores D01–D10 são da etapa À Vista e não substituem os D1–D7 da F1.
- **Decisões complementares, aprovadas definitivamente em 28/11/2026:**
  - E3-1 a E3-5 (com a E3-3 revista), E4-1 a E4-3, E5-1 a E5-5, AV-1 a AV-6, AF-1 a AF-3 e GR-1 a GR-9 ([f1-avista.md](f1-avista.md), seções 6 a 12);
  - a remoção dos 27 testes do antigo comparativo e dos 20 testes do código sem uso (seções 12 e 13 do mesmo documento).
- **D4 da 6.14 (contas antigas em "Cartão de crédito"):** encerrada em 28/11/2026, com a regra D03 **mantida integralmente**. No banco pessoal, a categoria marcada não tem contas associadas. O ensaio numa cópia confirmou que editar outros campos de uma conta antiga preserva a categoria (seção 5).

## 4. Banco de dados: v11 → v12 → v13

Duas migrações **aditivas**, encadeadas por `preparar_banco()`. Nenhuma tabela, coluna ou linha existente muda.

### 4.1 Estruturas

| Migração | Estruturas |
|---|---|
| **v12** (`migrar_schema_v12`) | tabelas `f1_supercontas`, `f1_faturas`, `f1_lancamentos`, `f1_lancamentos_series` e `f1_pagamentos_descricao`; índices `f1_idx_*`; gatilhos de integridade (`f1_fatura_fixa`, `f1_compra_fixa`, `f1_serie_fixa`, `f1_fatura_nao_e_compra`, `f1_compra_nao_e_fatura`, `f1_compra_unica_sem_serie`, `f1_serie_sem_fatura` e o gatilho das contas da F1); `user_version = 12` |
| **v13** (`migrar_schema_v13`) | colunas `f1_supercontas.modalidade` (`credito`/`avista`), `competencia_inicial` e `competencia_final`; `f1_lancamentos.forma_pagamento` (`debito`/`pix`/`dinheiro`); `categorias.chave` (`cartao_credito`/`compras_avista`), com índice único parcial `idx_categorias_chave` por usuário; tabela `f1_competencias_excluidas`; gatilho `f1_modalidade_fixa`; `user_version = 13` |

Um banco novo já nasce na v13.

### 4.2 Execução

- Cada migração roda numa **transação única** (`BEGIN IMMEDIATE`).
- **Antes de gravar, e sem backup**, a migração recusa:
  - `user_version` não suportada;
  - uma versão anterior à esperada;
  - um banco que não passa na própria validação;
  - objetos da versão nova já existentes;
  - na v13, uma superconta sem competência inicial inferível.
- **Depois das recusas:**
  1. backup `database/backups/sino_pre_migracao_v12_…` (e `…_v13_…`), pela API de backup do SQLite, conferido com `integrity_check`;
  2. criação das estruturas;
  3. `user_version`;
  4. validação: schema exato, contagens e dados anteriores idênticos;
  5. COMMIT.
- **Falhas:** qualquer falha desfaz a transação em curso. O backup, se já criado, fica no disco.
- **Idempotência:** repetir a migração devolve "já migrado" sem gravar.
- **Categorias padrão:** em seguida, o app chama `garantir_categorias_padrao()`.
  - É idempotente e roda numa transação; uma falha desfaz tudo.
  - Sem nada a fazer, não grava nada, e o arquivo não muda.
  - Uma falha em `preparar_banco()` ou em `garantir_categorias_padrao()` mostra a tela "Não foi possível abrir o Sino".

### 4.3 Volta à versão anterior

- **A Sino 6.13.1 não abre um banco v12 nem v13.** A recusa (`VersaoDeBancoNaoSuportadaError`) acontece antes de qualquer escrita, com a tela de erro e sem backup.
- **Voltar à 6.13.1 exige restaurar o banco v11.** O que tiver sido registrado na 6.14 **não** é preservado.
- **Recuperação com o mesmo arquivo, byte a byte:** só pela **cópia de proteção** feita antes da migração.
- **Pelo backup automático pré-v12:** recupera o mesmo **conteúdo** da v11, mas não o mesmo arquivo, porque a API de backup regrava as páginas.

## 5. Ensaios de migração e recuperação (I2, 28/11/2026)

**Condições:**
- só em **cópias** do banco pessoal, num sandbox sem rede, com o original e a cópia de proteção invisíveis;
- código da 6.14 (`8a7012d`) e da 6.13.1 (`12ed8c8`) somente leitura;
- mesma data de referência antes e depois;
- as evidências, com dados pessoais, ficam **fora do repositório**.

**Interrupção:** uma queda de energia interrompeu o primeiro E4. O diagnóstico, só de leitura, preservou as evidências, e o E4 foi refeito em pasta nova (E4b), com gravação durável (fsync) a cada cenário.

| Ensaio | Resultado |
|---|---|
| **E1**, v11 → v12 → v13 | `migrado`; v13; `integrity_check` ok; nenhuma violação de chave estrangeira; schema validado. Todas as tabelas da v11 **idênticas linha a linha**. Únicas mudanças: 1 categoria marcada ("Cartão de crédito", a existente) e 1 criada ("Compras à vista"); tabelas `f1_*` vazias. Backups pré-v12 (v11) e pré-v13 (v12) íntegros; o pré-v12 tem conteúdo idêntico ao da v11 |
| **E2/E3**, segunda e terceira aberturas | situação "atual", rotina das categorias sem nada a fazer, **arquivo inalterado** (mesmo SHA-256) |
| Comparação funcional 6.13.1 (v11) × 6.14 (v13) | **0 divergências** em cerca de 3.100 valores: contas por mês, situação, atrasadas, próximos 7 dias, totais e resumos mensais e anuais, distribuição por categoria e geração sob demanda (as mesmas ocorrências nas duas versões). Únicas diferenças: as chaves novas, com valor neutro. **Cores de exibição:** nenhuma mudou nas categorias existentes |
| **E4b**, falha simulada na v12 | só a transação da v12 é desfeita: o banco fica na **v11**, igual byte a byte ao de antes. Recuperação integral: SHA idêntico ao da base, e a 6.13.1 abre normalmente |
| **E4b**, falha simulada na v13 | só a transação da v13 é desfeita: o banco fica na **v12** (concluída), íntegro e com o conteúdo da v11. Recuperação integral pela cópia de proteção: SHA idêntico, e a 6.13.1 abre normalmente |
| **E4b**, falha em `garantir_categorias_padrao()` | só a rotina é desfeita: o banco fica na **v13**, sem as marcações. Recuperação integral: SHA idêntico, e a 6.13.1 abre normalmente |
| **E5**, restauração | banco migrado movido para quarentena e cópia de proteção restaurada: SHA idêntico ao original; a 6.13.1 abre como "atual" (camada de dados e app), sem gravar; consultas idênticas |
| **E6**, 6.13.1 diante do banco migrado | recusa antes de qualquer escrita (também diante de um banco parado na v12): SHA inalterado, sem backup, sem arquivos auxiliares; o app mostra "Não foi possível abrir o Sino" e não segue para o login |
| **E8**, banco fictício v13 | reconhecido como "atual" em duas aberturas, sem gravar |
| **"Cartão de crédito"** (D4) | no banco pessoal, **nenhuma** conta ou série associada. Numa cópia separada, com contas fictícias antigas criadas pela 6.13.1 nessa categoria (uma única e uma série mensal): associações e totais preservados na migração; **Nova conta** não oferece as categorias padrão; **Editar** oferece só a da conta; 4 edições de outros campos (nome, valor, descrição; "somente este mês" e "este mês em diante") preservaram a categoria, também nas ocorrências geradas depois; 0 problemas |

O **E7** (backups históricos) foi dispensado (D6).

**Observações sem impacto, aprovadas:**
- no E5, só o horário de relógio `definido_em` das ocorrências geradas sob demanda diferiu entre duas coletas feitas em horários diferentes;
- uma execução do ensaio de edição falhou por erro do próprio script (nome de teste acima do limite de 30 caracteres), sem gravar nada, e foi repetida numa cópia nova.

**Distinção registrada:** o aplicativo desfaz só a transação em curso e não reverte migrações já concluídas. A recuperação integral para a v11 é papel do procedimento da migração assistida (seção 7).

## 6. Conferência visual com dados reais (D10, 28/11/2026)

- **Ambiente:**
  - a versão candidata (`8a7012d`) aberta numa **cópia de trabalho** do banco pessoal migrado e validado na I2;
  - sandbox sem rede, com o banco pessoal, a cópia de proteção e a cópia de referência inacessíveis ao app;
  - data real do sistema;
  - login feito pela própria autora.
- **Resultado:** **aprovada pela autora em 28/11/2026.** Nenhum problema justificou reabrir o desenvolvimento funcional ou visual. O app foi fechado normalmente.
- **Cópias:** a cópia de trabalho terminou idêntica à referência, sem gravação, e a referência foi preservada. A cópia é descartável e nada volta ao banco pessoal (D7).

## 7. Migração assistida e recuperação (procedimento para a I5)

~~A migração real **ainda não foi feita**. Ela depende de autorização própria (I5).~~ *Atualização (28/11/2026):* executada na I5, conforme este procedimento (seção 7.1).

1. **Antes:**
   - fechar o app;
   - confirmar que nenhum processo usa o banco e que não há arquivos `-wal`, `-shm` nem `-journal`;
   - conferir o SHA-256 do banco pessoal e da cópia de proteção da I0 (diretório 700, cópia somente leitura). Uma divergência interrompe o procedimento.
2. **Migração:**
   - chamada explícita e controlada de `preparar_banco()` e `garantir_categorias_padrao()` com o código da 6.14 (a mesma sequência da abertura do app);
   - verificações antes e depois: `integrity_check`, chaves estrangeiras, `user_version = 13`, validação do schema, despejo comparado com a v11 e comparação funcional.
3. **Falha em qualquer ponto** (v12, v13 ou `garantir_categorias_padrao()`):
   - interromper sem tentar de novo;
   - ler o `user_version` e o SHA;
   - **restaurar o estado anterior completo**: mover o banco para uma quarentena, sem apagar; copiar a cópia de proteção para `database/sino.db`; conferir que o SHA é idêntico ao registrado na I0;
   - manter o código na 6.13.1: a `main` só avança depois da validação.
4. **Depois:**
   - primeira abertura conferida pela autora;
   - backups automáticos e cópias de recuperação preservados.
   - **D7:** a janela de reversão vai até a aprovação da implantação local, sem novos registros financeiros reais nesse intervalo. Depois dela, voltar à 6.13.1 perde o que foi registrado na 6.14.

Nenhum banco real, cópia com dados pessoais ou credencial entra no Git ou em material publicado.

### 7.1 Execução (I5, 28/11/2026)

- **Antes:**
  - app fechado, nenhum processo usando o banco, sem arquivos auxiliares;
  - banco pessoal com o SHA idêntico ao da I0, na v11;
  - cópia de proteção conferida;
  - `main` em `12ed8c8`, integração em `043415d`, checkpoint da I4 conferido, sem operação Git pendente;
  - despejo atual igual à referência v11 da I2.
- **Migração:** o código usado foi a versão candidata validada (`043415d`), em modo somente leitura e num sandbox sem rede; só a pasta `database/` era gravável.
  - `preparar_banco()`: `migrado`, com a v12 e a v13 executadas, cada uma com o seu backup automático (pré-v12 na v11 e pré-v13 na v12, os dois íntegros).
  - `garantir_categorias_padrao()`: 1 categoria marcada ("Cartão de crédito") e 1 criada ("Compras à vista").
  - O banco resultante ficou **idêntico, byte a byte, ao validado na I2** e à cópia da conferência D10.
- **Validação**, sobre cópias, com os critérios e a data de referência da I2:
  - `validar_schema_atual` ok, `integrity_check` ok, nenhuma violação de chave estrangeira, v13;
  - categorias padrão: as duas para cada usuário, sem chave repetida; tabelas das Supercontas vazias;
  - despejo v11 × migrado: **0 divergências**;
  - backup pré-v12 × v11: 0 divergências;
  - comparação funcional 6.13.1 × 6.14: **0 divergências**; as cores de exibição não mudaram.
- **Atualização local:** `main` avançada por fast-forward até `043415d`, com a etiqueta anotada local. Nenhum banco versionado.
- **Conferência final:** o app oficial foi aberto com o banco pessoal migrado e **aprovado pela autora em 28/11/2026**.
  - Durante a conferência, uma conta foi marcada como paga e depois desmarcada. Pela regra de 5.54, isso deixou um registro de pagamento estornado, sem efeito financeiro líquido: a conta voltou a pendente, os pagamentos ativos não mudaram e as demais tabelas ficaram idênticas.
  - Por decisão da autora, o banco não foi restaurado. A diferença de SHA em relação ao banco validado vem só dessa operação.
- **Preservados:** cópia de proteção da I0, todos os backups automáticos, referência da D10 e checkpoints.

## 8. Testes

- **Protótipo encerrado (`357881f`):** suíte completa com **2.825** testes aprovados, depois da remoção dos 20 testes do código sem uso. Os testes novos da F1 ficam em `tests/test_f1_*.py` e `tests/test_m01_m03.py`.
- **Em relação à 6.13.1:** 2.052 testes. A evolução etapa por etapa está nos documentos históricos.
- **Integração:** o código é o mesmo do protótipo encerrado, com uma linha de comentário a mais (`8a7012d`) e esta documentação.
- **I4:** uma suíte completa no commit final da integração, sem rede, com bancos temporários e sem acesso ao banco pessoal (resultado esperado: 2.825). O resultado é registrado na validação e na implantação.
  - *Atualização (28/11/2026), resultado:* **2.825 testes aprovados**, sem failures nem errors, em cerca de 1.914 s, no commit **`043415d`**. Foi uma única execução, num clone desse commit, num sandbox sem rede e só com bancos temporários. O commit da publicação difere de `043415d` **só na documentação** (`README.md`, `docs/`), por isso a suíte não foi repetida.

## 9. Comprovantes passam à v14

- A v12 estava reservada aos Comprovantes e às remoções pendentes (M10, E16).
- Como a numeração segue a ordem real de implementação (9.1), a 6.14 usa a **v12** (Supercontas) e a **v13** (À Vista e categorias padrão).
- Os Comprovantes passam à **v14** (D3 da integração).
- As referências a "v12 (comprovantes)" em 10 (CT155, CT156), 11.2, 13.2 (T6) e 15.1 (E16) passam a valer para a v14.

## 10. Fora do escopo e pendências (D9: preservadas, sem correção nesta versão)

- **Da F1** ([f1-supercontas-etapa-isolada.md](f1-supercontas-etapa-isolada.md), seção 5):
  - C4: dica do pagamento parcial cortada;
  - C5: "Pagar total da fatura" em duas linhas em 380 px ou menos;
  - C6: botão "Excluir" dos Detalhes cortado em 320 e 360 px;
  - C7: selo ✓ sobre "Recorrente mensal" em 768 px;
  - O-1 a O-5: textos e prévias;
  - revisão da D5 (exclusão individual em fatura com pagamentos);
  - `definir_nao_detalhado` sem uso;
  - navegação completa só por teclado não validada;
  - superconta de contas pagas;
  - **M04:** preservar em Início a competência depois de criar ou cancelar uma conta;
  - **M05:** uniformidade das linhas de conta entre 418 e 453 px.
- **Da À Vista e do Gráfico** ([f1-avista.md](f1-avista.md)):
  - limitações técnicas da dica das fatias (posição estimada com nomes de três linhas);
  - componentes que já estavam sem uso antes do refinamento do Gráfico (`layout_gastos_por_categoria`, `texto_total_pago`, `TITULO_SUPERCONTA_EM_DESENVOLVIMENTO`, `TEXTO_SUPERCONTA_EM_DESENVOLVIMENTO`), mantidos de propósito.
- ~~**Documentação:** a página [paleta_sino.html](paleta_sino.html) mostra as 30 cores originais. As duas novas (seção 2.5) não estão nela.~~ *Resolvida (28/11/2026):* a página mostra as 32 cores, com os valores e a ordem de `PALETA_CORES_CATEGORIAS`, as 16 categorias predefinidas, as 2 categorias padrão e as 2 cores novas. A página anterior está preservada em [paleta_sino_v6.0.html](paleta_sino_v6.0.html).
- **Da 6.13 e da 6.12** (ERS 13.4): continuam abertas.
  - A 6.13 (e) ("Superconta… próxima versão") fica **obsoleta**: a Superconta está implementada, e o texto antigo não é mais exibido.
  - A 6.12 (k) ("Cartão de crédito" sem lixeira) passa a ser a proteção da categoria padrão (D03).
- **Acessibilidade:** leitor de tela (Orca), AT-SPI e foco pelo teclado real não testados nas telas novas.
- **M13 (Faturas):** continua candidata. As Supercontas implementam o agrupamento com regras próprias (D1–D7 e D01–D10).
- **Comprovantes (E16–E18):** pendentes, com a v14 reservada.
