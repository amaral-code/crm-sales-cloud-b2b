# CRM de vendas B2B no Salesforce · NovaTech

[English below](#english)

CRM de vendas da NovaTech montado no Salesforce Sales Cloud, **todo em código**: campos, etapas, regras, filas, automações, relatórios e painel estão em `force-app/` e sobem para a org com um comando. É o projeto 02 de uma série sobre a mesma empresa fictícia; usa as etapas do [gerador de dados](https://github.com/amaral-code/novatech-data-generator), do [SQL](https://github.com/amaral-code/sql-revops-analytics) e do [dashboard no Tableau](https://github.com/amaral-code/tableau-sales-funnel).

## Problema

A análise dos projetos anteriores mostrou onde o funil da NovaTech perde dinheiro:

- **Proposta → Negociação é o maior gargalo**: só 74,0% passam (projeto 09), e a recomendação do projeto 10 é ligar em até 48 horas depois da proposta.
- Oportunidade **parada** na mesma etapa esfria e ninguém vê.
- Perda sem motivo e proposta sem valor tornam a previsão e a análise de perdas inúteis.
- Lead de empresa grande cai na mesma fila do pequeno, embora o ciclo de venda seja outro.

## Solução

| Peça | O que faz |
| --- | --- |
| **13 campos** (6 no Lead, 4 na Conta, 3 na Oportunidade) | porte da empresa (lista global usada por Lead e Conta), engajamento do lead, plano e MRR da conta, motivo da perda, dias na etapa atual (fórmula sobre `LastStageChangeDate`) |
| **6 etapas** em português | Qualificação 10% · Descoberta 25% · Proposta 50% · Negociação 75% · Fechada Ganha 100% · Fechada Perdida 0% |
| **4 regras de validação** | motivo obrigatório na perda · valor obrigatório a partir da Proposta · data de fechamento no passado · lead sem e-mail nem telefone |
| **Flow 1: Distribuição de leads** | lead novo de empresa com 201 funcionários ou mais vai para a fila `Vendas_Enterprise`; o resto, para `Vendas_PME` |
| **Flow 2: Follow-up da proposta** | quando a oportunidade **muda para** Proposta, cria a tarefa "Ligar para o cliente sobre a proposta" para o dono, em 2 dias, prioridade alta |
| **Flow 3: Alerta de oportunidade parada** | todo dia às 8h, oportunidade aberta há mais de 30 dias na mesma etapa ganha uma tarefa; no máximo uma por semana |
| **5 relatórios e 1 painel** | funil por etapa, win rate por vendedor, pipeline por mês, leads por origem e status, oportunidades paradas |

Princípio: **usar o padrão do Salesforce antes de criar campo novo** (`LeadSource`, `Type`, `LastStageChangeDate`). A especificação completa, com cada nome de API, está em [`docs/especificacao.md`](docs/especificacao.md).

## Resultado

Tudo testado numa org Developer Edition:

- **Regras:** as 4 barraram o registro errado com a mensagem certa ("Informe o motivo da perda.", "Informe o valor a partir da etapa Proposta." ...) e deixaram passar o registro correto.
- **Flow 1:** lead de 1000+ funcionários foi para Vendas Enterprise; de 11-50 e sem porte, para Vendas PME.
- **Flow 2:** a mudança para Proposta criou **uma** tarefa com vencimento em 2 dias; editar a oportunidade de novo não criou outra.
- **Flow 3:** a primeira rodada **falhou**, e o erro era de projeto: as 13 oportunidades paradas da org tinham data de fechamento vencida, e a regra da data barrava qualquer edição delas, inclusive o Flow gravar a data do alerta. A regra passou a barrar só quem cria ou muda a data para o passado. Na rodada seguinte, as 13 ganharam tarefa; numa terceira, logo depois, **nenhuma tarefa repetida** (trava de 7 dias).
- **CI:** 20 testes conferem os metadados sem precisar de org (manifesto e arquivos batem um a um, etapas iguais às dos outros projetos, Flows ativos, nenhum e-mail no repositório), e a Salesforce CLI converte o manifesto para o formato de deploy.

Os dados da NovaTech entram no projeto 03 (migração); até lá os relatórios mostram só o que existir na org.

## Como usar

```bash
sf org login web --alias novatech
sf project deploy start --manifest manifest/package.xml --target-org novatech --test-level NoTestRun
sf org assign permset --name NovaTech_Vendas --target-org novatech
```

Campo criado por metadado nasce invisível: o conjunto de permissões `NovaTech_Vendas` libera os 13 (o de fórmula, só leitura). As filas sobem sem membros; adicione o time em Setup → Filas.

Testes locais: `pip install pytest && pytest -q`.

## Estrutura

```
force-app/main/default/
  globalValueSets/      lista Porte_da_Empresa
  objects/              13 campos e 4 regras de validação
  standardValueSets/    etapas, origem do lead e tipo
  queues/               Vendas_Enterprise e Vendas_PME
  flows/                3 Flows
  reports/ dashboards/  pasta NovaTech_Vendas
  layouts/ permissionsets/
manifest/package.xml    cada peça pelo nome de API
docs/especificacao.md
tests/                  testes dos metadados (pytest)
```

---

## English

NovaTech's B2B sales CRM on Salesforce Sales Cloud, **fully as code**: fields, stages, validation rules, queues, Flows, reports and dashboard live in `force-app/` and deploy with one command. Project 02 of a series about the same fictional company; it reuses the funnel stages from the [data generator](https://github.com/amaral-code/novatech-data-generator), the [SQL analysis](https://github.com/amaral-code/sql-revops-analytics) and the [Tableau dashboard](https://github.com/amaral-code/tableau-sales-funnel).

**Problem.** Proposal → Negotiation is the biggest funnel bottleneck (74.0% conversion, project 09); stalled opportunities go unnoticed; losses without a reason and proposals without an amount break forecasting; enterprise leads land in the same queue as small ones.

**Solution.** 13 custom fields (company size as a global value set shared by Lead and Account; days in current stage as a formula on `LastStageChangeDate`), 6 stages with probabilities 10/25/50/75/100/0, 4 validation rules, and 3 Flows: lead routing to the Enterprise or SMB queue by company size, a follow-up task 2 days after an opportunity **changes to** Proposal, and a daily 8 a.m. scheduled alert for opportunities stuck over 30 days in a stage (at most once a week). Plus 5 reports and a sales manager dashboard. Full spec with every API name: [`docs/especificacao.md`](docs/especificacao.md) (Portuguese).

**Result.** Tested in a Developer Edition org: all 4 rules blocked the invalid record and let the valid one through; Flow 1 routed a 1000+ employee lead to Enterprise and the others to SMB; Flow 2 created exactly one task due in 2 days and none on later edits; Flow 3's first run **failed** for a design reason: all 13 stalled opportunities had overdue close dates and the close date rule blocked any edit, including the Flow's. The rule now only fires on create or when the date changes; the next run created 13 tasks, and a third one right after created **none** (7 day guard). CI runs 20 org-free tests on the metadata and converts the manifest with the Salesforce CLI.

**Usage.**

```bash
sf org login web --alias novatech
sf project deploy start --manifest manifest/package.xml --target-org novatech --test-level NoTestRun
sf org assign permset --name NovaTech_Vendas --target-org novatech
```

## Licença · License

MIT
