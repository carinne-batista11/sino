# Notas da versão — Sino

Mudanças visíveis para quem usa o Sino e alterações nos Termos de Uso e na
Política de Privacidade. Regras completas na
[ERS v6.0](ERS_Controle_de_Contas_v6.0.md) e, para as entregas a partir da
Sino 6.1, nas mudanças descritas na [ERS v7.0](ERS_Controle_de_Contas_v7.0.md).

## Sino 6.16 — fechamento das faturas de crédito (29/12/2026)

**Publicada no GitHub em 29/12/2026** (etiqueta `sino-6.16`). O banco de dados passa da v13 para a **v14**: só acrescenta estruturas, com backup antes.
- **Validação final:** 3.073 testes aprovados; ensaio da migração com uma cópia do banco pessoal, sem
  divergências nos registros nem nas 709 consultas comparadas.
- **Implantação local (29/12/2026):** banco pessoal migrado para a v14, com as mesmas comparações sem divergências; versão
  aprovada pela autora com os seus dados.

**Funcionalidades e telas** (só na Superconta Em crédito)

- **Fechamento da fatura:** data opcional na Nova superconta e em Editar superconta. Ao alterar ou remover, a pessoa
  escolhe "Somente esta fatura" ou "Esta fatura e as seguintes"; as faturas anteriores não mudam. Na remoção, os ajustes
  individuais desfeitos aparecem antes de confirmar e na mensagem depois de salvar.
- **Detalhes da fatura:** cartão "Fechamento", com a fatura futura, aberta ou fechada.
- **Compras:** a data da compra sugere a fatura; a escolha continua sendo da pessoa. Novo painel com fechamento,
  vencimento, valor total e valor detalhado (ou disponível para detalhar).

**Contas comuns**

- **Informar valor:** numa conta com valor pendente, a ação abre Editar conta com o cursor já no campo Valor. A edição pelos
  outros caminhos não muda.

O fechamento é só uma referência: nenhuma compra, valor ou pagamento muda por causa dele.

- A Sino 6.15 não abre o banco atualizado: para voltar, é preciso restaurar a cópia anterior.
- A futura migração dos Comprovantes passa à **v15**.
- **Limitações:** feriados não são considerados; leitor de tela não testado. Lista completa no
  [anexo da 6.16](sino-6.16.md).

## Sino 6.15 — exclusão integral e primeira fatura das compras parceladas (10/12/2026)

**Publicada no GitHub em 10/12/2026** (etiqueta `sino-6.15`). Banco de dados sem mudança (continua na v13).
- **Validação final:** 2.939 testes aprovados.
- **Implantação local:** cópia de recuperação do banco pessoal conferida antes; o banco abriu sem alteração.

**Funcionalidades e telas** (só nas compras parceladas da Superconta Em crédito)

- **Excluir compra parcelada:** a lixeira da parcelada abre "Excluir compra parcelada?" e exclui a compra inteira,
  mesmo com pagamentos nas faturas. É preciso escolher:
  - **Descontar do total:** reduz o total das faturas (o valor pago pode ficar acima do total: "valor pago excedente");
  - **Manter o total:** mantém o total das faturas informadas, e o valor passa a compras não detalhadas.

  A prévia mostra cada fatura afetada (total, pago, saldo, excedente e situação). Os pagamentos e estornos ficam como
  estão. Uma parcela continua sem exclusão individual.
- **Alterar primeira fatura:** em Editar compra, o lápis em "Primeira fatura do parcelamento" muda o início do
  parcelamento e redistribui todas as parcelas, com prévia. Os totais informados não mudam: a parcela que sai vira
  compra não detalhada e a que entra usa as compras não detalhadas (sem espaço, nada é gravado). A data da compra, os
  valores, a numeração e os pagamentos não mudam.
- **Detalhes da fatura:** "Valor pago excedente" abaixo do total pago, quando houver.
- **Pagamentos:** uma conta fica Paga com o total pago igual ou maior que o valor; o saldo nunca é negativo.

**Limitação:** em 320 px, o valor do campo "Primeira fatura do parcelamento" corta, como os demais campos com dois ícones.

Detalhes no anexo [sino-6.15.md](sino-6.15.md) e na [ERS v7.0](ERS_Controle_de_Contas_v7.0.md), seção 5.58.

## Sino 6.14 — Supercontas, categorias padrão e Gráfico (28/11/2026)

**Publicada no GitHub em 28/11/2026** (etiqueta `sino-6.14`).
- **Validação final:** a versão validada (`043415d`) passou na suíte completa, com **2.825 testes aprovados**. O commit publicado acrescenta só documentação.
- **Implantação local:** o banco pessoal foi migrado da v11 para a v13 pela migração assistida, com 0 divergências na validação dos dados, e a autora aprovou a conferência visual.
- **Encerramento formal:** depende de autorização.

Detalhes no anexo [sino-6.14.md](sino-6.14.md) e na [ERS v7.0](ERS_Controle_de_Contas_v7.0.md), seção 5.57.

*Registro anterior, preservado:* "**Versão candidata, ainda não implantada nem publicada** (sem etiqueta). Foi integrada na branch `integracao/sino-6.14` e aprovada pela autora na conferência visual com uma cópia migrada do banco pessoal. A migração real do banco pessoal, a implantação e a publicação dependem de autorização própria."

**Funcionalidades e telas**

- **Superconta Em crédito:**
  - agrupa compras numa fatura por mês, com o total estimado ou informado ("Compras não detalhadas");
  - compras únicas, recorrentes (com "Valor pendente" nas variáveis) e parceladas, com categoria própria ou herdada;
  - pagamentos integrais e parciais, estorno e histórico, pelas regras da 6.10;
  - exclusões por mês ("Somente este mês" e "Este mês em diante").
- **Superconta À vista** (nova):
  - agrupa despesas já pagas (Débito, Pix ou Dinheiro) por mês, com o total igual à soma das compras, sempre "Pago" e sem registro de pagamento;
  - a data da compra fica dentro do mês e nunca no futuro;
  - excluir uma compra é definitivo e não tem estorno.
- **Permanência:**
  - um mês sem compras mostra R$ 0,00 e "Sem compras", sem entrar nos totais;
  - "Somente este mês" tira a superconta de Início naquele mês, até um novo registro;
  - "Este mês em diante" encerra a superconta.
- **Nova conta → Superconta:** abre a Nova superconta, com À vista | Em crédito e Voltar. Na À vista, os campos ficam numa grade 2 × 2.
- **Categorias padrão "Cartão de crédito" e "Compras à vista":**
  - sempre presentes e atribuídas automaticamente às supercontas;
  - protegidas (nome, ícone e cor fixos, sem exclusão) e com o nome reservado;
  - fora do limite de 30 e dos seletores das contas comuns;
  - uma conta que já está numa delas continua com ela ao ser editada;
  - na tela Categorias, aparecem primeiro, com um cadeado.
- **Paleta:** 32 cores (entram fúcsia e marrom). As cores já gravadas não mudam. A página [paleta_sino.html](paleta_sino.html) mostra as 32 cores; a versão anterior fica em [paleta_sino_v6.0.html](paleta_sino_v6.0.html).
- **Início e Detalhes:** o calendário da criação abre no mês exibido em Início; as compras usam o ícone da categoria; "Valor pendente" fica numa linha só.
- **Gráfico:**
  - painel único "Gastos por categoria", com a rosca e a lista de todas as categorias (valor, percentual e barra);
  - "Evolução dos gastos" em largura total;
  - dica ao passar o mouse ou tocar numa fatia;
  - rolagem própria na lista.
  - Sai o "Comparativo por categoria". Cálculos sem mudança.

**Banco de dados**

- Passa da versão **11** para a **13**: v12 com as tabelas das Supercontas e v13 com as modalidades, a permanência e as categorias padrão.
- As duas migrações são aditivas, com backup antes de cada uma e numa transação única.
- Uma falha desfaz a transação em curso. A recuperação integral é feita pela cópia de proteção.
- A **Sino 6.13.1 não abre o banco atualizado**: recusa sem gravar.
- A futura migração dos Comprovantes passa à **v14**.

**Testes e validação**

- **Ensaios de migração sobre cópias do banco pessoal** (28/11/2026):
  - dados preservados linha a linha e consultas idênticas às da 6.13.1;
  - segunda abertura sem gravação;
  - falhas simuladas na v12, na v13 e nas categorias padrão, com recuperação integral comprovada pelo SHA-256;
  - restauração e recusa segura da 6.13.1.
  - Um ensaio interrompido por queda de energia foi refeito em pasta nova.
- **"Cartão de crédito":** nenhuma conta antiga nessa categoria no banco pessoal. Num ensaio com contas fictícias, a categoria foi preservada em todas as edições.
- **Conferência visual com dados reais:** aprovada pela autora numa cópia migrada (28/11/2026).
- **Testes automáticos:** 2.825 aprovados no protótipo encerrado. A validação final da integração é registrada à parte. *Atualização (28/11/2026):* validação final concluída, com 2.825 testes aprovados no commit `043415d`.
- **Migração do banco pessoal (28/11/2026):** v11 → v13, com o resultado idêntico ao ensaio e 0 divergências na validação dos dados. Conferência final da autora aprovada.

**O que não muda:** as regras das contas comuns, os cálculos e totais, a autenticação, o serviço de e-mails, os Termos de Uso e a Política de Privacidade.

**Continua pendente:** os itens C4–C7, O-1 a O-5, M04 e M05 da F1; as pendências da 6.13 e da 6.12; o leitor de tela não testado.

## Sino 6.13.1 — manutenção da suíte de testes e cores explícitas (12/11/2026)

**Publicada no GitHub em 12/11/2026** (etiqueta `sino-6.13.1`). Versão de correção da 6.13, sem funcionalidade nova. Detalhes no anexo [sino-6.13.1.md](sino-6.13.1.md).

