import json
import tempfile
import unittest
from pathlib import Path
from src.aeternum.ingest_questions import ingest, sha256
from src.aeternum.__main__ import load_records

class IngestionTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.original = root / "original.txt"
        self.original.write_bytes(b"fixture original")
        self.normalized = root / "normalized.md"
        self.metadata = root / "metadata.json"
        self.metadata.write_text(json.dumps({
            "work":"Amostra fictícia", "author":"Equipe de teste",
            "edition":"0.1", "edition_id":"fixture-pt", "language":"pt-BR",
            "translator":None, "source":"fixture", "source_revision":"v1",
            "rights":"synthetic", "rights_evidence":"fixture interna"
        }), encoding="utf-8")

    def test_round_trip(self):
        self.normalized.write_text("## Questão 1\nTexto fictício.\n\nSubquestão a.\n## Questão 3\nOutro texto.", encoding="utf-8")
        records, manifest = ingest(self.original, self.normalized, self.metadata, 1, 3, [2])
        self.assertEqual([r["question_number"] for r in records], [1, 3])
        self.assertIn("Subquestão a.", records[0]["text"])
        self.assertEqual(manifest["source_sha256"], sha256(self.original))
        self.assertEqual(manifest["normalized_sha256"], sha256(self.normalized))
        out = Path(self.temp.name) / "out.jsonl"
        out.write_text("\n".join(json.dumps(r) for r in records), encoding="utf-8")
        self.assertEqual(load_records(out), records)

    def test_rejects_duplicate_missing_and_empty(self):
        for text in ("## Questão 1\nA\n## Questão 1\nB",
                     "## Questão 1\nA\n## Questão 3\nC",
                     "## Questão 1\n## Questão 2\nB"):
            with self.subTest(text=text):
                self.normalized.write_text(text, encoding="utf-8")
                with self.assertRaises(ValueError):
                    ingest(self.original, self.normalized, self.metadata, 1, 2)

    def test_preserves_original_hash_changes(self):
        self.normalized.write_text("## Question 1\nTexte de test.", encoding="utf-8")
        a, _ = ingest(self.original, self.normalized, self.metadata, 1, 1)
        self.original.write_bytes(b"fixture changed")
        b, _ = ingest(self.original, self.normalized, self.metadata, 1, 1)
        self.assertNotEqual(a[0]["record_sha256"], b[0]["record_sha256"])

if __name__ == "__main__":
    unittest.main()
