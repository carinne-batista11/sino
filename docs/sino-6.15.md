# Sino 6.15 — Exclusão integral e alteração da primeira fatura das compras parceladas

Anexo da versão. Referência da seção 5.58 da [ERS v7.0](ERS_Controle_de_Contas_v7.0.md), que não o repete.

- **Situação:** integrada e publicada em 10/12/2026 (etiqueta `sino-6.15`), a partir da `sino-6.14` (`59b3510`).
- **Escopo:** só as compras parceladas da **Superconta Em crédito**. Contas comuns, compras únicas e recorrentes,
  a À vista e o restante das Supercontas não mudam.
- **Banco de dados:** continua na **v13**. Nenhuma migração.

## 1. Origem e histórico

| Data | Etapa | O que aconteceu |
|---|---|---|
| 10/12/2026 | ocorrência no uso real | uma compra parcelada lançada com a primeira fatura errada e por "Adicionar compra" numa fatura já paga não tinha correção: a primeira fatura não mudava, uma parcela não sai sozinha e a D5 recusava o cancelamento ao alcançar a fatura paga |
| 10/12/2026 | diagnósticos | regra da primeira fatura imutável: era a regra provisória 12 do protótipo de 26/10, nunca revista; comparação entre editar e excluir/cadastrar de novo |
| 10/12/2026 | P01 (protótipo isolado) | exclusão integral da compra parcelada, aprovada; AV01 (rolagem única) e OF01 (indicador de quitação, sem mudança) |
| 10/12/2026 | P02 (protótipo isolado) | alteração da primeira fatura, versão simplificada (os totais informados não mudam); P02-AV01 (texto da identificação) |
| 10/12/2026 | integração e publicação | backup do banco pessoal, integração por avanço rápido de `main`, etiqueta `sino-6.15` |

O desenvolvimento usou um ambiente isolado (clone sem remoto, sandbox sem rede, só bancos fictícios). O banco
pessoal só foi lido no diagnóstico inicial. O caso real é reproduzido nos testes com valores fictícios; os valores
reais não entram no repositório.

## 2. O que muda para quem usa

### 2.1 Excluir compra parcelada (P01)

