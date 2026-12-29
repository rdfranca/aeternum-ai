import unittest
from src.aeternum.extract_pdf import Line, candidates, merge_line_fragments

class ExtractionTest(unittest.TestCase):
    def test_internal_numbers_and_roles(self):
        lines = [
            Line(1, 50, 45, "Seção teste", "heading"),
            Line(1, 65, 60, "1. Pergunta fictícia", italic=True),
            Line(1, 74, 80, "“Resposta fictícia.”"),
            Line(1, 65, 100, "Comentário fictício."),
            Line(1, 65, 120, "1. Item de lista interno."),
            Line(2, 65, 60, "3. Outro item", italic=False),
            Line(2, 50, 80, "Texto corrido fictício."),
        ]
        records, inner, unassigned = candidates(lines, 1, 3, [2])
        self.assertEqual([r["question_number"] for r in records], [1, 3])
        self.assertEqual(len(inner), 1)
        self.assertTrue(records[0]["review_required"])
        self.assertEqual(records[0]["lines"][1]["role_candidate"], "response_candidate")
        self.assertEqual(records[1]["lines"][0]["role_candidate"], "numbered_text_candidate")

    def test_missing_number_fails(self):
        with self.assertRaises(ValueError):
            candidates([Line(1,65,60,"1. Teste",italic=True),
                        Line(1,74,80,"Resposta"),
                        Line(1,65,100,"3. Teste")],1,3)

    def test_header_not_appended(self):
        lines = [Line(1,65,60,"1. Teste",italic=True),
                 Line(1,74,80,"Resposta"),
                 Line(2,50,50,"Nova seção","heading"),
                 Line(2,50,65,"Introdução não numerada"),
                 Line(2,65,90,"2. Teste",italic=True),
                 Line(2,74,110,"Resposta")]
        records,_,unassigned=candidates(lines,1,2)
        self.assertEqual(len(records[0]["lines"]),2)
        self.assertEqual(records[1]["section_heading"],"Nova seção")
        self.assertEqual(len(unassigned),1)

    def test_merges_visual_fragments_and_uses_quote_boundary(self):
        fragments = [Line(1, 110, 80.1, "comentário."),
                     Line(1, 50, 80, "Um"),
                     Line(1, 65, 60, "1. Teste", italic=True),
                     Line(1, 74, 70, "“Resposta.”")]
        merged = list(merge_line_fragments(fragments))
        self.assertEqual(merged[-1].text, "Um comentário.")
        records, _, _ = candidates(merged, 1, 1)
        self.assertEqual(records[0]["lines"][-1]["role_candidate"],
                         "comment_or_unclassified_candidate")
