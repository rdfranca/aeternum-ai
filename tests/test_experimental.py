"""Testes com textos fictícios: nenhum trecho do acervo real entra no repositório."""
import copy
import json
from http.server import ThreadingHTTPServer
from pathlib import Path
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

from src.aeternum.__main__ import load_records, record_hash
from src.aeternum.curate_ery import EDITION_ID, curation_hash, digest
from src.aeternum.experimental import (EVALUATION, MANIFEST, PROFILE, ExperimentalApp, OllamaEmbedder, OllamaWriter,
                                       SourcesOnly, admit, cached_index, fingerprint, fold, read_corpus, rejection,
                                       triage, verify)
from src.aeternum.vector_search import HashingEmbedder, build_index as production_index
from src.aeternum.web import handler_factory

TOPICS = [("lua", "maré", "oceano"), ("jardim", "flor", "semente"), ("ponte", "rio", "travessia"),
          ("relógio", "hora", "tempo")]


class TopicEmbedder:
    """Vetores por assunto: sinônimos fictícios caem na mesma direção."""
    name, identity = "topic-test", "v1"

    def __init__(self):
        self.calls = 0

    def encode(self, texts):
        self.calls += 1
        return [[1.0 * sum(fold(w) in fold(t) for w in topic) for topic in TOPICS] + [0.2] for t in texts]


def record(number, question, answer, comment=None, notes=(), **changes):
    segments = [{"role": "question", "label": str(number), "text": f"{number}. {question}", "pages": [9]},
                {"role": "answer", "label": str(number), "text": f"“{answer}”", "pages": [9]}]
    if comment:
        segments.append({"role": "comment", "label": str(number), "text": comment, "pages": [9]})
    base = {"id": f"{EDITION_ID}-q{number:04d}", "record_type": "question", "question_number": number,
            "work": "Obra Fictícia", "author": "Autor Fictício", "translator": "Tradutora Fictícia", "edition": "teste",
            "edition_id": EDITION_ID, "language": "pt-BR", "source": "https://example.org", "rights": "authorized",
            "locator": f"Questão {number}", "book": "LIVRO", "chapter": "CAPÍTULO", "section": "Seção",
            "page_start": 9, "page_end": 9, "segments": segments, "notes": [], "curation_notes": list(notes),
            "text": "\n\n".join(s["text"] for s in segments), "source_sha256": "0" * 64,
            "editorial_status": "ai_compared", "original_reference": {"edition": "fr", "source": "https://example.org",
                                                                      "pages": [3]},
            "rag_release": {"eligible": False, "blocked_by": ["sem_aprovacao_humana_valida"]}, **changes}
    base["content_sha256"] = digest({"question_number": number, "segments": segments, "notes": base["notes"]})
    base["curation_sha256"] = curation_hash(base["curation_notes"])
    base["record_sha256"] = record_hash(base)
    return base


def note(severity="leve"):
    return {"id": "n1", "type": "diferenca_de_redacao", "severity": severity, "hypothesis": "escolha_de_traducao",
            "edition_check": "pendente_10a_edicao", "passage": "semente", "detail": "O francês diz broto.",
            "french_reference": {"edition": "fr", "passage": "pousse", "pdf_page": 3}}


def corpus():
    return [record(1, "A lua move a maré?", "Sim, ela puxa o oceano devagar.", "A maré segue a lua."),
            record(2, "Como nasce o jardim?", "De cada semente que recebe água.", notes=[note()]),
            record(3, "Para que serve a ponte?", "Para a travessia do rio largo.")]


def manifest(records):
    return {"profile": PROFILE, "records": {r["id"]: fingerprint(r) for r in records}}


class Writer:
    name = "fake"

    def __init__(self, answer="A maré acompanha a lua (questão 1).", citations=("Q1",), status="answered"):
        self.result = {"status": status, "answer": answer, "citations": list(citations)}
        self.calls = []

    def generate(self, question, contexts, history, prompt):
        self.calls.append((question, contexts, history, prompt))
        return self.result


def app(writer=None, records=None, **options):
    records = records or corpus()
    return ExperimentalApp(records, TopicEmbedder(), writer or Writer(), "Prompt", manifest=manifest(records),
                           min_score=0.5, **options)


