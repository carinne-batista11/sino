# Especificação de Requisitos de Software (ERS)

## Projeto: Aplicativo de Controle de Contas — Sino

**Autora:** Carinne Batista
**Versão:** 7.0
**Data:** 4 de outubro de 2026
**Versão anterior:** 6.0 (concluída para portfólio e demonstração local em 04/10/2026; preservada sem alterações)
**Status:** **Planejamento geral da v7.0, a implementar em entregas.** Revisão de 06/10/2026 (P33): a ERS v7.0 é o **plano geral**; cada entrega é implementada, testada, documentada e publicada separadamente como uma versão do aplicativo (seção 15). As decisões de produto estão na seção 13.1, as pendências na 13.4, e as propostas técnicas da 13.2 estão sujeitas a revisão na implementação. Prioridades: **1** licença (M9: MIT + Commons Clause escolhida em 06/10/2026, P36); **2** envio real de e-mails; **3** melhorias de UX; **4** disponibilização para outras pessoas (M14); **5** comprovantes, Faturas (candidata) e pendências.
**Origem:** decisões registradas em [ERS_v7.0_propostas.md](ERS_v7.0_propostas.md) (planejamento de 04/10/2026, preservado como histórico das escolhas e das análises).

---

## Como ler este documento

A ERS v7.0 **descreve só o que muda** em relação à [ERS v6.0](ERS_Controle_de_Contas_v6.0.md). Tudo o que não for alterado aqui continua valendo como está na v6.0: regras, requisitos, casos de teste e decisões. A numeração das seções acompanha a da v6.0; seções sem mudanças (por exemplo, 3 e 4) são omitidas.

Convenções:

* **[v7 novo]**: regra ou requisito criado nesta versão.
* **[v7 altera X]**: substitui ou completa o item X da v6.0; o restante de X continua valendo.
* **Mn**: melhoria do planejamento de origem (M1 a M14; M13 é candidata).
* **Pn**: decisão de produto (P1 a P12 vêm da v6.0; P13 em diante, desta versão).
* **Tn**: decisão técnica (T1 a T5 vêm da v6.0; T6 em diante, desta versão). As desta versão são **propostas técnicas sujeitas a revisão** na implementação.
* **En**: entrega publicada separadamente (seção 15).
* **Versões:** "ERS v7.0" é a versão **deste documento de planejamento**; as revisões dele são registradas por data no histórico. As **versões do aplicativo** (Sino 6.1, 6.2…) são outra numeração, uma por entrega publicada (seção 15.2).

---

# 1. Objetivo da v7.0

Melhorar a experiência de uso e a robustez do Sino, abrir caminho para o uso por outras pessoas com segurança jurídica e técnica, e acrescentar comprovantes em imagem às contas:

* tratar espaços acidentais em e-mails e senhas (M1);
* orientar o usuário que ainda não tem contas e facilitar a navegação entre meses (M2, M3);
* ampliar a descrição e simplificar o campo de nome (M4, M5);
* calendário em português e legível (M6);
* comparativo de gastos por categoria em colunas (M7);
* envio real de códigos por e-mail, inicialmente restrito (M8);
* comprovantes em imagem, com backup completo por ferramenta de manutenção (M10);
* linhas de conta legíveis em janelas estreitas (M11);
* versionamento e novo aceite dos Termos e da Política, com revisão jurídica antes de terceiros (M12);
* licença que preserve a possibilidade de a autora comercializar o Sino e impeça a comercialização por terceiros sem autorização (M9);
* avaliação da disponibilização para outras pessoas, em desktop e/ou mobile, com piloto restrito antes de uma liberação mais ampla (M14).
* *Atualização (30/10/2026):* pagamentos parciais das contas comuns, com estorno rastreável e proteções nas recorrências (5.54, Sino 6.10), acrescentados por decisão da autora fora do planejamento original (P44).
* *Atualização (02/11/2026):* nova apresentação da tela Nova conta, no padrão de Editar conta, sem regra nova (8, Sino 6.11), por decisão da autora fora do planejamento original (P46).

# 2. Escopo

## 2.1 Escopo completo da ERS v7.0

* **Prioridade 1 — Licença:** M9 (reaberta em 06/10/2026). *Atualização (16/10/2026):* licença MIT + Commons Clause escolhida (P36) e aplicada na E1, concluída e publicada em 06/10/2026 (commit `58b4382`); revisão jurídica e avaliação de registro no INPI pendentes, sem gasto autorizado (2.5, 13.4).
* **Prioridade 2 — Envio real de e-mails:** M12 (parte técnica: versões e registro do aceite) e M8, em **ambiente restrito** aos endereços autorizados da autora.
* **Prioridade 3 — Melhorias de UX:** M1, M2, M3, M4, M5, M6, M11 e M7, uma entrega por melhoria.
* **Prioridade 4 — Disponibilização para outras pessoas:** M14, avaliação de desktop e/ou mobile e preparação de um **piloto restrito**. A liberação mais ampla é uma etapa separada (seção 11.3).
* **Prioridade 5 — Funcionalidades maiores:** M10 (comprovantes), em entregas próprias.
* *Atualização (30/10/2026):* **pagamentos parciais** (5.54) entram como versão própria, a **Sino 6.10**, fora das entregas E1–E18 e das prioridades acima, por decisão da autora (P44). Não altera o escopo exigido para a Sino 7.0 (11.2).
* *Atualização (02/11/2026):* a **nova tela Nova conta** entra como versão própria, a **Sino 6.11** ~~(em preparação)~~ (publicada em 02/11/2026), fora das entregas E1–E18 e das prioridades acima, por decisão da autora (P46). Não altera o escopo exigido para a Sino 7.0 (11.2).

## 2.2 Fora do escopo completo da v7.0

* **M13 — Faturas:** proposta **candidata** (seção 2.4). Só entra no escopo depois que as regras forem fechadas e a inclusão aprovada.
* **Notificações:** backlog, sem implementação aprovada.
* **Lançamento mobile:** sem compromisso. A versão mobile é **avaliada** na M14.
* Comprovantes em PDF, contorno nas fatias da rosca e as ideias deixadas fora da M1 (forma de gravação do e-mail, alfabeto internacional, ponto obrigatório no domínio): banco de ideias (seção 14).
* **L1 — limpeza das contas antigas de teste:** resolvida na instalação principal em 06/10/2026, por decisão da autora: banco reinicializado vazio (schema v8), com backup de recuperação fora do Git e nova referência.

## 2.3 Três metas distintas (P33)

* **Entrega publicada:** uma evolução do Sino, implementada, testada, documentada e publicada sozinha (critérios em 11.1). Não é preciso concluir todo o escopo para publicar melhorias.
* **Escopo completo da ERS v7.0:** todas as entregas do escopo (2.1) publicadas, **inclusive o envio real validado em ambiente restrito** (P30). Só então o aplicativo passa a se chamar **Sino 7.0** (critérios em 11.2).
* **Liberação para terceiros:** etapa posterior e separada, com **piloto restrito** antes da liberação mais ampla (11.3). Ter o provedor de e-mail funcionando **não** significa que o aplicativo está pronto para terceiros. O uso restrito **não** é tratado como isenção automática de obrigações legais.

## 2.4 Proposta candidata (não aprovada)

