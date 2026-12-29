import unittest
from src.aeternum.audit_candidates import audit

def document():
    r={"question_number":1,"page_start":59,"page_end":59,"review_required":True,
       "lines":[{"page":59,"text":"Pergunta fictícia","role_candidate":"question_candidate"},
                {"page":59,"text":"Resposta fictícia","role_candidate":"response_candidate"}]}
    return {"review_required":True,"source_sha256":"a"*64,
            "record_count":1,"records":[r],"unassigned_lines":[]}

class AuditTest(unittest.TestCase):
    def test_never_automatically_approves(self):
        d=document()
        output=audit(d,1,1)
        self.assertEqual(output["approved_count"],0)
        self.assertEqual(output["items"][0]["review_status"],"pending")
        self.assertEqual(output["items"][0]["rights_status"],"pending")
        self.assertNotIn("texto",str(output))

    def test_record_hash_changes_on_edited_text(self):
        d=document()
        hash1=audit(d,1,1)["items"][0]["candidate_sha256"]
        d["records"][0]["lines"][0]["text"]="Alterado"
        self.assertNotEqual(hash1,audit(d,1,1)["items"][0]["candidate_sha256"])

    def test_duplicate_and_missing_rejected(self):
        d=document()
        with self.assertRaises(ValueError): audit(d,1,2)
        d["records"].append(d["records"][0])
        d["record_count"]=2
        with self.assertRaises(ValueError): audit(d,1,1)