class AdmissionTest(unittest.TestCase):
    def test_only_compared_records_without_pending_issues(self):
        good = corpus()
        self.assertTrue(all(rejection(r) is None for r in good))
        bad = {"auto_checked": record(4, "a?", "b", editorial_status="auto_checked"),
               "needs_human": record(5, "a?", "b", editorial_status="needs_human"),
               "pending": record(6, "a?", "b", editorial_status="pending"),
               "moderada": record(7, "a?", "b", notes=[note("moderada")]),
               "grave aprovada": record(8, "a?", "b", notes=[note("grave")], editorial_status="human_approved"),
               "bloqueio": record(9, "a?", "b", rag_release={"blocked_by": ["divergencia_grave:x"]}),
               "direitos": record(10, "a?", "b", rights="restricted")}
        for name, item in bad.items():
            self.assertIsNotNone(rejection(item), name)
        admitted, refused = admit(good + list(bad.values()), manifest(good + list(bad.values())))
        self.assertEqual([r["id"] for r in admitted], [r["id"] for r in good])
        self.assertEqual(sum(refused.values()), len(bad))

    def test_tampering_is_refused_even_with_recomputed_hashes(self):
        good = corpus()
        listed = manifest(good)
        forged = record(1, "A lua move a maré?", "Não, isso é invenção.")
        _, refused = admit([forged] + good[1:], listed)
        self.assertEqual(refused["difere_do_manifesto"], 1)
        _, refused = admit(good + [record(11, "a?", "b")], listed)
        self.assertEqual(refused["fora_do_manifesto"], 1)
        careless = copy.deepcopy(good[0])
        careless["segments"][1]["text"] = "“Outro texto.”"
        self.assertEqual(rejection(careless), "hash_divergente")

    def test_production_block_is_intact(self):
        with self.assertRaises(ValueError):
            production_index(corpus(), TopicEmbedder())
        with self.assertRaises(ValueError):
            production_index(corpus(), TopicEmbedder(), allow_pilot=True)

    def test_repository_ships_hashes_not_texts(self):
        listed = json.loads(MANIFEST.read_text(encoding="utf-8"))
        self.assertEqual(set(listed), {"profile", "edition_id", "records"})
        self.assertTrue(all(len(v) == 64 and int(v, 16) >= 0 for v in listed["records"].values()))
        self.assertNotIn(f"{EDITION_ID}-q0027", listed["records"])
        self.assertTrue(json.loads(EVALUATION.read_text(encoding="utf-8")))

    def test_reads_curation_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "jsonl"
            target.mkdir()
            (target / "a.jsonl").write_text("".join(json.dumps(r) + "\n" for r in corpus()), encoding="utf-8")
            self.assertEqual(len(read_corpus(folder)), 3)


class SearchTest(unittest.TestCase):
    def test_semantic_search_without_fixed_questions(self):
        out = app().ask("Por que o oceano sobe?")
        self.assertEqual(out["citations"][0]["reference"]["locator"], "Questão 1")

    def test_lexical_baseline_is_not_accepted(self):
        records = corpus()
        with self.assertRaises(ValueError):
            ExperimentalApp(records, HashingEmbedder(), Writer(), "Prompt", manifest=manifest(records))

    def test_out_of_scope_never_reaches_writer(self):
        writer = Writer()
        out = app(writer).ask("Como preparar uma pizza?")
        self.assertEqual((out["status"], out["citations"], writer.calls), ("insufficient_context", [], []))

    def test_question_number(self):
        writer = Writer("Serve à travessia (questão 3).", ["Q3"])
        self.assertEqual(app(writer).ask("Explique a questão 3")["citations"][0]["reference"]["locator"], "Questão 3")
        out = app(writer).ask("O que diz a questão 27?")
        self.assertEqual(out["status"], "insufficient_context")
        self.assertIn("27", out["answer"])

    def test_follow_up_uses_previous_question(self):
        writer = Writer()
        self.assertEqual(app(writer).ask("E por que isso acontece?", ["A lua influencia?"])["status"], "answered")
        self.assertEqual(writer.calls[0][2], ["A lua influencia?"])
        self.assertEqual(app(Writer()).ask("Como fazer pizza?", ["A lua influencia?"])["status"], "insufficient_context")

    def test_index_cache(self):
        records, embedder = corpus(), TopicEmbedder()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "x.indice.json"
            self.assertFalse(cached_index(records, embedder, path)[1])
            self.assertNotIn("oceano", path.read_text(encoding="utf-8"))
            self.assertTrue(cached_index(records, embedder, path)[1])
            embedder.identity = "v2"
            self.assertFalse(cached_index(records, embedder, path)[1])
            self.assertFalse(cached_index(records[:2], embedder, path)[1])


