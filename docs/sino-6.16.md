# Sino 6.16 — Fechamento das faturas de crédito

Anexo da versão. Referência da seção 5.59 da [ERS v7.0](ERS_Controle_de_Contas_v7.0.md), que não o repete.

- **Situação:** **publicada no GitHub em 29/12/2026** (etiqueta `sino-6.16`). Desenvolvida em ambiente isolado a partir da `sino-6.15` (`2baad5c`), validada, integrada na `main` local e
  com o banco pessoal migrado em 29/12/2026. Conferida e aprovada pela autora com os
  seus dados.
- **Escopo:** Superconta **Em crédito** (contas comuns e a À vista não têm fechamento) e, nas contas comuns, a melhoria
  UX01 (seção 2.1).
- **Banco de dados:** passa da **v13** para a **v14** (seção 5). Os Comprovantes passam à **v15** (seção 6).

## 1. Origem e histórico

| Data | Etapa | O que aconteceu |
|---|---|---|
| 10 e 11/12/2026 | protótipo | fechamento da fatura, sugestão da competência pela data da compra e primeira forma da v14 |
| 11/12/2026 | conferência CF01–CF15 e correções AC01–AC07 | o padrão passa a ter **histórico** por competência; regra única da data; mensagens por tipo de operação; situação do ciclo |
| 25/12/2026 | conferência AV01–AV07 (autora) | refinamentos AV01.1, AV02.1 (painel da compra) e AV06 (lista de ajustes na remoção) |
| 29/12/2026 | avaliação visual e validação técnica | VF01 aprovada; VF02 a VF04 dispensadas de nova conferência manual, por decisão da autora; mensagem posterior à remoção corrigida; suíte completa (seção 8) |
| 29/12/2026 | ensaio com dados reais | migração ensaiada numa cópia isolada do banco pessoal, sem divergências (seção 5) |
| 29/12/2026 | integração local e migração | avanço rápido da `main` e migração assistida do banco pessoal (seção 7.1) |
| 29/12/2026 | avaliação com dados reais | aprovada pela autora |
| 29/12/2026 | UX01 | foco no campo Valor ao usar "Informar valor", aprovada tecnicamente e na conferência manual da autora (salvar e cancelar) e integrada (seção 2.1) |
| 29/12/2026 | publicação | histórico dos commits verificado (sem dados pessoais nem credenciais), `main` e etiqueta anotada `sino-6.16` |

Todo o desenvolvimento usou um clone sem remoto, sandbox sem rede e só bancos fictícios. A única exceção foi o ensaio
da migração, com uma cópia isolada e descartável do banco pessoal.

## 2. O que muda para quem usa

- **Nova superconta e Editar superconta:** campo opcional "Fechamento da fatura", por data completa. O calendário vai
  do dia seguinte ao vencimento anterior até a véspera do vencimento; uma data inválida mostra o erro no campo e
  desativa Salvar.
- **Alterar ou remover o fechamento** pergunta o alcance:
  - **Somente esta fatura:** ajuste individual, ou fechamento removido só nela;
  - **Esta fatura e as seguintes:** novo padrão, ou período sem fechamento, a partir dela. As anteriores não mudam.
- **Detalhes da fatura:** cartão "Fechamento" com a situação (futura, aberta ou fechada) e a indicação de ajuste
  individual. Um mês sem fatura mostra as datas previstas, sem criar nada. O cartão "Total pago" sai (o total continua
  no cabeçalho dos pagamentos).
- **Adicionar compra:** a data da compra **sugere** a fatura, até a pessoa escolher outra.
- **Detalhar compra:** a fatura consultada não muda sozinha; aparece "Usar sugestão".
- **Editar compra e "Alterar primeira fatura":** aviso e sugestão, sem troca automática.
- **Painel da compra:** superconta, competência, fechamento, vencimento, valor total e "Valor detalhado" (Adicionar e
  Editar) ou "Disponível para detalhar" (Detalhar; "Não se aplica" numa fatura estimada).

O fechamento é só uma referência de calendário: nenhuma compra, valor, total ou pagamento muda por causa dele.

### 2.1 UX01 — foco ao informar o valor (contas comuns)

Numa conta com valor pendente, a ação **"Informar valor"** dos Detalhes abre Editar conta já com o cursor no campo
**Valor**, pronto para digitar. Antes, era preciso clicar no lápis, que só coloca o foco no campo.