* **M13 — Categoria especial "Faturas"** (06/10/2026): agrupar despesas numa fatura, que aparece como uma única conta em Início, com o total calculado pela soma dos itens; os gráficos mostram as categorias reais dos itens, sem duplicar valores.
* A análise (impactos no modelo de dados, nas migrações, nas recorrências, nos totais, nos gráficos, na exclusão de usuários e nos comprovantes) e as decisões abertas (G1–G7) estão em [ERS_v7.0_propostas.md](ERS_v7.0_propostas.md#m13--categoria-especial-faturas-proposta-candidata-06102026).
* **Não faz parte do escopo nem dos critérios de conclusão** até a autora fechar as regras e aprovar a inclusão.
* Requisito já registrado pela autora (06/10/2026): parcelas e recorrências **não podem desaparecer silenciosamente** quando a fatura do mês for excluída ou estiver paga. O conflito com as propostas iniciais (casos C1–C4) será decidido antes das demais escolhas.
* Se aprovada, Faturas terá migração própria, conforme o modelo aprovado (9.1).

## 2.5 Licença (M9)

* **Objetivo da autora:** preservar a possibilidade de comercializar o Sino no futuro e impedir a comercialização por terceiros sem autorização.
* **Licença escolhida (P36, 06/10/2026): MIT + "Commons Clause" License Condition v1.0**, com os **textos oficiais sem alteração** de cláusulas (campos: Software: Sino; License: MIT License; Licensor: Carinne Batista). Substitui o caminho A (P35) e a licença própria, que ficam só no histórico do planejamento.
  * **Permitido** (licença-base MIT, sujeita à Commons Clause): usar (inclusive para fins pessoais, acadêmicos ou em empresas), estudar, copiar, modificar e redistribuir, inclusive versões modificadas e gratuitas, mantendo os avisos.
  * **Não concedido:** "Sell", ou seja, fornecer a terceiros, mediante pagamento ou outra contrapartida, um produto ou serviço cujo valor derive inteira ou substancialmente da funcionalidade do Sino. Cobranças por hospedagem, consultoria ou suporte relacionados ao Sino entram nessa condição **só quando** o valor deriva inteira ou substancialmente da funcionalidade dele; não se afirma que toda cobrança por esses serviços seja proibida. A autora **aceitou esse alcance**.
  * A autora continua livre para cobrar pela distribuição oficial (é a titular).
  * **Não é open source:** o resultado é apresentado como "MIT + Commons Clause" e "código-fonte disponível", nunca só como "MIT".
* **Alcance:** conteúdo de autoria da autora no repositório: código, testes, ferramentas e documentação associada (documentos, imagens, paleta, capturas, protótipos). Componentes de terceiros mantêm as próprias licenças. Isso resolve o bloco 3: os documentos e imagens seguem a mesma licença.
* **Histórico MIT:** até o commit `a8302c2` (último publicado sob MIT), inclusive, o repositório foi distribuído somente sob MIT; quem obteve essas versões mantém essas permissões sobre elas. O marco é o commit que introduz o novo `LICENSE`, logo depois de `a8302c2`. O commit local `33b8db2`, nunca publicado, foi refeito e consolidado com a licença (opção B, 06/10/2026), com uma referência local guardada para recuperação.
* **Revisão jurídica:** pendente. Inclui a contradição entre o texto da Commons Clause e as perguntas frequentes dela sobre consultoria, o critério "inteira ou substancialmente" e a leitura conjunta com a MIT.
* Histórico das decisões: bloco 1 (P34) e bloco 2 (P35, substituído) em [ERS_v7.0_propostas.md](ERS_v7.0_propostas.md#decisão-da-licença-em-blocos-06102026).

---

# 5. Regras de Negócio [v7 novo e alterações]

## 5.40 Caracteres de espaço e invisíveis (lista E1) [v7 novo, M1]

Lista fixa de **31 caracteres**, usada pelas regras 5.41 e 5.42:

| Grupo | Caracteres |
|---|---|
| Controles de espaço | U+0009, U+000A, U+000B, U+000C, U+000D, U+001C, U+001D, U+001E, U+001F, U+0085 |
| Espaços | U+0020, U+00A0, U+1680, U+2000 a U+200A, U+202F, U+205F, U+3000 |
| Separadores | U+2028, U+2029 |
| Invisíveis de largura zero | U+200B, U+FEFF |

Os 29 primeiros são o conjunto que o Python 3.11 considera espaço em branco; a lista explícita é a regra, independentemente da linguagem.

## 5.41 Entrada de e-mail [v7 novo, M1; completa 5.31]

* Em **Login, Cadastro, "Esqueci minha senha" e novo e-mail em Ajustes**, uma **limpeza de entrada única** do aplicativo remove os caracteres da lista 5.40 **somente das extremidades** do e-mail, antes de qualquer validação ou consulta.
* **Nada é removido do meio** do e-mail.
  * **Cadastro, "Esqueci minha senha" e novo e-mail:** se houver caractere da lista no meio, o e-mail é recusado com **"Remova os espaços ou caracteres invisíveis do meio do e-mail."**; nada é consultado nem enviado ao serviço.
  * **Login:** a consulta é feita normalmente com o e-mail limpo nas extremidades; a mensagem acima aparece **somente se o login falhar e a entrada contiver** caractere da lista no meio.
* **Ao enviar o formulário**, o campo de e-mail passa a mostrar a versão limpa nas extremidades, mesmo que outra validação impeça o envio; não muda durante a digitação nem ao sair do campo; mensagens que repetem o endereço usam a versão limpa.
* A **regra compartilhada de formato** (serviço, cliente e camada de dados) e o **contrato do serviço** não mudam; o login continua sem aplicar a regra de formato, para não bloquear contas antigas.
* Nenhum e-mail gravado é alterado; sem migração.

## 5.42 Espaços e invisíveis nas senhas [v7 novo, M1; completa 5.33]

* **Senhas existentes** são comparadas **exatamente** como digitadas: sem remover caracteres, sem normalização Unicode, sem segunda tentativa e sem alterar hashes.
* Nos **quatro lugares que conferem uma senha existente** (login, senha atual em "Alterar senha", senha em "Alterar e-mail" e senha em "Excluir conta"), **somente depois de uma recusa**, se a senha digitada tiver caractere da lista 5.40 no início ou no fim, a mensagem de recusa ganha: **"Verifique se há espaços ou caracteres invisíveis no início ou no fim da senha."** Se a senha for aceita, nada aparece. Quando 5.41 também se aplicar ao login, as duas orientações aparecem juntas, sem repetir a mensagem principal.
* **Senhas novas** (cadastro, "Alterar senha" e recuperação) são recusadas se tiverem, **em qualquer posição**, algum caractere da lista 5.40, com **"A senha não pode conter espaços nem caracteres invisíveis."** A proibição não se amplia a outros caracteres. A ordem das recusas é mantida: regras da senha antes de "As senhas não coincidem." (P11).

## 5.43 Usuário sem contas e mês vazio [v7 novo, M2; altera 5.15]

* **Usuário sem contas:** nenhuma conta dele em nenhum mês, calculado pelos dados atuais (sem marca de primeiro acesso); se todas forem excluídas, a regra volta a valer.
* Para esse usuário, no lugar do aviso "Suas contas estão em dia!" aparece **"Registre suas primeiras contas e tenha tudo sob controle."**, com ícone de adicionar na cor de ação e texto na cor principal, **sem aparência de confirmação de sucesso** e **sem ação de clique**. A lista do mês não mostra "Nenhuma conta neste mês.". O total (R$ 0,00) e o restante da tela não mudam; o cadastro continua pelo botão "+".
* **Usuário com contas e mês vazio:** "Nenhuma conta neste mês." e os avisos gerais atuais, sem a orientação acima.

## 5.44 Seletor de mês e ano [v7 novo, M3; completa 5.15 e 5.20]

* O mês e o ano de Início ganham um ícone de seta para baixo, na mesma cor do texto, e a dica **"Escolher mês e ano"**; texto e ícone formam uma única área clicável, separada das setas, acessível pelo teclado (Tab; Enter ou Espaço) e com nome acessível (por exemplo, "Escolher mês e ano, Outubro de 2026").
* O controle abre um **diálogo** em português com o **ano** (setas para trocar) e a **grade dos 12 meses**.
* **Faixa de anos:** do menor entre o ano atual e o primeiro ano com contas do usuário até o maior entre o ano atual + 5 e o último ano com contas; sem contas, do ano atual até + 5. *Atualização (16/10/2026, E11, decisão da autora):* a faixa inclui também o **ano exibido** em Início, mesmo quando ele está fora desses limites. As setas de ano param nos limites; as setas de mês de Início continuam livres.
* **Destaques:** período exibido com fundo preenchido; mês de hoje com contorno; os dois juntos quando coincidem, sem prejudicar a legibilidade; identificação acessível de cada estado.
* **Ações:** escolher um mês fecha e navega; **"Mês atual"** (ao lado de "Cancelar") navega para o mês de hoje e fecha, desativado quando ele já está exibido; **"Cancelar"** fecha sem mudar nada.
* **Geração sob demanda (5.20):** a regra não muda e só acontece **depois de selecionar um mês** (por clique ou "Mês atual"), nunca ao abrir o diálogo, trocar o ano ou cancelar.
* *Atualização (23/10/2026, correção da E11, Sino 6.9 em preparação):* a regra não muda. A estrutura anterior expunha elementos acessíveis separados (um elemento externo com o nome em volta do botão); na correção, o nome acessível fica no **próprio botão** que recebe o foco. O botão de abertura tem nome acessível ("Escolher mês e ano, <período>") atualizado a cada navegação; o estado "selecionado" pertence só aos **meses** do diálogo, e cada mês reúne nome, papel de botão e estado num único elemento focável. Ressalva: a inspeção pelo AT-SPI (Linux) confirmou o nome do botão de abertura, mas **não** verificou diretamente os nomes nem o estado "selecionado" dos 12 meses do diálogo; a acessibilidade integral do diálogo **não** está declarada aprovada (15.3, E11).

## 5.45 Descrição de até 1.000 caracteres [v7 altera 5.22 e 5.23, M4]

* Limite da descrição: **1.000 caracteres percebidos** (T5), em Nova conta, Editar conta (todos os escopos) e no modelo da série. Mantidos: remoção de espaços e quebras de linha nas pontas ao salvar, recusa sem corte automático e exibição completa em Detalhes.
* Campo do formulário: 2 a 8 linhas, com rolagem interna depois; contador "x/1000".
* Nenhum dado existente muda; sem migração. **Compatibilidade:** uma descrição com mais de 500 caracteres, aberta numa versão anterior do Sino, aparece inteira, mas só pode ser salva depois de reduzida a 500 (CT109 da v6.0).
* *Atualização (07/11/2026, Sino 6.12, em preparação e não publicada; decisão da autora):* o limite passa de 1.000 para **250 caracteres percebidos**. Vale na criação e na edição, em todos os escopos, no modelo da série e nas contas parceladas. O contador passa a "x/250" e a dica a "Até 250 caracteres". A descrição continua opcional. Contagem, normalização, recusa sem corte, "Limite atingido", som e exibição completa em Detalhes continuam como acima. **Dados existentes:** sem migração e sem corte. Uma descrição já gravada com mais de 250 caracteres aparece inteira e só pode ser salva depois de reduzida (P4/CT109). Valor, pagamentos e demais dados não mudam por causa dela. No banco fictício da validação da 6.12 não havia nenhuma acima de 250 (a maior tinha 34), e nada foi excluído. As Supercontas e as contas descendentes (Sino 6.14/F1) devem usar o mesmo limite, a confirmar na implementação dessa etapa. O texto acima, com 1.000, fica como registro da Sino 6.5.

## 5.46 Contador do nome do usuário [v7 altera 5.23, M5]

* O contador "x/70" do nome do usuário fica **sempre oculto** nos formulários de **Cadastro** e **Editar nome** (Ajustes).
* Continuam: o limite de 70 caracteres percebidos, a recusa da edição que o ultrapassaria, o aviso "Limite atingido", o som curto, a mensagem para nome antigo acima do limite e a validação ao salvar. Os demais contadores não mudam.

## 5.47 Calendário de datas [v7 novo, M6; completa 5.36 e RNF09]

* O calendário (Nova conta e Editar conta) aparece em **português do Brasil**, com textos "Selecione a data", "Cancelar", "OK" e mensagens de data inválida em português; a data continua **digitável** no formato **dd/mm/aaaa**; a semana começa no **domingo**.
* *Registro (16/10/2026, E8):* máscara automática de barras na digitação (por exemplo, `25122026` → `25/12/2026`) analisada a pedido da autora e **não adotada** nesta versão: o campo aberto pelo lápis é interno ao calendário nativo (DatePicker) do Flet 0.86.5, que não oferece filtro, máscara nem evento de digitação; a digitação continua em **dd/mm/aaaa**, com barras.
* O número do **dia de hoje** é legível em todos os estados, inclusive quando também é o dia selecionado (contraste mínimo de 4,5:1 nos dois temas).

## 5.48 Comparativo por categoria [v7 novo, M7; completa 5.28 e RF22]

* Novo cartão **"Comparativo por categoria"**, logo depois de "Gastos por categoria" (a rosca não muda): **colunas verticais**, uma por categoria do período exibido (mensal ou anual), com os **mesmos dados, ordem e cores** da rosca ("Sem categoria" por último, no cinza reservado).
* Valor em R$ acima de cada coluna; nome da categoria abaixo, completo, quebrando em até duas linhas; **todas** as categorias, com rolagem horizontal quando não couberem. Some quando o período não tem contas. Não gera ocorrências (P7).
* **Acessibilidade:** cada coluna tem **contorno** na cor do texto principal do tema (3:1 ou mais sobre o fundo do cartão nos dois temas), mantendo o preenchimento na cor da categoria; nome e valor em texto com 4,5:1; rótulos focáveis pelo teclado, e **clique, toque ou Enter** num rótulo mostram o nome completo e o valor, além da dica do mouse; nome acessível em cada rótulo.
* *Atualização (23/10/2026, E12, Sino 6.9 em preparação):* implementação. Subtítulo "Total de cada categoria no mês/ano" (D3). **Um gráfico de colunas por categoria** (alternativa A2), lado a lado numa área com rolagem horizontal, cada um com a **largura da sua categoria** — pela medição real do nome e do valor (W = (T + L) / 2 + margem, F6; heurística, não garantia universal) —, todos com a **mesma escala vertical**; valor em R$ fixo acima de cada coluna (balão G4, com espaço reservado acima da coluna mais alta). As larguras são ajustadas **sem recriar** os rótulos (o foco é preservado). Rótulo: botão com o nome inteiro (até duas linhas, sem reticências) e nome acessível "Casa, R$ 1.450,00"; Enter, clique ou toque mostram o aviso "Casa: R$ 1.450,00" (D2), **sem rolar** a área. **Rolagem híbrida:** com Tab e Shift+Tab o próprio sistema traz o rótulo focado à vista; para outros focos (por exemplo, pela tecnologia assistiva) o Sino rola o mínimo necessário depois de ~250 ms. Espaço de 5 px entre a base das colunas e o rótulo (o contorno de foco não toca a coluna) e de 10 px abaixo dos gráficos para a barra de rolagem. Ordem, cores, valores, rosca e "Sem categoria" por último inalterados. Sem migração. Resultados e limitações: 15.3 (E12).
* *Atualização (28/11/2026, Sino 6.14, versão candidata; GR01 aprovado pela autora):* o cartão "Comparativo por categoria" é **substituído** pela lista do painel único "Gastos por categoria" (5.57). Cada categoria do período aparece numa linha, com ícone, nome inteiro, valor, percentual sobre o total do período e barra horizontal na escala comum, nos mesmos dados, ordem e cores da rosca ("Sem categoria" por último). Saem as colunas, os rótulos-botão, a rolagem horizontal híbrida e a faixa de medição invisível. Nome, valor e percentual passam a ser texto da lista. O texto acima fica como registro da Sino 6.9 ([sino-6.14.md](sino-6.14.md), seção 2.7).

## 5.49 Envio real de códigos em uso restrito [v7 novo, M8; completa 5.31 e 5.32]

* O serviço de códigos é publicado primeiro em **uso restrito aos endereços da autora**, com **restrição técnica de destinatários** no próprio serviço: fora da lista, nenhum código é enviado.
  * **Cadastro e alteração de e-mail:** recusa com a mensagem **"O envio de códigos está restrito nesta fase do Sino."**, no pedido, no reenvio e na validação do código (P39).
  * **Recuperação de senha:** mantém a resposta neutra e não envia; a resposta não revela se o endereço está na lista.
* Lista ausente **não** significa "aberto a todos"; a abertura exige uma mudança explícita de configuração, feita só depois das condições da seção 11.3.
* **Regras técnicas (E3, contrato v1.1; P39):**
  * a lista é um segredo de cada ambiente (`DESTINATARIOS_PERMITIDOS`), só com resumos HMAC dos endereços, até **50**; lista ausente, vazia ou inválida deixa o serviço **indisponível** (503); não existe modo sem restrição, nem no desenvolvimento;
  * a lista é conferida no pedido, imediatamente antes do envio (inclusive o envio em segundo plano da recuperação) e em **toda validação**: um destinatário removido não obtém nova autorização com um código antigo;
  * a comparação usa a regra de e-mail do contrato (espaços comuns nas bordas e minúsculas ASCII), sem a limpeza da M1;
  * o desenvolvimento e o modo de demonstração aceitam só três endereços fictícios (`pessoa1@demonstracao.invalid` a `pessoa3@…`), com envio apenas simulado na caixa local.
* **Limites aceitos e documentados (P39):**
  * a revogação **não é instantânea**: uma autorização já emitida continua válida até o `exp` original (no máximo o fim da validade do código); execuções já em andamento usam a configuração com que começaram;
  * a recusa pela lista vale para a lista **atual**; o desafio só fica invalidado de forma permanente quando uma validação acontece com o endereço fora da lista. Remover e incluir de novo, sem validação no meio, não invalida o desafio;
  * um pedido de cadastro ou alteração recusado não grava nada: a mesma `Idempotency-Key` pode ser aceita depois da inclusão do destinatário;
  * um desafio de recuperação sem envio nunca é reativado por repetição.
* Limites contra abuso do contrato v1 mantidos no uso restrito; reavaliados antes de abrir a terceiros.
* **Antes de habilitar o envio real**, os Termos e a Política são atualizados e o novo aceite é exigido (5.53).

## 5.50 Comprovantes em imagem [v7 novo, M10]

* **Onde:** em **qualquer** conta (paga, pendente ou atrasada). Anexar, trocar e remover em **Editar conta**; **"Ver comprovante"** em Detalhes abre a imagem num **diálogo**, ajustada à janela, com "Fechar"; sem miniatura permanente; sem abrir no visualizador do computador.
* **Tipos e limites:** só **JPEG e PNG**, identificados pelo conteúdo; até **5 MB** no arquivo original e na cópia guardada; até **10.000 px** no maior lado e **40 megapixels**; imagens animadas ou com vários quadros são recusadas; até **3 comprovantes por conta**. Arquivo inválido: "Não foi possível usar esta imagem. Use um arquivo JPEG ou PNG de até 5 MB."; nada é gravado.
* **Privacidade:** o Sino guarda uma **cópia** com a orientação correta, em sRGB e **sem metadados** (como localização GPS); o arquivo original do usuário nunca é alterado nem apagado.
* **Vínculo:** cada comprovante pertence a **uma ocorrência**; operações em séries nunca o copiam para outras ocorrências; ele acompanha a ocorrência ao mudar a data de vencimento e em "Transformar em recorrente".
* **Séries [altera 5.5 e 5.8]:** ao encerrar a recorrência ou alterar a frequência, ocorrências **com comprovante** são preservadas, como as pagas, com data de pagamento ou editadas individualmente; deixam de gerar novas repetições quando aplicável, mas mantêm dados e anexos.
* **Exclusões [completa 5.7 e 5.39]:** excluir a ocorrência, a série (no escopo escolhido) ou a conta de usuário apaga também os comprovantes ligados; os avisos de exclusão informam quantos comprovantes serão apagados; o resumo de "Excluir conta" inclui a quantidade. "Excluir este mês em diante" continua sem exceção para ocorrências pagas ou com comprovante. Apagar um arquivo do disco não garante que ele seja irrecuperável.
* **Consistência:** o banco nunca aponta para um arquivo incompleto; um arquivo só é apagado quando nenhum registro aponta para ele; remoções que falharem são refeitas na abertura do app; arquivos gerenciados pelo app sem referência vão para uma **quarentena de 30 dias**; se um arquivo sumir, a tela mostra "Comprovante indisponível" e permite remover o registro. Não há atomicidade entre o banco e os arquivos; a regra é a ordem das operações e a recuperação.
* **Habilitação:** a funcionalidade só fica disponível depois que os Termos e a Política forem atualizados e o novo aceite for exigido (5.53).

## 5.51 Backup e restauração da instalação [v7 novo, M10; completa RNF07]

* **Pacote completo** (banco, imagens referenciadas e manifesto com resumos SHA-256) criado e restaurado **somente por uma ferramenta externa de manutenção** (comando no terminal), **nunca** pelas telas dos usuários: o pacote contém os dados de **todos** os usuários da instalação.
* A ferramenta exige o **Sino fechado** e usa um **bloqueio compartilhado** com o app para impedir uso simultâneo; o controle de acesso também depende das permissões do sistema operacional sobre a pasta da instalação.
* O pacote é **criptografado com senha** definida na criação, pedida de forma interativa com confirmação, nunca guardada nem passada por comando, variável de ambiente ou log; perder a senha impede a restauração.
* **Restauração:** confere senha e integridade antes de extrair; recusa caminhos que saiam da pasta de destino, links simbólicos, nomes duplicados e conteúdos acima dos limites; extrai numa pasta temporária; guarda o estado atual num pacote antes de substituir; qualquer falha deixa o estado atual intacto.
* **Backups antes de migrações:** continuam **só do banco**, como na v6.0; isso **substitui** a ideia de um pacote completo antes de migrações. Esses backups **não garantem** a restauração das imagens. A documentação de atualização recomenda criar um pacote completo pela ferramenta antes de instalar uma versão nova.
* Os backups `sino_pre_migracao_*.db` existentes não são alterados.

## 5.52 Linhas de conta em janelas estreitas [v7 novo, M11; completa 5.15]

* Em Início, Ver status e Contas em atraso, abaixo de uma largura definida na implementação, a linha de conta se **empilha**: nome e subtítulo em cima, com toda a largura; valor, status e botões embaixo. Sem largura mínima de janela.
* Nomes **completos**, sem reticências, quebrando **entre palavras**; uma palavra que não caiba pode quebrar entre caracteres percebidos, sem separar emojis compostos.
* *Registro (16/10/2026, E10, decisão técnica da implementação):* a linha se empilha quando sobrariam menos de **100 px** para o nome lado a lado: abaixo de 370 px de página em Início e de 270 px em Ver status e Contas em atraso; o tamanho padrão do app (380 px) continua lado a lado. *Atualização (16/10/2026):* comportamento aprovado na validação manual da E10 (15.3).
* *Registro (24/10/2026, candidata Sino 6.9.1, RNF14 grupo A, não publicada; publicada depois, em 24/10/2026, 15.2):* regra e limites **inalterados** (370 px em Início; 270 px em Ver status e Contas em atraso). Os 40 px de cada botão de ação da linha de Início passam a vir do **próprio botão** (`IconButton` com ícone 22, que mede 40 × 40 na janela real), sem a caixa de 40 px que o envolvia; medido antes e depois na janela real, lado a lado e empilhada, com o mesmo resultado.

## 5.53 Versões e aceite dos Termos e da Política [v7 altera 5.37 e P9, M12]

* Cada documento tem uma **versão** identificada pela data e exibida no texto ("Versão de dd/mm/aaaa"). As versões anteriores ficam preservadas no repositório; no app, só a vigente.
  * **Decisão P37 (06/10/2026):**
    * os textos aprovados em 04/10/2026 são a **primeira versão registrada** (classificação "inicial"), com a mesma data e o mesmo conteúdo;
    * a indicação "Versão de dd/mm/aaaa" aparece na tela do documento, fora do texto aprovado;
    * os textos históricos ficam em `docs/legal/`, um arquivo por documento e data (`termos-de-uso_AAAA-MM-DD.md`, `politica-de-privacidade_AAAA-MM-DD.md`).
* O Sino registra, por usuário, **qual versão** de cada documento foi aceita e quando. Usuários com aceite anterior ao versionamento ficam como "versão anterior ao versionamento".
  * **P37:** esses usuários **não recebem nenhuma versão atribuída** (a migração não cria registros; o aceite deles continua registrado só pela data em `termos_aceitos_em`) e **não precisam aceitar de novo** por causa da versão inicial.
  * **P38 (06/10/2026, substitui a parte da P37 sobre o momento do novo aceite):** os textos ganham a **versão de 06/10/2026**, classificada como **relevante**, porque introduz registros de dados antes não descritos. Ela corrige as afirmações de que não havia versionamento (Termos item 8; Política item 11) e descreve na Política os registros de aceite e de ciência, a finalidade, a exclusão e a permanência em backups (itens 2, 3, 8 e 10). **Todos os usuários existentes aceitam a versão de 06/10** no próximo login. O aceite original continua sem versão atribuída. Os textos de 04/10 ficam preservados em `docs/legal/`. O novo aceite das mudanças do envio real continua previsto na E4.
  * **P41 (13/10/2026, preparação do T2 da E4):** os textos ganham a **versão de 13/10/2026**, classificada como **relevante** nos dois documentos, porque muda o compartilhamento com provedores, a retenção, a localização e a transferência internacional dos dados e identifica quem opera o serviço. Termos itens 1, 2, 4 e 9; Política itens 1, 2, 7, 8, 10 e 12 (quem opera o serviço, fase restrita, Cloudflare, Resend, IP e localização, transferência internacional, contato). Os textos descrevem o funcionamento planejado do serviço real e **não afirmam que o envio real está ativo**. **Todos os usuários existentes aceitam a versão de 13/10** no próximo login. Os textos de 04/10 e 06/10 ficam preservados em `docs/legal/`. Revisão jurídica continua pendente (11.3, 13.4).
  * Além do aceite, o Sino registra a **ciência** de um ajuste menor ("Entendi" no aviso), para não repetir o aviso.
* **Mudança relevante** (dados tratados, finalidades, compartilhamento com terceiros ou provedores, retenção, direitos do titular, responsabilidades ou garantias, ou funcionalidade que trate dados pessoais de forma nova): **novo aceite** no próximo login, numa tela com o resumo das mudanças, "Aceitar" e "Sair"; sem aceite, o usuário não entra.
* **Ajuste menor** (redação, clareza, correções, links ou formatação, sem mudar o conteúdo): **aviso** com o resumo, sem bloquear.
* A classificação é feita pela **autora**, com apoio da revisão jurídica quando houver, e registrada nas notas da versão com o motivo; **na dúvida, a mudança é relevante**.
* Comprovantes (5.50) e envio real de e-mails (5.49) são mudanças relevantes: exigem textos atualizados e novo aceite **antes** de serem habilitados.
* O aceite continua obrigatório no cadastro (RF15).

## 5.54 Pagamentos parciais [v7 novo, Sino 6.10; completa 5.6, 5.8, 5.9, 5.10, 5.16 e 5.24; exceção H2 à 5.1]

Fora das melhorias M1–M14 e das entregas E1–E18: decisão da autora de 28/10/2026 de tornar oficial o que foi validado num protótipo isolado (26 a 28/10/2026) e integrado na **Sino 6.10** (P44; histórico em [ERS_v7.0_propostas.md](ERS_v7.0_propostas.md#pagamentos-parciais--protótipo-e-integração-sino-610)). Contas comuns (avulsas e ocorrências de séries); supercontas e Faturas (M13) ficam fora.

**Registro e situação**

* Cada pagamento é um **registro próprio** de uma única ocorrência, em centavos inteiros, com data, tipo e data de registro (migração v10, 9.2). Nunca se propaga para outras ocorrências (5.9).
* **Total pago** = soma dos pagamentos **ativos**; **saldo devedor** = valor da conta − total pago.
* Enquanto houver saldo, a conta continua **pendente** (Pendente ou Atrasada pelo vencimento, como antes); "pago parcialmente" é informação calculada, não um status novo.
* Quando os pagamentos ativos somam exatamente o valor, a conta passa a **paga**, com a data do pagamento que a quitou (o **último lançado**, pela ordem de registro, nunca a maior data informada).
* Recusado sem gravar nada: valor zero, negativo, com mais de duas casas decimais ou acima do saldo; data futura; conta já paga; saldo diferente do que a tela mostrava (evita registrar duas vezes).
* Tipos: **parcial**, **saldo** (completa uma conta que já tinha pagamentos) e **integral** (quita de uma vez). Nos Detalhes, o rótulo exibido é calculado pelos registros ("Pagamento parcial", "Pagamento do saldo", "Pagamento integral") e o pagamento que quitou a conta é marcado com "Conta quitada"; o tipo gravado não muda.

**Quitar e desfazer**

* **Marcar como paga** (Detalhes ou ação rápida de Início) registra o saldo restante com a **data de hoje** (5.10): tipo integral se nada foi pago, tipo saldo se já havia parciais (nesse caso, com confirmação que informa o saldo, nos Detalhes e em Início). **Toda quitação feita na 6.10 gera um registro.**
* **Registrar pagamento parcial** (Detalhes): valor e data (hoje por padrão; nunca futura), até o saldo.
* **Desmarcar como paga** de uma conta quitada com pagamentos: diálogo para desfazer **o último pagamento lançado** ou **todos**. Desfazer é **estorno**: o registro fica no histórico com a data do estorno e deixa de contar; nada é apagado. A conta volta a pendente.
* Nos Detalhes, cada pagamento ativo tem **lápis** (corrigir valor e data; a soma dos ativos não passa do valor; data não futura; status e data de quitação recalculados) e **lixeira** ("Desfazer pagamento", estorno de um só). Um registro estornado tem só a lixeira, que o **exclui definitivamente** do histórico, com confirmação.
* **Conta legada** (paga antes da v10, sem registros): continua paga, com total pago = valor e a mensagem "Conta paga sem pagamentos individuais registrados."; nenhum registro é inventado. "Desmarcar como paga" volta a deixá-la pendente, como antes.

**Editar conta**

* Editar cuida só dos **dados gerais** (nome, valor, vencimento, categoria, recorrência, descrição); pagamentos são geridos nos Detalhes. O bloco Status e a ação "Alterar data de pagamento" **saíram** de Editar (D4).
* **Resumo dos pagamentos** só de leitura, com a competência pelo **vencimento gravado** ("Resumo dos pagamentos — Outubro de 2026"): total pago e saldo devedor gravados. Ao mudar o Valor, **prévia** do "Saldo devedor previsto" (nada gravado); com valor menor que o total pago, a prévia avisa que não poderá ser salvo.
* O **valor** continua editável, mas nunca abaixo do total pago (recusa "O valor informado é menor que o total já pago.", sem gravar nada; vale também para as ocorrências atingidas por "Este mês em diante").
* Aumentar o valor de uma conta **quitada** com pagamentos abre "Como deseja registrar a diferença?": registrar a diferença como paga ou mantê-la em aberto; nada é gravado antes de confirmar. Numa conta parcial, o valor maior é salvo direto (o saldo aumenta).
* Visual: campos em duas colunas a partir de janelas médias; lápis em cada campo como atalho da mesma ação (foco, calendário, lista); Recorrência como campo só de leitura com menu das ações de sempre; Cancelar e Salvar numa barra fixa, com as mensagens de erro e as recusas junto dos botões.

**Recorrências** (proteção = registros de pagamento existentes, **ativos ou estornados**; um estornado excluído definitivamente deixa de proteger)

* **"Este mês em diante" com novo valor (opção D):** ocorrências seguintes com pagamentos **mantêm o valor**; aviso no diálogo de escopo com a quantidade. Para mudar o valor delas, usa-se "Somente este mês".
* **Alterar frequência** e **encerrar recorrência** preservam as ocorrências com pagamentos (completa 5.5 e 5.8); a nova frequência não cria outra cobrança nesses meses, com aviso no diálogo.
* **"Este mês em diante" com novo vencimento — exceção H2 à 5.1** (aprovada em 28/10/2026): as ocorrências **seguintes** com pagamentos ficam no **mesmo mês e ano**, só com o novo dia (ajustado ao mês: 31 → 28/29/30); as demais seguem a nova sequência, pulando os meses ocupados. Pela 5.6, "Este mês em diante" alteraria todas as futuras; a H2 limita isso ao mês e ano delas.
  * **I1:** a ocorrência **selecionada** pode mudar de mês mesmo com pagamentos (escolha expressa); os pagamentos continuam nela.
  * **I2:** numa série anual, o ano de uma ocorrência paga **na grade anual vigente** não ganha outra cobrança; uma paga fora da grade (mês herdado de antes de mensal → anual) ocupa só o próprio mês.
  * **I3:** aviso no diálogo de escopo — "Ocorrências com pagamentos registrados manterão seus meses originais (N ocorrências)." — só quando a proteção de fato mantém um mês; não aparece se só o dia muda nem quando a alteração seria recusada (D5, I4 ou término).
  * **I4:** recusa **integral, antes de gravar**, quando a selecionada iria para o mês de uma seguinte com pagamentos ("mesmo mês"), para **depois** dele ("depois") ou, na anual, para um ano ocupado pela I2 ("ano"), com mensagem própria na barra de Editar. "Depois" e "ano" foram aprovados pela autora em 30/10/2026.
* **D2 (inalterada, Etapa 2b da v6.0):** uma ocorrência **editada** e preservada **fora da grade** atual (outro mês numa série anual, ou além do término) mantém data e vaga; a sequência pula a competência dela. Numa série mensal, uma editada não paga está sempre na grade pela vaga e é reposicionada em "Este mês em diante" com novo vencimento.
* **Limitação de ordenação (anterior à 6.10, mantida):** "Somente este mês" muda só o vencimento; posição e "Parcela X de Y" seguem a vaga. Uma ocorrência movida para depois da seguinte (ex.: janeiro movida para 20/02, depois de fevereiro em 10/02) continua "Parcela 1" e aparece depois da parcela 2 na lista do mês, que segue a data. Ocorrências com pagamentos não podem provocar essa inversão por "Este mês em diante" (I4 "depois").

**Exclusões e totais**

* Excluir uma conta, uma ocorrência, "Este mês em diante" ou a conta de usuário **apaga os pagamentos** dessas contas (ativos e estornados) na **mesma transação**: nada fica órfão; uma falha não apaga nada. O diálogo de exclusão continua o de sempre (não informa a quantidade de pagamentos).
* **Início e Gráfico:** o **total pago** inclui os pagamentos parciais ativos e o pendente considera o saldo; o total do mês não muda (5.16, 5.24). O resumo dos próximos 7 dias soma o saldo devedor das contas.

**Limitações conhecidas**

* **Data de pagamento de conta legada (5.10):** a função `editar_data_pagamento` foi **preservada** (testes oficiais), mas não tem mais acesso pela interface desde a D4. Caminho indireto existente, que **não** é uma solução escolhida: Detalhes → "Desmarcar como paga" → "Registrar pagamento parcial" com o valor total e a data desejada (a conta deixa de ser legada, fica pendente entre os dois passos e ganha um registro "integral"). Alternativas mantidas **adiadas** pela autora em 30/10/2026 (D8-C), nenhuma aprovada para implementação; o comportamento das contas legadas não muda: **A1** documentar só o caminho indireto; **A2** lápis na data de pagamento dos Detalhes só para conta legada, usando a função existente; **A3** converter a conta legada num registro "integral" ao corrigir a data (altera dados legados, contra "nenhuma conta é convertida" da v10).
* Leitor de tela real (Orca) **não testado** na 6.10 (RNF14).

## 5.55 Tipos de conta, parcelamentos e valores variáveis [v7 novo, Sino 6.12; completa 5.1, 5.5, 5.8, 5.54; exceções C4/P1 à 5.54 e R5 à 5.1]

Também fora das melhorias M1–M14 e das entregas E1–E18, por decisão da autora (06 a 08/11/2026). Desenvolvida num ambiente experimental isolado e integrada na branch `integracao/sino-6.12`. As regras completas estão no anexo versionado [sino-6.12-regras.md](sino-6.12-regras.md), referência desta seção, que não as repete. O anexo traz:
* tipos de conta e regra estrutural;
* parcelamentos;
* recorrências fixas e variáveis;
* valor pendente;
* pagamentos e estornos;
* edição individual e coletiva;
* transformações e a matriz de conversões;
* as regras R1–R12 (com R4-A) e X1–X3;
* encerramento;
* as decisões aplicáveis e as pendências.

Em resumo:

* **Quatro tipos de conta:** Única, Parcelada (2 a 36 parcelas mensais), Recorrente mensal e Recorrente anual. Mensal e anual podem ter **Valor fixo** (padrão, como antes) ou **Valor variável**, em que as ocorrências seguintes nascem com **"Valor pendente"**.
* **Mudança de tipo:** só a conta **Única** muda de tipo. Parceladas, mensais e anuais não mudam; Mensal ↔ Anual é bloqueado (R6), e "Alterar frequência" sai da tela. Fixo ↔ Variável não é uma mudança estrutural (R3, R4, R4-A, X3).
* **Valor pendente não é R$ 0,00** (R8): não entra nos totais e bloqueia pagamentos até o valor ser informado.
* **Proteção financeira:** parcelas e ocorrências com registros de pagamento, ativos ou estornados, e as editadas individualmente são preservadas nos recálculos e nas conversões (R12, R3, R4). As recusas acontecem antes de gravar, e as operações compostas são atômicas.
* **Descrição:** o limite passa a 250 caracteres (5.45, atualização de 07/11/2026).
* **Estrutura de dados:** migração v11 (9.3).
* **Requisitos anteriores afetados:**
  * RF10 (criação): passa a oferecer Parcelada e o valor variável;
  * RF27 (alterar a frequência, 5.5): **retirado** da interface e recusado na camada de dados (R6). Para outra frequência, encerra-se a série e transforma-se uma ocorrência que ficou avulsa (X2);
  * RF29 (encerrar recorrência): sem mudança (R7);
  * RF32 e RF33 (descrição): limite de 250 (5.45).

## 5.56 Modernização visual, Nova conta e logotipo [v7 novo, Sino 6.13; completa 5.15, 5.18, 5.55 e RF14]

Também fora das melhorias M1–M14 e das entregas E1–E18, por decisão da autora (10 a 12/11/2026). Desenvolvida num protótipo isolado e integrada na branch `integracao/sino-6.13`. O detalhamento está no anexo versionado [sino-6.13.md](sino-6.13.md), referência desta seção, que não o repete.

Em resumo:

* **Nova conta:** os quatro tipos da 6.12 no próprio formulário, em cartões compactos, ao lado do cartão "Superconta", que é **só visual** (não grava nada e não implementa a F1). Uma recorrência nova começa "Sem data de término"; a quantidade de parcelas (2 a 36) é digitável ou ajustada pelas setas.
* **Editar conta e Detalhes:** resumo curto da Recorrência; "Parcelar esta conta" passou dos Detalhes para o menu da Recorrência em Editar; novo **"Alterar término da recorrência"** (decisões B1–B7 da autora, 11/11/2026, no anexo), gravado no Salvar numa única transação com os demais campos.
* **Categorias predefinidas (RF14):** o catálogo passa de 11 para **16** categorias, só para usuários novos. Os usuários já cadastrados mantêm as suas, sem migração. O limite de 30 e o cinza reservado não mudam.
* **Início, Ver status, Contas em atraso, Categorias e Gráfico:** visual modernizado, com cartões de resumo em degradê, foco visível pelo teclado nos principais botões e nas abas, linhas e botões que cabem em 320 e 380 px e legenda compacta no Gráfico ("Outras" é só apresentação). Os cálculos não mudam.
* **Logotipo:** a imagem aprovada pela autora no login, na recuperação de senha, na confirmação do código e ao lado da saudação em Início. Ícone da janela e lançador sem mudança.
* **Dados:** sem migração (o banco continua na v11). Regras da 6.12 (5.55) preservadas.
* **Pendências:** em 13.4 e no anexo, seção 7.
* *Atualização (12/11/2026, Sino 6.13.1, versão de correção):* testes das 52 ocorrências da suíte atualizados para a estrutura da 6.13, percurso automatizado de legibilidade restaurado e cor explícita (RNF09) nos quatro cartões de tipo da Nova conta (A) e no campo "Valor por parcela (estimado)" (B1), sem mudança visual, de regras ou de banco (v11). Detalhes no anexo [sino-6.13.1.md](sino-6.13.1.md).
* *Atualização (28/11/2026, Sino 6.14, versão candidata):* a Superconta deixa de ser só visual na Nova conta. Os cartões Conta comum | Superconta continuam, e "Superconta" abre a Nova superconta (5.57).

## 5.57 Supercontas, categorias padrão e Gráfico [v7 novo, Sino 6.14; F1; completa 5.11, 5.28, 5.48, 5.54, 5.55, 5.56 e RF22]

Fora das melhorias M1–M14 e das entregas E1–E18, como as 6.10 a 6.13. Corresponde à entrega **F1** (15.1). Foi desenvolvida em protótipos isolados, sem remoto e só com dados fictícios, entre 26/10 e 28/11/2026. A aprovação definitiva da autora veio em 28/11/2026, e a integração está na branch `integracao/sino-6.14`. O detalhamento está no anexo versionado [sino-6.14.md](sino-6.14.md), referência desta seção, que não o repete. O histórico do desenvolvimento está em [f1-supercontas-etapa-isolada.md](f1-supercontas-etapa-isolada.md) e [f1-avista.md](f1-avista.md).

**Situação:** ~~versão candidata. Ensaios de migração e conferência visual com uma cópia migrada do banco pessoal aprovados em 28/11/2026. **Não implantada nem publicada**, e o banco pessoal continua na v11 (15.2).~~ *Atualização (28/11/2026):* **implantada localmente e publicada no GitHub em 28/11/2026** (etiqueta `sino-6.14`). Validação final com 2.825 testes aprovados no commit `043415d`; banco pessoal migrado para a v13 (9.4); conferência final da autora aprovada. O encerramento formal (I7) depende de autorização (15.2).

Em resumo:

* **Superconta Em crédito:**
  * uma fatura por competência, com o total estimado (soma das compras) ou informado ("Compras não detalhadas");
  * compras únicas, recorrentes mensais e anuais (com "Valor pendente" nas variáveis) e parceladas, pelo parcelamento oficial;
  * categoria própria ou herdada da superconta;
  * pagamentos pelas regras de 5.54;
  * exclusões por competência, sempre definitivas;
  * decisões F1-01 a F1-16, D1–D7 e C1–C3 e melhorias M01–M03.
* **Superconta À vista:** despesas já pagas (Débito, Pix ou Dinheiro) agrupadas por competência.
  * O total é a soma das compras, sempre "Pago" e sem registros de pagamento.
  * A data da compra fica dentro da competência e nunca no futuro.
  * Excluir uma compra é definitivo e não tem estorno.
  * Decisões D01–D10 da etapa À Vista.
* **Permanência (as duas modalidades):**
  * uma competência vazia mostra R$ 0,00 e "Sem compras", fora dos totais e dos alertas;
  * "Somente este mês" tira a superconta de Início naquele mês, até um novo registro;
  * "Este mês em diante" encerra a superconta.
* **Categorias padrão [completa 5.11]:** "Cartão de crédito" (a existente, reaproveitada) e "Compras à vista", sempre presentes e atribuídas automaticamente às supercontas.
  * Protegidas: sem edição de nome, ícone ou cor e sem exclusão; os nomes ficam reservados.
  * Ficam fora do limite de 30.
  * **Regra D03:** não aparecem nos seletores das contas e compras; a categoria que já está numa conta é preservada ao editá-la.
  * Paleta de **32** cores.
* **Gráfico [altera 5.48]:** painel único "Gastos por categoria", com a rosca e a lista de todas as categorias (valor, percentual sobre o total e barra na escala comum).
  * A "Evolução" fica em largura total, as fatias ganham uma dica e a lista tem rolagem própria (GR01–GR04).
  * O "Comparativo por categoria" sai. Consultas e cálculos sem mudança.
* **Dados:** migrações aditivas **v12** e **v13** (9.4). Os Comprovantes passam à **v14** (9.1).
* **Decisões da integração (D1–D10, 28/11/2026):** no anexo, seção 1. A D4 (contas antigas em "Cartão de crédito") foi encerrada com a regra D03 mantida integralmente.
* **Pendências:** em 13.4 e no anexo, seção 10.

---

## 5.58 Compras parceladas da Superconta Em crédito: exclusão integral e primeira fatura [v7 novo, Sino 6.15; altera 5.57 e 5.54]

Fora das entregas E1–E18, como as 6.10 a 6.14. Nasceu de uma ocorrência no uso real (10/12/2026) e foi desenvolvida e
aprovada em ambiente isolado, só com dados fictícios. O detalhamento está no anexo versionado [sino-6.15.md](sino-6.15.md),
referência desta seção, que não o repete.

**Situação:** publicada no GitHub em 10/12/2026 (etiqueta `sino-6.15`). Banco sem mudança (v13).

* **P01 — Exclusão integral [altera 5.57, F1-14/D5]:** "Excluir compra parcelada?" exclui todas as parcelas, mesmo em
  faturas com pagamentos (exceção à D5 só nesta operação), com "Descontar do total" ou "Manter o total", sem opção
  pré-selecionada, e prévia por fatura. A parcela continua sem exclusão individual. Sem limite pelo valor pago.
* **P02 — Primeira fatura:** lápis em "Primeira fatura do parcelamento" (Editar compra) e "Alterar primeira fatura": todas
  as parcelas mudam juntas; os totais informados não mudam (origem → não detalhado; destino → consome o não detalhado ou
  recusa); estimadas recalculadas; competência inicial recua ou avança; encerramento respeitado. Revoga, para as
  parceladas, a regra "a fatura não muda depois de registrada".
* **Pagamentos [altera 5.54]:** Paga com o total pago **igual ou maior** que o valor; saldo nunca negativo; "valor pago
  excedente" só calculado, sem crédito nem estorno automático. Nas contas comuns o resultado é o mesmo de antes.
* **Interface:** uma só rolagem nos dois diálogos (AV01), botões no rodapé; identificação "N parcelas de R$ X" (P02-AV01);
  "Valor pago excedente" nos Detalhes da fatura.
* **Limitação:** em 320 px, o valor de "Primeira fatura do parcelamento" corta com o "i" e o lápis.
* **Fora do escopo:** edição do valor total e da quantidade de parcelas, cancelamento parcial pela tela, únicas e
  recorrentes, parcelamentos comuns, fechamento das faturas, reorganização dos tipos de contas, retirada do parcelamento
  das contas comuns e recorrência semanal (propostas futuras). *Atualização (29/12/2026):* o fechamento das faturas está
  na Sino 6.16, versão candidata (5.59).

## 5.59 Fechamento das faturas da Superconta Em crédito [v7 novo, Sino 6.16, versão candidata; completa 5.57 e 5.58]

Fora das entregas E1–E18, como as 6.10 a 6.15. O detalhamento está no anexo versionado [sino-6.16.md](sino-6.16.md),
referência desta seção, que não o repete.

**Situação:** validada, integrada na `main` local, com o banco pessoal migrado e aprovada pela autora com os seus dados em 29/12/2026. **Não publicada.** Migração **v14** (9.5).

* **Fechamento opcional**, por data completa, depois do vencimento anterior e antes do vencimento da fatura.
* **Padrão com histórico:** vale a partir de uma competência; as anteriores não mudam. Uma fatura pode ter ajuste
  individual ou ficar sem fechamento.
* **Alteração e remoção:** "Somente esta fatura" ou "Esta fatura e as seguintes". A remoção em diante desfaz os ajustes da
  própria competência e das seguintes, e o aviso, a gravação e a mensagem usam a mesma lista.
* **Sugestão da fatura pela data da compra:** compra no dia do fechamento vai para a seguinte. A escolha é da pessoa.
* **Situação:** futura, aberta ou fechada, pelo calendário, sem depender de pagamentos.
* **Sem efeito financeiro:** nenhuma compra, valor, total ou pagamento muda.
* **UX01 — contas comuns [completa 5.55 e RF07]:** "Informar valor", nos Detalhes de uma conta com valor pendente, abre
  Editar conta com o foco no campo Valor. Só nessa entrada; a edição convencional, as validações e as regras não mudam.
* **Limitações:** no anexo, seção 9.

---

# 6. Requisitos Funcionais [v7]

## 6.1 Requisitos alterados

| ID | Mudança na v7.0 | Regra |
|---|---|---|
| RF01 | Cadastro com limpeza das extremidades do e-mail, recusa de caracteres da lista no meio, recusa de senha nova com espaços ou invisíveis; contador do nome oculto | 5.41, 5.42, 5.46 |
| RF02 | Login com limpeza das extremidades do e-mail e orientações após recusa | 5.41, 5.42 |
| RF05 | Orientação para usuário sem contas; mês vazio diferenciado; linha empilhada em janela estreita | 5.43, 5.52 |
| RF08 | Exclusões também apagam comprovantes, com aviso da quantidade | 5.50 |
| RF15 | Aceite registra a versão de cada documento | 5.53 |
| RF22 | Complementado pelo comparativo em colunas | 5.48 |
| RF27, RF29 | Ocorrências com comprovante preservadas | 5.50 |
| RF31 | Detalhes ganha "Ver comprovante" quando houver | 5.50 |
| RF32, RF33 | Descrição de até 1.000 caracteres (250 a partir da Sino 6.12, em preparação: 5.45, atualização de 07/11/2026) | 5.45 |
| RF35 | Contador do nome oculto | 5.46 |
| RF36, RF39 | Limpeza do e-mail; envio real em uso restrito | 5.41, 5.49 |
| RF37, RF38 | Senha nova sem espaços nem invisíveis; orientação após recusa da senha atual | 5.42 |
| RF41 | Documentos com versão exibida | 5.53 |
| RF43 | Resumo e exclusão incluem comprovantes | 5.50 |
| RF06, RF24 | Marcar como paga registra o pagamento do saldo (data de hoje); desmarcar uma quitação com pagamentos é estorno (último lançado ou todos); a data de pagamento de uma conta legada não tem mais acesso direto pela interface (limitação, decisão A1/A2/A3 adiada) | 5.54 |
| RF07 | Editar sem o bloco Status; valor nunca abaixo do total pago; diálogo da diferença em conta quitada; resumo e prévia do saldo; duas colunas, lápis e barra fixa | 5.54 |
| RF08, RF29, RF27 | Exclusões apagam os pagamentos na mesma transação; encerrar e alterar frequência preservam ocorrências com pagamentos | 5.54 |
| RF12, RF17, RF21–RF23 | Total pago inclui parciais; próximos 7 dias pelo saldo; total do mês inalterado | 5.54 |
| RF20 | "Este mês em diante": opção D (valor) e H2/I1–I4 (vencimento), com avisos e recusas | 5.54 |
| RF31 | Detalhes com total pago, saldo devedor e histórico de pagamentos (lápis, desfazer, excluir estornado) | 5.54 |

## 6.2 Requisitos novos

| ID | Descrição | Regra |
|---|---|---|
| RF44 | Escolher mês e ano em Início por um diálogo, mantendo as setas | 5.44 |
| RF45 | Exibir o comparativo de gastos por categoria em colunas | 5.48 |
| RF46 | Anexar, trocar, remover e ver comprovantes em imagem | 5.50 |
| RF47 | Registrar a versão aceita dos Termos e da Política e exigir novo aceite em mudanças relevantes | 5.53 |
| RF48 | Criar e restaurar o pacote completo da instalação por ferramenta de manutenção | 5.51 |
| RF49 | Restringir tecnicamente os destinatários do serviço de códigos em uso restrito | 5.49 |
| RF50 | Registrar pagamentos parciais de uma conta, com valor e data, até quitar | 5.54 |
| RF51 | Corrigir ou desfazer (estornar) um pagamento registrado, e excluir definitivamente um registro estornado | 5.54 |
| RF52 | Ver o resumo dos pagamentos e a prévia do saldo devedor em Editar conta | 5.54 |

# 7. Requisitos Não Funcionais [v7]

| ID | Descrição | Situação |
|---|---|---|
| RNF09 | Legibilidade: novas telas e componentes (orientação de Início, seletor de mês, calendário, comparativo, comprovantes, tela de novo aceite) entram na verificação de contraste nos dois temas. *Atualização (23/10/2026, E12):* comparativo incluído na verificação; coluna com contorno visível exige 3:1 **do contorno** (preenchimento na cor da categoria é decorativo), sem contorno o preenchimento continua exigindo 3:1; contorno de foco dos botões (3:1) e aviso do comparativo (4,5:1) verificados; só a faixa técnica de medição invisível (opacity 0, fora da acessibilidade) fica fora da verificação (DF3). *Atualização (12/11/2026, Sino 6.13.1):* a verificação ficou interrompida durante a 6.13 (ver 15.2) e foi restaurada, agora com cada estado da Nova conta (tipos, diálogo do término, Parcelada e Superconta) verificado numa abertura própria; cor explícita nos cartões de tipo e no campo "Valor por parcela (estimado)" ([sino-6.13.1.md](sino-6.13.1.md)). *Atualização (28/11/2026, Sino 6.14, versão candidata):* com a saída do comparativo (GR01, 5.48), a faixa de medição invisível deixa de existir, e a **exceção DF3 é removida**: a varredura de contraste não ignora mais nenhuma subárvore. Entram na verificação, nos dois temas, a lista de "Gastos por categoria", a dica das fatias e as telas das Supercontas. As regras gerais criadas para o comparativo (contorno 3:1, valores 4,5:1, foco de botão 3:1, aviso) continuam valendo para a Evolução, os botões e os avisos ([sino-6.14.md](sino-6.14.md)) | v7 altera |
| RNF12 | Imagens de comprovantes processadas com limites de tamanho, dimensões e quadros, sem travar a interface, sem guardar metadados | v7 novo (5.50) |
| RNF13 | Pacote de backup com criptografia autenticada, senha nunca persistida, formato versionado e restauração que não grava fora da pasta de destino | v7 novo (5.51) |
| RNF14 | Acessibilidade pelo teclado e nomes acessíveis nos controles novos (seletor de mês, rótulos do comparativo, "Ver comprovante"). *Atualização (23/10/2026):* seletor de mês corrigido na Sino 6.9, em preparação (5.44); a verificação dos meses do diálogo por tecnologia assistiva continua pendente, e as setas de mês de Início continuam sem nome acessível (pendência anterior, 15.3). *Atualização (23/10/2026, E12):* rótulos do comparativo focáveis, com nome acessível "nome, valor"; Tab, Shift+Tab e foco pela tecnologia assistiva (AT-SPI) verificados na validação manual (5.48, 15.3); leitor de tela real não testado. *Atualização (24/10/2026, rodada de melhorias pequenas, não publicada):* setas de mês de Início com nome acessível **"Mês anterior"** e **"Próximo mês"** no próprio botão focável (`semantics_label` do ícone), sem dica visível e sem mudança de aparência; 4 testes novos em `tests/test_seletor_mes.py`. Verificado pelo AT-SPI numa cópia isolada, com banco fictício: as setas aparecem como botões focáveis com esses nomes, e acioná-las pelo AT-SPI navega entre os meses, com o nome do botão de abertura acompanhando o período. Na mesma inspeção, os **12 meses do diálogo** apareceram com o nome e com o estado "selecionado" só no mês exibido, verificação que tinha ficado parcial na correção da E11. Achado novo, fora desta mudança: as setas de ano do diálogo, que só têm dica (`tooltip`), aparecem **sem nome** no AT-SPI. Leitor de tela real não testado. *Atualização (24/10/2026, correção complementar autorizada pela autora, não publicada):* setas de ano do diálogo com nome acessível **"Ano anterior"** e **"Próximo ano"** (`semantics_label` do ícone, como nas setas de mês; a dica do mouse continua); 4 testes novos em `tests/test_seletor_mes.py`. Verificado pelo AT-SPI numa cópia isolada, com banco fictício: botões focáveis com esses nomes; a navegação entre anos para nos limites da faixa, onde a seta continua com o nome e deixa de ser focável; os 12 meses continuam com nome e com "selecionado" só no mês exibido; o diálogo abre, escolhe o mês e cancela normalmente; as setas de mês de Início continuam funcionando. Aparência comparada por captura da janela antes e depois, nos temas Claro e Escuro: idêntica pixel a pixel. Observação: a seta de ano desabilitada já aparecia na mesma cor da habilitada (a cor de desabilitado não chega ao ícone na janela real); mantida assim. Pendentes: foco pelo Tab e leitor de tela real não testados; outros botões de Início que só têm dica também aparecem sem nome no AT-SPI e não foram tratados. *Atualização (24/10/2026, auditoria AT-SPI e correções pontuais para a candidata Sino 6.9.1, não publicada):* auditoria somente de leitura, numa cópia isolada com banco fictício, de 65 itens das telas e diálogos (20 aprovados, 20 sem nome, 13 com identificação insuficiente, 11 não verificados, 1 não aplicável). Corrigidos, por autorização da autora, com o nome no ícone (`icone_com_nome`; `semantics_label`, como nas setas) e a mesma dica do mouse: **"Voltar"** em Ver status, Contas atrasadas, Edição e Nova conta; **"Escolher data"** em Edição e Nova conta; **"Nova categoria"**, **"Nova conta na categoria …"**, **"Editar categoria …"** e **"Excluir categoria …"** (com o nome da categoria, refeito ao renomear); **"Período anterior"** e **"Próximo período"** no Gráfico (também desabilitadas); e os dois "Editar" de Ajustes, que mantêm o texto visível "Editar" e passam a se chamar **"Editar nome"** e **"Editar e-mail"** (`semantics_label` do texto, padrão da E11). 15 testes novos em `tests/test_nomes_dos_botoes_de_icone.py`. Verificado pelo AT-SPI (nomes, papel de botão, foco e acionamento) e por captura da janela antes e depois nos temas Claro e Escuro: idêntica pixel a pixel. **Não tratado** *(situação anterior ao grupo A, superada pela atualização do grupo A, mais adiante nesta célula)*: as ações das linhas de contas de Início (editar e marcar como paga ou pendente) continuam **sem nome**, porque o padrão acrescentaria 2 controles a cada linha (de 12 para 14), o que pesa no pior caso do RNF06; aguarda decisão da autora. Continuam pendentes, para avaliação própria: `Container` clicáveis com papel de painel, quase todos sem foco e sem estado de seleção (linhas de contas, "Ver status", "Ver essas contas", botão "+", barra de navegação, filtros, alternadores, tipos de conta, opções de tema e itens de Ajustes); interruptores "Sem data de término" sem nome; paleta de cores e seletor de emojis; botões internos do calendário nativo; campos de texto e o botão "Fechar" do seletor de emojis, que não aparecem na árvore do AT-SPI (causa não identificada); colunas dos gráficos. Foco pelo Tab e leitor de tela real não testados. *Atualização (24/10/2026, grupo A, implementado por autorização da autora para a candidata Sino 6.9.1, não publicada; publicada depois, em 24/10/2026, 15.2):* as ações das linhas de contas de Início passam a ter nome acessível, sem aumentar os controles por linha (alternativa **E2**, validada antes numa cópia isolada): a caixa de 40 px em volta de cada botão saiu, e o nome vai no ícone (`icone_com_nome`), com a mesma dica do mouse, as mesmas cores, os mesmos ícones e o mesmo tamanho (ícone 22). Cada linha continua com **12 controles**; os botões continuam medindo **40 × 40** na janela real, agora pelo próprio `IconButton`, e o limite de empilhamento de 370 px (5.52) não muda. Nomes com a conta e o vencimento da ocorrência exibida, no formato DD/MM/AAAA: **"Editar conta Luz, vencimento 28/10/2026"**, **"Marcar Luz, vencimento 28/10/2026, como paga"** e, na conta paga, **"…, como pendente"**; refeitos ao pagar, ao editar e ao mudar de mês. Contas com o **mesmo nome e o mesmo vencimento** na lista exibida recebem a posição nessa lista (**"Editar conta Gás, vencimento 20/10/2026, 1 de 2"**, "…, 2 de 2"), igual nos dois botões da mesma linha; as demais ficam sem posição. A posição é calculada sobre a lista já ordenada (uma contagem e uma atribuição, sem consulta ao banco, sem reordenar e sem gravar nada) e acompanha a ordem exibida: se a ordem mudar, por exemplo ao pagar uma conta atrasada, a posição muda junto; ela **não** identifica a conta de forma permanente. 14 testes novos em `tests/test_nomes_dos_botoes_de_icone.py`; o teste de dimensões de RF30/5.15 em `tests/test_tela_principal.py` deixou de exigir a caixa de 40 px e passou a conferir o requisito (mesmos ajustes de tamanho nos dois botões, ícone 22, sem caixa em volta, mesmas dicas e ações, limite de 370 px). Verificado numa cópia isolada, com banco fictício: capturas antes e depois nos temas Claro e Escuro, com a janela maximizada e com 380, 360 e 320 px, idênticas pixel a pixel na área do app; Tab, Shift+Tab, Enter e Espaço iguais antes e depois, com o foco passando pelo lápis e pelo pagamento de cada linha; pelo AT-SPI, botões com esses nomes, acionáveis, com o nome refeito ao pagar, ao renomear e ao mudar de mês. Não verificados: leitor de tela real (Orca), aparência da dica do mouse e outras escalas de tela ou gerenciadores de janela. Continuam pendentes as demais pendências de acessibilidade desta linha *Atualização (02/11/2026, Sino 6.11, ~~em preparação~~ publicada em 02/11/2026, P46):* em Nova conta, "Escolher data" passa para dentro do campo de vencimento, com o mesmo nome; "Escolher recorrência" é um botão focável com nome no campo Recorrência; as opções do diálogo "Configurar recorrência" são botões focáveis; ao abrir o diálogo, o foco vai para a opção confirmada e, ao fechar, volta ao campo; Escape não fecha o diálogo (modal, como em Editar). Verificado por testes e com o teclado real em capturas; AT-SPI e leitor de tela **não** testados. | v7 novo |

---

# 8. Interface e UX [v7]

* **Tela Principal:** 5.43, 5.44 e 5.52; total pago com os parciais e confirmação do saldo na ação rápida (5.54).
* **Nova conta / Editar conta:** descrição de 2 a 8 linhas (5.45); calendário em português (5.47); seção de comprovantes em Editar (5.50). Editar conta (Sino 6.10, 5.54): sem o bloco Status; resumo dos pagamentos e prévia do saldo; duas colunas a partir de janelas médias; lápis por campo; Recorrência com menu; Cancelar e Salvar numa barra fixa com as mensagens. *Nova conta (Sino 6.11, P46; ~~em preparação~~ publicada em 02/11/2026):* mesmo padrão visual de Editar — duas colunas a partir de janelas médias, ícones nos campos e calendário dentro do campo de vencimento; Recorrência como campo só de leitura ("Escolha o tipo da conta" até a primeira confirmação, depois o resumo, com quebra de linha em janelas estreitas) que abre o diálogo centralizado "Configurar recorrência" (Única, Mensal ou Anual; "Sem data de término"; Mês e Ano; Cancelar e Confirmar; nada gravado antes de "Salvar conta"); Cancelar e "Salvar conta" numa barra fixa com as mensagens. Regras de criação (RF10, 5.18) inalteradas.
* **Detalhes:** botão "Ver comprovante" quando houver (5.50); "Registrar pagamento parcial", total pago, saldo devedor e histórico de pagamentos com lápis e lixeira (5.54).
* **Gráfico:** cartão "Comparativo por categoria" (5.48); total pago com os parciais (5.54).
* **Login, Cadastro, Ajustes:** 5.41, 5.42, 5.46; tela de novo aceite (5.53).
* **Sino 6.13 (5.56, publicada em 12/11/2026):** Nova conta com os tipos no formulário e a Superconta só visual; resumo curto da Recorrência e "Alterar término da recorrência" em Editar; Início, Ver status, Contas em atraso, Categorias e Gráfico modernizados; logotipo no login, na recuperação de senha, na confirmação do código e em Início. Detalhes no anexo [sino-6.13.md](sino-6.13.md).
* **Sino 6.14 (5.57, ~~versão candidata, não publicada~~ publicada em 28/11/2026):**
  * Nova conta → Superconta abre a Nova superconta (À vista | Em crédito), com a categoria fixa e sem seletor;
  * Detalhes, Adicionar e Editar compra, e Editar superconta nas duas modalidades;
  * tela Categorias com as categorias padrão primeiro, com um cadeado;
  * Gráfico com o painel único "Gastos por categoria" e a Evolução em largura total.

  Detalhes no anexo [sino-6.14.md](sino-6.14.md).
* **Sino 6.15 (5.58, publicada em 10/12/2026):** diálogos "Excluir compra parcelada?" e "Alterar primeira fatura" (lápis na
  primeira fatura de Editar compra); "Valor pago excedente" nos Detalhes da fatura. Detalhes no anexo [sino-6.15.md](sino-6.15.md).
* **Sino 6.16 (5.59, versão candidata, não publicada):** campo de fechamento na Nova superconta e em Editar superconta, com
  a escolha do alcance; cartão "Fechamento" nos Detalhes; sugestão da fatura e novo painel no cadastro da compra. Detalhes
  no anexo [sino-6.16.md](sino-6.16.md).

---

# 9. Modelo de Dados [v7]

## 9.1 Migrações da v7.0 [v7 altera, P31 de 06/10/2026]

As estruturas novas entram em **migrações separadas**, uma por entrega, para permitir entregas incrementais. Cada migração faz **backup do banco antes** e roda numa **transação única**: uma falha desfaz tudo e o app mostra a tela de erro, como na v6.0.

| Migração | Estrutura | Conteúdo (proposta técnica) | Melhoria | Entrega |
|---|---|---|---|---|
| **v9** | Aceites | Por usuário e documento: versão aceita e data e hora do aceite. Usuários existentes ficam como "anterior ao versionamento" quando a versão não puder ser determinada | M12 | 1 (M12 técnica) |
| **v10** | Pagamentos | *Atualização (30/10/2026), implementada na Sino 6.10:* tabela `pp_pagamentos` e índice `idx_pp_pagamentos_conta` (9.2) | Pagamentos parciais (5.54, P44) | Sino 6.10 |
| **v11** | Parcelamentos e valores variáveis | *Atualização (08/11/2026), implementada na Sino 6.12:* tabelas `parcelamentos`, `series_valor_variavel` e `ocorrencias_valor_pendente` e gatilho `trg_valor_pendente_sem_pagamentos` (9.3) | Tipos de conta e valores variáveis (5.55) | Sino 6.12 |
| **v12** | Supercontas | *Atualização (28/11/2026), Sino 6.14 (versão candidata):* tabelas `f1_*` das supercontas, faturas, compras, séries e descrições de pagamento (9.4) | F1 (5.57) | Sino 6.14 |
| **v13** | Supercontas À vista e categorias padrão | *Atualização (28/11/2026), Sino 6.14 (versão candidata):* modalidade, permanência, forma de pagamento, `categorias.chave` e `f1_competencias_excluidas` (9.4) | F1 (5.57) | Sino 6.14 |
| **v14** | Fechamento das faturas | *Atualização (29/12/2026), Sino 6.16 (versão candidata):* tabela `f1_fechamento_padroes` e colunas `data_fechamento` e `fechamento_ajustado` em `f1_faturas` (9.5) | Fechamento das faturas (5.59) | Sino 6.16 |
| ~~**v10**~~ ~~**v11**~~ ~~**v12**~~ ~~**v14**~~ **v15** | Comprovantes | Ocorrência à qual pertence, nome interno aleatório do arquivo, tipo, tamanho, resumo de integridade e data | M10 | M10 |
| ~~v10~~ ~~v11~~ ~~v12~~ ~~v14~~ v15 | Remoções pendentes | Nomes de arquivos a apagar depois de exclusões bem-sucedidas | M10 | M10 |
| posterior | Faturas | Conforme o modelo que vier a ser aprovado (M13, candidata) | M13 | Só se aprovada |

* A numeração segue a ordem real de implementação. Se a ordem das entregas mudar, a numeração acompanha, e cada migração continua cuidando só da sua estrutura.
* **Criar as estruturas de comprovantes não habilita anexos:** a interface fica **indisponível** até que os novos textos estejam publicados e o novo aceite seja exigido (5.50, 5.53).
* Antes da ~~v10~~ ~~v11~~ v12 ainda não existem comprovantes, então uma falha dela não afeta imagens. Migrações seguintes alteram só o banco.
* Os arquivos de imagem ficam fora do banco, em `database/comprovantes/` (fora do Git), com quarentena numa subpasta própria.
* Nenhuma outra melhoria do escopo exige migração.
* *Atualização (30/10/2026):* como prevê o primeiro item, a numeração acompanhou a ordem real: a **v10** foi usada pelos pagamentos parciais (Sino 6.10), e comprovantes e remoções pendentes passam à **v11**. As referências a "v10 (comprovantes)" em 10, 11.2, 13.2 (T6) e 15.1 (E16) passam a valer para a v11.
* *Atualização (08/11/2026, Sino 6.12, preparada para integração e não publicada; decisão da autora D6B-5):* a numeração acompanhou de novo a ordem real.
  * A **v10** continua sendo o schema da Sino 6.10 e da Sino 6.11.
  * A **v11** passa a ser o schema da **Sino 6.12** (parcelamentos e valores variáveis, 9.3).
  * Comprovantes e remoções pendentes passam à **v12**, que fica reservada a eles. As referências a "v11 (comprovantes)" da atualização anterior, em 10 (CT155, CT156), 11.2, 13.2 (T6) e 15.1 (E16), passam a valer para a v12.
  * A decisão R10 do planejamento da 6.12 (06/11/2026, "sem reservar a v12") foi revista nesse ponto, como registra o anexo [sino-6.12-regras.md](sino-6.12-regras.md), seção 15.
  * Se a ordem das entregas mudar outra vez, a numeração acompanha, como prevê o primeiro item.
* *Atualização (28/11/2026, Sino 6.14, versão candidata; D3 da integração aprovada pela autora):* a numeração acompanhou de novo a ordem real.
  * A **v12** e a **v13** passam a ser o schema das Supercontas (9.4).
  * Comprovantes e remoções pendentes passam à **v14**, que fica reservada a eles. As referências a "v12 (comprovantes)" da atualização anterior, em 10 (CT155, CT156), 11.2, 13.2 (T6) e 15.1 (E16), passam a valer para a v14.
  * Se a ordem das entregas mudar outra vez, a numeração acompanha, como prevê o primeiro item.
* *Atualização (29/12/2026, Sino 6.16, versão candidata):* a numeração acompanhou de novo a ordem real.
  * A **v14** passa a ser o schema do fechamento das faturas (9.5).
  * Comprovantes e remoções pendentes passam à **v15**, que fica reservada a eles. As referências a "v14 (comprovantes)" da atualização anterior, em 5.57, 10 (CT155, CT156), 11.2, 13.2 (T6), 15.1 (E16) e 15.3, passam a valer para a v15.
  * Se a ordem das entregas mudar outra vez, a numeração acompanha, como prevê o primeiro item.

## 9.2 Migração v10 — pagamentos parciais [v7 novo, Sino 6.10]

* **Estrutura (aditiva, RNF08):** tabela `pp_pagamentos` — `id` (chave, autoincremento), `conta_id` (obrigatório, chave estrangeira para `contas.id`), `valor_centavos` (inteiro > 0), `data_pagamento` (AAAA-MM-DD), `tipo` (`parcial`, `saldo` ou `integral`), `registrado_em` e `estornado_em` (vazio enquanto ativo) — e índice `idx_pp_pagamentos_conta` por conta; `PRAGMA user_version = 10`. Nenhuma tabela ou coluna existente muda e **nenhuma conta é convertida**: uma conta já paga continua paga, sem registros (conta legada, 5.54). O nome `pp_pagamentos` (prefixo da origem no protótipo) é parte do contrato persistido e não será renomeado (D6-B).
* **Execução:** na abertura do app (`preparar_banco`), depois das migrações que faltarem (v6 a v9), numa transação única (`BEGIN IMMEDIATE`). Antes de gravar, recusa banco de versão não suportada, anterior à v9, v9 inválido, ou tabela preexistente diferente da esperada ou com registros fora do formato. Depois, **backup** `database/backups/sino_pre_migracao_v10_AAAAMMDD_HHMMSS.db` com `integrity_check`, criação, validação (schema, contagens e dados v9 idênticos) e COMMIT. Qualquer falha desfaz tudo; o backup, se criado, fica. Execução repetida não muda nada ("já migrado").
* Uma tabela `pp_pagamentos` preexistente (banco do protótipo) só é reaproveitada se for **exatamente** igual, com os registros intactos; qualquer diferença é recusada sem apagar nada.
* **Volta à versão anterior:** a **Sino 6.9.1 não abre um banco v10** (recusa sem gravar, com a tela "Não foi possível abrir o Sino"). Voltar a ela exige **restaurar um backup compatível** — o `sino_pre_migracao_v10_…` criado na primeira abertura da 6.10, que **não contém** o que foi registrado depois dela.
* **Ensaios (Etapa 7B, 30/10/2026, só em cópias isoladas):** cópia do banco oficial, cópias dos cinco backups, banco fictício v9 criado pela 6.9.1, execução repetida, interrupção real (SIGKILL) em dois pontos da transação e abertura de banco v10 pela 6.9.1: integridade ok, nenhuma violação de chave estrangeira, dados preservados, rollback e recusa conforme o esperado. O backup `sino_pre_migracao_v5_20260903_194647.db` tem schema **v4.1** (foi feito antes da migração v5): `preparar_banco` o recusa sem alterar nada — igual na 6.9.1 — e ele só chega à v10 com `migrar_schema_v5` explícita antes.

## 9.3 Migração v11 — parcelamentos e valores variáveis [v7 novo, Sino 6.12]

**Estrutura**
* **Migração aditiva (RNF08):** nenhuma tabela, coluna ou índice existente muda, e nenhuma linha é alterada. Entram três tabelas e um gatilho:
  * `parcelamentos`: a série, a quantidade original (2 a 36) e o total original em centavos, para parcelas guardadas como série mensal com término;
  * `series_valor_variavel`: as séries de valor variável; uma série sem linha aqui é Fixa;
  * `ocorrencias_valor_pendente`: as ocorrências com valor pendente; nelas, `contas.valor = 0` é só um marcador interno;
  * gatilho `trg_valor_pendente_sem_pagamentos`: impede marcar como pendente uma ocorrência que tenha registros de pagamento, ativos ou estornados.
* **Versão:** `PRAGMA user_version = 11`.
* **Recorrências existentes:** todas continuam **fixas**. Pagamentos, estornos, contas legadas e séries que mudaram de frequência na 6.11 ficam como estavam.
* **`pp_pagamentos`:** não recebe gatilho, porque a validação v10 exige essa tabela exata. A recusa de pagar uma pendente fica no código e é conferida pela validação v11.

**Execução**
* **Função:** `migrar_schema_v11`.
* **Na abertura do app:** `preparar_banco` encadeia a v11 depois das migrações que faltarem. Um banco novo já nasce v11.
* **Banco pessoal da autora:** a migração será feita por **chamada explícita e controlada**, com verificações antes e depois, e não pela primeira abertura (decisão D6B-2, 08/11/2026).
* **Transação:** tudo roda numa transação única (`BEGIN IMMEDIATE`).
* **Recusas antes de gravar e sem backup:**
  * `user_version` não suportada;
  * banco anterior à v10;
  * banco v10 que não passa na própria validação;
  * banco v10 que já tenha qualquer tabela da v11;
  * banco v11 incompleto ou com dados fora das regras.
* **Backup pré-migração:** `database/backups/sino_pre_migracao_v11_AAAAMMDD_HHMMSS.db`, feito pela API de backup do SQLite e conferido com `integrity_check`. Se a conferência falhar, a migração é abortada.
* **Depois do backup:** criação das estruturas, `user_version = 11`, validação (schema v11 exato, contagens e todos os dados v10 idênticos) e COMMIT.
* **Rollback:** qualquer falha desfaz tudo, e o banco continua v10. O backup, se já tiver sido criado, fica no disco.
* **Interrupção do processo:** o journal do SQLite desfaz a transação na abertura seguinte, e a migração é retomada.
* **Idempotência:** num banco v11 válido, a chamada devolve "já migrado" sem gravar nada e sem criar backup.

**Volta à versão anterior**
* **A Sino 6.11 não abre um banco v11:** recusa sem gravar e mostra a tela "Não foi possível abrir o Sino".
* **Para voltar à 6.11:** é preciso **restaurar o banco v10**, ou seja, o backup `sino_pre_migracao_v11_…` ou a cópia de recuperação independente feita antes da migração. Esse banco **não contém** o que tiver sido registrado na 6.12.
* **Duas recuperações independentes:**
  * recuperar o **código**: voltar a versão do aplicativo;
  * recuperar o **banco**: restaurar o arquivo v10.

**Ensaios (só em cópias isoladas ou bancos fictícios)**
* **Etapa 4 (08/11/2026):** migração de uma cópia descartável do banco pessoal, **38/38**. Dados das 7 tabelas idênticos, backup v10 íntegro, segunda chamada "já migrado", e a 6.11 recusa o banco migrado. Esse banco não tem pagamentos registrados.
* **Etapa 6B (08/11/2026):** migração de um banco v10 **inteiramente fictício**, criado com o código oficial da Sino 6.11, **27/27**. O banco tinha 35 contas e 16 registros de pagamento, cobrindo:
  * pagamento integral, parcial e de saldo;
  * integral estornado e parcial estornado;
  * combinações de ativos e estornados;
  * conta legada paga sem registros;
  * séries mensal e anual;
  * série com a frequência alterada na 6.11.

  Os resultados:
  * integridade e chaves estrangeiras corretas antes e depois;
  * todas as linhas de todas as tabelas e o DDL anterior idênticos;
  * situação de pagamento das contas e totais por mês e por ano iguais aos da 6.11;
  * exatamente 3 tabelas vazias e 1 gatilho acrescentados;
  * o gatilho recusa pendência em conta só com pagamento estornado;
  * idempotência confirmada;
  * a 6.11 recusa o banco migrado sem gravar e abre o backup v10.

## 9.4 Migrações v12 e v13 — Supercontas [v7 novo, Sino 6.14]

**Estrutura (aditiva, RNF08):** nenhuma tabela, coluna ou linha existente muda.
* **v12** (`migrar_schema_v12`):
  * tabelas `f1_supercontas`, `f1_faturas`, `f1_lancamentos`, `f1_lancamentos_series` e `f1_pagamentos_descricao`;
  * índices `f1_idx_*`;
  * gatilhos de integridade das faturas, das compras e das séries, e o das contas da F1.
* **v13** (`migrar_schema_v13`):
  * colunas `f1_supercontas.modalidade` (`credito`/`avista`, fixa depois da criação pelo gatilho `f1_modalidade_fixa`), `competencia_inicial` e `competencia_final`;
  * coluna `f1_lancamentos.forma_pagamento` (`debito`/`pix`/`dinheiro`);
  * coluna `categorias.chave` (`cartao_credito`/`compras_avista`), com o índice único parcial `idx_categorias_chave` por usuário;
  * tabela `f1_competencias_excluidas`.
* As definições completas estão no anexo [sino-6.14.md](sino-6.14.md), seção 4, e no histórico [f1-avista.md](f1-avista.md), seção 4.

**Execução:**
* `preparar_banco` encadeia v12 e v13 depois das migrações que faltarem. Um banco novo nasce na v13.
* Cada migração roda numa transação única (`BEGIN IMMEDIATE`), no mesmo roteiro da v11 (9.3):
  1. recusas antes de gravar e sem backup;
  2. backup `sino_pre_migracao_v12_…` / `…_v13_…`, conferido com `integrity_check`;
  3. criação das estruturas;
  4. `user_version`;
  5. validação (schema exato, contagens e dados anteriores idênticos);
  6. COMMIT.
* Uma falha desfaz a transação em curso. A v12, se já concluída, permanece.
* Repetir a migração devolve "já migrado" sem gravar.
* Em seguida, `garantir_categorias_padrao()`:
  * idempotente, numa transação, sem gravar nada quando não há o que fazer;
  * marca a "Cartão de crédito" existente e cria a "Compras à vista" que faltar.
  * Uma falha mostra a tela "Não foi possível abrir o Sino".

**Volta à versão anterior:**
* A **Sino 6.13.1 não abre um banco v12 nem v13**. A recusa acontece antes de qualquer escrita, com a tela "Não foi possível abrir o Sino".
* Voltar exige restaurar o banco v11. O que tiver sido registrado na 6.14 não é preservado.
* A recuperação com o mesmo arquivo, byte a byte, exige a **cópia de proteção** feita antes da migração. O backup automático pré-v12 recupera o mesmo conteúdo, mas não o mesmo arquivo.

**Banco pessoal da autora:** migração assistida, por chamada explícita e controlada, com verificações antes e depois e restauração do estado anterior completo em caso de falha em qualquer ponto (v12, v13 ou categorias padrão). Procedimento no anexo, seção 7. ~~**Ainda não executada** (etapa I5).~~ *Atualização (28/11/2026):* **executada na I5** com o código validado (`043415d`).
  * `preparar_banco()` executou a v12 e a v13, cada uma com o seu backup automático; `garantir_categorias_padrao()` marcou 1 categoria e criou 1.
  * O banco resultante ficou idêntico, byte a byte, ao validado na I2.
  * Validação com os critérios da I2: 0 divergências nos dados e nas consultas.
  * Conferência final aprovada pela autora. Uma marcação de pagamento desfeita na conferência deixou um registro estornado, sem efeito financeiro, e por decisão dela o banco não foi restaurado.
  * Detalhes no anexo, seção 7.1.

**Ensaios (I2, 28/11/2026, só em cópias do banco pessoal e no banco fictício):** E1 a E6 e E8, e a verificação de "Cartão de crédito", todos aprovados. E7 dispensado. Resultados no anexo, seção 5. Em resumo:
* dados da v11 idênticos linha a linha, consultas idênticas às da 6.13.1 e idempotência confirmada;
* falhas simuladas na v12, na v13 e nas categorias padrão, com recuperação integral de SHA-256 idêntico pela cópia de proteção;
* recusa segura da 6.13.1.

## 9.5 Migração v14 — fechamento das faturas [v7 novo, Sino 6.16, versão candidata]

**Estrutura (aditiva, RNF08):** tabela `f1_fechamento_padroes` (histórico dos padrões, por superconta e competência inicial) e colunas `data_fechamento` e `fechamento_ajustado` em `f1_faturas` (só exceções individuais). Nenhuma linha existente muda.

* **Execução (`migrar_schema_v14`):** no mesmo roteiro da v13 (9.4): recusas antes de gravar, backup `sino_pre_migracao_v14_…` conferido, transação única, comparação de todas as linhas anteriores e COMMIT. Repetir não grava nada.
* **Volta à versão anterior:** a Sino 6.15 não abre um banco v14 e não o altera. Voltar exige restaurar a cópia v13.
* **Ensaios:** aprovados em 29/12/2026, com banco fictício criado pela 6.15 e com uma cópia isolada do banco pessoal: 17 tabelas idênticas e 709 consultas do aplicativo sem divergências (anexo [sino-6.16.md](sino-6.16.md), seção 5).
* **Banco pessoal da autora:** migrado para a **v14** em 29/12/2026, por chamada explícita e com backup automático; as mesmas comparações dos ensaios, sem divergências (anexo, seção 7.1).

---

# 10. Casos de Teste [v7 novo]

Os casos CT01–CT118 continuam válidos como regressão, com as alterações indicadas.

| ID | Cenário | Resultado esperado | Regra |
|---|---|---|---|
| CT119 | E-mail com espaços e U+FEFF nas extremidades no cadastro | Aceito; campo mostra a versão limpa ao enviar | 5.41 |
| CT120 | E-mail com espaço no meio no cadastro, na recuperação e no novo e-mail | "Remova os espaços ou caracteres invisíveis do meio do e-mail."; nada é enviado | 5.41 |
| CT121 | Login com espaço no meio do e-mail e credenciais erradas | "E-mail ou senha incorretos." mais a orientação do e-mail | 5.41 |
| CT122 | Login de conta antiga cujo e-mail gravado tem espaço no meio, digitado igual | Login aceito | 5.41 |
| CT123 | Login recusado com senha terminada em espaço | Mensagem de recusa mais a orientação da senha; nenhum hash alterado | 5.42 |
| CT124 | Login aceito com senha antiga que contém espaço | Aceito, sem orientação | 5.42 |
| CT125 | Senha nova com U+200B ou U+00A0 em qualquer posição | "A senha não pode conter espaços nem caracteres invisíveis." | 5.42 |
| CT126 | Usuário sem contas abre Início | Orientação de primeiro cadastro; sem "Suas contas estão em dia!" e sem "Nenhuma conta neste mês." | 5.43 |
| CT127 | Usuário com contas só em outros meses abre um mês vazio | "Nenhuma conta neste mês." e avisos atuais | 5.43 |
| CT128 | Abrir o seletor, trocar o ano e cancelar | Período inalterado; nenhuma ocorrência gerada | 5.44 |
| CT129 | Selecionar um mês futuro no seletor | Navega; geração sob demanda igual à das setas | 5.44 |
| CT130 | Faixa de anos com contas antes do ano atual e depois de + 5 | Faixa inclui todos os anos com contas | 5.44 |
| CT131 | "Mês atual" com o mês de hoje já exibido | Botão desativado | 5.44 |
| CT132 | Seletor pelo teclado | Abre com Tab + Enter; meses e botões acessíveis | 5.44, RNF14 |
| CT133 | Descrição com 1.000 e com 1.001 caracteres percebidos. *Sino 6.12 (07/11/2026):* com 250 e 251, além de vazia, 1 e 249 | 1.000 aceita; 1.001 recusada sem corte. *Sino 6.12:* 250 aceita; 251 recusada sem corte | 5.45 |
| CT134 | Nome do usuário no cadastro e em Editar nome | Sem contador; limite e "Limite atingido" mantidos | 5.46 |
| CT135 | Calendário com hoje selecionado | Número legível (4,5:1) nos dois temas; textos em português; semana a partir do domingo | 5.47 |
| CT136 | Comparativo no mensal e no anual | Mesmas categorias, ordem e cores da rosca; contorno com 3:1; valor e nome legíveis | 5.48 |
| CT137 | Nome completo de uma categoria pelo teclado e por clique | Exibido nos dois casos | 5.48 |
| CT138 | Pedido de código para endereço fora da lista em uso restrito | Cadastro e alteração recusados; recuperação neutra; nada enviado | 5.49 |
| CT157 | Código enviado; endereço removido da lista antes da validação | Cadastro e alteração: "O envio de códigos está restrito nesta fase do Sino.", sem contar tentativa e sem autorização; recuperação: mesma resposta de código incorreto, nunca autoriza; incluir o endereço de novo não reativa o desafio | 5.49 |
| CT158 | Envio barrado pela lista imediatamente antes do provedor (inclusive em segundo plano) | Nada enviado nem repetido; desafio registrado como bloqueado, nunca como falha do provedor; nenhuma autorização | 5.49 |
| CT139 | Anexar JPEG com GPS | Cópia guardada sem metadados e com orientação correta; original intacto | 5.50 |
| CT140 | Anexar arquivo acima de 5 MB, PNG animado, imagem de 12.000 px ou arquivo corrompido | Recusado com mensagem; nada gravado | 5.50 |
| CT141 | Quarto comprovante numa conta | Recusado | 5.50 |
| CT142 | Falha ao gravar o registro depois de gravar o arquivo | Nenhuma referência quebrada; arquivo removido ou enviado à quarentena | 5.50 |
| CT143 | Arquivo de comprovante apagado fora do app | "Comprovante indisponível"; tela não quebra | 5.50 |
| CT144 | Encerrar recorrência com ocorrência futura com comprovante | Ocorrência e comprovante preservados | 5.50 |
| CT145 | "Excluir este mês em diante" com ocorrências com comprovante | Aviso informa a quantidade; comprovantes apagados | 5.50 |
| CT146 | Excluir a conta de usuário com comprovantes | Registros e arquivos apagados; resumo informa a quantidade | 5.50 |
| CT147 | Ferramenta de backup com o Sino aberto | Recusa e orienta a fechar | 5.51 |
| CT148 | Restaurar pacote com senha errada ou conteúdo alterado | Recusado antes de extrair; estado atual intacto | 5.51 |
| CT149 | Restaurar pacote com caminho que sai da pasta de destino | Recusado; nada gravado fora | 5.51 |
| CT150 | Linha de conta em janela estreita | Linha empilhada; nome inteiro, sem quebra letra a letra | 5.52 |
| CT151 | Nova versão relevante dos Termos | Tela de novo aceite no próximo login; sem aceite, não entra | 5.53 |
| CT152 | Ajuste menor da Política | Aviso, sem bloquear | 5.53 |
| CT153 | Banco v8 com usuários existentes passa pela v9 | Backup criado; tabela de aceites criada; aceites antigos marcados; nenhum dado perdido | 9.1 |
| CT154 | Falha simulada no meio da v9 | Banco permanece v8; tela de erro | 9.1 |
| CT155 | Banco ~~v9~~ ~~v10~~ v11 passa pela ~~v10~~ ~~v11~~ v12 (9.1, atualizações de 30/10/2026 e de 08/11/2026) | Backup criado; estruturas de comprovantes e de remoções pendentes criadas; nenhum dado perdido; comprovantes ainda indisponíveis | 9.1 |
| CT156 | Falha simulada no meio da ~~v10~~ ~~v11~~ v12 (comprovantes) | Banco permanece ~~v9~~ na versão anterior; tela de erro | 9.1 |
| CT159 | Banco v9 com contas pagas e pendentes passa pela v10 | Backup criado; `pp_pagamentos` vazia; contas, séries e pagas idênticas, sem registros inventados | 9.2 |
| CT160 | v10 repetida; falha simulada ou processo interrompido no meio da v10 | Repetida: nada muda; falha/interrupção: banco v9 intacto, próxima abertura migra | 9.2 |
| CT161 | Abrir banco v10 com a Sino 6.9.1 | Recusado sem gravar; tela de erro | 9.2 |
| CT162 | Pagamentos parciais até quitar | Pendente com total pago e saldo; quita com a data do último lançado | 5.54 |
| CT163 | Pagamento zero, acima do saldo, com data futura ou em conta paga | Recusado; nada gravado | 5.54 |
| CT164 | Desmarcar quitada com pagamentos: último ou todos | Estorno rastreável; nada apagado; conta pendente | 5.54 |
| CT165 | Corrigir, desfazer e excluir estornado nos Detalhes | Soma nunca acima do valor; estornado só com exclusão definitiva | 5.54 |
| CT166 | Valor abaixo do total pago em Editar | Recusa "O valor informado é menor que o total já pago."; nada gravado | 5.54 |
| CT167 | Aumentar o valor de conta quitada com pagamentos | Diálogo da diferença; nada gravado antes de confirmar | 5.54 |
| CT168 | "Este mês em diante" com novo valor e ocorrência seguinte com pagamentos | Ela mantém o valor; aviso com a quantidade | 5.54 |
| CT169 | "Este mês em diante" com novo vencimento (H2, I1–I4) | Seguintes com pagamentos ficam no mês; aviso I3 só quando aplicável; recusas I4 na barra, sem gravar | 5.54 |
| CT170 | Conta legada (paga antes da v10) | Paga, total pago = valor, sem registros; "Desmarcar" volta a pendente | 5.54 |
| CT171 | Excluir conta, ocorrência ou série com pagamentos | Pagamentos apagados na mesma transação; nada órfão | 5.54 |
| CT172 | Nova conta sem abrir a Recorrência | Campo com "Escolha o tipo da conta"; a conta é salva como Única | 8, P46 |
| CT173 | Diálogo "Configurar recorrência": Única, Mensal e Anual; "Sem data de término"; Mês e Ano | Única sem os controles de término; Mensal e Anual com a chave e, com ela desligada, Mês e Ano; término guardado ao passar por Única e não aplicado a ela | 8, P46 |
| CT174 | Cancelar e Confirmar no diálogo | Cancelar não aplica; Confirmar mostra o resumo no campo; reabrir mostra o confirmado; nada gravado antes de "Salvar conta" | 8, P46 |
| CT175 | Criar contas pela nova tela (14 cenários de comparação) | Mesmo resultado da Sino 6.10: gravação, mensagens de erro e término conferido ao salvar | 8, P46 |
| CT176 | Teclado e nomes acessíveis de Nova conta | "Escolher data" e "Escolher recorrência" com nome; foco na opção confirmada ao abrir e no campo ao fechar; Escape não fecha o diálogo | 8, RNF14 |
| CT177 | Nova conta de 320 a 1000 px, Claro e Escuro | Resumo da Recorrência sem palavra cortada (quebra de linha); diálogo legível nos dois temas; limitações herdadas registradas em 13.4 | 8, RNF09 |
| CT178 | Banco v10 com contas, séries, pagamentos integrais, parciais e de saldo, estornos e conta legada passa pela v11 | Backup v10 íntegro; 3 tabelas vazias e 1 gatilho criados; todas as linhas e o DDL anterior idênticos; recorrências continuam fixas; situação de pagamento e totais iguais aos da 6.11 | 9.3 |
| CT179 | v11 repetida; falha simulada no meio da v11; banco v10 com tabela da v11 já existente | Repetida: "já migrado", nada gravado; falha: banco v10 intacto, backup mantido; tabela preexistente: recusa sem gravar | 9.3 |
| CT180 | Abrir banco v11 com a Sino 6.11 | Recusado sem gravar; tela de erro; o backup v10 continua abrindo na 6.11 | 9.3 |
| CT181 | Regras da Sino 6.12: tipos de conta, parcelamentos, valores pendentes, conversões, R1–R12, X1–X3 | Conforme o anexo [sino-6.12-regras.md](sino-6.12-regras.md), coberto pelos módulos `tests/test_612_*.py` | 5.55 |

---

# 11. Critérios de Aceitação [v7 altera, P33]

## 11.1 Entrega publicada

Uma entrega (seção 15) está **concluída** quando:

* o conteúdo previsto para ela está implementado;
* os testes específicos passam e a suíte completa passa no fechamento, sem repetir validações já aprovadas sem motivo;
* a validação acompanhada foi feita, quando aplicável (conferência visual curta só dos pontos novos);
* uma migração, quando houver, roda sem perda de dados (RNF08), com backup do banco antes, e os casos de migração da entrega passam;
* nada depende de uma condição ainda não cumprida (por exemplo: comprovantes só depois do novo aceite; envio real só com textos atualizados e novo aceite);
* a documentação está atualizada:
  * notas da versão com o que ficou **concluído**, **parcial** e **pendente**;
  * situação da entrega na seção 15.3;
  * README, quando aplicável;
* commit e publicação no GitHub foram feitos **sem force**, com a versão do aplicativo identificada (15.2).

Uma entrega publicada com parte do conteúdo fica registrada como **parcial**, com as pendências explícitas. Ela não conta como concluída.

## 11.2 Escopo completo da ERS v7.0 (Sino 7.0)

O escopo completo está atendido quando:

* as entregas do escopo (2.1) estão **concluídas** (11.1);
* em particular:
  * a licença foi decidida e aplicada (E1);
  * o **envio real está publicado e validado em ambiente restrito** com os destinatários autorizados, com a restrição técnica verificada (CT138) (E4);
  * as melhorias de UX estão publicadas (E5–E12);
  * a avaliação de disponibilização está registrada, com as decisões da M14 e o plano do piloto (E13);
  * os comprovantes estão habilitados depois do novo aceite (E16–E18);
* as migrações v9 (aceites) e ~~v10~~ ~~v11~~ v12 (comprovantes) rodaram sem perda de dados (9.1, atualizações de 30/10/2026 e de 08/11/2026; a v10 dos pagamentos parciais é da Sino 6.10, e a v11 dos parcelamentos e valores variáveis, da Sino 6.12);
* a escolha criptográfica do pacote de backup foi revisada (T8);
* a legibilidade (RNF09) e o acesso pelo teclado (RNF14) dos componentes novos foram verificados nos dois temas;
* os casos CT119–CT158 aplicáveis foram aprovados, com a regressão CT01–CT118 passando.

Sem o envio real validado em ambiente restrito (E4), o escopo **não** é declarado completo, mesmo com as demais entregas publicadas (P30).

**O escopo completo não libera o Sino para terceiros.**

## 11.3 Liberação para terceiros

**Piloto restrito** (primeiro passo, com pessoas convidadas e em número limitado), só depois de:

* as decisões da M14 tomadas (público, plataformas, empacotamento, instalação, atualizações, preservação dos dados, backup e recuperação, custos, segurança, privacidade e suporte);
* os Termos e a Política revistos para o piloto, com novo aceite. A exigência de **revisão jurídica concluída já para o piloto** é decisão aberta da M14; o planejamento propõe que sim;
* a lista de destinatários do serviço ampliada **explicitamente** só para os participantes, com registro.

**Liberação mais ampla**, só depois de, cumulativamente:

* piloto concluído e avaliado;
* revisão jurídica concluída (Termos, Política, licença, contrato do serviço de códigos e restrição de destinatários), incluindo as obrigações aplicáveis também ao uso restrito;
* pendências da M8 resolvidas (domínio, remetente, responsável pela operação, contato para titulares, planos e custos, prazos reais de retenção documentados);
* proteção contra abuso reavaliada;
* textos revisados publicados, com novo aceite;
* mudança explícita e registrada da configuração de destinatários;
* canais de distribuição (e lojas, se for o caso) definidos.

---

# 12. Rastreabilidade v6.0 → v7.0

| Item da v6.0 | Situação na v7.0 |
|---|---|
| 5.5, 5.8 | Alterados: ocorrências com comprovante preservadas (5.50) |
| 5.7, 5.39 | Completados: exclusões apagam comprovantes (5.50) |
| 5.15, 5.16 | Completados: 5.43, 5.44, 5.52 |
| 5.20 | Mantido; disparo só após selecionar mês no seletor (5.44) |
| 5.22, 5.23 | Alterados: 5.45, 5.46 |
| 5.28 | Completado: 5.48 |
| 5.31–5.35 | Completados: 5.41, 5.42, 5.49 |
| 5.36 | Completado: 5.47 |
| 5.37, P9 | Alterados: 5.53 |
| RNF07 | Completado: 5.51 |
| RNF09 | Ampliado para os componentes novos |
| 5.1 | Exceção H2 (Sino 6.10): em "Este mês em diante" com novo vencimento, ocorrências seguintes com pagamentos mantêm mês e ano (5.54) |
| 5.5, 5.6, 5.8, 5.9, 5.10, 5.16, 5.24 | Completados pelos pagamentos parciais (5.54); 5.10 sem acesso direto à data de pagamento de conta legada (limitação) |
| Demais itens | Inalterados |

---

# 13. Decisões

## 13.1 Decisões de produto aprovadas (04/10/2026)

| ID | Decisão | Onde |
|---|---|---|
| P13 | Lista E1 de 31 caracteres; limpeza só nas extremidades do e-mail; nada removido no meio | 5.40, 5.41 |
| P14 | Limpeza centralizada no app; regra compartilhada e contrato do serviço preservados | 5.41 |
| P15 | Mensagens para caractere no meio do e-mail e para extremidades da senha; login preserva a consulta | 5.41, 5.42 |
| P16 | Campo de e-mail mostra a versão limpa ao enviar | 5.41 |
| P17 | Senha existente com comparação exata; senha nova sem os 31 caracteres | 5.42 |
| P18 | Usuário sem contas calculado pelos dados; orientação informativa, sem clique | 5.43 |
| P19 | Seletor de mês e ano: diálogo, faixa de anos, destaques, "Mês atual", geração só após seleção | 5.44 |
| P20 | Descrição de 1.000 caracteres; campo de 2 a 8 linhas | 5.45 |
| P21 | Contador do nome oculto nos dois formulários | 5.46 |
| P22 | Calendário em português, dd/mm/aaaa digitável, domingo primeiro | 5.47 |
| P23 | Comparativo em cartão próprio, colunas, valor acima, todas as categorias, contorno contrastante | 5.48 |
| P24 | Serviço em uso restrito com restrição técnica de destinatários; Cloudflare na conta da autora, plano gratuito priorizado, sem contratação autorizada; menor retenção adequada | 5.49 |
| P25 | Comprovantes: tipos, limites, privacidade, vínculo, preservação em séries, quarentena de 30 dias | 5.50 |
| P26 | Backup completo só por ferramenta externa, com o Sino fechado, criptografado com senha | 5.51 |
| P27 | Linhas empilhadas em janela estreita; nomes inteiros | 5.52 |
| P28 | Versões e aceite; critério de relevância; revisão jurídica antes de terceiros; histórico no repositório | 5.53 |
| P29 | M9 adiada; MIT mantida até pedido explícito da autora. **Reaberta em 06/10/2026** pelo pedido explícito previsto (P32) | 2.2 |
| P46 | (02/11/2026) **Nova tela Nova conta na Sino 6.11**, fora das entregas E1–E18, depois de protótipo isolado (30/10 a 02/11/2026; versão 3 aprovada pela autora): mesmo padrão visual de Editar; recorrência no diálogo centralizado "Configurar recorrência"; resumo com quebra de linha em janelas estreitas (alternativa D, como em Editar); regras de criação e banco inalterados. Decisões do planejamento (02/11/2026): D1 cópia de recuperação do banco pessoal antes da integração; D2 sem os identificadores e comentários do protótipo no código oficial; D3 testes do calendário adaptados ao botão dentro do campo; D4 testes do protótipo na suíte e legibilidade do diálogo nos dois temas, com a medição do contraste dos botões corrigida; D5 Escape não fecha o diálogo, como em Editar; D6 verificação do código integrado por testes e capturas, com AT-SPI e leitor de tela fora do escopo; D7 versão **Sino 6.11** (versão menor: evolução de interface, não correção); D8 registro na seção 8 e nesta decisão, sem regra nova; D9 publicação, quando autorizada, com a etiqueta anotada `sino-6.11`. *Atualização (02/11/2026):* avaliação manual da versão integrada aprovada pela autora; **publicada no GitHub em 02/11/2026** (etiqueta `sino-6.11`) | 8 |
| P45 | (30/10/2026) **Versão de 30/10/2026 da Política de Privacidade**, relevante (descreve dados tratados de forma nova pelos pagamentos parciais): itens 2, 3, 6, 8 e 10 passam a descrever os registros individuais de pagamento (valor, data, tipo, data e hora do registro), correções, estornos, a exclusão desses registros e a permanência em backups; texto, classificação e resumo do novo aceite aprovados pela autora; Termos de Uso inalterados (13/10/2026); usuários existentes aceitam a nova Política no próximo login; versões anteriores preservadas em `docs/legal/`. Revisão jurídica pendente | 5.53, 5.54 |
| P44 | (28 a 30/10/2026) **Pagamentos parciais oficiais na Sino 6.10**, fora das entregas E1–E18, depois de protótipo isolado (26–28/10/2026): integração por branch própria com o histórico do protótipo preservado e sem reescrita; migração formal v10 com backup (D2); versão **Sino 6.10** (D3); datas de pagamento só pelo lápis dos Detalhes e "Alterar data de pagamento" retirada de Editar (D4); Editar só com dados gerais, resumo e prévia; valor nunca abaixo do pago e diálogo da diferença; estorno rastreável (último lançado ou todos); exclusão definitiva só de registros estornados; proteção das séries pelos registros existentes, ativos ou estornados; opção D (valor); **H2 como exceção à 5.1**, I1–I3 e I4 com as recusas "mesmo mês", "depois" e "ano" ("depois" e "ano" aprovadas em 30/10/2026); `editar_data_pagamento` mantida (D6-A) e nomes `pp_*` mantidos (D6-B). Validação manual **parcial** (A2, R1/I3, A5) | 5.54, 9.2 |
| P43 | (13/10/2026) **Caso 8 (CPU) no T2:** o critério original ("tempo de CPU por requisição abaixo de 10 ms nas métricas") é preservado e registrado como **não atendido** (P99 de tempo de CPU de 17,84 ms numa amostra de 13 invocações; mediana de 8,43 ms; 0 erros nas métricas agregadas; erros 1102 não auditados individualmente, com os Logs desligados). Segundo a documentação oficial da Cloudflare (13/10/2026), o limite nominal do Workers Free é 10 ms por requisição, com tolerância a excessos infrequentes, e os percentis podem passar do limite sem erro por amostragem e *rollover*. Critério operacional revisado para continuar os testes restritos: nenhum erro de CPU nas métricas agregadas, mediana abaixo de 10 ms e acompanhamento durante o T2 — atendido na amostra. Capacidade e desempenho para produção não validados; nenhuma mudança de plano nem otimização decidida. *Atualização (14/10/2026):* plano mantido (Workers Free, decisões 2 e 4 da produção restrita); otimização **O1** (assinatura Ed25519 pela WebCrypto nativa, `981d1e8`) publicada no GitHub, sem implantação na Cloudflare, com medições só locais; a P43 continua **pendente de medição real na Cloudflare** e o critério original, **não atendido**. *Atualização (15/10/2026):* medição na **produção restrita** (métricas agregadas, 11 invocações): CPU P50 5,54 ms; P90, P99 e P99,9 **14,4 ms**; 0 erros totais, 0 erros de CPU e 0 exceções não tratadas. O critério original continua **NÃO ATENDIDO**. **Decisão da autora: aceitação formal do risco, exclusivamente para a produção restrita**, com Workers Free mantido e sem otimização imediata (causa provável, não comprovada: início a frio; detalhes nas propostas). Reavaliar se surgirem erros, se a mediana passar de 10 ms e antes da liberação a terceiros | 5.49 |
| P42 | (13/10/2026) **T2 — preparação técnica do primeiro envio real:** Worker temporário `sino-servico-codigos-t2` (máximo de 7 dias, excluído ao encerrar) com token exclusivo (`TOKEN_ACESSO`, barreira adicional à lista de destinatários; não incorporado ao app, só no ambiente da cópia isolada); remetente `Sino <nao-responda@envios.appsino.com.br>` e Reply-To `sino.lembrete.contas@gmail.com`, obrigatórios e sem valor padrão; rodapé "Esta é uma mensagem automática do Sino. Precisa de ajuda? Entre em contato: sino.lembrete.contas@gmail.com"; Workers Logs e Traces desligados, com p99 de CPU e erros 1102 consultados sem ligá-los (inconclusivo se não disponível); campo `reply_to` conforme a documentação da Resend | 5.49 |
| P41 | (13/10/2026) **Versão de 13/10/2026 dos Termos e da Política**, relevante nos dois (muda compartilhamento com provedores, retenção, localização e transferência internacional; identifica quem opera o serviço): texto consolidado com quatro ajustes e dois refinamentos aprovados pela autora (12/10/2026); descreve o serviço real em fase restrita sem afirmar que o envio real está ativo; usuários existentes aceitam a nova versão no próximo login; versões de 04/10 e 06/10 preservadas em `docs/legal/`. Regras de operação (fora dos textos): não usar links públicos de e-mails nem recursos de IA da Resend com mensagens do Sino. Revisão jurídica pendente (papéis dos agentes de tratamento, pedidos dos titulares, transferência internacional) | 5.53 |
| P39 | (07/10/2026) **E3 — restrição de destinatários:** lista de resumos HMAC em segredo por ambiente, até 50 únicos; ausente, vazia ou inválida = 503; contrato v1.1 com `403 destinatario_nao_permitido` só no cadastro e na alteração (pedido, reenvio e validação), com a mensagem "O envio de códigos está restrito nesta fase do Sino."; recuperação neutra; conferência também na validação; ferramenta local sem mostrar e-mails, segredos ou resumos; restrição também no desenvolvimento e na demonstração, com três endereços fictícios (`pessoa1@demonstracao.invalid` a `pessoa3@…`) e envio só simulado. Limites aceitos: sem revogação instantânea (autorizações emitidas valem até o `exp`; execuções em andamento usam a configuração inicial); invalidação permanente só com validação durante a remoção; pedido recusado sem gravação pode ser aceito com a mesma chave depois da inclusão; recuperação sem envio nunca reativada. Sino 6.2 como versão candidata da E3, separada da publicação do serviço. Nenhum destinatário real autorizado | 5.49 |
| P38 | (06/10/2026) **Versão de 06/10/2026 dos Termos e da Política**, relevante (introduz registros de dados antes não descritos): corrige as afirmações sobre versionamento e descreve os registros de aceite e de ciência, a finalidade, a exclusão e a permanência em backups; usuários existentes aceitam a nova versão no próximo login, sem versão atribuída ao aceite original; textos de 04/10 preservados em `docs/legal/` | 5.53 |
| P37 | (06/10/2026) **E2 — versões e aceite:** textos atuais = primeira versão registrada (mesma data e conteúdo); quem aceitou antes do versionamento não recebe versão atribuída nem precisa aceitar de novo por esta mudança técnica; novo aceite obrigatório só com as mudanças relevantes do envio real; textos históricos em `docs/legal/` | 5.53 |
| P36 | (06/10/2026) **Licença: MIT + Commons Clause v1.0**, textos oficiais sem alteração, para usar um texto pronto. Substitui a P35 (caminho A e licença própria, mantidos só no histórico). A autora aceita as permissões de modificação e redistribuição gratuita da MIT, sujeitas à Commons Clause, e o alcance da restrição sobre produtos e serviços pagos. Alcance: código, documentos e imagens da autora; terceiros com as próprias licenças; histórico MIT até `a8302c2` preservado; não é open source | 2.5 |
| P35 | ~~(06/10/2026) **Licença, bloco 2 — caminho A:** uso pessoal, acadêmico e interno em empresas, estudo, compilação e modificação para uso próprio permitidos (compilar para si sem comprar a distribuição oficial é aceito); redistribuir cópias, distribuir versões modificadas e publicar em lojas exigem autorização prévia e por escrito, mesmo sem cobrança; comercialização por terceiros exige autorização; código público; licença própria separada das condições da distribuição oficial. Serviços pagos de suporte, instalação, consultoria e aulas pendentes~~ (substituída pela P36) | 2.5 |
| P34 | (06/10/2026) **Licença, bloco 1 — opção 1A:** uso livre (pessoal, acadêmico e em empresas, sem autorização individual, conforme a distribuição oficial gratuita ou paga) e estudo do código permitidos; proibido a terceiros vender, revender ou comercializar o aplicativo ou versões derivadas sem autorização; a autora preserva a cobrança pela distribuição oficial. Texto não escolhido (T1 ou T2); modificação e redistribuição gratuita no bloco 2 | 2.5 |
| P33 | (06/10/2026) **Organização da v7.0 em entregas** (substitui as ordens de prioridade anteriores, inclusive P32): a ERS v7.0 é o planejamento geral; cada entrega é publicada separadamente como versão do aplicativo. Prioridades: 1 licença; 2 envio real de e-mails (M12 técnica e M8, em ambiente restrito); 3 UX, uma entrega por melhoria; 4 disponibilização (M14) com piloto restrito; 5 comprovantes, Faturas (candidata) e pendências. Critérios distintos para entrega publicada, escopo completo e liberação para terceiros | 2, 11, 15 |
| P32 | ~~(06/10/2026) **Nova ordem:** primeiro a licença (M9 reaberta; decisão antes do próximo push), depois as melhorias simples de UX, uma por entrega, e depois o envio real de e-mails (M12 técnica e M8). Registro histórico da MIT preservado~~ (substituída pela P33) | 2.2, 15 |
| P31 | (06/10/2026) **Migrações separadas por entrega:** v9 só para versionamento e aceites (M12); comprovantes (M10) e Faturas (M13, se aprovada) em migrações posteriores. **Entregas incrementais**, um requisito por vez, cada uma com testes necessários, validação quando aplicável, documentação, commit e publicação no GitHub sem force; prioridade para a M8, que depende da M12 técnica (5.49). *A parte das migrações continua valendo; a ordem de prioridades foi substituída pela P33* | 9.1, 15 |
| P30 | A M8 faz parte da conclusão em uso restrito: sem o serviço publicado e validado com os destinatários autorizados, as melhorias locais são uma entrega parcial e a v7.0 não é declarada concluída; a abertura a terceiros continua separada e condicionada à revisão jurídica | 2.3, 11 *Com a P33, "conclusão" passa a ser "escopo completo" (11.2); cada entrega publicada tem situação própria (15.3).* |

## 13.2 Propostas técnicas sujeitas a revisão na implementação

| ID | Proposta |
|---|---|
| T6 | ~~Migração v9 única~~ (substituída por P31): cada migração (v9 aceites; v10 comprovantes e remoções pendentes) em transação única, com backup do banco antes. *Numeração atualizada em 9.1 (30/10/2026 e 08/11/2026): v10 pagamentos parciais, v11 Sino 6.12, v12 comprovantes e remoções pendentes* |
| T7 | Comprovantes em arquivos com nome aleatório fora do banco, processados com biblioteca de imagens (Pillow) de versão fixada, fora da linha da interface |
| T8 | Pacote de backup: formato versionado, chave derivada por scrypt, AES-256-GCM em blocos autenticados com marca de fim. **Não é um formato aprovado como seguro:** na implementação, comparar com formatos e ferramentas de criptografia estabelecidos antes de criar um formato próprio, e submeter a escolha a revisão |
| T9 | Bloqueio compartilhado app/ferramenta por trava do sistema operacional; diferenças entre Linux e Windows testadas |
| T10 | Restrição de destinatários comparada por HMAC no serviço, com evolução do contrato (novo código de erro e testes de conformidade). *Concluída na E3 (contrato v1.1), publicada com a Sino 6.2; naquela data, o serviço continuava sem deploy. Atualização (16/10/2026): serviço implantado em produção restrita em 15/10/2026 (E4), com a lista de destinatários restrita aos endereços autorizados da autora.* |
| T11 | Calendário: idioma da página (pt-BR) e cor do número de hoje dependente do estado; pares de cores do calendário em `test_cores` |
| T12 | Rótulos do comparativo como controles focáveis; contorno das colunas entre 1 e 1,5 px |
| T13 | Linha de conta empilhada abaixo de uma largura medida na implementação; testes em três larguras |
| T14 | Seletor de mês como controle de botão (focável), com `Semantics` para o nome acessível |

## 13.3 Itens adiados (fora do escopo completo da v7.0)

* Notificações (backlog, sem implementação aprovada).
* Lançamento mobile (só avaliado na M14, sem compromisso).
* M13 — Faturas, enquanto for candidata.
* Comprovantes em PDF; contorno nas fatias da rosca; ideias deixadas fora da M1.

## 13.4 Pendências

* **M9 (licença):** escolhida (P36): MIT + Commons Clause. ~~Alterações preparadas, ainda não commitadas nem publicadas.~~ *Atualização (16/10/2026):* aplicada e publicada na E1, concluída em 06/10/2026 (commit `58b4382`). Pendentes: revisão jurídica e avaliação de registro no INPI (sem gasto autorizado).
* **M8 (envio real):** em andamento (E4; T2 encerrado em 14/10/2026; produção restrita implantada e validada em 15/10/2026, ver a atualização no fim deste item; ver propostas, "E4 — preparação", "continuação" e "E4 — T2: execução e testes reais"). Fatos: `appsino.com.br` registrado pela autora (R$ 40, até 07/10/2027; gasto assumido por ela); `envios.appsino.com.br` **verificado** na Resend (08/10/2026; TLS obrigatório "Aplicado"); conta na Cloudflare criada (sem projetos; `carinnebatista11.workers.dev`); DNS permanece no Registro.br. Aprovados em 08/10/2026: remetente `Sino <nao-responda@envios.appsino.com.br>`; Reply-To e contato de suporte e de dados pessoais `sino.lembrete.contas@gmail.com` (acompanhado por Carinne); textos atuais dos e-mails com o contato de ajuda (em 13/10/2026, P42, a frase "não é necessário respondê-la" foi substituída por "Esta é uma mensagem automática do Sino. Precisa de ajuda? Entre em contato: sino.lembrete.contas@gmail.com"). P40 (08/10/2026): ambiente remoto de testes separado aprovado (envio fictício, token, máximo de 7 dias após o deploy; IP da autora tratado pela Cloudflare, com ciência dela; `carinnebatista11.workers.dev` mantido); implementado, validado e revisado localmente (T0). **T1 encerrado** (12/10/2026): ambiente remoto de testes implantado em 08/10/2026, sem Resend; casos aprovados, com o caso 8 (CPU) só parcialmente validado; Worker excluído pela autora no painel (ver propostas, "T1 — encerramento"). Rastreamento de abertura e cliques na Resend conferido visualmente pela autora em 12/10/2026 (seção "Enable tracking metrics" só com "Configure", sem subdomínio de rastreamento; TLS "Enforced"); de novo em 13/10/2026, antes do primeiro envio real (sem configuração ativa; TLS "Enforced"; relato da autora, recuperado do histórico das conversas em 14/10/2026, sem captura técnica); e de novo em 13/10/2026, depois dos testes (só "Configure"; TLS "Enforced"); fontes públicas oficiais da Resend e da Cloudflare reconferidas em 14/10/2026, sem divergência com a Política (confirmadas ou parcialmente confirmadas; limitações e revisão jurídica pendente registradas nas propostas); passo 4 do T2 cumprido com ressalvas. **Textos dos Termos e da Política preparados para o T2** (versão de 13/10/2026, relevante, P41; publicados no repositório em 13/10/2026, commit 65a6b9d). **T2 preparado no código** (P42, 13/10/2026): Reply-To, rodapé com contato, remetente e Reply-To obrigatórios sem valor padrão, entrada `src/t2.ts` com token exclusivo, configuração `wrangler.t2.jsonc` e ferramentas `t2_segredos.py` e `t2_app.py`, com auditoria de segurança e correções (ver propostas, "E4 — T2: preparação técnica"). Código do T2 publicado em 13/10/2026 (00b45da). **T2 implantado em 13/10/2026** (Worker temporário, um destinatário autorizado): quatro e-mails reais entregues (Delivered na Resend); aprovados: cadastro, recuperação, código incorreto, restrição fora da lista e recuperação neutra para endereço sem conta; reenvio aprovado (liberação após 60 s e código novo aceito); **testes de 14/10/2026** (cópia isolada reaberta às 12h01, depois do reinício do computador; quatro envios, **oito no T2**): invalidação do código antigo depois do reenvio **aprovada**, esgotamento das 5 tentativas com recusa posterior do código verdadeiro **aprovado**, conteúdo dos e-mails **aprovado** por conferência visual (Reply-To igual à configuração), expiração **aprovada em parte** (recusa local do app, sem chamada ao Worker; expiração no serviço coberta pelos testes automáticos, não validada diretamente no T2); alteração de e-mail **fora do T2** por decisão da autora (cobertura automatizada e validação da E3); oito envios Delivered no painel da Resend (conferência visual da autora); passo 11 do T2 cumprido com ressalvas; métricas finais da Cloudflare (14/10/2026, janela "Last 24 hours", agregadas): 24 invocações, 92 subrequisições, 0 erros agregados, CPU P50 de 9,72 ms e P90/P99/P99,9 de 21,01 ms, oito respostas 2xx de `api.resend.com` — sem auditoria individual de requisições e sem valor de validação de produção; **T2 encerrado em 14/10/2026** (passo 12): cópia isolada auditada e removida, Worker `sino-servico-codigos-t2` excluído (sem Durable Objects listados) e chave `sino-t2-temporario` excluída na Resend (conferências visuais da autora), segredos locais removidos com validação prévia, logout do Wrangler e 14 registros locais do Wrangler removidos; `envios.appsino.com.br` e o DMARC `p=none` mantidos; `_dmarc.appsino.com.br` ausente (o domínio principal **não** está protegido por `p=reject`; causa desconhecida, investigação pendente); banco real e cinco backups iguais à ref7; `_dmarc.envios.appsino.com.br` publicado com `p=none` (o antigo `_dmarc.appsino.com.br` `p=reject` não existe na zona atual); primeiro DMARC FAIL inconclusivo, segundo PASS; caso 8 (CPU) com critério original não atendido e critério operacional revisado atendido na amostra (P43). Detalhes em propostas, "E4 — T2: execução e testes reais" e "E4 — avaliação dos critérios". E4 **não concluída** naquele momento (situação de 14/10/2026; ver as atualizações de 15/10/2026 no fim deste item): faltavam a produção restrita (serviço definitivo publicado e validado) e a configuração da versão do app; nenhum deploy definitivo; infraestrutura **não validada para produção** (revisão de segurança, política DMARC e pendências legais em aberto). **Nenhuma outra contratação ou cobrança autorizada; envio real só no T2 restrito (um destinatário autorizado); nenhum envio a terceiros.** Produção restrita (14 e 15/10/2026): decisões 1 a 6 aprovadas (5: Workers Secrets, KID exclusivo `prod-1`, cópias de recuperação da `CHAVE_HMAC` e da semente Ed25519, `.env` protegido; 6: observabilidade desligada, métricas agregadas, `wrangler tail` só em incidente autorizado), com 5 e 6 implementadas localmente em 15/10/2026 (sem commit nem deploy); decisões 1 a 4 (`workers.dev` com subdomínio neutro, sem DNS; Workers Free e Resend Free, sem plano pago; proteções atuais contra abuso mantidas na produção restrita, com risco residual aceito e proteção adicional por dispositivo a reavaliar antes da disponibilização a terceiros; investigar a CPU antes do deploy); decisões 7 a 9 e lançamento da versão do app **pendentes**; otimização O1 publicada no GitHub, sem implantação na Cloudflare (`981d1e8`: assinatura Ed25519 nativa, pacotes cerca de 46% menores no dry-run local; serviço 254/254, app 1034/1034); teste de carga local intermitente (1 de 3 antes e depois da O1, causa não comprovada); P43 pendente de medição real. Detalhes em propostas, "E4 — produção restrita: planejamento, decisões e otimização O1". Pendentes também: DMARC, M8-A, M8-F e M12. **Atualização (15/10/2026, à noite): produção restrita implantada e validada** — Worker `sino-servico-codigos` em `https://sino-servico-codigos.appsino.workers.dev` (Workers Free e Resend Free; dois destinatários autorizados da autora; segredos novos nos Workers Secrets, KID `prod-1`; deploy feito pela autora); app configurado para ela (commit B `db00f44`, publicado; app 1070/1070 com bloqueio de rede); teste de fumaça fora da lista com HTTP 403 e sem envio; primeiro cadastro definitivo da autora no banco principal (ref8); CT138 cumprido (alteração de e-mail fora da lista recusada, sem envio); decisão 8 cumprida (expiração recusada pelo próprio serviço: 201, 422 e 410); 2 envios Delivered na Resend; P43 com critério original **não atendido** e risco aceito só para a produção restrita. Ainda em 15/10/2026: **limpeza de segurança concluída** (cópia de recuperação criptografada confirmada, com cópia externa; segredos locais removidos; `wrangler logout`; registros locais do Wrangler removidos) e **decisão 9 atendida para a produção restrita** (`_dmarc.appsino.com.br` restaurado com `p=reject`; `envios` mantido com `p=none`). Continuam pendentes: lançamento formal da versão do app (15.2) (*pendente em 15/10/2026; cumprido em 16/10/2026 com o registro da Sino 6.3*); reavaliações antes de terceiros (limites, CPU/P43, abuso, observabilidade, DMARC de `envios` com `quarantine` ou `reject` e relatórios); M8-A, M8-F e M12. **M8 não concluída**; o Sino **não** está liberado ao público. **E4 encerrada formalmente pela autora em 15/10/2026** (produção restrita concluída e validada; P43 não atendida, com risco aceito só para a produção restrita). Pendências futuras da M8: reavaliação de desempenho e da P43; limites, cotas e proteção contra abuso; observabilidade e alertas; planos pagos, recursos e custos (M8-A; contratação **não aprovada**, só possibilidade futura); retenção dos provedores (M8-F); revisão jurídica (M12); DMARC do subdomínio de envio; ampliação segura dos destinatários; ~~lançamento formal da versão do app (15.2)~~ (cumprido em 16/10/2026: código da E4 registrado como **Sino 6.3**, 15.2 e 15.3).
* **M12:** ~~redação dos novos textos dos Termos e da Política~~ *Atualização (16/10/2026):* textos das versões de 06/10/2026 (P38) e de 13/10/2026 (P41, envio real em fase restrita) publicados, com novo aceite. Pendentes: contratação e realização da revisão jurídica; textos para os comprovantes (M10), a redigir e aprovar antes de habilitar essa funcionalidade (5.50, 5.53).
* **M14 (disponibilização):** todas as decisões da avaliação (seção 15.1, E13). *Atualização (24/10/2026):* E13 **suspensa temporariamente** por decisão da autora; aprovadas D1 (APK Android pessoal como experimento separado do piloto), D2 (consultas de leitura às fontes oficiais) e D3 (ambiente local isolado no Ubuntu, só para planejamento); D5 e as demais decisões técnicas e as decisões do piloto continuam pendentes. Diagnósticos, riscos e roteiro de retomada em [E13_M14_continuidade.md](E13_M14_continuidade.md).
* **RNF03 e RNF06 (24/10/2026):** medidos de novo na Sino 6.9, agora também na janela real, com bancos fictícios de 1.000 contas ([desempenho-v6.md](desempenho-v6.md), atualização de 24/10/2026). Atendidos na camada Python e, na janela real, no cenário distribuído (todas as ações abaixo de 0,6 s). **Não atendidos na janela real no pior caso** de 1.000 contas num único mês: entrar e voltar ao mês cheio levam de 2,1 a 2,5 s antes do desenho da tela. As soluções possíveis (paginação ou "Mostrar mais", que muda o RF05; lista com montagem só das linhas visíveis; linhas mais simples) dependem de decisão da autora; nada foi alterado.
* **M10:** revisão da escolha criptográfica (T8); trava de arquivos em Linux e Windows (T9).
* **Pagamentos parciais (Sino 6.10, 30/10/2026):** (a) data de pagamento de conta legada sem acesso direto pela interface — A1/A2/A3 mantidas adiadas pela autora em 30/10/2026 (D8-C; 5.54); (b) validação manual **parcial**: aprovados pela autora só A2 (resumo e edição de conta com pagamento parcial), R1 (aviso I3) e A5 (recusa de valor abaixo do pago); as demais telas, temas, larguras, teclado e foco ficaram em testes automáticos e capturas; (c) **leitor de tela (Orca) não executado** (retirado do escopo pela autora; acessibilidade da 6.10 **não** declarada validada); (d) RNF06 no pior caso de 1.000 contas num único mês continua não atendido na janela real (cerca de 2,15 s; [desempenho-v6.md](desempenho-v6.md), atualização de 30/10/2026); (e) `tests/medir_desempenho.py` incompatível com a v10 ("marcar/desmarcar como paga" falha, porque desmarcar uma quitação registrada passou a ser estorno) — ferramenta fora da suíte, não alterada; (f) limitação de ordenação das ocorrências movidas com "Somente este mês" (5.54, anterior à 6.10); (g) a Política de Privacidade (13/10/2026) não menciona os registros de pagamentos individuais e estornos. *Atualização (30/10/2026, D8-A, P45):* ~~classificação a decidir~~ **resolvida**: nova **versão de 30/10/2026 da Política**, classificada pela autora como **relevante** (itens 2, 3, 6, 8 e 10), com novo aceite no próximo login pelo mecanismo existente; Termos inalterados (13/10/2026). Revisão jurídica continua pendente. (h) `docs/banco-de-dados/Modelagem_Banco_de_Dados_v2.md` é histórico (anterior à v5) e não descreve as estruturas v5 a v10; marcado como documento histórico em 30/10/2026 (D8-B); o schema vigente está em 9.1 e 9.2.
* **Nova conta (Sino 6.11, 02/11/2026):** (a) limitações visuais conhecidas, herdadas da 6.10, sem correção prevista: em 320 px, o botão Cancelar do rodapé pode quebrar em duas linhas e as ações do diálogo podem ficar empilhadas, sem sobreposição; em 320 e 360 px, os campos Mês e Ano do diálogo podem mostrar o texto cortado (o mesmo ocorre no rodapé e no diálogo "Transformar em recorrente" de Editar); (b) AT-SPI e leitor de tela (Orca) não testados; (c) ~~validação manual da autora feita no protótipo (versão 3), não no código integrado, que foi verificado por testes e capturas.~~ *Atualização (02/11/2026):* resolvida — depois do protótipo (versão 3), a autora avaliou e aprovou a versão integrada da 6.11, inclusive a quebra de linha do resumo da Recorrência em 320 px.
* **Sino 6.12 (08/11/2026, ~~preparada para integração, não publicada~~ publicada em 10/11/2026):** pendências abertas, **sem correção nesta versão**; a lista completa e a classificação estão no anexo [sino-6.12-regras.md](sino-6.12-regras.md), seção 14.
  * **Melhorias para a 6.13** (sem obrigação de implementar cada uma):
    * (a) D7: preservar o valor informado por abrangência coletiva diante de conversões posteriores (R5 → R3);
    * (b) D8: frase "receberão este valor" visível com o R4-A bloqueando;
    * (c) "Valor pendente" quebrando e desalinhado em Início;
    * (d) responsividade em 320 px (Ajustes, Nova conta, filtros, Gráfico, Início);
    * (e) padronização dos botões indisponíveis (cinza e desabilitado);
    * (f) P1, foco ao fechar "Configurar recorrência";
    * (g) P2, diálogo de pagamento parcial numa pendente.
  * **Exigem análise ou decisão:**
    * (h) duas contas no mesmo mês depois de encerrar e transformar (igual na 6.11);
    * (i) nome vazio e valor negativo recusados só no formulário (igual na 6.11);
    * (j) o Enter não envia o login (igual na 6.11);
    * (k) categoria "Cartão de crédito" sem lixeira, sem diagnóstico; *Atualização (28/11/2026, Sino 6.14, versão candidata):* "Cartão de crédito" passa a ser categoria padrão protegida, sem edição nem exclusão, por regra (D03, 5.57);
    * (l) leitor de tela não testado;
    * (m) comentário de `preparar_banco` ainda citando a v10.
* **Sino 6.13 (12/11/2026, publicada):** pendências abertas, **sem correção nesta versão**; a lista completa está no anexo [sino-6.13.md](sino-6.13.md), seção 7:
  * (a) margem de 24 px depois do login em todas as telas (no Flet 0.86, `page.padding = 0` não chega ao cliente depois do login; os layouts novos a descontam);
  * (b) rótulos "R$ 0,00" dos meses vazios sobrepostos na Evolução do Gráfico em 320 px (anterior à 6.13);
  * (c) filtros de Ver status sem foco pelo teclado;
  * (d) contraste do emoji de Animais (🐾 sobre `#FBC02D`), dependente da fonte de emoji local; reavaliar se ainda for pertinente;
  * (e) o texto da Superconta na Nova conta fala em "próxima versão", o que não corresponde à situação da F1; *Atualização (28/11/2026, Sino 6.14, versão candidata):* **obsoleta**. A Superconta está implementada, e o texto não é mais exibido (5.57);
  * (f) comentários do código ainda citando "Protótipo 6.13";
  * as pendências da 6.12 acima, inclusive D7 e D8, continuam abertas. No item (d) da 6.12, a 6.13 corrigiu e conferiu por capturas as quebras de Início, Categorias e Gráfico em 320 e 380 px; Ajustes e os filtros de Ver status não foram tratados;
  * leitor de tela (Orca, AT-SPI) não testado.
* **Sino 6.13.1 (12/11/2026, publicada):** recuperou as 52 ocorrências da suíte e restaurou a verificação de legibilidade; **não** corrigiu nenhuma das pendências (a)–(f) acima nem as da 6.12, que continuam abertas. Leitor de tela, AT-SPI e foco pelo teclado real continuam não testados ([sino-6.13.1.md](sino-6.13.1.md), seção 7).
* **Sino 6.14 (28/11/2026, ~~versão candidata, não publicada~~ publicada em 28/11/2026):** pendências abertas, **sem correção nesta versão** (D9). A lista completa está no anexo [sino-6.14.md](sino-6.14.md), seção 10.
  * **Da F1:**
    * C4: dica do pagamento parcial cortada;
    * C5: "Pagar total da fatura" em duas linhas em 380 px ou menos;
    * C6: "Excluir" dos Detalhes cortado em 320 e 360 px;
    * C7: selo ✓ sobre "Recorrente mensal" em 768 px;
    * O-1 a O-5: textos e prévias;
    * revisão da D5 (exclusão individual em fatura com pagamentos);
    * `definir_nao_detalhado` sem uso;
    * navegação completa só por teclado não validada;
    * superconta de contas pagas;
    * M04: competência de Início preservada depois de criar uma conta;
    * M05: linhas de conta entre 418 e 453 px.
  * **Do Gráfico:** posição estimada da dica das fatias com nomes de três linhas. Componentes sem uso anteriores ao refinamento, mantidos de propósito.
  * ~~**Documentação:** `docs/paleta_sino.html` ainda mostra 30 cores.~~ *Resolvida (28/11/2026):* a página mostra as 32 cores na ordem do código, e a da v6.0 fica preservada em `docs/paleta_sino_v6.0.html`.
  * **Acessibilidade:** leitor de tela, AT-SPI e foco pelo teclado real não testados nas telas novas.
  * **Etapas da implantação:** a validação final, a migração real do banco pessoal, a implantação, a publicação e o encerramento (I4 a I7) dependem de autorização da autora. *Atualização (28/11/2026):* I4, I5 e I6 concluídas. Falta só o encerramento formal (I7).
  * As pendências da 6.13 e da 6.12 acima continuam abertas, salvo as atualizações datadas de 28/11/2026.
* **Sino 6.16 (29/12/2026, versão candidata, não publicada):** limitações no anexo [sino-6.16.md](sino-6.16.md), seção 9. A publicação depende de autorização da autora.
* **M13 (Faturas):** conflito C1–C4 e decisões G1–G7 abertos; inclusão no escopo a aprovar. *Atualização (28/11/2026):* as Supercontas da Sino 6.14 (5.57) fazem o agrupamento de compras com regras próprias (D1–D7 e D01–D10). A M13 continua candidata, e a sua conclusão ou o seu encerramento dependem de decisão da autora.
* ~~**L1:** limpeza das contas antigas de teste.~~ Resolvida em 06/10/2026 pela reinicialização do banco da instalação principal (backup de recuperação e ref6).

---

# 14. Fora dos Requisitos Funcionais

## 14.1 Banco de ideias (não aprovado para a v7.0)

Os itens da seção 14.1 da v6.0, mais: comprovantes em PDF; contorno nas fatias da rosca; forma de gravação do e-mail (normalizado ou em duas colunas); e-mails internacionais; ponto obrigatório no domínio do e-mail.

---

# 15. Plano de Implementação [v7 altera, P33 de 06/10/2026]

Esta organização **substitui as ordens de prioridade anteriores** (P32 e a ordem da P31). As migrações separadas da P31 continuam valendo (9.1).

**Cada entrega passa por:**

* implementação e testes necessários, sem repetir os já aprovados sem motivo;
* validação, quando aplicável;
* documentação;
* commit e publicação no GitHub, **sem force**.

Uma entrega só começa com a autorização da autora. Uma entrega que só registra decisões (sem código) atualiza a ERS e é publicada junto da próxima entrega com código, ou sozinha, se a autora preferir.

## 15.1 Entregas

| Entrega | Prioridade | Conteúdo | Depende de | Migração |
|---|---|---|---|---|
| **E1** | 1 — Licença | M9: decidir em blocos; aplicar o `LICENSE` escolhido, o aviso dos documentos e materiais, o registro do marco e das versões publicadas sob MIT, o README e as notas da versão. **Antes do próximo push** | Decisões da autora; revisão jurídica conforme o bloco correspondente | — |
| **E2** | 2 — E-mail | M12 técnica: versão nos Termos e na Política ("Versão de dd/mm/aaaa"), histórico dos textos no repositório, registro do aceite por versão, tela de novo aceite (relevante) e aviso (menor) | — | **v9** (aceites) |
| **E3** | 2 — E-mail | Restrição técnica de destinatários no serviço (T10), evolução do contrato (novo código de erro, testes de conformidade) e mensagem do app. **Sem publicar o serviço** | — | — |
| **E4** | 2 — E-mail | Envio real em ambiente restrito: escolha do provedor (Resend ou outro) e da alternativa de envio; domínio e remetente, ou a alternativa sem domínio, se aprovada; responsável e contato; textos atualizados (provedores, retenção real, responsável, contato) com novo aceite; segredos e configuração; publicação do ambiente de teste, medição de CPU e validação; produção restrita; configuração da versão do app; validação (CT138, entrega real, expiração, tentativas, reenvio, neutralidade da recuperação) | E2, E3; pendências da M8 (13.4); sem contratação nem cobrança | — |
| **E5** | 3 — UX | M5: contador do nome oculto, mantendo o limite | — | — |
| **E6** | 3 — UX | M4: descrição de até 1.000 caracteres (campo de 2 a 8 linhas) | — | — |
| **E7** | 3 — UX | M2: mensagem para usuário sem contas | — | — |
| **E8** | 3 — UX | M6: calendário em português e contraste do dia atual | — | — |
| **E9** | 3 — UX | M1: espaços e invisíveis no e-mail; orientações e regras das senhas | — (toca os mesmos fluxos de Login e Cadastro que E3 e E4, por isso vem depois delas) | — |
| **E10** | 3 — UX | M11: nomes e ações legíveis em janelas estreitas | — | — |
| **E11** | 3 — UX | M3: seletor de mês e ano | E7 recomendada antes (mesma área de Início) | — |
| **E12** | 3 — UX | M7: comparativo por categoria em colunas | E10 recomendada antes (larguras e quebras de texto) | — |
| **E13** | 4 — Disponibilização | M14: avaliação de desktop e/ou mobile e decisões (ver propostas, M14). Resultado: plano do piloto restrito. Entrega de decisões | E4 recomendada (o piloto depende do e-mail real) | — |
| **E14** | 4 — Disponibilização | Preparação do piloto conforme as decisões da E13: empacotamento, instalação, atualização, preservação dos dados, backup e recuperação, avisos de terceiros, suporte. Pode virar várias entregas | E13 | — |
| **E15** | 4 — Disponibilização | **Piloto restrito** com pessoas convidadas (11.3) | E14; condições de 11.3 | — |
| **E16** | 5 — Maiores | M10, parte 1: armazenamento, consistência, processamento seguro das imagens, telas, regras de séries e exclusões. **Sem habilitar** | E2 | ~~**v10**~~ ~~**v12**~~ ~~**v14**~~ **v15** (comprovantes e remoções pendentes; 9.1, atualizações de 30/10, 08/11, 28/11 e 29/12/2026) |
| **E17** | 5 — Maiores | M10, parte 2: ferramenta de manutenção (bloqueio compartilhado, pacote criptografado, restauração segura) | E16; revisão de T8 e T9 | — |
| **E18** | 5 — Maiores | M10, parte 3: habilitar comprovantes | E16, E17; textos atualizados e novo aceite (5.53) | — |
| **F1** | 5 — Maiores | M13: fechar as regras de Faturas (C1–C4, depois G1–G7 em blocos menores) e decidir a inclusão. Entrega de decisões; as entregas de implementação só são definidas depois da aprovação | Decisão da autora | Própria, se aprovada |

* **Ordem da prioridade 3:** sugerida pela complexidade e pelas dependências, das mais simples para as mais complexas. A autora pode reordenar.
* **Antecipação:** se a avaliação da E13 concluir que o piloto precisa do pacote de backup completo, a E17 pode ser antecipada (depois da E16).
* **Liberação mais ampla:** só com as condições de 11.3, depois da E15.
* *Atualização (30/10/2026):* os **pagamentos parciais** (5.54) não são uma entrega desta tabela: viram a **Sino 6.10** por decisão da autora (P44), com migração v10 (9.2). A E16 passa a usar a v11 (9.1).
* *Atualização (08/11/2026):* os **tipos de conta, parcelamentos e valores variáveis** (5.55) também ficam fora desta tabela. Viram a **Sino 6.12**, com a migração v11 (9.3), e a E16 passa a usar a **v12** (9.1).
* *Atualização (02/11/2026):* a **nova tela Nova conta** também não é uma entrega desta tabela: é a **Sino 6.11** (P46), sem migração.
* *Atualização (28/11/2026):*
  * a **F1** foi implementada como as **Supercontas** (Em crédito e À vista, 5.57), com regras próprias aprovadas pela autora, em vez das decisões de Faturas previstas nesta tabela;
  * viram a **Sino 6.14** (~~versão candidata, não publicada~~ publicada em 28/11/2026), com as migrações **v12** e **v13** (9.4);
  * a E16 passa a usar a **v14** (9.1). A coluna "Migração" da E16 fica como registro histórico (~~v10~~ ~~v12~~ → v14).
* *Atualização (29/12/2026):* o **fechamento das faturas** (5.59) também fica fora desta tabela: é a **Sino 6.16**, versão candidata, com a migração **v14** (9.5). A E16 passa a usar a **v15** (9.1).

## 15.2 Versões

* **Documento:** a ERS continua como **v7.0** (planejamento geral); cada revisão é registrada por data no histórico.
* **Aplicativo:** na revisão de 06/10/2026, a última versão publicada era a **Sino 6.0**. *Atualização (16/10/2026):* versões publicadas até agora:
  * **Sino 6.0** — 04/10/2026 (ERS v6.0, concluída para portfólio e demonstração local);
  * **Sino 6.1** — E2, 06/10/2026;
  * **Sino 6.2** — E3, 07/10/2026;
  * **Sino 6.3** — E4, registro formal em 16/10/2026. Corresponde ao código da E4 já publicado no GitHub, até o commit `db00f44`; a E4 foi encerrada operacionalmente em 15/10/2026, com ressalvas (15.3). O registro **não** é uma nova implantação, **não** abre o Sino ao público e **não** amplia os destinatários do serviço de códigos. Registro publicado no GitHub em 16/10/2026 (`a57d73f`).
  * **Sino 6.4** — E5 (M5, contador do nome do usuário oculto), implementada e validada em 16/10/2026. Na data deste registro, o commit e a publicação no GitHub estavam pendentes (15.3). *Atualização (16/10/2026):* publicada no GitHub no commit `c2961587d7f7868efcb7b58ade1e7f73cf8178b3`.
  * **Sino 6.5** — E6 (M4, descrição de até 1000 caracteres percebidos), implementada e validada em 16/10/2026. Na data deste registro, o commit e a publicação no GitHub estavam pendentes (15.3). *Atualização (16/10/2026):* publicada no GitHub no commit `3fc862b9fae5bd8fa787553b1d7f55dc41113e1c`.
  * **Sino 6.6** — E7 (M2, orientação para o usuário sem contas), implementada e validada em 16/10/2026. Na data deste registro, o commit e a publicação no GitHub estavam pendentes (15.3). *Atualização (16/10/2026):* publicada no GitHub no commit `de06c4eaa2990cfb34a94d55da62a73d896f4e00`.
  * **Sino 6.7** — E8 (M6, calendários) e E11 (M3, seletor de mês e ano), validadas e publicada no GitHub em 16/10/2026, no commit `feat: release Sino 6.7 calendars and month selector` (identificador no histórico do Git), numa publicação conjunta (validação manual 24/24; 1146 testes automatizados aprovados). *Registro anterior, preservado:* (prevista) implementadas em 16/10/2026 para publicação conjunta. ~~Validação manual parcial~~ *Atualização (16/10/2026):* validação manual concluída, 24/24 testes aprovados (15.3). Na data deste registro, o commit e a publicação no GitHub estavam pendentes.
  * **Sino 6.8** — E9 (M1, espaços e invisíveis no e-mail e nas senhas) e E10 (M11, linhas de conta em janelas estreitas), implementadas, validadas e **publicada no GitHub em 16/10/2026**, no commit `cc2395c24d9435e8ca1ea511ffab73abf5a0f13a`, numa publicação conjunta (validação manual 15/15; 1188 testes automatizados aprovados). *Registro anterior, preservado:* ~~(aguardando publicação)~~ implementadas e validadas em 16/10/2026 para publicação conjunta (validação manual 15/15; 1188 testes automatizados aprovados). *Registro anterior, preservado:* (em preparação) implementadas em 16/10/2026 para publicação conjunta. Na data deste registro, ~~a validação manual,~~ o commit e a publicação no GitHub estavam pendentes (15.3). *Atualização (16/10/2026):* validação manual concluída, 15/15 testes aprovados (15.3); commit e publicação no GitHub continuam pendentes.
  * **Sino 6.9** — correção da E11 (M3) e E12 (M7), implementadas, validadas e **publicada no GitHub em 23/10/2026**, nos commits `1141d68b84b23e09a5a1dfd98217fe4120f3abd7` (E11) e `6e3241ce87c637fa911797989616fdf972ffc9b6` (E12), em commits separados (suíte completa 1264/1264 depois da A2; validação manual F9 concluída). *Registro anterior, preservado:* ~~**em preparação, não publicada**~~: correção da E11 (M3, seletor de mês e ano; decisão D4 da autora) e E12 (M7, gráfico de colunas), em commits separados. Na data deste registro (23/10/2026), a correção da E11 estava implementada e testada, sem commit (15.3); a implementação da E12 não tinha sido iniciada. Commit e publicação no GitHub pendentes. *Atualização (23/10/2026):* correção da E11 registrada em commit local (sem publicação); E12 implementada (alternativa A2) e validada manualmente (F9), **sem commit**; documentação (F10) atualizada nesta revisão; revisão final, commit da E12 e publicação (F11) pendentes. Sino 6.9 **não publicada**.
  * **Sino 6.9.1** — versão de **correção**, sem funcionalidade nova (RNF14, parcial): nomes acessíveis nos botões só de ícone (setas de mês, de ano e do Gráfico; grupos A a E, com a alternativa E2 nas ações das linhas de Início), e medição de RNF03/RNF06 na janela real. **Publicada no GitHub em 24/10/2026**, num único commit na `main` (identificador no histórico do Git), com **1.302 testes** automatizados aprovados, sem falhas nem erros. Sem etiqueta no Git (proposta técnica abaixo, não aplicada). Continuam registradas a limitação de RNF06 no pior caso (13.4) e as pendências de RNF14.
  * **Sino 6.10** — **pagamentos parciais** (5.54, P44), fora das entregas E1–E18, com a migração **v10** (9.2). Implementada na branch `integracao/sino-6.10` em etapas com pontos de controle locais (`checkpoint/6.10-etapa1` a `etapa6`, `etapa8` e `etapa8-complemento`); suíte completa **1.593/1.593** na Etapa 7B e **1.595/1.595** depois da nova versão da Política (P45); ensaios de migração e de desempenho aprovados com as ressalvas de 13.4; validação manual **parcial** (A2, R1/I3, A5). ~~Não publicada na data deste registro (30/10/2026)~~ **Publicada no GitHub em 30/10/2026**: integração levada à `main` por fast-forward, com a etiqueta anotada `sino-6.10` no commit que registra a publicação (identificador no histórico do Git). O banco pessoal **não** foi migrado na publicação (9.2).
  * **Sino 6.11** — **nova tela Nova conta** (8, P46), fora das entregas E1–E18, sem migração (banco v10). Implementada na branch `integracao/sino-6.11` em etapas: E1 cópia de recuperação do banco pessoal; E2 integração e testes; E3 validação técnica e correção do resumo da Recorrência em janelas estreitas; E4 esta documentação. Suíte completa **1.615/1.615**; 14 cenários de criação iguais aos da 6.10; validação visual de 320 a 1000 px nos dois temas. ~~Em preparação; não publicada na data deste registro (02/11/2026).~~ **Publicada no GitHub em 02/11/2026**: avaliação manual da versão integrada aprovada pela autora (E5); integração levada à `main` por fast-forward, com a etiqueta anotada `sino-6.11` no commit que registra a publicação (identificador no histórico do Git). Sem migração: o banco pessoal continua na versão 10. *Atualização (02/11/2026):* primeira execução da Sino 6.11 com o banco pessoal da autora **aprovada** (E5D): login, Início, navegação entre meses e a nova tela Nova conta confirmados por ela; o banco continuou na versão 10, íntegro, sem migração e sem alteração de registros financeiros (a única gravação da sessão foi a troca voluntária do tema, de Claro para Escuro, em Ajustes); backups e cópias de recuperação preservados. **Implantação encerrada.**
  * **Sino 6.12** — ~~*em preparação, não publicada (07/11/2026).*~~ **Publicada no GitHub em 10/11/2026** (ver "Situação" abaixo). Tipos de conta (Única, Parcelada, Recorrente mensal e anual), contas parceladas, recorrências de valor fixo e variável com conversão entre elas, migração **v11** e o novo limite da descrição (250, 5.45). Desenvolvida num ambiente experimental isolado (clone sem remoto, banco fictício). Regras e decisões detalhadas no registro desse ambiente; serão trazidas para esta ERS na integração. Validação manual da autora concluída nos cenários executados, sem cobrir todo o roteiro. Integração, publicação e migração do banco pessoal **não autorizadas** na data deste registro. **Planejamento:** a **Sino 6.13** trata interface, organização visual, responsividade, acessibilidade e padronização dos botões. Diretriz aprovada: uma ação indisponível por condição já conhecida fica cinza e desabilitada. A **Sino 6.14 (F1)** trata as Supercontas e as contas descendentes, com descrição prevista de até 250 caracteres. Nenhuma das duas foi iniciada. *Atualização (07/11/2026, encerramento experimental):* etapa funcional experimental **concluída**, com commit local e etiqueta `sino-6.12-experimental` no clone experimental. **Não** é uma publicação nem libera a versão para uso pessoal. Resumo, testes, validação manual e ressalvas em [sino-6.12-experimental.md](sino-6.12-experimental.md). *Atualização (08/11/2026, integração; não publicada):* os 11 commits experimentais foram trazidos para a branch `integracao/sino-6.12` (a etiqueta experimental ficou só no clone, D6B-6).
    * **Etapas 1 a 5 concluídas.** Testes técnicos:
      * suíte completa **1.894/1.894**;
      * ensaio da migração v11 numa cópia do banco pessoal, **38/38**;
      * camada de dados, **87/87**;
      * roteiros gráficos, **185/185**;
      * acessibilidade e legibilidade, **119/119**;
      * ensaio da migração com pagamentos e estornos num banco fictício, **27/27** (Etapa 6B).
    * **Aprovação manual da autora:** **24/24** verificações em 08/11/2026, numa sessão com banco fictício, distinta dos testes técnicos.
    * **Decisões da integração:** mantidos na 6.12 o comportamento de R5 seguido de R3 (D7) e o texto do bloqueio R4-A (D8), com as melhorias registradas para a 6.13.
    * **Regras:** documentadas no anexo [sino-6.12-regras.md](sino-6.12-regras.md) (5.55); migração em 9.3.
    * **Situação:** ~~a versão está validada tecnicamente e preparada para integração. Ainda não foi levada à `main`, não foi publicada e não tem etiqueta de versão, e o banco pessoal não foi migrado.~~ **Publicada no GitHub em 10/11/2026**:
      * integração levada à `main` por fast-forward (6C-2B);
      * banco pessoal migrado para a v11 por `migrar_schema_v11`, **38/38**, com backup automático (6C-3);
      * primeira abertura com o banco pessoal aprovada pela autora, **14/14**, sem alteração nos dados (6C-4);
      * etiqueta anotada `sino-6.12` no commit que registra a publicação (6D).
      * *Atualização (10/11/2026):* publicação conferida no GitHub (`main`, `origin/main` e etiqueta `sino-6.12` no mesmo commit); banco pessoal na v11, íntegro e sem alteração nos dados desde a migração; sete backups automáticos e quatro cópias de recuperação preservados. Pendências em 13.4 (D7 e D8 para a 6.13). **Implantação encerrada.**
    * **Sequência aprovada (D6B-1):** 6C, integração local e migração controlada do banco pessoal; depois 6D, publicação.
  * **Sino 6.13** — **Publicada no GitHub em 12/11/2026**, etiqueta anotada `sino-6.13` (5.56; anexo [sino-6.13.md](sino-6.13.md)). Modernização visual (Início, Ver status, Contas em atraso, Categorias e Gráfico), nova organização da Nova conta com a Superconta só visual, resumo da Recorrência e "Alterar término da recorrência" em Editar, 16 categorias predefinidas para usuários novos e o novo logotipo. Sem migração (banco na v11).
    * **Origem:** protótipo isolado (clone sem remoto, a partir de `sino-6.12`, banco fictício). Os 16 commits foram trazidos por cherry-pick (`-x`) para a branch `integracao/sino-6.13`, sobre `ad6fbcd`, e levados à `main` por fast-forward.
    * **Aprovação da autora:** cada etapa validada visualmente entre 11 e 12/11/2026; versão aprovada integralmente em 12/11/2026.
    * **Testes:** suíte de 2.050 testes no estado integrado, com as **52 falhas preexistentes** (6 failures e 46 errors; as mesmas, pelo nome, da referência do protótipo) e nenhuma regressão nova; 156 testes novos da 6.13 aprovados.
      * *Correção (12/11/2026, Sino 6.13.1):* nos 5 testes de legibilidade, o nome e o tipo da exceção eram os mesmos, mas o ponto de interrupção mudou no commit `05bfd54` (de "Recorrência" para o "+" de Início); as 52 eram testes desatualizados e foram recuperadas na Sino 6.13.1 (anexo [sino-6.13.1.md](sino-6.13.1.md)).
    * **Fora do escopo:** F1 (Supercontas), D7 e D8.
  * **Sino 6.13.1** — **Publicada no GitHub em 12/11/2026**, etiqueta anotada `sino-6.13.1` (anexo [sino-6.13.1.md](sino-6.13.1.md)). Versão de **correção**, sem funcionalidade nova.
    * **Origem:** diagnóstico D1 (só leitura) das 52 ocorrências: todas testes desatualizados (R1 39, R2 5, R3 2, R4 1, R5 5), nenhuma por defeito funcional; implementação M1 num clone isolado, sem remoto; decisões A e B1 da autora.
    * **Conteúdo:** os 42 métodos de teste das 52 ocorrências reescritos sobre a estrutura da 6.13, com os mesmos nomes e verificações; percurso de legibilidade restaurado; foco do diálogo de término verificado; cor explícita (RNF09) nos cartões de tipo (A) e no campo "Valor por parcela (estimado)" (B1); 2 testes novos. Nenhum teste removido ou desabilitado.
    * **Integração:** branch `integracao/sino-6.13.1`, sobre `dce57ee`, levada à `main` por fast-forward.
    * **Testes:** suíte de **2.052 testes no estado integrado, sem failures nem errors** (sandbox sem rede, bancos temporários).
    * **Aparência:** capturas antes e depois idênticas (1000 e 320 px, Claro e Escuro; cartões, Parcelada, hover e foco).
    * **Dados:** sem migração (banco na v11).
  * **Sino 6.14** — ~~**versão candidata, ainda não implantada nem publicada** (sem etiqueta; 5.57; anexo [sino-6.14.md](sino-6.14.md)).~~ **Publicada no GitHub em 28/11/2026**, etiqueta anotada `sino-6.14` (5.57; anexo [sino-6.14.md](sino-6.14.md)).
    * **Conteúdo:**
      * Supercontas Em crédito e À vista;
      * categorias padrão protegidas "Cartão de crédito" e "Compras à vista", com a paleta de 32 cores;
      * melhorias M01–M03;
      * refinamento do Gráfico (GR01–GR04);
      * migrações **v12** e **v13** (9.4).
    * **Origem:** protótipos isolados (F1 sobre a 6.13.1 e F1 À Vista), encerrados e aprovados definitivamente pela autora em 28/11/2026 (`357881f`, suíte de 2.825 testes aprovada).
    * **Integração (28/11/2026, decisões D1–D10):**
      * I0: cópia de proteção do banco pessoal;
      * I1: branch `integracao/sino-6.14`, fast-forward de `12ed8c8` até `357881f`, sem as etiquetas do protótipo, e um commit só com o comentário de cabeçalho;
      * I2: ensaio de migração em cópias do banco pessoal, aprovado (9.4);
      * D10: conferência visual com uma cópia migrada, aprovada pela autora;
      * I3: esta documentação.
    * ~~**Ainda não feito:** I4, I5, I6 e I7.~~ ~~**Dados:** a `main` continua em `12ed8c8`, e o banco pessoal continua na v11.~~
    * *Atualização (28/11/2026):*
      * **I4:** suíte completa com **2.825 testes aprovados** no commit `043415d`;
      * **I5:** migração assistida do banco pessoal (v11 → v13, idêntica à I2, 0 divergências), `main` local avançada por fast-forward e conferência final aprovada pela autora;
      * **I6:** publicação no GitHub, com a etiqueta anotada `sino-6.14` no commit de documentação que registra estas etapas. Esse commit difere de `043415d` só em documentação.
      * **Falta:** I7, o encerramento formal, que depende de autorização.
    * **Dados:** banco pessoal na v13.
  * **Sino 6.16** — **integrada na `main` local em 29/12/2026, não publicada** (sem etiqueta; 5.59; anexo [sino-6.16.md](sino-6.16.md)). Fechamento das faturas da Superconta Em crédito, com a migração **v14** (9.5). Validação em 29/12/2026: suíte com **3.073 testes aprovados** no commit `2d6d84d`, que inclui a melhoria UX01 (antes dela, 3.067 no `851c632`), e ensaio da migração com uma cópia do banco pessoal, sem divergências. Banco pessoal na v14.
* Cada entrega com código publicada recebe a próxima versão **menor**:
  * a primeira entrega com código publicada recebe a Sino 6.1; as seguintes recebem 6.2, 6.3, e assim por diante, **na ordem em que forem publicadas**, mesmo que a ordem da tabela mude;
  * uma correção sem funcionalidade nova recebe uma versão de **correção** (por exemplo, 6.3.1).
* **Sino 7.0:** nome reservado para quando o **escopo completo** (11.2) for atendido.
* **Proposta técnica:** marcar cada versão publicada com uma etiqueta no Git (por exemplo, `v6.1.0`). *Situação (16/10/2026):* proposta não aplicada; nenhuma etiqueta de versão foi criada (6.1, 6.2 e 6.3 registradas só na documentação e nas mensagens dos commits). As notas da versão ganham uma seção por versão, com as entregas incluídas e o que ficou concluído, parcial ou pendente.

## 15.3 Situação das entregas

| Entrega | Situação | Versão do app |
|---|---|---|
| E1 | **Concluída** (publicada em 06/10/2026, commit 58b4382): licença MIT + Commons Clause | — (sem código) |
| E2 | **Concluída** (publicada em 06/10/2026): versões dos documentos (04/10 inicial; 06/10 relevante, P38), registro dos aceites e da ciência, tela de novo aceite e aviso, migração v9. 926 testes aprovados (bancos temporários); validação visual em cópia isolada aprovada (leitura dos documentos; novo aceite com "Sair" e "Aceitar"; aviso de ajuste menor com versão fictícia). Banco principal na v9 desde 06/10 21:25 (abertura de origem não confirmada; mantido pela autora; ref7) | Sino 6.1 |
| E3 | **Concluída** (publicada no GitHub em 07/10/2026; código no commit a76da70): restrição de destinatários, contrato v1.1, P39. Publicação do código no GitHub: o serviço de códigos **não** foi publicado (sem deploy), não há envio real de e-mails nem liberação para terceiros (E4 e 11.3). Suítes: 950 testes do aplicativo e 215 do serviço aprovados (bancos temporários e ambientes isolados); validação manual em demonstração isolada do commit local a76da70 (07/10/2026): as mensagens das telas foram observadas pela autora (restrição no cadastro e na alteração fora da lista; mensagem neutra na recuperação); os efeitos foram confirmados pelos artefatos (caixa local com exatamente duas mensagens, cadastro para `pessoa1@demonstracao.invalid` e alteração para `pessoa2@demonstracao.invalid`; banco da demonstração com uma conta, no e-mail alterado, e nenhuma conta dos pedidos recusados; registro do serviço com os dois 403 e o 202 neutro). CT157 e CT158 cobertos só pelos testes automáticos. | Sino 6.2 |
| E4 | **Concluída em 15/10/2026 por decisão formal da autora** (produção restrita, com ressalvas: P43 não atendida e risco aceito só para a produção restrita; M8 aberta; Sino não liberado ao público) — preparação: domínio e conta da Resend (07/10/2026); domínio de envio verificado, remetente e Reply-To aprovados, conta da Cloudflare criada (08/10/2026); ambiente remoto de testes (P40) implantado em 08/10/2026 sem Resend; **T1 encerrado** em 12/10/2026 (casos aprovados, caso 9 de IP real aprovado, caso 8 de CPU parcialmente validado; Worker excluído); textos dos Termos e da Política **preparados para o T2** (versão de 13/10/2026, relevante, P41; publicados em 13/10/2026, 65a6b9d); **T2 preparado no código** (P42: entrada com token, Reply-To, remetente obrigatório, `wrangler.t2.jsonc`, ferramentas dos segredos e da cópia isolada; publicado em 00b45da); **T2 executado e encerrado** (13 e 14/10/2026: envio real restrito a um destinatário; oito envios Delivered; testes concluídos com a expiração aprovada em parte e a alteração de e-mail fora do T2; desmontagem técnica concluída em 14/10/2026). Produção restrita em planejamento (14/10/2026): decisões 1 a 4 aprovadas, 5 a 9 pendentes; otimização O1 publicada no GitHub (`981d1e8`), sem deploy. **15/10/2026:** decisões 5 e 6 publicadas (`8a659cc`); app configurado para a produção (commit B, `db00f44`, publicado); **produção restrita implantada e validada** (dois destinatários autorizados; cadastro definitivo; CT138 e expiração no serviço cumpridos; 2 envios Delivered); P43 não atendida, com risco aceito só para a produção restrita. Critérios da E4 atendidos para a produção restrita **com ressalvas** (P43; restrição da lista na recuperação só por testes automáticos; DMARC de `envios` com `p=none`); limpeza de segurança concluída e decisão 9 atendida para a produção restrita (15/10/2026); **encerramento formal pela autora em 15/10/2026**; ~~lançamento formal da versão do app pendente~~ **versão registrada formalmente como Sino 6.3 em 16/10/2026** (código da E4 já publicado, até `db00f44`; sem nova implantação, sem abertura ao público e sem ampliação dos destinatários) | Sino 6.3 |
| E5 | **Concluída** (publicada no GitHub em 16/10/2026, commit `c2961587d7f7868efcb7b58ade1e7f73cf8178b3`; critérios de 11.1 atendidos). *Registro anterior, preservado:* **Implementada e validada; publicação pendente** (16/10/2026; M5, regra 5.46; RF01 e RF35 na parte do contador; CT134): contador "x/70" sempre oculto em "Nome completo" (Cadastro) e em "Nome" (Editar nome, em Ajustes); preservados o limite de 70 caracteres percebidos, a recusa do 71º, "Limite atingido", o aviso sonoro, a mensagem para nome antigo acima do limite e a validação ao salvar; contadores dos demais campos (nome da conta, descrição, nome da categoria) mantidos. Sem migração. 1082 testes do aplicativo aprovados (12 novos), em bancos temporários, sem rede e com bloqueio de acesso ao banco real; validação manual em cópia isolada (banco próprio, serviço de códigos desativado, dois usuários fictícios): 7/7 cenários aprovados pela autora, nos temas Claro e Escuro, sem deslocamento visual percebido; banco real e backups preservados (metadados conferidos). **Publicação no GitHub pendente na data deste registro**: pelo critério 11.1, a entrega se completa com o commit e a publicação; até lá, pela legenda abaixo, continua **Pendente** (não publicada) | Sino 6.4 |
| E6 | **Concluída** (publicada no GitHub em 16/10/2026, commit `3fc862b9fae5bd8fa787553b1d7f55dc41113e1c`; critérios de 11.1 atendidos). *Registro anterior, preservado:* **Implementada e validada; publicação pendente** (16/10/2026; M4, regra 5.45; RF32 e RF33; CT133; decisões M4-1 e M4-2): limite da descrição de 500 para **1000 caracteres percebidos** (`LIMITE_DESCRICAO`), com a contagem por grafemas, a normalização (espaços e quebras nas pontas), a recusa sem corte automático, "Limite atingido" e o aviso sonoro preservados; contador "x/1000" e dica "Até 1000 caracteres" (sem separador, decisão Q1 de 16/10/2026); campo de descrição de 2 a 8 linhas, com rolagem interna depois, em Nova conta e Editar conta; limite aplicado em contas únicas, ocorrências ("Somente este mês"), "Este mês em diante" e modelo da série; Detalhes com a descrição inteira; descrição legada acima de 1000 exibida inteira e salva só depois de reduzida. Sem migração. 1097 testes do aplicativo aprovados (15 novos), em bancos temporários, sem rede e com bloqueio de acesso ao banco real; validação manual em cópia isolada (banco próprio, serviço de códigos desativado, dados fictícios), depois encerrada e removida: 7/7 cenários e 30/30 verificações aprovados pela autora, nos temas Claro e Escuro; banco real e backups preservados (metadados conferidos). **Publicação no GitHub pendente na data deste registro**: pelo critério 11.1, a entrega se completa com o commit e a publicação; até lá, pela legenda abaixo, continua **Pendente** (não publicada) | Sino 6.5 |
| E7 | **Concluída** (publicada no GitHub em 16/10/2026, commit `de06c4eaa2990cfb34a94d55da62a73d896f4e00`; critérios de 11.1 atendidos). *Registro anterior, preservado:* **Implementada e validada; publicação pendente** (16/10/2026; M2, regra 5.43; RF05; CT126, CT127; RNF09; decisões U1–U4): usuário **sem nenhuma conta, em nenhum mês** (calculado pelos dados atuais a cada atualização de Início, depois da geração sob demanda; sem marca de primeiro acesso; nova consulta só de leitura `usuario_tem_contas` em `database/db.py`) vê, no lugar de "Suas contas estão em dia!", a orientação **"Registre suas primeiras contas e tenha tudo sob controle."**, com ícone de adicionar (`ADD_CIRCLE_OUTLINE`, 16) na cor de ação e texto em negrito, tamanho 13, na cor principal, sem aparência de sucesso e **sem ação de clique**; a lista do mês não mostra "Nenhuma conta neste mês."; total, aviso dos próximos 7 dias e botão "+" inalterados. Usuário com contas, inclusive só em outros meses ou em séries: avisos e "Nenhuma conta neste mês." como antes (U3). A primeira conta tira a orientação; excluir todas faz ela voltar. "Ver status" mantém "Nenhuma conta cadastrada neste mês." (fora do escopo). Contraste nos dois temas (RNF09). Sem migração. 1111 testes do aplicativo aprovados (14 novos), em bancos temporários, sem rede e com bloqueio de acesso ao banco real; validação manual em cópia isolada (banco próprio, serviço de códigos desativado, três usuárias fictícias), depois encerrada e removida: 7/7 cenários aprovados pela autora em 16/10/2026; banco real e backups preservados (metadados conferidos). **Publicação no GitHub pendente na data deste registro**: pelo critério 11.1, a entrega se completa com o commit e a publicação; até lá, pela legenda abaixo, continua **Pendente** (não publicada) | Sino 6.6 |
| E8 | **Concluída** (publicada no GitHub em 16/10/2026, no commit `feat: release Sino 6.7 calendars and month selector` (identificador no histórico do Git), junto da E11; validação manual 11/11; critérios de 11.1 atendidos). *Registro anterior, preservado:* **Implementada e validada; publicação pendente** (validação manual: 11/11 testes aprovados, 16/10/2026; ver E11) (16/10/2026; M6, regra 5.47; P22; CT135; RNF09; decisões M6-A e M6-B): número do dia de hoje com cor por estado (selecionado: texto sobre ação, 5,36:1 no Claro e 5,53:1 no Escuro; sem seleção: cor de ação com contorno); **português do Brasil** declarado à página (`locale_configuration`); textos próprios nos **três** calendários (vencimento em Nova conta e em Editar conta; data de pagamento em Editar conta): "Selecione a data", "Cancelar", "OK", "Data (dd/mm/aaaa)", "Formato inválido. Use dd/mm/aaaa." e "Data fora do intervalo permitido."; digitação dd/mm/aaaa pelo lápis mantida (M6-A); semana a partir do domingo pelo idioma pt-BR (M6-B, conferida na validação manual). Intervalos (2000–2100), gravação em ISO, recusa de data de pagamento futura e recorrências inalterados. Máscara automática de barras na digitação (por exemplo, `25122026` → `25/12/2026`) analisada a pedido da autora e **não adotada** nesta versão: o campo aberto pelo lápis é interno ao calendário nativo (DatePicker) do Flet 0.86.5, que não oferece filtro, máscara nem evento de digitação; a digitação continua em **dd/mm/aaaa**, com barras. Sem migração. Testes e validação manual: ver E11 (publicação conjunta). Pela legenda abaixo, continua **Pendente** (não publicada) | Sino 6.7 |
| E9 | **Concluída** (implementada, validada e publicada no GitHub em 16/10/2026, commit `cc2395c24d9435e8ca1ea511ffab73abf5a0f13a`, junto da E10; validação manual 15/15 conjunta com a E10; 1188 testes automatizados aprovados; critérios de 11.1 atendidos). *Registro anterior, preservado:* **Implementada e validada; publicação pendente** (validação manual conjunta da E9 e da E10: 15/15 testes aprovados, 16/10/2026; a tentativa específica com U+200B (espaço de largura zero) no Cadastro não teve confirmação manual independente; esse caso está coberto pelos testes automatizados; ver E10). *Registro anterior, preservado:* **Implementada; validação manual pendente; publicação pendente** (16/10/2026; M1, regras 5.40, 5.41 e 5.42; P13–P17; CT119–CT125; decisões E1–E4, S1 e S2): lista E1 de 31 caracteres num módulo comum (`database/espacos.py`); **limpeza única** do e-mail digitado só nas extremidades em Login, Cadastro, "Esqueci minha senha" e novo e-mail em Ajustes, com o campo mostrando a versão limpa ao enviar, mesmo que outra validação impeça o envio; caractere da lista no meio do e-mail: "Remova os espaços ou caracteres invisíveis do meio do e-mail." (Cadastro, recuperação e novo e-mail, sem consultar nem enviar; no Login, só depois da recusa, com a consulta preservada); depois de uma recusa nos quatro lugares que conferem uma senha existente (login, senha atual em "Alterar senha", senha em "Alterar e-mail" e em "Excluir conta"), "Verifique se há espaços ou caracteres invisíveis no início ou no fim da senha." quando a senha digitada tem caractere da lista nas pontas (as duas orientações juntas no login, sem repetir a mensagem principal); senhas novas recusadas com qualquer caractere da lista em qualquer posição: "A senha não pode conter espaços nem caracteres invisíveis.". Senhas existentes comparadas exatamente, hashes e e-mails gravados intactos; regra compartilhada de formato e contrato do serviço inalterados; sem migração. Testes: ver E10. Observação: os Termos de Uso vigentes dizem que a senha "não pode conter espaços"; com a 5.42, ela também não pode conter caracteres invisíveis. O texto **não** foi alterado (mudança nos Termos segue a 5.53 e depende da autora). Pela legenda abaixo, continua **Pendente** (não publicada) | Sino 6.8 ~~(prevista)~~ *(publicada em 16/10/2026, commit `cc2395c`)* |
| E10 | **Concluída** (implementada, validada e publicada no GitHub em 16/10/2026, commit `cc2395c24d9435e8ca1ea511ffab73abf5a0f13a`, junto da E9; validação manual 15/15 conjunta com a E9; 1188 testes automatizados aprovados; critérios de 11.1 atendidos). *Registro anterior, preservado:* **Implementada e validada; publicação pendente** (validação manual conjunta da E9 e da E10: 15/15 testes aprovados, 16/10/2026, nos temas Claro e Escuro, com a janela estreitada e alargada de novo; nenhuma falha de implementação confirmada). *Registro anterior, preservado:* **Implementada; validação manual pendente; publicação pendente** (16/10/2026; M11, regra 5.52; CT150; decisões M11-A e M11-B): em Início, Ver status e Contas em atraso, a linha de conta se **empilha** (nome e subtítulo em cima, com toda a largura; valor, status e botões embaixo) quando sobrariam menos de 100 px para o nome lado a lado; na prática, abaixo de 370 px de página em Início (duas ações por linha) e de 270 px em Ver status e Contas em atraso. O tamanho padrão do app (380 px) continua lado a lado. Sem largura mínima de janela; nomes inteiros, sem reticências nem limite de linhas; ao redimensionar, só a lista da tela aberta é refeita, e só quando o empilhamento muda. Sem migração. **E9 + E10:** 1188 testes do aplicativo aprovados (42 novos: 29 da E9 em `tests/test_espacos_m1.py` e 13 da E10 em `tests/test_linhas_estreitas.py`; mensagens e casos de cinco testes anteriores atualizados para as regras 5.41 e 5.42), em bancos temporários, sem rede e com bloqueio de acesso ao banco real e aos backups; os testes da E10 são **estruturais** (controles criados pela interface); a quebra real das linhas e a aparência só se conferem na validação manual, porque o ambiente não tem tela virtual para capturas automáticas. **Validação manual pendente.** Pela legenda abaixo, continua **Pendente** (não publicada) | Sino 6.8 ~~(prevista)~~ *(publicada em 16/10/2026, commit `cc2395c`)* |
| E11 | **Concluída** (publicada no GitHub em 16/10/2026, no commit `feat: release Sino 6.7 calendars and month selector` (identificador no histórico do Git), junto da E8; validação manual 13/13; critérios de 11.1 atendidos). *Registro anterior, preservado:* **Implementada e validada; publicação pendente** (16/10/2026; M3, regra 5.44; RF44; RNF09, RNF14; P19; CT128–CT132; decisões M3-1 a M3-4): mês e ano de Início com seta para baixo numa única área clicável (botão com a dica "Escolher mês e ano", foco visível e nome acessível com o período), separada das setas, que continuam livres; diálogo com o ano (setas limitadas à faixa) e a grade 4 × 3 dos meses abreviados; destaques do período exibido (fundo) e do mês de hoje (contorno) — quando coincidem, o contorno usa a cor do texto principal para continuar visível sobre o fundo (decisão técnica da implementação); "Mês atual" (desativado quando já exibido) e "Cancelar"; faixa de anos com o ano exibido (5.44, decisão de 16/10/2026); abrir, trocar o ano e cancelar não navegam nem geram ocorrências, e a escolha de um mês segue o mesmo caminho das setas (5.20). Consulta existente `anos_com_contas`; sem migração. **E8 + E11:** 1146 testes do aplicativo aprovados (35 novos: 10 da E8 e 25 da E11), em bancos temporários, sem rede e com bloqueio de acesso ao banco real e aos backups; **validação manual concluída em 16/10/2026: 24/24 testes aprovados** (E8: 11/11; E11: 13/13), conforme resultados informados pela autora após a execução manual em cópia isolada (banco próprio, serviço de códigos desativado, sem rede, duas usuárias fictícias, temas Claro e Escuro); **nenhuma anomalia identificada**. O teste 23 (janela estreita) foi feito com a janela reduzida manualmente para cerca de 380 px: todos os componentes ficaram visíveis, legíveis e acessíveis. *Registro anterior, preservado:* 13 de 24 testes com aprovação individual (1–11 da E8; 12 e 13 da E11) e testes 14–24 sem resultados individuais documentados. Pela legenda abaixo, continua **Pendente** (não publicada). *Atualização (23/10/2026, correção na Sino 6.9, em preparação; decisão D4 da autora):* a estrutura anterior expunha elementos acessíveis separados (um `Semantics` externo com o nome em volta do botão); foi escolhida a **variante EB** para reunir nome acessível, papel de botão e estado "selecionado" num único elemento focável. **Meses do diálogo:** cada mês é `MergeSemantics` → `Semantics(selected)` → `Button` → `Text(semantics_label)`; o estado "selecionado" (período exibido) pertence só aos meses. **Botão de abertura:** `TextButton` sem `Semantics` externo; o nome acessível ("Escolher mês e ano, <período>") fica no `semantics_label` do texto do período e é atualizado a cada navegação (`atualizar_dados`); a abertura não tem estado "selecionado". **Contraste:** a varredura de legibilidade passa a medir o texto dos botões (`Button` e `TextButton`) sobre o fundo do próprio botão e, sem fundo próprio, sobre o fundo herdado. Sem migração. Resultados registrados no checkpoint de 22/10/2026: **1197/1197 testes automatizados aprovados** (9 a mais que na Sino 6.8; seletor 29/29 e legibilidade 19/19), em bancos temporários e sem rede; **validação manual** em cópia isolada (banco fictício, sem rede, serviço de códigos desativado, banco real oculto): **testes 1–6 aprovados**, conforme relato da autora; **teste 7 (inspeção pelo AT-SPI): parcialmente aprovado** — o botão de abertura aparece como um único botão com o nome correto; os 12 meses do diálogo **não** apareceram na árvore do AT-SPI, embora a autora confirme o diálogo visível, de modo que os nomes e o estado "selecionado" dos meses **não** puderam ser verificados diretamente; a hipótese de limitação do Flet/Flutter no Linux para diálogos **não** foi confirmada; **não** houve teste com leitor de tela real. A acessibilidade integral do diálogo **não** está declarada aprovada. Evidências da suíte e do teste 7: evidência bruta não preservada; resultado consta do checkpoint de 22/10/2026. A situação da E11 (Concluída, Sino 6.7) não muda; ~~commit e publicação da correção pendentes~~ *atualização (23/10/2026, publicação):* correção publicada no GitHub na Sino 6.9, commit `1141d68b84b23e09a5a1dfd98217fe4120f3abd7`, com as ressalvas acima (teste 7 do AT-SPI parcial; acessibilidade integral do diálogo não declarada aprovada; setas de mês sem nome acessível) | Sino 6.7 (correção: Sino 6.9) |
| E12 | **Concluída** (publicada no GitHub em 23/10/2026, commit `6e3241ce87c637fa911797989616fdf972ffc9b6`; suíte completa 1264/1264 depois da A2, sem falhas, erros nem testes ignorados; validação manual F9 concluída; critérios de 11.1 atendidos, com as limitações conhecidas abaixo). *Registro anterior, preservado:* **Implementada e validada; publicação pendente** (23/10/2026; M7, regra 5.48; RF45; RNF09, RNF14; P23; CT136, CT137; decisões M7-A a M7-D, D1–D3, DF1–DF5): cartão "Comparativo por categoria" com **um gráfico por categoria** (alternativa A2, escolhida depois de provas isoladas A2 × A1), larguras individuais pela medição, escala vertical compartilhada, valor em R$ acima de cada coluna (G4), contorno contrastante, rótulos acessíveis com aviso "nome: valor" (sem rolagem ao clicar), rolagem horizontal híbrida, espaços de 5 px (rótulo) e 10 px (barra de rolagem); ordem, cores, valores, rosca e "Sem categoria" inalterados; sem migração. **Testes automatizados:** 126/126 aprovados nos testes específicos depois da A2 (`tests/test_grafico.py` 59, `tests/test_comparativo_categoria.py` 23, `tests/test_legibilidade_temas.py` 28, `tests/test_legibilidade_rnf09.py` 5, `tests/test_sessao_tema.py` 11); a suíte completa (1256/1256, 23/10/2026) foi executada **antes** da A2 e ~~**ainda não foi repetida** depois dela~~ *atualização (23/10/2026):* foi repetida depois da A2, com 1264/1264 aprovados. **Validação manual (F9), em cópia isolada** (sem rede, banco real oculto, serviço de códigos desativado, dados fictícios), **concluída**: *verificado pelo Claude, com capturas e registros:* outubro/2026 com 19 categorias no Claro (mensal; anual 2026; mês sem despesas sem o cartão) e no Escuro, e com 31 categorias no Claro; valores iguais aos esperados; Tab (18/18, 18/18, 30/30), Shift+Tab (18/18 nos dois temas), foco pela tecnologia assistiva (AT-SPI) trazendo à vista rótulos fora da área, clique mostrando o aviso sem rolar, Shift + roda até o fim e de volta, nomes Unicode completos (palavras únicas longas, emojis com ZWJ, marcas combinantes, RTL) e 4 px livres entre a coluna e o contorno de foco; *confirmado manualmente pela autora, sem evidência técnica adicional:* 31 categorias no tema Escuro e a barra de rolagem horizontal visível durante o movimento sem sobrepor os rótulos. **Limitações conhecidas:** deslocamento cosmético de ~6 px ao trazer o primeiro rótulo pela tecnologia assistiva; escala de texto, touchpad real (a roda horizontal X11 não teve efeito na prova anterior) e leitor de tela real não verificados; desempenho de desenho não medido formalmente; a fórmula de largura não é garantia universal; caracteres sem glifo na fonte. ~~Commit e publicação pendentes (F11)~~ *Atualização (23/10/2026):* publicada (F11) | Sino 6.9 |
| E13 | **Suspensa temporariamente** (24/10/2026, por decisão da autora; não é cancelamento nem conclusão técnica): diagnósticos de leitura da M14 com foco num APK Android pessoal da autora, como experimento separado do piloto com terceiros (D1); consultas às fontes oficiais (D2); ambiente de compilação local isolado no Ubuntu aprovado só para planejamento (D3); D5 (`cryptography` 48.0.0 só no APK) e as demais decisões técnicas **pendentes**. Nenhum APK gerado, nenhuma implementação, nenhuma dependência alterada, nenhum gasto. Retomada condicionada a nova autorização. Registro completo em [E13_M14_continuidade.md](E13_M14_continuidade.md). *Registro anterior, preservado:* ~~Pendente~~ (na linha "E13 a E18, F1") | — |
| E14 a E18~~, F1~~ | **Pendente** | — |
| F1 | ~~**Pendente** (não publicada)~~ **Concluída** *(28/11/2026)*: implementada como as Supercontas (5.57) e publicada no GitHub em 28/11/2026, com validação final (2.825 testes) e implantação local aprovada pela autora. *Registro anterior, preservado:* "Pendente (não publicada): integrada e validada como versão candidata; a situação muda só depois da publicação". As decisões de Faturas (M13, C1–C4, G1–G7) não foram tomadas (13.4) | Sino 6.14 |

**Fora das entregas (30/10/2026): Sino 6.10, pagamentos parciais** (5.54, 9.2, P44) — **implementada e validada com ressalvas;** ~~publicação pendente~~ **publicada no GitHub em 30/10/2026** (etiqueta `sino-6.10`): suíte 1.593/1.593 (1.595/1.595 depois da nova versão da Política, P45); migração v9 → v10 ensaiada em cópias isoladas (banco oficial, cinco backups, banco fictício, execução repetida, interrupção real e abertura pela 6.9.1); RNF06 atendido na camada Python e, na janela real, no cenário distribuído, com a ressalva já conhecida do pior caso; validação manual parcial (A2, R1/I3, A5); Orca não executado. Pendências em 13.4.

**Fora das entregas (02/11/2026): Sino 6.11, nova tela Nova conta** (8, P46) — **implementada e validada;** ~~publicação pendente~~ **publicada no GitHub em 02/11/2026** (etiqueta `sino-6.11`): suíte 1.615/1.615 (os 1.595 testes da 6.10 e 20 novos), sem falhas, erros nem testes ignorados; 96 testes específicos; 14/14 cenários de criação iguais aos da 6.10; capturas em 320, 360, 380, 800 e 1000 px, Claro e Escuro, inclusive pelo teclado; avaliação manual da versão integrada aprovada pela autora, inclusive a quebra de linha do resumo em 320 px; sem migração. Pendências e limitações em 13.4. *Atualização (02/11/2026):* primeira execução da Sino 6.11 com o banco pessoal da autora **aprovada** (E5D): login, Início, navegação entre meses e a nova tela Nova conta confirmados por ela; o banco continuou na versão 10, íntegro, sem migração e sem alteração de registros financeiros (a única gravação da sessão foi a troca voluntária do tema, de Claro para Escuro, em Ajustes); backups e cópias de recuperação preservados. **Implantação encerrada.**

**Fora das entregas (08/11/2026): Sino 6.12, tipos de conta, parcelamentos e valores variáveis** (5.55, 9.3, anexo [sino-6.12-regras.md](sino-6.12-regras.md))
* **Situação:** ~~implementada, validada e preparada para integração; publicação pendente.~~ **Publicada no GitHub em 10/11/2026** (etiqueta `sino-6.12`). Implantação encerrada em 10/11/2026.
* **Testes técnicos:** suíte 1.894/1.894; ensaios de migração 38/38 (cópia do banco pessoal) e 27/27 (banco fictício com pagamentos e estornos); validação automatizada 87/87 (dados), 185/185 (gráfica) e 119/119 (acessibilidade e legibilidade).
* **Aprovação manual da autora:** 24/24 (08/11/2026); validação pessoal com o banco da autora 14/14 (10/11/2026).
* ~~**Ainda não feito:** integração na `main`, migração do banco pessoal, etiqueta e publicação.~~ *Atualização (10/11/2026):* concluídos a integração na `main` (fast-forward), a migração do banco pessoal (38/38, com backup automático), a etiqueta e a publicação.
* **Pendências:** registradas em 13.4.

**Fora das entregas (12/11/2026): Sino 6.13, modernização visual, Nova conta e logotipo** (5.56, anexo [sino-6.13.md](sino-6.13.md))
* **Situação:** **Publicada no GitHub em 12/11/2026** (etiqueta `sino-6.13`), depois da aprovação integral da autora.
* **Testes técnicos:** suíte de 2.050 testes no estado integrado, com as 52 falhas preexistentes (6 failures e 46 errors), comparadas pelo nome, e nenhuma regressão nova; 156 testes novos aprovados.
  * *Correção (12/11/2026, Sino 6.13.1):* nos 5 testes de legibilidade, o nome e o tipo da exceção eram os mesmos, mas o ponto de interrupção mudou no commit `05bfd54` (de "Recorrência" para o "+" de Início); as 52 eram testes desatualizados e foram recuperadas na Sino 6.13.1 (anexo [sino-6.13.1.md](sino-6.13.1.md)).
* **Dados:** sem migração; banco pessoal na v11, sem alteração. A versão não precisou abrir o banco pessoal para ser publicada.
* **F1 (Supercontas):** continua futura e fora da 6.13; a Superconta aparece só como visual na Nova conta.
* **Pendências:** registradas em 13.4.

**Fora das entregas (12/11/2026): Sino 6.13.1, manutenção da suíte de testes e cores explícitas** (anexo [sino-6.13.1.md](sino-6.13.1.md))
* **Situação:** **Publicada no GitHub em 12/11/2026** (etiqueta `sino-6.13.1`). Versão de correção da 6.13.
* **Testes técnicos:** suíte de **2.052 testes, sem failures nem errors**, no estado integrado; as 52 ocorrências da 6.13 recuperadas; 2 testes novos.
* **Dados:** sem migração; banco na v11.
* **Pendências:** as da 6.13 e da 6.12 continuam abertas (13.4).

**Fora das entregas E1–E18 (28/11/2026): Sino 6.14, Supercontas, categorias padrão e Gráfico** (F1; 5.57, 9.4, anexo [sino-6.14.md](sino-6.14.md))
* **Situação:** ~~**versão candidata, não implantada nem publicada.** I0 a I3 e a conferência visual (D10) concluídas; I4 a I7 dependem de autorização.~~ **Publicada no GitHub em 28/11/2026** (etiqueta `sino-6.14`). I0 a I6 e a D10 concluídas; o encerramento formal (I7) depende de autorização.
* **Testes técnicos:** suíte de 2.825 testes aprovada no protótipo encerrado (`357881f`). O código da integração é o mesmo, com uma linha de comentário a mais. A suíte completa no commit final da integração é a validação I4. *Atualização (28/11/2026):* I4 concluída, com **2.825 testes aprovados** no commit `043415d`.
* **Ensaios de migração (I2):** E1 a E6, E8 e a verificação de "Cartão de crédito" aprovados em cópias do banco pessoal. E7 dispensado. O primeiro E4, interrompido por queda de energia, foi preservado e refeito em pasta nova (E4b).
* **Conferência visual com dados reais (D10):** aprovada pela autora em 28/11/2026, numa cópia de trabalho do banco pessoal migrado.
* **Dados:** ~~banco pessoal na v11, sem alteração. A migração assistida é a etapa I5.~~ *Atualização (28/11/2026):* banco pessoal migrado para a **v13** na I5 (9.4), com 0 divergências na validação. Conferência final aprovada pela autora.
* **Pendências:** registradas em 13.4.

**Situação geral após a Sino 6.12 (10/11/2026; registro de continuidade, sem nova decisão e sem nova ordem de prioridade):**
* **Última versão publicada:** **Sino 6.12**, publicada no GitHub e com a implantação encerrada em 10/11/2026.
  * Commit de publicação `ca1ea139747bed96bd9e717dad16371bec731864`, com a etiqueta anotada `sino-6.12`, que fica nesse commit.
  * Commit de encerramento `5796685ca668375c5ed95ee352779696796bfd29`; `main` e `origin/main` sincronizadas nele.
* **O que a 6.12 trouxe** (regras no anexo [sino-6.12-regras.md](sino-6.12-regras.md)):
  * quatro tipos de conta: Única, **Parcelada** (2 a 36 parcelas, com prévia, edição de parcelas e "Alterar parcelamento"), Recorrente mensal e Recorrente anual; "Parcela X de Y" nas parceladas e "Ocorrência X de Y" nas recorrências;
  * recorrências de **valor fixo ou variável**, com "Valor pendente", que não entra nos totais e bloqueia pagamentos até o valor ser informado; conversão Fixo ↔ Variável;
  * mudança de tipo só a partir da Única: para Parcelada só sem nenhum registro de pagamento (R1), para Mensal ou Anual com o histórico preservado (R2); Mensal ↔ Anual bloqueado (R6);
  * pagamentos e estornos preservados em todas as operações; descrição de até 250 caracteres (5.45).
* **Banco pessoal:** na **v11** desde 10/11/2026, migrado por chamada explícita a `migrar_schema_v11` (38/38, com backup automático pré-v11). Íntegro e sem alteração nos dados desde a migração. Os sete backups automáticos e as quatro cópias de recuperação, mantidas fora do repositório, estão preservados. Conferência final de proteção (fora do repositório): **63/63** itens protegidos e **5/5** complementares.
* **Testes e validação:** suíte **1.894/1.894**; validação manual da autora **24/24** (banco fictício, 08/11/2026) e **14/14** (banco pessoal, 10/11/2026).
* **Continuam pendentes** (registros já existentes, sem mudança de decisão; nada aqui é dado como implementado):
  * **Sino 6.13** (15.2): interface, organização visual, responsividade, acessibilidade e padronização dos botões; avaliação das melhorias **D7** e **D8** e das demais pendências da 6.12 (13.4; anexo, seção 14). ~~Não iniciada.~~ *Atualização (12/11/2026):* **publicada no GitHub em 12/11/2026** (ver "Fora das entregas (12/11/2026)" abaixo); D7 e D8 não foram tratadas e continuam pendentes.
    * *Orientação da autora (10/11/2026):* priorizar a modernização e a organização das telas existentes. A interface pode ser preparada gradualmente para receber as Supercontas no futuro, **sem implementar nem ativar** a funcionalidade.
  * **F1 — Supercontas e contas descendentes** (15.1; relacionada à M13, candidata): não iniciada na versão oficial e sem regras aprovadas nesta ERS. A indicação "Sino 6.14", registrada em 15.2 e no anexo da 6.12 (07 e 08/11/2026), é uma **previsão histórica sujeita a revisão**, e não um compromisso de versão. Pela regra de 15.2, o número acompanha a ordem de publicação.
    * *Orientação da autora (10/11/2026):* a implementação funcional das Supercontas fica para uma das últimas fases do sistema.
    * Os protótipos isolados, fora do repositório, foram feitos antes da 6.12, sobre versões com banco v9 e v10. **Antes de qualquer implementação, as regras da F1 precisam ser revistas diante da 6.12:**
      * o tipo Parcelada próprio e a distinção "Parcela X de Y" × "Ocorrência X de Y" (D1);
      * a mudança de tipo só a partir da Única (R1, R2) e o bloqueio Mensal ↔ Anual (R6);
      * os valores variáveis e o "Valor pendente";
      * o limite de 250 caracteres;
      * o schema atual (v11), com a v12 reservada aos Comprovantes (9.1), o que pede um número de migração próprio para as estruturas da F1;
      * o conflito C1–C4 da M13.

    Nenhuma dessas questões foi decidida neste registro.
    * *Atualização (28/11/2026):* as regras foram revistas e aprovadas pela autora nos protótipos isolados. A F1 foi refeita sobre a 6.13.1, com o tipo Parcelada oficial, "X de Y", "Valor pendente", o limite de 250 caracteres e as migrações próprias v12 e v13 (os Comprovantes passam à v14). Ela virou a **Sino 6.14**, versão candidata (5.57; "Fora das entregas E1–E18 (28/11/2026)" acima). O conflito C1–C4 da M13 continua sem decisão.
  * **E13 (M14), APK Android:** suspensa temporariamente desde 24/10/2026 ([E13_M14_continuidade.md](E13_M14_continuidade.md)); a retomada depende de nova autorização.
  * **E14 e E15, disponibilização e piloto com terceiros:** pendentes. O envio de e-mails a terceiros continua dependendo das condições de 11.3, entre elas a ampliação explícita da lista de destinatários só para os participantes. O serviço de códigos segue em produção restrita, e a M8 continua aberta (13.4).
  * **E16 a E18, Comprovantes (M10):** pendentes, com a migração **v12** reservada (9.1). *Atualização (28/11/2026):* agora com a **v14** reservada (9.1). *Atualização (29/12/2026):* agora com a **v15** reservada (9.1).
  * **M13, Faturas:** proposta candidata; C1–C4 e G1–G7 abertos.
  * **Demais pendências:** 13.4, entre elas a revisão jurídica dos Termos e da Política e o leitor de tela não testado.
* **Ordem de prioridade:** este registro não define uma ordem completa de desenvolvimento nem renumera etapas. Registra só as orientações da autora de 10/11/2026 acima (telas primeiro; Supercontas em uma das últimas fases, com preparação gradual da interface). Cada etapa continua dependendo de escolha e autorização da autora.

**Pendência registrada fora das entregas (23/10/2026):** as setas de mês anterior e próximo de Início **não têm nome acessível**. A falha é anterior à E11 e **não** faz parte da correção da Sino 6.9; o tratamento depende de decisão da autora (RNF14). *Atualização (24/10/2026):* tratada na rodada de melhorias pequenas autorizada pela autora (nomes "Mês anterior" e "Próximo mês", verificados pelo AT-SPI; ver RNF14), em alteração local **ainda não publicada**. Leitor de tela real não testado. *Atualização (24/10/2026): publicada na Sino 6.9.1 (15.2).*

Legenda:

* **Concluída:** publicada com os critérios de 11.1.
* **Parcial:** publicada com parte do conteúdo e pendências registradas.
* **Pendente:** não iniciada ou não publicada.
* **Suspensa:** iniciada e interrompida temporariamente por decisão da autora, com os registros preservados. **Não** representa conclusão técnica: não conta como concluída nem como parcial, e a retomada depende de nova autorização.

---

# Histórico de Versões

| Versão | Data | Descrição |
|---|---|---|
| 7.0 (revisão) | 29/12/2026 (Sino 6.16, versão candidata) | **Documentação da Sino 6.16**, versão candidata: fechamento das faturas da Superconta Em crédito. Melhoria UX01 (foco em "Informar valor"). Suíte de 3.073 testes e ensaio da migração com uma cópia do banco pessoal aprovados; integração na `main` local e migração do banco pessoal para a v14 concluídas. **Não publicada.** Novas 5.59 e 9.5 e anexo [sino-6.16.md](sino-6.16.md). Migração v14; os Comprovantes passam à **v15** (9.1, 15.1 e 15.3). |
| 7.0 (revisão) | 10/12/2026 (Sino 6.15) | **Sino 6.15 publicada** no GitHub em 10/12/2026, com a etiqueta anotada `sino-6.15`: exclusão integral da compra parcelada (P01) e alteração da primeira fatura do parcelamento (P02) na Superconta Em crédito; pagamentos com "valor pago excedente" (5.54). Nova seção 5.58 e anexo [sino-6.15.md](sino-6.15.md). Banco sem mudança (v13). |
| 6.0 | 23/09/2026 – 04/10/2026 | Ver a [ERS v6.0](ERS_Controle_de_Contas_v6.0.md) (preservada sem alterações). |
| 7.0 (revisão) | 28/11/2026 (publicação da Sino 6.14; I4, I5 e I6) | **Sino 6.14 publicada** no GitHub em 28/11/2026, com a etiqueta anotada `sino-6.14`.<br>• **I4:** 2.825 testes aprovados no commit `043415d`.<br>• **I5:** banco pessoal migrado da v11 para a v13 pela migração assistida (idêntico à I2, 0 divergências) e conferência final aprovada pela autora.<br>• Atualizados 5.57, 9.4, 13.4, 15.1, 15.2 e 15.3, com os registros anteriores preservados.<br>• `docs/paleta_sino.html` com as 32 cores; a página da v6.0 fica preservada em `docs/paleta_sino_v6.0.html`.<br>• Encerramento formal (I7) pendente. Só documentação. |
| 7.0 (revisão) | 28/11/2026 (Sino 6.14, versão candidata; I3) | **Documentação da Sino 6.14**, versão candidata integrada na branch `integracao/sino-6.14`: ensaios de migração e conferência visual com dados reais aprovados. **Não implantada nem publicada.**<br>• Nova 5.57 e novo anexo versionado [sino-6.14.md](sino-6.14.md): Supercontas Em crédito e À vista, categorias padrão protegidas (regra D03), paleta de 32 cores, M01–M03 e Gráfico GR01–GR04. Os documentos do protótipo, [f1-supercontas-etapa-isolada.md](f1-supercontas-etapa-isolada.md) e [f1-avista.md](f1-avista.md), entram como histórico.<br>• Nova 9.4: migrações v12 e v13, ensaios I2 e volta à versão anterior. 9.1: os Comprovantes passam à **v14** (D3).<br>• 5.48 substituída pelo GR01, com atualização datada; RNF09 sem a exceção da faixa invisível (DF3); seção 8; 13.4 (pendências da 6.14; 6.13 (e) obsoleta; 6.12 (k) e M13 atualizadas); 15.1, 15.2 e 15.3 atualizadas.<br>• D4 da integração encerrada com a regra D03 mantida integralmente. Registros anteriores preservados. Só documentação. |
| 7.0 (revisão) | 12/11/2026 (publicação da Sino 6.13.1) | **Sino 6.13.1 publicada** no GitHub em 12/11/2026, com a etiqueta anotada `sino-6.13.1`. Versão de correção: testes das 52 ocorrências da 6.13 atualizados, percurso de legibilidade restaurado e cor explícita (RNF09) nos cartões de tipo (A) e no campo "Valor por parcela (estimado)" (B1). Suíte 2.052, sem failures nem errors.<br>• Novo anexo [sino-6.13.1.md](sino-6.13.1.md); atualizados 5.56, RNF09, 13.4, 15.2 e 15.3.<br>• **Correção rastreável** do registro da 6.13 (15.2 e 15.3): o ponto de interrupção dos testes de legibilidade mudou no commit `05bfd54`; o texto original foi preservado.<br>• Sem migração (v11), sem mudança de regras, Termos de Uso ou Política de Privacidade. |
| 7.0 (revisão) | 12/11/2026 (publicação da Sino 6.13) | **Sino 6.13 publicada** no GitHub em 12/11/2026, com a etiqueta anotada `sino-6.13`.<br>• Nova 5.56 e anexo versionado [sino-6.13.md](sino-6.13.md): modernização visual de Início, Ver status, Contas em atraso, Categorias e Gráfico; Nova conta com os tipos no formulário e a Superconta só visual; "Alterar término da recorrência" (B1–B7) com salvamento atômico; 16 categorias predefinidas para usuários novos (RF14); logotipo.<br>• Seção 8, 13.4 (pendências da 6.13), 15.2 e 15.3 atualizadas; atualização datada no registro de continuidade da 6.12.<br>• Sem migração (v11). F1 continua futura. Registros anteriores preservados. Só documentação. |
| 7.0 (revisão) | 10/11/2026 (continuidade após a Sino 6.12) | **Registro de continuidade** em 15.3 ("Situação geral após a Sino 6.12"): última versão publicada, commits de publicação e de encerramento, etiqueta `sino-6.12`, resumo funcional da 6.12, banco pessoal v11, testes e validações. Lista do que continua pendente (Sino 6.13 com D7 e D8; F1 (indicação "Sino 6.14" tratada como previsão sujeita a revisão), com a revisão das regras diante da 6.12; orientações da autora de 10/11/2026 (telas primeiro; Supercontas em uma das últimas fases, com preparação gradual da interface sem ativar a funcionalidade); E13 suspensa; E14–E15; E16–E18 com v12; M13; 13.4), sem nova decisão e sem nova ordem de prioridade. Registros anteriores preservados. Só documentação. |
| 7.0 (revisão) | 10/11/2026 (encerramento da implantação da Sino 6.12) | **Implantação da Sino 6.12 encerrada.**<br>• Publicada no GitHub com a etiqueta anotada `sino-6.12`; `main` e `origin/main` sincronizadas no mesmo commit.<br>• Integração por fast-forward e migração controlada do banco pessoal para a v11 (`migrar_schema_v11`, 38/38, com backup automático).<br>• Testes automáticos 1.894/1.894; validação manual da autora 24/24 (banco fictício) e 14/14 (banco pessoal).<br>• Banco pessoal na v11, íntegro e sem alteração nos dados desde a migração; sete backups automáticos e quatro cópias de recuperação preservados.<br>• Pendências em 13.4, inclusive D7 e D8, para avaliação na Sino 6.13.<br>ERS v7.0 (15.2, 15.3 e histórico) e notas da versão. Registros anteriores preservados. Só documentação; etiqueta `sino-6.12` inalterada. |
| 7.0 (revisão) | 10/11/2026 (publicação da Sino 6.12) | **Sino 6.12 publicada** no GitHub em 10/11/2026.<br>• A branch `integracao/sino-6.12` foi levada à `main` por fast-forward (13 commits, sem merge).<br>• Banco pessoal migrado da v10 para a v11 por chamada explícita a `migrar_schema_v11` (38/38), com backup automático pré-v11.<br>• Primeira abertura com o banco pessoal aprovada pela autora (14/14), sem alteração nos dados.<br>• Etiqueta anotada `sino-6.12` no commit que registra a publicação.<br>Situação atualizada em 13.4, 15.2 e 15.3, com os registros anteriores preservados. Só documentação. |
| 7.0 (revisão) | 08/11/2026 (Sino 6.12, documentação da integração; não publicada) | **Sino 6.12 preparada para integração.**<br>• Regras documentadas no novo anexo versionado [sino-6.12-regras.md](sino-6.12-regras.md), com a nova seção 5.55 apontando para ele.<br>• Migração **v11** documentada (9.3).<br>• Numeração revista em 9.1, com o registro anterior preservado: **v11 = Sino 6.12** e **v12 reservada a Comprovantes e Remoções pendentes**. Também ajustados CT155, CT156, 11.2, T6 e E16 (15.1).<br>• Novos CT178–CT181.<br>• Pendências da 6.12 em 13.4.<br>• Situação em 15.2 e 15.3: Etapas 1 a 5 concluídas, testes técnicos 1.894/1.894, 38/38, 27/27, 87/87, 185/185 e 119/119, e aprovação manual da autora 24/24.<br>Sem integração na `main`, sem migração do banco pessoal, sem etiqueta e sem publicação. Sem mudança de código, testes ou dependências. |
| 7.0 (revisão) | 07/11/2026 (encerramento da Sino 6.12 experimental; não publicada) | Etapa funcional experimental da **Sino 6.12** concluída, com commit local e etiqueta `sino-6.12-experimental` só no clone experimental, sem remoto. Suíte completa **1.894/1.894**, regressão 990/990, isolamento 53/53, 63 itens protegidos preservados. Validação manual da autora em três rodadas, concluída nos cenários executados; os não executados continuam pendentes. Registro em [sino-6.12-experimental.md](sino-6.12-experimental.md). Integração, publicação e migração do banco pessoal **não autorizadas**. |
| 7.0 (revisão) | 07/11/2026 (Sino 6.12, ambiente experimental; não publicada) | **Limite da descrição reduzido de 1.000 para 250 caracteres** por decisão da autora (5.45, com atualização datada; texto da Sino 6.5 preservado). Atualizados RF32/RF33 na rastreabilidade e CT133. Registrada em 15.2 a Sino 6.12, em preparação, com o planejamento da 6.13 e da 6.14/F1. As demais regras da 6.12 (parcelamentos, recorrências fixas e variáveis, conversões, v11) continuam documentadas no ambiente experimental e entram nesta ERS na integração. Sem publicação. |
| 7.0 (revisão) | 02/11/2026 (encerramento da implantação da Sino 6.11) | **E5D concluída, aprovada:** primeira execução da Sino 6.11 com o banco pessoal da autora, com login, Início, navegação entre meses e a nova tela Nova conta confirmados por ela. Banco na versão 10, íntegro (`integrity_check` e chaves estrangeiras sem problemas), sem migração e sem alteração de registros financeiros; a única gravação da sessão foi a troca voluntária do tema, de Claro para Escuro, em Ajustes. Backups e cópias de recuperação preservados. A primeira abertura, que o registro da publicação deixava para autorização da autora, fica concluída; **implantação da Sino 6.11 encerrada**. Atualizados 15.2 e 15.3 (registros anteriores preservados). Sem mudança de requisitos, código, testes, schema ou dependências; etiqueta `sino-6.11` inalterada. |
| 7.0 (revisão) | 02/11/2026 (publicação da Sino 6.11) | **Sino 6.11 publicada** no GitHub em 02/11/2026: a branch `integracao/sino-6.11` foi levada à `main` por fast-forward (cinco commits da integração e este registro), com a etiqueta anotada `sino-6.11` neste commit (identificador no histórico do Git); só a `main` e essa etiqueta foram publicadas. Avaliação manual da versão integrada aprovada pela autora, inclusive a quebra de linha do resumo da Recorrência em 320 px (13.4 (c) atualizada). Atualizados 2.1, 8, RNF14, P46, 13.4, 15.2 e 15.3 (registros anteriores preservados). Sem mudança de requisitos, código, testes, schema, dependências ou textos legais; suíte 1.615/1.615; limitações herdadas da 6.10 mantidas em 13.4. O banco pessoal não precisa de migração (v10); a primeira abertura da 6.11 com ele depende de autorização da autora. |
| 7.0 (revisão) | 02/11/2026 (Sino 6.11, documentação; não publicada) | **Nova tela Nova conta** documentada para a **Sino 6.11** (P46): seção 8 (Nova conta no padrão de Editar, diálogo "Configurar recorrência", resumo com quebra de linha), atualização de RNF14, CT172–CT177 e atualizações em 1, 2.1, 13.4, 15.1, 15.2 e 15.3. Sem regra nova, sem requisito funcional novo e sem migração. Suíte 1.615/1.615. |
| 7.0 (revisão) | 30/10/2026 (publicação da Sino 6.10) | **Sino 6.10 publicada** no GitHub em 30/10/2026: a branch `integracao/sino-6.10` foi levada à `main` por fast-forward (sete commits da integração e este registro), com a etiqueta anotada `sino-6.10` neste commit (identificador no histórico do Git); só a `main` e essa etiqueta foram publicadas. Atualizados 15.2 e 15.3 (registros anteriores preservados). Sem mudança de requisitos, código, testes, schema ou textos legais; suíte 1.595/1.595; ressalvas de 13.4 mantidas. O banco pessoal **não** foi migrado: a migração v9 → v10 acontece na primeira abertura da 6.10 (9.2) e depende de autorização da autora. |
| 7.0 (revisão) | 30/10/2026 (Sino 6.10, complemento documental; não publicada) | Decisões da autora sobre as pendências da documentação da 6.10: **D8-A / P45** nova **versão de 30/10/2026 da Política de Privacidade**, relevante (itens 2, 3, 6, 8 e 10: registros de pagamento, correções, estornos, exclusão e backups), com novo aceite no próximo login pelo mecanismo existente e o resumo aprovado pela autora; texto vigente em `backend/documentos.py`, histórico de versões e `docs/legal/politica-de-privacidade_2026-10-30.md`; Termos inalterados; **D8-B** `Modelagem_Banco_de_Dados_v2.md` marcado como documento histórico, sem reescrever o conteúdo; **D8-C** A1/A2/A3 mantidas adiadas, caminho indireto descrito sem ser a solução escolhida. Atualizados 5.54, 13.1 (P45), 13.4 (a), (g) e (h), 15.2 e 15.3. Sem mudança de regras financeiras, schema ou migração. Suíte 1.595/1.595 (dois testes novos de versões). |
| 7.0 (revisão) | 30/10/2026 (Sino 6.10, documentação; não publicada) | **Pagamentos parciais** documentados para a **Sino 6.10** (P44): regra 5.54 (registro, quitação, estorno, correção e exclusão de registros, contas legadas, Editar, recorrências com opção D, **exceção H2 à 5.1** e I1–I4, D2 e a limitação de ordenação, exclusões e totais); migração **v10** (9.2) e comprovantes passando à v11 (9.1); RF06–RF08, RF12, RF17, RF20–RF24, RF27, RF29 e RF31 alterados; RF50–RF52; CT159–CT171; 8, 11.2, 12, 13.4, 15.1–15.3. Ressalvas: data de conta legada sem acesso direto (A1/A2/A3 adiadas), validação manual parcial, Orca não executado, RNF06 no pior caso, `medir_desempenho.py` incompatível, backup pré-v5 com schema v4.1, Política sem menção aos pagamentos individuais (classificação pendente). Suíte 1.593/1.593. |
| 7.0 (revisão) | 24/10/2026 (publicação da Sino 6.9.1) | **Sino 6.9.1 publicada** no GitHub em 24/10/2026, num único commit na `main` (identificador no histórico do Git), com as alterações das revisões de 24/10/2026 abaixo (setas de mês e de ano, grupos A a E de RNF14, medição de RNF03/RNF06 na janela real e ajustes finais). Suíte completa: **1.302 testes executados e aprovados**, sem falhas nem erros. Atualizados 15.2 (Sino 6.9.1), RNF14, 5.52 e a pendência das setas de mês (indicação da publicação, com os registros anteriores preservados), as [notas da versão](notas-da-versao.md) e o README. Nenhuma etiqueta criada no Git. RNF14 continua **parcialmente atendido**; RNF06 continua **não atendido no pior caso** (13.4). Sem migração, sem mudança de regras; Sino não liberado ao público. |
| 7.0 (revisão) | 24/10/2026 (ajustes finais da candidata, não publicados) | Ajustes de manutenção autorizados pela autora depois da auditoria final da candidata **Sino 6.9.1** (não publicada). **Testes:** na validação anterior, depois dos grupos A–E, a suíte completa (`.venv/bin/python -m unittest discover tests`) teve **1.301 testes executados e 1.301 aprovados, sem falhas nem erros**; nesta rodada, com um teste novo para o limite do auxiliar `fechar_dialogos()` dos testes do grupo A (no máximo 3 diálogos, com falha explícita se algum continuar aberto), a nova execução teve **1.302 testes executados e 1.302 aprovados, sem falhas nem erros**. Também: comentário de 5.52 em `backend/main.py` só reformatado, sem mudança de código; indicação, em RNF14 e no histórico, de que os registros antigos de "não tratado" sobre as ações das linhas de Início foram superados pelo grupo A, com os registros preservados; resumo da candidata no README. RNF14 continua parcialmente atendido, com as pendências registradas; limitação de RNF03/RNF06 no pior caso mantida (13.4). Sem mudança de requisitos, regras ou interface; alterações locais, sem commit nem publicação. |
| 7.0 (revisão) | 24/10/2026 (grupo A de acessibilidade, não publicado) | Correção autorizada pela autora para a candidata **Sino 6.9.1** (não publicada): **RNF14**, com nome acessível nas ações das linhas de contas de Início (editar e marcar como paga ou pendente), com o nome da conta, o vencimento da ocorrência e, só entre contas de mesmo nome e mesmo vencimento, a posição na lista ("1 de 2"); alternativa E2, sem a caixa de 40 px, com 12 controles por linha e botões de 40 × 40 pelo próprio `IconButton`; limite de 370 px de 5.52 mantido; aparência idêntica antes e depois nos temas Claro e Escuro. Atualizados RNF14 e 5.52. RNF14 continua parcialmente atendido, com as demais pendências; limitação de RNF03/RNF06 no pior caso mantida (13.4). Sem migração, sem mudança de regras; alterações locais, sem commit nem publicação. |
| 7.0 (revisão) | 24/10/2026 (auditoria de acessibilidade e correções pontuais, não publicadas) | Auditoria AT-SPI de leitura e correções pontuais autorizadas pela autora para a candidata **Sino 6.9.1** (não publicada): **RNF14**, com nome acessível em botões só de ícone (voltar, calendário, ações das categorias, setas de período do Gráfico) e nomes distintos nos dois "Editar" de Ajustes; aparência idêntica antes e depois nos temas Claro e Escuro. Ações das linhas de contas de Início **não tratadas** (aumentariam os controles por linha; decisão pendente) *(superado pelo grupo A; ver a linha acima)* e demais pendências de acessibilidade registradas em RNF14. Limitação de RNF03/RNF06 no pior caso mantida (13.4). Atualizado RNF14. Sem migração, sem mudança de regras; alterações locais, sem commit nem publicação. |
| 7.0 (revisão) | 24/10/2026 (correção complementar, não publicada) | Correção complementar autorizada pela autora: **RNF14**, com nome acessível nas setas de ano do diálogo de mês e ano ("Ano anterior" e "Próximo ano"), verificado pelo AT-SPI em cópia isolada e com aparência idêntica antes e depois nos temas Claro e Escuro; foco pelo Tab e leitor de tela real não testados. Atualizado RNF14. Limitação de RNF03/RNF06 no pior caso mantida como registrada (13.4), por decisão da autora. Sem migração, sem mudança de regras; alterações locais, sem commit nem publicação. |
| 7.0 (revisão) | 24/10/2026 (rodada de melhorias pequenas, não publicada) | Rodada autorizada pela autora, fora das entregas E1–E18: **RNF14**, com nome acessível nas setas de mês de Início ("Mês anterior" e "Próximo mês"), verificado pelo AT-SPI em cópia isolada, incluindo os 12 meses do diálogo, e leitor de tela real não testado; **RNF03 e RNF06** medidos também na janela real, atendidos no cenário distribuído e **não atendidos no pior caso** de 1.000 contas num único mês (13.4; [desempenho-v6.md](desempenho-v6.md)); consistência documental (coluna de versão de E9 e E10 em 15.3; comentário do limite da descrição no código). Atualizados RNF14, 13.4 e 15.3. Sem migração, sem mudança de regras; alterações locais, sem commit nem publicação; versão do app a definir pela autora. *(Definida depois como candidata Sino 6.9.1, não publicada; ver as linhas acima.)* |
| 7.0 (revisão) | 24/10/2026 (suspensão da E13) | **E13 (M14) suspensa temporariamente** por decisão da autora, depois de diagnósticos somente de leitura (APK Android pessoal como experimento; compatibilidade do Flet 0.86.5, das dependências e da `cryptography`; dados, assinatura e distribuição no Android). Aprovadas D1–D3; D5 e demais decisões pendentes. Novo documento [E13_M14_continuidade.md](E13_M14_continuidade.md); estado "Suspensa" acrescentado à legenda de 15.3; atualizados 13.4 (M14) e 15.3 (E13 separada de E14–E18 e F1, que seguem pendentes). Sem mudança de requisitos, código ou dependências; nenhuma versão nova do app; Sino não liberado ao público. |
| 7.0 (revisão) | 23/10/2026 (publicação da Sino 6.9) | **Sino 6.9 publicada** no GitHub em 23/10/2026: correção da **E11 (M3)** no commit `1141d68b84b23e09a5a1dfd98217fe4120f3abd7` e **E12 (M7)** no commit `6e3241ce87c637fa911797989616fdf972ffc9b6`, em commits separados. Suíte completa depois da A2: **1264/1264** aprovados, sem falhas, erros nem testes ignorados; validação manual F9 concluída (verificações do Claude com capturas e registros; 31 categorias no Escuro e barra de rolagem confirmadas manualmente pela autora). E11 e E12 concluídas, com as ressalvas e limitações registradas em 15.3. Atualizados 15.2 (Sino 6.9) e 15.3 (E11, E12; registros anteriores preservados). Sem mudança de requisitos ou decisões; E13 a E18 e F1 pendentes; revisão jurídica pendente; Sino não liberado ao público. |
| 7.0 (revisão) | 23/10/2026 (E12, Sino 6.9 em preparação) | **E12 (M7)** implementada e validada, **não publicada**: comparativo por categoria com um gráfico por categoria (alternativa A2), larguras individuais, escala compartilhada, valores acima das colunas, rótulos acessíveis com aviso, rolagem híbrida e espaços de 5 e 10 px (5.48). Testes específicos 126/126 depois da A2; suíte completa 1256/1256 executada antes da A2, ainda não repetida. Validação manual (F9) concluída em cópia isolada com dados fictícios — verificações do Claude com capturas e registros; 31 categorias no Escuro e barra de rolagem confirmadas manualmente pela autora, sem evidência técnica adicional. Limitações conhecidas em 15.3 (E12). Atualizados 5.48, RNF09, RNF14, 15.2 (Sino 6.9) e 15.3 (E12). Revisão final, commit e publicação (F11) pendentes; Sino não liberado ao público. |
| 7.0 (revisão) | 23/10/2026 (correção da E11, Sino 6.9 em preparação) | Correção da **E11 (M3)** na Sino 6.9 (decisão D4 da autora), **não publicada**: variante EB (`MergeSemantics`) nos meses do diálogo, reunindo nome acessível, papel de botão e estado "selecionado" num único elemento focável; nome acessível do botão de abertura no próprio botão, atualizado a cada navegação; varredura de contraste com o fundo dos botões. Sem migração. Testes automatizados 1197/1197; validação manual 1–6 aprovada (relato da autora); teste 7 (AT-SPI) **parcialmente aprovado**, sem verificação direta dos nomes e do estado "selecionado" dos 12 meses do diálogo, hipótese de limitação do Flet/Flutter no Linux não confirmada e sem teste com leitor de tela real; acessibilidade integral do diálogo **não** declarada aprovada. Evidência bruta não preservada; resultado consta do checkpoint de 22/10/2026. Registrada a pendência anterior das setas de mês sem nome acessível, fora da correção. Atualizados 5.44, RNF14, 15.2 (Sino 6.9) e 15.3 (E11; registros anteriores preservados). E12 não iniciada; commit e publicação pendentes; Sino não liberado ao público. |
| 7.0 (revisão) | 16/10/2026 (publicação da Sino 6.8) | **Sino 6.8 publicada** no GitHub em 16/10/2026, no commit `cc2395c24d9435e8ca1ea511ffab73abf5a0f13a` (`feat: release Sino 6.8 invisible characters and narrow account rows`): **E9 (M1)** e **E10 (M11)** concluídas numa publicação conjunta (critérios de 11.1), com 1188 testes automatizados aprovados e validação manual 15/15 informada pela autora; continua registrada a ressalva de que a tentativa específica com U+200B (espaço de largura zero) no Cadastro não teve confirmação manual independente (caso coberto pelos testes automatizados). Atualizados 15.2 (Sino 6.8) e 15.3 (E9, E10; registros anteriores preservados). Sem mudança de requisitos ou decisões: Termos de Uso inalterados (a observação sobre "não pode conter espaços" continua dependendo da autora, 5.53); E4 continua concluída em produção restrita, com P43 **não atendida** (risco aceito só para essa produção); M8 para terceiros continua adiada; revisão jurídica pendente; M13 candidata; E12–E18 e F1 pendentes; Sino não liberado ao público. |
| 7.0 (revisão) | 16/10/2026 (validação da Sino 6.8) | **Validação manual da Sino 6.8 concluída** pela autora em 16/10/2026: **15/15 testes aprovados** (E9 e E10, numa cópia isolada com banco próprio, dados fictícios e serviço de códigos desativado), com os 1188 testes automatizados aprovados e nenhuma falha de implementação confirmada; a tentativa específica com U+200B (espaço de largura zero) no Cadastro não teve confirmação manual independente; esse caso está coberto pelos testes automatizados. **E9 (M1)** e **E10 (M11)** registradas como implementadas e validadas; Sino 6.8 **aguardando publicação** (commit e publicação no GitHub pendentes na data deste registro). Atualizados 5.52 (largura aprovada), 15.2 (Sino 6.8) e 15.3 (E9, E10; registros anteriores preservados). Sem mudança de requisitos, código ou Termos de Uso: a observação sobre o texto dos Termos ("não pode conter espaços") continua valendo e depende da autora (5.53); E4 continua concluída em produção restrita, com P43 **não atendida** (risco aceito só para essa produção); M8 para terceiros continua adiada; revisão jurídica pendente; M13 candidata; E12–E18 e F1 pendentes; Sino não liberado ao público. |
| 7.0 (revisão) | 16/10/2026 (E9 + E10) | **E9 (M1)** e **E10 (M11)** implementadas para publicação conjunta como **Sino 6.8** (em preparação): limpeza única do e-mail nas extremidades, mensagens para invisíveis no meio do e-mail e nas pontas da senha, senhas novas sem os 31 caracteres da lista E1 (5.40–5.42, CT119–CT125); linhas de conta empilhadas em janelas estreitas (5.52, CT150; largura registrada em 5.52). 1188 testes do aplicativo aprovados (42 novos: 29 da E9 em `tests/test_espacos_m1.py` e 13 da E10 em `tests/test_linhas_estreitas.py`; mensagens e casos de cinco testes anteriores atualizados para as regras 5.41 e 5.42), em bancos temporários, sem rede e com bloqueio de acesso ao banco real e aos backups; os testes da E10 são **estruturais** (controles criados pela interface); a quebra real das linhas e a aparência só se conferem na validação manual, porque o ambiente não tem tela virtual para capturas automáticas. **Validação manual pendente**; commit e publicação pendentes. Observação: os Termos de Uso vigentes dizem que a senha "não pode conter espaços"; com a 5.42, ela também não pode conter caracteres invisíveis. O texto **não** foi alterado (mudança nos Termos segue a 5.53 e depende da autora). Atualizados 5.52, 15.2 (Sino 6.8) e 15.3 (E9, E10). Sem mudança nas demais decisões: E4 concluída em produção restrita (P43 **não atendida**, risco aceito só para essa produção); M8 para terceiros adiada; revisão jurídica pendente; M13 candidata; E12–E18 e F1 pendentes; Sino não liberado ao público. |
| 7.0 (revisão) | 16/10/2026 (publicação da Sino 6.7) | **Sino 6.7 publicada** no GitHub em 16/10/2026, no commit `feat: release Sino 6.7 calendars and month selector`: **E8 (M6)** e **E11 (M3)** concluídas numa publicação conjunta (critérios de 11.1), com 1146 testes automatizados aprovados e validação manual 24/24 (E8: 11/11; E11: 13/13) informada pela autora. Atualizados 15.2 (Sino 6.7) e 15.3 (E8, E11; registros anteriores preservados). Sem mudança de requisitos ou decisões: máscara automática de barras não adotada; E4 continua concluída em produção restrita, com P43 **não atendida** (risco aceito só para essa produção); M8 para terceiros continua adiada; revisão jurídica pendente; M13 candidata; E9, E10, E12–E18 e F1 pendentes; Sino não liberado ao público. |
| 7.0 (revisão) | 16/10/2026 (validação E8 + E11) | **Validação manual da Sino 6.7 concluída**: 24/24 testes aprovados (E8: 11/11; E11: 13/13), conforme resultados informados pela autora após a execução manual em cópia isolada com dados fictícios; nenhuma anomalia identificada; teste 23 feito com a janela reduzida manualmente para cerca de 380 px. Atualizados 15.2 (Sino 6.7) e 15.3 (E8, E11; registro parcial anterior preservado). Sem mudança de código, testes ou decisões: máscara automática de barras não adotada; seleção do mês aplicada na hora; faixa de anos com o ano exibido; setas de mês livres. Sino 6.7 continua **em preparação** (commit e publicação pendentes); E4 concluída em produção restrita; M8 para terceiros continua adiada. |
| 7.0 (revisão) | 16/10/2026 (E8 + E11) | **E8 (M6)** e **E11 (M3)** implementadas para publicação conjunta como **Sino 6.7**: calendários em português com textos próprios, digitação dd/mm/aaaa pelo lápis e número do dia de hoje legível em todos os estados (5.47, CT135); seletor de mês e ano em Início, com faixa de anos, destaques, "Mês atual" e geração só depois de escolher um mês (5.44, CT128–CT132). Decisão da autora (16/10/2026): a faixa de anos inclui o ano exibido (5.44). Máscara automática de barras na digitação (por exemplo, `25122026` → `25/12/2026`) analisada a pedido da autora e **não adotada** nesta versão: o campo aberto pelo lápis é interno ao calendário nativo (DatePicker) do Flet 0.86.5, que não oferece filtro, máscara nem evento de digitação; a digitação continua em **dd/mm/aaaa**, com barras (5.47). 1146 testes do aplicativo aprovados (35 novos: 10 da E8 e 25 da E11), em bancos temporários, sem rede e com bloqueio de acesso ao banco real e aos backups; validação manual em cópia isolada (banco próprio, serviço de códigos desativado, duas usuárias fictícias, temas Claro e Escuro): **13 de 24 testes com aprovação individual** (1–11 da E8; 12 e 13 da E11: abertura pelo mouse, inclusive o contorno do mês atual quando também é o período exibido, e pelo teclado); testes 14–24 sem resultados individuais documentados; **nenhuma anomalia relatada**. **E7 concluída**: Sino 6.6 publicada em `de06c4eaa2990cfb34a94d55da62a73d896f4e00` (registro anterior de publicação pendente preservado). Atualizados 5.44, 5.47, 15.2 (Sino 6.6 publicada; Sino 6.7 prevista) e 15.3 (E7, E8, E11). Sino 6.7 **não publicada** na data deste registro (commit e publicação pendentes). Sem mudança nas demais decisões: E4 encerrada com P43 **não atendida** (risco aceito só para a produção restrita); M8 aberta e envio de códigos a terceiros adiado; revisão jurídica pendente; M13 candidata; E9, E10, E12–E18 e F1 pendentes; Sino não liberado ao público. |
| 7.0 (revisão) | 16/10/2026 (E7) | **E7 (M2)** implementada e validada como **Sino 6.6**: orientação "Registre suas primeiras contas e tenha tudo sob controle." para o usuário sem nenhuma conta (5.43, CT126), sem clique e sem aparência de sucesso; mês vazio de quem tem contas como antes (CT127); contraste nos dois temas (RNF09); nova consulta `usuario_tem_contas`, sem migração; 1111 testes aprovados (14 novos); 7/7 cenários manuais em cópia isolada. **E6 concluída**: Sino 6.5 publicada em `3fc862b9fae5bd8fa787553b1d7f55dc41113e1c` (registro anterior de publicação pendente preservado). Atualizados 15.2 (Sino 6.5 publicada; Sino 6.6) e 15.3 (E6, E7). Commit e publicação da E7 pendentes na data deste registro. Sem mudança de requisitos nem de decisões: P43 continua **não atendida** (risco aceito só para a produção restrita); M8 aberta; revisão jurídica pendente; M13 candidata; E8–E18 e F1 pendentes; Sino não liberado ao público. |
| 7.0 (revisão) | 16/10/2026 (E6) | **E6 (M4)** implementada e validada como **Sino 6.5**: descrição de até 1000 caracteres percebidos (5.45, CT133), campo de 2 a 8 linhas com rolagem interna, contador "x/1000"; normalização, recusa sem corte, aviso e som preservados; sem migração; 1097 testes aprovados (15 novos); 7/7 cenários manuais (30/30 verificações) em cópia isolada. **E5 concluída**: Sino 6.4 publicada em `c2961587d7f7868efcb7b58ade1e7f73cf8178b3` (registro anterior de publicação pendente preservado). Atualizados 15.2 (Sino 6.4 publicada; Sino 6.5) e 15.3 (E5, E6). Commit e publicação da E6 pendentes na data deste registro. Sem mudança de requisitos nem de decisões: P43 continua **não atendida** (risco aceito só para a produção restrita); M8 aberta; revisão jurídica pendente; M13 candidata; E7–E18 e F1 pendentes; Sino não liberado ao público. |
| 7.0 (revisão) | 16/10/2026 (E5) | **E5 (M5)** implementada e validada como **Sino 6.4**: contador do nome do usuário oculto no Cadastro e em Editar nome (5.46, CT134), com limite, recusa, "Limite atingido", som e tratamento de nome antigo preservados; 1082 testes aprovados (12 novos); 7/7 cenários manuais aprovados em cópia isolada; sem migração. Atualizados 15.2 (Sino 6.4; Sino 6.3 publicada em `a57d73f`) e 15.3 (E5). Commit e publicação pendentes na data deste registro. Sem mudança de requisitos nem de decisões: P43 continua **não atendida** (risco aceito só para a produção restrita); M8 aberta; revisão jurídica pendente; M13 candidata; E6–E18 e F1 pendentes; Sino não liberado ao público. |
| 7.0 (revisão) | 16/10/2026 | Revisão documental: **registro formal da Sino 6.3** (E4; código já publicado até `db00f44`; encerramento operacional em 15/10/2026, com ressalvas; sem nova implantação, abertura ao público ou ampliação dos destinatários); 15.2 com as versões publicadas (6.0, 6.1, 6.2 e 6.3) e a proposta de etiquetas registrada como não aplicada; 15.3 (E4) com a versão; estados atualizados sem reescrever o histórico: 2.1 e 13.4 (M9 aplicada na E1, `58b4382`), T10 (produção restrita em 15/10/2026), 13.4 (M12: textos de 06/10 e 13/10 publicados; revisão jurídica e textos da M10 pendentes; M8: lançamento formal da versão cumprido). Sem mudança de decisões: P43 continua **não atendida** (risco aceito só para a produção restrita); M8 aberta; revisão jurídica pendente; M13 candidata; E5–E18 e F1 pendentes; Sino não liberado ao público. |
| 7.0 (revisão) | 15/10/2026 (encerramento) | **E4 encerrada formalmente pela autora** (produção restrita concluída e validada; envio real funcionando para os destinatários autorizados). P43 continua **não atendida**, com risco aceito só para a produção restrita; M8 aberta; Sino não liberado ao público. Pendências futuras registradas (desempenho e P43, limites e abuso, observabilidade, M8-A, M8-F, M12, DMARC de `envios`, ampliação dos destinatários, lançamento formal da versão do app); contratação paga só como possibilidade futura, não aprovada. Atualizados 13.4 e 15.3. |
| 7.0 (revisão) | 15/10/2026 (fim da noite) | E4/M8: limpeza de segurança concluída (cópia de recuperação criptografada confirmada, com cópia externa; segredos locais removidos; `wrangler logout`; 14 registros locais do Wrangler removidos) e decisão 9 (DMARC) atendida para a produção restrita (`_dmarc.appsino.com.br` restaurado com `p=reject`; `envios` com `p=none`). P43 continua não atendida (risco aceito só para a produção restrita). Atualizados 13.4 (M8) e 15.3 (E4). M8 não concluída; E4 com encerramento formal a decidir. |
| 7.0 (revisão) | 15/10/2026 (noite) | Produção restrita (E4/M8) **implantada e validada**: segredos novos gerados pela autora; commit B (`db00f44`: URL de produção e chave pública `prod-1` no app; 1070/1070); deploy pela autora (Workers Free, Resend Free, dois destinatários); teste de fumaça 403; primeiro cadastro definitivo (ref8); CT138 cumprido; decisão 8 (expiração no serviço) cumprida; 2 envios Delivered; P43 com critério original não atendido e risco aceito só para a produção restrita. Atualizados P43, 13.4 (M8) e 15.3 (E4). Pendentes: decisão 9, lançamento formal da versão do app, guarda das cópias de recuperação, limpeza dos segredos locais, `wrangler logout`, reavaliações antes de terceiros. E4 com encerramento formal a decidir. |
| 7.0 (revisão) | 15/10/2026 | Produção restrita (E4/M8): decisões 5 (segredos: Workers Secrets, KID `prod-1`, cópias de recuperação da `CHAVE_HMAC` e da semente Ed25519, `.env` no `.gitignore`) e 6 (observabilidade desligada, como no T2) aprovadas e implementadas localmente: `wrangler.jsonc` de produção completo, teste de configuração, ferramenta `producao_segredos.py` (sem segredos reais gerados); serviço 260/260, app 1064/1064, dry-run local 70,72 KiB. Subdomínio pretendido `appsino` (sujeito à disponibilidade); segundo endereço da autora na lista para o CT138. Sem commit, sem deploy. P43 continua não atendida. E4 não concluída. |
| 7.0 (revisão) | 14/10/2026 | Produção restrita (E4/M8): decisões 1 a 4 da autora registradas, 5 a 9 pendentes; otimização O1 registrada (commit `981d1e8`: assinatura Ed25519 pela WebCrypto nativa; equivalência em 200 casos e integração no `workerd`; serviço 254/254, app 1034/1034; pacotes cerca de 46% menores no dry-run local, sem comprovar ganho de CPU; teste de carga local intermitente, 1 de 3 antes e depois); P43 com atualização (pendente de medição real); 13.4 (M8) e 15.3 (E4) atualizadas; item 8 das propostas atualizado (pasta pessoal deixou de ser repositório Git; cópias preservadas). Sem deploy. E4 não concluída. |
| 7.0 (revisão) | 14/10/2026 | T2 encerrado: oito envios Delivered; métricas finais agregadas registradas; cópia, Worker, chave da Resend, segredos, sessão e registros locais do Wrangler removidos; DMARC `p=none` de `envios` mantido; ausência do `p=reject` do domínio principal em investigação; 13.4 (M8) e 15.3 (E4) atualizadas. Critérios da E4 avaliados sem alteração: E4 não concluída (faltam produção restrita e configuração da versão do app). |
| 7.0 (revisão) | 14/10/2026 | Testes do T2 concluídos (quatro envios em 14/10, oito no T2): invalidação do código antigo, esgotamento das tentativas e conteúdo dos e-mails aprovados; expiração aprovada em parte (recusa local do app; serviço coberto pelos testes automáticos); alteração de e-mail fora do T2 por decisão da autora; passo 11 cumprido com ressalvas; 13.4 (M8) e 15.3 (E4) atualizadas. E4 não concluída até a desmontagem e o registro final. |
| 7.0 (revisão) | 14/10/2026 | Revisão documental do T2: 13.4 (M8) corrigida (envio real só no T2 restrito; reenvio aprovado em parte; recuperação neutra aprovada; pendências completas; reinício de 14/10 e estado do Worker não confirmado depois de 13/10; conferências antes do envio registradas conforme a evidência); P43 com tempo de CPU e erros 1102 não auditados individualmente; 15.3 (E4) com os pendentes. E4 não concluída. |
| 7.0 (revisão) | 13/10/2026 | T2 implantado e testado em uso restrito (quatro envios reais; resultados, DNS/DNSSEC/DMARC, painéis e métricas registrados nas propostas); P43 (caso 8: critério original não atendido; critério operacional revisado); 13.4 (M8) e 15.3 (E4) atualizadas; E4 em andamento, encerramento do T2 até 20/10/2026. |
| 7.0 (revisão) | 13/10/2026 | P42: preparação técnica do T2 no código (Reply-To, rodapé, remetente obrigatório, entrada com token, `wrangler.t2.jsonc`, ferramentas dos segredos e da cópia isolada, auditoria e correções de segurança); 13.4 (M8) e 15.3 (E4) atualizadas; sem deploy nem envio real. Corrigido em 13.4: os textos de 13/10/2026 já estão publicados (65a6b9d). |
| 7.0 (revisão) | 13/10/2026 | P41: versão de 13/10/2026 dos Termos e da Política, relevante nos dois, em preparação para o T2 da E4 (serviço real em fase restrita, Cloudflare, Resend, retenção, transferência internacional, contato); 5.53, 13.4 (M8) e 15.3 (E4) atualizadas: T1 encerrado, T2 não iniciado, envio real desativado. |
| 7.0 (revisão) | 08/10/2026 | P40: ambiente remoto de testes separado aprovado (envio fictício sem Resend, token, até 7 dias após o deploy); T0 implementado, validado e revisado localmente (sem deploy; commit local, sem push); horários do roteiro conforme os limites; caso de IP pendente de validação remota. |
| 7.0 (revisão) | 08/10/2026 | E4 (preparação): domínio de envio verificado; remetente, Reply-To e contato de suporte e de dados pessoais aprovados; linha de ajuda nos e-mails; conta da Cloudflare criada; rastreamento da Resend não confirmado; plano do ambiente remoto de testes proposto (sem deploy). |
| 7.0 (revisão) | 07/10/2026 | E3 concluída e publicada no GitHub como Sino 6.2 (validação manual na demonstração do commit a76da70; CT157 e CT158 só por testes automáticos); serviço de códigos sem deploy, sem envio real e sem liberação para terceiros. |
| 7.0 (revisão) | 07/10/2026 | P39: decisões da E3 (restrição de destinatários, contrato v1.1); 5.49 com as regras técnicas e os limites aceitos; CT157 e CT158; E3 implementada, aguardando revisão e validação (Sino 6.2 candidata, não publicada). |
| 7.0 (revisão) | 06/10/2026 | E2 concluída e publicada como Sino 6.1 (926 testes; validação visual aprovada); banco principal na v9 (ref7). |
| 7.0 (revisão) | 06/10/2026 | P38: versão de 06/10/2026 dos Termos e da Política, relevante; usuários existentes aceitam a nova versão. |
| 7.0 (revisão) | 06/10/2026 | P37: decisões da E2 (versão inicial, aceites anteriores sem versão atribuída, `docs/legal/`); E1 concluída; E2 implementada, não publicada. |
| 7.0 (revisão) | 06/10/2026 | P36: licença MIT + Commons Clause v1.0 (textos oficiais), substituindo a P35; alcance sobre código, documentos e imagens da autora; histórico MIT até a8302c2; planejamento e licença consolidados num só commit (o commit local 33b8db2, não publicado, foi refeito). |
| 7.0 (revisão) | 06/10/2026 | P35: licença, bloco 2 = caminho A (redistribuição, versões modificadas e lojas só com autorização; compilar e modificar para uso próprio permitidos); rascunho de licença própria e das condições da distribuição oficial. |
| 7.0 (revisão) | 06/10/2026 | P34: licença, bloco 1 = 1A (uso livre; terceiros não podem vender nem comercializar o app ou derivados sem autorização); textos candidatos T1 e T2 em análise. |
| 7.0 (revisão) | 06/10/2026 | P33: ERS v7.0 como planejamento geral em entregas publicadas separadamente (E1–E18, F1); prioridades licença → e-mail → UX → disponibilização (M14, nova) → comprovantes e Faturas; critérios separados para entrega publicada, escopo completo (Sino 7.0) e liberação para terceiros (piloto restrito antes da ampla); numeração das versões do app (Sino 6.1 em diante). Migrações separadas mantidas. |
| 7.0 (planejamento) | 06/10/2026 | P32: M9 (licença) reaberta, antes das entregas de UX; MIT mantida no `LICENSE` até a decisão, com registro histórico preservado. P31: migrações separadas (v9 aceites; v10 comprovantes; Faturas depois, se aprovada) e entregas incrementais com prioridade para a M8. Proposta candidata M13 (Faturas) registrada, sem aprovação, com conflito sobre parcelas e recorrências. Conferência dos provedores da M8. L1 resolvida pela reinicialização do banco da instalação principal. |
| 7.0 | 04/10/2026 | Consolidação do planejamento ([ERS_v7.0_propostas.md](ERS_v7.0_propostas.md)): M1–M8, M10–M12 no escopo; M9 adiada; migração v9 única; distinção entre conclusão em uso restrito (com a M8), entrega parcial e liberação para terceiros (P30). A implementar. |
