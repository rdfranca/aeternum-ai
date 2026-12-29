import tempfile
from pathlib import Path
import unittest

from src.aeternum.extract_ery import extract,group_lines,layout_line


def span(text,size=16):
    return {"text":text,"size":size,"font":"Fixture","flags":0}


def line(text,x=40,y=100,page=59,size=16):
    return layout_line(page,(x,y,x+200,y+20),[span(text,size)])


class ExtractEryTest(unittest.TestCase):
    def test_superscript_does_not_hide_anchor(self):
        row=layout_line(451,(40,100,500,120),
                        [span("1011."),span("64",10.56),span(" Exemplo.")])
        self.assertEqual(row["anchor"],1011)
        self.assertIn("64",row["text"])
        self.assertEqual(row["spans"][1]["size"],10.56)

    def test_keep_auxiliary_subquestion_and_unassigned(self):
        rows=[line("Cabeçalho",y=20,size=12),line("Seção",size=18),
              line("Preâmbulo"),line("1. Pergunta?"),line("“Resposta.”",x=75),
              line("1-a. Subquestão?",x=75),line("Nota",size=13),
              line("2. Outro item?"),line("“Resposta.”",x=75)]
        records,aux,loose,inner=group_lines(rows,1,2)
        self.assertEqual([r["question_number"] for r in records],[1,2])
        self.assertEqual([r["role_candidate"] for r in records[0]["lines"]],
                         ["question_candidate","response_candidate","subquestion_candidate"])
        self.assertEqual(len(aux),3)
        self.assertEqual(len(loose),1)
        self.assertEqual(sum(len(r["lines"]) for r in records)+len(aux)+len(loose),len(rows))
        self.assertEqual(inner,[])

    def test_indented_number_is_not_anchor(self):
        rows=[line("1. Pergunta?"),line("2. Lista interna",x=75),
              line("2. Pergunta?"),line("Resposta")]
        records,_,_,inner=group_lines(rows,1,2)
        self.assertEqual(len(records[0]["lines"]),2)
        self.assertEqual(inner[0]["number"],2)

    def test_missing_or_duplicate_anchor_is_rejected(self):
        for rows in ([line("1. Pergunta?")],[line("1. Pergunta?"),line("1. Duplicada")]):
            with self.subTest(rows=rows):
                with self.assertRaises(ValueError):
                    group_lines(rows,1,2)

    def test_wrong_pdf_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"different.pdf"
            path.write_bytes(b"not the pinned source")
            with self.assertRaisesRegex(ValueError,"SHA-256"):
                extract(path)