- Vale **exclusivamente** para essa entrada e só para aquela abertura. "Editar" nos Detalhes e o lápis de Início continuam
  sem foco inicial.
- Abrir a tela não grava nada. Validação (inclusive R$ 0,00), abrangência, recorrência, Cancelar e Salvar não mudam.
- As compras com valor pendente das Supercontas usam outra tela e não mudam.

## 3. Regras

- **Data de uma competência:** 1) a exceção individual da fatura; 2) senão, o padrão vigente naquela competência;
  3) senão, "Não informado". É a mesma regra em todas as telas.
- **Padrão:** dia de 1 a 31, no mês do vencimento ou no anterior. Em mês curto, o último dia do mês; se cair no
  vencimento ou depois, a véspera dele.
- **Limites:** depois do vencimento anterior e antes do próprio vencimento. Uma alteração de vencimento que quebre
  isso é recusada, sem gravar.
- **Compra no dia do fechamento** vai para a fatura seguinte. Sem informação suficiente, não há sugestão.
- **Situação:** fechada a partir do dia do fechamento; aberta desde o fechamento anterior; futura antes dele. Não
  depende de pagamentos.
- **Novo padrão "em diante":** substitui os padrões configurados depois; os ajustes individuais posteriores
  **continuam**.
- **Remoção "em diante":** desfaz o ajuste da própria competência e as exceções posteriores.

### 3.1 Aviso e mensagem da remoção (29/12/2026)

O aviso antes de confirmar listava o ajuste da própria competência, mas a mensagem depois de gravar citava só os das
seguintes. Os dois passam a usar a mesma consulta (`_ajustes_da_remocao_em_diante`): a gravação devolve exatamente o
que desfez, e um teste compara a lista prevista, a devolvida e o que mudou no banco. Uma fatura que já estava com o
fechamento "removido só nela" não entra na lista quando é a competência escolhida. As regras de remoção não mudaram.

## 4. Código

- `database/supercontas.py`: `alterar_fechamento`, `fechamento_da_competencia`, `competencia_sugerida`,
  `ajustes_da_remocao_em_diante`, `disponivel_para_detalhar` e parâmetros novos em `criar_superconta` e
  `editar_superconta`.
- `database/db.py`: esquema e migração v14; exclusão do usuário apaga o histórico dos padrões.
- `backend/main.py`: telas da seção 2; UX01 em `mostrar_formulario_edicao(focar_valor=True)`.

## 5. Banco de dados — v14

Aditiva (RNF08):

- tabela `f1_fechamento_padroes` (`superconta_id`, `desde`, `dia_fechamento`, `fechamento_mes_anterior`), com chave
  (`superconta_id`, `desde`): cada linha vale da competência `desde` até a linha seguinte; sem dia = período sem
  fechamento;
- em `f1_faturas`, `data_fechamento` e `fechamento_ajustado`: só as exceções individuais (1 com data = ajuste; 1 sem
  data = removido só nessa fatura).

**Migração (`migrar_schema_v14`):** transação única; recusas antes de gravar; backup automático conferido com
`integrity_check`; todas as linhas anteriores comparadas, coluna a coluna, antes do COMMIT; qualquer falha desfaz
tudo. As supercontas existentes ficam sem fechamento. Repetir não grava nada.

**Volta à 6.15:** a 6.15 **recusa** um banco v14, sem alterá-lo. Procedimento:

1. fechar o Sino e guardar o banco v14 num diretório novo;
2. voltar o código para a etiqueta `sino-6.15`;
3. conferir o SHA-256 da cópia v13 feita antes da migração e restaurá-la como `database/sino.db`;
4. abrir o Sino. O que foi registrado depois da cópia não é preservado.

**Ensaio com banco fictício (29/12/2026):** banco fictício criado pelo código da 6.15, com contas comuns, parcelada, recorrente,
supercontas nas duas modalidades e pagamentos parciais. Depois da migração, linhas e faturas idênticas; segunda
abertura sem gravar; recusa pela 6.15; volta pela cópia e pelo backup automático com os mesmos dados.

**Ensaio com dados reais (29/12/2026):** cópia isolada e descartável do banco pessoal, sem rede e sem acesso ao original.

- As 17 tabelas anteriores ficaram idênticas, linha a linha, com os mesmos identificadores; só apareceram a tabela e as
  duas colunas novas, sem nenhum fechamento gravado ou calculado.
