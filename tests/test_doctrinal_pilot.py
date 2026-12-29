import copy
import json
from pathlib import Path
import unittest
from src.aeternum.__main__ import load_records,record_hash
from src.aeternum.rag import ExtractiveDemo,OllamaLocal,answer
from src.aeternum.vector_search import HashingEmbedder,build_index
from src.aeternum.web import DemoApp

CORPUS=Path(__file__).resolve().parents[1]/"data"/"pilot_kardec.jsonl"

class PilotTest(unittest.TestCase):
    def setUp(self):
        self.records=load_records(CORPUS)
        self.embedder=HashingEmbedder()
        self.index=build_index(self.records,self.embedder,allow_pilot=True)

    def test_pilot_is_opt_in_and_fixed(self):
        with self.assertRaises(ValueError):
            build_index(self.records,self.embedder)
        altered=copy.deepcopy(self.records)
        altered[0]["text"]="Texto adulterado"
        altered[0]["record_sha256"]=record_hash(altered[0])
        with self.assertRaises(ValueError):
            build_index(altered,self.embedder,allow_pilot=True)

    def test_real_question_retrieves_source(self):
        out=answer(self.index,self.records,"O que é Deus?",self.embedder,ExtractiveDemo(),"Teste",allow_pilot=True)
        self.assertFalse(out["synthetic_only"])
        self.assertEqual(out["status"],"answered")
        self.assertEqual(out["citations"][0]["reference"]["locator"],"Questão 1")
        self.assertEqual(out["citations"][0]["reference"]["editorial_status"],"pilot_unreviewed")

    def test_pilot_out_of_scope(self):
        out=answer(self.index,self.records,"Como preparar uma pizza?",self.embedder,ExtractiveDemo(),"Teste",allow_pilot=True)
        self.assertEqual(out["status"],"insufficient_context")

    def test_pilot_llm_context_not_fiction(self):
        captured={}
        def transport(payload,timeout):
            captured.update(payload)
            return {"message":{"content":json.dumps({"status":"answered","answer":"Síntese","citations":["kardec-1860-pilot-q0001"]})}}
        out=answer(self.index,self.records,"O que é Deus?",self.embedder,OllamaLocal("qwen3:0.6b",transport=transport),"Teste",allow_pilot=True)
        self.assertEqual(out["status"],"answered")
        self.assertIn("piloto doutrinário",captured["messages"][0]["content"])
        self.assertNotIn("simulação com dados fictícios",captured["messages"][0]["content"])
        self.assertEqual(out["citations"][0]["reference"]["locator"],"Questão 1")

    def test_web_profile(self):
        app=DemoApp(self.records,self.embedder,ExtractiveDemo(),"Teste",allow_pilot=True)
        self.assertEqual(app.config()["corpus_profile"],"kardec-pilot")
        self.assertEqual(app.ask("O que é Deus?")["citations"][0]["reference"]["locator"],"Questão 1")
