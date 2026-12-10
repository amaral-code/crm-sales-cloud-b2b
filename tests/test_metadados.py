"""Confere os metadados sem precisar de org: o que o manifesto promete existe, e segue a especificação.

Cada teste pega um erro que o deploy só mostraria tarde (ou nunca): peça fora do manifesto não
volta no retrieve, etapa com probabilidade trocada distorce a previsão, Flow salvo como rascunho
não roda.
"""
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
FONTE = RAIZ / "force-app/main/default"
NS = {"m": "http://soap.sforce.com/2006/04/metadata"}

# tipo do manifesto -> como o nome vira caminho em force-app
CAMINHO = {
    "GlobalValueSet": lambda n: f"globalValueSets/{n}.globalValueSet-meta.xml",
    "CustomObject": lambda n: f"objects/{n}/{n}.object-meta.xml",
    "CustomTab": lambda n: f"tabs/{n}.tab-meta.xml",
    "CustomPermission": lambda n: f"customPermissions/{n}.customPermission-meta.xml",
    "StandardValueSet": lambda n: f"standardValueSets/{n}.standardValueSet-meta.xml",
    "CustomField": lambda n: "objects/{}/fields/{}.field-meta.xml".format(*n.split(".")),
    "ValidationRule": lambda n: "objects/{}/validationRules/{}.validationRule-meta.xml".format(*n.split(".")),
    "Queue": lambda n: f"queues/{n}.queue-meta.xml",
    "Layout": lambda n: f"layouts/{n}.layout-meta.xml",
    "PermissionSet": lambda n: f"permissionsets/{n}.permissionset-meta.xml",
    "Flow": lambda n: f"flows/{n}.flow-meta.xml",
    "Report": lambda n: f"reports/{n}.report-meta.xml" if "/" in n else f"reports/{n}.reportFolder-meta.xml",
    "Dashboard": lambda n: f"dashboards/{n}.dashboard-meta.xml" if "/" in n else f"dashboards/{n}.dashboardFolder-meta.xml",
}


def ler(caminho):
    return ET.parse(FONTE / caminho).getroot()


def manifesto():
    raiz = ET.parse(RAIZ / "manifest/package.xml").getroot()
    return [(t.find("m:name", NS).text, m.text) for t in raiz.findall("m:types", NS) for m in t.findall("m:members", NS)]


def test_cada_peca_do_manifesto_existe():
    faltando = [f"{tipo} {nome}" for tipo, nome in manifesto() if not (FONTE / CAMINHO[tipo](nome)).exists()]
    assert not faltando


def test_nenhum_arquivo_fora_do_manifesto():
    # o que não está no manifesto não volta no retrieve: ficaria velho no Git sem ninguém ver
    prometidos = {CAMINHO[tipo](nome) for tipo, nome in manifesto()}
    arquivos = {p.relative_to(FONTE).as_posix() for p in FONTE.rglob("*-meta.xml")}
    assert arquivos - prometidos == set()


def test_todos_os_xml_sao_validos():
    for p in FONTE.rglob("*-meta.xml"):
        ET.parse(p)


def test_etapas_iguais_as_do_funil_dos_outros_projetos():
    valores = ler("standardValueSets/OpportunityStage.standardValueSet-meta.xml").findall("m:standardValue", NS)
    etapas = [(v.find("m:fullName", NS).text, int(v.find("m:probability", NS).text),
               v.find("m:closed", NS).text, v.find("m:won", NS).text) for v in valores]
    assert etapas == [
        ("Qualificação", 10, "false", "false"), ("Descoberta", 25, "false", "false"),
        ("Proposta", 50, "false", "false"), ("Negociação", 75, "false", "false"),
        ("Fechada Ganha", 100, "true", "true"), ("Fechada Perdida", 0, "true", "false"),
    ]


