# Especificação do CRM de vendas da NovaTech

O que existe na org Salesforce, com os nomes de API exatos. Cada peça está em `force-app/` e entra na org por `sf project deploy`. Os dados vêm do projeto 03 (migração); aqui fica a estrutura.

Princípio: **usar o padrão do Salesforce antes de criar campo novo.** Origem do lead já existe (`LeadSource`), tipo de oportunidade também (`Type`), e a data da última mudança de etapa também (`LastStageChangeDate`).

## 1. Conjunto de valores global

| Rótulo | Nome de API | Valores |
| --- | --- | --- |
| Porte da empresa | `Porte_da_Empresa` | 1-10, 11-50, 51-200, 201-1000, 1000+ |

Global porque Lead e Conta usam a mesma lista: mudou num lugar, muda nos dois.

## 2. Campos

### Lead

| Rótulo | Nome de API | Tipo | Observação |
| --- | --- | --- | --- |
| Origem do lead (padrão) | `LeadSource` | Lista | valores: Google Ads, LinkedIn Ads, E-mail, Webinar, Evento, Indicação, Orgânico |
| Status do lead (padrão) | `Status` | Lista | Novo (padrão), Em qualificação, Descartado, Convertido (status de conversão): os 4 do gerador |
| Porte da empresa | `Porte_da_Empresa__c` | Lista (global) | conjunto `Porte_da_Empresa` |
| Visitas ao site | `Visitas_ao_Site__c` | Número (4, 0) | |
| E-mails abertos | `Emails_Abertos__c` | Número (4, 0) | |
| Participou de webinar | `Participou_de_Webinar__c` | Caixa de seleção | |
| Pediu demonstração | `Pediu_Demonstracao__c` | Caixa de seleção | |
| Score do lead | `Score_do_Lead__c` | Número (3, 0) | preenchido pelo modelo do projeto 14; vendas só lê |

### Conta

| Rótulo | Nome de API | Tipo | Observação |
| --- | --- | --- | --- |
| Porte da empresa | `Porte_da_Empresa__c` | Lista (global) | conjunto `Porte_da_Empresa` |
| Plano | `Plano__c` | Lista | NovaCRM Starter, NovaCRM Pro, NovaCRM Enterprise |
| MRR ativo | `MRR_Ativo__c` | Resumo (soma) | soma de `Assinatura__c.MRR__c` com `Status__c = Ativa`; calculado, não se digita |
| Situação do cliente | `Situacao_do_Cliente__c` | Lista | Ativo, Cancelado |

### Oportunidade

| Rótulo | Nome de API | Tipo | Observação |
| --- | --- | --- | --- |
| Fase (padrão) | `StageName` | Lista | ver seção 3 |
| Tipo (padrão) | `Type` | Lista | valores: Novo negócio, Expansão |
| Motivo da perda | `Motivo_da_Perda__c` | Lista | Preço, Concorrente, Sem orçamento, Sem resposta, Falta de funcionalidade |
| Entrou na etapa em | `Entrou_na_Etapa_em__c` | Data | preenchido pelo Flow 4; a migração grava a data do histórico |
| Dias na etapa atual | `Dias_na_Etapa_Atual__c` | Fórmula (Número, 0 casas) | `TODAY() - BLANKVALUE(Entrou_na_Etapa_em__c, DATEVALUE(BLANKVALUE(LastStageChangeDate, CreatedDate)))` |

`LastStageChangeDate` é preenchida pelo Salesforce e não aceita carga: sem `Entrou_na_Etapa_em__c`, toda oportunidade migrada apareceria com 0 dias na etapa.
| Alerta de parada enviado em | `Alerta_Parada_Enviado_em__c` | Data | preenchido pelo Flow 3, para não alertar todo dia |

### Objeto customizado: Assinatura (`Assinatura__c`)

Cada produto que a conta assina, com o MRR de cada um. Detalhe da Conta (mestre-detalhe: herda o compartilhamento e some com ela). Número automático `ASS-000001`.

| Rótulo | Nome de API | Tipo | Observação |
| --- | --- | --- | --- |
| Conta | `Conta__c` | Mestre-detalhe (Conta) | lista "Assinaturas" na página da conta |
| Produto | `Produto__c` | Pesquisa (Produto) | Starter, Pro, Enterprise ou complemento |
| Oportunidade | `Oportunidade__c` | Pesquisa (Oportunidade) | a venda que gerou a assinatura |
| MRR | `MRR__c` | Moeda (16, 2) | |
| Início | `Inicio__c` | Data | |
| Fim | `Fim__c` | Data | vazio enquanto ativa |
| Status | `Status__c` | Lista | Ativa (padrão), Cancelada: os 2 do gerador |

