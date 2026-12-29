"""Curadoria do acervo Ery Lopes v4.9: segmenta, coteja e registra revisões, sem aprovar.

Consome a saída de extract_ery sem modificá-la. A autoria de cada trecho vem da cor
do texto no PDF, convenção declarada na nota 10 da própria edição: preto (pergunta ou
texto de Kardec), azul (resposta dos Espíritos) e cinza (comentário de Kardec).
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import statistics
import sys

from .__main__ import load_records, record_hash
from .audit_candidates import fingerprint
from .extract_ery import SOURCE_SHA256
from .ingest_questions import ingest, sha256

FR_SHA256 = "6cb57a549f8b55875d27d70450d83907e87d03330359e741fd31892a9af9735f"
FR_EDITION = "12ª edição francesa, Didier et Cie, Paris, 1864"
FR_SOURCE = "https://gallica.bnf.fr/ark:/12148/bpt6k321436w"
LAST, BATCH = 1019, 50
COLORS = {0x365F91: "blue", 0x000000: "black", 0x7F7F7F: "gray"}
SUB = re.compile(r"^(\d{1,4})\s?-\s?([a-z])([.)])\s*", re.I)
CHAPTER = re.compile(r"^CAPÍTULO (?:[IVXL]+|PRIMEIRO)$")
ORDER = re.compile(r"^(?:PRIMEIRA|SEGUNDA|TERCEIRA) ORDEM\b")
LIST = re.compile(r"^\d{1,2}\.\s")
STATUSES = ("pending", "auto_checked", "ai_compared", "needs_human", "human_approved")
# Sinalizações que exigem decisão de uma pessoa; as demais apenas orientam a conferência.
BLOCKING = {"numeracao_editorial", "rotulo_subquestao_atipico", "nota_nao_vinculada",
            "nota_autoria_indeterminada", "linha_recuperada",
            "titulo_removido_do_item", "titulo_no_fim_do_item", "referencia_com_intervalo_suspeito"}


def digest(value):
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    temporary.replace(path)


def read_json(path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


# --- Segmentação -----------------------------------------------------------------

def visual_rows(lines):
    """Reúne fragmentos da mesma linha visual, da esquerda para a direita."""
    rows = []
    for line in lines:
        middle = (line["bbox"][1] + line["bbox"][3]) / 2
        if rows and rows[-1]["page"] == line["page"] and abs(rows[-1]["middle"] - middle) < 5:
            rows[-1]["parts"].append(line)
        else:
            rows.append({"page": line["page"], "middle": middle, "parts": [line]})
    for row in rows:
        row["parts"].sort(key=lambda l: l["bbox"][0])
        row["x"] = row["parts"][0]["bbox"][0]
        row["y"] = min(l["bbox"][1] for l in row["parts"])
        runs = []
        for i, part in enumerate(row["parts"]):
            if i and runs and not runs[-1]["text"].endswith(" "):
                runs.append({**runs[-1], "text": " ", "marker": False})
            for span in part["spans"]:
                marker = span["size"] <= 10.6 and bool(re.fullmatch(r"\s*\d{1,2}\s*", span["text"]))
                runs.append({"text": span["text"], "marker": marker,
                             "color": COLORS.get(span.get("color"), "other"),
                             "italic": "Italic" in span["font"], "bold": "Bold" in span["font"]})
        row["runs"] = runs
        row["recovered"] = any(l.get("recovered") for l in row["parts"])
        weight = Counter()
        for run in runs:
            if not run["marker"]:
                weight[run["color"]] += len(run["text"].strip())
        row["color"] = weight.most_common(1)[0][0]
        row["first_color"] = next(r["color"] for r in runs if r["text"].strip() and not r["marker"])
        row["text"] = "".join(r["text"] for r in runs if not r["marker"]).strip()
    return rows


def continuation_x(row):
    if row["x"] >= 105 or SUB.match(row["text"]):
        return 75.0
    if LIST.match(row["text"]) and 55 < row["x"] < 62:
        return 76.0
    return 39.7


def paragraphs(rows):
    """Delimita parágrafos por recuo, espaço vertical e cor; nada é reescrito."""
    result = []
    for row in rows:
        new = not result
        if result:
            current = result[-1]
            previous = current["rows"][-1]
            text = " ".join(r["text"] for r in current["rows"])
            open_paren = text.rfind("(") > text.rfind(")")
            reference = row["first_color"] == "gray" and (open_paren or row["text"].startswith("(V"))
            gap = row["y"] - previous["y"] if row["page"] == previous["page"] else 0
            recolored = row["first_color"] != current["color"] and not reference \
                and not (open_paren or previous["runs"][-1]["color"] == row["first_color"] != current["color"]
                         or row["color"] == current["color"])
            inside_sub = (SUB.match(current["rows"][0]["text"]) and row["color"] == current["color"]
                          and row["x"] < 80 and gap <= 27)
            new = (not inside_sub or bool(SUB.match(row["text"]))) and (recolored or bool(SUB.match(row["text"])) or gap > 27
                   or abs(row["x"] - current["continuation"]) > 6)
        if new:
            result.append({"rows": [row], "color": row["color"], "continuation": continuation_x(row)})
        else:
            result[-1]["rows"].append(row)
    return result


def join_rows(rows):
    """Une linhas; devolve texto, marcadores de nota e trechos em itálico."""
    text, notes, emphasis = "", [], []
    for row in rows:
        if text and not text.endswith(" "):
            # Hífen no fim da linha pertence à palavra: o PDF não usa separação silábica.
            text += "" if re.search(r"\w-$", text) else " "
        for run in row["runs"]:
            if run["marker"]:
                notes.append({"note": int(run["text"]), "offset": len(text.rstrip())})
                continue
            piece = re.sub(r"\s+", " ", run["text"])
            if notes and notes[-1]["offset"] == len(text.rstrip()) and re.match(r"[.,;:!?”’)]", piece):
                text = text.rstrip()  # espaço que só separava o marcador de nota
            if text.endswith(" ") or not text:
                piece = piece.lstrip()
            start = len(text)
            text += piece
            if run["italic"] and piece.strip():
                if emphasis and emphasis[-1][1] == start:
                    emphasis[-1][1] = len(text)
                else:
                    emphasis.append([start, len(text)])
    clean = text.strip()
    emphasis = [[a, min(b, len(clean))] for a, b in emphasis if a < len(clean)]
    return clean, notes, emphasis


def segment(record):
    """Devolve segmentos com papel derivado da cor e o rótulo da questão ou subquestão."""
    blocks = paragraphs(visual_rows(record["lines"]))
    has_answer = any(b["color"] == "blue" for b in blocks)
    segments, flags, label = [], [], str(record["question_number"])
    for index, block in enumerate(blocks):
        text, notes, emphasis = join_rows(block["rows"])
        sub = SUB.match(text)
        if sub and int(sub.group(1)) == record["question_number"]:
            label = f"{sub.group(1)}-{sub.group(2).lower()}"
            role = "subquestion"
            if sub.group(3) != ".":
                flags.append("rotulo_subquestao_atipico")
        elif ORDER.match(text) and len(block["rows"]) == 1:
            role = "heading"  # abre a ordem seguinte da escala espírita
            flags.append("titulo_no_fim_do_item")
        elif len(block["rows"]) == 1 and block["rows"][0]["x"] > 150 and text.upper() == text:
            role = "signature" if block["color"] == "blue" or block["rows"][0].get("recovered") \
                else "author_text"
        elif block["color"] == "blue":
            role = "answer"
        elif block["color"] == "gray":
            role = "comment"
        elif block["color"] == "black":
            role = "question" if index == 0 and has_answer else "author_text"
        else:
            role = "unclassified"
            flags.append("cor_desconhecida")
        if role == "answer" and segments and segments[-1]["role"] == "comment":
            flags.append("resposta_apos_comentario")
        item = {"role": role, "label": label, "text": text,
                "pages": sorted({r["page"] for r in block["rows"]})}
        if notes:
            item["note_refs"] = notes
        if emphasis:
            item["emphasis"] = emphasis
        segments.append(item)
    return segments, flags


def footnotes(lines):
    """Agrupa as linhas de nota; continuações na página seguinte seguem a última nota."""
    notes, stray = {}, []
    current = None
    for line in lines:
        first = line["spans"][0]
        if first["size"] < 9 and first["text"].strip().isdigit():
            current = int(first["text"])
            if current in notes:
                raise ValueError(f"nota {current} duplicada")
            notes[current] = {"note": current, "pages": [line["page"]], "lines": []}
            text = "".join(s["text"] for s in line["spans"][1:]).strip()
        else:
            if current is None or line["bbox"][1] < 300 and line["spans"][0]["size"] > 13:
                stray.append(line)
                continue
            text = line["text"]
            if line["page"] - notes[current]["pages"][-1] > 1 or line["spans"][0]["size"] > 13:
                stray.append(line)
                continue
        note = notes[current]
        if line["page"] not in note["pages"]:
            note["pages"].append(line["page"])
        note["lines"].append(text)
    for note in notes.values():
        note["text"] = re.sub(r"\s+", " ", " ".join(note.pop("lines"))).strip()
        translator = bool(re.search(r"N\. ?T\.|Nota do Tradutor", note["text"]))
        mixed = "[Nota do Tradutor" in note["text"] and not note["text"].startswith("[")
        note["author"] = "mixed" if mixed else "translator" if translator else "undetermined"
        if mixed:
            cut = note["text"].index("[Nota do Tradutor")
            note["parts"] = [{"author": "undetermined", "text": note["text"][:cut].strip()},
                             {"author": "translator", "text": note["text"][cut:]}]
    return notes, stray


def outline(candidates):
    """Livro, capítulo e seção vigentes em cada linha, pelo tamanho do título."""
    events = sorted((l["page"], l["bbox"][1], max(s["size"] for s in l["spans"]), l["text"])
                    for l in candidates["auxiliary_lines"] if l["kind"] == "heading")
    state, stack, last = {"book": "LIVRO PRIMEIRO", "chapter": "", "section": ""}, [], None
    for page, y, size, text in events:
        if text.startswith("LIVRO "):
            state = {"book": text, "chapter": "", "section": ""}
            last = "book"
        elif text.startswith("CAPÍTULO "):
            state = {**state, "chapter": text, "section": ""}
            last = "chapter"
        elif size > 25:
            key = last if last in ("book", "chapter") else "chapter"
            glue = " " if " — " in state[key] else " — "
            state = {**state, key: state[key] + glue + text}
        else:
            state = {**state, "section": text}
        stack.append((page, y, state))
    return stack


def context_at(stack, page, y):
    current = stack[0][2]
    for p, top, state in stack:
        if (p, top) > (page, y):
            break
        current = state
    return current


def add_colors(candidates, pdf):
    """Relê apenas a cor de cada span, que o extrator não guarda, e confere o texto."""
    import fitz
    colors = {}
    first, last = candidates["page_range"]
    with fitz.open(pdf) as doc:
        for index in range(first - 1, last):
            for block in doc[index].get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    key = (index + 1, tuple(round(v, 2) for v in line["bbox"]))
                    colors[key] = [(s["text"], s["color"]) for s in line["spans"] if s["text"]]
    small = [l for l in candidates["auxiliary_lines"] if l["kind"] == "small_text"]
    for group in [small] + [r["lines"] for r in candidates["records"]]:
        for line in group:
            found = colors[(line["page"], tuple(line["bbox"]))]
            if [t for t, _ in found] != [s["text"] for s in line["spans"]]:
                raise ValueError(f"linha divergente na página {line['page']}")
            for span, (_, color) in zip(line["spans"], found):
                span["color"] = color


def owner(records, line):
    """Último item iniciado antes da linha."""
    before = [r for r in records if (r["lines"][0]["page"], r["lines"][0]["bbox"][1])
              < (line["page"], line["bbox"][1])]
    return before[-1] if before else None


def curate(candidates, note_authors=None):
    """Produz itens segmentados. Exige que add_colors já tenha sido aplicado."""
    small = [l for l in candidates["auxiliary_lines"] if l["kind"] == "small_text"]
    notes, stray = footnotes(small)
    for number, checked in (note_authors or {}).items():
        note = notes[int(number)]
        note["author"], note["author_evidence"] = checked["author"], checked["evidence"]
        if note["author"] == "mixed":
            note["parts"][0]["author"] = "kardec"
    chapters = [l for r in candidates["records"] for l in r["lines"] if CHAPTER.match(l["text"])]
    stack = outline({"auxiliary_lines": candidates["auxiliary_lines"]
                     + [{**l, "kind": "heading"} for l in chapters]})
    items, used = [], set()
    for record in candidates["records"]:
        number = record["question_number"]
        candidate_hash = record.pop("_fingerprint", None) or fingerprint(record)
        start, end = record["lines"][0], record["lines"][-1]
        flags, corrections = [], []
        for line in [l for l in record["lines"] if CHAPTER.match(l["text"])]:
            record["lines"] = [l for l in record["lines"] if l is not line]
            flags.append("titulo_removido_do_item")
            corrections.append({"type": "titulo_removido_do_item", "page": line["page"],
                                "text": line["text"],
                                "reason": "título do capítulo seguinte, anexado pelo extrator ao item"})
            end = record["lines"][-1]
        for line in stray:
            if owner(candidates["records"], line) is record:
                record["lines"] = sorted(record["lines"] + [{**line, "recovered": True}],
                                         key=lambda l: (l["page"], l["bbox"][1], l["bbox"][0]))
                flags.append("linha_recuperada")
                corrections.append({"type": "linha_recuperada", "page": line["page"], "text": line["text"],
                                    "reason": "classificada como nota pelo extrator, por tamanho de fonte"})
        segments, found = segment(record)
        flags += found
        refs = sorted({n["note"] for s in segments for n in s.get("note_refs", [])})
        if any(n not in notes for n in refs):
            flags.append("nota_nao_vinculada")
        attached = [notes[n] for n in refs if n in notes]
        used.update(refs)
        if attached:
            flags.append("notas")
        if any(n["author"] == "mixed" for n in attached):
            flags.append("nota_autoria_mista")
        if any(n["author"] == "undetermined" for n in attached):
            flags.append("nota_autoria_indeterminada")
        if number == 1011:
            flags.append("numeracao_editorial")
        if any(s["role"] == "subquestion" for s in segments):
            flags.append("subquestoes")
        text = "\n\n".join(s["text"] for s in segments)
        for a, b in re.findall(r"quest(?:ão|ões)\s+(\d+)\s+a\s+(\d+)", text, re.I):
            if int(b) - int(a) > 30:
                flags.append("referencia_com_intervalo_suspeito")
        if text.count("“") != text.count("”"):
            flags.append("aspas_desbalanceadas")
        body = {"question_number": number, "segments": segments, "notes": attached}
        items.append({**body, "text": text,
                      "page_start": start["page"], "page_end": max(end["page"], record["lines"][-1]["page"]),
                      **context_at(stack, start["page"], start["bbox"][1]),
                      "numbering": "translator" if number == 1011 else "source",
                      "candidate_sha256": candidate_hash,
                      "content_sha256": digest(body),
                      "corrections": corrections, "flags": sorted(set(flags))})
    loose = [n for k, n in notes.items() if k not in used]
    return items, loose


def character_check(original, items):
    """Prova, contra as linhas originais do extrator, que só mudou o que está em corrections."""
    squeeze = lambda t: re.sub(r"\s+", "", t)
    for record, item in zip(original["records"], items):
        fixes = {k: Counter(squeeze("".join(c["text"] for c in item["corrections"] if c["type"] == k)))
                 for k in ("linha_recuperada", "titulo_removido_do_item")}
        base = squeeze("".join(r["text"] for r in visual_rows(record["lines"])))
        result = squeeze(item["text"])
        exact = base == result if not item["corrections"] else \
            Counter(base) + fixes["linha_recuperada"] == Counter(result) + fixes["titulo_removido_do_item"]
        if not exact:
            raise ValueError(f"item {item['question_number']}: texto difere do extraído")


# --- Cotejo com o francês ---------------------------------------------------------

def ocr_number(token):
    table = str.maketrans({"O": "0", "o": "0", "l": "1", "I": "1", "i": "1", "G": "6",
                           "S": "5", "ô": "5", "/": "7", "'": "7", "’": "7", "°": "5", "Q": "0"})
    return re.sub(r"\D", "", token.translate(table))


def close(a, b):
    """No máximo um dígito trocado, faltante ou sobrando."""
    if a == b:
        return True
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) <= 1
    short, long = sorted((a, b), key=len)
    return len(long) - len(short) == 1 and any(long[:i] + long[i + 1:] == short for i in range(len(long)))


def french_anchors(lines, last=LAST, manual=None):
    """Âncoras confiáveis pela maior sequência crescente; as demais, por aproximação."""
    import bisect
    strict = re.compile(r"^[^\w«]{0,3}(\d{1,4})\s*[.,•]\s*(?=[—\-A-ZÀ-Ý«'\"(])")
    found = [(i, int(m.group(1))) for i, (_, t) in enumerate(lines)
             if (m := strict.match(t)) and 1 <= int(m.group(1)) <= last]
    tails, tail_at, previous = [], [], []
    for i, (_, n) in enumerate(found):
        spot = bisect.bisect_left(tails, n)
        if spot == len(tails):
            tails.append(n)
            tail_at.append(i)
        else:
            tails[spot], tail_at[spot] = n, i
        previous.append(tail_at[spot - 1] if spot else -1)
    chain, i = [], tail_at[-1] if tail_at else -1
    while i >= 0:
        chain.append(found[i])
        i = previous[i]
    anchors = {n: {"line": i, "method": "exact"} for i, n in reversed(chain)}
    for n, start in (manual or {}).items():
        page, prefix = start
        hits = [i for i, (p, t) in enumerate(lines) if p == page and t.strip().startswith(prefix)]
        if len(hits) != 1:
            raise ValueError(f"âncora manual {n} não localizada de forma única")
        anchors[int(n)] = {"line": hits[0], "method": "manual"}
    for n in range(1, last + 1):
        if n in anchors:
            continue
        low = max((a["line"] for k, a in anchors.items() if k < n), default=-1)
        high = min((a["line"] for k, a in anchors.items() if k > n), default=len(lines))
        for i in range(low + 1, high):
            m = re.match(r"^\W{0,2}(\S{1,5}?)[.,]?(?:\s+(?=[—A-ZÀ-Ý«])|$)", lines[i][1].strip())
            if m and len(ocr_number(m.group(1))) >= max(1, len(str(n)) - 1) \
                    and close(ocr_number(m.group(1)), str(n)):
                anchors[n] = {"line": i, "method": "fuzzy"}
                break
    return anchors


def french_items(lines, last=LAST, manual=None):
    anchors = french_anchors(lines, last, manual)
    order = sorted(anchors, key=lambda n: anchors[n]["line"])
    if order != sorted(order):
        raise ValueError("âncoras francesas fora de ordem")
    items = {}
    for n, following in zip(order, order[1:] + [None]):
        start = anchors[n]["line"]
        end = anchors[following]["line"] if following else min(len(lines), start + 60)
        chunk = lines[start:end]
        items[n] = {"question_number": n, "anchor": anchors[n]["method"],
                    "pages": sorted({p for p, _ in chunk}), "text": "\n".join(t for _, t in chunk),
                    "contains_unlocated": [] if following in (None, n + 1)
                    else list(range(n + 1, following))}
    return items


def french_lines(pdf, first=59, last=518):
    """Texto do OCR da BnF; páginas sem texto são relidas com Tesseract (fra)."""
    import fitz
    import subprocess
    lines, reread = [], []
    with fitz.open(pdf) as doc:
        for index in range(first - 1, last):
            text = doc[index].get_text()
            if len(text.strip()) < 100:
                image = doc[index].get_pixmap(dpi=300, colorspace=fitz.csGRAY).tobytes("png")
                text = subprocess.run(["tesseract", "-", "-", "-l", "fra", "--psm", "6"], input=image,
                                      capture_output=True, check=True).stdout.decode("utf-8")
                reread.append(index + 1)
            lines += [(index + 1, t) for t in text.split("\n") if t.strip()]
    return lines, reread


def compare(items, french):
    """Sinais numéricos de divergência; não substituem a leitura."""
    ratios = {i["question_number"]: len(i["text"]) / max(1, len(french[i["question_number"]]["text"]))
              for i in items if i["question_number"] in french
              and not french[i["question_number"]]["contains_unlocated"]}
    middle = statistics.median(ratios.values()) if ratios else 1
    for item in items:
        n = item["question_number"]
        flags, source = set(item["flags"]), french.get(n)
        if not source:
            flags.add("frances_nao_localizado")
            item["french"] = None
        else:
            if source["contains_unlocated"]:
                flags.add("limite_frances_incerto")
            ratio = ratios.get(n)
            if ratio and not 0.72 < ratio / middle < 1.35:
                flags.add("extensao_divergente_do_frances")
            subs = sum(s["role"] == "subquestion" for s in item["segments"])
            dashes = len(re.findall(r"^\W{0,2}[—–-]\s*[A-ZÀ-Ý]", source["text"], re.M))
            if subs != dashes and (subs or dashes) and not source["contains_unlocated"]:
                flags.add("subquestoes_divergem_do_ocr")
            item["french"] = {"pages": source["pages"], "anchor": source["anchor"],
                              "length_ratio": round(ratio, 2) if ratio else None,
                              "ocr_sha256": hashlib.sha256(source["text"].encode()).hexdigest()}
        item["flags"] = sorted(flags)


# --- Revisão e saída --------------------------------------------------------------

def batch_range(batch):
    first = (batch - 1) * BATCH + 1
    if batch < 1 or first > LAST:
        raise ValueError("lote inexistente")
    return first, min(LAST, first + BATCH - 1)


def item_status(item, review):
    """Uma revisão só vale para o conteúdo exato (content_sha256) que foi lido."""
    if review and review["content_sha256"] != item["content_sha256"]:
        return "pending", "revisão anterior invalidada: o conteúdo mudou"
    if review:
        status = review["status"]
        if status not in STATUSES:
            raise ValueError(f"status inválido: {status}")
        if status == "human_approved" and not (review.get("reviewer_type") == "human"
                                               and review.get("reviewer") and review.get("date")):
            raise ValueError("aprovação humana exige revisor humano identificado e data")
        return status, None
    return ("needs_human" if BLOCKING & set(item["flags"]) else "auto_checked"), None


def load_reviews(folder):
    reviews = {}
    for path in sorted(folder.glob("lote-*.json")):
        for review in read_json(path):
            n = review["question_number"]
            if n in reviews:
                raise ValueError(f"revisão duplicada do item {n}")
            reviews[n] = review
    return reviews


def approve(out, numbers, reviewer, date, comment):
    """Registra decisão de uma pessoa, presa ao hash do conteúdo atual."""
    items = {i["question_number"]: i for i in read_json(out / "itens.json")}
    if not reviewer.strip():
        raise ValueError("informe o nome do revisor")
    for number in numbers:
        batch = (number - 1) // BATCH + 1
        path = out / "revisoes" / f"lote-{batch:02d}.json"
        reviews = read_json(path, [])
        old = next((r for r in reviews if r["question_number"] == number), None)
        reviews = [r for r in reviews if r is not old]
        reviews.append({"question_number": number, "content_sha256": items[number]["content_sha256"],
                        "status": "human_approved", "reviewer_type": "human", "reviewer": reviewer,
                        "date": date, "comment": comment, "findings": (old or {}).get("findings", []),
                        "history": (old or {}).get("history", []) + ([{k: v for k, v in old.items()
                                    if k != "history"}] if old else [])})
        write_json(path, sorted(reviews, key=lambda r: r["question_number"]))


def build_batch(batch, items, reviews, source_card, pdf, out):
    """Passa pelo importador do projeto e acrescenta os campos de curadoria."""
    first, last = batch_range(batch)
    chosen = [i for i in items if first <= i["question_number"] <= last]
    work = out / "normalizado"
    work.mkdir(parents=True, exist_ok=True)
    normalized = work / f"lote-{batch:02d}.md"
    normalized.write_text("".join(f"## Questão {i['question_number']}\n{i['text']}\n\n" for i in chosen),
                          encoding="utf-8", newline="\n")
    keys = ("work", "author", "edition", "edition_id", "language", "translator", "source",
            "source_revision", "rights", "rights_evidence")
    metadata = work / "metadados.json"
    write_json(metadata, {k: source_card[k] for k in keys})
    records, manifest = ingest(pdf, normalized, metadata, first, last)
    for record, item in zip(records, chosen):
        if record["text"] != item["text"]:
            raise ValueError(f"importador alterou o item {item['question_number']}")
        review = reviews.get(item["question_number"])
        status, reason = item_status(item, review)
        record.update({k: item[k] for k in ("page_start", "page_end", "book", "chapter", "section",
                       "segments", "notes", "numbering", "candidate_sha256", "content_sha256")})
        record["editorial_status"] = status
        record["original_reference"] = {"edition": FR_EDITION, "source": FR_SOURCE,
                                        "source_sha256": FR_SHA256,
                                        "pages": (item.get("french") or {}).get("pages", [])}
        record["record_sha256"] = record_hash(record)
        item["status"], item["status_reason"] = status, reason
    target = out / "jsonl" / f"lote-{batch:02d}.jsonl"
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="\n") as stream:
        for record in records:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
    load_records(target)
    manifest["records"] = {r["id"]: r["record_sha256"] for r in records}
    manifest["content"] = {r["id"]: r["content_sha256"] for r in records}
    manifest["status_counts"] = dict(Counter(r["editorial_status"] for r in records))
    write_json(out / "manifestos" / f"lote-{batch:02d}.json", manifest)


def report(items, reviews, out):
    import csv
    path = out / "relatorio-itens.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream, delimiter=";")
        writer.writerow(["questao", "lote", "status", "paginas_pdf", "paginas_fr", "sinais",
                         "divergencias", "revisor", "data", "content_sha256"])
        for item in items:
            n = item["question_number"]
            review = reviews.get(n) or {}
            findings = " | ".join(f"[{f['type']}] {f['detail']}" for f in review.get("findings", []))
            writer.writerow([n, (n - 1) // BATCH + 1, item["status"],
                             f"{item['page_start']}-{item['page_end']}",
                             "-".join(str(p) for p in ((item.get("french") or {}).get("pages") or [""])[::max(1, len((item.get("french") or {}).get("pages") or [""]) - 1)]),
                             ", ".join(item["flags"]), item["status_reason"] or findings,
                             review.get("reviewer", ""), review.get("date", ""), item["content_sha256"]])
    return Counter(i["status"] for i in items)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("prepare", help="segmenta os candidatos e alinha o francês")
    prepare.add_argument("candidates", type=Path)
    prepare.add_argument("--pdf", type=Path, required=True)
    prepare.add_argument("--french", type=Path, required=True)
    prepare.add_argument("--decisions", type=Path,
                         help="JSON com anchors {número: [página, início da linha]} e note_authors")
    build = commands.add_parser("build", help="gera JSONL, manifestos e relatório; retomável")
    build.add_argument("--pdf", type=Path, required=True)
    build.add_argument("--source-card", type=Path, default=Path("data/sources/kardec-spirits-ery-v49.json"))
    build.add_argument("--batch", type=int, action="append", help="padrão: todos os lotes")
    show = commands.add_parser("show", help="mostra português e francês lado a lado, para leitura")
    show.add_argument("--first", type=int, required=True)
    show.add_argument("--last", type=int, required=True)
    person = commands.add_parser("approve", help="uso exclusivo de revisores humanos")
    person.add_argument("--item", type=int, action="append", required=True)
    person.add_argument("--reviewer", required=True)
    person.add_argument("--date", required=True, help="AAAA-MM-DD")
    person.add_argument("--comment", default="")
    for command in (prepare, build, show, person):
        command.add_argument("--out", type=Path, required=True, help="pasta privada, fora do repositório")
    args = parser.parse_args()
    try:
        out = args.out
        if args.command == "prepare":
            if sha256(args.pdf) != SOURCE_SHA256 or sha256(args.french) != FR_SHA256:
                raise ValueError("SHA-256 divergente em uma das fontes")
            candidates = read_json(args.candidates)
            for record in candidates["records"]:
                record["_fingerprint"] = fingerprint(record)
            add_colors(candidates, args.pdf)
            decisions = read_json(args.decisions) if args.decisions else {}
            items, loose = curate(candidates, decisions.get("note_authors"))
            character_check(read_json(args.candidates), items)
            lines, reread = french_lines(args.french)
            french = french_items(lines, manual=decisions.get("anchors"))
            compare(items, french)
            write_json(out / "itens.json", items)
            write_json(out / "frances.json", {"source_sha256": FR_SHA256, "edition": FR_EDITION,
                       "ocr_reread_pages": reread, "items": list(french.values())})
            write_json(out / "fora-dos-itens.json", {"unlinked_notes": loose,
                       "unassigned_lines": candidates["unassigned_lines"]})
            print(f"{len(items)} itens; {len(french)} localizados no francês; {len(loose)} notas sem item.")
        elif args.command == "build":
            items, reviews = read_json(out / "itens.json"), load_reviews(out / "revisoes")
            card = read_json(args.source_card)
            batches = args.batch or range(1, (LAST - 1) // BATCH + 2)
            for item in items:
                item["status"], item["status_reason"] = item_status(item, reviews.get(item["question_number"]))
            for batch in batches:
                build_batch(batch, items, reviews, card, args.pdf, out)
            counts = report(items, reviews, out)
            print(json.dumps(counts, ensure_ascii=False))
        elif args.command == "approve":
            approve(out, args.item, args.reviewer, args.date, args.comment)
            print(f"{len(args.item)} itens aprovados por {args.reviewer}; execute build.")
        else:
            items = {i["question_number"]: i for i in read_json(out / "itens.json")}
            french = {i["question_number"]: i for i in read_json(out / "frances.json")["items"]}
            for n in range(args.first, args.last + 1):
                print(f"##### {n} {items[n]['flags']}")
                for s in items[n]["segments"]:
                    print(f"{s['role'][:3]}|{s['text']}")
                print("FR>", re.sub(r"\s*\n\s*", " ", french.get(n, {}).get("text", "(não localizado)")))
    except (OSError, ValueError, KeyError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
