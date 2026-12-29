"""Extrai candidatos para revisão humana de uma edição PDF com layout conhecido."""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sys

from .ingest_questions import sha256

NUMBER = re.compile(r"^\s*(\d{1,4})\.\s*(.*)$")
SUB = re.compile(r"^\s*(?:[a-z]\)|[a-z]\.)\s+", re.I)

@dataclass(frozen=True)
class Line:
    page: int
    x: float
    y: float
    text: str
    kind: str = "body"
    italic: bool = False

def merge_line_fragments(lines, tolerance=0.8):
    """Reúne fragmentos de uma mesma linha visual, preservando posição à esquerda."""
    groups = []
    for line in sorted(lines, key=lambda l: (l.page, l.y, l.x)):
        if (groups and line.page == groups[-1][0].page
                and line.kind == groups[-1][0].kind
                and abs(line.y - groups[-1][0].y) <= tolerance):
            groups[-1].append(line)
        else:
            groups.append([line])
    for group in groups:
        ordered = sorted(group, key=lambda l: l.x)
        total = sum(len(l.text.strip()) for l in ordered)
        italic = sum(len(l.text.strip()) for l in ordered if l.italic) > total / 2
        yield Line(ordered[0].page, ordered[0].x, min(l.y for l in ordered),
                   " ".join(l.text.strip() for l in ordered), ordered[0].kind, italic)

def pdf_lines(path, first_page, last_page):
    """Perfil do PDF Livris. Preserva texto por linha e não aplica OCR."""
    try:
        import fitz
    except ImportError as exc:
        raise ValueError("instale requirements-pdf.txt para extrair PDF") from exc
    with fitz.open(path) as doc:
        if not 1 <= first_page <= last_page <= len(doc):
            raise ValueError("intervalo de páginas inválido")
        for index in range(first_page - 1, last_page):
            page = doc[index]
            found = {}
            for block in page.get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    spans = line["spans"]
                    if not any(s["text"].strip() for s in spans):
                        continue
                    x,y,_,_ = line["bbox"]
                    # Margens e tipografia verificadas na edição específica.
                    if not 35 < y < 540:
                        continue
                    body = [s for s in spans if s["size"] >= 9.5]
                    if not body:
                        continue  # notas em corpo menor: inventário separado no futuro
                    text = "".join(s["text"] for s in body)
                    chars = sum(len(s["text"]) for s in body)
                    italics = sum(len(s["text"]) for s in body if "Italic" in s["font"])
                    kind = "heading" if all("Playfair" in s["font"] for s in body) else "body"
                    item = Line(index + 1, x, y, text, kind, italics > chars / 2)
                    found[(round(x, 2), round(y, 2), text)] = item
            yield from merge_line_fragments(found.values())

def candidates(lines, first, last, skip=()):
    if first < 1 or last < first or any(n < first or n > last for n in skip):
        raise ValueError("intervalo ou lacunas inválidos")
    expected = [n for n in range(first, last + 1) if n not in skip]
    records, inner_numbers, unassigned = [], [], []
    active = None
    headings = []
    pending_heading = False
    role = None
    response_open = False
    for line in lines:
        if line.kind == "heading":
            if not pending_heading:
                headings = []
            headings.append(line.text)
            pending_heading = True
            continue
        match = NUMBER.match(line.text)
        number = int(match.group(1)) if match else None
        if len(records) < len(expected) and number == expected[len(records)]:
            role = "question_candidate" if line.italic else "numbered_text_candidate"
            active = {"question_number": number, "section_heading": " ".join(headings),
                      "page_start": line.page, "page_end": line.page,
                      "review_required": True, "lines": []}
            records.append(active)
            pending_heading = False
            response_open = False
        elif active is None or pending_heading:
            # Preservar separadamente corpo não numerado para revisão.
            unassigned.append({"page": line.page, "section_heading": " ".join(headings),
                               "text": line.text})
            continue
        else:
            if number is not None:
                if len(records) < len(expected) and number > expected[len(records)]:
                    raise ValueError(f"numeração saltou: esperado {expected[len(records)]}, encontrado {number} na página {line.page}")
                inner_numbers.append({"within": active["question_number"], "number": number, "page": line.page})
            if SUB.match(line.text):
                role = "subquestion_candidate"
                response_open = False
            elif line.italic and role in ("question_candidate", "subquestion_candidate"):
                pass
            elif response_open or (line.x >= 72 and line.text.lstrip().startswith(("“", "«"))):
                role = "response_candidate"
                response_open = not line.text.rstrip().endswith(("”", "»"))
            elif role != "numbered_text_candidate":
                role = "comment_or_unclassified_candidate"
        active["lines"].append({"page": line.page, "role_candidate": role,
                                "text": line.text})
        active["page_end"] = line.page
    if [r["question_number"] for r in records] != expected:
        raise ValueError(f"extração incompleta: {len(records)} de {len(expected)} itens")
    if any(len(r["lines"]) < 2 for r in records):
        raise ValueError("há itens sem conteúdo subsequente; revisar intervalo")
    return records, inner_numbers, unassigned

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf", type=Path)
    p.add_argument("--first-page", type=int, required=True)
    p.add_argument("--last-page", type=int, required=True)
    p.add_argument("--first", type=int, required=True)
    p.add_argument("--last", type=int, required=True)
    p.add_argument("--skip", type=int, action="append", default=[])
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    try:
        if a.output.exists() or a.output.resolve() == a.pdf.resolve():
            raise ValueError("saída precisa ser um arquivo novo")
        records, inner, unassigned = candidates(pdf_lines(a.pdf, a.first_page, a.last_page),
                                    a.first, a.last, a.skip)
        result = {"schema_version":"0.1", "source_sha256":sha256(a.pdf),
                  "layout_profile":"livris-pdf-v1", "review_required":True,
                  "page_range":[a.first_page,a.last_page], "skip":a.skip,
                  "record_count":len(records), "inner_numbers":inner,
                  "unassigned_lines":unassigned, "records":records}
        with a.output.open("x", encoding="utf-8") as out:
            json.dump(result,out,ensure_ascii=False,indent=2)
            out.write("\n")
        print(f"{len(records)} itens candidatos; {len(inner)} números internos; revisão obrigatória.")
    except (OSError, ValueError) as exc:
        print(f"Erro: {exc}",file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