Por que um objeto e não um campo na conta: a NovaTech vende plataforma e complementos (8 produtos), e uma conta tem várias assinaturas ao mesmo tempo (1.289 para 562 contas no gerador). O MRR digitado na conta, que existia na primeira versão, saiu: um número digitado ao lado de um calculado acaba discordando.

## 3. Etapas da oportunidade

Em Oportunidade → Campos → Fase, deixe ativas só estas, nesta ordem, e desative as padrão em inglês:

| Etapa | Probabilidade | Tipo |
| --- | --- | --- |
| Qualificação | 10% | Aberta |
| Descoberta | 25% | Aberta |
| Proposta | 50% | Aberta |
| Negociação | 75% | Aberta |
| Fechada Ganha | 100% | Fechada / Ganha |
| Fechada Perdida | 0% | Fechada / Perdida |

São as mesmas etapas do gerador (projeto 01), do SQL (09) e do dashboard (10).

## 4. Regras de validação

| Objeto | Nome de API | Fórmula de erro | Mensagem |
| --- | --- | --- | --- |
| Oportunidade | `Motivo_Obrigatorio_na_Perda` | `ISPICKVAL(StageName, "Fechada Perdida") && ISBLANK(TEXT(Motivo_da_Perda__c))` | Informe o motivo da perda. (no campo Motivo da perda) |
| Oportunidade | `Valor_Obrigatorio_na_Proposta` | `CASE(StageName, "Proposta", 1, "Negociação", 1, "Fechada Ganha", 1, 0) = 1 && (ISBLANK(Amount) \|\| Amount <= 0) && (ISNEW() \|\| ISCHANGED(StageName) \|\| ISCHANGED(Amount))` | Informe o valor a partir da etapa Proposta. (no campo Valor) |
| Oportunidade | `Fechamento_Nao_Pode_Estar_no_Passado` | `NOT(IsClosed) && CloseDate < TODAY() && (ISNEW() \|\| ISCHANGED(CloseDate))` | Oportunidade aberta não pode ter data de fechamento no passado. (no campo Data de fechamento) |
| Lead | `Email_ou_Telefone_Obrigatorio` | `ISBLANK(Email) && ISBLANK(Phone)` | Informe e-mail ou telefone. |
| Lead | `Score_Entre_0_e_100` | `NOT(ISBLANK(Score_do_Lead__c)) && (Score_do_Lead__c < 0 \|\| Score_do_Lead__c > 100)` | O score do lead vai de 0 a 100. (no campo Score do lead) |
| Assinatura | `Fim_Depois_do_Inicio` | `NOT(ISBLANK(Fim__c)) && Fim__c < Inicio__c` | O fim não pode ser antes do início. (no campo Fim) |
| Assinatura | `Cancelada_Precisa_de_Fim` | `ISPICKVAL(Status__c, "Cancelada") && ISBLANK(Fim__c)` | Informe a data de fim da assinatura cancelada. (no campo Fim) |

A regra da data e a do valor só barram quem **cria** a oportunidade ou **muda** o que elas conferem. A primeira versão barrava qualquer edição de oportunidade já vencida, e o Flow 3 falhou no primeiro teste: as 13 oportunidades paradas da org tinham data vencida (é comum: quem para de mexer também não atualiza a data), e a regra recusou gravar a data do alerta nelas.

## 5. Filas

| Rótulo | Nome de API | Objeto |
| --- | --- | --- |
| Vendas Enterprise | `Vendas_Enterprise` | Lead |
| Vendas PME | `Vendas_PME` | Lead |

## 6. Flows

### Flow 1: Distribuição de leads

- **Nome de API:** `Distribuicao_de_Leads`
- **Tipo:** acionado por registro, Lead, **quando criado**, otimizado para **ações e registros relacionados** (depois de salvar)
- **Lógica:** a fórmula `NomeDaFila` devolve `Vendas_Enterprise` se `Porte_da_Empresa__c` for 201-1000 ou 1000+, e `Vendas_PME` no resto (porte vazio inclusive); o Flow busca a fila por esse nome e passa o lead para ela.
- **Por que fórmula e não decisão com dois caminhos:** uma busca e uma atualização só, em vez de duas cópias de cada.
- **Por quê:** empresa grande tem ciclo e negociação diferentes; vai para o time que vende para elas.

### Flow 2: Follow-up da proposta

