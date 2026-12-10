# CRM de vendas B2B no Salesforce · NovaTech

[![CI](https://github.com/amaral-code/crm-sales-cloud-b2b/actions/workflows/ci.yml/badge.svg)](https://github.com/amaral-code/crm-sales-cloud-b2b/actions/workflows/ci.yml) [![Release](https://github.com/amaral-code/crm-sales-cloud-b2b/actions/workflows/release.yml/badge.svg)](https://github.com/amaral-code/crm-sales-cloud-b2b/actions/workflows/release.yml) [![Versão](https://img.shields.io/github/v/release/amaral-code/crm-sales-cloud-b2b)](https://github.com/amaral-code/crm-sales-cloud-b2b/releases)

[English below](#english)

**O CRM de vendas da NovaTech no Salesforce, inteiro em código.** Objeto, campos, etapas, regras, filas, 4 Flows, relatórios e painel estão em `force-app/`, sobem para a org com um comando e são conferidos lá por um script que desfaz o que cria. É a org onde os projetos seguintes carregam dados, servem score e montam telas.

## Como explicar em 1 minuto

1. **Problema:** a análise do funil (projetos 09 e 10) mostrou onde a NovaTech perde dinheiro: proposta sem follow-up, oportunidade parada que ninguém vê, perda sem motivo, MRR digitado à mão.
2. **Decisão:** resolver com o que a plataforma já tem antes de escrever código: Flow em vez de Apex, campo padrão antes de campo novo, objeto Assinatura com resumo em vez de número digitado, e uma **permissão de modo migração** para a carga não brigar com as regras.
3. **Engenharia:** metadado versionado e implantado por manifesto, 49 testes sem org no CI, e um **script que confere na org** as 7 regras, os Flows e um lote de 200 registros, dentro de um savepoint.
4. **Prova:** 13 de 13 casos de regra certos; 200 leads distribuídos com **1 consulta**; a org bate com o git em **61 de 61 arquivos**.
5. **O que deu errado:** a conferência achou as **duas filas de leads sem ninguém**. O teste que proibia membro na fila, para não gravar e-mail, era a causa. E o deploy contínuo nunca tinha rodado: faltava o segredo, e o job pulava aparecendo como sucesso.

## Onde ele entra

```mermaid
flowchart LR
    G["01 gerador de dados"] --> CRM["02 CRM de vendas<br/>esta org"]
    A["09 SQL · 10 Tableau<br/>onde o funil perde"] --> CRM
    CRM --> M["03 migração<br/>14.320 registros pelo id externo"]
    CRM --> S["04 Service Cloud<br/>casos, papéis, segurança"]
    CRM --> L["14 lead scoring<br/>score volta para o lead"]
    CRM --> U["21 componente LWC<br/>com Apex"]
    CRM --> Q["30 CPQ<br/>aprovação de desconto"]
    CRM --> IA["20 assistente de IA"]
```

## O que rodou e onde

| Peça | Ferramenta | Onde roda | Por quê |
| --- | --- | --- | --- |
| Modelo de dados | objeto `Assinatura__c`, 26 campos, conjunto de valores global | org Developer Edition | MRR calculado pelas assinaturas ativas |
| Regras | 7 regras de validação com `$Permission.Modo_Migracao` | org | barram o erro na entrada, menos na carga |
| Automação | 3 Flows acionados por registro e 1 agendado | org | administrável sem código; o agendado roda todo dia às 8h |
| Distribuição | 2 filas com membro por papel | org | lead de empresa grande vai para Enterprise |
| Análise | 5 relatórios e 1 painel | org | funil, win rate, pipeline, leads, paradas |
| Versionamento | Salesforce DX, API 68.0, `manifest/package.xml` | git | cada peça pelo nome; retrieve e deploy repetíveis |
| CI | GitHub Actions: ruff, 49 testes pytest, conversão do manifesto | Linux | confere os metadados sem precisar de org |
| CD | deploy de teste (`--dry-run`) a cada push; implantação manual | GitHub Actions | **não roda**: falta o segredo `SF_AUTH_URL` |
| Conferência | Apex anônimo com savepoint + Python | org | prova o comportamento e desfaz tudo |
| Drift | retrieve do manifesto comparado ao git | local | acusa mudança feita pelo Setup |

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

Medido na org com [`scripts/conferir.py`](scripts/conferir.py), que roda [`conferir_na_org.apex`](scripts/apex/conferir_na_org.apex) dentro de um savepoint ([`medicoes/conferencia.json`](medicoes/conferencia.json)):

| O que | Resultado |
| --- | --- |
| 7 regras, 13 casos (o errado barrado, o certo salvo) | **13 de 13**, cada um com a mensagem certa ("Informe o motivo da perda.", "O score do lead vai de 0 a 100." ...) |
| Flow 1: distribuição | 1000+ e 201-1000 para Vendas Enterprise; 11-50 e sem porte para Vendas PME |
| Flow 2: follow-up | mudar para Proposta cria **1** tarefa de prioridade alta para daqui a 2 dias; editar de novo não cria outra |
| Flow 4: data da etapa | criada hoje fica com 0 dias; a data trazida pela migração é preservada; mudar de etapa volta para hoje |
| Resumo de MRR | R$ 1.290 + R$ 690 ativas e R$ 490 cancelada dão **R$ 1.980** |
| Lote de 200 leads | 200 na fila certa com **1 consulta**, 2 DML e de 342 a 450 ms de CPU em 6 rodadas |
| Lote de 200 oportunidades para Proposta | 200 tarefas, 0 consultas, de 315 a 503 ms de CPU |
| Transação inteira | de 1.051 a 1.530 ms de CPU, de um teto de 10.000, e 16 de 100 consultas |
| Filas de leads | as 2 com o papel `Gerente_Comercial` e subordinados como membro (era 0) |
| Registros que sobraram na org | **0** |
| Flow 3, agendado | não roda numa transação; na org, o agendamento está ativo e criou 7 tarefas em 4 dias para as 5 oportunidades paradas, sem repetir na mesma semana |
| Org contra o git ([`scripts/drift.py`](scripts/drift.py)) | **61 de 61 arquivos iguais** ([`medicoes/drift.json`](medicoes/drift.json)) |

## Falhas e achados

| Achado | Como apareceu | O que foi feito |
| --- | --- | --- |
| **Filas de leads sem ninguém** | a conferência contou 0 membros nas duas filas | membro por papel (`Gerente_Comercial` e subordinados, os 15 vendedores), implantado em 10/12/2026 e conferido na org; o teste que proibia qualquer membro agora proíbe só membro por usuário. Nenhum lead real tinha sido distribuído: os 6.347 entraram em modo migração |
| **Deploy contínuo que nunca rodou** | o segredo `SF_AUTH_URL` não existe; o job pulava e aparecia como sucesso | escrito aqui e no runbook; criar o segredo é do dono da org |
| Flow 3 falhou na primeira rodada | e-mail de erro do Flow | a regra de data barrava qualquer edição de oportunidade vencida; passou a valer só quando a data muda |
| `LastStageChangeDate` não aceita carga | migração | campo `Entrou_na_Etapa_em__c` e Flow 4 |
| Vendedor editava o score do lead | projeto 14 | conjunto `NovaTech_Vendas` com só leitura no score |
| **Vendedor mudava o MRR pelo qual é medido** | matriz e varredura de acesso do projeto 04, 10/12/2026 | o perfil dizia "ler a assinatura", mas este conjunto somava criar, editar e apagar. Assinatura só leitura, implantado |
| **Vendedor editava a chave da migração, a data da etapa, a marca do alerta e as entradas do score** | a mesma varredura | 10 campos só leitura; os Flows que gravam as datas rodam no contexto do sistema, e a conferência passou depois |

As alternativas descartadas em cada decisão (Apex, regra de atribuição, CPQ, change set...) e o custo de cada escolha estão em [`docs/decisoes.md`](docs/decisoes.md). O que fazer quando algo quebra está no [runbook](docs/runbook.md).

## Limites

- **Uma org Developer Edition, sem sandbox.** Não há separação entre homologação e produção; o `--dry-run` faz o papel da homologação.
- **O deploy pelo GitHub Actions não roda** até o segredo `SF_AUTH_URL` ser criado. Hoje a implantação é feita pela CLI, de uma máquina conectada.
- **Enterprise e PME veem as mesmas pessoas.** Separar o time por segmento é decisão comercial que os papéis por região (projeto 04) não modelam.
- **O Flow 3 não é conferido pelo script**, só pelo que ele já criou na org.
- **A conferência roda como administrador.** O que um vendedor vê e edita é conferido no projeto 04 (matriz de acesso).
- O CPU medido inclui automação de outros projetos na mesma org (por exemplo, o trigger de lead do projeto 21).

## Como usar

```bash
sf org login web --alias novatech
sf project deploy start --manifest manifest/package.xml --target-org novatech --test-level NoTestRun
sf org assign permset --name NovaTech_Vendas --target-org novatech
```

Campo criado por metadado nasce invisível: o conjunto de permissões `NovaTech_Vendas` libera os campos e o objeto Assinatura (os calculados, só leitura). O `NovaTech_Migracao` é só para a carga: atribua antes e retire depois. As filas sobem sem membros; adicione o time em Setup → Filas.

Testes locais: `pip install pytest && pytest -q`. Conferência na org e drift: `python scripts/conferir.py` e `python scripts/drift.py`.

## CI/CD

| Workflow | Quando | O que faz |
| --- | --- | --- |
| CI (`ci.yml`) | push e pull request | lint com ruff; testes dos metadados e conversão do manifesto para o formato de deploy |
| Release (`release.yml`) | tag `v*` | roda os testes de novo, gera o pacote de metadados pronto para implantar e publica a release sozinho |
| Deploy (`deploy.yml`) | push na main que mexe em metadado; manual | deploy de teste na org (`--dry-run`, não grava); o manual com `implantar` grava. **Sem o segredo `SF_AUTH_URL`, que ainda não existe, só avisa e pula** |
| Dependabot | todo mês | pull request para atualizar actions e dependências; o CI decide se entra |

Nova versão: `git tag vX.Y.Z && git push origin vX.Y.Z`.

O deploy entra na org pelo segredo `SF_AUTH_URL` do repositório. Para criar, com a org já conectada na Salesforce CLI (a URL vai direto da CLI para o GitHub, sem aparecer na tela):

```bash
sf org display --target-org novatech --verbose --json | python -c "import json,sys; print(json.load(sys.stdin)['result']['sfdxAuthUrl'], end='')" | gh secret set SF_AUTH_URL -R amaral-code/crm-sales-cloud-b2b
```

Sem o segredo, o workflow avisa e não falha, e por isso aparece como sucesso sem ter feito nada.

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
docs/                   especificação, decisões e runbook
scripts/                conferência na org (Apex + Python) e drift
medicoes/               resultado da conferência e do drift
tests/                  testes dos metadados (pytest)
```

---

## English

**NovaTech's sales CRM on Salesforce, fully as code.** Object, fields, stages, rules, queues, 4 Flows, reports and dashboard live in `force-app/`, deploy with one command, and are checked in the org by a script that rolls back everything it creates. It is the org where later projects load data, serve scores and build UI.

**The one-minute version.**
1. **Problem:** the funnel analysis (projects 09 and 10) showed where NovaTech loses money: proposals without follow-up, stalled deals nobody sees, losses without a reason, hand-typed MRR.
2. **Decision:** use what the platform already has before writing code: Flow instead of Apex, standard fields before custom ones, a Subscription object with a roll-up instead of a typed number, and a **migration-mode custom permission** so the data load does not fight the rules.
3. **Engineering:** versioned metadata deployed by manifest, 49 org-free tests in CI, and a **script that checks the org** (7 rules, the Flows and a 200-record batch) inside a savepoint.
4. **Proof:** 13 of 13 rule cases correct; 200 leads routed with **1 query**; the org matches git in **61 of 61 files**.
5. **What went wrong:** the check found **both lead queues with no members**, caused by the test that banned queue members to keep emails out of the repo. And continuous deployment had never run: the secret was missing, and the job skipped while showing success.

**Measured in the org** ([`medicoes/conferencia.json`](medicoes/conferencia.json)): all 7 rules block the bad record with the right message and let the good one through; lead routing sends 201+ employee companies to Enterprise and the rest to SMB; moving to Proposal creates exactly one high-priority task due in 2 days; the stage-entry date is preserved for migrated records and reset on stage change; R$ 1,290 + R$ 690 active and R$ 490 cancelled subscriptions roll up to **R$ 1,980**; 200 leads routed with 1 query and 342 to 450 ms CPU over 6 runs; 200 opportunities moved to Proposal create 200 tasks with 0 queries; 0 records left behind. The scheduled stalled-deal Flow is active and created 7 tasks over 4 days for 5 stalled deals.

**Findings fixed in the review:** queue members by role (`Gerente_Comercial` and subordinates, the 15 sellers) instead of none, deployed and checked in the org; the test now bans only user members. The project 04 access sweep then showed this repo's seller permission set letting reps edit and delete subscriptions (their own MRR), the migration key, the stage-entry date, the stalled-alert mark and the score inputs; all read-only now, deployed, and the check still passes. Earlier: a validation rule that blocked any edit of overdue deals (now only on change), `LastStageChangeDate` not accepting loads (new field and Flow 4), sellers able to edit the lead score.

**Limits:** one Developer Edition org, no sandbox; GitHub Actions deployment does not run until the `SF_AUTH_URL` secret exists; Enterprise and SMB queues share the same people; the scheduled Flow is checked by its output, not by the script; the check runs as an admin (per-role access is checked in project 04).

Rejected alternatives and costs: [`docs/decisoes.md`](docs/decisoes.md). Runbook: [`docs/runbook.md`](docs/runbook.md) (both in Portuguese).

**Usage.**

```bash
sf org login web --alias novatech
sf project deploy start --manifest manifest/package.xml --target-org novatech --test-level NoTestRun
sf org assign permset --name NovaTech_Vendas --target-org novatech
python scripts/conferir.py   # behaviour check with rollback
python scripts/drift.py      # org vs git
```

## Licença · License

MIT
