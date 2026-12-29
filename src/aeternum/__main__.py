"""Bootstrap local: validação, SHA-256 e recuperação lexical."""
import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

FIELDS = {"id", "work", "author", "edition", "language", "locator",
          "translator", "source", "rights", "text"}
RIGHTS = {"public_domain", "authorized", "synthetic"}

def record_hash(record):
    body = {k: v for k, v in record.items() if k != "record_sha256"}
    canonical = json.dumps(body, ensure_ascii=False, sort_keys=True,
                           separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

def load_records(path):
    records, ids = [], set()
    with Path(path).open(encoding="utf-8") as source:
        for line_no, line in enumerate(source, 1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
                if not isinstance(record, dict) or not FIELDS <= record.keys():
                    raise ValueError("campos obrigatórios ausentes")
                for key in FIELDS - {"translator"}:
                    if not isinstance(record[key], str) or not record[key].strip():
                        raise ValueError(f"campo inválido: {key}")
                if record["translator"] is not None and not isinstance(record["translator"], str):
                    raise ValueError("tradutor inválido")
                if record["rights"] not in RIGHTS:
                    raise ValueError("direitos não reconhecidos")
                if record["id"] in ids:
                    raise ValueError("id duplicado")
                digest = record_hash(record)
                if "record_sha256" in record and record["record_sha256"] != digest:
                    raise ValueError("SHA-256 divergente")
                record["record_sha256"] = digest
                ids.add(record["id"])
                records.append(record)
            except (ValueError, TypeError) as exc:
                raise ValueError(f"linha {line_no}: {exc}") from exc
    if not records:
        raise ValueError("corpus vazio")
    return records

def tokens(text):
    folded = "".join(c for c in unicodedata.normalize("NFD", text.casefold())
                     if not unicodedata.combining(c))
    return set(re.findall(r"\w+", folded))

def search(records, query, limit=5):
    terms = tokens(query)
    ranked = [(len(terms & tokens(r["text"])), r) for r in records]
    return [r for score, r in sorted(ranked, key=lambda x: (-x[0], x[1]["id"]))
            if score > 0][:limit]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate").add_argument("corpus")
    find = sub.add_parser("search")
    find.add_argument("corpus")
    find.add_argument("query")
    args = parser.parse_args()
    try:
        records = load_records(args.corpus)
        result = ({"valid_records": len(records),
                   "synthetic_records": sum(r["rights"] == "synthetic" for r in records),
                   "hashes": {r["id"]: r["record_sha256"] for r in records}}
                  if args.command == "validate" else search(records, args.query))
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
