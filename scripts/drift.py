"""A org ainda é o que está no git?

Baixa da org exatamente o que o manifesto lista, numa cópia do projeto
fora desta pasta, e compara arquivo por arquivo com force-app/. Grava
medicoes/drift.json e sai com código 1 se houver diferença.

    python scripts/drift.py [alias]     # padrão: novatech

Duas diferenças são esperadas e não contam:
- o painel volta da org com <owner> e <runningUser>, que trazem o e-mail
  do administrador; o repositório não guarda e-mail;
- o retrieve de um objeto padrão (Lead, Conta...) traz o arquivo do objeto
  inteiro, que o projeto não versiona: só os campos e regras dele.
"""

import filecmp
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
FONTE = RAIZ / "force-app" / "main" / "default"
PADRAO = {"Account", "Contact", "Lead", "Opportunity"}


def normalizar(texto: str) -> str:
    return re.sub(r"\s*<(owner|runningUser)>[^<]*</\1>", "", texto)


def comparar(org: Path) -> dict:
    no_git = {p.relative_to(FONTE).as_posix() for p in FONTE.rglob("*") if p.is_file()}
    na_org = {p.relative_to(org).as_posix() for p in org.rglob("*") if p.is_file()}
    esperado = {f"objects/{o}/{o}.object-meta.xml" for o in PADRAO}
    diferentes = sorted(
        f for f in no_git & na_org
        if not filecmp.cmp(FONTE / f, org / f, shallow=False)
        and normalizar((FONTE / f).read_text(encoding="utf-8")) != normalizar((org / f).read_text(encoding="utf-8")))
    return {
        "arquivos_no_git": len(no_git),
        "iguais": len(no_git & na_org) - len(diferentes),
        "diferentes": diferentes,
        "so_no_git": sorted(no_git - na_org),
        "so_na_org": sorted(na_org - no_git - esperado),
    }


def main() -> None:
    alias = sys.argv[1] if len(sys.argv) > 1 else "novatech"
    with tempfile.TemporaryDirectory() as tmp:
        copia = Path(tmp) / "projeto"
        shutil.copytree(RAIZ, copia, ignore=shutil.ignore_patterns(".git", ".sf", ".sfdx", "medicoes"))
        subprocess.run(["sf", "project", "retrieve", "start", "--manifest", "manifest/package.xml",
                        "--target-org", alias, "--output-dir", "org"],
                       cwd=copia, check=True, capture_output=True, shell=sys.platform == "win32")
        r = comparar(copia / "org")
    destino = RAIZ / "medicoes" / "drift.json"
    destino.parent.mkdir(exist_ok=True)
    destino.write_text(json.dumps(r, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(r, indent=2, ensure_ascii=False))
    raise SystemExit(1 if r["diferentes"] or r["so_no_git"] or r["so_na_org"] else 0)


if __name__ == "__main__":
    main()