def test_origens_do_lead_iguais_as_do_gerador():
    valores = ler("standardValueSets/LeadSource.standardValueSet-meta.xml").findall("m:standardValue/m:fullName", NS)
    assert [v.text for v in valores] == ["Google Ads", "LinkedIn Ads", "E-mail", "Webinar", "Evento", "Indicação", "Orgânico"]


def test_status_do_lead_iguais_aos_do_gerador():
    # o gerador usa novo, em_qualificacao, descartado e convertido; status em inglês deixaria
    # os 5.650 leads descartados sem lugar na migração
    valores = ler("standardValueSets/LeadStatus.standardValueSet-meta.xml").findall("m:standardValue", NS)
    status = [(v.find("m:fullName", NS).text, v.find("m:converted", NS).text) for v in valores]
    assert status == [("Novo", "false"), ("Em qualificação", "false"), ("Descartado", "false"), ("Convertido", "true")]
    assert valores[0].find("m:default", NS).text == "true"


def campos_existentes():
    padrao = {"StageName", "Amount", "CloseDate", "IsClosed", "Email", "Phone", "LastStageChangeDate", "CreatedDate"}
    return padrao | {p.name.split(".")[0] for p in FONTE.glob("objects/*/fields/*.field-meta.xml")}


@pytest.mark.parametrize("regra", sorted(FONTE.glob("objects/*/validationRules/*.validationRule-meta.xml")),
                         ids=lambda p: p.name.split(".")[0])
def test_regra_ativa_e_so_usa_campos_que_existem(regra):
    raiz = ET.parse(regra).getroot()
    assert raiz.find("m:active", NS).text == "true"
    formula = raiz.find("m:errorConditionFormula", NS).text
    funcoes = {"ISPICKVAL", "ISBLANK", "TEXT", "CASE", "NOT", "TODAY", "ISNEW", "ISCHANGED", "Modo_Migracao"}
    usados = set(re.findall(r"\b([A-Za-z_]+)\b(?=\s*[,)=<>&|]|\s*$)", re.sub(r'"[^"]*"', "", formula))) - funcoes
    assert usados <= campos_existentes(), usados - campos_existentes()


def test_regra_de_valor_cobre_as_etapas_depois_da_proposta():
    formula = ler("objects/Opportunity/validationRules/Valor_Obrigatorio_na_Proposta.validationRule-meta.xml") \
        .find("m:errorConditionFormula", NS).text
    for etapa in ["Proposta", "Negociação", "Fechada Ganha"]:
        assert f'"{etapa}"' in formula
    assert '"Fechada Perdida"' not in formula  # perda sem valor é aceitável
    # mesma lição da regra da data: só quem cria ou mexe na etapa/valor, senão trava o Flow 3
    assert "ISNEW()" in formula and "ISCHANGED(StageName)" in formula and "ISCHANGED(Amount)" in formula


def test_score_do_lead_limitado_a_0_a_100():
    formula = ler("objects/Lead/validationRules/Score_Entre_0_e_100.validationRule-meta.xml")         .find("m:errorConditionFormula", NS).text
    assert "Score_do_Lead__c < 0" in formula and "Score_do_Lead__c > 100" in formula


def test_regra_da_data_nao_trava_oportunidade_ja_vencida():
    # sem ISNEW/ISCHANGED, a oportunidade parada (quase sempre com data vencida) não aceita edição
    # nenhuma, nem a do Flow 3: foi o que derrubou a primeira rodada dele na org
    formula = ler("objects/Opportunity/validationRules/Fechamento_Nao_Pode_Estar_no_Passado.validationRule-meta.xml")         .find("m:errorConditionFormula", NS).text
    assert "ISNEW()" in formula and "ISCHANGED(CloseDate)" in formula


@pytest.mark.parametrize("nome", ["Distribuicao_de_Leads", "Follow_up_da_Proposta", "Alerta_de_Oportunidade_Parada",
                                  "Data_de_Entrada_na_Etapa"])
def test_flow_ativo(nome):
    assert ler(f"flows/{nome}.flow-meta.xml").find("m:status", NS).text == "Active"


