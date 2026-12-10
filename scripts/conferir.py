"""Roda scripts/apex/conferir_na_org.apex na org e grava medicoes/conferencia.json.

    python scripts/conferir.py [alias]     # padrão: novatech

Não deixa nada na org: o Apex abre um savepoint e desfaz tudo no fim. Sai
com código 1 se alguma checagem falhar, para servir em CI.
"""

import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def rodar(alias: str) -> dict:
    saida = subprocess.run(
        ["sf", "apex", "run", "-f", str(RAIZ / "scripts/apex/conferir_na_org.apex"), "-o", alias, "--json"],
        capture_output=True, text=True, encoding="utf-8", shell=sys.platform == "win32")
    j = json.loads(saida.stdout)
    res = j.get("result") or {}
    if not res.get("success"):
        raise SystemExit(res.get("compileProblem") or res.get("exceptionMessage") or j.get("message"))
    linha = next(x for x in res["logs"].splitlines() if "USER_DEBUG" in x and "RESULTADO {" in x)
    return json.loads(linha[linha.index("RESULTADO {") + 10:])


def falhas(r: dict) -> list[str]:
    erros = [f"erro no Apex: {r['erro']}"] if "erro" in r else []
    erros += [f"regra: {x['caso']}" for x in r.get("regras", []) if not x["ok"]]
    erros += [f"distribuição: {x['porte']}" for x in r.get("flow1_distribuicao", []) if not x["ok"]]
    erros += [f"fila {nome} sem ninguém: o lead distribuído para ela não é visto"
              for nome, n in r.get("membros_das_filas", {}).items() if n == 0]
    f2 = r.get("flow2_follow_up", {})
    if f2.get("tarefas_ao_mudar_para_proposta") != 1 or f2.get("tarefas_depois_de_editar_de_novo") != 1 or not f2.get("vence_em_2_dias"):
        erros.append("follow-up da proposta")
    erros += [f"data da etapa: {k}" for k, v in r.get("flow4_data_da_etapa", {}).items()
              if isinstance(v, bool) and not v]
    if r.get("mrr_ativo") != 1980:
        erros.append(f"MRR ativo {r.get('mrr_ativo')} em vez de 1980")
    lote = r.get("lote_200_leads", {})
    if lote.get("salvos") != 200 or lote.get("na_fila_certa") != 200:
        erros.append("lote de 200 leads")
    if r.get("lote_200_oportunidades_para_proposta", {}).get("tarefas_criadas") != 200:
        erros.append("lote de 200 oportunidades")
    if r.get("sobras_depois_do_rollback"):
        erros.append(f"{r['sobras_depois_do_rollback']} registros ficaram na org")
    return erros


def main() -> None:
    r = rodar(sys.argv[1] if len(sys.argv) > 1 else "novatech")
    r["falhas"] = falhas(r)
    destino = RAIZ / "medicoes" / "conferencia.json"
    destino.parent.mkdir(exist_ok=True)
    destino.write_text(json.dumps(r, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    regras = r.get("regras", [])
    print(f"regras: {sum(x['ok'] for x in regras)} de {len(regras)} casos certos")
    print(f"lote de 200 leads: {r.get('lote_200_leads')}")
    print(f"lote de 200 oportunidades: {r.get('lote_200_oportunidades_para_proposta')}")
    print("falhas:", r["falhas"] or "nenhuma")
    raise SystemExit(1 if r["falhas"] else 0)


if __name__ == "__main__":
    main()
