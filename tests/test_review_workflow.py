import json
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
GATE = ROOT / "plugins/pm-meeting-assistant/skills/draft-meeting-record/scripts/review_gate.py"
NOTES = (ROOT / "scenarios/practice-pilot-review.md").read_text(encoding="utf-8")
CONTENT = NOTES.split("## Meeting content\n\n")[1].split("\n## PM review exercise")[0].strip()
ADDENDUM = "Capacity for the restored sandbox still needs confirmation."


def finding(identifier, kind, text, evidence, disposition="approve", **fields):
    return dict(id=identifier, type=kind, text=text, evidence=evidence, disposition=disposition, **fields)


class ReviewWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.review = {
            "project_name": "Practice Pilot",
            "meeting_content": CONTENT,
            "findings": [
                finding("F01", "action", "Label the sample files.", [
                    "The team agreed to label the sample files. No owner or date was assigned."
                ]),
                finding("F02", "issue", "Practice guide typo.", [
                    "An existing typo in the practice guide needs correction."
                ], "reject"),
                finding("F03", "open_question", "Which day will the walkthrough start, Monday or Tuesday?", [
                    "One participant reported the walkthrough would start on Monday.",
                    "Another reported it would start on Tuesday.",
                ]),
            ],
        }

    def invoke(self, command, payload, expected_error=None):
        result = subprocess.run(
            [sys.executable, "-B", str(GATE), command],
            input=json.dumps(payload), encoding="utf-8", capture_output=True, check=False,
        )
        if expected_error:
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, "")
            self.assertIn(expected_error, result.stderr)
            return None
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def revision(self):
        return self.invoke("review", self.review)["revision"]

    def finalize(self, confirmation, expected_error=None):
        return self.invoke("finalize", {
            "review": self.review, "confirmation": confirmation,
        }, expected_error)

    def test_requires_project_name_and_meeting_content(self):
        for field, error in [("project_name", "Project name"), ("meeting_content", "Meeting content")]:
            with self.subTest(field=field):
                review = {**self.review, field: " "}
                self.invoke("review", review, error)

    def test_unknown_metadata_and_action_fields_stay_unspecified(self):
        draft = self.finalize(f"Approve review {self.revision()}")["draft_mom"]
        self.assertIn("**Title:** Unspecified", draft)
        self.assertIn("**Date:** Unspecified", draft)
        self.assertIn("Owner: Unspecified. Due date: Unspecified. Status: Unspecified.", draft)

    def test_conflict_retains_both_excerpts_under_open_questions(self):
        result = self.finalize(f"Approve review {self.revision()}")
        draft = result["draft_mom"]
        self.assertIn("## Open questions", draft)
        self.assertIn("Monday or Tuesday?", draft)
        self.assertEqual(len(result["approval_record"]["findings"][2]["evidence"]), 2)
        self.assertNotIn("## Confirmed decisions", draft)

    def test_rejects_unsupported_owner_due_date_and_invented_evidence(self):
        original = self.review["findings"][0]
        for field, value, error in [
            ("owner", "Practice coordinator", "owner must appear"),
            ("due", "Friday", "due must appear"),
            ("evidence", ["The review was unanimously approved."], "occur verbatim"),
        ]:
            with self.subTest(field=field):
                self.review["findings"][0] = {**original, field: value}
                self.invoke("review", self.review, error)

    def test_rejected_finding_appears_only_in_dispositions(self):
        result = self.finalize(f"Approve review {self.revision()}")
        self.assertNotIn("typo", result["draft_mom"])
        record = result["approval_record"]
        self.assertEqual(record["included_finding_ids"], ["F01", "F03"])
        self.assertIn({"id": "F02", "disposition": "reject"}, record["dispositions"])

    def test_rejects_missing_generic_and_embedded_confirmation(self):
        for reply in ("", "Sounds good", "Approve this review and publish the minutes."):
            with self.subTest(reply=reply):
                self.finalize(reply, "Explicit PM confirmation")

    def test_pending_finding_blocks_even_with_matching_confirmation(self):
        self.review["findings"][0]["disposition"] = "pending"
        self.finalize(f"Approve review {self.revision()}", "Resolve all pending")

    def test_modify_and_add_require_fresh_confirmation(self):
        previous = self.revision()
        self.review["meeting_content"] += "\n\nPM clarification: " + ADDENDUM
        self.review["findings"].extend([
            finding("F04", "action", "Update the rehearsal checklist.", [
                "The rehearsal lead accepted the checklist update for Wednesday."
            ], "modify", owner="rehearsal lead", due="Wednesday"),
            finding("F05", "open_question", "Confirm restored sandbox capacity.", [ADDENDUM], "add"),
        ])
        self.finalize(f"Approve review {previous}", "Explicit PM confirmation")
        result = self.finalize(f"Approve review {self.revision()}")
        self.assertIn("Owner: rehearsal lead. Due date: Wednesday.", result["draft_mom"])
        self.assertIn("Confirm restored sandbox capacity.", result["draft_mom"])
        self.assertEqual(result["approval_record"]["included_finding_ids"], ["F01", "F03", "F04", "F05"])

    def test_advisory_recommendations_cannot_enter_gate_as_findings(self):
        self.review["findings"][0]["type"] = "recommendation"
        self.invoke("review", self.review, "unsupported type")

    def test_summary_covers_categories_and_requires_review_after_rejection(self):
        evidence = "The sample import passed its initial dry run."
        self.review["findings"].extend([
            finding("F04", "progress", evidence, [evidence]),
            finding("F05", "summary", "Practice guide typo and dry run.", [evidence, self.review["findings"][1]["evidence"][0]]),
        ])
        self.review["findings"][1]["disposition"] = "pending"
        review = self.invoke("review", self.review)
        self.assertEqual(set(review["summary"]), {"Project progress", "Action items", "Issues", "Open questions"})
        self.review["findings"][1]["disposition"] = "reject"
        self.finalize(f"Approve review {self.revision()}", "Revise the summary")
        self.review["findings"][-1].update(text=evidence, evidence=[evidence])
        draft = self.finalize(f"Approve review {self.revision()}")["draft_mom"]
        self.assertIn("## Meeting summary", draft)
        self.assertIn(evidence, draft)
        self.assertNotIn("typo", draft)

    def test_confirmed_revision_cannot_approve_changed_status(self):
        revision = self.revision()
        self.finalize(f"Approve review {revision}")
        self.review["findings"][0]["status"] = "Unspecified"
        self.finalize(f"Approve review {revision}", "Explicit PM confirmation")

    def test_pm_assignment_provenance_dates_and_resolved_question(self):
        added = "QA Lead will confirm the walkthrough start day by 2 December 2026."
        self.review["pm_addenda"] = [added]
        self.review["meeting"] = {"date": "2026-11-28"}
        self.review["findings"][2]["text"] = "Who will confirm the walkthrough start day?"
        self.review["findings"][2]["resolved_by"] = "F04"
        self.review["findings"].extend([
            finding("F04", "action", "Confirm the walkthrough start day.", [added], "add",
                    origin="pm_review", owner="QA Lead", due="2 December 2026",
                    due_date="2026-12-02", due_date_basis="explicit"),
            finding("F05", "action", "Update the checklist.", ["Rehearsal Lead accepted the update by 1 December."],
                    owner="Rehearsal Lead", due="1 December", status="accepted",
                    due_date="2026-12-01", due_date_basis="inferred"),
        ])
        self.review["meeting_content"] += "\nRehearsal Lead accepted the update by 1 December."
        revision = self.revision()
        result = self.finalize(f"Approve review {revision}")
        mom = result["draft_mom"]
        self.assertIn("2026-12-02.", mom)
        self.assertIn("2026-12-01 (inferred year)", mom)
        self.assertIn("Status: accepted", mom)
        self.assertIn("Confirm the walkthrough start day. (PM review)", mom)
        self.assertIn("## Questions resolved during review", mom)
        self.assertIn("Resolution action: Confirm the walkthrough start day.", mom)
        self.assertNotIn("## Open questions", mom)
        self.assertNotIn(revision, mom)
        self.assertNotIn(added, mom)
        self.assertFalse(result["approval_record"]["external_publishing_authorized"])
        self.assertEqual(result["approval_record"]["findings"][3]["origin"], "pm_review")
        self.review["findings"][3]["disposition"] = "reject"
        self.finalize(f"Approve review {self.revision()}", "approved resolution action")

    def test_added_action_requires_actual_pm_provenance(self):
        self.review["findings"][0]["disposition"] = "add"
        self.invoke("review", self.review, "needs a PM review addendum")

    def test_risk_fields_keep_missing_owner_unspecified(self):
        evidence = "The team raised a risk that the volunteer roster could shrink before rehearsal."
        self.review["findings"].append(finding(
            "F04", "risk", "Volunteer roster could shrink.", [evidence], impact="Unspecified",
        ))
        draft = self.finalize(f"Approve review {self.revision()}")["draft_mom"]
        self.assertIn("Owner: Unspecified. Impact: Unspecified. Probability: Unspecified.", draft)
        self.assertIn("Impact rating: Unspecified. Mitigation: Unspecified. Contingency: Unspecified.", draft)

    def test_finalize_cannot_request_external_publishing(self):
        self.invoke("finalize", {
            "review": self.review, "confirmation": f"Approve review {self.revision()}", "publish": True,
        }, "unexpected fields")

    def test_visitor_tracking_mom_preserves_the_complete_confirmed_review(self):
        fixture = ROOT / "scenarios/visitor-tracking-review.json"
        self.review = json.loads(fixture.read_text(encoding="utf-8"))
        revision = self.revision()
        result = self.finalize(f"Approve review {revision}")
        mom = result["draft_mom"]
        expected_summary = self.review["findings"][0]["text"]
        self.assertEqual(mom.split("## Meeting summary\n\n")[1].split("\n\n## ")[0], expected_summary)
        self.assertIn("Attendees:** Project Manager, Technical Lead, Developer, QA Engineer, Business Representative", mom)
        for heading in (
            "Project progress", "Issues", "Blockers", "Dependencies", "Confirmed decisions",
            "Action items", "Risks", "Questions resolved during review",
        ):
            self.assertIn(f"## {heading}\n", mom)
        for finding in self.review["findings"][1:]:
            if finding["disposition"] != "reject":
                with self.subTest(finding=finding["id"]):
                    self.assertIn(finding["text"], mom)
        self.assertIn("Verify the duplicate Visitor ID fix. (PM review)", mom)
        self.assertIn("Owner: QA Engineer. Due date: 2026-12-02. Status: Open.", mom)
        self.assertIn("Impact: could affect visitor approval turnaround time.", mom)
        for excluded in ("Missed manual check-outs", revision, "F11", "## Open questions", "## Scope change requests", "Evidence:"):
            self.assertNotIn(excluded, mom)
        record = result["approval_record"]
        self.assertEqual(record["meeting"], self.review["meeting"])
        self.assertEqual(record["findings"], self.review["findings"])
        self.assertEqual(record["evidence_references"]["F12"], ["Meeting text line 10", "PM review addendum 1"])

    def test_optional_stakeholder_evidence_is_reference_only_and_revision_bound(self):
        previous = self.revision()
        self.review["include_evidence"] = True
        self.finalize(f"Approve review {previous}", "Explicit PM confirmation")
        mom = self.finalize(f"Approve review {self.revision()}")["draft_mom"]
        self.assertIn("Evidence: Meeting text line", mom)
        self.assertNotIn(self.review["findings"][0]["evidence"][0], mom)
        self.assertNotIn("typo", mom)

    def test_complete_core_metadata_when_unspecified(self):
        for meeting in ({}, {"attendees": []}):
            with self.subTest(meeting=meeting):
                self.review["meeting"] = meeting
                draft = self.finalize(f"Approve review {self.revision()}")["draft_mom"]
                for label in ("Title", "Date", "Type", "Phase", "Attendees"):
                    self.assertIn(f"**{label}:** Unspecified", draft)
                self.assertIn("**Project:** Practice Pilot", draft)
