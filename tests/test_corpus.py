import json
import tempfile
import unittest
from pathlib import Path
from src.aeternum.__main__ import load_records, record_hash, search

FIXTURE = Path(__file__).resolve().parents[1] / "data" / "synthetic.jsonl"

class CorpusTest(unittest.TestCase):
    def setUp(self):
        self.records = load_records(FIXTURE)

    def test_valid_corpus(self):
        self.assertEqual(len(self.records), 2)
        self.assertTrue(all(len(r["record_sha256"]) == 64 for r in self.records))

    def test_hash_is_stable_and_sensitive(self):
        record = self.records[0]
        self.assertEqual(record_hash(record), record_hash(dict(reversed(list(record.items())))))
        self.assertNotEqual(record_hash(record), record_hash({**record, "text": "alterado"}))

    def test_search(self):
        self.assertEqual(search(self.records, "acolhimento")[0]["id"], "test-001")
        self.assertEqual(search(self.records, "desconhecido"), [])

    def test_invalid_hash_and_duplicate(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "test.jsonl"
            invalid = {**self.records[0], "record_sha256": "0" * 64}
            path.write_text(json.dumps(invalid), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "SHA-256 divergente"):
                load_records(path)
            line = json.dumps(self.records[0])
            path.write_text(line + "\n" + line, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "id duplicado"):
                load_records(path)

if __name__ == "__main__":
    unittest.main()
