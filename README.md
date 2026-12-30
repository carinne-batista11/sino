<p align="center">
  <img src="docs/capasino_github.png" alt="Sino — Controle de contas pessoais" width="100%">
</p>

# 🔔 Sino

**Controle de contas pessoais, simples e sem surpresas no fim do mês.**

![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![Flet 0.86.5](https://img.shields.io/badge/Flet-0.86.5-1D9E75)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![Licença: MIT + Commons Clause](https://img.shields.io/badge/licen%C3%A7a-MIT%20%2B%20Commons%20Clause-lightgrey)

O Sino é um aplicativo desktop para registrar e acompanhar as contas do dia a dia: aluguel, internet, faculdade, assinaturas e parcelas. Ele mostra o que vence, o que está em atraso e quanto do mês já foi pago, com os dados guardados localmente no seu computador. A única comunicação do app com a internet é a confirmação de e-mail por código, descrita abaixo.

É um projeto de portfólio, desenvolvido a partir de uma Especificação de Requisitos de Software (ERS) versionada, com as decisões de produto registradas a cada versão e testes automatizados.

**Versão oficial atual:** **Sino 6.16** (29/12/2026, etiqueta `sino-6.16`) · banco de dados **SQLite v14** · **3.073 testes automáticos aprovados** · [notas da versão](docs/notas-da-versao.md)

## ✨ Funcionalidades

A **Sino 6.16** é a versão oficial atual. Ela traz o **fechamento das faturas** da Superconta Em crédito e o foco automático no valor em "Informar valor". As versões 6.4 a 6.16 estão resumidas na [situação da ERS v7.0](#-situação-da-ers-v70).

*Origem:* a **v6.0**, descrita na [ERS v6.0](docs/ERS_Controle_de_Contas_v6.0.md), está **concluída para portfólio e demonstração local** (04/10/2026). As mudanças estão resumidas nas [notas da versão](docs/notas-da-versao.md). A **Sino 6.1** (06/10/2026), primeira entrega da [ERS v7.0](docs/ERS_Controle_de_Contas_v7.0.md), acrescenta versões e registro do aceite dos Termos de Uso e da Política de Privacidade. A **Sino 6.2** (07/10/2026) restringe o serviço de códigos a uma lista de destinatários permitidos (naquela entrega, o serviço ainda não estava publicado). A **Sino 6.3** (E4; versão registrada em 16/10/2026) passa a usar o serviço de códigos publicado em **produção restrita**, com envio real de e-mails só para os endereços autorizados pela autora.

- **Contas únicas, mensais ou anuais**, com ou sem data de término. Os vencimentos respeitam o calendário: uma conta do dia 31 vence em 28/02 e volta para 31/03. *Na Sino 6.12 (publicada em 10/11/2026):* também **contas parceladas** (2 a 36 parcelas) e recorrências de **valor fixo ou variável**. *Na Sino 6.16 (publicada em 29/12/2026):* numa conta com valor pendente, "Informar valor" abre a edição com o cursor já no campo Valor.
- **Edição e exclusão com escopo**: em contas recorrentes, você escolhe entre "Somente este mês" e "Este mês em diante", inclusive para categoria e descrição.
- **Recorrência flexível**: transforme uma conta avulsa em recorrente, altere a frequência ou encerre a recorrência sem perder o histórico. *Na Sino 6.12 (publicada em 10/11/2026):* só a conta Única muda de tipo; "Alterar frequência" sai (Mensal ↔ Anual bloqueado), e para outra frequência basta encerrar a série e transformar uma ocorrência que ficou avulsa.
- **Pagamentos** com data efetiva e status de atraso calculado automaticamente. *Na Sino 6.10 (publicada no GitHub em 30/10/2026):* pagamentos **parciais**, com total pago, saldo devedor, histórico e estorno sem apagar nada.
- **Tela Principal** com o total do mês, todas as contas do mês, atalho para editar e aviso de contas em atraso; tela **"Ver status"** com filtros. *Na Sino 6.13 (publicada em 12/11/2026):* Início, Categorias e Gráfico com visual modernizado, Nova conta com os tipos no próprio formulário, "Alterar término da recorrência" em Editar conta e o novo logotipo.
- **Detalhes da conta** com emoji e cor da categoria, status ao lado do pagamento e sempre os mesmos campos: valor, vencimento, categoria, parcela ("Parcela 3 de 12"), recorrência e descrição. *Na Sino 6.12 (publicada em 10/11/2026):* "Parcela X de Y" só nas parceladas e "Ocorrência X de Y" nas recorrências.
- **Gráfico** mensal e anual: total do período, total pago, evolução dos gastos, distribuição por categoria e comparação com o período anterior.
- **Categorias** com emoji e cor própria: 11 prontas para usar e até 30 por usuário. *Na Sino 6.13 (publicada em 12/11/2026):* 16 prontas para quem se cadastra (quem já tem conta mantém as suas). *Na Sino 6.14 (publicada em 28/11/2026):* mais as categorias padrão protegidas "Cartão de crédito" e "Compras à vista", fora do limite de 30.
- **Supercontas** *(Sino 6.14, publicada em 28/11/2026)*: **Em crédito**, com uma fatura por mês que agrupa compras únicas, recorrentes e parceladas; e **À vista**, que agrupa despesas já pagas por mês. *Na Sino 6.15 (publicada em 10/12/2026):* exclusão integral da compra parcelada e alteração da primeira fatura do parcelamento. *Na Sino 6.16 (publicada em 29/12/2026):* **fechamento das faturas**, com data opcional por período ou por fatura, situação futura, aberta ou fechada e sugestão da fatura pela data da compra.
- **Ajustes**: nome, e-mail, senha, tema **Claro ou Escuro**, Termos de Uso e Política de Privacidade, sair e **excluir a conta**.
- **Contas de usuário** com aceite dos Termos, senha mínima de 8 caracteres armazenada com PBKDF2 e confirmação do e-mail por **código** (cadastro, alteração de e-mail e "Esqueci minha senha").
- **Fechamento seguro**: fechar a janela enquanto um cadastro, uma alteração de e-mail ou uma recuperação de senha é gravado espera o fim da gravação.

## 📌 Situação da ERS v7.0

A [ERS v7.0](docs/ERS_Controle_de_Contas_v7.0.md) é o plano em andamento, dividido em entregas publicadas separadamente (detalhes na seção 15 dela):

- **E1–E4 concluídas:** licença (E1), versões e aceite dos Termos e da Política (E2, Sino 6.1), restrição de destinatários (E3, Sino 6.2) e envio real em produção restrita (E4, Sino 6.3). A E4 foi encerrada com ressalvas: a meta original de desempenho do serviço de códigos não foi atendida (risco aceito só para o uso restrito), e a revisão jurídica dos Termos e da Política continua pendente.
- **E5 (M5) concluída:** contador do nome do usuário oculto no Cadastro e em Editar nome (Sino 6.4, publicada em 16/10/2026).
- **E6 (M4) concluída:** descrição das contas com até 1000 caracteres percebidos, em campo de 2 a 8 linhas (Sino 6.5, publicada em 16/10/2026). *Na Sino 6.12 (publicada em 10/11/2026), o limite passa a 250.*
- **E7 (M2) concluída:** orientação "Registre suas primeiras contas e tenha tudo sob controle." em Início para quem ainda não tem contas (Sino 6.6, publicada em 16/10/2026).
- **E8 (M6) e E11 (M3) concluídas:** calendários em português, com o dia de hoje legível, e seletor de mês e ano em Início (Sino 6.7, publicada em 16/10/2026).
- **E9 (M1) e E10 (M11) concluídas:** espaços e caracteres invisíveis no e-mail e nas senhas, e linhas de conta legíveis em janelas estreitas (Sino 6.8, publicada em 16/10/2026, commit `cc2395c`).
- **E12 (M7) concluída:** comparativo por categoria em colunas, com um gráfico por categoria (Sino 6.9, publicada em 23/10/2026, junto da correção de acessibilidade do seletor de mês da E11).
- **E13 suspensa temporariamente (24/10/2026):** avaliação das plataformas, com diagnósticos registrados em [E13_M14_continuidade.md](docs/E13_M14_continuidade.md); nenhum APK gerado e nenhuma implementação Android.
- **Sino 6.9.1** ~~(candidata, ainda não publicada)~~ *(publicada no GitHub em 24/10/2026; [notas da versão](docs/notas-da-versao.md))*: nomes acessíveis nos botões só de ícone, como as setas de mês, de ano e do Gráfico, "Voltar", "Escolher data" e as ações das categorias; nas linhas de contas de Início, o editar e o marcar como paga ou pendente passam a ser lidos com o nome e o vencimento da conta. Aparência da interface sem mudança. Desempenho com 1.000 contas medido também na janela real ([desempenho](docs/desempenho-v6.md)); o pior caso continua acima de 2 s. Suíte com 1.302 testes aprovados. Outras pendências de acessibilidade continuam abertas, e o leitor de tela real não foi testado.
- **Sino 6.10** ~~(implementada e validada com ressalvas; ainda não publicada)~~ *(implementada e validada com ressalvas; publicada no GitHub em 30/10/2026; [notas da versão](docs/notas-da-versao.md))*: **pagamentos parciais**, fora das entregas E1–E18 por decisão da autora (regra 5.54 da ERS v7.0). Registro de pagamentos em partes, estorno rastreável, Editar conta reorganizado e proteção das ocorrências pagas nas recorrências. O banco passa da versão 9 para a 10 na primeira abertura, com backup; a Sino 6.9.1 não abre o banco atualizado sem restaurar esse backup. Nova versão da Política de Privacidade (30/10/2026, relevante: novo aceite no próximo login). Suíte com 1.595 testes aprovados; validação manual parcial; leitor de tela não testado.
- **Sino 6.11** ~~(em preparação; ainda não publicada)~~ *(publicada no GitHub em 02/11/2026; [notas da versão](docs/notas-da-versao.md))*: nova tela **Nova conta**, no padrão visual de Editar conta, com a recorrência escolhida no diálogo centralizado "Configurar recorrência" (Única, Mensal ou Anual, com ou sem término) e o resumo no próprio campo. Sem regra nova e sem mudança no banco (continua na versão 10). Fora das entregas E1–E18 (P46 da ERS v7.0).
- **Sino 6.12** ~~(validada tecnicamente e preparada para integração em 08/11/2026; ainda não publicada, sem etiqueta e sem data de publicação)~~ *(publicada no GitHub em 10/11/2026; [notas da versão](docs/notas-da-versao.md))*.
  - **O que traz:**
    - tipos de conta Única, **Parcelada** (2 a 36 parcelas, com prévia, edição de parcelas e "Alterar parcelamento"), Recorrente mensal e anual;
    - recorrências de **valor fixo ou variável**, com "Valor pendente", que não é R$ 0,00 nem entra nos totais e bloqueia pagamentos até o valor ser informado;
    - conversão Fixo ↔ Variável;
    - transformação só a partir da conta Única;
    - pagamentos e estornos preservados em todas as operações;
    - descrição de até 250 caracteres.
  - **Banco de dados:** passa da versão **10** para a **11** (só acrescenta estruturas, com backup antes). A Sino 6.11 não abre o banco atualizado sem restaurar a versão 10.
  - **Testes:**
    - 1.894 testes automáticos aprovados;
    - ensaios de migração aprovados (38/38 e 27/27, este com pagamentos e estornos);
    - validação automatizada da interface e da acessibilidade;
    - validação manual da autora 24/24;
    - validação pessoal com o banco da autora 14/14 (10/11/2026).
  - **Ressalvas:**
    - o leitor de tela não foi testado;
    - a responsividade em 320 px e outros ajustes visuais ficam para a Sino 6.13.
  - **Documentação:** regras no [anexo da 6.12](docs/sino-6.12-regras.md) e nas [notas da versão](docs/notas-da-versao.md). Fora das entregas E1–E18 (5.55 da ERS v7.0).
- **Sino 6.13** *(publicada no GitHub em 12/11/2026; [notas da versão](docs/notas-da-versao.md))*: modernização visual, Nova conta e logotipo.
  - **O que traz:**
    - Nova conta com os quatro tipos no próprio formulário (a Superconta aparece só como visual, sem gravar nada);
    - quantidade de parcelas digitável, resumo curto da Recorrência em Editar e "Alterar término da recorrência", gravado numa única transação;
    - 16 categorias predefinidas para usuários novos;
    - Início, Ver status, Contas em atraso, Categorias e Gráfico modernizados, com foco visível pelo teclado e telas estreitas corrigidas;
    - o novo logotipo no login, na recuperação de senha, na confirmação do código e em Início.
  - **Banco de dados:** sem mudança (continua na versão 11).
  - **Testes:** 2.050 testes automáticos, com 52 falhas preexistentes e nenhuma regressão nova; 156 testes novos aprovados; validação visual da autora aprovada. *As 52 foram recuperadas na Sino 6.13.1.*
  - **Ressalvas:** margem de 24 px depois do login, rótulos da Evolução em 320 px, filtros de Ver status sem foco pelo teclado e leitor de tela não testado.
  - **Documentação:** [anexo da 6.13](docs/sino-6.13.md) e [notas da versão](docs/notas-da-versao.md). Fora das entregas E1–E18 (5.56 da ERS v7.0). As Supercontas (F1) continuam futuras. *Atualização (28/11/2026):* as Supercontas estão na Sino 6.14 (abaixo).
- **Sino 6.13.1** *(publicada no GitHub em 12/11/2026; [notas da versão](docs/notas-da-versao.md))*: versão de correção da 6.13.
  - **O que traz:** testes das 52 ocorrências atualizados, verificação automática de legibilidade restaurada e cor explícita nos cartões de tipo da Nova conta e no campo "Valor por parcela (estimado)", sem mudança visual.
  - **Banco de dados:** sem mudança (continua na versão 11).
  - **Testes:** 2.052 testes automáticos, sem falhas nem erros.
  - **Documentação:** [anexo da 6.13.1](docs/sino-6.13.1.md).
- **Sino 6.14** ~~(versão candidata em 28/11/2026, integrada e aprovada na conferência visual; ainda não implantada nem publicada)~~ *(publicada no GitHub em 28/11/2026, etiqueta `sino-6.14`; [notas da versão](docs/notas-da-versao.md))*: Supercontas, categorias padrão e Gráfico.
  - **O que traz:**
    - **Superconta Em crédito**: compras agrupadas numa fatura por mês, com total estimado ou informado, compras únicas, recorrentes e parceladas, e pagamentos parciais;
    - **Superconta À vista**: despesas já pagas (Débito, Pix ou Dinheiro) agrupadas por mês;
    - categorias padrão protegidas "Cartão de crédito" e "Compras à vista", com 32 cores na paleta;
    - Gráfico com o painel único "Gastos por categoria" (rosca e lista de todas as categorias), a "Evolução" em largura total e a dica nas fatias.
  - **Banco de dados:** passa da versão **11** para a **13** (só acrescenta estruturas, com backup antes de cada migração). A Sino 6.13.1 não abre o banco atualizado sem restaurar a cópia anterior. Os Comprovantes passam a usar a futura versão 14 *(desde a Sino 6.16, a futura versão 15)*.
  - **Testes:** 2.825 testes automáticos aprovados no protótipo encerrado e na validação final da versão (`043415d`); ensaios de migração e recuperação sobre cópias do banco pessoal aprovados; conferência visual da autora com uma cópia migrada aprovada.
  - **Implantação local (28/11/2026):** banco pessoal da autora migrado para a versão 13 pela migração assistida, com 0 divergências na validação dos dados, e conferência final aprovada pela autora.
  - **Documentação:** [anexo da 6.14](docs/sino-6.14.md); histórico do desenvolvimento em [F1 sobre a 6.13.1](docs/f1-supercontas-etapa-isolada.md) e [F1 À Vista](docs/f1-avista.md). Fora das entregas E1–E18 (5.57 da ERS v7.0).
- **Sino 6.15** *(publicada no GitHub em 10/12/2026, etiqueta `sino-6.15`; [notas da versão](docs/notas-da-versao.md))*: compras parceladas da Superconta Em crédito.
  - **O que traz:** exclusão integral da compra parcelada ("Descontar do total" ou "Manter o total", com prévia e pagamentos preservados, inclusive com valor pago acima do total) e alteração da primeira fatura do parcelamento (redistribui todas as parcelas, sem mudar os totais informados).
  - **Banco de dados:** sem mudança (continua na versão 13).
  - **Testes:** 2.939 testes automáticos aprovados.
  - **Documentação:** [anexo da 6.15](docs/sino-6.15.md); seção 5.58 da ERS v7.0.
- **Sino 6.16** *(publicada no GitHub em 29/12/2026, etiqueta `sino-6.16`; [notas da versão](docs/notas-da-versao.md))*: fechamento das faturas da Superconta Em crédito.
  - **O que traz:** data de fechamento opcional, com padrão por período e ajuste individual; fatura futura, aberta ou fechada; sugestão da fatura pela data da compra. Nas contas comuns, "Informar valor" abre a edição com o cursor no valor.
  - **Banco de dados:** passa da versão 13 para a **14** (só acrescenta estruturas, com backup antes). Os Comprovantes passam a usar a futura versão 15.
  - **Testes:** 3.073 testes automáticos aprovados; ensaio da migração com uma cópia do banco pessoal, sem divergências.
  - **Documentação:** [anexo da 6.16](docs/sino-6.16.md); seção 5.59 da ERS v7.0.
- **E14–E15 pendentes:** preparação e piloto da disponibilização para outras pessoas.
- **E16–E18 pendentes:** comprovantes em imagem e backup completo.
- **Faturas (M13):** proposta ainda candidata, sem aprovação.
- **Envio de e-mails para outras pessoas (M8):** adiado.

O Sino continua sendo um projeto de **portfólio e de uso pessoal da autora**, sem liberação pública.

## 📌 Situação da v6.0 (04/10/2026)

*Registro do encerramento da v6.0; o estado atual está na seção acima.*

**Concluído:** todas as funcionalidades acima, verificadas com 879 testes automáticos do aplicativo e 151 do serviço de códigos, além de validações manuais registradas na ERS (seções 13.3 a 13.6).

**Parcial:**

- A confirmação de e-mail por código funciona com o serviço de códigos ([`servidor/`](servidor/)) rodando **no próprio computador**. A integração com a Resend está implementada, mas a entrega real de e-mails não foi validada. *(Situação na v6.0. Desde a Sino 6.3, o serviço está publicado em produção restrita, com entrega real validada para os endereços autorizados da autora.)*
- Contraste dos dois temas medido nos testes em todas as telas, nos campos, nos gráficos de barras e nos estados principais. Ficam fora as fatias do gráfico de rosca nas cores das categorias (identificadas também pela legenda em texto), os controles desativados e o que o Flutter desenha por conta própria (calendário, dicas, foco).
- Desempenho com 1.000 contas [medido](docs/desempenho-v6.md): abaixo de 2 s por operação na consulta ao banco e na montagem das telas (máximo de 1,7 s no pior caso, com 1.000 contas no mesmo mês). ~~A renderização da janela não foi medida.~~ *Atualização (24/10/2026):* na janela real, as ações ficaram abaixo de 0,6 s com 1.000 contas distribuídas; no pior caso (1.000 contas num único mês), abrir esse mês em Início passa de 2 s (de 2,1 a 2,5 s, antes do desenho da tela). Tratamento pendente de decisão.
- Termos de Uso e Política de Privacidade integrados ao app e aprovados pela autora para portfólio e demonstração local (04/10/2026); revisão jurídica pendente.

**Adiado para uso por outras pessoas:** publicação do serviço de códigos e envio real de e-mails (hospedagem, domínio, responsável pela operação), revisão jurídica dos Termos e da Política e decisão sobre versionamento do texto aceito. Por isso, o Sino era, na v6.0, um projeto de **portfólio e demonstração local**, não um aplicativo pronto para uso por terceiros. *(Na ERS v7.0, as versões dos documentos e o novo aceite foram feitos na Sino 6.1, e o envio real em produção restrita na Sino 6.3; a revisão jurídica e a disponibilização a outras pessoas continuam pendentes.)*

## 📸 Telas

> [!NOTE]
> Capturas reais da **Sino 6.16**, com **dados fictícios** e banco próprio. Legendas e origem em [`docs/capturas/`](docs/capturas/README.md).

### Início

Total do mês, avisos de vencimento e atraso e as contas do mês.

<p align="center">
  <img src="docs/capturas/v6.16/inicio-claro.png" width="820" alt="Tela Início no tema Claro, com o total do mês, avisos e lista de contas (dados fictícios)">
</p>

### Contas, recorrências e pagamentos

| | |
|---|---|
| <img src="docs/capturas/v6.16/nova-conta-parcelada.png" width="400" alt="Nova conta do tipo Parcelada, com 10 parcelas e o valor estimado de cada uma (dados fictícios)"><br>Nova conta **parcelada**, com o valor de cada parcela calculado | <img src="docs/capturas/v6.16/nova-conta-recorrente.png" width="400" alt="Nova conta do tipo Recorrente mensal, com valor fixo ou variável (dados fictícios)"><br>Nova conta **recorrente**, de valor fixo ou variável, com ou sem término |
| <img src="docs/capturas/v6.16/detalhes-parcelada.png" width="400" alt="Detalhes de uma conta parcelada, na parcela 4 de 10 (dados fictícios)"><br>Detalhes de uma conta parcelada (parcela 4 de 10) | <img src="docs/capturas/v6.16/pagamentos-parciais.png" width="400" alt="Detalhes de uma conta com dois pagamentos parciais e o saldo devedor (dados fictícios)"><br>Pagamentos parciais, com total pago e saldo devedor |
| <img src="docs/capturas/v6.16/valor-pendente.png" width="400" alt="Detalhes de uma conta de valor variável com valor pendente e a ação Informar valor (dados fictícios)"><br>Conta com **valor pendente** e a ação "Informar valor" | <img src="docs/capturas/v6.16/informar-valor.png" width="400" alt="Editar conta aberta por Informar valor, com o cursor no campo Valor (dados fictícios)"><br>"Informar valor" abre a edição com o cursor no campo Valor |

### Supercontas e faturas

Na Superconta **Em crédito**, cada fatura mostra o fechamento, o vencimento, o saldo devedor e as compras do mês.

<p align="center">
  <img src="docs/capturas/v6.16/fatura.png" width="820" alt="Fatura de dezembro da Superconta Em crédito, com fechamento, vencimento e saldo devedor (dados fictícios)">
</p>

| | |
|---|---|
| <img src="docs/capturas/v6.16/fatura-compras.png" width="400" alt="Compras da fatura, valor detalhado, valor não detalhado e pagamento registrado (dados fictícios)"><br>Detalhamento da fatura: compras, valor não detalhado e pagamentos | <img src="docs/capturas/v6.16/compra-sugestao.png" width="400" alt="Adicionar compra com a fatura de janeiro sugerida pela data da compra (dados fictícios)"><br>**Sugestão da fatura** pela data da compra e pelo fechamento |
| <img src="docs/capturas/v6.16/nova-superconta.png" width="400" alt="Nova superconta Em crédito, com as datas de fechamento e vencimento (dados fictícios)"><br>Nova Superconta Em crédito, com fechamento e vencimento | <img src="docs/capturas/v6.16/fechamento-escopo.png" width="400" alt="Diálogo que pergunta se o novo fechamento vale para esta fatura ou também para as seguintes (dados fictícios)"><br>Mudança do **fechamento**: só esta fatura ou também as seguintes |

Na Superconta **À vista**, as despesas já pagas ficam agrupadas por mês.

<p align="center">
  <img src="docs/capturas/v6.16/superconta-a-vista.png" width="820" alt="Superconta À vista com compras pagas por Pix, débito e dinheiro (dados fictícios)">
</p>

### Gráfico

Gastos por categoria, evolução dos últimos meses e comparação com o mês anterior.

<p align="center">
  <img src="docs/capturas/v6.16/grafico-mensal.png" width="820" alt="Gráfico mensal com o resumo do mês e os gastos por categoria (dados fictícios)">
</p>

<p align="center">
  <img src="docs/capturas/v6.16/grafico-evolucao.png" width="820" alt="Evolução dos gastos nos últimos seis meses e comparação com novembro (dados fictícios)">
</p>

<details>
<summary><strong>Mais telas</strong>: Login, Cadastro, Categorias, Ver status, Registrar pagamento, Ajustes e Gráfico anual</summary>

<br>

| | |
|---|---|
| <img src="docs/capturas/v6.16/login.png" width="400" alt="Tela de Login com os campos vazios (dados fictícios)"><br>Login | <img src="docs/capturas/v6.16/cadastro.png" width="400" alt="Tela de cadastro com os campos vazios e o aceite dos Termos (dados fictícios)"><br>Cadastro, com o aceite dos Termos e da Política |
| <img src="docs/capturas/v6.16/categorias.png" width="400" alt="Tela Categorias, com as categorias padrão protegidas (dados fictícios)"><br>Categorias, com as duas padrão protegidas | <img src="docs/capturas/v6.16/ver-status.png" width="400" alt="Tela Ver status com o filtro Todas (dados fictícios)"><br>Ver status, com filtros |
| <img src="docs/capturas/v6.16/registrar-pagamento.png" width="400" alt="Diálogo Registrar pagamento parcial (dados fictícios)"><br>Registro de um pagamento parcial | <img src="docs/capturas/v6.16/ajustes.png" width="400" alt="Tela Ajustes (dados fictícios)"><br>Ajustes |
| <img src="docs/capturas/v6.16/grafico-anual.png" width="400" alt="Gráfico anual com os gastos por categoria (dados fictícios)"><br>Gráfico anual | |

</details>

<details>
<summary><strong>Tema Escuro</strong>: Início, Fatura e Gráfico</summary>

<br>

| | |
|---|---|
| <img src="docs/capturas/v6.16/inicio-escuro.png" width="400" alt="Tela Início no tema Escuro (dados fictícios)"><br>Início | <img src="docs/capturas/v6.16/fatura-escuro.png" width="400" alt="Fatura da Superconta Em crédito no tema Escuro (dados fictícios)"><br>Fatura |
| <img src="docs/capturas/v6.16/grafico-escuro.png" width="400" alt="Gráfico mensal no tema Escuro (dados fictícios)"><br>Gráfico mensal | |

</details>

<details>
<summary><strong>Protótipos da v6.0</strong> (histórico)</summary>

<br>

Protótipos feitos antes da implementação, mantidos como registro da direção visual da versão. As telas atuais são as capturas acima.

<p align="center">
  <img src="docs/prototipos/13_detalhe_conta.png" width="640" alt="Protótipo da v6.0: tela Detalhes da conta">
</p>

<p align="center">
  <img src="docs/prototipos/10_grafico_mensal.png" width="300" alt="Protótipo da v6.0: tela Gráfico, visualização mensal">
</p>

</details>

## 🛠️ Tecnologias

- **Python 3.11**
- **[Flet](https://flet.dev) 0.86.5**, para a interface desktop
- **SQLite**, para o armazenamento local dos dados
- **unittest** (biblioteca padrão do Python), para os testes automatizados
- **httpx** e **cryptography**, no cliente do serviço de códigos de e-mail
- **TypeScript**, **Cloudflare Workers** com **Durable Objects** (SQLite) e **Resend**, no serviço de códigos de e-mail, publicado em produção restrita (envio só para endereços autorizados) e também executável localmente; testes com **Vitest**

## ▶️ Como executar

Pré-requisito: Python 3.11.

```bash
git clone https://github.com/carinne-batista11/sino.git
cd sino

python3 -m venv .venv
source .venv/bin/activate        # no Windows: .venv\Scripts\activate

pip install -r requirements.txt
python3 backend/main.py
```

Na primeira execução, o banco de dados é criado automaticamente em `database/sino.db`. Esse arquivo fica apenas na sua máquina e não é versionado.

O aplicativo vem configurado para o serviço de códigos em **produção restrita**: só endereços autorizados pela autora recebem códigos. Para qualquer outro endereço, o cadastro e a alteração de e-mail mostram "O envio de códigos está restrito nesta fase do Sino." e nada é gravado (por isso, não é possível criar uma conta nova); a recuperação de senha mantém a resposta neutra, sem envio. O login de contas existentes continua local e funciona sem internet. Se o app for aberto fora do `.venv`, sem o pacote `cryptography`, a confirmação por e-mail aparece como indisponível.

### Demonstração local

Para experimentar o cadastro, a recuperação de senha e a alteração de e-mail sem enviar e-mails, use o [modo de demonstração](servidor/README.md#modo-de-demonstração-desenvolvimento) (precisa também do Node.js 24). Na raiz do projeto:

```bash
.venv/bin/python servidor/ferramentas/demonstracao.py ~/sino-demonstracao --node-bin <pasta do npx>
```

A janela se chama "Sino — Demonstração", usa um banco próprio (o banco real nunca é copiado) e os códigos chegam a uma caixa de mensagens neste computador. Isso **não comprova** acesso ao endereço de e-mail informado.

## 🧪 Testes

Com o ambiente virtual `.venv` ativado e as dependências instaladas (veja "Como executar"):

```bash
python3 -m unittest discover tests
```

A suíte (879 testes na entrega da v6.0; 1070 na Sino 6.3; 1.595 na Sino 6.10; 1.615 na Sino 6.11; 1.894 na Sino 6.12; 2.050 na Sino 6.13, com 52 falhas preexistentes; 2.052 na Sino 6.13.1, sem falhas; 2.825 na Sino 6.14; 2.939 na Sino 6.15; **3.073 na Sino 6.16**, a versão atual, sem falhas) precisa do `.venv`: o cliente do serviço de códigos usa o `cryptography`, instalado pelo `requirements.txt`. Ela cobre a camada de dados (recorrência e geração de ocorrências, edição e exclusão com escopo, pagamentos, categorias e autenticação), as telas e o cliente do serviço de códigos. Cada teste de dados roda em um banco SQLite temporário e isolado, sem tocar nos dados reais do aplicativo. Nenhum teste acessa a rede externa; alguns usam conexões locais em `127.0.0.1` e os comandos `git`, `tar` e `ss` (Linux).

Os testes do serviço de códigos (`servidor/`; 151 testes na v6.0, 260 na Sino 6.3) usam Node.js 24 e rodam localmente, sem conta em serviços externos:

```bash
cd servidor
npm ci
npm test
```

## 📁 Estrutura

```
backend/    interface do aplicativo (Flet), paleta de cores do tema e cliente do serviço de códigos
database/   camada de dados (SQLite)
docs/       especificações (ERS), notas da versão, contrato do serviço de códigos e protótipos de interface
servidor/   serviço de códigos de e-mail (produção restrita; também roda localmente)
tests/      testes automatizados do aplicativo
```

## 📄 Documentação

- [ERS v7.0](docs/ERS_Controle_de_Contas_v7.0.md): plano em andamento, com as mudanças em relação à v6.0, as decisões e a situação das entregas (seção 15); histórico das análises em [propostas da ERS v7.0](docs/ERS_v7.0_propostas.md)
- [ERS v6.0](docs/ERS_Controle_de_Contas_v6.0.md): base vigente para tudo o que a v7.0 não altera, concluída para portfólio e demonstração local (estado das Etapas 8 a 10 nas seções 13.3 a 13.5; encerramento e rastreabilidade dos testes na seção 13.6)
- [ERS v5.0](docs/ERS_Controle_de_Contas_v5.0.md): versão implementada e auditada
- [Notas da versão](docs/notas-da-versao.md)
- [Contrato do serviço de códigos](docs/contrato-servico-codigos.md)
- [Validação da Etapa 8](docs/validacao-etapa8.md): resumo das validações manuais, com ressalvas
- [Desempenho da v6.0](docs/desempenho-v6.md): ambiente, método e resultados da medição com 1.000 contas
- [Sino 6.14](docs/sino-6.14.md): Supercontas, categorias padrão, Gráfico, migrações v12 e v13, ensaios e procedimento de migração assistida
- [Sino 6.15](docs/sino-6.15.md): exclusão integral e primeira fatura das compras parceladas
- [Sino 6.16](docs/sino-6.16.md): fechamento das faturas, foco ao informar o valor, migração v14, testes e limitações
- [Paleta das categorias](docs/paleta_sino.html): as 32 cores das categorias da Sino 6.14, na ordem do seletor, com as 16 categorias criadas para usuários novos e as 2 categorias padrão das supercontas (a página da v6.0, com 30 cores e 11 categorias, está em [paleta_sino_v6.0.html](docs/paleta_sino_v6.0.html)). É uma página HTML: depois de clonar o repositório, abra o arquivo no navegador (por exemplo, `xdg-open docs/paleta_sino.html` no Linux); no GitHub, o link mostra só o código-fonte da página.

Versões anteriores da ERS e os protótipos de interface estão em [`docs/`](docs/).

## 👩‍💻 Autora

**Carinne Batista**

O Sino é um projeto de portfólio, construído para praticar o ciclo completo de desenvolvimento de software: especificação de requisitos, modelagem de dados, implementação, testes e documentação.

## Licença

O Sino é distribuído sob a **licença MIT com a condição "Commons Clause" v1.0**. O texto completo está no arquivo [`LICENSE`](LICENSE). **Não é uma licença open source:** o código-fonte está disponível, mas o direito de vender não é concedido.

Em resumo (o que vale é o texto do [`LICENSE`](LICENSE)):

* **Permitido:** usar, estudar, copiar, modificar e redistribuir, inclusive versões modificadas, mantendo os avisos de licença (com a Commons Clause).
* **Não concedido:** vender o Sino, ou seja, fornecer a terceiros, mediante pagamento ou outra contrapartida, um produto ou serviço cujo valor derive inteira ou substancialmente da funcionalidade do Sino. Cobranças por hospedagem, consultoria ou suporte relacionados ao Sino só entram nessa condição quando o valor do serviço deriva inteira ou substancialmente da funcionalidade do Sino; serviços que não se enquadram nisso não são afetados por ela. Para o que se enquadra, é preciso autorização da autora.
* **Alcance:** o código, os testes, as ferramentas e os documentos e imagens de autoria de Carinne Batista neste repositório. Bibliotecas, fontes, emojis e ícones de terceiros seguem as próprias licenças.
* **Versões anteriores:** até o commit `a8302c2`, inclusive, o repositório foi distribuído somente sob a licença MIT. Quem obteve essas versões mantém, sobre elas, as permissões da MIT.