- `integrity_check` ok e nenhuma violação de chave estrangeira, antes e depois; esquema igual ao de um banco v14 novo.
- **709 consultas** do aplicativo (totais, saldos, valores detalhados, situações, faturas, séries e categorias) iguais na
  6.15 e na 6.16, sem divergências.
- Repetir a migração não gravou nada. A cópia v13 continuou utilizável pela 6.15, que recusou o banco v14.
- O banco real não tinha estornos; a preservação deles é coberta pela comparação de todas as linhas e pela suíte.

## 6. Comprovantes passam à v15

- A **v14** passa a ser o esquema do fechamento das faturas.
- Os Comprovantes e as remoções pendentes (M10) passam à **v15**. As referências a "v14 (comprovantes)" em 9.1, 10
  (CT155, CT156), 11.2, 13.2 (T6) e 15.1 (E16) passam a valer para a v15.

## 7. Implantação

1. Fechar o Sino e conferir que não há `-wal`, `-shm` nem `-journal`.
2. Fazer uma cópia exata do banco em diretório novo de recuperação, com SHA-256, `integrity_check` e
   `foreign_key_check`.
3. Ensaiar a migração numa **cópia** e comparar os dados.
4. Integrar o código na `main` por avanço rápido, com a árvore idêntica à validada.
5. Migrar o banco por chamada explícita e conferir; em caso de falha, restaurar a cópia do passo 2.
6. Publicar.

### 7.1 Execução (29/12/2026)

1. Banco pessoal sem alteração desde o ensaio e idêntico à cópia de recuperação v13; Sino fechado.
2. `main` local avançada de `2baad5c` por avanço rápido, sem commit de junção. Código e testes idênticos aos do commit
   `851c632`, validado pela suíte completa; as diferenças são só de documentação.
3. Migração por chamada explícita a `migrar_schema_v14`, sem rede: banco na v14, backup automático igual ao estado
   anterior, `integrity_check` ok, nenhuma violação de chave estrangeira.
4. As 17 tabelas anteriores idênticas e as 709 consultas repetidas sem divergências; nenhuma data de fechamento criada.

5. Avaliação da autora com os seus dados: aprovada.
6. UX01 integrada na `main` local por avanço rápido (`2d6d84d`), sem migração e sem alterar o banco pessoal.

7. Publicação no GitHub autorizada pela autora: `main` por avanço rápido e etiqueta anotada `sino-6.16` no commit de
   documentação que registra esta etapa. O código publicado é idêntico ao do `2d6d84d`, aprovado na suíte completa.

## 8. Testes

Módulos novos: `test_fechamento_faturas`, `test_fechamento_faturas_interface`, `test_painel_compra_av` e
`test_ux01_informar_valor`. Testes
anteriores mudaram só onde a versão mudou o comportamento esperado (versão do esquema, grades e painéis aprovados).
Na correção da seção 3.1, uma expectativa que registrava o defeito (lista vazia com ajuste na própria competência)
passou a exigir o ajuste.

**Suíte completa definitiva (29/12/2026, commit `2d6d84d`, com a UX01):** 3.073 testes coletados, **3.073 aprovados**, 0
reprovados e 0 ignorados. São 3.069 testes distintos: quatro de `test_cadastro_codigo_interface` são coletados duas vezes.
A suíte foi dividida em quatro processos isolados, e os testes executados foram conferidos com a coleta única. Os commits
seguintes só alteram documentação. A suíte anterior, sem a UX01 (`851c632`), aprovou 3.067 de 3.067.

**UX01:** 305 testes direcionados aprovados (6 novos). O foco real foi conferido no aplicativo aberto, com clique e
digitação simulados, em 1000 px.

## 9. Limitações conhecidas

- Feriados e fins de semana não são considerados (o ajuste individual cobre).
- Num mês curto, escolher 28/02 grava "dia 28", mesmo que a intenção seja "dia 30".
- O calendário limita o intervalo, mas não marca os dias; a validação no campo cobre o resto.
- Em 320 px, campos com dois ícones ainda cortam textos longos (C6 da F1) e cada ajuste da lista de remoção ocupa duas
  linhas. Em 768 px, os cartões de tipo da compra ficam apertados (C7 da F1).
- VF02 a VF04 não tiveram nova conferência manual (decisão da autora, 29/12/2026); valem as capturas e os testes.
- Leitor de tela não testado.

## 10. Fora do escopo

Refinamento RV01 do calendário (adiado, não autorizado) e tratamento de feriados e fins de semana.
