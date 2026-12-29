"""Gera relatório de qualidade neutro: não promove candidatos a corpus aprovado."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

ROLES = {"question_candidate","response_candidate","subquestion_candidate",
         "numbered_text_candidate","comment_or_unclassified_candidate"}
HEX64 = re.compile(r"^[0-9a-f]{64}$")

def fingerprint(record):
    payload = json.dumps(record, sort_keys=True, ensure_ascii=False, separators=(",",":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()

def audit(document, first, last, skip=()):
    if first < 1 or last < first or any(n < first or n > last for n in skip):
        raise ValueError("intervalo inválido")
    if not isinstance(document, dict) or document.get("review_required") is not True:
        raise ValueError("esperado documento de candidatos não revisados")
    if not isinstance(document.get("source_sha256"),str) or not HEX64.fullmatch(document["source_sha256"]):
        raise ValueError("hash da fonte inválido")
    records = document.get("records")
    if not isinstance(records,list) or document.get("record_count") != len(records):
        raise ValueError("contagem de registros inválida")
    expected = [n for n in range(first,last+1) if n not in skip]
    wanted = set(expected)
    seen, rows = set(), []
    for record in records:
        if not isinstance(record,dict) or type(record.get("question_number")) is not int:
            raise ValueError("identificador inválido")
        n=record["question_number"]
        if n in seen:
            raise ValueError(f"item duplicado: {n}")
        seen.add(n)
        if n not in wanted:
            continue
        flags=[]
        start,end=record.get("page_start"),record.get("page_end")
        if type(start) is not int or type(end) is not int or not 1<=start<=end:
            raise ValueError(f"páginas inválidas do item {n}")
        lines=record.get("lines")
        if not isinstance(lines,list) or not lines:
            raise ValueError(f"item {n} sem linhas")
        counts=Counter()
        for line in lines:
            role=line.get("role_candidate")
            if role not in ROLES or not isinstance(line.get("text"),str):
                raise ValueError(f"linha inválida no item {n}")
            if type(line.get("page")) is not int or not start<=line["page"]<=end:
                raise ValueError(f"página de linha inválida no item {n}")
            counts[role]+=1
        if not counts["response_candidate"]:
            flags.append("sem_resposta_identificada")
        if counts["numbered_text_candidate"]:
            flags.append("texto_corrido_numerado")
        if counts["comment_or_unclassified_candidate"]:
            flags.append("comentario_ou_trecho_nao_classificado")
        if counts["subquestion_candidate"]:
            flags.append("subquestoes")
        if any(line["text"].rstrip().endswith(("-","\u00ad")) for line in lines):
            flags.append("hifenizacao")
        if record.get("review_required") is not True:
            raise ValueError("estado do candidato inconsistente")
        rows.append({"question_number":n,"pages":[start,end],
                     "candidate_sha256":fingerprint(record),
                     "line_counts_by_role":dict(counts),"flags":flags,
                     "review_status":"pending","rights_status":"pending"})
    if [row["question_number"] for row in rows]!=expected:
        raise ValueError("a sequência de candidatos não corresponde à faixa pedida")
    pages={page for row in rows for page in range(row["pages"][0],row["pages"][1]+1)}
    loose=[l for l in document.get("unassigned_lines",[]) if l["page"] in pages]
    return {"source_sha256":document["source_sha256"],"first":first,"last":last,
            "candidate_count":len(rows),"approved_count":0,
            "unassigned_line_count":len(loose),"review_required":True,
            "items":rows}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("candidates",type=Path)
    p.add_argument("--first",required=True,type=int)
    p.add_argument("--last",required=True,type=int)
    p.add_argument("--skip",action="append",type=int,default=[])
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    try:
        if a.output.exists():
            raise ValueError("saída já existente")
        report=audit(json.loads(a.candidates.read_text(encoding="utf-8")),a.first,a.last,a.skip)
        with a.output.open("x",encoding="utf-8") as f:
            json.dump(report,f,ensure_ascii=False,indent=2)
            f.write("\n")
        print(f'{report["candidate_count"]} candidatos; {report["approved_count"]} aprovados; revisão humana pendente.')
    except (OSError,ValueError,TypeError,KeyError) as exc:
        print(f"Erro: {exc}",file=sys.stderr)
        return 1
    return 0

if __name__=="__main__":
    raise SystemExit(main())
