"""Importa questões já segmentadas e revisadas de Kardec em um corpus JSONL."""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

from .__main__ import FIELDS, RIGHTS, record_hash

HEADER = re.compile(r"^##\s+(?:Questão|Question)\s+(\d+)\s*$", re.M | re.I)
META = FIELDS - {"id", "locator", "text"}
EXTRA_META = {"edition_id", "source_revision", "rights_evidence"}

def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()

def read_metadata(path):
    meta = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(meta, dict) or set(meta) != META | EXTRA_META:
        raise ValueError("metadados precisam conter exatamente os campos documentados")
    for field in (META | EXTRA_META) - {"translator"}:
        if not isinstance(meta[field], str) or not meta[field].strip():
            raise ValueError(f"metadado inválido: {field}")
    if meta["translator"] is not None and not isinstance(meta["translator"], str):
        raise ValueError("tradutor inválido")
    if meta["rights"] not in RIGHTS:
        raise ValueError("direitos não reconhecidos")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", meta["edition_id"]):
        raise ValueError("edition_id deve ter letras minúsculas, dígitos e hífens")
    return meta

def ingest(source, normalized, metadata, first, last, skip=()):
    """Mantém uma questão e suas subquestões no mesmo registro, sem reescrever."""
    if first < 1 or last < first or any(n < first or n > last for n in skip):
        raise ValueError("intervalo ou exceções inválidos")
    meta = read_metadata(metadata)
    original_sha = sha256(source)
    normalized_bytes = Path(normalized).read_bytes()
    normalized_sha = hashlib.sha256(normalized_bytes).hexdigest()
    content = normalized_bytes.decode("utf-8-sig")
    headers = list(HEADER.finditer(content))
    if not headers or content[:headers[0].start()].strip():
        raise ValueError("esperado texto começando por ## Questão N ou ## Question N")
    numbers = [int(h.group(1)) for h in headers]
    expected = [n for n in range(first, last + 1) if n not in skip]
    if numbers != expected:
        raise ValueError(f"numeração divergente: esperadas {len(expected)} questões, encontradas {len(numbers)}; revisar ordem, lacunas e duplicatas")
    records = []
    for index, header in enumerate(headers):
        number = numbers[index]
        end = headers[index + 1].start() if index + 1 < len(headers) else len(content)
        body = content[header.end():end].strip()
        if not body or re.search(r"^#{1,6}\s+", body, re.M):
            raise ValueError(f"questão {number} vazia ou com cabeçalho interno não revisado")
        record = {
            **meta, "id": f'{meta["edition_id"]}-q{number:04d}',
            "locator": f"Questão {number}", "question_number": number,
            "text": body, "source_sha256": original_sha,
            "normalized_sha256": normalized_sha,
        }
        record["record_sha256"] = record_hash(record)
        records.append(record)
    manifest = {
        "schema_version": "0.1", "source_metadata": meta,
        "source_sha256": original_sha, "normalized_sha256": normalized_sha,
        "first": first, "last": last, "skipped": sorted(set(skip)),
        "record_count": len(records),
        "records": {r["id"]: r["record_sha256"] for r in records},
    }
    return records, manifest

def main():
    p = argparse.ArgumentParser(description=__doc__)
    for flag in ("source", "normalized", "metadata", "output", "manifest"):
        p.add_argument(f"--{flag}", required=True, type=Path)
    p.add_argument("--first", type=int, required=True)
    p.add_argument("--last", type=int, required=True)
    p.add_argument("--skip", type=int, action="append", default=[])
    args = p.parse_args()
    try:
        targets = [args.output.resolve(), args.manifest.resolve()]
        inputs = [args.source.resolve(), args.normalized.resolve(), args.metadata.resolve()]
        if len(set(targets)) != 2 or any(t in inputs or t.exists() for t in targets):
            raise ValueError("saídas precisam ser novas, distintas dos arquivos de entrada")
        records, manifest = ingest(args.source, args.normalized, args.metadata,
                                   args.first, args.last, args.skip)
        with args.output.open("x", encoding="utf-8", newline="\n") as out:
            for record in records:
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
        try:
            with args.manifest.open("x", encoding="utf-8", newline="\n") as out:
                json.dump(manifest, out, ensure_ascii=False, indent=2)
                out.write("\n")
        except OSError:
            args.output.unlink()
            raise
        print(f"{len(records)} registros importados.")
    except (OSError, ValueError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
