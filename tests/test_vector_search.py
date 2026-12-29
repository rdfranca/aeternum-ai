import copy
import unittest
from pathlib import Path
from src.aeternum.__main__ import load_records
from src.aeternum.vector_search import HashingEmbedder,build_index,retrieve,normalized

FIXTURE=Path(__file__).resolve().parents[1]/"data"/"synthetic.jsonl"

class FakeSemantic:
    name="fake-semantic-for-tests"
    identity="synthetic-fixture-v1"
    def encode(self,texts):
        return [[1.,0.] if ("Acolhimento" in t or "empatia" in t) else [0.,1.] for t in texts]

class VectorTest(unittest.TestCase):
    def setUp(self):
        self.records=load_records(FIXTURE)
        self.embedding=HashingEmbedder()
        self.index=build_index(self.records,self.embedding)

    def test_lexical_baseline_and_reference(self):
        hits=retrieve(self.index,self.records,"acolhimento",self.embedding)
        self.assertEqual(hits[0]["id"],"test-001")
        self.assertEqual(hits[0]["reference"]["locator"],"teste 1")
        self.assertTrue(hits[0]["synthetic"])

    def test_provider_interface_with_fake_semantics(self):
        provider=FakeSemantic()
        idx=build_index(self.records,provider)
        self.assertEqual(retrieve(idx,self.records,"empatia",provider)[0]["id"],"test-001")

    def test_real_corpus_blocked(self):
        invalid=copy.deepcopy(self.records)
        invalid[0]["rights"]="public_domain"
        with self.assertRaisesRegex(ValueError,"somente dados sintéticos"):
            build_index(invalid,self.embedding)
        with self.assertRaises(ValueError):
            retrieve(self.index,invalid,"acolhimento",self.embedding)

    def test_stale_index_and_wrong_provider_rejected(self):
        stale=copy.deepcopy(self.index)
        stale["entries"][0]["record_sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"desatualizado"):
            retrieve(stale,self.records,"acolhimento",self.embedding)
        with self.assertRaisesRegex(ValueError,"modelo diferente"):
            retrieve(self.index,self.records,"acolhimento",HashingEmbedder(256))

    def test_bad_vector_rejected(self):
        for v in ([0,0],[float("nan")],[1,"2"]):
            with self.subTest(v=v),self.assertRaises(ValueError):
                normalized(v)
        bad=copy.deepcopy(self.index)
        bad["entries"][0]["vector"]=[1,0]
        with self.assertRaisesRegex(ValueError,"dimensão"):
            retrieve(bad,self.records,"acolhimento",self.embedding)
