# Decisões

Cada decisão traz o que foi descartado e o que a escolha custa. O "o quê" de cada peça, com os nomes de API, está em [`especificacao.md`](especificacao.md). As medições citadas vêm de [`medicoes/`](../medicoes).

## 1. Automação em Flow, não em Apex

| Alternativa | Por que não |
| --- | --- |
| Trigger em Apex | exige classe de teste com 75% de cobertura para ir à produção, e cada ajuste de regra de negócio passa por um desenvolvedor |
| Process Builder ou Workflow Rule | descontinuados pela Salesforce |
| **Flow acionado por registro e Flow agendado** (escolhida) | quem administra a org lê e muda sem código; o Flow antes de salvar (Flow 4) não gasta DML |

**Custo:** Flow não tem teste unitário como o Apex. Por isso existe [`scripts/apex/conferir_na_org.apex`](../scripts/apex/conferir_na_org.apex), que exercita os Flows na org e desfaz tudo. O lote de 200 mostrou que o custo é baixo: 200 leads distribuídos com **1 consulta** e de 342 a 450 ms de CPU em 6 rodadas, porque a plataforma junta o "Get Records" de cada lead numa consulta só.

## 2. Distribuição de leads em Flow, não em regra de atribuição

| Alternativa | Por que não |
| --- | --- |
| Regra de atribuição de leads (Lead Assignment Rule) | é o recurso padrão para isso, mas só roda quando a tela marca "atribuir usando a regra ativa" ou a API manda o cabeçalho `AssignmentRuleHeader`; uma carga ou integração que esquece o cabeçalho deixa o lead com quem criou |
| **Flow depois de salvar, na criação** (escolhida) | roda em toda criação, venha de onde vier, e respeita o modo migração |

**Custo:** quem conhece Salesforce procura a regra de atribuição primeiro e não a encontra; está escrito aqui e na especificação.

## 3. Campo padrão antes de campo novo

`LeadSource`, `Type` e `LastStageChangeDate` foram usados em vez de campos customizados. **Exceção, achada na migração:** `LastStageChangeDate` é preenchida pela plataforma e não aceita carga, então toda oportunidade migrada apareceria com 0 dias na etapa. Daí o `Entrou_na_Etapa_em__c`, que o Flow 4 preenche e que a carga pode trazer. A conferência na org confirma que a data migrada é preservada e que mudar de etapa volta a data para hoje.

## 4. MRR como objeto Assinatura com resumo, não como número digitado

| Alternativa | Por que não |
| --- | --- |
| Campo de moeda `MRR__c` na conta, digitado | uma conta tem várias assinaturas ao mesmo tempo (1.289 para 562 contas); o número envelhece no dia seguinte |
| Salesforce CPQ ou Subscription Management | licença paga, e muito além do que um CRM de vendas precisa aqui |
| **`Assinatura__c` mestre-detalhe da conta, com resumo que soma só as ativas** (escolhida) | o MRR ativo se recalcula sozinho; conferido na org: R$ 1.290 + R$ 690 ativas e R$ 490 cancelada dão **R$ 1.980** |

**Custo:** mestre-detalhe herda o compartilhamento da conta e não deixa a assinatura existir sem conta, o que é o certo aqui, mas uma carga precisa trazer as contas antes.

## 5. Regras de validação só quando o campo muda

As regras de data de fechamento e de valor barram `ISNEW()` ou `ISCHANGED(...)`, e não todo salvamento. **Achado na primeira rodada do Flow 3:** com a regra valendo sempre, as 13 oportunidades paradas, todas com data de fechamento vencida, não aceitavam edição nenhuma, nem a do próprio Flow que grava a data do alerta. **Custo:** um registro antigo errado continua errado até alguém mexer naquele campo.

## 6. Modo migração por permissão customizada

| Alternativa | Por que não |
| --- | --- |
| Desligar regras e Flows durante a carga | é um deploy antes e outro depois, e quem usa a org nesse intervalo fica sem regra |
| Campo "pular validação" no registro | qualquer usuário com edição no campo pula as regras |
| **Permissão `Modo_Migracao`, só no conjunto `NovaTech_Migracao`** (escolhida) | as 7 regras e os Flows 1 e 2 checam `$Permission.Modo_Migracao`; só o usuário da carga recebe, e a conferência na org confirma que o administrador hoje **não** tem |

**Custo:** a permissão precisa ser retirada depois da carga, à mão (está no runbook). Esquecer deixa um usuário que pula todas as regras.

## 7. Filas com membro por papel (revisão de 10/12/2026)

| Alternativa | Por que não |
| --- | --- |
| Sem membro no repositório, adicionado à mão no Setup (o que existia) | ninguém adicionou: as 2 filas estavam com **0 membros** |
| Membro por usuário | grava o usuário no metadado e quebra quando a pessoa sai |
| **Membro por papel: `Gerente_Comercial` e subordinados** (escolhida) | os 15 vendedores e quem está acima deles veem as duas filas; quem entra no time herda pelo papel. Implantado em 10/12/2026; a conferência e o drift passaram depois |

**Custo:** Enterprise e PME veem as mesmas pessoas. Separar o time por segmento é decisão comercial, que os papéis por região do projeto 04 não modelam.

## 8. Deploy por manifesto, com teste a cada push

| Alternativa | Por que não |
| --- | --- |
| Change set | não versiona, não roda em CI, e não serve a uma org Developer Edition sem sandbox |
| Pacote desbloqueado (unlocked package) | exige Dev Hub e versionamento de pacote; pesado para uma org só |
| **`sf project deploy` com `manifest/package.xml`, `--dry-run` a cada push e implantação manual** (escolhida) | o manifesto lista cada peça pelo nome; o deploy de teste compila tudo sem gravar |

**Custo:** o deploy do CI depende do segredo `SF_AUTH_URL`, que **nunca foi criado**: até a revisão, todo push "passou" no workflow porque o job avisava e pulava. Está nos limites do README e no runbook.

## Desvios

1. **Flow 3 falhou na primeira rodada** por causa da regra de data (decisão 5). Corrigido na regra, não no Flow.
2. **`LastStageChangeDate` não aceita carga** (decisão 3). Campo novo `Entrou_na_Etapa_em__c` e Flow 4.
3. **Vendedor podia editar o score do lead.** Achado no projeto 14; o conjunto `NovaTech_Vendas` passou a dar só leitura, e 15 pessoas perderam a edição.
4. **Filas sem ninguém** (revisão de 10/12/2026). A conferência na org achou 0 membros; o teste que proibia qualquer membro para não gravar e-mail foi o que causou. Nenhum lead real tinha sido distribuído ainda, porque os 6.347 entraram em modo migração.
5. **O deploy contínuo nunca rodou** (revisão de 10/12/2026). Sem o segredo, o workflow pulava e aparecia como sucesso.
6. **O vendedor mexia no que o mede** (revisão de 10/12/2026, achado pela matriz e pela varredura de acesso do projeto 04). Permissão no Salesforce só soma: o perfil do projeto 04 dizia "ler a assinatura", e o `NovaTech_Vendas` daqui dava criar, editar e apagar, o que mudava o MRR das contas do próprio vendedor. Também editava a chave da migração, a data de entrada na etapa, a marca do alerta de parada e as entradas do score. Assinatura e 10 campos passaram a só leitura, com teste; implantado, e a conferência na org passou depois (os Flows rodam no contexto do sistema).