- **Suíte de testes recuperada:** as 52 ocorrências deixadas pela 6.13 (6 failures e 46 errors) eram testes desatualizados, que procuravam estruturas da Nova conta substituídas de propósito. Nenhuma indicava defeito. Os testes foram atualizados com os mesmos nomes e as mesmas verificações.
- **Verificação de legibilidade restaurada:** o percurso automático de contraste voltou a passar por todas as telas, nos temas Claro e Escuro, incluindo cada estado da Nova conta e o diálogo do término.
- **Cores explícitas (RNF09):** nos quatro cartões de tipo da Nova conta e no campo "Valor por parcela (estimado)". **A aparência não muda:** capturas antes e depois idênticas.
- **Foco do diálogo de término:** conferido. Ao abrir, vai para "Sem data de término"; ao fechar, volta para o campo.
- **Testes:** 2.052 testes automáticos, **sem falhas nem erros**, sem rede e com bancos temporários.
- **Sem mudanças** no banco de dados (v11, sem migração), nas regras, nos Termos de Uso ou na Política de Privacidade.
- **Continua pendente:** as ressalvas da 6.13 abaixo; leitor de tela não testado.

## Sino 6.13 — modernização visual, Nova conta e logotipo (12/11/2026)

**Publicada no GitHub em 12/11/2026** (etiqueta `sino-6.13`):
- aprovada integralmente pela autora depois da validação visual;
- integrada à `main` por fast-forward da branch `integracao/sino-6.13`, que recebeu por cherry-pick os 16 commits do protótipo isolado.

A versão fica fora das entregas E1–E18 do planejamento. O detalhamento está no anexo [sino-6.13.md](sino-6.13.md) e na [ERS v7.0](ERS_Controle_de_Contas_v7.0.md), seção 5.56. **Sem mudança no banco de dados** (continua na versão 11, sem migração). Os Termos de Uso e a Política de Privacidade não mudam.

**Funcionalidades e telas**

- **Nova conta:**
  - cartões "Conta comum" e "Superconta";
  - os quatro tipos no próprio formulário, cada um com uma faixa explicativa;
  - contadores dentro dos campos;
  - "Valor por parcela (estimado)" e Tipo de valor (Fixo ou Variável) como campos;
  - uma recorrência nova começa "Sem data de término".
  - A **Superconta é só visual**: nada nela grava, e a funcionalidade continua futura.
- **Quantidade de parcelas:** de 2 a 36, digitável ou pelas setas, em Nova conta, "Parcelar esta conta" e "Alterar parcelamento".
- **Editar conta e Detalhes:**
  - resumo curto da Recorrência em Editar;
  - "Transformar em recorrente" começa sem término;
  - "Parcelar esta conta" passou para o menu da Recorrência em Editar;
  - Cancelar em uma linha a 320 px.
- **"Alterar término da recorrência"** (novo, nas séries mensais e anuais ativas):
  - preserva as ocorrências com pagamentos, estornos ou edições;
  - nunca exclui o que já venceu;
  - é gravado no Salvar, numa única transação com os demais campos.
- **16 categorias predefinidas para usuários novos:**
  - 7 nomes atualizados;
  - as novas Mercado, Lanches, Animais, Compras e Finanças.
  - Quem já tem conta mantém as suas categorias.
- **Início, Ver status e Contas em atraso:**
  - cartão do mês em degradê com Total do mês, Pago e Pendente;
  - alertas lado a lado em janela larga;
  - linhas com o ícone da categoria quando há espaço;
  - "+", "Ver status", "Ver essas contas" e as abas com foco visível pelo teclado;
  - aba ativa em pílula verde.
- **Categorias:**
  - banner com "Nova categoria";
  - ícones maiores e mais legíveis;
  - em 320 e 380 px, os três botões ficam inteiros embaixo do nome.
- **Gráfico:**
  - resumo em degradê (Total, Total pago, Pendente);
  - Evolução e Gastos por categoria lado a lado em janela larga;
  - legenda compacta (6 maiores + "Outras") com "Ver todas as categorias";
  - comparativo com todas as categorias;
  - comparação com o mês anterior numa faixa compacta.
- **Logotipo:** a nova imagem do Sino no login, na recuperação de senha, na confirmação do código e ao lado da saudação em Início.

**O que não muda**

- os cálculos, os totais, os valores pendentes e o agrupamento por categoria;
- as regras de contas, parcelamentos, recorrências, pagamentos e estornos da 6.12;
- a autenticação, os códigos e o serviço de e-mails;
- os dados existentes.

**Testes e validação**

- **Testes automáticos:** 2.050, no estado integrado, sem rede e com bancos temporários: `failures=6` e `errors=46`.
  - As 52 falhas são **preexistentes**: as mesmas, comparadas pelo nome do teste, da referência do protótipo. Vêm de testes antigos acoplados a estruturas de tela substituídas.
    - *Correção (12/11/2026, Sino 6.13.1):* nos 5 testes de legibilidade, o ponto de interrupção mudou no commit `05bfd54`; a verificação de contraste ficou interrompida. As 52 foram recuperadas na 6.13.1.
  - Nenhuma regressão nova.
- **Testes novos da 6.13:** 156, todos aprovados.
- **Validação visual da autora:** aprovada em 12/11/2026, com capturas em 320, 380 e 1000 px, nos temas Claro e Escuro.

**Ressalvas e pendências** (sem correção nesta versão)

- **Margem de 24 px:** fica em todas as telas depois do login (limitação do Flet 0.86).
- **Gráfico de Evolução em 320 px:** os rótulos dos meses vazios se sobrepõem.
- **Filtros de Ver status:** não recebem foco pelo teclado.
- **Emoji de Animais:** o contraste depende da fonte de emoji do sistema; reavaliar se ainda for pertinente.
- **Texto da Superconta:** fala em "próxima versão", o que não corresponde à situação das Supercontas (F1), que continuam futuras.
- **Leitor de tela:** Orca e AT-SPI não foram testados.
- **Pendências da 6.12:** as melhorias D7 e D8 e as demais ainda não tratadas continuam abertas.

## Sino 6.12 — tipos de conta, parcelamentos e valores variáveis (10/11/2026)

**Publicada no GitHub em 10/11/2026** (etiqueta `sino-6.12`):
- integrada à `main` por fast-forward;
- banco pessoal da autora migrado da versão 10 para a 11 por chamada explícita a `migrar_schema_v11`, com backup automático antes;
- primeira abertura com o banco pessoal aprovada pela autora (14/14), sem nenhuma alteração nos dados;
- implantação encerrada em 10/11/2026.

~~**Validada tecnicamente e preparada para integração em 08/11/2026. Ainda não publicada:**~~
- ~~não está na `main`, não tem etiqueta e não tem data de publicação;~~
- ~~o banco pessoal da autora ainda não foi migrado.~~

*Atualização (10/11/2026):* ver acima.

A versão fica fora das entregas E1–E18 do planejamento. Regras completas no anexo [sino-6.12-regras.md](sino-6.12-regras.md) e na [ERS v7.0](ERS_Controle_de_Contas_v7.0.md), seções 5.55 e 9.3. Os Termos de Uso e a Política de Privacidade não mudam.

**Funcionalidades**

- **Quatro tipos de conta:** Única, **Parcelada**, Recorrente mensal e Recorrente anual, escolhidos no diálogo "Configurar recorrência" da Nova conta.
  - Nas parceladas aparece "Parcela X de Y"; nas recorrências, "Ocorrência X de Y".
- **Contas parceladas:**
  - **Criação:** você informa o valor total e de 2 a 36 parcelas mensais, com prévia de valores e vencimentos antes de salvar. A diferença de centavos fica na primeira parcela.
  - **Edição de uma parcela:** o valor de uma parcela pode ser mudado individualmente.
  - **"Alterar parcelamento"** (Editar conta, campo Recorrência) muda o total ou a quantidade. Só as parcelas livres são recalculadas; as que têm pagamentos (inclusive desfeitos) e as editadas ficam como estão.
  - **Recusas:** quando a mudança não é possível, ela é recusada por inteiro, com o motivo, e o botão "Aplicar" fica cinza.
- **Recorrências de valor fixo ou variável:**
  - **Valor variável:** as próximas ocorrências aparecem com **"Valor pendente"**. Esse valor não é R$ 0,00, não entra nos totais e no Gráfico (que indicam quantas estão pendentes) e não pode ser pago até ser informado com "Informar valor".
  - **Valor fixo:** continua sendo o padrão, e todas as recorrências que já existem continuam fixas.
- **Conversão entre valor fixo e variável** ("Alterar tipo de valor", em Editar conta):
  - os valores já informados, as ocorrências com pagamentos e as editadas são preservados;
  - "Mudar para fixo" fica bloqueado, com o motivo, enquanto houver ocorrências anteriores com valor pendente.
- **Transformações:** só a conta Única muda de tipo.
  - Ela pode virar parcelada, se não tiver nenhum registro de pagamento, ou recorrente, mantendo todo o histórico de pagamentos.
  - Mensal ↔ Anual não é mais permitido, e "Alterar frequência" saiu. Para usar outra frequência, encerre a recorrência e transforme uma ocorrência que ficou avulsa.
- **Pagamentos e estornos** funcionam como na Sino 6.10 e são preservados em todas as operações novas.
- **Descrição:** até **250 caracteres** (antes 1.000). Descrições antigas maiores continuam inteiras e só precisam ser reduzidas se forem editadas.

**Banco de dados**

- **Migração:** o banco passa da versão **10** para a **11**. Ela só acrescenta três tabelas e uma regra de proteção; nenhum dado existente muda.
- **Proteções:**
  - backup automático antes da migração;
  - transação única com desfazimento total em caso de falha;
  - uma segunda execução não muda nada.
- **Sem volta direta:** a **Sino 6.11 não abre um banco na versão 11**. Para voltar a ela, é preciso restaurar o banco da versão 10, que não terá o que foi registrado depois.

**Testes e validação**

- **Testes automáticos:** 1.894 aprovados, sem falhas, erros ou testes ignorados, em bancos temporários e sem acesso à rede.
- **Ensaios de migração:**
  - 38/38 numa cópia do banco pessoal;
  - 27/27 num banco fictício com pagamentos integrais, parciais, de saldo e estornados.
