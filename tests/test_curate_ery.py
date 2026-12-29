import tempfile
from pathlib import Path
import unittest

from src.aeternum.curate_ery import (approve, character_check, close, curate, french_items,
                                     item_status, read_json, write_json)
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


class ReviewTest(unittest.TestCase):
    item = {"question_number": 1, "content_sha256": "a", "flags": []}

    def test_nothing_is_approved_automatically(self):
        self.assertEqual(item_status(self.item, None)[0], "auto_checked")
        self.assertEqual(item_status({**self.item, "flags": ["linha_recuperada"]}, None)[0], "needs_human")

    def test_review_expires_when_content_changes(self):
        review = {"status": "ai_compared", "content_sha256": "b"}
        self.assertEqual(item_status(self.item, review)[0], "pending")

    def test_human_approval_needs_identified_person(self):
        review = {"status": "human_approved", "content_sha256": "a", "reviewer_type": "ai",
                  "reviewer": "modelo", "date": "2026-01-01"}
        with self.assertRaises(ValueError):
            item_status(self.item, review)

    def test_approval_keeps_history(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            write_json(out / "itens.json", [self.item])
            write_json(out / "revisoes/lote-01.json", [{"question_number": 1, "content_sha256": "a",
                       "status": "ai_compared", "findings": [{"type": "x", "detail": "y"}]}])
            approve(out, [1], "Pessoa Fictícia", "2026-01-01", "")
            review = read_json(out / "revisoes/lote-01.json")[0]
        self.assertEqual(item_status(self.item, review)[0], "human_approved")
        self.assertEqual(review["history"][0]["status"], "ai_compared")
        self.assertEqual(review["findings"][0]["type"], "x")


if __name__ == "__main__":
    unittest.main()
