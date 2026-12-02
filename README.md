# CRM de vendas B2B no Salesforce · NovaTech

[![CI](https://github.com/amaral-code/crm-sales-cloud-b2b/actions/workflows/ci.yml/badge.svg)](https://github.com/amaral-code/crm-sales-cloud-b2b/actions/workflows/ci.yml) [![Release](https://github.com/amaral-code/crm-sales-cloud-b2b/actions/workflows/release.yml/badge.svg)](https://github.com/amaral-code/crm-sales-cloud-b2b/actions/workflows/release.yml) [![Versão](https://img.shields.io/github/v/release/amaral-code/crm-sales-cloud-b2b)](https://github.com/amaral-code/crm-sales-cloud-b2b/releases)

[English below](#english)

CRM de vendas da NovaTech montado no Salesforce Sales Cloud, **todo em código**: objeto e campos customizados, etapas, regras, filas, automações, relatórios e painel estão em `force-app/` e sobem para a org com um comando. É o projeto 02 de uma série sobre a mesma empresa fictícia; usa as etapas do [gerador de dados](https://github.com/amaral-code/novatech-data-generator), do [SQL](https://github.com/amaral-code/sql-revops-analytics) e do [dashboard no Tableau](https://github.com/amaral-code/tableau-sales-funnel).

## Problema

A análise dos projetos anteriores mostrou onde o funil da NovaTech perde dinheiro:

- **Proposta → Negociação é o maior gargalo**: só 74,0% passam (projeto 09), e a recomendação do projeto 10 é ligar em até 48 horas depois da proposta.
- Oportunidade **parada** na mesma etapa esfria e ninguém vê.
- Perda sem motivo e proposta sem valor tornam a previsão e a análise de perdas inúteis.
- Lead de empresa grande cai na mesma fila do pequeno, embora o ciclo de venda seja outro.
- O MRR da conta era um número digitado, embora uma conta tenha várias assinaturas ao mesmo tempo (1.289 para 562 contas).

## Solução

| Peça | O que faz |
| --- | --- |
| **Objeto Assinatura** (`Assinatura__c`) | detalhe da Conta: produto, MRR, início, fim e status de cada assinatura. O **MRR ativo da conta** é um resumo que soma só as ativas |
| **26 campos customizados** (18 em Lead, Conta, Contato e Oportunidade, 8 na Assinatura) | porte da empresa (lista global usada por Lead e Conta), engajamento e score do lead, plano da conta, motivo da perda, dias na etapa atual (fórmula), id externo para a migração |
| **Listas em português, iguais às do gerador** | status do lead (Novo, Em qualificação, Descartado, Convertido), origem do lead (7 canais), tipo (Novo negócio, Expansão) |
| **6 etapas** em português | Qualificação 10% · Descoberta 25% · Proposta 50% · Negociação 75% · Fechada Ganha 100% · Fechada Perdida 0% |
| **7 regras de validação** | motivo obrigatório na perda · valor a partir da Proposta · data de fechamento no passado · lead sem e-mail nem telefone · score de 0 a 100 · assinatura com fim antes do início · cancelada sem data de fim |
| **Flow 1: Distribuição de leads** | lead novo de empresa com 201 funcionários ou mais vai para a fila `Vendas_Enterprise`; o resto, para `Vendas_PME` |
| **Flow 2: Follow-up da proposta** | quando a oportunidade **muda para** Proposta, cria a tarefa "Ligar para o cliente sobre a proposta" para o dono, em 2 dias, prioridade alta |
| **Flow 3: Alerta de oportunidade parada** | todo dia às 8h, oportunidade aberta há mais de 30 dias na mesma etapa ganha uma tarefa; no máximo uma por semana |
| **Flow 4: Data de entrada na etapa** | antes de salvar, grava o dia em que a oportunidade entrou na etapa; é o que alimenta "dias na etapa" e não sobrescreve a data que a migração trouxer |
| **Preparo da migração** | `ID_NovaTech__c` (id externo e único) em 5 objetos e a permissão **Modo migração**, que só a carga recebe: as 7 regras e os Flows 1 e 2 ficam de fora para ela |
| **5 relatórios e 1 painel** | funil por etapa, win rate por vendedor, pipeline por mês, leads por origem e status, oportunidades paradas |

Princípio: **usar o padrão do Salesforce antes de criar campo novo** (`LeadSource`, `Type`, `LastStageChangeDate`). A especificação completa, com cada nome de API, está em [`docs/especificacao.md`](docs/especificacao.md).

## Resultado

Tudo testado numa org Developer Edition:

- **Regras:** as 7 barraram o registro errado com a mensagem certa ("Informe o motivo da perda.", "O score do lead vai de 0 a 100." ...) e deixaram passar o registro correto.
- **Flow 1:** lead de 1000+ funcionários foi para Vendas Enterprise; de 11-50 e sem porte, para Vendas PME.
- **Flow 2:** a mudança para Proposta criou **uma** tarefa com vencimento em 2 dias; editar a oportunidade de novo não criou outra.
- **Flow 3:** a primeira rodada **falhou**, e o erro era de projeto: as 13 oportunidades paradas da org tinham data de fechamento vencida, e a regra da data barrava qualquer edição delas, inclusive o Flow gravar a data do alerta. A regra passou a barrar só quem cria ou muda a data para o passado (e a do valor ganhou a mesma correção). Na rodada seguinte, as 13 ganharam tarefa; numa terceira, logo depois, **nenhuma tarefa repetida** (trava de 7 dias).
- **Flow 4:** oportunidade criada hoje ficou com 0 dias na etapa; criada com a data de 01/10, com 62; mudar de etapa voltou para hoje.
- **Assinatura:** conta com assinaturas ativas de R$ 1.290 e R$ 690 e uma cancelada de R$ 490 ficou com **MRR ativo de R$ 1.980**.
- **Migração:** com o Modo migração, a mesma linha carregada 2 vezes por upsert virou **1** oportunidade, sem tarefa e sem trocar dono de lead; sem ele, tudo voltou a valer.
- **CI:** 46 testes conferem os metadados sem precisar de org (manifesto e arquivos batem um a um, listas iguais às do gerador, toda regra respeita o modo migração, Flows ativos, nenhum e-mail no repositório), e a Salesforce CLI converte o manifesto para o formato de deploy.

Os dados da NovaTech entram no projeto 03 (migração), que usa o id externo e o modo migração preparados aqui; até lá os relatórios mostram só o que existir na org.

## Como usar

```bash
sf org login web --alias novatech
sf project deploy start --manifest manifest/package.xml --target-org novatech --test-level NoTestRun
sf org assign permset --name NovaTech_Vendas --target-org novatech
```

Campo criado por metadado nasce invisível: o conjunto de permissões `NovaTech_Vendas` libera os campos e o objeto Assinatura (os calculados, só leitura). O `NovaTech_Migracao` é só para a carga: atribua antes e retire depois. As filas sobem sem membros; adicione o time em Setup → Filas.

Testes locais: `pip install pytest && pytest -q`.

## CI/CD

| Workflow | Quando | O que faz |
| --- | --- | --- |
| CI (`ci.yml`) | push e pull request | lint com ruff; testes dos metadados e conversão do manifesto para o formato de deploy |
| Release (`release.yml`) | tag `v*` | roda os testes de novo, gera o pacote de metadados pronto para implantar e publica a release sozinho |
| Deploy (`deploy.yml`) | push na main que mexe em metadado; manual | deploy de teste na org (`--dry-run`, não grava); o manual com `implantar` grava |
| Dependabot | todo mês | pull request para atualizar actions e dependências; o CI decide se entra |

Nova versão: `git tag vX.Y.Z && git push origin vX.Y.Z`.

O deploy entra na org pelo segredo `SF_AUTH_URL` do repositório. Para criar, com a org já conectada na Salesforce CLI (a URL vai direto da CLI para o GitHub, sem aparecer na tela):

```bash
sf org display --target-org novatech --verbose --json | python -c "import json,sys; print(json.load(sys.stdin)['result']['sfdxAuthUrl'], end='')" | gh secret set SF_AUTH_URL -R amaral-code/crm-sales-cloud-b2b
```

Sem o segredo, o workflow avisa e não falha.

## Estrutura

```
force-app/main/default/
  globalValueSets/      lista Porte_da_Empresa
  objects/              objeto Assinatura__c, 26 campos e 7 regras de validação
  standardValueSets/    etapas, status e origem do lead, tipo
  customPermissions/    Modo_Migracao
  tabs/                 aba Assinaturas
  queues/               Vendas_Enterprise e Vendas_PME
  flows/                4 Flows
  reports/ dashboards/  pasta NovaTech_Vendas
  layouts/ permissionsets/
manifest/package.xml    cada peça pelo nome de API
docs/especificacao.md
tests/                  testes dos metadados (pytest)
```

---

## English

NovaTech's B2B sales CRM on Salesforce Sales Cloud, **fully as code**: a custom object and fields, stages, validation rules, queues, Flows, reports and dashboard live in `force-app/` and deploy with one command. Project 02 of a series about the same fictional company; it reuses the funnel stages from the [data generator](https://github.com/amaral-code/novatech-data-generator), the [SQL analysis](https://github.com/amaral-code/sql-revops-analytics) and the [Tableau dashboard](https://github.com/amaral-code/tableau-sales-funnel).

**Problem.** Proposal → Negotiation is the biggest funnel bottleneck (74.0% conversion, project 09); stalled opportunities go unnoticed; losses without a reason and proposals without an amount break forecasting; enterprise leads land in the same queue as small ones; account MRR was a typed number although one account holds several subscriptions.

**Solution.** A `Assinatura__c` (subscription) custom object, detail of Account, whose active MRR rolls up to the account; 26 custom fields (company size as a global value set shared by Lead and Account; days in current stage as a formula); picklists matching the generator; 6 stages with probabilities 10/25/50/75/100/0; 7 validation rules; and 4 Flows: lead routing to the Enterprise or SMB queue by company size, a follow-up task 2 days after an opportunity **changes to** Proposal, and a daily 8 a.m. scheduled alert for opportunities stuck over 30 days in a stage (at most once a week), plus a before-save Flow that records the day an opportunity entered its stage. Migration-ready: a unique external id on 5 objects and a **Migration mode** custom permission that only the data load gets, which skips the 7 rules and Flows 1 and 2. Plus 5 reports and a sales manager dashboard. Full spec with every API name: [`docs/especificacao.md`](docs/especificacao.md) (Portuguese).

**Result.** Tested in a Developer Edition org: all 7 rules blocked the invalid record and let the valid one through; Flow 1 routed a 1000+ employee lead to Enterprise and the others to SMB; Flow 2 created exactly one task due in 2 days and none on later edits; Flow 3's first run **failed** for a design reason: all 13 stalled opportunities had overdue close dates and the close date rule blocked any edit, including the Flow's. The rule now only fires on create or when the date changes; the next run created 13 tasks, and a third one right after created **none** (7 day guard). Subscriptions of R$ 1,290 and R$ 690 active plus R$ 490 cancelled rolled up to an active MRR of **R$ 1,980**. With Migration mode, upserting the same row twice produced **1** opportunity, no task and no owner change. CI runs 46 org-free tests on the metadata and converts the manifest with the Salesforce CLI.

**Usage.**

```bash
sf org login web --alias novatech
sf project deploy start --manifest manifest/package.xml --target-org novatech --test-level NoTestRun
sf org assign permset --name NovaTech_Vendas --target-org novatech
```

## Licença · License

MIT