def test_distribuicao_manda_empresa_grande_para_enterprise():
    expr = ler("flows/Distribuicao_de_Leads.flow-meta.xml").find("m:formulas/m:expression", NS).text
    assert '"201-1000"' in expr and '"1000+"' in expr
    assert expr.index('"Vendas_Enterprise"') < expr.index('"Vendas_PME"')  # PME é o "senão"
    filas = {p.name.split(".")[0] for p in FONTE.glob("queues/*.queue-meta.xml")}
    assert {"Vendas_Enterprise", "Vendas_PME"} <= filas


def test_follow_up_so_dispara_quando_a_etapa_muda_para_proposta():
    formula = ler("flows/Follow_up_da_Proposta.flow-meta.xml").find("m:start/m:filterFormula", NS).text
    assert 'ISPICKVAL({!$Record.StageName}, "Proposta")' in formula
    assert "ISCHANGED({!$Record.StageName})" in formula  # sem isso, toda edição criaria tarefa


@pytest.mark.parametrize("regra", sorted(FONTE.glob("objects/*/validationRules/*.validationRule-meta.xml")),
                         ids=lambda p: p.name.split(".")[0])
def test_regra_respeita_o_modo_migracao(regra):
    formula = ET.parse(regra).getroot().find("m:errorConditionFormula", NS).text
    assert formula.startswith("NOT($Permission.Modo_Migracao) && (")


@pytest.mark.parametrize("nome", ["Distribuicao_de_Leads", "Follow_up_da_Proposta"])
def test_carga_nao_troca_dono_nem_cria_tarefa(nome):
    formula = ler(f"flows/{nome}.flow-meta.xml").find("m:start/m:filterFormula", NS).text
    assert "NOT({!$Permission.Modo_Migracao})" in formula


def test_modo_migracao_so_num_conjunto_proprio():
    # se estivesse no conjunto de vendas, todo vendedor pularia as regras
    assert ler("permissionsets/NovaTech_Vendas.permissionset-meta.xml").find("m:customPermissions", NS) is None
    dado = ler("permissionsets/NovaTech_Migracao.permissionset-meta.xml").find("m:customPermissions", NS)
    assert (dado.find("m:name", NS).text, dado.find("m:enabled", NS).text) == ("Modo_Migracao", "true")


@pytest.mark.parametrize("obj", ["Lead", "Account", "Contact", "Opportunity", "Assinatura__c"])
def test_id_externo_para_o_upsert_da_migracao(obj):
    raiz = ler(f"objects/{obj}/fields/ID_NovaTech__c.field-meta.xml")
    assert raiz.find("m:externalId", NS).text == "true"
    assert raiz.find("m:unique", NS).text == "true"  # sem unicidade, duas linhas com o mesmo id duplicariam


def test_alerta_roda_todo_dia_as_8h_e_nao_repete_na_semana():
    raiz = ler("flows/Alerta_de_Oportunidade_Parada.flow-meta.xml")
    agenda = raiz.find("m:start/m:schedule", NS)
    assert agenda.find("m:frequency", NS).text == "Daily"
    assert agenda.find("m:startTime", NS).text.startswith("08:00")
    formulas = {f.find("m:name", NS).text: f.find("m:expression", NS).text for f in raiz.findall("m:formulas", NS)}
    assert formulas["SeteDiasAtras"] == "TODAY() - 7"
    atualiza = raiz.find("m:recordUpdates/m:inputAssignments", NS)
    assert atualiza.find("m:field", NS).text == "Alerta_Parada_Enviado_em__c"


def test_dias_na_etapa_usa_a_data_que_a_migracao_consegue_gravar():
    # LastStageChangeDate é do sistema e não aceita carga: sem o campo próprio, toda
    # oportunidade migrada apareceria com 0 dias na etapa
    formula = ler("objects/Opportunity/fields/Dias_na_Etapa_Atual__c.field-meta.xml").find("m:formula", NS).text
    assert formula.index("Entrou_na_Etapa_em__c") < formula.index("LastStageChangeDate")


