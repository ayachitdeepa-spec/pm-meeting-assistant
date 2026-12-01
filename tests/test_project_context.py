import json
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins/pm-meeting-assistant"
CONTEXT = PLUGIN / "shared/project_context.py"
GATE = PLUGIN / "skills/draft-meeting-record/scripts/review_gate.py"
SCENARIO = (ROOT / "scenarios/project-onboarding.md").read_text(encoding="utf-8")


def change(source, excerpt, value, disposition="pending"):
    return {"disposition": disposition, "entry": {
        "state": "known", "value": value, "evidence": [{"source_id": source, "excerpt": excerpt}],
    }}


class ProjectContextTests(unittest.TestCase):
    def invoke(self, script, command, error=None, **payload):
        result = subprocess.run(
            [sys.executable, "-B", str(script), command],
            input=json.dumps(payload), capture_output=True, encoding="utf-8", check=False,
        )
        if error:
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, "")
            self.assertIn(error, result.stderr)
            return None
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def context(self, command, error=None, **payload):
        return self.invoke(CONTEXT, command, error, **payload)

    def start(self, mode="training"):
        return self.context("start", mode=mode)

    def propose(self, session, name, approach="quick", extra=None, sources=None):
        supplied = {**(sources or {}), "PM name": name}
        proposal = self.context("propose", session=session, approach=approach, sources=supplied, changes={
            "name": change("PM name", name, name), **(extra or {}),
        })
        return proposal, supplied

    def commit(self, session, proposal, sources):
        payload = dict(session=session, proposal=proposal, sources=sources)
        revision = self.context("review", **payload)["revision"]
        return self.context("approve", **payload, confirmation=f"Approve project context {revision}")

    def create(self, session, name):
        proposal, sources = self.propose(session, name)
        proposal["changes"]["name"]["disposition"] = "approve"
        return self.commit(session, proposal, sources), proposal["project_id"]

    def test_quick_setup_needs_only_approved_name_and_mode(self):
        self.context("start", "Choose live or training", mode="unknown")
        session = self.start()
        self.context("propose", "needs a name or alias", session=session, approach="quick", sources={},
                     changes={"phase": {"disposition": "pending", "entry": {"state": "missing"}}})
        session, project_id = self.create(session, "Practice Launch")
        project = session["projects"][project_id]
        self.assertEqual(project["mode"], "training")
        self.assertEqual(project["version"], 1)
        self.assertEqual(set(project["context"]), {"name"})

    def test_guided_setup_correction_addition_and_skipped_dates(self):
        session = self.start()
        sources = {
            "Guided PM": "Morgan Example",
            "Guided phase": "Preparation",
            "Correction": "Avery Example",
            "Addition": "Rehearsal Lead",
        }
        proposal, sources = self.propose(session, "Practice Field Trial", "guided", {
            "project_manager": change("Guided PM", "Morgan Example", "Morgan Example"),
            "phase": change("Guided phase", "Preparation", "Preparation"),
        }, sources)
        original = self.context("review", session=session, proposal=proposal, sources=sources)["revision"]
        proposal["changes"].update({
            "name": change("PM name", "Practice Field Trial", "Practice Field Trial", "approve"),
            "project_manager": change("Correction", "Avery Example", "Avery Example", "modify"),
            "phase": change("Guided phase", "Preparation", "Preparation", "approve"),
            "team": change("Addition", "Rehearsal Lead", [{"role": "Rehearsal Lead"}], "add"),
        })
        self.context("approve", "current revision", session=session, proposal=proposal, sources=sources,
                     confirmation=f"Approve project context {original}")
        session = self.commit(session, proposal, sources)
        context = session["projects"][proposal["project_id"]]["context"]
        self.assertEqual(context["project_manager"]["value"], "Avery Example")
        self.assertEqual(context["team"]["value"], [{"role": "Rehearsal Lead"}])
        self.assertNotIn("planned_start", context)

    def test_document_review_cites_sources_and_does_not_export_conflicts(self):
        session = self.start()
        brief_a = next(line for line in SCENARIO.splitlines() if line.startswith("**Brief A"))
        brief_b = next(line for line in SCENARIO.splitlines() if line.startswith("**Brief B"))
        proposal, sources = self.propose(session, "Practice Devices", "document", {
            "scope": change("Brief A", "covers a rehearsal with two test tablets", "Rehearsal with two test tablets", "approve"),
            "planned_start": {"disposition": "approve", "entry": {
                "state": "conflict", "alternatives": ["15 December 2026", "17 December 2026"], "evidence": [
                    {"source_id": "Brief A", "excerpt": "15 December 2026"},
                    {"source_id": "Brief B", "excerpt": "17 December 2026"},
                ],
            }},
            "planned_end": {"disposition": "approve", "entry": {"state": "missing"}},
        }, {"Brief A": brief_a, "Brief B": brief_b})
        proposal["changes"]["name"]["disposition"] = "approve"
        self.context("review", "cited supplied source", session=session, proposal=proposal, sources={
            **sources, "Brief B": "No date here.",
        })
        session = self.commit(session, proposal, sources)
        project_id = proposal["project_id"]
        selected = self.context("select", session=session, project_id=project_id)
        result = self.context("meeting-context", session=selected, project_id=project_id)
        self.assertEqual(result["context"], {"scope": "Rehearsal with two test tablets"})
        self.assertEqual(len(selected["projects"][project_id]["context"]["planned_start"]["evidence"]), 2)

    def test_pending_and_rejected_context_are_unavailable_to_meetings(self):
        session = self.start()
        proposal, sources = self.propose(session, "Practice Trial", extra={
            "scope": change("Optional", "Use real devices", "Use real devices"),
        }, sources={"Optional": "Use real devices"})
        project_id = proposal["project_id"]
        self.context("select", "approved active", session=session, project_id=project_id)
        revision = self.context("review", session=session, proposal=proposal, sources=sources)["revision"]
        self.context("approve", "Explicit PM", session=session, proposal=proposal, sources=sources,
                     confirmation="Sounds good")
        self.context("approve", "pending field", session=session, proposal=proposal, sources=sources,
                     confirmation=f"Approve project context {revision}")
        proposal["changes"]["name"]["disposition"] = "approve"
        proposal["changes"]["scope"]["disposition"] = "reject"
        session = self.commit(session, proposal, sources)
        session = self.context("select", session=session, project_id=project_id)
        self.assertEqual(self.context("meeting-context", session=session, project_id=project_id)["context"], {})

    def test_selection_isolates_independent_projects_with_the_same_alias(self):
        session, first = self.create(self.start(), "Practice Launch")
        session, second = self.create(session, "Practice Launch")
        self.assertNotEqual(first, second)
        session = self.context("select", session=session, project_id=first)
        self.context("meeting-context", "Select this project explicitly", session=session, project_id=second)
        session = self.context("select", session=session, project_id=second)
        self.assertEqual(self.context("meeting-context", session=session, project_id=second)["project_id"], second)

    def test_edits_are_versioned_and_archive_clears_selection(self):
        session, project_id = self.create(self.start(), "Practice Launch")
        session = self.context("select", session=session, project_id=project_id)
        sources = {"PM edit": "Preparation"}
        proposal = self.context("propose", session=session, project_id=project_id, approach="guided", sources=sources,
                                changes={"phase": change("PM edit", "Preparation", "Preparation", "approve")})
        session = self.commit(session, proposal, sources)
        self.assertEqual(session["projects"][project_id]["version"], 2)
        self.context("review", "changed since", session=session, proposal=proposal, sources=sources)
        archive = self.context("propose", session=session, project_id=project_id, approach="quick",
                               sources={}, changes={}, archive=True)
        session = self.commit(session, archive, {})
        self.assertIsNone(session["selected_project_id"])
        self.assertEqual(session["projects"][project_id]["status"], "archived")
        self.context("select", "approved active", session=session, project_id=project_id)

    def test_training_and_live_sessions_reject_cross_mode_proposals_and_projects(self):
        live, live_id = self.create(self.start("live"), "Practice Devices")
        training, training_id = self.create(self.start(), "Practice Devices")
        proposal, sources = self.propose(training, "Practice Annex")
        self.context("review", "different session or mode", session=live, proposal=proposal, sources=sources)
        self.context("select", "approved active", session=live, project_id=training_id)
        mixed = {**live, "projects": {**live["projects"], training_id: training["projects"][training_id]}}
        self.context("select", "does not belong", session=mixed, project_id=live_id)

    def test_approved_context_handoff_and_quick_meeting_both_use_existing_gate(self):
        session = self.start()
        proposal, sources = self.propose(session, "Practice Devices", "guided", {
            "phase": change("Brief", "Preparation", "Preparation", "approve"),
            "team": change("Brief", "Device Lead", [{"role": "Device Lead"}], "approve"),
        }, {"Brief": "Phase: Preparation. Role: Device Lead."})
        proposal["changes"]["name"]["disposition"] = "approve"
        session = self.commit(session, proposal, sources)
        project_id = proposal["project_id"]
        session = self.context("select", session=session, project_id=project_id)
        context = self.context("meeting-context", session=session, project_id=project_id)
        self.assertEqual(context["context"]["team"], [{"role": "Device Lead"}])
        notes = "The team requested a backup tablet. No owner was confirmed."
        for name, metadata in (
            (context["project_name"], {"phase": context["context"]["phase"]}), ("Quick Demo", {}),
        ):
            review = dict(project_name=name, meeting=metadata, meeting_content=notes, findings=[{
                "id": "F01", "type": "action", "text": "Arrange a backup tablet.",
                "evidence": [notes], "disposition": "approve",
            }])
            revision = self.invoke(GATE, "review", **review)["revision"]
            result = self.invoke(GATE, "finalize", review=review, confirmation=f"Approve review {revision}")
            self.assertIn(name, result["draft_mom"])
            self.assertIn("Owner: Unspecified", result["draft_mom"])
            self.assertNotIn("Device Lead", result["draft_mom"])
        self.assertEqual(self.context("meeting-context", session=session, project_id=project_id), context)

    def test_approval_selects_first_project_preserves_selection_and_reselects_when_empty(self):
        session, first = self.create(self.start(), "Practice One")
        self.assertEqual(session["selected_project_id"], first)
        session, second = self.create(session, "Practice Two")
        self.assertEqual(session["selected_project_id"], first)
        self.context("meeting-context", "Select this project explicitly", session=session, project_id=second)
        archive = self.context("propose", session=session, project_id=first, approach="quick",
                               sources={}, changes={}, archive=True)
        session = self.commit(session, archive, {})
        self.assertIsNone(session["selected_project_id"])
        session, third = self.create(session, "Practice Three")
        self.assertEqual(session["selected_project_id"], third)

    def test_sow_traceability_conflict_and_selective_enrichment(self):
        session, project_id = self.create(self.start(), "Practice Supply")
        sources = {"SOW § Integration": "Integrate with existing payroll.",
                   "Draft § Delivery": "Add mobile delivery.",
                   "SOW § Approvals": "Obtain board approval.",
                   "Draft § Approvals": "Obtain sponsor approval."}
        scope = change("SOW § Integration", sources["SOW § Integration"], sources["SOW § Integration"], "add")
        scope["entry"]["evidence"][0].update(document_name="Practice SOW", document_version="1.0",
                                             section="Integration", page="3")
        proposal = self.context("propose", session=session, project_id=project_id, approach="document",
                                sources=sources, changes={"scope": scope})
        session = self.commit(session, proposal, sources)

        replacement = change("Draft § Delivery", "Add mobile delivery.", "Add mobile delivery.", "reject")
        replacement["entry"]["evidence"][0].update(document_name="Practice Draft", draft_status="Draft")
        governance = {
            "disposition": "approve",
            "entry": {
                "state": "conflict", "alternatives": ["Board approval", "Sponsor approval"],
                "evidence": [
                    {"source_id": key, "document_name": name, "section": "Approvals", "excerpt": sources[key]}
                    for key, name in (("SOW § Approvals", "Practice SOW"), ("Draft § Approvals", "Practice Draft"))
                ],
            },
        }
        enrichment = self.context("propose", session=session, project_id=project_id, approach="document",
                                  sources=sources, changes={"scope": replacement, "governance": governance})
        approved = self.commit(session, enrichment, sources)
        self.assertEqual(approved["projects"][project_id]["version"], 3)
        self.assertEqual(approved["selected_project_id"], project_id)
        self.assertEqual(approved["projects"][project_id]["context"]["governance"], governance["entry"])
        handoff = self.context("meeting-context", session=approved, project_id=project_id)
        self.assertEqual(handoff["context"], {"scope": sources["SOW § Integration"]})
        self.assertEqual(handoff["document_sources"]["scope"], scope["entry"]["evidence"])

    def test_contextual_insights_use_the_same_review_gate(self):
        cases = [
            ("milestone", "milestones", "Requirements sign-off on 18 December.",
             "Finance reviewers will be unavailable on 18 December.",
             "Finance reviewer absence overlaps requirements sign-off.", "Sign-off may need to be rescheduled."),
            ("risk", "risks", "Migration risk includes invalid legacy records.",
             "The team found invalid dates in legacy records.",
             "The invalid dates are relevant to the recorded migration risk.", None),
            ("scope", "exclusions", "Mobile apps excluded from the pilot.",
             "The sponsor requested a mobile app for the pilot.",
             "The mobile request conflicts with an approved exclusion.", None),
            ("scope", "scope", "Integrate with existing payroll.",
             "The team proposed replacing payroll.",
             "Payroll replacement would depart from the approved integration scope.", None),
            ("constraint", "constraints", "Production downtime limited to two hours.",
             "The cutover estimate includes four hours of production downtime.",
             "The estimate exceeds the approved downtime limit.", None),
            ("approval", "governance", "Change board approval required for scope changes.",
             "The team proposed adding a second region.",
             "Adding a second region would require change board approval.", None),
        ]
        changes = {field: change(field, source, source if field == "scope" else [source], "approve")
                   for _, field, source, *_ in cases}
        changes["scope"]["entry"]["evidence"][0].update(document_name="Practice SOW", section="Interfaces")
        session = self.start()
        proposal, sources = self.propose(session, "Practice Delivery", "guided", changes,
                                         {field: source for _, field, source, *_ in cases})
        proposal["changes"]["name"]["disposition"] = "approve"
        session = self.commit(session, proposal, sources)
        project_id = proposal["project_id"]
        context = self.context("meeting-context", session=session, project_id=project_id)
        review = dict(project_name=context["project_name"], project_context=context,
                      meeting_content="\n".join(case[3] for case in cases), findings=[])
        for index, (category, field, source, notes, assessment, impact) in enumerate(cases, 1):
            insight = dict(id=f"F{index:02}", type="contextual_insight", text=assessment, evidence=[notes],
                           disposition="pending", category=category,
                           context_references=[dict(field=field, excerpt=source)])
            if impact:
                insight["potential_impact"] = impact
            review["findings"].append(insight)
        pending = self.invoke(GATE, "review", **review)
        self.assertEqual(pending["summary"], {})
        self.assertEqual(len(pending["contextual_insights"]), len(cases))
        self.invoke(GATE, "finalize", "Resolve all pending", review=review,
                    confirmation=f"Approve review {pending['revision']}")
        context_ref = review["findings"][0]["context_references"][0]
        context_ref["excerpt"] = "An invented milestone"
        self.invoke(GATE, "review", "context excerpt must occur", **review)
        context_ref["excerpt"] = cases[0][2]
        for insight in review["findings"]:
            insight["disposition"] = "approve"
        self.assertNotEqual(self.invoke(GATE, "review", **review)["revision"], pending["revision"])
        review["findings"][1].update(disposition="modify", text="Invalid legacy dates may affect migration readiness.")
        review["findings"][2]["disposition"] = "reject"
        revision = self.invoke(GATE, "review", **review)["revision"]
        self.invoke(GATE, "finalize", "current review revision", review=review,
                    confirmation=f"Approve review {pending['revision']}")
        result = self.invoke(GATE, "finalize", review=review, confirmation=f"Approve review {revision}")
        draft = result["draft_mom"]
        for heading in ("Milestones", "Risks", "Scope", "Project constraints", "Governance and approvals"):
            self.assertIn(f"## {heading}\n", draft)
        self.assertEqual(draft.count("**Assessment:**"), 5)
        self.assertIn(cases[0][-1], draft)
        self.assertIn(review["findings"][1]["text"], draft)
        self.assertNotIn(cases[1][4], draft)
        self.assertNotIn(cases[2][4], draft)
        self.assertEqual(result["approval_record"]["included_finding_ids"], ["F01", "F02", "F04", "F05", "F06"])
        self.assertEqual(result["approval_record"]["project_context"]["document_sources"],
                         context["document_sources"])
        self.assertNotIn("Practice SOW", draft)
        self.assertEqual(self.context("meeting-context", session=session, project_id=project_id), context)

    def test_onboarding_instructions_reuse_explicit_mode_and_require_context_approval(self):
        skill = (PLUGIN / "skills/project-onboarding/SKILL.md").read_text(encoding="utf-8")
        workflow = (PLUGIN / "skills/project-onboarding/references/session-workflow.md").read_text(encoding="utf-8")
        self.assertIn("Ask for the mode only if it is missing or ambiguous", skill)
        self.assertIn("Approve project context <revision>", workflow)
        self.assertNotIn("Ask the PM to confirm the project mode directly", workflow)