- **Validação técnica automatizada:** 87/87 na camada de dados, 185/185 na interface (temas Claro e Escuro, de 320 a 1000 px) e 119/119 em acessibilidade e legibilidade.
- **Validação manual da autora:** 24/24 verificações aprovadas em 08/11/2026, com mouse e teclado reais, em banco fictício.
- **Validação pessoal (10/11/2026):** migração do banco pessoal com 38/38 verificações; na primeira abertura, a autora aprovou 14/14 (login, contas, valores, vencimentos, estados, recorrência, categorias, gráficos, totais, detalhes e navegação), sem gravar nada no banco.
- **Implantação (10/11/2026):** encerrada. No GitHub, a `main` e a etiqueta `sino-6.12` apontam para o commit que registra a publicação, com a `main` local sincronizada. O banco pessoal continua na versão 11, íntegro (`integrity_check` e chaves estrangeiras sem problemas) e sem alteração nos dados desde a migração. Os sete backups automáticos e as quatro cópias de recuperação estão preservados e íntegros. As pendências abaixo, inclusive D7 e D8, ficam para avaliação na Sino 6.13.

**Ressalvas e pendências**

- **Leitor de tela:** Orca e AT-SPI não foram testados.
- **Ajustes visuais para a Sino 6.13:**
  - "Valor pendente" quebrando em Início;
  - telas de 320 px (Ajustes, botões da Nova conta, filtros, Gráfico);
  - padronização dos botões indisponíveis.
- **Também para a 6.13:**
  - o valor informado com "Este mês em diante" numa série variável pode voltar a ficar pendente numa conversão posterior (D7);
  - uma frase do diálogo "Mudar para valor fixo" sugere uma alteração quando a conversão está bloqueada (D8).
- **Ainda em análise, sem mudança nesta versão:**
  - duas contas no mesmo mês depois de encerrar e transformar;
  - nome vazio e valor negativo recusados só no formulário;
  - o Enter não envia o login;
  - a categoria "Cartão de crédito" aparece sem lixeira.

## Sino 6.11 — nova tela Nova conta (02/11/2026)

**Publicada no GitHub em 02/11/2026** (etiqueta `sino-6.11`). Implementada e validada; avaliação manual da versão integrada aprovada pela autora. Implantação encerrada em 02/11/2026. Evolução da interface, fora das entregas E1–E18 do planejamento ([ERS v7.0](ERS_Controle_de_Contas_v7.0.md), seção 8 e decisão P46). Sem regra nova e sem mudança no banco de dados.

**Concluído**

- **Nova conta no padrão de Editar conta:** campos em duas colunas a partir de janelas médias (Nome; Valor e Data de vencimento; Categoria e Recorrência; Descrição) e em uma coluna nas janelas estreitas, com ícones dentro dos campos. O calendário fica dentro do campo Data de vencimento (botão "Escolher data" ou clique no campo).
- **Recorrência num campo próprio:** mostra "Escolha o tipo da conta" até a primeira escolha confirmada e, depois, o resumo ("Única", "Mensal, sem término", "Mensal até junho de 2027"…). Sem abrir o campo, a conta é salva como Única, como antes.
- **Diálogo "Configurar recorrência"**, centralizado, no mesmo padrão de "Transformar em recorrente" de Editar conta: Única, Mensal ou Anual (a escolhida em verde); para Mensal e Anual, "Sem data de término" e, com ele desligado, Mês e Ano. **Cancelar** fecha sem aplicar o que mudou; **Confirmar** leva a escolha ao campo; ao reabrir, aparece o que foi confirmado. O término escolhido fica guardado ao passar por Única e não vale para uma conta Única. Nada é gravado antes de "Salvar conta".
- **Rodapé fixo** com as mensagens de erro, Cancelar e "Salvar conta"; a seta Voltar continua.
- **Janelas estreitas:** o resumo da Recorrência quebra por palavra, como em Editar conta, em vez de ser cortado no limite do campo.
- **Sem mudança de regras:** criação de contas únicas, mensais e anuais, validações, mensagens, término conferido só ao salvar e gravação iguais aos da Sino 6.10. O banco continua na versão 10, sem migração.
- **Teclado e nomes acessíveis:** "Escolher data" e "Escolher recorrência" são botões focáveis com nome. Ao abrir o diálogo, o foco vai para a opção confirmada; ao fechar, volta para o campo Recorrência. A tecla Escape não fecha o diálogo (modal, como os de Editar conta): ele se fecha por Cancelar ou Confirmar.
- **Testes:** 1.615 testes automáticos aprovados (os 1.595 da Sino 6.10 e 20 novos), sem falhas, erros nem testes ignorados, em bancos temporários e sem acesso à rede; 96 testes específicos da tela; 14 cenários de criação de contas com o mesmo resultado da Sino 6.10; telas verificadas por capturas em 320, 360, 380, 800 e 1000 px, nos temas Claro e Escuro, inclusive pelo teclado. O verificador de legibilidade passou a medir o contraste dos botões sobre o fundo definido no estilo e cobre o novo diálogo nos dois temas.
- **Validação manual:** a autora avaliou e aprovou a nova tela no protótipo isolado (versão 3) e, depois, na versão integrada da 6.11, inclusive a quebra de linha do resumo da Recorrência em 320 px. Avaliação manual final aprovada.
- **Implantação (02/11/2026):** primeira execução da 6.11 com o banco pessoal da autora aprovada: login, Início, navegação entre meses e a nova tela funcionaram. O banco continuou na versão 10, íntegro, sem migração e sem alteração nos registros financeiros (a única gravação foi a troca de tema, de Claro para Escuro, feita pela autora em Ajustes). Backups e cópias de recuperação preservados.

**Parcial e pendente**

- ~~**Validação manual:** a autora avaliou e aprovou a nova tela num protótipo isolado (versão 3, 02/11/2026). O código integrado foi verificado por testes automáticos e capturas, sem nova validação manual.~~ *Atualização (02/11/2026):* concluída na versão integrada (ver "Concluído").
- **Leitor de tela (Orca) e AT-SPI não testados** nesta versão.
- **Limitações visuais conhecidas, herdadas da Sino 6.10** (sem correção prevista): em 320 px, o botão Cancelar do rodapé pode quebrar em duas linhas e as ações do diálogo podem ficar empilhadas, sem sobreposição; em 320 e 360 px, os campos Mês e Ano do diálogo podem mostrar o texto cortado. O mesmo acontece no rodapé e no diálogo "Transformar em recorrente" de Editar conta; o corte de Mês e Ano também já existia na Nova conta da 6.10.

## Sino 6.10 — pagamentos parciais (30/10/2026)

**Publicada no GitHub em 30/10/2026** (etiqueta `sino-6.10`). Implementada e validada com ressalvas. Funcionalidade nova, fora das entregas E1–E18 do planejamento ([ERS v7.0](ERS_Controle_de_Contas_v7.0.md), regra 5.54 e migração v10 em 9.2).

**Concluído**

- **Pagar uma conta em partes:** nos Detalhes, "Registrar pagamento parcial", com valor e data. A conta continua Pendente (ou Atrasada) até os pagamentos somarem o valor; depois, fica paga, com a data do último pagamento lançado. Os Detalhes mostram valor, total pago, saldo devedor e o histórico de pagamentos.
- **Marcar como paga** registra o saldo que falta com a data de hoje; com pagamentos parciais, o Sino confirma antes o valor do saldo, nos Detalhes e em Início.
- **Desfazer sem apagar:** "Desmarcar como paga" de uma conta quitada com pagamentos pergunta se desfaz **o último pagamento** ou **todos**. O pagamento desfeito fica no histórico como estornado, com a data, e deixa de contar. Cada pagamento tem lápis (corrigir valor e data) e lixeira (desfazer); um registro estornado pode ser excluído de vez.
- **Editar conta reorganizado:** só os dados gerais, em duas colunas em janelas maiores, com um lápis em cada campo; recorrência num menu; Cancelar e Salvar numa barra fixa. Um resumo mostra o total pago e o saldo, com a prévia do saldo ao mudar o valor, sem salvar nada. O valor nunca fica abaixo do que já foi pago; aumentar o valor de uma conta quitada pergunta se a diferença fica paga ou em aberto. A data de pagamento saiu de Editar.
- **Recorrências protegem o que já foi pago:** em "Este mês em diante", as ocorrências seguintes com pagamentos mantêm o valor (novo valor) e o mês original (novo vencimento), com avisos no diálogo; mudanças que colocariam a ocorrência no mês de uma já paga, ou depois dela, são recusadas sem salvar nada. Alterar a frequência e encerrar a recorrência preservam as ocorrências com pagamentos.
- **Totais:** o pago de Início e do Gráfico inclui os pagamentos parciais; o total do mês não muda; o aviso dos próximos 7 dias soma o que falta pagar.
- **Contas pagas antes desta versão** continuam pagas, sem pagamentos individuais inventados.
- **Política de Privacidade — versão de 30/10/2026 (mudança relevante):** os itens 2, 3, 6, 8 e 10 passam a descrever os registros de pagamento (valor, data, tipo, data e hora do registro), as correções, os estornos, a exclusão desses registros e a permanência em backups. Classificação da autora: descreve dados tratados de forma nova (regra 5.53). Quem já usa o Sino aceita a nova versão no próximo login. Os Termos de Uso não mudaram.
- **Testes:** 1.595 testes automáticos aprovados, sem falhas, erros nem testes ignorados, em bancos temporários e sem acesso à rede.

**Banco de dados — leia antes de atualizar**

- Na primeira abertura, o Sino passa o banco da **versão 9 para a 10** (nova tabela de pagamentos; nada existente é alterado), depois de criar um **backup** em `database/backups/sino_pre_migracao_v10_….db`. Se algo falhar, nada muda.
- **A Sino 6.9.1 não abre um banco já atualizado** (mostra "Não foi possível abrir o Sino" e não grava nada). Para voltar a ela, é preciso **restaurar o backup** `sino_pre_migracao_v10_…`, que **não tem** o que foi registrado depois da atualização.
- Migração ensaiada só em cópias isoladas: cópia do banco atual, cópias dos backups, banco fictício, execução repetida, interrupção do processo no meio e abertura pela 6.9.1. O backup mais antigo da instalação (`sino_pre_migracao_v5_20260903_194647.db`) tem o formato anterior à versão 5 (v4.1) e, como já acontecia na 6.9.1, não é aberto diretamente.

