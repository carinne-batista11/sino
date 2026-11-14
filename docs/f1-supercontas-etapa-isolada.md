# F1 Supercontas sobre a Sino 6.13.1 — encerramento da etapa isolada (13/11/2026)

Protótipo isolado, sem integração: branch `f1-613`, criada a partir da Sino 6.13.1 (`12ed8c8`). Este documento registra
o que foi concluído e validado, o que ficou de fora e as condições para uma futura integração ao Sino oficial.
Não é nota de versão: a F1 não foi publicada.

## 1. Escopo funcional concluído

- **Superconta:** uma conta que agrupa compras e gera uma fatura por competência (mês de vencimento).
  - O total da fatura pode ser estimado (a soma das compras) ou informado.
  - Quando o total é informado, a diferença aparece como "Compras não detalhadas".
- **Compras da superconta:** única, recorrente mensal ou anual (com término opcional) e parcelada (parcelamento
  oficial do Sino). Podem entrar de duas formas:
  - "Adicionar compra" soma ao total;
  - "Detalhar compra" consome o não detalhado.
  - Recorrências variáveis aceitam "Valor pendente" (a compra existe, mas o valor do mês ainda não é conhecido).
  - A categoria pode ser própria ou herdada da superconta.
- **Telas:**
  - Detalhes da fatura, com navegação entre meses, "Compras relacionadas", resumo de valores, "Compras futuras" e
    pagamentos registrados;
  - Editar superconta e Editar compra (com prévia das parcelas);
  - Nova conta (modalidade Superconta);
  - indicadores em Início e no Gráfico.
- **Pagamentos da fatura:**
  - pelas regras oficiais de pagamentos parciais da Sino 6.10: integral, parcial, edição, estorno e histórico;
  - descrição opcional do pagamento;
  - o valor da conta nunca fica abaixo do total pago ativo.
- **Exclusões:**
  - por competência ("Somente este mês" / "Este mês em diante"), sempre definitivas e em uma transação;
  - o cancelamento da parcelada e o encerramento da recorrência também são por competência;
  - uma parcela nunca é excluída sozinha (F1-14).
- **Banco:** migração formal para a versão 12 (tabelas `f1_*`), com testes de migração, atomicidade e integridade.

## 2. Decisões D1–D7 (13/11/2026)

| | Decisão |
|---|---|
| D1 | Com compras de "Valor pendente", o **total conhecido** pode ser pago: "Pagar total da fatura — R$ X" ou parciais até o saldo, inclusive igual. "Verificar valor pendente" não registra nada: com uma pendente abre a compra, com várias mostra a lista. Com total conhecido de R$ 0,00 só há "Verificar"; nunca se registra pagamento de R$ 0,00. |
| D2 | Fatura paga com pendência: status Paga, sem ✓, aviso nos Detalhes e aviso discreto em Início ("N compras com valor pendente", sem a lista). |
| D3 | Recorrência variável: o primeiro valor é obrigatório. R$ 0,00 é aceito como valor conhecido, nunca como pendente. |
| D4 | Nenhuma operação manual passa do total informado (saíram "Acrescentar" e "Adicionar como nova"). Uma ocorrência gerada depois acima do total fica na fatura, com aviso e "Editar total da fatura". Com excedente não há quitação integral, só parciais menores que o saldo. Uma fatura já paga continua Paga. |
| D5 | Competência protegida (com registros de pagamento, ativos ou estornados): exclusões, cancelamentos, encerramentos e edições "em diante" que a alcancem são recusados por inteiro, com o motivo e sem o botão. |
| D6 | O novo total da parcelada é redistribuído por todas as parcelas livres, inclusive as vencidas sem pagamento, com centavos exatos e mínimo de R$ 0,01 por parcela. |
| D7 | Gráfico: o não detalhado de superconta sem categoria entra em "Sem categoria", num item só. |

## 3. Correções de apresentação C1–C3 (13/11/2026)

- **C1:** em fatura Paga com compra de valor pendente, o histórico e as confirmações dizem "Total conhecido pago.
  Existem compras com valor pendente." em vez de "Conta quitada" / "foi paga por completo". Com excedente, dizem "Total
  informado pago". Sem pendência nem excedente, a mensagem normal se mantém. As funções oficiais de pagamento só
  ganharam um parâmetro opcional, e as contas comuns ficam iguais.
