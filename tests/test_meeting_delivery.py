from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugins/pm-meeting-assistant/shared"))
import cloud_session
import external_actions
import meeting_delivery
import project_context
import browser_review


class MeetingDeliveryTests(unittest.TestCase):
    def fixture(self, folder):
        name = "Harbor Library Move"
        session = project_context.start("training")
        sources = {"PM": name}
        changes = {"name": {"disposition": "approve", "entry": {
            "state": "known", "value": name, "evidence": [{"source_id": "PM", "excerpt": name}]}}}
        proposal = project_context.propose(session, changes, sources, "quick")
        revision = project_context.review(session, proposal, sources)
        session = project_context.approve(session, proposal, sources, f"Approve project context {revision}")
        project = session["selected_project_id"]
        note = "Lena agreed to take inventory."
        delivery = {
            "review": {
                "project_name": name, "meeting_content": note,
                "findings": [{"id": "F01", "type": "action", "text": "Take inventory.",
                              "evidence": [note], "disposition": "approve", "owner": "Lena"}],
                "register_base": project_context.register_context(session, project)["base"],
                "register_operations": [{"id": "U01", "operation": "create", "register": "action",
                                         "values": {"description": "Take inventory"},
                                         "finding_ids": ["F01"], "evidence": [note], "disposition": "approve"}],
            },
            "email": {"sender": "pm@example.invalid", "to": ["lena@example.invalid"],
                      "subject": "Minutes", "body": "Please see the approved minutes."},
            "jira": [{"source_id": "F01", "target": {"cloud_id": "fixture.example.invalid", "project_key": "LIB"},
                      "issue_type": "Task", "fields": {"summary": "Take inventory", "assignee": {"accountId": "fixture"}}}],
            "assignee_labels": {"F01": "Lena"},
            "word_path": str(Path(folder) / "Approved.docx"),
        }
        return session, project, delivery

    def test_batch_approval_sends_then_creates_then_commits_registers(self):
        with tempfile.TemporaryDirectory() as folder:
            session, project, delivery = self.fixture(folder)
            approval = meeting_delivery.preview(delivery)
            changed = deepcopy(delivery)
            changed["email"]["to"] = ["other@example.invalid"]
            with self.assertRaisesRegex(ValueError, "exact meeting delivery"):
                meeting_delivery.approve(session, changed, approval["confirmation"])
            self.assertFalse(Path(delivery["word_path"]).exists())
            session, staged = meeting_delivery.approve(session, delivery, approval["confirmation"])
            revision = staged["delivery_revision"]
            self.assertTrue(Path(delivery["word_path"]).is_file())
            self.assertEqual(session["registers"][project]["action"], {})
            with self.assertRaisesRegex(ValueError, "every approved delivery attempt"):
                meeting_delivery.finish(session, project, revision)
            session, email = meeting_delivery.begin_step(session, cloud_session.authorize_external, project, revision,
                                                          {"sender": "pm@example.invalid"})
            self.assertEqual(email["dispatch"]["connector"], "send_email")
            with self.assertRaisesRegex(ValueError, "previous connector outcome"):
                meeting_delivery.begin_step(session, cloud_session.authorize_external, project, revision, {})
            session, _ = cloud_session.record_external(session, project, email["action_id"],
                {"status": "confirmed", "mode": "simulate", "id": "synthetic-message"})
            ticket = session["meeting_deliveries"][project]["plans"][1]
            self.assertEqual(ticket["source_id"], "ACT-001")
            session, jira = meeting_delivery.begin_step(session, cloud_session.authorize_external, project, revision,
                {"duplicate_lookup": external_actions.duplicate_check(ticket)["args"], "matches": [], "complete": True})
            self.assertEqual(jira["dispatch"]["connector"], "createJiraIssue")
            session, _ = cloud_session.record_external(session, project, jira["action_id"],
                {"status": "confirmed", "mode": "simulate", "id": "LIB-1",
                 "marker": external_actions.jira_marker(ticket)})
            self.assertEqual(session["registers"][project]["action"], {})
            session, finished = meeting_delivery.finish(session, project, revision)
            self.assertIn("ACT-001", session["registers"][project]["action"])
            self.assertEqual([item["receipt_id"] for item in finished["external_results"]], ["synthetic-message", "LIB-1"])
            with self.assertRaisesRegex(ValueError, "already recorded"):
                meeting_delivery.approve(session, delivery, approval["confirmation"])

    def test_browser_import_replaces_recipient_list_and_deselects_ticket(self):
        with tempfile.TemporaryDirectory() as folder:
            _, _, draft = self.fixture(folder)
            html = Path(folder) / "review.html"
            browser_review.render(draft["review"], html, draft)
            self.assertIn("lena@example.invalid", html.read_text())
            selected = {
                "base_revision": meeting_delivery.preview(draft)["review_revision"], "decisions": [],
                "delivery": {"base": external_actions.digest(draft), "jira_ids": [],
                             "recipients": {"to": ["new@example.invalid"], "cc": [], "bcc": []}},
            }
            updated = browser_review.stage_delivery(draft, selected)
            self.assertEqual(updated["email"]["to"], ["new@example.invalid"])
            self.assertEqual(updated["jira"], [])
            self.assertNotEqual(updated["confirmation"], meeting_delivery.preview(draft)["confirmation"])
