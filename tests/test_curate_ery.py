import tempfile
from pathlib import Path
import unittest

from src.aeternum.curate_ery import (approve, assess, character_check, close, curate, curation_hash,
                                     french_items, load_reviews, unnumbered, write_json)
from src.aeternum.extract_ery import group_lines, layout_line

BLUE, BLACK, GRAY = 0x365F91, 0x000000, 0x7F7F7F


class Page:
    """Monta linhas fictícias com a geometria do PDF."""
    def __init__(self):
        self.y, self.rows = 60, []

    def add(self, text, color=BLACK, x=39.7, size=16, marker=None, gap=21, y=None):
        self.y = self.y + gap if y is None else y
        spans = [{"text": text, "size": size, "font": "Fixture", "flags": 0}]
        if marker:
            spans += [{"text": " ", "size": 10, "font": "Fixture", "flags": 0},
                      {"text": str(marker), "size": 10.56, "font": "Fixture-Bold", "flags": 0},
                      {"text": ".”", "size": size, "font": "Fixture", "flags": 0}]
        row = layout_line(59, (x, self.y, x + 200, self.y + 20), spans)
        for span in row["spans"]:
            span["color"] = color
        self.rows.append(row)
        return self

    def curate(self, last=1, **options):
        records, aux, loose, _ = group_lines(self.rows, 1, last)
        original = {"records": [{**r, "lines": list(r["lines"])} for r in records]}
        items, unlinked = curate({"records": records, "auxiliary_lines": aux,
                                  "unassigned_lines": loose}, **options)
        character_check(original, items)
        return items, unlinked


def page():
    return Page().add("Seção", size=18)


def roles(item):
    return [s["role"] for s in item["segments"]]


class SegmentTest(unittest.TestCase):
    def test_color_defines_authorship_even_after_note_marker(self):
        items, _ = (page().add("1. Pergunta longa que").add("continua aqui?")
                    .add("“Resposta com “aspas” internas", BLUE, 75.1)
                    .add("e continuação", BLUE, marker=10)
                    .add("Comentário de Kardec.", GRAY, 75.1, 15)
                    .add("10", size=8.5, y=700).add("continuação da nota — N. T.", size=12.9).curate())
        item = items[0]
        self.assertEqual(roles(item), ["question", "answer", "comment"])
        self.assertEqual(item["segments"][0]["text"], "1. Pergunta longa que continua aqui?")
        self.assertTrue(item["segments"][1]["text"].endswith("e continuação.”"))
        self.assertEqual(item["segments"][1]["note_refs"][0]["note"], 10)
        self.assertEqual(item["notes"][0]["author"], "translator")

    def test_gray_reference_stays_in_answer(self):
        items, _ = (page().add("1. Pergunta?").add("“Resposta.” (Ver a", BLUE, 75.1)
                    .add("questão 2.)", GRAY, size=15).curate())
        self.assertEqual(roles(items[0]), ["question", "answer"])

    def test_fragments_of_same_visual_line_are_joined(self):
        items, _ = (page().add("1. Pergunta?").add("“Os", BLUE, 75.1)
                    .add("Espíritos.”", BLUE, 150, gap=0).curate())
        self.assertEqual(items[0]["segments"][1]["text"], "“Os Espíritos.”")

    def test_subquestion_with_atypical_label(self):
        items, _ = (page().add("1. Pergunta?").add("“Sim.”", BLUE, 75.1)
                    .add("1-a) — Outra?", x=75.1, gap=42).add("“Não.”", BLUE, 111).curate())
        self.assertEqual(roles(items[0]), ["question", "answer", "subquestion", "answer"])
        self.assertEqual(items[0]["segments"][3]["label"], "1-a")
        self.assertIn("rotulo_subquestao_atipico", items[0]["flags"])

    def test_signature_recovered_in_place(self):
        items, _ = (page().add("1. Pergunta?").add("“Resposta.”", BLUE, 75.1)
                    .add("ESPÍRITO FICTÍCIO.", BLUE, 411, 14.04)
                    .add("Comentário.", GRAY, 75.1, 15).curate())
        self.assertEqual(roles(items[0]), ["question", "answer", "signature", "comment"])
        self.assertIn("linha_recuperada", items[0]["flags"])

    def test_chapter_title_leaves_item_and_updates_outline(self):
        items, _ = (page().add("1. Pergunta?").add("“Sim.”", BLUE, 75.1).add("CAPÍTULO XI", x=250, gap=60)
                    .add("LEI FICTÍCIA", size=36).add("2. Outra?").add("“Não.”", BLUE, 75.1).curate(2))
        self.assertNotIn("CAPÍTULO", items[0]["text"])
        self.assertEqual(items[0]["corrections"][0]["type"], "titulo_removido_do_item")
        self.assertEqual(items[1]["chapter"], "CAPÍTULO XI — LEI FICTÍCIA")

    def test_lost_text_is_detected(self):
        built = page().add("1. Pergunta?").add("“Sim.”", BLUE, 75.1)
        items, _ = built.curate()
        items[0]["text"] = items[0]["text"].replace("Sim", "Não")
        records, *_ = group_lines(built.rows, 1, 1)
        with self.assertRaises(ValueError):
            character_check({"records": records}, items)


class FrenchTest(unittest.TestCase):
    def test_noisy_and_manual_anchors(self):
        lines = [(1, "1. Première?"), (1, "« Oui. »"), (1, "2G. Bruit?"), (1, "3. Troisième?"),
                 (2, "— Sans numéro?"), (2, "5. Cinquième?")]
        items = french_items(lines, 5, {"4": [2, "— Sans"]})
        self.assertEqual(sorted(items), [1, 2, 3, 4, 5])
        self.assertEqual(items[2]["anchor"], "fuzzy")
        self.assertIn("Oui", items[1]["text"])

    def test_close(self):
        self.assertTrue(close("609", "606"))
        self.assertFalse(close("699", "606"))