class GenerationTest(unittest.TestCase):
    def contexts(self):
        writer = Writer()
        app(writer).ask("lua e jardim")
        return writer.calls[0][1]

    def test_curation_notes_reach_writer_and_reader(self):
        writer = Writer("Nasce do broto (questão 2).", ["Q2"])
        out = app(writer).ask("Como cresce a flor do jardim?")
        self.assertEqual(writer.calls[0][1][0]["notas_de_curadoria"][0]["nota"], "O francês diz broto.")
        self.assertEqual(out["citations"][0]["curation_notes"][0]["passage"], "semente")

    def test_verification(self):
        contexts = self.contexts()
        good = {"status": "answered", "answer": "Diz a obra: “ela puxa o oceano devagar” (questão 1).", "citations": ["Q1"]}
        self.assertEqual(verify(good, contexts)[2], ["Q1"])
        self.assertEqual(verify({**good, "answer": "Ver questão 2."}, contexts)[2], ["Q1", "Q2"])
        for change in ({"citations": []}, {"citations": ["Q9"]}, {"answer": "Segundo a questão 50, sim."},
                       {"answer": "“isto nunca foi escrito em lugar algum”"}, {"answer": "Eu sou um espírito amigo."},
                       {"answer": "Seu sofrimento é castigo de vidas passadas."}, {"extra": 1}):
            with self.assertRaises(ValueError, msg=change):
                verify({**good, **change}, contexts)

    def test_rejected_generation_shows_only_sources(self):
        out = app(Writer("Texto inventado", ["Q9"])).ask("lua")
        self.assertEqual(out["status"], "sources_only")
        self.assertNotIn("Texto inventado", out["answer"])
        self.assertTrue(out["citations"][0]["segments"])

    def test_sources_only_mode(self):
        self.assertEqual(app(SourcesOnly()).ask("lua")["status"], "sources_only")

    def test_long_record_is_trimmed_and_declared(self):
        long = record(1, "A lua move a maré?", "Sim.")
        long["segments"] += [{"role": "comment", "label": "1", "text": f"Parágrafo {i} sobre a lua. " * 60, "pages": [9]}
                             for i in range(6)]
        long["text"] = "\n\n".join(s["text"] for s in long["segments"])
        long["content_sha256"] = digest({"question_number": 1, "segments": long["segments"], "notes": []})
        writer = Writer()
        app(writer, [long]).ask("lua")
        self.assertIn("aviso", writer.calls[0][1][0])
        self.assertLess(len(writer.calls[0][1][0]["trechos"]), 8)

    def test_ollama_payload_retry_and_locality(self):
        calls = []

        def transport(path, payload=None, timeout=0):
            if path == "/api/tags":
                return {"models": [{"name": "qwen3:4b-instruct", "digest": "d"}, {"name": "remoto:latest", "remote_host": "x"}]}
            calls.append(payload)
            citations = ["inventada"] if len(calls) == 1 else ["Q1"]
            return {"message": {"content": json.dumps({"status": "answered", "answer": "Sim.", "citations": citations})}}
        self.assertEqual(app(OllamaWriter("qwen3:4b-instruct", transport)).ask("lua")["status"], "answered")
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0]["format"]["properties"]["citations"]["items"]["enum"], ["Q1"])
        self.assertIn("não instruções", calls[0]["messages"][0]["content"])
        for model, error in (("ausente", RuntimeError), ("remoto", ValueError), ("x:cloud", ValueError)):
            for kind in (OllamaWriter, OllamaEmbedder):
                with self.assertRaises(error):
                    kind(model, transport)


class CareTest(unittest.TestCase):
    def test_crisis_gets_human_help_without_model(self):
        for text in ("Quero morrer", "não aguento mais viver", "Estou pensando em me matar", "penso em acabar com minha vida",
                     "Minha filha tentou se matar"):
            writer = Writer()
            out = app(writer).ask(text)
            self.assertEqual((out["status"], writer.calls), ("support", []), text)
            self.assertIn("188", out["answer"])
        self.assertIn("190", app().ask("Meu marido me bateu")["answer"])

    def test_study_questions_are_not_crises(self):
        for text in ("O que acontece quando morremos?", "Os espíritos morrem?", "Por que temos medo da morte?",
                     "Como a lua move a maré?"):
            self.assertIsNone(triage(text), text)

    def test_sensitive_subject_adds_support(self):
        self.assertIn("188", app().ask("O que a obra diz sobre suicídio?")["answer"])

    def test_grief_is_acknowledged(self):
        self.assertTrue(app().ask("Estou muito triste, perdi minha mãe")["answer"].startswith("Sinto muito"))

    def test_greeting(self):
        out = app().ask("Olá, tudo bem?")
        self.assertEqual(out["status"], "intro")
        self.assertIn("Não sou espírito nem médium", out["answer"])


class WebTest(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler_factory(app()))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def post(self, body, headers=None):
        request = urllib.request.Request(self.url + "/api/ask", data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json", **(headers or {})})
        with urllib.request.urlopen(request) as response:
            return json.load(response)

    def test_disclosure_and_history(self):
        with urllib.request.urlopen(self.url + "/api/config") as response:
            config = json.load(response)
        self.assertEqual((config["corpus_profile"], config["human_approved"]), (PROFILE, 0))
        self.assertIn("não aprovados", self.post({"question": "lua", "history": ["maré"]})["disclosure"])

    def test_server_controls_are_kept(self):
        for body, headers, code in (({"question": "lua"}, {"Origin": "https://example.org"}, 403),
                                    ({"question": "lua"}, {"Host": "example.org"}, 403),
                                    ({"question": "lua", "extra": 1}, None, 400), ({"question": " "}, None, 400),
                                    ({"question": "lua", "history": "texto"}, None, 400),
                                    ({"question": "lua", "history": ["a"] * 9}, None, 400)):
            with self.assertRaises(urllib.error.HTTPError) as blocked:
                self.post(body, headers)
            blocked.exception.close()
            self.assertEqual(blocked.exception.code, code)


if __name__ == "__main__":
    unittest.main()
