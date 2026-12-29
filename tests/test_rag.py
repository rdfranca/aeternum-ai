import copy
import json
import unittest
from pathlib import Path
from src.aeternum.__main__ import load_records
from src.aeternum.vector_search import HashingEmbedder,build_index
from src.aeternum.rag import ExtractiveDemo,OllamaLocal,answer

FIXTURE=Path(__file__).resolve().parents[1]/"data"/"synthetic.jsonl"
SYSTEM="Simulação exclusivamente com dados fictícios."

class FakeGenerator:
    name="fake-for-test"
    def __init__(self,result):
        self.result=result
        self.calls=0
    def generate(self,*args):
        self.calls+=1
        return self.result

class RagTest(unittest.TestCase):
    def setUp(self):
        self.records=load_records(FIXTURE)
        self.embedding=HashingEmbedder()
        self.index=build_index(self.records,self.embedding)

    def ask(self,generator,question="acolhimento",records=None):
        return answer(self.index,self.records if records is None else records,
                      question,self.embedding,generator,SYSTEM)

    def test_extractive_end_to_end(self):
        out=self.ask(ExtractiveDemo())
        self.assertEqual(out["status"],"answered")
        self.assertEqual(out["citations"][0]["reference"]["locator"],"teste 1")
        self.assertTrue(out["synthetic_only"])

    def test_invalid_citations_rejected(self):
        for citations in ([],["inventada"],["test-001","test-001"]):
            with self.subTest(citations=citations):
                out=self.ask(FakeGenerator({"status":"answered","answer":"Texto fictício","citations":citations}))
                self.assertEqual(out["status"],"generation_rejected")
                self.assertEqual(out["citations"],[])
                self.assertNotIn("Texto fictício",out["answer"])

    def test_empty_retrieval_does_not_call_generator(self):
        generator=FakeGenerator({})
        # Seleciona uma consulta que não tenha similaridade positiva no baseline.
        for term in ("zzqxx","rryzz","paz","astronomia"):
            out=self.ask(generator,term)
            if out["status"]=="insufficient_context":
                break
        self.assertEqual(out["status"],"insufficient_context")
        self.assertEqual(generator.calls,0)

    def test_insufficient_context(self):
        out=self.ask(FakeGenerator({"status":"insufficient_context","answer":"Não sei","citations":[]}))
        self.assertEqual(out["status"],"insufficient_context")

    def test_ollama_structured_contract_with_mock_transport(self):
        captured={}
        def transport(payload,timeout):
            captured.update(payload)
            return {"message":{"content":json.dumps(
                {"status":"answered","answer":"Simulação","citations":["test-001"]})}}
        out=self.ask(OllamaLocal("mock:local",transport=transport))
        self.assertEqual(out["status"],"answered")
        self.assertFalse(captured["stream"])
        self.assertEqual(captured["format"]["type"],"object")
        self.assertIn("dados",captured["messages"][0]["content"])
        self.assertIn("test-001",captured["messages"][1]["content"])

    def test_real_corpus_remains_blocked(self):
        records=copy.deepcopy(self.records)
        records[0]["rights"]="public_domain"
        with self.assertRaises(ValueError):
            self.ask(ExtractiveDemo(),records=records)

    def test_constrained_ids_retry_and_no_thinking_qwen3(self):
        calls=[]
        def transport(payload,timeout):
            calls.append(copy.deepcopy(payload))
            citations=["not-allowed"] if len(calls)==1 else ["test-001"]
            return {"message":{"content":json.dumps(
                {"status":"answered","answer":"Simulação","citations":citations})}}
        out=self.ask(OllamaLocal("qwen3:0.6b",transport=transport))
        self.assertEqual(out["status"],"answered")
        self.assertEqual(len(calls),2)
        self.assertEqual(calls[0]["format"]["properties"]["citations"]["items"]["enum"],["test-001"])
        self.assertIs(calls[0]["think"],False)
        self.assertIn("allowed_citation_ids",calls[0]["messages"][1]["content"])

    def test_retry_cannot_bypass_validation(self):
        calls=[]
        def transport(payload,timeout):
            calls.append(payload)
            return {"message":{"content":json.dumps(
                {"status":"answered","answer":"Sem fonte","citations":[]})}}
        out=self.ask(OllamaLocal("qwen3:0.6b",transport=transport))
        self.assertEqual(out["status"],"generation_rejected")
        self.assertEqual(len(calls),2)
        self.assertEqual(out["citations"],[])

    def test_out_of_scope_question_does_not_call_llm(self):
        generator=FakeGenerator({})
        out=self.ask(generator,"O que é Deus")
        self.assertEqual(out["status"],"insufficient_context")
        self.assertEqual(generator.calls,0)