def note(**changes):
    return {"id": "q0001-n1", "type": "divergencia_de_sentido", "severity": "grave",
            "hypothesis": "possivel_erro_de_traducao", "edition_check": "pendente_10a_edicao",
            "passage": "Texto fictício", "detail": "Sentido invertido.",
            "french_reference": {"edition": "12ª", "passage": "Texte fictif", "pdf_page": 7,
                                 "verified_on": "ocr"}, **changes}


class ReviewTest(unittest.TestCase):
    item = {"id": "q0001", "question_number": 1, "content_sha256": "a", "flags": [],
            "text": "Texto fictício.", "french": {"pages": [7]}}

    def ai(self, *notes, content="a"):
        return {"id": "q0001", "content_sha256": content, "reviewer_type": "ai",
                "reviewer": "modelo", "date": "2026-01-01", "curation_notes": list(notes)}

    def human(self, *notes, content="a"):
        return {"content_sha256": content, "curation_sha256": curation_hash(notes),
                "reviewer_type": "human", "reviewer": "Pessoa Fictícia", "date": "2026-01-01"}

    def test_nothing_is_approved_or_released_automatically(self):
        for ai in (None, self.ai()):
            state = assess(self.item, ai, None)
            self.assertIn(state["status"], ("auto_checked", "ai_compared"))
            self.assertFalse(state["rag_release"]["eligible"])

    def test_severity_sends_to_human(self):
        self.assertEqual(assess(self.item, self.ai(note(severity="moderada")), None)["status"], "needs_human")
        self.assertEqual(assess(self.item, self.ai(note(severity="leve")), None)["status"], "ai_compared")

    def test_grave_note_blocks_release_even_when_approved(self):
        state = assess(self.item, self.ai(note()), self.human(note()))
        self.assertEqual(state["status"], "human_approved")
        self.assertEqual(state["rag_release"], {"eligible": False, "blocked_by": ["divergencia_grave:q0001-n1"]})
        light = note(severity="leve")
        self.assertTrue(assess(self.item, self.ai(light), self.human(light))["rag_release"]["eligible"])

    def test_meaningful_note_change_invalidates_approval(self):
        before = note(severity="leve")
        for change in ({"severity": "moderada"}, {"detail": "Outro sentido."}, {"passage": "fictício"},
                       {"hypothesis": "possivel_variante_de_edicao"}, {"edition_check": "10a_difere_da_12a"}):
            state = assess(self.item, self.ai({**before, **change}), self.human(before))
            self.assertEqual(state["status"], "needs_human", change)
            self.assertIn("notas", state["status_reason"])
            self.assertFalse(state["rag_release"]["eligible"])
        self.assertEqual(assess(self.item, self.ai(before, note(id="q0001-n2", severity="leve")),
                                self.human(before))["status"], "needs_human")

    def test_formal_note_change_keeps_approval(self):
        before = note(severity="leve")
        after = note(severity="leve", id="q0001-n9", detail="  sentido  invertido",
                     french_reference={**before["french_reference"], "verified_on": "facsimile"})
        self.assertEqual(assess(self.item, self.ai(after), self.human(before))["status"], "human_approved")

    def test_text_change_invalidates_everything(self):
        self.assertEqual(assess(self.item, self.ai(content="b"), None)["status"], "pending")
        self.assertEqual(assess(self.item, self.ai(), self.human(content="b"))["status"], "pending")

    def test_note_must_match_sources(self):
        wrong_page = note(french_reference={**note()["french_reference"], "pdf_page": 8})
        for bad in (note(passage="ausente"), note(french_reference=None), note(severity="x"), wrong_page):
            with self.assertRaises(ValueError):
                assess(self.item, self.ai(bad), None)

    def test_ai_and_human_reviews_stay_apart(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            write_json(out / "itens.json", [self.item])
            write_json(out / "revisoes/ia/lote-01.json", [self.ai(note(severity="leve"))])
            original = (out / "revisoes/ia/lote-01.json").read_bytes()
            approve(out, ["q0001"], "Pessoa Fictícia", "2026-01-01", "")
            approve(out, ["q0001"], "Outra Pessoa", "2026-01-02", "")
            self.assertEqual((out / "revisoes/ia/lote-01.json").read_bytes(), original)
            ai, human = load_reviews(out / "revisoes")
            self.assertEqual(assess(self.item, ai["q0001"], human["q0001"])["status"], "human_approved")
            self.assertEqual(human["q0001"]["history"][0]["reviewer"], "Pessoa Fictícia")
            write_json(out / "revisoes/humanas/lote-01.json", [self.ai()])
            with self.assertRaises(ValueError):
                load_reviews(out / "revisoes")


class UnnumberedTest(unittest.TestCase):
    def test_gray_paragraph_becomes_record_and_index_is_ignored(self):
        built = (page().add("“índice”", BLUE, 120).add("Parágrafo de Kardec", GRAY, 75.1, 15)
                 .add("que continua.", GRAY, size=15).add("1. Pergunta?", gap=42).add("“Sim.”", BLUE, 75.1))
        records, aux, loose, _ = group_lines(built.rows, 1, 1)
        result = unnumbered({"records": records, "auxiliary_lines": aux, "unassigned_lines": loose})
        self.assertEqual([r["text"] for r in result], ["Parágrafo de Kardec que continua."])
        self.assertEqual(result[0]["precedes_question"], 1)
        self.assertEqual(result[0]["section"], "Seção")
        self.assertNotIn("question_number", result[0])


if __name__ == "__main__":
    unittest.main()
