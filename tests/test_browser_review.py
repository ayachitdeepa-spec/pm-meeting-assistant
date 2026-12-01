import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugins/pm-meeting-assistant/skills/draft-meeting-record/scripts"))
import browser_review
import project_context
import review_gate


class BrowserReviewTests(unittest.TestCase):
    def setUp(self):
        note = "Inventory quote </script><script>alert(1)</script>"
        self.review = {"project_name": "Harbor Library Move", "meeting_content": note, "findings": [
            {"id": "F01", "type": "progress", "text": note, "evidence": [note], "disposition": "pending"},
        ]}

    def decisions(self, *items):
        return {"base_revision": review_gate.validate_review(self.review), "decisions": list(items)}

    def test_html_contains_inert_evidence_and_never_overwrites(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "review.html"
            generated = browser_review.render(self.review, path)
            html = path.read_text()
            self.assertNotIn("</script><script>alert(1)</script>", html)
            self.assertIn(r"\u003c/script\u003e", html)
            self.assertEqual(generated["base_revision"], self.decisions()["base_revision"])
            with self.assertRaises(FileExistsError):
                browser_review.render(self.review, path)

    def test_browser_choices_stage_without_authorizing_and_reject_stale_or_injected_fields(self):
        edited = {"id": "F01", "disposition": "modify", "text": "Inventory work reported."}
        staged = browser_review.stage(self.review, self.decisions(edited))
        self.assertNotEqual(staged["revision"], self.decisions()["base_revision"])
        self.assertEqual(staged["pending_ids"], [])
        self.assertEqual(self.review["findings"][0]["disposition"], "pending")
        with self.assertRaisesRegex(ValueError, "Explicit PM confirmation"):
            review_gate.finalize({"review": staged["review"], "confirmation": "Approve review " + self.decisions()["base_revision"]})
        self.assertIn("Inventory work reported.", review_gate.finalize(
            {"review": staged["review"], "confirmation": "Approve review " + staged["revision"]})["draft_mom"])
        with self.assertRaisesRegex(ValueError, "review changed"):
            browser_review.stage(staged["review"], self.decisions(edited))
        with self.assertRaisesRegex(ValueError, "unexpected fields"):
            browser_review.stage(self.review, self.decisions({**edited, "confirmation": "approved"}))
        with self.assertRaisesRegex(ValueError, "duplicate or unknown"):
            browser_review.stage(self.review, self.decisions(edited, edited))

    def test_browser_register_deny_and_update_use_same_gate(self):
        session = project_context.start("training")
        name = self.review["project_name"]
        sources = {"PM": name}
        changes = {"name": {"disposition": "approve", "entry":
                            {"state": "known", "value": name, "evidence": [{"source_id": "PM", "excerpt": name}]}}}
        proposal = project_context.propose(session, changes, sources, "quick")
        session = project_context.approve(session, proposal, sources,
                                          "Approve project context " + project_context.review(session, proposal, sources))
        pid = session["selected_project_id"]
        self.review["register_base"] = project_context.register_context(session, pid)["base"]
        self.review["register_operations"] = [{"id": "U01", "operation": "create", "register": "action",
                                                "values": {"description": "Check inventory"},
                                                "disposition": "pending",
                                                "evidence": [self.review["meeting_content"]]}]
        decisions = self.decisions({"id": "F01", "disposition": "reject"},
                                   {"id": "U01", "disposition": "modify",
                                    "values": {"description": "Check shelf inventory"}})
        staged = browser_review.stage(self.review, decisions)
        result = review_gate.finalize({"review": staged["review"], "session": session,
                                       "confirmation": "Approve review " + staged["revision"]})
        self.assertEqual(result["approval_record"]["included_finding_ids"], [])
        self.assertEqual(result["session"]["registers"][pid]["action"]["ACT-001"]["description"],
                         "Check shelf inventory")
        self.assertEqual(session["registers"][pid]["action"], {})


if __name__ == "__main__":
    unittest.main()
