import hashlib
import json
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory
import unittest

HELPER = Path(__file__).resolve().parents[1] / "plugins/pm-meeting-assistant/shared/external_actions.py"


class ExternalActionsTests(unittest.TestCase):
    def setUp(self):
        self.scope = {"project_id": "synthetic-project", "mode": "training",
                      "context_revision": "1" * 64, "source_revision": "2" * 64}
        self.target = {"cloud_id": "training.example.invalid", "project_key": "LIB"}
        self.plan = {"scope": self.scope, "target": self.target, "source_id": "ACT-001",
                     "kind": "jira_create", "issue_type": "Task",
                     "fields": {"summary": "Complete synthetic library inventory"}}

    def call(self, command, value, error=None):
        result = run([sys.executable, "-B", str(HELPER), command],
                     input=json.dumps(value), capture_output=True, text=True, check=False)
        if error:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error, result.stderr)
            self.assertFalse(result.stdout)
        else:
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)

    def approve(self, plan):
        return self.call("review", {"plan": plan})["confirmation"]

    def begin(self, plan, preflight, ledger=None, error=None, **overrides):
        return self.call("begin", {"plan": plan, "preflight": preflight,
                                  "confirmation": self.approve(plan), "ledger": ledger or {},
                                  "scope": self.scope, "approved_source_ids": [plan["source_id"]],
                                  **overrides}, error=error)

    def test_scoped_jira_read_and_stable_duplicate_guard(self):
        read = self.call("jira-read", {"target": self.target})
        self.assertEqual(read["args"]["jql"], 'project = "LIB"')
        self.call("jira-read", {"target": self.target, "issue_key": "PERS-1"}, error="approved destination")
        lookup = self.call("duplicate-check", {"plan": self.plan})
        preflight = {"duplicate_lookup": lookup["args"], "matches": [], "complete": True}
        self.begin(self.plan, {**preflight, "complete": False}, error="uncertain or existing")
        self.begin(self.plan, {**preflight, "matches": ["LIB-1"]}, error="uncertain or existing")
        self.begin(self.plan, preflight, approved_source_ids=["ACT-002"], error="current approved finding")
        action = self.begin(self.plan, preflight)
        dispatch = action["dispatch"]
        self.assertEqual(dispatch["mode"], "simulate")
        self.assertEqual(dispatch["connector"], "createJiraIssue")
        marker, = dispatch["args"]["labels"]
        self.assertIn(marker, lookup["args"]["jql"])
        receipt = {"status": "confirmed", "mode": "simulate", "id": "LIB-1", "marker": marker}
        payload = {"action_id": action["action_id"], "ledger": action["ledger"], "receipt": receipt}
        self.call("record", {**payload, "receipt": {**receipt, "id": "PERS-1"}}, error="approved destination")
        self.call("record", {**payload, "receipt": {**receipt, "marker": "other"}}, error="Verify the Jira marker")
        final = self.call("record", payload)
        self.assertEqual(final["status"], "confirmed")
        edited = {**self.plan, "fields": {"summary": "Complete revised synthetic summary"}}
        self.begin(edited, preflight, final["ledger"], error="already reserved")
        self.call("record", {**payload, "ledger": final["ledger"]}, error="already recorded")
        self.begin(self.plan, preflight, final["ledger"], scope={**self.scope, "project_id": "library-two"},
                   error="source revision changed")

    def test_jira_update_rejects_stale_review_and_connector_state(self):
        plan = {key: value for key, value in self.plan.items() if key != "issue_type"}
        plan.update(kind="jira_update", issue_key="LIB-1", fields={"duedate": "2026-12-09"},
                    expected={"duedate": "2026-12-04"})
        preflight = {"target": self.target, "issue_key": "LIB-1", "current": plan["expected"]}
        old = self.approve(plan)
        revised = {**plan, "fields": {"duedate": "2026-12-10"}}
        self.begin(revised, preflight, confirmation=old, error="current action revision")
        self.begin(plan, {**preflight, "current": {"duedate": "2026-12-08"}}, error="Jira state changed")
        action = self.begin(plan, preflight)
        self.assertEqual(action["dispatch"]["args"]["fields"], plan["fields"])
        payload = {"action_id": action["action_id"], "ledger": action["ledger"]}
        receipt = {"status": "confirmed", "mode": "simulate", "id": "LIB-1"}
        self.call("record", {**payload, "receipt": receipt}, error="Verify the approved fields")
        confirmed = self.call("record", {**payload, "receipt": {**receipt, "actual": plan["fields"]}})
        self.assertEqual(confirmed["receipt_id"], "LIB-1")

    def test_live_edit_requires_exclusive_window(self):
        scope = {**self.scope, "mode": "live"}
        plan = {"kind": "jira_update", "scope": scope, "source_id": "ACT-001", "target": self.target,
                "issue_key": "LIB-1", "expected": {"summary": "Old"}, "fields": {"summary": "New"}}
        preflight = {"target": self.target, "issue_key": "LIB-1", "current": plan["expected"]}
        self.begin(plan, preflight, scope=scope, error="verified exclusive write window")
        result = self.begin(plan, {**preflight, "exclusive_write_window": True}, scope=scope)
        self.assertEqual(result["dispatch"]["mode"], "native")

    def test_gmail_separate_approval_exact_recipient_and_attachment_no_replay(self):
        with TemporaryDirectory() as path:
            doc = Path(path) / "Approved.docx"
            doc.write_bytes(b"synthetic Word artifact fixture")
            attachment = {"path": str(doc), "sha256": hashlib.sha256(doc.read_bytes()).hexdigest()}
            plan = {"kind": "gmail_send", "scope": self.scope, "source_id": "approved-mom",
                    "sender": "pm@example.invalid", "to": ["lena@example.invalid"],
                    "subject": "Approved synthetic minutes", "body": "Please see the attached minutes.",
                    "attachment": attachment}
            preflight = {"sender": plan["sender"]}
            approval = self.approve(plan)
            self.assertTrue(approval.startswith("Approve send "))
            self.begin(plan, preflight, confirmation="Approve review " + approval.split()[-1],
                       error="Explicit approval")
            self.begin({**plan, "cc": ["other@example.invalid"]}, preflight, confirmation=approval,
                       error="current action revision")
            self.begin(plan, {"sender": "different@example.invalid"}, error="sender differs")
            doc.write_bytes(b"changed")
            self.begin(plan, preflight, error="Attachment bytes changed")
            doc.write_bytes(b"synthetic Word artifact fixture")
            action = self.begin(plan, preflight)
            self.assertEqual(action["dispatch"]["mode"], "simulate")
            self.assertEqual(action["dispatch"]["args"]["attachment_files"], [str(doc)])
            payload = {"action_id": action["action_id"], "ledger": action["ledger"]}
            result = self.call("record", {**payload, "receipt":
                               {"status": "unknown", "mode": "simulate", "detail": "Synthetic timeout"}})
            self.begin(plan, preflight, ledger=result["ledger"], error="already reserved")
            self.call("record", {**payload, "ledger": result["ledger"], "receipt":
                                 {"status": "confirmed", "mode": "native", "id": "m1"}}, error="mode is invalid")
            result = self.call("record", {**payload, "ledger": result["ledger"], "receipt":
                               {"status": "confirmed", "mode": "simulate", "id": "synthetic-m1"}})
            self.assertEqual(result["status"], "confirmed")
            edited = {**plan, "subject": "Changed subject"}
            self.begin(edited, preflight, ledger=result["ledger"], error="explicitly approve a resend")
            resend = {**edited, "resend_of": action["action_id"], "resend_reason": "Requested by PM"}
            self.begin(resend, preflight, ledger=result["ledger"], confirmation=approval,
                       error="current action revision")
            reserved = self.begin(resend, preflight, ledger=result["ledger"])
            self.begin({**resend, "body": "Another edit"}, preflight, ledger=reserved["ledger"],
                       error="earlier reserved or uncertain")



if __name__ == "__main__":
    unittest.main()
