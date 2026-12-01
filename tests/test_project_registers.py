import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins/pm-meeting-assistant"
CONTEXT = PLUGIN / "shared/project_context.py"
GATE = PLUGIN / "skills/draft-meeting-record/scripts/review_gate.py"
SCENARIO = (ROOT / "scenarios/register-continuity.md").read_text(encoding="utf-8")
CATEGORIES = {"action", "risk", "issue", "decision", "dependency", "open_question", "change_request"}


class RegisterTests(unittest.TestCase):
    def invoke(self, script, command, payload, error=None):
        result = subprocess.run(
            [sys.executable, "-B", str(script), command],
            input=json.dumps(payload), encoding="utf-8", capture_output=True, check=False,
        )
        if error:
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(result.stdout, "")
            self.assertIn(error, result.stderr)
            return None
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def context(self, command, **payload):
        return self.invoke(CONTEXT, command, payload)

    def create_project(self, name):
        source = {name: name, "milestone": "Go-live: 18 December 2026"}
        def entry(key, value):
            return {"disposition": "approve", "entry": {"state": "known", "value": value,
                    "evidence": [{"source_id": key, "excerpt": source[key]}]}}
        proposal = self.context("propose", session=self.session, sources=source, approach="guided",
                                changes={"name": entry(name, name),
                                         "milestones": entry("milestone", [source["milestone"]])})
        args = dict(session=self.session, proposal=proposal, sources=source)
        rev = self.context("review", **args)["revision"]
        self.session = self.context("approve", **args, confirmation=f"Approve project context {rev}")
        return proposal["project_id"]

    def setUp(self):
        self.session = self.context("start", mode="training")
        self.project = self.create_project("Harbor Library Move")

    def registers(self, day=None, project=None):
        result = self.context("register-context", session=self.session, project_id=project or self.project,
                              analysis_date=day)
        self.session = result["session"]
        return result

    def review(self, day, operations, findings=None):
        notes = SCENARIO.split(f"## {day}\n\n", 1)[1].split("\n\n", 1)[0]
        return {"project_name": "Harbor Library Move", "meeting_content": notes, "meeting": {"date": day},
                "findings": findings or [], "register_base": self.registers(day)["base"],
                "register_operations": operations}

    def op(self, index, kind, values, source, record_id=None, **extra):
        result = dict(id=f"U{index:02}", register=kind, values=values, evidence=[source],
                      operation="update" if record_id else "create", disposition="approve")
        if record_id:
            result["record_id"] = record_id
        return {**result, **extra}

    def revision(self, review, error=None):
        result = self.invoke(GATE, "review", review, error)
        if result:
            return result["revision"]

    def finish(self, review, revision=None, error=None):
        rev = revision or self.revision(review)
        return self.invoke(GATE, "finalize", {
            "review": review, "session": self.session, "confirmation": f"Approve review {rev}",
        }, error)

    def first_meeting(self):
        operations = [
            self.op(1, "action", {"description": "Complete shelf inventory", "owner": "Lena",
                    "due_date": "2026-12-04", "status": "Open"}, "Lena agreed to complete the shelf inventory"),
            self.op(2, "risk", {"description": "Late loading dock handover", "status": "Open"},
                    "The facilities team may deliver the loading dock late."),
            self.op(3, "decision", {"description": "Keep main entrance open", "status": "Confirmed"},
                    "The team confirmed that the main entrance will remain open."),
            self.op(4, "dependency", {"description": "Truck permit", "dependent_activity": "Loading"},
                    "The move depends on receiving the truck permit before loading."),
            self.op(5, "open_question", {"description": "What loading hours are permitted?"},
                    "The permitted loading hours are unknown and need clarification."),
            self.op(6, "change_request", {"description": "Add a Saturday move shift", "status": "Proposed"},
                    "The team proposed adding a Saturday move shift."),
        ]
        return self.review("2026-12-01", operations)

    def test_three_meetings_history_isolation_and_independent_dispositions(self):
        original_context = copy.deepcopy(self.session["projects"][self.project])
        self.assertEqual(set(self.registers()["book"]), CATEGORIES | {"approval_log"})
        first = self.first_meeting()
        result = self.finish(first)
        self.session = result["session"]
        approval = result["approval_record"]
        self.assertTrue(result["draft_mom"].startswith("# Approved MOM"))
        self.assertEqual(approval["register_results"][0]["record_id"], "ACT-001")
        self.finish(first, error="already recorded")
        new_id = self.create_project("Second Library")
        self.assertEqual(self.session["selected_project_id"], self.project)
        self.assertEqual(self.registers(project=new_id)["book"]["action"], {})
        self.assertEqual(self.registers("2026-12-07")["overdue_action_ids"], ["ACT-001"])

        second = self.review("2026-12-07", [
            self.op(1, "action", {"due_date": "2026-12-09", "status": "In Progress"},
                    "The due date moved to 9 December 2026 because barcode labels arrived late.", "ACT-001",
                    reason="Barcode labels arrived late."),
            self.op(2, "risk", {"status": "Materialized"}, "The loading dock risk has Materialized", "RSK-001"),
            self.op(3, "issue", {"description": "Loading dock blocked", "status": "Open"},
                    "the blocked dock is an Open issue.", related_risk_id="RSK-001"),
            self.op(4, "action", {"description": "Add a packing crew"},
                    "An additional packing crew was suggested", disposition="reject", finding_ids=["F01"]),
        ], [{"id": "F01", "type": "open_question", "text": "Will a packing crew be needed?",
             "evidence": ["An additional packing crew was suggested"], "disposition": "approve"}])
        pending = copy.deepcopy(second)
        for item in pending["findings"] + pending["register_operations"]:
            item["disposition"] = "pending"
        pending_revision = self.revision(pending)
        self.assertNotEqual(pending_revision, self.revision(second))
        self.finish(second, pending_revision, "current review revision")
        before_approval = self.registers("2026-12-07")["book"]
        self.assertEqual(before_approval["action"]["ACT-001"]["status"], "Open")
        self.assertEqual(before_approval["action"]["ACT-001"]["due_date"], "2026-12-04")
        self.assertEqual(before_approval["risk"]["RSK-001"]["status"], "Open")
        self.assertEqual(before_approval["issue"], {})
        result = self.finish(second)
        self.assertIn("Will a packing crew be needed?", result["draft_mom"])
        self.assertEqual(result["approval_record"]["register_results"][-1]["result"], "rejected")
        self.session = result["session"]
        book = self.registers("2026-12-07")["book"]
        self.assertEqual(book["issue"]["ISS-001"]["related_risk_id"], "RSK-001")
        self.assertEqual(book["risk"]["RSK-001"]["status"], "Materialized")
        action = book["action"]["ACT-001"]
        self.assertEqual(list(book["action"]), ["ACT-001"])
        self.assertEqual(action["history"][1]["previous"]["due_date"], "2026-12-04")
        self.assertEqual(action["history"][1]["updated"]["due_date"], "2026-12-09")
        self.assertEqual(action["history"][1]["reason"], "Barcode labels arrived late.")
        self.assertEqual(action["history"][1]["approver"], "Project Manager")
        self.assertEqual(self.registers("2026-12-07")["overdue_action_ids"], [])

        third = self.review("2026-12-11", [
            self.op(1, "action", {"status": "Completed"}, "Lena confirmed the shelf inventory is Completed.", "ACT-001"),
        ])
        self.session = self.finish(third)["session"]
        result = self.registers("2026-12-11")
        self.assertEqual(result["overdue_action_ids"], [])
        self.assertEqual(result["book"]["action"]["ACT-001"]["status"], "Completed")
        self.assertEqual(result["book"]["open_question"], book["open_question"])
        self.assertEqual(result["book"]["dependency"], book["dependency"])
        self.assertEqual(result["book"]["decision"], book["decision"])
        self.assertEqual(len(result["book"]["approval_log"]), 3)
        self.assertEqual(self.session["projects"][self.project], original_context)
        self.assertEqual(self.session["selected_project_id"], self.project)

    def test_ambiguous_stale_and_atomic_failure_with_safe_retry(self):
        first = self.first_meeting()
        stale = copy.deepcopy(first)
        stale["register_operations"] = stale["register_operations"][:1]
        self.session = self.finish(first)["session"]
        self.finish(stale, error="changed since review")
        review = self.review("2026-12-07", [
            self.op(1, "action", {"status": "In Progress"}, "the shelf inventory is In Progress", "ACT-001"),
            self.op(2, "risk", {"status": "Materialized"}, "The loading dock risk has Materialized", "RSK-999"),
        ])
        conflicting = copy.deepcopy(review)
        conflicting["register_operations"].append(self.op(
            3, "action", {"status": "Blocked"}, "the shelf inventory is In Progress", "ACT-001"))
        self.revision(conflicting, "Combine proposed updates")
        bad_revision = self.revision(review)
        self.finish(review, bad_revision, "not found")
        self.assertEqual(self.registers()["book"]["action"]["ACT-001"]["status"], "Open")
        review["register_operations"][1]["record_id"] = "RSK-001"
        review["register_operations"][0]["candidate_ids"] = ["ACT-001", "ACT-002"]
        self.revision(review, "Resolve ambiguous matches")
        review["register_operations"][0]["disposition"] = "pending"
        self.finish(review, error="Resolve all pending register operations")
        del review["register_operations"][0]["candidate_ids"]
        review["register_operations"][0]["disposition"] = "modify"
        self.finish(review, bad_revision, "current review revision")
        self.session = self.finish(review)["session"]
        self.assertEqual(self.registers()["book"]["action"]["ACT-001"]["status"], "In Progress")
        duplicate = self.first_meeting()
        self.finish(duplicate, error="Possible duplicate")

    def test_legacy_backfill_document_locators_and_quick_analysis(self):
        del self.session["registers"]
        self.session = self.context("select", session=self.session, project_id=self.project)
        snapshot = self.registers()
        other = self.create_project("Document Review Library")
        snapshot = self.registers(project=other)
        self.assertEqual(snapshot["project_context"]["project_name"], "Document Review Library")
        doc_review = {"project_name": "Document Review Library", "project_context": snapshot["project_context"],
                      "meeting_content": "The client will provide the new delivery map.", "findings": [],
                      "register_base": snapshot["base"],
                      "register_source": {"kind": "document", "label": "Delivery Draft", "version": "0.9"},
                      "register_approver": "Training PM",
                      "register_operations": [
                          self.op(1, "dependency", {"description": "Delivery map", "status": "Awaiting client"},
                                  "The client will provide the new delivery map.",
                                  source_locator={"section": "Client Inputs", "page": "2"})]}
        outcome = self.finish(doc_review)
        self.assertNotIn("draft_mom", outcome)
        self.session = outcome["session"]
        self.assertEqual(self.session["selected_project_id"], self.project)
        record = self.registers(project=other)["book"]["dependency"]["DEP-001"]
        self.assertEqual(record["source_reference"]["page"], "2")
        self.assertEqual(record["history"][0]["source_reference"]["version"], "0.9")
        self.assertEqual(record["history"][0]["approver"], "Training PM")
        self.assertEqual(record["status"], "Awaiting client")
        self.assertEqual(record["owner"], "Unspecified")
        del self.session["registers"][other]["risk"]
        self.assertEqual(self.registers(project=other)["book"]["dependency"]["DEP-001"], record)
        self.assertEqual(self.registers()["book"]["dependency"], {})
        quick = {"project_name": "Quick Review", "meeting_content": "Synthetic notes", "findings": []}
        result = self.invoke(GATE, "finalize", {"review": quick, "confirmation": f"Approve review {self.revision(quick)}"})
        self.assertNotIn("session", result)
        quick["register_operations"] = []
        self.revision(quick, "needs an approved project register snapshot")