**Parcial e pendente**

- **Validação manual parcial:** a autora aprovou o resumo e a edição de conta com pagamento parcial, o aviso de meses mantidos numa recorrência e a recusa de valor abaixo do pago. As demais telas, temas, larguras, o teclado e o foco foram verificados por testes automáticos e capturas, **sem** validação manual.
- **Leitor de tela (Orca) não testado.** A acessibilidade desta versão **não** está declarada validada.
- **Data de pagamento de contas pagas antes desta versão:** sem acesso direto. Existe um caminho indireto, que não é uma solução escolhida: "Desmarcar como paga" e registrar um pagamento com o valor total e a data desejada (a conta passa a ter um pagamento registrado). As alternativas continuam adiadas por decisão da autora, nenhuma aprovada para implementação.
- **Desempenho:** abaixo de 2 s nas medições com 1.000 contas, inclusive com pagamentos parciais; no pior caso (1.000 contas num único mês), abrir esse mês em Início continua acima de 2 s na janela real (cerca de 2,15 s), limitação já conhecida ([desempenho](desempenho-v6.md)). O script `tests/medir_desempenho.py` não funciona com esta versão e foi substituído, nas medições, por um script externo.
- **Ordem das parcelas:** uma ocorrência movida com "Somente este mês" para depois da seguinte continua com o número de parcela original (comportamento anterior a esta versão).
- **Revisão jurídica** dos Termos e da Política, inclusive da versão de 30/10/2026, continua pendente.

## Sino 6.9.1 — nomes acessíveis nos botões só de ícone (24/10/2026)

**Publicada no GitHub em 24/10/2026**, num único commit na `main`. Versão de correção, sem funcionalidade nova ([ERS v7.0](ERS_Controle_de_Contas_v7.0.md), RNF14 e 5.52).

- **Nomes para leitores de tela:** botões que só mostravam um ícone passam a informar o próprio nome: as setas "Mês anterior" e "Próximo mês" em Início, "Ano anterior" e "Próximo ano" no seletor de mês e ano, "Período anterior" e "Próximo período" no Gráfico, "Voltar", "Escolher data", "Nova categoria" e as ações de cada categoria, com o nome dela. Os dois "Editar" de Ajustes passam a se chamar "Editar nome" e "Editar e-mail".
- **Ações das contas em Início:** o lápis e o botão de pagamento de cada conta são lidos com o nome e o vencimento da conta, como "Editar conta Luz, vencimento 28/10/2026" e "Marcar Luz, vencimento 28/10/2026, como paga". Quando duas contas têm o mesmo nome e o mesmo vencimento, os nomes indicam a posição na lista ("1 de 2", "2 de 2").
- **Aparência:** sem mudança. Telas comparadas antes e depois nos temas Claro e Escuro, em várias larguras de janela, idênticas.
- **Desempenho:** medido também na janela real, com 1.000 contas ([desempenho](desempenho-v6.md)). Abaixo de 0,6 s com as contas distribuídas; **no pior caso** (1.000 contas num único mês), abrir esse mês em Início continua acima de 2 s (RNF06 não atendido nesse caso; tratamento pendente de decisão).
- **Testes:** 1.302 testes automáticos do aplicativo aprovados, sem falhas nem erros, em bancos temporários e sem acesso à rede. Verificação com a tecnologia assistiva do Linux (AT-SPI) e pelo teclado numa cópia isolada, com dados fictícios.
- **Continua pendente (RNF14 parcial):** outros controles da interface ainda sem foco ou sem nome (painéis clicáveis, interruptores, paleta de cores, seletor de emojis, calendário nativo e gráficos); o leitor de tela real não foi testado.
- **Sem mudanças** no banco de dados (nenhuma migração), nas regras, nos Termos de Uso ou na Política de Privacidade.

## Sino 6.9 — correção da E11 e E12: seletor de mês acessível e comparativo por categoria (23/10/2026)

~~**Ainda não publicada.**~~ *Atualização (23/10/2026):* **publicada no GitHub em 23/10/2026**, nos commits `1141d68` (correção da E11) e `6e3241c` (E12). Inclui a correção da E11 ([ERS v7.0](ERS_Controle_de_Contas_v7.0.md), regra 5.44, M3) e, depois, a E12 (gráfico de colunas, M7), ~~ainda não iniciada~~ *atualização (23/10/2026):* implementada e validada, ainda sem publicação.

- **Comparativo por categoria (E12):** na tela Gráfico, um novo cartão logo depois de "Gastos por categoria" mostra uma coluna por categoria do mês ou do ano, com as mesmas cores e a mesma ordem da rosca, o valor em reais acima de cada coluna e o nome completo abaixo (em até duas linhas). Cada categoria ocupa só o espaço de que precisa; quando não cabem todas, o gráfico rola na horizontal (por exemplo, com Shift + roda do mouse). Os nomes podem ser alcançados pelo teclado (Tab e Shift+Tab), que traz cada um para a vista; Enter, clique ou toque mostram o nome e o valor completos num aviso. O cartão não aparece em períodos sem contas. Testes: 126 testes automáticos específicos aprovados depois da versão final (~~a suíte completa será repetida antes da publicação~~ suíte completa repetida depois da versão final: 1264 de 1264 aprovados); validação manual numa cópia isolada, com dados fictícios, concluída, com 19 e 31 categorias, nos temas Claro e Escuro (31 categorias no Escuro e barra de rolagem confirmadas pela autora). Ainda não verificados: escala de texto, touchpad e leitor de tela real.

- **Seletor de mês e ano (correção da E11):** o botão que abre o seletor e cada mês do diálogo passam a informar o próprio nome no próprio botão, em vez de num elemento separado em volta dele. O nome do botão de abertura acompanha o mês exibido; cada mês informa também se é o mês exibido (selecionado). Nada muda na aparência nem no uso.
- **Testes:** 1197 testes automáticos do aplicativo aprovados, em bancos temporários e sem acesso à rede; a verificação de contraste passou a considerar o fundo dos próprios botões. Validação manual numa cópia isolada, com dados fictícios: testes 1 a 6 aprovados pela autora. A inspeção com a ferramenta de acessibilidade do Linux (AT-SPI) confirmou o nome do botão de abertura, mas **não** conseguiu verificar diretamente os nomes nem a seleção dos 12 meses dentro do diálogo; a causa (possível limitação do Flet/Flutter no Linux) não foi confirmada, e não houve teste com leitor de tela real. Essa verificação continua pendente. Evidência bruta não preservada; resultado consta do checkpoint de 22/10/2026.
- **Continua pendente (anterior a esta correção):** as setas de mês anterior e próximo, em Início, ainda não têm nome para leitores de tela. *Atualização (24/10/2026): resolvida na Sino 6.9.1 (acima).*
- **Sem mudanças** no banco de dados (nenhuma migração), nos Termos de Uso ou na Política de Privacidade.

## Sino 6.8 — E9 e E10: espaços invisíveis no e-mail e na senha; contas em janelas estreitas (16/10/2026)

Entrega conjunta da [ERS v7.0](ERS_Controle_de_Contas_v7.0.md) (regras 5.40 a 5.42, M1, e 5.52, M11), implementada em 16/10/2026. ~~**Ainda não publicada:**~~ validação manual concluída em 16/10/2026 (15 de 15 testes aprovados); na data deste registro, o commit e a publicação no GitHub estavam pendentes. *Atualização (16/10/2026):* publicada no GitHub em 16/10/2026, no commit `cc2395c`.

- **E-mail (E9):** espaços e caracteres invisíveis digitados sem querer no começo ou no fim do e-mail (por exemplo, ao colar o endereço) são removidos em Entrar, Criar conta, "Esqueci minha senha" e na troca de e-mail; ao enviar, o campo mostra o e-mail já limpo. Nada é removido do meio: se houver um desses caracteres no meio, aparece "Remova os espaços ou caracteres invisíveis do meio do e-mail.".
- **Senha (E9):** a senha continua sendo conferida exatamente como foi digitada. Se ela for recusada e tiver um espaço ou caractere invisível no começo ou no fim, aparece também "Verifique se há espaços ou caracteres invisíveis no início ou no fim da senha.". Senhas novas não podem conter espaços nem caracteres invisíveis, em nenhuma posição.
- **Contas em janelas estreitas (E10):** em Início, Ver status e Contas em atraso, quando a janela fica estreita, cada conta passa a mostrar o nome numa linha própria, inteiro, e o valor, o status e os botões logo abaixo. No tamanho padrão da janela, nada muda.
- **Testes:** 1188 testes automáticos do aplicativo aprovados (42 novos), em bancos temporários e sem acesso à rede. Validação manual numa cópia isolada, com banco próprio e dados fictícios, feita pela autora: **15 de 15 testes aprovados** (e-mail e senha com espaços e caracteres invisíveis; contas em janelas estreitas, nos temas Claro e Escuro).
- **Sem mudanças** no banco de dados (nenhuma migração), nos e-mails e senhas já gravados, no serviço de códigos, nos Termos de Uso ou na Política de Privacidade.
- **Continua valendo:** o Sino segue sem liberação pública; o envio de códigos continua restrito aos endereços autorizados da autora (Sino 6.3, abaixo).

## Sino 6.7 — E8 e E11: calendários em português e seletor de mês e ano (16/10/2026)

Entrega conjunta da [ERS v7.0](ERS_Controle_de_Contas_v7.0.md) (regras 5.47, M6, e 5.44, M3), implementada em 16/10/2026. ~~**Ainda não publicada:**~~ validação manual concluída em 16/10/2026 (24 de 24 testes aprovados); na data deste registro, o commit e a publicação no GitHub estavam pendentes. *Atualização (16/10/2026):* publicada no GitHub em 16/10/2026, no commit `feat: release Sino 6.7 calendars and month selector` (identificador no histórico do Git).

