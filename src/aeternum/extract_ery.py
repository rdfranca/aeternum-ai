"""Extrai candidatos do PDF Ery Lopes v4.9, sem promover conteúdo para produção."""
import argparse
import json
from pathlib import Path
import re
import sys

from .ingest_questions import sha256

SOURCE_SHA256 = "46c032099e35cfceb300084421a6fbe6b5b1ce3633d744c1abadf96d8e332a15"
LAYOUT = "ery-lopes-v49-pdf"
ANCHOR = re.compile(r"^(\d{1,4})\.\s+")
SUBQUESTION = re.compile(r"^\d{1,4}-[a-z]\.\s+", re.I)


def layout_line(page, bbox, spans):
    """Mantém os marcadores e estilos originais; usa corpo maior só para reconhecer âncoras."""
    x,y,_,_=bbox
    clean=[{"text":s["text"],"size":round(s["size"],2),
            "font":s["font"],"flags":s.get("flags",0)} for s in spans if s["text"]]
    text="".join(s["text"] for s in clean).strip()
    if not text:
        return None
    size=max(s["size"] for s in clean)
    base="".join(s["text"] for s in clean if s["size"]>=14.5).strip()
    if y<35:
        kind="running_header"
    elif size>=17:
        kind="heading"
    elif size>=14.5:
        kind="body"
    else:
        kind="small_text"
    match=ANCHOR.match(base) if kind=="body" and x<50 else None
    return {"page":page,"bbox":[round(v,2) for v in bbox],"text":text,
            "spans":clean,"kind":kind,
            "anchor":int(match.group(1)) if match else None}


def group_lines(lines,first=1,last=1019):
    expected=iter(range(first,last+1))
    next_number=next(expected,None)
    records, auxiliary, unassigned, inner=[],[],[],[]
    active=None
    heading=[]
    pending_heading=False
    response_open=False
    for line in lines:
        kind=line["kind"]
        if kind!="body":
            auxiliary.append(line)
            if kind=="heading":
                if not pending_heading:
                    heading=[]
                heading.append(line["text"])
                pending_heading=True
            continue
        number=line["anchor"]
        if number is not None:
            if number!=next_number:
                raise ValueError(f"numeração fora de sequência na página {line['page']}: esperada {next_number}, encontrada {number}")
            active={"question_number":number,"page_start":line["page"],"page_end":line["page"],
                    "section_heading":" / ".join(heading),"review_required":True,"lines":[]}
            if number==1011:
                active["editorial_note"]="Numeração atribuída pela tradução; conferir correspondência com o original."
            records.append(active)
            next_number=next(expected,None)
            pending_heading=False
            response_open=False
            role="question_candidate" if "?" in line["text"] else "numbered_text_candidate"
        elif active is None or pending_heading:
            unassigned.append(line)
            continue
        else:
            if ANCHOR.match(line["text"]):
                inner.append({"within":active["question_number"],"page":line["page"],
                              "number":int(ANCHOR.match(line["text"]).group(1))})
            if SUBQUESTION.match(line["text"]):
                role="subquestion_candidate"
                response_open=False
            elif response_open or line["text"].startswith(("“","«")):
                role="response_candidate"
                response_open=not line["text"].endswith(("”","»"))
            else:
                role="comment_or_unclassified_candidate"
        active["lines"].append({**line,"role_candidate":role})
        active["page_end"]=line["page"]
    if next_number is not None:
        raise ValueError(f"extração incompleta: faltam itens a partir de {next_number}")
    if any(not r["lines"] for r in records):
        raise ValueError("item sem linhas")
    return records, auxiliary, unassigned, inner


def extract(path):
    actual=sha256(path)
    if actual!=SOURCE_SHA256:
        raise ValueError("SHA-256 divergente: este perfil aceita somente o PDF v4.9 documentado")
    try:
        import fitz
    except ImportError as exc:
        raise ValueError("instale requirements-pdf.txt") from exc
    lines=[]
    with fitz.open(path) as doc:
        if len(doc)!=477:
            raise ValueError("quantidade de páginas inesperada")
        for i in range(58,457):
            for block in doc[i].get_text("dict")["blocks"]:
                for line in block.get("lines",[]):
                    row=layout_line(i+1,line["bbox"],line["spans"])
                    if row:
                        lines.append(row)
    lines.sort(key=lambda row:(row["page"],row["bbox"][1],row["bbox"][0]))
    records,aux,loose,inner=group_lines(lines)
    if sum(len(r["lines"]) for r in records)+len(aux)+len(loose)!=len(lines):
        raise ValueError("perda de linhas durante agrupamento")
    return {"schema_version":"0.1","source_sha256":actual,"layout_profile":LAYOUT,
            "source_id":"kardec-ery-lopes-v49","review_required":True,
            "page_range":[59,457],"skip":[],"record_count":len(records),
            "line_count":len(lines),"records":records,"inner_numbers":inner,
            "unassigned_lines":loose,"auxiliary_lines":aux}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf",type=Path)
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    try:
        if args.output.exists() or args.output.resolve()==args.pdf.resolve():
            raise ValueError("saída precisa ser nova e distinta do PDF")
        result=extract(args.pdf)
        with args.output.open("x",encoding="utf-8") as out:
            json.dump(result,out,ensure_ascii=False,indent=2)
            out.write("\n")
        print(f'{result["record_count"]} itens candidatos; {len(result["auxiliary_lines"])} linhas auxiliares; {len(result["unassigned_lines"])} linhas não atribuídas; revisão obrigatória.')
    except (OSError,ValueError) as exc:
        print(f"Erro: {exc}",file=sys.stderr)
        return 1
    return 0


if __name__=="__main__":
    raise SystemExit(main())