Na lixeira de uma compra parcelada, o diálogo "Como deseja excluir esta compra?" ("Somente este mês" / "Este
mês em diante") é substituído por **"Excluir compra parcelada?"**:

- identificação da compra (nome, quantidade e valor das parcelas, valor total) e a mensagem "Uma parcela não pode
  ser excluída individualmente. Deseja excluir esta compra parcelada?";
- **"Como deseja ajustar as faturas?"**, sem opção pré-selecionada:
  - **Descontar do total** — exclui a compra e reduz o valor total das faturas afetadas;
  - **Manter o total** — exclui apenas o detalhamento da compra, mantendo o valor total das faturas informadas;
- **Faturas afetadas**: cada fatura com a parcela, o valor e o efeito da opção escolhida; nas faturas com
  registros de pagamento, total atual e depois, total pago, saldo devedor, valor pago excedente e situação;
- o aviso "Todas as parcelas serão excluídas. Os pagamentos registrados nas faturas serão preservados. As faturas
  estimadas que ficarem vazias e sem registros de pagamento serão removidas.";
- **Cancelar** e **Excluir compra** (desabilitado até a escolha). Uma só rolagem; botões no rodapé (AV01).

Todas as parcelas saem, inclusive as de faturas com pagamentos. Uma parcela continua sem exclusão individual
(F1-14). O cancelamento antigo "a partir desta parcela" continua no código, com a D5, mas não é mais oferecido
pela tela.

### 2.2 Alterar primeira fatura (P02)

Em **Editar compra** de uma parcelada, o campo "Primeira fatura do parcelamento" ganha o **lápis**, ao lado do "i",
cujo texto passa a ser "A primeira fatura determina o início do parcelamento. Sua alteração redistribui todas as
parcelas, sem modificar a data da compra." O lápis abre **"Alterar primeira fatura"**:

- identificação da compra, primeira fatura atual e Mês | Ano da nova primeira fatura;
- **Faturas afetadas**, em ordem: "Deixa de receber parcela", "Continua com parcela" (com a numeração antes e
  depois) e "Passa a receber parcela"; total, valor detalhado, compras não detalhadas, pago, saldo, excedente e
  situação, conforme o caso; "Sem alteração financeira" quando nada muda; fatura estimada criada ou removida;
  mudança da competência inicial;
- o motivo, quando não é possível (sem espaço no destino ou superconta encerrada);
- **Cancelar** e **Confirmar alteração** (verde, habilitado só com uma competência diferente e uma prévia válida).

É uma ação própria, gravada no diálogo. Depois dela, Editar compra é reaberta com o que já tinha sido digitado nos
outros campos e ainda não foi salvo. Compras únicas e recorrentes continuam sem o lápis.

### 2.3 Identificação das parcelas (P02-AV01)

Nos dois diálogos: "6 parcelas de R$ 100,00"; com diferença de centavos, os valores ("36 parcelas: R$ 28,05 + 35 ×
R$ 27,77"); depois de um cancelamento antigo, "2 parcelas de R$ 100,00 (restantes de 3)".

### 2.4 Valor pago excedente

Nos Detalhes da fatura, abaixo de "Total pago", aparece "Valor pago excedente: R$ X" quando o pago passa do total
(só depois de uma exclusão com "Descontar do total"). O saldo devedor nunca fica negativo.

## 3. Regras financeiras

### 3.1 Exclusão integral

| Fatura | Descontar do total | Manter o total |
|---|---|---|
| Com total informado | o total cai pelo valor das parcelas dela, **sem limite pelo valor pago** | o total fica; o valor passa a compras não detalhadas |
| Estimada sem pagamento ativo | cai pelo cálculo automático | igual |
| Estimada com pagamento ativo | cai pelo cálculo automático | passa a ter total informado igual ao total que tinha |
| Estimada que fica vazia | sai, se não tiver registros de pagamento (com só estornos, fica com total zero) | igual |

Exemplo aprovado: total R$ 500,00, parcela R$ 100,00, pagamento de R$ 500,00. Descontar: total R$ 400,00, saldo
R$ 0,00, valor pago excedente R$ 100,00, Paga. Manter: total R$ 500,00, não detalhado +R$ 100,00, Paga.

- Nenhum registro de pagamento ou estorno é tocado. Não há crédito, devolução, estorno nem compensação automática.
- Um total informado nunca fica negativo: com compras acima do total (D4), "Descontar" fica indisponível.
- Um total informado que chega a R$ 0,00 volta a ser estimativa (o Sino não aceita total informado zero).
- Exceção à D5 só nesta operação: faturas com pagamento não impedem a exclusão integral.

### 3.2 Alteração da primeira fatura

- Todas as parcelas mudam de competência juntas. Nome, categoria, descrição, data da compra, valor total,
  quantidade, valores, numeração, edições individuais e a identidade da compra, da série e das parcelas ficam.
- **Os totais informados não mudam.** Na origem, a parcela que sai passa a compras não detalhadas. No destino, a
  que entra consome as compras não detalhadas. Sem espaço, nada é gravado, com a fatura e quanto falta.
- Estimadas: recalculadas, criadas quando recebem parcela e removidas quando ficam vazias e sem registros. Uma
  estimada com pagamento ativo que perde valor fica com o total que tinha (o tratamento da P01).
- Nenhum pagamento muda de fatura. A situação e a data de quitação seguem os pagamentos.
- Competência inicial: recua (para um mês anterior) ou avança (se a fatura da inicial sair). O encerramento da
  superconta é respeitado.

### 3.3 Pagamentos (vale para todo o Sino)

- Uma conta está **Paga** quando o total pago é **igual ou maior** que o valor, com a data do último pagamento
  ativo lançado. Em contas comuns o pago nunca passa do valor, e o resultado é o de sempre.
- Saldo nunca negativo; "valor pago excedente" só calculado. "Pagamento integral" vale para um pagamento único que
  cobre o valor. Corrigir um pagamento não pode aumentar o excedente (a data e reduções continuam possíveis).
  Desfazer o último pagamento recalcula a situação pelos que restam.
- Nas Supercontas, uma fatura com excedente pode ter o total aumentado, mas nenhuma outra operação o reduz ainda
  mais.

### 3.4 Atomicidade e prévia

As duas operações gravam numa transação: qualquer recusa ou falha desfaz tudo. As prévias executam a própria
operação numa simulação desfeita no fim, e os testes conferem que a prévia é igual ao que fica gravado.

## 4. Decisões técnicas

1. Redistribuição pela função dos parcelamentos comuns (`db._editar_parcelada_em_diante_no_cursor`), sem alteração.
2. Componentes de prévia compartilhados entre os dois diálogos e seletor de Mês/Ano extraído do diálogo do cadastro.
3. Na exclusão, as duas opções são calculadas ao abrir o diálogo; a escolha só troca a lista.
4. A competência inicial só avança quando a operação remove a fatura dela; um mês excluído por "Somente este mês"
   (D01) não é afetado.
5. Conferência defensiva: uma parcela com pagamento registrado nela mesma (a tela nunca permite) recusa as duas
   operações, para não apagar nem mover esse registro.
6. As mensagens que indicavam "Este mês em diante" da compra parcelada passaram a indicar "Excluir compra".

## 5. Verificações

- **OF01:** o ✓ nas compras de uma fatura **quitada** já existia na 6.14 (decisão 3/B3 da F1). Ele reaparece quando
  a fatura volta a ficar Paga, como no caso real. Sem mudança.
- **Fatura futura paga que recebe uma parcela por "Adicionar compra":** total R$ 500,00 pago + parcela de R$ 80,00 →
  total R$ 580,00, pago R$ 500,00, saldo R$ 80,00, Pendente, pagamento parcial, pagamento original intacto. Comportamento
  existente, correto. O formulário avisa ("já está paga: com o acréscimo, volta a ficar pendente pelo novo saldo")
  quando a fatura tem **total informado**; numa fatura **estimada** paga, só diz que a compra entra na previsão —
  registrado, sem ampliar a 6.15.
- **Caso de 10/12** (nos testes, com valores fictícios: fatura de dezembro informada em R$ 1.200,00 e paga; compra de
  6 × R$ 100,00 lançada em novembro por "Adicionar compra"): "Descontar do total" devolve dezembro a R$ 1.200,00,
  Paga, com o mesmo pagamento; novembro sai; a superconta volta a começar em dezembro. A alteração da primeira fatura
  corrige as competências, mas não o acréscimo de "Adicionar compra" (os totais informados não mudam), que se corrige
  em Editar superconta.

## 6. Testes

| Execução | Resultado |
|---|---|
| Referência `sino-6.14` | 2.825 OK |
| P01 (`2c3c035`–`bc7d281`) | 2.894 OK |
| AV01, P02-AV01 e testes dirigidos | 17, 33 OK |
| **Versão final** | ver 6.1 |

Novos: `test_exclusao_parcelada.py` (55), `test_exclusao_parcelada_interface.py` (14), `test_primeira_fatura.py`
(23), `test_primeira_fatura_interface.py` (18) e `test_fatura_futura_paga.py` (4). Atualizados para as regras
aprovadas: `test_f1_interface.py` (diálogo antigo da parcelada e identificação), `test_f1_c1c3.py` (orientação C3) e
`test_f1_etapa1b.py` (texto do "i" e o lápis). As suítes da 6.10 (pagamentos parciais) passaram sem nenhuma
alteração. Contraste verificado em 320, 380 e 1000 px, nos temas claro e escuro, e capturas do app real nessas
larguras.

### 6.1 Resultado final

- **Suíte completa da versão final: 2.939 testes aprovados**, sem falhas nem erros, em cerca de 3.595 s, num clone
  descartável, em sandbox sem rede e só com bancos temporários. O código publicado difere desse commit só em dois
  comentários e nos dados fictícios do caso de 10/12 em dois arquivos de teste, cujos 78 testes foram executados de
  novo e aprovados.
- Na execução anterior (P02, 2.934 testes), uma única falha intermitente que já existia: `test_producao_segredos`
  confere que o valor "v1" não aparece na saída, e o nome aleatório da pasta temporária continha "v1". O teste passou
  nas três repetições isoladas e na suíte final; nem ele nem a ferramenta foram alterados. Registrado, sem correção.

## 7. Banco de dados, atualização e recuperação

- **Compatibilidade:** sem migração; o banco continua na **v13**, e a 6.15 abre o banco da 6.14 como está.
- **Atualização:** fechar o Sino; fazer uma cópia do `database/sino.db` (com `-wal`/`-shm`, se existirem); conferir a
  integridade e o SHA-256; atualizar o código para a etiqueta `sino-6.15`; abrir o Sino.
- **Volta à 6.14:** possível sem restaurar o banco (mesma v13). Uma fatura que tenha ficado com **valor pago
  excedente** pode aparecer na 6.14 com saldo negativo e voltar a Pendente na próxima atualização dela, porque a
  6.14 só considera Paga com pago igual ao total. Para voltar sem esse efeito, restaurar a cópia feita antes da
  atualização (o que for registrado na 6.15 depois dela não é preservado).

### 7.1 Implantação local (10/12/2026)

1. Sino fechado; sem arquivos `-wal`, `-shm` nem `-journal`.
2. Cópia exata do banco pessoal num diretório novo de recuperação (permissão 700, cópia somente leitura), com o
   SHA-256 e o procedimento de restauração ao lado. A cópia foi conferida: SHA idêntico ao do original, v13,
   `integrity_check` ok e `foreign_key_check` sem problemas. As cópias anteriores foram preservadas.
3. Código atualizado na `main` (dois commits sobre a `sino-6.14`, com a árvore idêntica à versão validada).
4. Sino 6.15 aberto pelo procedimento habitual (`.venv/bin/python backend/main.py`, configuração de produção do
   serviço de códigos): o banco foi reconhecido como v13 e **não foi alterado** na abertura (SHA idêntico ao da
   cópia), com `integrity_check` ok. Nenhum lançamento foi editado, excluído ou pago nesta implantação.

## 8. Limitações conhecidas

- **320 px:** em Editar compra, o valor de "Primeira fatura do parcelamento" corta ("Novembro de 2…") com o "i" e o
  lápis, como os demais campos com dois ícones nessa largura (C6 da F1). Em 380 px cabe inteiro. Sem mudança de layout.
- O Sino não sabe se uma compra entrou por Adicionar ou Detalhar: a escolha entre Descontar e Manter é da pessoa,
  com a prévia. A exclusão é definitiva.
- O cartão "Pago" de Início usa o total da fatura, não o valor pago bruto.
- Sem aviso de reabertura numa fatura estimada paga que recebe compra nova (seção 5).

## 9. Fora do escopo (propostas futuras)

Edição do valor total e da quantidade de parcelas da parcelada; cancelamento parcial pela tela; compras únicas e
recorrentes; parcelamentos comuns; fechamento das faturas; reorganização dos tipos de contas; retirada do
parcelamento das contas comuns; recorrência semanal; revisão geral da D5.
