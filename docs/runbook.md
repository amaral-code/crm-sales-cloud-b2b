# Runbook

O que fazer quando algo quebra ou precisa mudar na org `novatech`. Todo comando assume a org conectada na Salesforce CLI com o alias `novatech`.

## Conferir se a org está saudável

```bash
python scripts/drift.py       # a org ainda é o que está no git?
python scripts/conferir.py    # regras, Flows, filas e lote de 200, com rollback
```

Os dois gravam em `medicoes/` e saem com código 1 se algo estiver errado. O `conferir.py` não deixa registro na org: tudo roda dentro de um savepoint, e o resultado diz quantos registros sobraram (tem que ser 0).

## Implantar uma mudança

1. `pytest -q` e `sf project deploy start --dry-run --manifest manifest/package.xml --target-org novatech --test-level NoTestRun`.
2. Se passar: o mesmo comando sem `--dry-run`.
3. `python scripts/drift.py` para confirmar que a org ficou igual ao git, e `python scripts/conferir.py`.

**Desfazer:** não existe "desfazer deploy" no Salesforce. Volte o git para a versão anterior (`git checkout vX.Y.Z -- force-app manifest`) e implante de novo. Campo apagado não volta por deploy: tirar um campo do manifesto não apaga da org, e apagar exige `destructiveChanges.xml`.

## O deploy pelo GitHub Actions não faz nada

O workflow `Deploy na org` precisa do segredo `SF_AUTH_URL`. Sem ele, o job escreve um aviso e termina com sucesso, o que esconde que nada aconteceu. Para criar (só o dono da org; a URL vai direto da CLI para o GitHub):

```bash
sf org display --target-org novatech --verbose --json | python -c "import json,sys; print(json.load(sys.stdin)['result']['sfdxAuthUrl'], end='')" | gh secret set SF_AUTH_URL -R amaral-code/crm-sales-cloud-b2b
```

## Um lead novo não apareceu para ninguém

1. Veja o dono: `sf data query -o novatech -q "SELECT Owner.Name, Owner.Type, Porte_da_Empresa__c FROM Lead ORDER BY CreatedDate DESC LIMIT 5"`.
2. Dono do tipo `Queue` é o esperado: o Flow 1 manda 201 funcionários ou mais para `Vendas_Enterprise` e o resto para `Vendas_PME`.
3. Confira se a fila tem gente: `SELECT Group.DeveloperName, COUNT(Id) FROM GroupMember WHERE Group.DeveloperName LIKE 'Vendas_%' GROUP BY Group.DeveloperName`. Sem linha para a fila, ninguém a vê; o `conferir.py` acusa isso como falha.
4. Dono do tipo `User`, sendo quem criou: o lead entrou com a permissão de modo migração (o Flow 1 pula) ou o Flow está inativo.

## O alerta de oportunidade parada não criou tarefa

O Flow 3 roda todo dia às 8h (horário de Brasília) e não dá para rodar dentro de uma transação de teste. Confira:

```bash
sf data query -o novatech -q "SELECT State, PreviousFireTime, NextFireTime FROM CronTrigger WHERE CronJobDetail.Name LIKE 'Alerta_de_Oportunidade_Parada%'"
sf data query -o novatech -q "SELECT DAY_ONLY(CreatedDate) dia, COUNT(Id) FROM Task WHERE Subject = 'Oportunidade parada há mais de 30 dias na mesma etapa' GROUP BY DAY_ONLY(CreatedDate)"
```

- `State` diferente de `WAITING`: o agendamento parou; desative e ative o Flow de novo.
- Rodou, mas sem tarefa: a oportunidade pode ter recebido alerta há menos de 7 dias (`Alerta_Parada_Enviado_em__c`), que é a trava contra repetição.
- Erro do Flow chega por e-mail para o administrador ("Flow Error"); foi assim que a primeira falha apareceu.

## Uma regra de validação barrou uma edição legítima

A mensagem diz qual regra. As de data de fechamento e de valor só valem quando o campo muda (decisão 5), então editar outro campo de um registro antigo passa. Se a regra estiver errada, corrija no XML em `force-app/main/default/objects/*/validationRules/`, rode os testes e implante. Não desative a regra pelo Setup: a próxima implantação a liga de novo, e o drift acusa a diferença.

## Carga de dados (migração)

1. `sf org assign permset --name NovaTech_Migracao --target-org novatech --on-behalf-of <usuário da carga>`.
2. Carregue por upsert com `ID_NovaTech__c` (a mesma linha duas vezes vira um registro só).
3. **Retire a permissão** no Setup, em Conjuntos de permissões, ou com `sf data delete record` em `PermissionSetAssignment`. Usuário com a permissão pula as 7 regras e os Flows 1 e 2.
4. `python scripts/conferir.py`: o campo `modo_migracao_no_usuario` tem que voltar `false`.

## O drift acusou diferença

`medicoes/drift.json` lista os arquivos `diferentes`, `so_no_git` e `so_na_org`. Alguém mudou pelo Setup. Decida qual lado vale: se a mudança da org é a certa, traga para o git com `sf project retrieve start --metadata <tipo>:<nome>`, revise o diff e commite; se não, implante o git por cima.