- **Calendários (E8):** os calendários de Nova conta e Editar conta (vencimento e data de pagamento) passam a aparecer em **português do Brasil**, com a semana começando no **domingo** e os textos "Selecione a data", "Cancelar" e "OK". O número do **dia de hoje** fica legível mesmo quando também é o dia selecionado.
- **Digitação da data:** continua pelo lápis do calendário, no formato **dd/mm/aaaa**, com barras; o campo se chama "Data (dd/mm/aaaa)" e as mensagens de erro estão em português. A inclusão automática das barras foi analisada e não entrou nesta versão (o calendário nativo usado pelo Sino não permite).
- **Seletor de mês e ano (E11):** em Início, tocar no mês e ano ("Outubro 2026 ▾") abre um diálogo com o ano e os 12 meses; escolher um mês vai direto para ele. **"Mês atual"** volta para o mês de hoje e **"Cancelar"** fecha sem mudar nada. As setas de mês continuam funcionando como antes.
- **Destaques:** o mês exibido aparece com fundo verde; o mês de hoje, com contorno.
- **Anos disponíveis:** do primeiro ano com contas (ou do ano atual) até o último ano com contas (ou cinco anos à frente), incluindo sempre o ano exibido.
- **Recorrências:** as contas de meses futuros das séries sem término continuam sendo criadas só quando o mês é aberto; abrir o seletor, trocar o ano ou cancelar não cria nada.
- **Acessibilidade e temas:** seletor acessível pelo teclado e com nomes para leitores de tela; legível nos temas Claro e Escuro.
- **Testes:** 1146 testes automáticos do aplicativo aprovados (35 novos), em bancos temporários e sem acesso à rede. Validação manual numa cópia isolada, com banco próprio e dados fictícios, feita pela autora: **24 de 24 testes aprovados** (11 dos calendários e 13 do seletor de mês e ano, inclusive com a janela estreita, de cerca de 380 px), sem nenhuma anomalia.
- **Sem mudanças** no banco de dados (nenhuma migração), nos Termos de Uso, na Política de Privacidade ou no serviço de códigos.
- **Continua valendo:** o Sino segue sem liberação pública; o envio de códigos continua restrito aos endereços autorizados da autora (Sino 6.3, abaixo).

## Sino 6.6 — E7: orientação para quem ainda não tem contas (16/10/2026)

Sexta entrega com código da [ERS v7.0](ERS_Controle_de_Contas_v7.0.md) (regra 5.43, M2), implementada e validada em 16/10/2026. Na data deste registro, o commit e a publicação no GitHub ainda estavam pendentes. *Atualização (16/10/2026):* publicada no GitHub no commit `de06c4eaa2990cfb34a94d55da62a73d896f4e00`.

- **O que muda:** quem ainda não tem nenhuma conta, em nenhum mês, passa a ver em Início a orientação **"Registre suas primeiras contas e tenha tudo sob controle."**, com um ícone de adicionar, no lugar de "Suas contas estão em dia!" (que não fazia sentido para quem nunca cadastrou nada). A lista do mês deixa de mostrar "Nenhuma conta neste mês." nesse caso.
- **Só informativa:** a orientação não é um botão e não abre nada; as contas continuam sendo cadastradas pelo botão "+".
- **Quem já tem contas:** nada muda. Num mês vazio, continuam "Nenhuma conta neste mês." e os avisos de sempre ("Suas contas estão em dia!" ou "Você possui contas em atraso!").
- **Sempre pelos dados atuais:** ao cadastrar a primeira conta, a orientação some; se todas as contas forem excluídas, ela volta.
- **Temas:** legível nos temas Claro e Escuro.
- **Testes:** 1111 testes automáticos do aplicativo aprovados (14 novos), em bancos temporários e sem acesso à rede. Validação manual numa cópia isolada, com banco próprio e dados fictícios, depois removida: 7 de 7 cenários aprovados pela autora.
- **Sem mudanças** no banco de dados (nenhuma migração; só uma consulta nova, de leitura), nos Termos de Uso, na Política de Privacidade ou no serviço de códigos.
- **Continua valendo:** o Sino segue sem liberação pública; o envio de códigos continua restrito aos endereços autorizados da autora (Sino 6.3, abaixo).

## Sino 6.5 — E6: descrição de até 1000 caracteres (16/10/2026)

Quinta entrega com código da [ERS v7.0](ERS_Controle_de_Contas_v7.0.md) (regra 5.45, M4), implementada e validada em 16/10/2026. Na data deste registro, o commit e a publicação no GitHub ainda estavam pendentes. *Atualização (16/10/2026):* publicada no GitHub no commit `3fc862b9fae5bd8fa787553b1d7f55dc41113e1c`.

- **O que muda:** a descrição de uma conta pode ter até **1000 caracteres** (antes, 500). Cada caractere percebido conta como um, inclusive emojis compostos, bandeiras e letras acentuadas.
- **Campo maior:** em Nova conta e Editar conta, o campo de descrição começa com 2 linhas e cresce até 8; depois da oitava linha, ele rola por dentro. O contador passa a mostrar "x/1000", e a dica, "Até 1000 caracteres".
- **Em todas as contas:** vale para contas únicas e recorrentes, tanto em "Somente este mês" quanto em "Este mês em diante". Em Detalhes, a descrição continua aparecendo inteira, com as quebras de linha.
- **Continua igual:** espaços e quebras de linha nas pontas são removidos ao salvar; nada é cortado automaticamente; além do limite, a digitação é recusada com o aviso "Limite atingido" e o som curto.
- **Compatibilidade:** uma descrição com mais de 500 caracteres, salva nesta versão, aparece inteira se a conta for aberta numa versão anterior do Sino (limite de 500), mas só pode ser salva lá depois de reduzida a 500. Nesta versão, o limite é 1000: uma descrição antiga acima de 1000 continua aparecendo inteira e só pode ser salva depois de reduzida a 1000.
- **Testes:** 1097 testes automáticos do aplicativo aprovados (15 novos), em bancos temporários e sem acesso à rede. Validação manual numa cópia isolada, com banco próprio e dados fictícios, depois removida: 7 de 7 cenários e 30 de 30 verificações aprovados pela autora, nos temas Claro e Escuro.
- **Sem mudanças** no banco de dados (nenhuma migração), nos Termos de Uso, na Política de Privacidade ou no serviço de códigos.
- **Continua valendo:** o Sino segue sem liberação pública; o envio de códigos continua restrito aos endereços autorizados da autora (Sino 6.3, abaixo).

## Sino 6.4 — E5: contador do nome do usuário oculto (16/10/2026)

Quarta entrega com código da [ERS v7.0](ERS_Controle_de_Contas_v7.0.md) (regra 5.46, M5), implementada e validada em 16/10/2026. Na data deste registro, o commit e a publicação no GitHub ainda estavam pendentes. *Atualização (16/10/2026):* publicada no GitHub no commit `c2961587d7f7868efcb7b58ade1e7f73cf8178b3`.

- **O que muda:** o contador "x/70" deixa de aparecer no campo de nome do **Cadastro** ("Nome completo") e de **Editar nome**, em Ajustes. Ele fica oculto o tempo todo, inclusive perto do limite.
- **Continua igual:** o limite de 70 caracteres (cada emoji conta como um), a recusa de qualquer caractere além disso, o aviso "Limite atingido" e o som curto, a mensagem para um nome antigo acima do limite (que aparece inteiro e só pode ser salvo depois de reduzido) e a validação ao salvar.
- **Outros campos:** os contadores do nome da conta, da descrição e do nome da categoria continuam visíveis.
- **Testes:** 1082 testes automáticos do aplicativo aprovados (12 novos), em bancos temporários e sem acesso à rede. Validação manual numa cópia isolada, com banco próprio e dados fictícios: 7 de 7 cenários aprovados pela autora, nos temas Claro e Escuro, sem problema visual.
- **Sem mudanças** no banco de dados (nenhuma migração), nos Termos de Uso, na Política de Privacidade ou no serviço de códigos.
- **Continua valendo:** o Sino segue sem liberação pública; o envio de códigos continua restrito aos endereços autorizados da autora (Sino 6.3, abaixo).

## Sino 6.3 — E4: envio real em produção restrita (encerrada em 15/10/2026; versão registrada em 16/10/2026)

Terceira entrega com código da [ERS v7.0](ERS_Controle_de_Contas_v7.0.md) (regra 5.49, M8). A E4 foi **encerrada operacionalmente em 15/10/2026** pela autora, com ressalvas, e a versão **Sino 6.3** foi **registrada formalmente em 16/10/2026**. Ela corresponde ao código da E4 já publicado no GitHub (até o commit `db00f44`); o registro não envolve nova implantação e foi publicado no GitHub em 16/10/2026 (`a57d73f`).

- **O que muda para quem usa o Sino:** o aplicativo passa a confirmar e-mails pelo serviço de códigos definitivo, em **produção restrita**: só os endereços autorizados da autora recebem códigos. Para qualquer outro endereço, o cadastro e a troca de e-mail mostram "O envio de códigos está restrito nesta fase do Sino." e a recuperação de senha mantém a resposta neutra, sem envio. O login de contas existentes continua local.
- **Sem liberação pública:** o Sino continua sendo um projeto de portfólio e de uso pessoal da autora; a disponibilização a outras pessoas (M8 para terceiros, M14) continua pendente.
- **Ressalvas:** a meta original de desempenho do serviço (P43) continua **não atendida**, com risco aceito só para a produção restrita; revisão jurídica dos Termos e da Política pendente.
- **Sem mudanças** no banco de dados (continua na versão 9). Os Termos e a Política em vigor são os da versão de 13/10/2026, com novo aceite (seção abaixo).
- O detalhamento da preparação, dos testes e da implantação fica preservado abaixo, como registrado em cada data.

*Registro de 14/10/2026 (histórico, antes da produção restrita):* situação da E4: o **T1** (ambiente remoto de testes, sem Resend) está **encerrado** (12/10/2026). O **T2** (primeiro envio real de e-mail pela Resend) foi **implantado em 13/10/2026** num Worker temporário, e os e-mails reais foram entregues a **um único endereço autorizado**, numa cópia isolada do app. Os testes terminaram em 14/10/2026, e o ambiente temporário foi **desmontado no mesmo dia**. **A E4 não está concluída**: ainda faltam publicar o serviço definitivo, em uso restrito, e configurar o aplicativo para ele. O serviço não foi validado para uso amplo (produção). O aplicativo normal não mudou e nenhuma versão nova foi lançada.

