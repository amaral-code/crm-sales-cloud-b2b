// Confere na org o que o README afirma: 7 regras, Flows 1, 2 e 4, o resumo de MRR e um lote de 200.
// Tudo dentro de um savepoint: no fim, Database.rollback desfaz cada registro criado.
// O Flow 3 (agendado, todo dia às 8h) não roda dentro de uma transação; ele fica de fora.
// python scripts/conferir.py   (roda este arquivo e grava medicoes/conferencia.json)
Savepoint sp = Database.setSavepoint();
Map<String, Object> r = new Map<String, Object>();
List<Map<String, Object>> c = new List<Map<String, Object>>();
// a regra de duplicidade da org barra registros parecidos; aqui ela avisa e deixa salvar, como numa carga
Database.DMLOptions dup = new Database.DMLOptions();
dup.DuplicateRuleHeader.allowSave = true;
dup.OptAllOrNone = false;
Date hoje = Date.today();
try {
    r.put('modo_migracao_no_usuario', FeatureManagement.checkPermission('Modo_Migracao'));
    // antes de criar qualquer registro: depois, a contagem incluiria os leads de teste desta transação
    r.put('leads_em_fila_antes_do_teste', [SELECT COUNT() FROM Lead WHERE Owner.Type = 'Queue' AND IsConverted = false]);
    Map<String, Id> fila = new Map<String, Id>();
    for (Group g : [SELECT Id, DeveloperName FROM Group WHERE Type = 'Queue' AND DeveloperName IN ('Vendas_Enterprise', 'Vendas_PME')]) {
        fila.put(g.DeveloperName, g.Id);
    }

    // ---------- 7 regras: o registro errado é barrado com a mensagem certa, o certo passa ----------
    Account conta = new Account(Name = 'Conferência 02');
    Database.insert(conta, dup);
    List<SObject> casos = new List<SObject>{
        new Lead(LastName = 'Sem contato', Company = 'Conf'),
        new Lead(LastName = 'Com e-mail', Company = 'Conf', Email = 'conf@exemplo.invalid'),
        new Lead(LastName = 'Score 150', Company = 'Conf', Email = 's@exemplo.invalid', Score_do_Lead__c = 150),
        new Lead(LastName = 'Score 100', Company = 'Conf', Email = 's2@exemplo.invalid', Score_do_Lead__c = 100),
        new Opportunity(Name = 'Perdida sem motivo', AccountId = conta.Id, StageName = 'Fechada Perdida', CloseDate = hoje),
        new Opportunity(Name = 'Perdida com motivo', AccountId = conta.Id, StageName = 'Fechada Perdida', CloseDate = hoje, Motivo_da_Perda__c = 'Preço'),
        new Opportunity(Name = 'Proposta sem valor', AccountId = conta.Id, StageName = 'Proposta', CloseDate = hoje.addDays(30)),
        new Opportunity(Name = 'Proposta com valor', AccountId = conta.Id, StageName = 'Proposta', CloseDate = hoje.addDays(30), Amount = 12000),
        new Opportunity(Name = 'Aberta no passado', AccountId = conta.Id, StageName = 'Qualificação', CloseDate = hoje.addDays(-1)),
        new Opportunity(Name = 'Aberta no futuro', AccountId = conta.Id, StageName = 'Qualificação', CloseDate = hoje.addDays(30)),
        new Assinatura__c(Conta__c = conta.Id, MRR__c = 100, Status__c = 'Ativa', Inicio__c = hoje, Fim__c = hoje.addDays(-1)),
        new Assinatura__c(Conta__c = conta.Id, MRR__c = 100, Status__c = 'Cancelada', Inicio__c = hoje.addDays(-60)),
        new Assinatura__c(Conta__c = conta.Id, MRR__c = 100, Status__c = 'Cancelada', Inicio__c = hoje.addDays(-60), Fim__c = hoje)
    };
    List<String> nomes = new List<String>{
        'lead sem e-mail nem telefone', 'lead com e-mail', 'score 150', 'score 100',
        'perda sem motivo', 'perda com motivo', 'proposta sem valor', 'proposta com valor',
        'aberta com fechamento no passado', 'aberta com fechamento no futuro',
        'assinatura com fim antes do início', 'cancelada sem fim', 'cancelada com fim'
    };
    List<Boolean> deveSalvar = new List<Boolean>{ false, true, false, true, false, true, false, true, false, true, false, false, true };
    List<Map<String, Object>> regras = new List<Map<String, Object>>();
    for (Integer i = 0; i < casos.size(); i++) {
        Database.SaveResult s = Database.insert(casos[i], dup);
        String msg = s.isSuccess() ? '' : s.getErrors()[0].getMessage();
        regras.add(new Map<String, Object>{
            'caso' => nomes[i], 'deveria_salvar' => deveSalvar[i], 'salvou' => s.isSuccess(),
            'mensagem' => msg, 'ok' => s.isSuccess() == deveSalvar[i]
        });
    }
    r.put('regras', regras);

    // ---------- Flow 1: distribuição de leads pela fila ----------
    List<Lead> porte = new List<Lead>{
        new Lead(LastName = 'Grande', Company = 'Conf', Email = 'g@exemplo.invalid', Porte_da_Empresa__c = '1000+'),
        new Lead(LastName = 'Média', Company = 'Conf', Email = 'm@exemplo.invalid', Porte_da_Empresa__c = '201-1000'),
        new Lead(LastName = 'Pequena', Company = 'Conf', Email = 'p@exemplo.invalid', Porte_da_Empresa__c = '11-50'),
        new Lead(LastName = 'Sem porte', Company = 'Conf', Email = 'sp@exemplo.invalid')
    };
    Database.insert(porte, dup);
    Map<Id, Lead> lidos = new Map<Id, Lead>([SELECT OwnerId FROM Lead WHERE Id IN :porte]);
    List<String> esperado = new List<String>{ 'Vendas_Enterprise', 'Vendas_Enterprise', 'Vendas_PME', 'Vendas_PME' };
    List<Map<String, Object>> distrib = new List<Map<String, Object>>();
    for (Integer i = 0; i < porte.size(); i++) {
        Id dono = lidos.get(porte[i].Id).OwnerId;
        distrib.add(new Map<String, Object>{
            'porte' => porte[i].Porte_da_Empresa__c == null ? '(vazio)' : porte[i].Porte_da_Empresa__c,
            'fila_esperada' => esperado[i], 'ok' => dono == fila.get(esperado[i])
        });
    }
    r.put('flow1_distribuicao', distrib);
    // quem vê os leads que caem na fila: membro direto ou por papel (o papel conta com os subordinados)
    Map<String, Integer> membros = new Map<String, Integer>{ 'Vendas_Enterprise' => 0, 'Vendas_PME' => 0 };
    for (AggregateResult g : [SELECT Group.DeveloperName nome, COUNT(Id) n FROM GroupMember
                              WHERE Group.DeveloperName IN ('Vendas_Enterprise', 'Vendas_PME') GROUP BY Group.DeveloperName]) {
        membros.put((String) g.get('nome'), (Integer) g.get('n'));
    }
    r.put('membros_das_filas', membros);

    // ---------- Flow 2: follow-up quando a oportunidade muda para Proposta; Flow 4: data da etapa ----------
    Opportunity o = new Opportunity(Name = 'Follow-up', AccountId = conta.Id, StageName = 'Qualificação', CloseDate = hoje.addDays(30));
    Database.insert(o, dup);
    Opportunity lida = [SELECT Entrou_na_Etapa_em__c, Dias_na_Etapa_Atual__c FROM Opportunity WHERE Id = :o.Id];
    Map<String, Object> f4 = new Map<String, Object>{ 'criada_hoje_entrou_em_hoje' => lida.Entrou_na_Etapa_em__c == hoje, 'criada_hoje_dias' => lida.Dias_na_Etapa_Atual__c };
    Opportunity migrada = new Opportunity(Name = 'Migrada', AccountId = conta.Id, StageName = 'Qualificação', CloseDate = hoje.addDays(30), Entrou_na_Etapa_em__c = Date.newInstance(2026, 10, 1));
    Database.insert(migrada, dup);
    f4.put('data_da_migracao_preservada', [SELECT Entrou_na_Etapa_em__c FROM Opportunity WHERE Id = :migrada.Id].Entrou_na_Etapa_em__c == Date.newInstance(2026, 10, 1));

    o.StageName = 'Proposta';
    o.Amount = 24000;
    Database.update(o, dup);
    f4.put('mudou_de_etapa_volta_para_hoje', [SELECT Entrou_na_Etapa_em__c FROM Opportunity WHERE Id = :o.Id].Entrou_na_Etapa_em__c == hoje);
    r.put('flow4_data_da_etapa', f4);
    String assunto = 'Ligar para o cliente sobre a proposta';
    List<Task> t1 = [SELECT ActivityDate, Priority FROM Task WHERE WhatId = :o.Id AND Subject = :assunto];
    o.Amount = 30000;
    Database.update(o, dup);
    Integer depois = [SELECT COUNT() FROM Task WHERE WhatId = :o.Id AND Subject = :assunto];
    r.put('flow2_follow_up', new Map<String, Object>{
        'tarefas_ao_mudar_para_proposta' => t1.size(),
        'vence_em_2_dias' => t1.size() == 1 && t1[0].ActivityDate == hoje.addDays(2),
        'prioridade' => t1.isEmpty() ? null : t1[0].Priority,
        'tarefas_depois_de_editar_de_novo' => depois
    });

    // ---------- resumo do MRR: só as ativas entram ----------
    Account a2 = new Account(Name = 'Conferência MRR');
    Database.insert(a2, dup);
    Database.insert(new List<Assinatura__c>{
        new Assinatura__c(Conta__c = a2.Id, MRR__c = 1290, Status__c = 'Ativa', Inicio__c = hoje.addDays(-90)),
        new Assinatura__c(Conta__c = a2.Id, MRR__c = 690, Status__c = 'Ativa', Inicio__c = hoje.addDays(-30)),
        new Assinatura__c(Conta__c = a2.Id, MRR__c = 490, Status__c = 'Cancelada', Inicio__c = hoje.addDays(-200), Fim__c = hoje.addDays(-10))
    }, dup);
    r.put('mrr_ativo', [SELECT MRR_Ativo__c FROM Account WHERE Id = :a2.Id].MRR_Ativo__c);

    // ---------- falha provocada: lote de 200, como numa importação ----------
    List<String> portes = new List<String>{ '1-10', '11-50', '51-200', '201-1000', '1000+' };
    List<Lead> lote = new List<Lead>();
    for (Integer i = 0; i < 200; i++) {
        lote.add(new Lead(LastName = 'Lote ' + i, Company = 'Lote', Email = 'lote' + i + '@exemplo.invalid', Porte_da_Empresa__c = portes[Math.mod(i, 5)]));
    }
    Integer cpu0 = Limits.getCpuTime(), q0 = Limits.getQueries(), d0 = Limits.getDmlStatements();
    Database.SaveResult[] sl = Database.insert(lote, dup);
    Map<String, Object> loteLeads = new Map<String, Object>{
        'cpu_ms' => Limits.getCpuTime() - cpu0, 'consultas' => Limits.getQueries() - q0, 'dml' => Limits.getDmlStatements() - d0
    };
    Integer salvos = 0, certos = 0;
    for (Database.SaveResult s : sl) {
        if (s.isSuccess()) salvos++;
    }
    for (Lead l : [SELECT OwnerId, Porte_da_Empresa__c FROM Lead WHERE Id IN :lote]) {
        String quer = (l.Porte_da_Empresa__c == '201-1000' || l.Porte_da_Empresa__c == '1000+') ? 'Vendas_Enterprise' : 'Vendas_PME';
        if (l.OwnerId == fila.get(quer)) certos++;
    }
    loteLeads.put('salvos', salvos);
    loteLeads.put('na_fila_certa', certos);

    List<Opportunity> ops = new List<Opportunity>();
    for (Integer i = 0; i < 200; i++) {
        ops.add(new Opportunity(Name = 'Lote ' + i, AccountId = conta.Id, StageName = 'Qualificação', CloseDate = hoje.addDays(30)));
    }
    Database.insert(ops, dup);
    for (Opportunity x : ops) {
        x.StageName = 'Proposta';
        x.Amount = 1000;
    }
    cpu0 = Limits.getCpuTime();
    q0 = Limits.getQueries();
    d0 = Limits.getDmlStatements();
    Database.update(ops, dup);
    Map<String, Object> loteOps = new Map<String, Object>{
        'cpu_ms' => Limits.getCpuTime() - cpu0, 'consultas' => Limits.getQueries() - q0, 'dml' => Limits.getDmlStatements() - d0,
        'tarefas_criadas' => [SELECT COUNT() FROM Task WHERE WhatId IN :ops AND Subject = :assunto]
    };
    r.put('lote_200_leads', loteLeads);
    r.put('lote_200_oportunidades_para_proposta', loteOps);
    r.put('limites_da_transacao', new Map<String, Object>{
        'cpu_ms_usado' => Limits.getCpuTime(), 'cpu_ms_teto' => Limits.getLimitCpuTime(),
        'consultas_usadas' => Limits.getQueries(), 'consultas_teto' => Limits.getLimitQueries()
    });
} catch (Exception e) {
    r.put('erro', e.getTypeName() + ': ' + e.getMessage() + ' linha ' + e.getLineNumber());
} finally {
    Database.rollback(sp);
}
r.put('sobras_depois_do_rollback', [SELECT COUNT() FROM Lead WHERE Company IN ('Conf', 'Lote')] + [SELECT COUNT() FROM Account WHERE Name LIKE 'Conferência%']);
System.debug('RESULTADO ' + JSON.serialize(r));