def test_data_de_entrada_nao_sobrescreve_a_data_da_migracao():
    start = ler("flows/Data_de_Entrada_na_Etapa.flow-meta.xml").find("m:start", NS)
    assert start.find("m:triggerType", NS).text == "RecordBeforeSave"
    formula = start.find("m:filterFormula", NS).text
    assert "ISBLANK({!$Record.Entrou_na_Etapa_em__c})" in formula  # criação com data vinda da carga
    assert "NOT(ISCHANGED({!$Record.Entrou_na_Etapa_em__c}))" in formula  # atualização que já traz a data


def tipo_do_campo(p):
    return ET.parse(p).getroot().find("m:type", NS).text


def test_conjunto_de_permissoes_cobre_todos_os_campos():
    raiz = ler("permissionsets/NovaTech_Vendas.permissionset-meta.xml")
    liberados = {f.find("m:field", NS).text: f.find("m:editable", NS).text for f in raiz.findall("m:fieldPermissions", NS)}
    arquivos = {f"{p.parent.parent.name}.{p.name.split('.')[0]}": p for p in FONTE.glob("objects/*/fields/*.field-meta.xml")}
    # mestre-detalhe é sempre obrigatório: o Salesforce não aceita permissão de campo para ele
    campos = {c for c, p in arquivos.items() if tipo_do_campo(p) != "MasterDetail"}
    assert set(liberados) == campos
    calculados = {c for c, p in arquivos.items() if tipo_do_campo(p) == "Summary"
                  or ET.parse(p).getroot().find("m:formula", NS) is not None}
    assert {c for c in calculados if liberados[c] == "true"} == set()  # calculado não se edita
    objetos = {o.find("m:object", NS).text: o.find("m:allowRead", NS).text for o in raiz.findall("m:objectPermissions", NS)}
    assert objetos == {"Account": "true", "Assinatura__c": "true"}  # Assinatura depende de ler Conta


def test_status_da_assinatura_iguais_aos_do_gerador():
    valores = ler("objects/Assinatura__c/fields/Status__c.field-meta.xml").findall(".//m:value/m:fullName", NS)
    assert [v.text for v in valores] == ["Ativa", "Cancelada"]


def test_mrr_da_conta_e_a_soma_das_assinaturas_ativas():
    raiz = ler("objects/Account/fields/MRR_Ativo__c.field-meta.xml")
    assert raiz.find("m:type", NS).text == "Summary"
    assert raiz.find("m:summaryOperation", NS).text == "sum"
    assert raiz.find("m:summarizedField", NS).text == "Assinatura__c.MRR__c"
    filtro = raiz.find("m:summaryFilterItems", NS)
    assert (filtro.find("m:field", NS).text, filtro.find("m:value", NS).text) == ("Assinatura__c.Status__c", "Ativa")
    # o MRR digitado à mão saiu: dois MRR na mesma conta acabariam discordando
    assert not (FONTE / "objects/Account/fields/MRR__c.field-meta.xml").exists()


def test_vendedor_nao_edita_o_score():
    # o score vem do modelo do projeto 14: quem grava é só o conjunto de carga de lá
    campos = {f.find("m:field", NS).text: f for f in ler("permissionsets/NovaTech_Vendas.permissionset-meta.xml")
              .findall("m:fieldPermissions", NS)}
    score = campos["Lead.Score_do_Lead__c"]
    assert (score.find("m:readable", NS).text, score.find("m:editable", NS).text) == ("true", "false")


def test_assinatura_e_detalhe_da_conta():
    raiz = ler("objects/Assinatura__c/fields/Conta__c.field-meta.xml")
    assert (raiz.find("m:type", NS).text, raiz.find("m:referenceTo", NS).text) == ("MasterDetail", "Account")
    assert ler("objects/Assinatura__c/Assinatura__c.object-meta.xml").find("m:sharingModel", NS).text == "ControlledByParent"