### Publicado no GitHub em 13/10/2026 (commit `65a6b9d`): Termos de Uso e Política de Privacidade, versão de 13/10/2026 (mudança relevante)

Textos atualizados em preparação para o T2, aprovados pela autora (P41). Eles descrevem o funcionamento planejado do serviço real e não afirmam que ele já está em uso.

- **Termos, itens 1, 2, 4 e 9:** a exceção da confirmação por código passa a citar o serviço real, operado pela desenvolvedora, e o provedor de envio; o item 2 registra a versão aceita nas contas criadas a partir de 06/10/2026; o item 4 descreve a fase restrita de testes (só endereços autorizados recebem códigos), o remetente `nao-responda@envios.appsino.com.br` e que os e-mails nunca pedirão a senha; o item 9 inclui pedidos sobre dados pessoais e as respostas aos e-mails de código.
- **Política, itens 1, 2, 7, 8, 10 e 12:**
  - item 2: o Sino não pede a localização do dispositivo; o IP recebido pelo serviço pode permitir inferir uma localização aproximada, e o serviço o usa só para limitar abusos, guardando apenas um resumo;
  - item 7: quem opera o serviço; fase restrita; hospedagem na Cloudflare (Durable Objects, que podem ficar fora do Brasil; restauração possível dentro de 30 dias; Workers Logs e Traces desligados na configuração prevista); envio pela Resend (sem rastreamento de abertura e de cliques; região de envio São Paulo, dados guardados nos Estados Unidos; 30 dias de retenção e cópias de segurança por 7 dias; conteúdo visível no painel, inclusive os códigos; amostra analisada para segurança; lista oficial de suboperadores); transferência internacional;
  - itens 8, 10 e 12: canal para pedidos sobre os dados do serviço e dos provedores; prazos dos provedores; contato acompanhado pela desenvolvedora, com mensagens tratadas pelo Google (Gmail).
- **Classificação da autora:** relevante nos dois documentos, porque muda o compartilhamento com provedores, a retenção, a localização e a transferência internacional dos dados e identifica quem opera o serviço. Todos os usuários existentes aceitam a nova versão no próximo login; novos cadastros registram a versão de 13/10/2026.
- As versões de 04/10/2026 e de 06/10/2026 ficam preservadas em [`docs/legal/`](legal/).
- **Conferências nos painéis (13/10/2026):** os Logs e Traces desligados foram conferidos na Cloudflare antes do primeiro envio real; o rastreamento desligado e o TLS foram conferidos na Resend antes do primeiro envio (segundo a autora, conforme o histórico das conversas) e conferidos de novo depois dos testes.
- **Fontes oficiais (14/10/2026):** as páginas públicas da Resend e da Cloudflare citadas na Política foram conferidas de novo, sem divergência com o texto; alguns pontos dependem de contrato ou de configuração e não podem ser comprovados por essas páginas.
- **Pendente:** revisão jurídica antes de terceiros.

### Preparação técnica do T2 (código e documentação)

Preparada e revisada em 13/10/2026 (P42), com auditoria de segurança e correções, e publicada no GitHub (commit `00b45da`).

- **E-mails de código** (no envio real; até agora, só no T2 restrito): o rodapé passa a ser "Esta é uma mensagem automática do Sino. Precisa de ajuda? Entre em contato: sino.lembrete.contas@gmail.com", e as respostas vão para esse endereço (Reply-To). Remetente aprovado: `Sino <nao-responda@envios.appsino.com.br>`.
- **Serviço:** remetente e Reply-To obrigatórios, sem valor padrão (sem eles, o serviço responde indisponível e não chama a Resend); entrada temporária do T2 com um token exclusivo, além da lista de destinatários; configuração própria (`servidor/wrangler.t2.jsonc`) com registros, rastreamento e URLs de prévia desligados e armazenamento separado. O serviço de produção continua sem publicação.
- **Aplicativo:** só uma cópia isolada, aberta por ferramenta própria, recebe o token, pelo ambiente do processo. A instalação normal do Sino não muda: sem a variável, as requisições são as mesmas de antes.
- **Ferramentas locais:** `servidor/ferramentas/t2_segredos.py` (segredos exclusivos do T2, em pasta privada, com a chave da Resend só digitada num terminal) e `servidor/ferramentas/t2_app.py` (cópia isolada de uma revisão publicada, com banco próprio, e remoção controlada).
- **Testes:** 1034 do aplicativo e 246 do serviço aprovados, com dados fictícios, sem rede e sem abrir o aplicativo.
- **Ambiente temporário:** usado nos testes de 13 e 14/10/2026 e desmontado em 14/10/2026.

### Testes reais do T2 (13 e 14/10/2026; uso restrito, um endereço autorizado)

- **Aprovados em 13/10:** quatro e-mails reais entregues; cadastro confirmado por código; recuperação de senha com código incorreto recusado (4 tentativas restantes) e código correto aceito, cancelada sem trocar a senha; reenvio liberado depois de 60 segundos, com o código novo aceito; cadastro com endereço fora da lista recusado com a mensagem de restrição; recuperação para endereço sem conta com resposta neutra e nenhum e-mail.
- **Aprovados em 14/10** (mais quatro e-mails, oito no total, todos com entrega confirmada no painel da Resend): depois do reenvio, o código antigo deixa de valer; depois de cinco códigos errados, nem o código certo é aceito; os e-mails trazem o remetente, o texto e o rodapé aprovados, sem links, e as respostas vão para o contato do projeto.
- **Aprovado em parte:** código vencido. Depois de cerca de 11 minutos, o próprio aplicativo recusou o código, sem consultar o serviço. A recusa pelo serviço depois de 10 minutos é coberta pelos testes automáticos, mas não foi vista diretamente neste teste.
- **Fora desta fase:** a troca de e-mail não foi testada com envio real, por decisão da autora; ela é coberta pelos testes automáticos e já foi validada em demonstração (Sino 6.2).
- **Autenticação dos e-mails:** o primeiro e-mail falhou no DMARC, sem causa confirmada; o segundo passou em SPF, DKIM e DMARC, depois da publicação de um registro DMARC para o domínio de envio.
- **Desempenho:** o tempo de CPU por requisição ficou acima da meta original do projeto em parte da pequena amostra, sem erros nas métricas gerais do painel (que não mostram cada requisição individualmente); no fim dos testes, a mediana ficou pouco abaixo da meta. A continuidade dos testes seguiu um critério operacional revisado, e o desempenho para uso amplo (produção) não foi validado.
- **Encerramento (14/10/2026):** o Worker temporário foi excluído, a chave da Resend foi apagada, a cópia isolada e os arquivos privados de teste foram removidos, e a sessão do Wrangler foi encerrada. O domínio de envio e o seu registro DMARC de monitoramento foram mantidos para a próxima fase. O domínio principal está sem registro DMARC, por motivo ainda não identificado; isso será investigado.
- **O que falta para concluir a E4:** publicar o serviço definitivo em uso restrito e configurar o aplicativo para ele.

### Otimização do serviço de códigos (O1; publicada no GitHub em 14/10/2026, commit `981d1e8`)

- **O que mudou:** o serviço de códigos passou a assinar as autorizações com a criptografia nativa do ambiente da Cloudflare, em vez de uma biblioteca em JavaScript. As autorizações continuam **idênticas** às anteriores: o aplicativo, o contrato do serviço e as configurações não mudaram, e nada muda para quem usa o Sino.
- **Por quê:** reduzir o trabalho do serviço, porque o tempo de CPU medido no T2 ficou acima da meta original do projeto em parte da amostra.
- **Testes:** 254 do serviço e 1034 do aplicativo aprovados, com dados fictícios; assinaturas idênticas às da versão anterior em 200 casos de teste e no ambiente local que simula a Cloudflare.
- **Tamanho:** o pacote do serviço ficou cerca de 46% menor no teste local. Isso não comprova, sozinho, que o serviço ficou mais rápido na Cloudflare.
- **Ressalvas:** um teste antigo de carga, executado localmente, passa só em parte das execuções, tanto antes quanto depois desta mudança, provavelmente por limitação do simulador (não comprovado). O desempenho real só será conhecido depois de medir o serviço publicado.
- **Situação:** o serviço definitivo ainda não foi publicado; esta mudança não envolveu nenhum deploy. A E4 continua em andamento.

### Preparação da produção restrita (decisões 5 e 6; 15/10/2026, ainda sem publicação)

- **Segredos:** os segredos do serviço definitivo serão novos, guardados no armazenamento de segredos da Cloudflare e nunca no repositório. A autora guarda cópias de recuperação das duas chaves principais no gerenciador de senhas dela. O serviço definitivo usa um identificador de chave próprio, diferente dos ambientes de teste. Arquivos de ambiente (`.env`) ficam fora do Git.
- **Registros:** os registros detalhados e o rastreamento da Cloudflare continuam desligados, como já informa a Política de Privacidade; o acompanhamento usa só números agregados dos painéis.
- **Ferramenta:** nova ferramenta local para preparar e conferir os segredos sem mostrá-los. Testada só com dados fictícios; nenhum segredo real foi gerado.
- **Testes:** 260 do serviço e 1064 do aplicativo aprovados.
- **Situação (na preparação):** nada foi publicado; o endereço definitivo dependia da disponibilidade do nome na Cloudflare. *Atualização:* publicado em 15/10/2026 (seção abaixo).

### Produção restrita publicada e validada (15/10/2026; uso só da autora)