- **C2:** com pendência e excedente ao mesmo tempo, o aviso das pendentes deixou de oferecer a quitação pelo total
  conhecido e orienta a revisar o total antes da quitação integral.
- **C3:** "Somente este mês" de fatura com parcela passou a ser uma recusa definitiva, com orientação (lixeira da compra
  parcelada → "Este mês em diante"). O texto "Pendente de autorização" saiu da tela. A classe
  `ExclusaoPendenteDeAutorizacaoError` manteve o nome, que é só interno.

## 4. Testes e validações

- **Suíte automatizada completa:** 2.672 testes, todos aprovados, sem falhas. A base 6.13.1 tinha 2.052. Os testes
  da F1 incluem `test_f1_d1d7.py` (56) e `test_f1_c1c3.py` (13).
- **Verificações financeiras:** 85/85 nos cenários T1–T7 da validação final, com valores antes e depois.
- **Simulação de invariantes:** cerca de 12.000 operações aleatórias sem violação. As recusas foram conferidas sem
  gravação.
- **Interface real** (app em servidor X isolado, bancos descartáveis):
  - larguras de 320, 360, 380, 768 e 1000 px, no tema claro, e 380 px no escuro;
  - C1–C3 conferidos em 1000 e 380 px.
- **Bancos:** `integrity_check` e `foreign_key_check` sem problemas em todos os bancos usados. O banco fictício da
  avaliação manual foi preservado.
- As evidências (relatórios, capturas e logs) ficam fora do repositório, na pasta do protótipo
  (`provas/` e `notas/`).

## 5. Limitações conhecidas e pendências adiadas (não implementadas)

- **C4:** a dica "Valor máximo… (há compras acima…)" do pagamento parcial fica cortada.
- **C5:** em 380 px ou menos, "Pagar total da fatura — R$ X" quebra em duas linhas, alinhado à esquerda.
- **C6:** em 320 px, e levemente em 360 px, o botão "Excluir" dos Detalhes fica cortado e palavras quebram no meio. Em 380 px está tudo inteiro.
- **C7:** em 768 px, o selo ✓ cobre o fim de "Recorrente mensal" em Adicionar compra.
- **O-1 a O-5:**
  - O-1: a prévia das parcelas não antecipa a recusa por total informado;
  - O-2: aparece a frase redundante "de R$ 0,00 para R$ 0,00";
  - O-3: o valor do botão é o saldo;
  - O-4: a sugestão "exclua mês a mês" pode levar à recusa da parcela;
  - O-5: a redação da sugestão de encerramento.
- **Revisão da D5:** exclusão individual em fatura com pagamentos, com "Excluir e manter o total" e "Excluir e
  reduzir o total". Só foi diagnosticada; é viável sem migração.
- **`definir_nao_detalhado`:** sem uso na interface; avaliar a remoção.
- **Navegação completa só por teclado:** não validada.
- **Ajustes de interface posteriores:** os que vierem da avaliação de uso.
- **Superconta de contas pagas:** reservada para outra etapa.

## 6. Estado do protótipo

- Branch `f1-613`, sem remoto, push bloqueado.
- Marcos anteriores (tags locais):
  - `f1-613-base`;
  - `f1-613-e1-e4-dados` e `f1-613-e5-e7-telas`;
  - `f1-613-etapa1a`, `f1-613-etapa1b` e `f1-613-etapa1c`;
  - `f1-613-d1d7-inicio`.
- Encerramento: tag local `f1-613-etapa-isolada-concluida`.
- O Sino oficial continua na 6.13.1 (`12ed8c8`), sem nenhuma alteração da F1.

## 7. Condições para uma futura integração oficial

1. Autorização expressa da autora para integrar, decidindo antes o que fazer com as pendências da seção 5:
   integrar com elas registradas ou corrigir alguma antes.
2. Integração controlada a partir desta tag, com a suíte completa no ramo oficial e a migração v12 testada sobre
   uma cópia do banco pessoal, com cópia de recuperação verificada antes.
3. Nova validação de interface no ramo oficial, no mínimo em 380 e 1000 px, nos temas claro e escuro.
4. Documentação da versão (notas, ERS e manual) atualizada só no momento da integração.