def test_painel_usa_os_cinco_relatorios():
    usados = {r.text for r in ler("dashboards/NovaTech_Vendas/Painel_do_gerente_comercial.dashboard-meta.xml")
              .iter("{http://soap.sforce.com/2006/04/metadata}report")}
    relatorios = {f"NovaTech_Vendas/{p.name.split('.')[0]}" for p in FONTE.glob("reports/NovaTech_Vendas/*.report-meta.xml")}
    assert usados == relatorios and len(relatorios) == 5


def test_nenhum_email_ou_usuario_no_repositorio():
    # painel com usuário fixo e fila com membro por usuário gravariam o e-mail de quem configurou;
    # membro por papel não grava ninguém (revisão de 10/12/2026: proibir todo membro deixou as filas vazias)
    for p in FONTE.rglob("*-meta.xml"):
        texto = p.read_text(encoding="utf-8")
        assert not re.search(r"[\w.+-]+@[\w-]+\.(com|br|org|net)\b", texto), p.name
        assert "<runningUser>" not in texto and "<users>" not in texto


@pytest.mark.parametrize("fila", ["Vendas_Enterprise", "Vendas_PME"])
def test_fila_de_leads_tem_quem_veja(fila):
    """Lead distribuído para fila sem membro não é visto por ninguém (achado da conferência na org)."""
    papeis = [e.text for e in ler(f"queues/{fila}.queue-meta.xml").iter(
        "{http://soap.sforce.com/2006/04/metadata}roleAndSubordinate")]
    assert papeis == ["Gerente_Comercial"]


def test_vendedor_so_le_a_assinatura():
    # o MRR da conta é o resumo das assinaturas, e o vendedor é medido por ele: quem é medido
    # não mexe no número (achado pela matriz de acesso do projeto 04 em 10/12/2026)
    raiz = ler("permissionsets/NovaTech_Vendas.permissionset-meta.xml")
    obj = next(o for o in raiz.findall("m:objectPermissions", NS) if o.find("m:object", NS).text == "Assinatura__c")
    assert {k: obj.find(f"m:{k}", NS).text for k in ("allowRead", "allowCreate", "allowEdit", "allowDelete")} == {
        "allowRead": "true", "allowCreate": "false", "allowEdit": "false", "allowDelete": "false"}
    editaveis = [f.find("m:field", NS).text for f in raiz.findall("m:fieldPermissions", NS)
                 if f.find("m:field", NS).text.startswith("Assinatura__c.") and f.find("m:editable", NS).text == "true"]
    assert editaveis == []


SO_LEITURA_PARA_O_VENDEDOR = [
    # a chave da migração (projeto 03): mudar uma faz a próxima carga duplicar ou sobrescrever outro registro
    "Account.ID_NovaTech__c", "Contact.ID_NovaTech__c", "Lead.ID_NovaTech__c", "Opportunity.ID_NovaTech__c",
    # quem mantém é o Flow: voltar a data ou apagar a marca cala o alerta de oportunidade parada
    "Opportunity.Entrou_na_Etapa_em__c", "Opportunity.Alerta_Parada_Enviado_em__c",
    # entradas do score do projeto 14: vêm do marketing, e o vendedor inflaria o próprio lead
    "Lead.Emails_Abertos__c", "Lead.Visitas_ao_Site__c", "Lead.Pediu_Demonstracao__c", "Lead.Participou_de_Webinar__c",
]


@pytest.mark.parametrize("campo", SO_LEITURA_PARA_O_VENDEDOR)
def test_vendedor_nao_mexe_no_que_o_mede(campo):
    # achados pela varredura de acesso do projeto 04 em 10/12/2026
    campos = {f.find("m:field", NS).text: f for f in ler("permissionsets/NovaTech_Vendas.permissionset-meta.xml")
              .findall("m:fieldPermissions", NS)}
    assert (campos[campo].find("m:readable", NS).text, campos[campo].find("m:editable", NS).text) == ("true", "false")