- **Serviço definitivo:** o serviço de códigos foi publicado na Cloudflare em `https://sino-servico-codigos.appsino.workers.dev`, nos planos gratuitos da Cloudflare e da Resend. Por enquanto, só **dois endereços da autora** podem receber códigos; o Sino continua **sem liberação para outras pessoas**.
- **Aplicativo:** passa a usar o serviço definitivo, com a chave pública própria da produção (commit `db00f44`, publicado no GitHub). Os ambientes de desenvolvimento e de teste continuam podendo indicar outro serviço pelas variáveis de ambiente. Para abrir o app, use o ambiente do projeto (`.venv`): sem o pacote `cryptography`, a confirmação por e-mail aparece como indisponível. Testes: 1070 do aplicativo aprovados, sem acesso à rede.
- **Testes reais:** primeiro cadastro definitivo da autora, com o código recebido por e-mail e aceito; endereço fora da lista recusado no cadastro e na troca de e-mail, sem envio; código vencido recusado pelo próprio serviço depois de 10 minutos; dois e-mails entregues, confirmados no painel da Resend.
- **Desempenho:** o tempo de CPU por requisição ficou acima da meta original do projeto em parte da pequena amostra (mediana abaixo da meta; nenhum erro). A autora aceitou esse risco só para o uso restrito atual, a reavaliar antes de qualquer liberação a terceiros.
- **Sem mudanças** nos Termos de Uso, na Política de Privacidade ou no banco de dados (o primeiro cadastro usou o banco já existente, versão 9).
- **Encerramento da implantação (15/10/2026):** os arquivos locais com os segredos da implantação foram apagados (a cópia de recuperação criptografada foi conferida antes, com cópia externa), a sessão local da Cloudflare foi encerrada e os registros locais da ferramenta foram removidos. A proteção do domínio `appsino.com.br` contra e-mails falsificados (DMARC `p=reject`) foi restaurada; o domínio de envio continua com uma política de monitoramento nesta fase.
- **E4 encerrada (15/10/2026):** a autora encerrou formalmente esta etapa. O envio real de códigos funciona só para os endereços autorizados; o Sino continua **sem liberação para outras pessoas**, e a meta original de desempenho continua não atendida (risco aceito só para o uso restrito).
- **Pendente (antes de liberar a terceiros):** desempenho, limites e proteção contra abuso, monitoramento e alertas, avaliação de planos pagos e custos (nenhuma contratação aprovada), retenção dos provedores, revisão jurídica, política DMARC do domínio de envio e ampliação segura dos destinatários. ~~Lançamento formal de uma versão do app~~: feito em 16/10/2026 (Sino 6.3, acima).

## Sino 6.2 — publicada em 07/10/2026 (E3: restrição de destinatários)

Segunda entrega com código da [ERS v7.0](ERS_Controle_de_Contas_v7.0.md) (regra 5.49, P39, contrato v1.1). A publicação é **do código no GitHub**: o serviço de códigos continua sem deploy, não há envio real de e-mails e o Sino não foi liberado para terceiros (E4 e seção 11.3 da ERS). Suítes: 950 testes do aplicativo e 215 do serviço aprovados, em bancos temporários e ambientes isolados. Validação manual no modo de demonstração, só com endereços fictícios e a caixa local: as mensagens foram observadas pela autora, e os efeitos (duas mensagens na caixa, a conta criada e o e-mail alterado, nenhuma conta dos pedidos recusados) foram conferidos nos arquivos da demonstração.

- **Envio restrito:** no cadastro e na alteração de e-mail, um endereço fora da lista do serviço recebe "O envio de códigos está restrito nesta fase do Sino." (no pedido, no reenvio e na confirmação do código). Nada é gravado.
- **Recuperação de senha:** continua com a mesma mensagem neutra; nada é enviado a endereços fora da lista.
- **Modo de demonstração:** aceita só três endereços fictícios (`pessoa1@demonstracao.invalid`, `pessoa2@…` e `pessoa3@…`), mostrados no terminal e num arquivo de orientação; as mensagens continuam só na caixa local. Pastas de demonstração antigas não são reaproveitadas.
- **Sem mudanças** no banco de dados, nos Termos de Uso ou na Política de Privacidade.
- **Concluído:** E3 inteira. **Pendente para as próximas entregas:** envio real em ambiente restrito (E4), com textos atualizados e novo aceite; revisão jurídica.

## Sino 6.1 — publicada em 06/10/2026 (E2: versões e aceite dos Termos e da Política)

Primeira entrega com código da [ERS v7.0](ERS_Controle_de_Contas_v7.0.md) (regra 5.53). Suíte com 926 testes aprovados. Validação visual em cópia isolada aprovada: leitura dos documentos, novo aceite com "Sair" e "Aceitar", e aviso de ajuste menor (com uma versão fictícia, só para o teste).

- **Versões dos documentos:** os Termos de Uso e a Política de Privacidade mostram a versão vigente ("Versão de 06/10/2026"). Os textos de cada versão ficam guardados em [`docs/legal/`](legal/); a de 04/10/2026 é a primeira registrada.
- **Registro do aceite:** no cadastro, o Sino registra qual versão de cada documento foi aceita, com data e hora. Também registra a ciência de um aviso de ajuste menor ("Entendi"), que não equivale a um aceite.
- **Mudanças futuras:**
  - mudança relevante: no próximo login, uma tela mostra o resumo e pede o novo aceite ("Aceitar" ou "Sair"); sem aceite, não é possível entrar;
  - ajuste menor: só um aviso, sem bloquear.
- **Banco de dados:** na primeira abertura, o banco é atualizado para a versão 9, com uma cópia de segurança automática antes. Os dados existentes não mudam.
- **Concluído:** E2 inteira. **Pendente para as próximas entregas:** envio real de e-mails (E3 e E4), com nova versão relevante dos textos e novo aceite; revisão jurídica.

### Termos de Uso e Política de Privacidade (versão de 06/10/2026, mudança relevante)

- **Termos, item 8:** cada versão é identificada pela data; o Sino registra a versão aceita no cadastro; mudanças relevantes pedem novo aceite e ajustes menores geram aviso.
- **Política, itens 2, 3, 8, 10 e 11:** descrevem os registros de aceite e de ciência dos documentos, para que servem, que são apagados na exclusão da conta e que podem continuar nas cópias de segurança já feitas; e como funcionam as versões.
- **Classificação da autora:** relevante, porque introduz registros de dados antes não descritos.
  - Quem já tem conta aceita a nova versão no próximo login.
  - O aceite original continua registrado só pela data, sem versão.
  - As versões de 04/10/2026 ficam preservadas em `docs/legal/`.

## Licença: MIT + Commons Clause (decidida em 06/10/2026; vale a partir do commit que a introduz)

Mudança só de licença: o funcionamento do aplicativo, o banco e os Termos de Uso não mudam, e não há nova versão do aplicativo.

- **Nova licença:** licença MIT com a condição "Commons Clause" v1.0, com os textos oficiais sem alteração (veja o [`LICENSE`](../LICENSE)). **Não é uma licença open source:** o código-fonte está disponível, mas o direito de vender o Sino não é concedido.
- **Continua permitido:** usar, estudar, copiar, modificar e redistribuir, inclusive versões modificadas, mantendo os avisos de licença.
- **Não concedido:** fornecer a terceiros, mediante pagamento ou outra contrapartida, um produto ou serviço cujo valor derive inteira ou substancialmente da funcionalidade do Sino. Cobranças por hospedagem, consultoria ou suporte relacionados ao Sino só entram nessa condição quando o valor do serviço deriva inteira ou substancialmente da funcionalidade do Sino; serviços que não se enquadram nisso não são afetados por ela. Para o que se enquadra, é preciso autorização da autora.
- **Alcance:** código, testes, ferramentas, documentos e imagens de autoria da autora neste repositório. Componentes de terceiros mantêm as próprias licenças.
- **Versões anteriores:** até o commit `a8302c2`, inclusive, o repositório foi distribuído somente sob a licença MIT. Quem obteve essas versões mantém, sobre elas, as permissões da MIT.
- **Revisão jurídica:** pendente (ERS v7.0, seção 13.4).

## v6.0 — concluída para portfólio e demonstração local (04/10/2026)