- **Nome de API:** `Follow_up_da_Proposta`
- **Tipo:** acionado por registro, Oportunidade, **quando criada ou atualizada**, só quando `StageName` **mudar para** Proposta
- **Lógica:** cria uma Tarefa para o proprietário da oportunidade: assunto "Ligar para o cliente sobre a proposta", vencimento em 2 dias, prioridade Alta, relacionada à oportunidade.
- **Por quê:** Proposta → Negociação é o maior gargalo do funil (74,0% passam, projeto 09); a recomendação do projeto 10 é ligar em até 48 horas.

### Flow 3: Alerta de oportunidade parada

- **Nome de API:** `Alerta_de_Oportunidade_Parada`
- **Tipo:** agendado, todo dia às 8h de Brasília (a org está em `America/Sao_Paulo`; o horário do metadado é lido no fuso da org)
- **Objeto e filtro:** Oportunidade com `IsClosed = false` e `Dias_na_Etapa_Atual__c > 30`
- **Decisão:** só segue se `Alerta_Parada_Enviado_em__c` estiver vazio ou for de 7 dias atrás ou antes (o filtro de entrada não aceita data relativa a hoje, por isso fica na decisão)
- **Lógica:** para cada uma, cria uma Tarefa para o proprietário, assunto "Oportunidade parada há mais de 30 dias na mesma etapa", e grava a data de hoje em `Alerta_Parada_Enviado_em__c`.
- **Por quê:** oportunidade parada esfria; o campo de data evita uma tarefa repetida por dia.

### Flow 4: Data de entrada na etapa

- **Nome de API:** `Data_de_Entrada_na_Etapa`
- **Tipo:** acionado por registro, Oportunidade, criada ou atualizada, **antes de salvar** (rápido, sem DML extra)
- **Condição de entrada:** criação sem `Entrou_na_Etapa_em__c`, ou mudança de `StageName` sem mudança de `Entrou_na_Etapa_em__c`
- **Lógica:** grava a data de hoje em `Entrou_na_Etapa_em__c`.
- **Por quê:** é o que alimenta Dias na etapa atual; a condição deixa a migração gravar a data do histórico sem ser sobrescrita.

## 7. Relatórios e painel

Pasta de relatórios **NovaTech Vendas** (`NovaTech_Vendas`).

| Relatório | Tipo | Agrupamento | O que mostra |
| --- | --- | --- | --- |
| Funil por etapa | Oportunidades | Fase | quantidade e valor por etapa |
| Win rate por vendedor | Oportunidades (fechadas) | Proprietário | fórmula de resumo: ganhas ÷ fechadas |
| Pipeline por mês de fechamento | Oportunidades (abertas) | Data de fechamento por mês | soma do valor |
| Leads por origem e status | Leads | Origem do lead, Status | quantidade |
| Oportunidades paradas | Oportunidades (abertas) | Proprietário | filtro Dias na etapa atual > 30 |

Painel **Painel do gerente comercial**, na mesma pasta, com um componente por relatório: funil, barras por vendedor, coluna por mês, rosca por origem e tabela das paradas.

## 8. Preparação para a migração (projeto 03)

| Peça | O que faz |
| --- | --- |
| `ID_NovaTech__c` em Lead, Conta, Contato, Oportunidade e Assinatura | Texto(20), **id externo e único**: o id do gerador (`LEA-000001`, `OPP-000001`...). É a chave do upsert: carregar de novo atualiza em vez de duplicar, e a oportunidade se liga à conta pelo id da origem |
| Permissão customizada `Modo_Migracao` | as 7 regras começam com `NOT($Permission.Modo_Migracao) &&`; os Flows 1 e 2 também a respeitam (a carga não troca dono nem cria tarefa) |
| Conjunto de permissões `NovaTech_Migracao` | dá só a `Modo_Migracao`. **Atribuir durante a carga e retirar no fim**; nunca no conjunto de vendas |

O Flow 4 continua rodando na carga: ele não sobrescreve `Entrou_na_Etapa_em__c` quando a linha já traz a data. O Flow 3 (agendado) não roda com o usuário da carga.

## 9. Como cada peça vai para a org e volta para o Git

```bash
sf project deploy start --manifest manifest/package.xml --test-level NoTestRun   # Git -> org
sf project retrieve start --manifest manifest/package.xml                         # org -> Git
```

O [manifesto](../manifest/package.xml) lista cada peça acima pelo nome de API. O que não estiver nele não vai nem volta. Quem usar os campos precisa do conjunto de permissões `NovaTech_Vendas` (campo criado por metadado nasce invisível):

```bash
sf org assign permset --name NovaTech_Vendas
```