Todas as funcionalidades da v6.0 estão implementadas e verificadas no
computador da autora (suíte do aplicativo com 879 testes aprovados). Situação
completa na [ERS v6.0, seção 13.6](ERS_Controle_de_Contas_v6.0.md#136-encerramento-da-v60-para-portfólio-04102026).

- **Parcial:** cadastro, alteração de e-mail e recuperação de senha por código
  funcionam com o serviço de códigos no próprio computador; a entrega real de
  e-mails não foi validada. Contraste (RNF09) medido nos testes em todas as
  telas, campos, barras e estados principais, com limites registrados na ERS.
  Desempenho com 1.000 contas [medido](desempenho-v6.md) abaixo de 2 s na
  consulta ao banco e na montagem das telas, sem a renderização da janela.
  Termos de Uso e Política de Privacidade integrados ao app e aprovados pela
  autora em 04/10/2026 para portfólio e demonstração local; revisão jurídica
  pendente.
- **Correção:** na tela Categorias, a inicial de uma categoria sem emoji passa
  a ser escrita em branco ou preto, o que for mais legível sobre a cor da
  categoria (antes, sempre em branco).
- **Correção:** na Tela Principal, o botão "+" fica numa faixa própria acima da
  barra de navegação, com o mesmo estilo, e não cobre mais "Ver status" nem os
  botões das linhas.
- **Limitações conhecidas:** o calendário de escolha de datas aparece em
  inglês (padrão do Flutter); em janelas mais estreitas que o tamanho padrão,
  o nome das contas na Tela Principal quebra letra a letra.
- **Adiado para uso por outras pessoas:** publicação do serviço de códigos e
  envio real de e-mails, revisão jurídica dos Termos e da Política e decisão
  sobre versionamento e novo aceite (P9).

### Termos de Uso e Política de Privacidade (ajustes de 04/10/2026)

- Termos, item 4: desde a primeira frase, distingue o envio real (o código
  confirma acesso à mensagem enviada ao endereço informado) da demonstração
  (o código apenas conclui o fluxo local).
- Política, item 2: a afirmação de que o Sino não coleta outros dados passa a
  ressalvar os dados técnicos da confirmação por código (como o endereço IP do
  pedido), com referência ao item 7.
- **Revisão pela autora concluída em 04/10/2026:** o texto atual dos Termos e
  da Política está aprovado para a versão de portfólio e demonstração local,
  com apoio de revisão técnica e de clareza. A **revisão jurídica continua
  pendente** e é necessária antes do uso por outras pessoas; P9 mantida.

### Etapa 10 — visual e experiência de uso (04/10/2026)

Implementada e validada: testes automáticos (suíte completa no fechamento) e
revisão visual em cópias isoladas do banco. Sem mudança nos Termos de Uso nem
na Política de Privacidade.

**Novidades**

- **Confirmar senha no cadastro:** a senha é digitada duas vezes; se forem
  diferentes, aparece "As senhas não coincidem." e nenhum código é pedido
  (ERS P11).
- **Contagem para reenviar o código:** "Reenviar código em N s" diminui até
  liberar "Reenviar código".
- **Detalhes da conta com campos fixos** (ERS P12): sempre Valor, Vencimento,
  Categoria, Parcela, Recorrência e Descrição, nesta ordem, com ícones no mesmo
  verde. Sem informação, o campo mostra "Sem categoria", "Não há parcelas",
  "Esta conta não é recorrente." ou "Sem descrição". Em janela larga, o rótulo
  fica à esquerda do conteúdo; em janela estreita, acima. A descrição aparece
  completa, com as quebras de linha.
- **Tema Claro mais legível:** verde de textos e botões e cinza secundário mais
  escuros; textos das etiquetas de status (Pendente, Pago em) e ícones de
  Detalhes e do Gráfico com mais contraste. As cores das categorias não mudaram.
- O aviso de Excluir conta explica que as contas incluem os meses futuros já
  gerados das recorrências.

**Correções**

- **Fechamento seguro da janela:** fechar sem gravação em andamento fecha na
  hora; durante a gravação de um cadastro, alteração de e-mail ou recuperação
  de senha, a janela mostra "Salvando… a janela será fechada quando terminar."
  e fecha sozinha ao terminar.
- **Falha passageira ao gravar** depois de confirmar o código: aparece "Tentar
  novamente", que repete a mesma gravação sem pedir outro código.
- Durante o envio, a confirmação e a gravação, os campos já informados ficam
  bloqueados; Voltar e Cancelar continuam disponíveis.

**Limitações conhecidas**

- O fechamento seguro aguarda só as gravações dos fluxos com código; as demais
  gravações são curtas e continuam protegidas pela transação. Não há tempo
  limite: se uma gravação travar, a janela continua aberta com o aviso.
- "Tentar novamente" aparece só para falhas passageiras do banco; outros erros
  recomeçam o fluxo. Uma falha permanente desse tipo continua oferecendo nova
  tentativa até o código expirar, sem gravar nada indevidamente.
- Contraste (RNF09) **parcialmente verificado**: os pares de cores mapeados e
  as telas percorridas nos testes, nos dois temas. Estados raros, as telas de
  entrada nessa varredura e os gráficos em detalhe não foram medidos.
- No Linux, ao fechar a janela, o Flutter/GTK pode registrar avisos técnicos no
  terminal; o aplicativo encerra normalmente.

### Etapa 9 — excluir conta (03/10/2026)

Implementada e validada: testes automáticos e validação visual em cópia
isolada do banco (item nos dois temas, cancelamento nos três passos, senha
errada, exclusão com retorno ao Login e recusa do login antigo, dados dos
demais usuários preservados). O texto da mensagem "Sua conta foi excluída." no
Login tem cobertura automática, sem confirmação visual. Revisão dos Termos e
da Política pendente (04/10/2026: revisão da autora concluída; revisão
jurídica pendente).

**Novidades**

- **Excluir conta** em Ajustes > Conta e sessão, com aparência de ação
  destrutiva e separada de "Sair da conta". Três passos: aviso com as
  quantidades de contas, séries recorrentes e categorias; senha atual;
  confirmação final. Cancelar em qualquer passo não altera nada.
- As quantidades do aviso incluem as ocorrências futuras já geradas das
  recorrências.
- Confirmada, a exclusão apaga do banco de dados atual, de uma só vez, a conta
  de usuário e as suas contas, séries e categorias; se algo falhar, nada é
  apagado. Os outros usuários da instalação não são alterados. A sessão é
  encerrada e a tela de entrada mostra "Sua conta foi excluída.".
- A exclusão **não apaga** os backups já existentes em `database/backups/`,
  o registro técnico das confirmações por código (que não identifica usuários)
  nem o que o serviço de códigos e o provedor de envio já guardaram.

**Termos de Uso e Política de Privacidade (rascunho de 03/10/2026; aprovado pela autora em 04/10/2026, revisão jurídica pendente)**

- Termos, item 4: Ajustes também permite excluir a conta de usuário.
- Termos, item 6 (agora "Sair da conta e excluir a conta"): descreve os passos,
  que a exclusão é definitiva no banco atual e não apaga backups existentes.
- Política, item 2: o registro técnico das confirmações não é apagado na
  exclusão, por não estar ligado a nenhum usuário.
- Política, item 8: descreve a exclusão, o que ela não alcança e o limite da
  medida adicional de sobrescrever o espaço liberado no arquivo.
- Política, item 10: excluir a conta de usuário não apaga as cópias de
  segurança.
- P9 mantida: sem versionamento do texto nem novo aceite; revisar antes do uso
  por outras pessoas.

### Etapa 8 — e-mail com código (02/10/2026; entrega local concluída, publicação adiada)

Entrega local de códigos **concluída e validada**; publicação para outras
pessoas **pendente**.

**Novidades**

- **Cadastro com confirmação do e-mail:** a conta só é criada depois que o
  código de 6 dígitos enviado ao e-mail é informado no Sino.
- **Alterar o e-mail** em Ajustes, com a senha atual e um código enviado ao
  novo endereço. O e-mail atual continua valendo até a confirmação.
- **Esqueci minha senha**, a partir da tela de entrada: e-mail, código e nova
  senha. A resposta ao pedido não revela se o endereço corresponde a uma conta
  que pode recuperar a senha; limite de pedidos, serviço indisponível ou falha
  de conexão podem gerar mensagens diferentes.
- Regras dos códigos: validade de 10 minutos, até 5 tentativas, uso único e
  reenvio depois de 60 segundos (o novo código invalida o anterior).
- Ajustes mostra o selo "Verificado" quando o e-mail foi confirmado.

**Como funciona agora**

- Os códigos são gerados, enviados e conferidos por um serviço próprio. Ele
  já funciona no próprio computador (desenvolvimento e demonstração). A
  integração com a Resend está implementada, mas **o serviço ainda não foi
  publicado** e a entrega real de e-mails ainda não foi validada.
- Sem o serviço configurado, criar conta, alterar o e-mail e recuperar a senha
  mostram "A confirmação por e-mail não está disponível nesta instalação." e
  não são concluídos.
- **O login continua local:** e-mail e senha são conferidos no computador,
  sem internet. Contas criadas antes desta etapa continuam entrando; só contas
  com e-mail confirmado podem recuperar a senha por código.

**Correções**

- As telas de entrada, cadastro, código e recuperação passam a rolar quando o
  conteúdo não cabe na janela, mantendo todos os botões alcançáveis.
- Fechar a janela durante uma gravação não deixa mais o aplicativo preso em
  segundo plano; a gravação termina de forma completa ou não acontece.

**Para desenvolvimento**

- Caixa local de mensagens e **modo de demonstração**
  ([`servidor/README.md`](../servidor/README.md#modo-de-demonstração-desenvolvimento)):
  janela "Sino — Demonstração", aviso nas telas com código e banco próprio,
  separado do banco real. Um e-mail confirmado na demonstração **não comprova**
  acesso ao endereço.

**Termos de Uso e Política de Privacidade (atualização de 02/10/2026; aprovada pela autora em 04/10/2026, revisão jurídica pendente)**

- Termos, item 1: a confirmação por código é a única função que conversa com
  um serviço fora do aplicativo (pela internet, quando publicado; no próprio
  computador, na demonstração).
- Termos, item 3: os únicos e-mails são os de código.
- Termos, item 4: cadastro, alteração de e-mail e recuperação de senha por
  código; regras dos códigos; dependência do serviço, ainda não publicado;
  login local; o que a confirmação demonstra com envio real e na
  demonstração; resposta da recuperação que não revela se há conta elegível.
  Removidas as frases "o Sino não verifica" o e-mail e "não é possível
  recuperar uma senha esquecida".
- Política, itens 1, 3 e 4: a confirmação por código, distinguindo o serviço
  publicado do modo de demonstração.
- Política, item 2: indicador de e-mail confirmado e registro técnico das
  confirmações usadas (sem e-mail, nome ou senha).
- Política, item 7: o que é enviado ao serviço de códigos e ao provedor de
  envio; o que o serviço guarda como resumo HMAC-SHA256 (e-mail, IP, código) e
  o que fica legível; prazos pela configuração atual; o que ainda não foi
  definido (hospedagem, domínio, responsável pela operação, tratamento pelos
  provedores); e o modo de demonstração, que grava as mensagens como texto
  legível em arquivos com acesso restrito.
- Política, item 8: alterar o e-mail e recuperar a senha passam a estar
  disponíveis com o serviço; excluir o usuário continua indisponível.
- Política, item 10: referência aos prazos do serviço.
- Revisão jurídica pendente. Como antes, o Sino não registra qual versão do
  texto foi aceita nem pede novo aceite (ERS P9); essa decisão precisa ser
  revista antes do uso por outras pessoas.

**Limitações conhecidas**

- Não há fechamento seguro da janela durante operações. *Resolvido na Etapa 10.*
- Pendências de experiência de uso: uma falha passageira ao gravar exige pedir
  novo código; o formulário de cadastro continua editável durante o envio; o
  tempo para reenviar não é mostrado em contagem regressiva; o cadastro não
  pede confirmação da senha. *Todas resolvidas na Etapa 10.*

### Etapas 1 a 7 (concluídas)

- Descrição opcional nas contas, limites de caracteres e escopo de edição nas
  séries estendido a categoria e descrição.
- Tela Principal com todas as contas do mês e atalho de edição; tela "Ver
  status".
- Detalhes da conta reformulada; tela Gráfico.
- Ajustes: nome, tema claro/escuro, Termos de Uso e Política de Privacidade
  dentro do app, sair da conta.
- Senha mínima de 8 caracteres, sem espaços, e alteração de senha.
- **Termos de Uso e Política de Privacidade:** primeira versão exibida no app
  (30/09/2026), incluindo a regra de senha da Etapa 7.

## v5.0 — concluída (22/09/2026)

Descrita na [ERS v5.0](ERS_Controle_de_Contas_v5.0.md).
