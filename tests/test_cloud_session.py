"""Synthetic native Page boundary. This does not call a provider."""
import hashlib
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from tempfile import TemporaryDirectory
from copy import deepcopy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugins/pm-meeting-assistant/shared"))
import cloud_session
import external_actions
import export_word
import project_context
import review_gate
import export_word
import external_actions
import register_workbook


class CloudSessionTests(unittest.TestCase):
    page_id = "page_training_fixture"
    project_name = "Harbor Library Move"

    def native_page(self, token):
        return {
            "metadata": {"page_id": self.page_id, "drive_scope": "personal", "stream_kind": "content"},
            "content": {"page_id": self.page_id, "blocks": [{
                "id": "mock-block", "kind": "markdown",
                "hash": hashlib.sha256(token.encode()).hexdigest(), "markdown": token,
            }]},
        }

    def patch(self, page, plan):
        block = page["content"]["blocks"][0]
        patch, = plan["args"]["changes"]
        if block["hash"] != patch["expected_hash"]:
            raise ValueError("Native stale block guard.")
        replacement, = patch["replacements"]
        self.assertEqual(block["markdown"], replacement["old"])
        updated = self.native_page(replacement["new"])
        updated["metadata"].update(page["metadata"])
        return updated

    def context_proposal(self, session, name):
        sources = {"PM": name}
        changes = {"name": {"disposition": "approve", "entry": {
            "state": "known", "value": name, "evidence": [{"source_id": "PM", "excerpt": name}],
        }}}
        proposal = project_context.propose(session, changes, sources, "quick")
        revision = project_context.review(session, proposal, sources)
        return {"proposal": proposal, "sources": sources, "confirmation": f"Approve project context {revision}"}

    def test_three_meetings_restore_and_guarded_commits(self):
        start = project_context.start("training")
        create = cloud_session.create(start, cloud_session.prepare_create(start)["confirmation"])
        self.assertEqual(create["args"]["idempotency_key"], "pma-session-" + start["session_id"])
        page = self.native_page(create["args"]["initial_blocks"][0])
        self.assertEqual(cloud_session.read(self.page_id, page, create["expected_state"])["session"], start)

        onboarding = self.context_proposal(start, self.project_name)
        plan = cloud_session.plan(self.page_id, page, "approve-context", onboarding)
        competing = cloud_session.plan(self.page_id, page, "approve-context",
                                       self.context_proposal(start, "Concurrent Library"))
        page = self.patch(page, plan)
        with self.assertRaisesRegex(ValueError, "stale block"):
            self.patch(page, competing)
        project_id = onboarding["proposal"]["project_id"]
        project = cloud_session.read(self.page_id, page)["session"]["projects"][project_id]
        for day, values, note, operation in [
            ("2026-12-01", {"description": "Complete shelf inventory.", "due_date": "2026-12-04",
                            "owner": "Lena", "status": "Open"},
             "Lena agreed to complete the shelf inventory by 4 December 2026. The inventory action is Open.", "create"),
            ("2026-12-07", {"due_date": "2026-12-09", "status": "In Progress"},
             "Lena reported that the shelf inventory is In Progress. The due date moved to 9 December 2026.", "update"),
            ("2026-12-11", {"status": "Completed"},
             "Lena confirmed the shelf inventory is Completed.", "update"),
        ]:
            restored = cloud_session.read(self.page_id, deepcopy(page), expected_mode="training")["session"]
            base = project_context.register_context(restored, project_id, day)
            op = {"id": "U01", "register": "action", "operation": operation,
                  "values": values, "evidence": [note], "disposition": "approve"}
            if operation == "update":
                op["record_id"] = "ACT-001"
            review = {"project_name": self.project_name, "meeting_content": note, "meeting": {"date": day},
                      "findings": [{"id": "F01", "type": "summary", "text": note,
                                    "evidence": [note], "disposition": "approve"}],
                      "register_base": base["base"], "register_operations": [op]}
            payload = {"review": review, "confirmation": f"Approve review {review_gate.validate_review(review)}"}
            plan = cloud_session.plan(self.page_id, page, "finalize-review", payload)
            page = self.patch(page, plan)
            cloud_session.read(self.page_id, page, plan["expected_state"])
            with self.assertRaisesRegex(ValueError, "already recorded"):
                cloud_session.plan(self.page_id, page, "finalize-review", payload)
        end = cloud_session.read(self.page_id, page)["session"]
        self.assertEqual(end["projects"][project_id], project)
        action = end["registers"][project_id]["action"]["ACT-001"]
        self.assertEqual(action["status"], "Completed")
        self.assertEqual(action["history"][1]["previous"]["due_date"], "2026-12-04")
        self.assertEqual(action["due_date"], "2026-12-09")
        self.verify_delivery(plan["result_after_verification"], page, end, project_id, project)

    def verify_delivery(self, finalized, page, session, project_id, project):
        scope = {"project_id": project_id, "mode": "training",
                 "context_revision": project["revision"],
                 "source_revision": finalized["approval_record"]["review_revision"]}
        target = {"cloud_id": "training.example.invalid", "project_key": "LIB"}
        self.assertEqual(external_actions.jira_read(target)["args"]["jql"], 'project = "LIB"')

        def commit(operation, payload):
            nonlocal page
            planned = cloud_session.plan(self.page_id, page, operation, payload)
            page = self.patch(page, planned)
            cloud_session.read(self.page_id, deepcopy(page), planned["expected_state"])
            return planned["result_after_verification"]

        def reserve(plan, preflight):
            return commit("begin-external", {"plan": plan, "preflight": preflight,
                                             "confirmation": external_actions.review(plan)["confirmation"]})

        def receipt(action_id, receipt):
            return commit("record-external", {"project_id": project_id, "action_id": action_id, "receipt": receipt})

        create = {"kind": "jira_create", "scope": scope, "source_id": "ACT-001",
                  "target": target, "issue_type": "Task", "fields": {"summary": "Shelf inventory"}}
        lookup = external_actions.duplicate_check(create)["args"]
        preflight = {"duplicate_lookup": lookup, "matches": [], "complete": True}
        opened = reserve(create, preflight)
        self.assertEqual(opened["dispatch"]["mode"], "simulate")
        marker, = opened["dispatch"]["args"]["labels"]
        created = receipt(opened["action_id"],
                          {"mode": "simulate", "status": "confirmed", "id": "LIB-1", "marker": marker})
        with self.assertRaisesRegex(ValueError, "already reserved"):
            reserve(create, preflight)
        update = {"kind": "jira_update", "scope": scope, "source_id": "ACT-001", "target": target,
                  "issue_key": created["receipt_id"], "expected": {"summary": "Shelf inventory"},
                  "fields": {"summary": "Shelf inventory completed"}}
        edited = reserve(update, {"target": target, "issue_key": "LIB-1", "current": update["expected"]})
        self.assertEqual(edited["dispatch"]["mode"], "simulate")
        updated = receipt(edited["action_id"], {"mode": "simulate", "status": "confirmed", "id": "LIB-1",
                                               "actual": update["fields"]})
        self.assertEqual(updated["receipt_id"], "LIB-1")
        with TemporaryDirectory() as directory:
            workbook = Path(directory) / "Registers.xlsx"
            register_workbook.export_workbook(session, project_id, workbook)
            imported = register_workbook.import_workbook(session, project_id, workbook)
            self.assertEqual(imported["review"]["register_operations"], [])
            word = export_word.export(finalized, Path(directory) / "Approved.docx")
            email = {"kind": "gmail_send", "scope": scope, "source_id": scope["source_revision"],
                     "sender": "pm@example.invalid", "to": ["lena@example.invalid"], "subject": "Meeting minutes",
                     "body": "The approved minutes are attached.",
                     "attachment": {"path": word["path"], "sha256": word["docx_sha256"]}}
            send = reserve(email, {"sender": email["sender"]})
            self.assertEqual(send["dispatch"]["mode"], "simulate")
            self.assertEqual(send["dispatch"]["args"]["attachment_files"], [word["path"]])
            sent = receipt(send["action_id"], {"mode": "simulate", "status": "confirmed", "id": "synthetic-message-1"})
            self.assertEqual(sent["receipt_id"], "synthetic-message-1")

    def test_connector_reservations_and_receipts_survive_page_restore(self):
        self.connector_lifecycle("training")

    def test_personal_live_storage_and_native_dispatch_lifecycle(self):
        self.connector_lifecycle("live")

    def connector_lifecycle(self, mode):
        start = project_context.start(mode)
        page = self.native_page(cloud_session.encode(start))
        extra = {}
        dispatch_mode = "simulate"
        if mode == "live":
            dispatch_mode = "native"
            page["metadata"].update(access={"can_write": True}, current_sequence=0, projection_through_sequence=0)
            page["content"].update(blocks=[])
            extra = {"sharing": {"page_id": self.page_id, "scope": "page_owner", "owner_only": True}}
            request = dict(session=start, page_id=self.page_id, page=page,
                           policy_reference="Synthetic acceptance only until acceptance ends", **extra)
            preview = cloud_session.initialize_live(**request)
            init = cloud_session.initialize_live(**request, confirmation=preview["confirmation"])
            block = self.native_page(init["args"]["operations"][0]["markdown"])["content"]["blocks"]
            page["content"]["blocks"] = block
            with self.assertRaisesRegex(ValueError, "latest sharing settings"):
                cloud_session.read(self.page_id, page)
            with self.assertRaisesRegex(ValueError, "owner-only"):
                cloud_session.read(self.page_id, page, sharing={**extra["sharing"], "owner_only": False})
        def plan(page, operation, payload):
            return cloud_session.plan(self.page_id, page, operation, payload, **extra)
        def read(page, *args):
            return cloud_session.read(self.page_id, page, *args, **extra)
        onboarding = self.context_proposal(start, self.project_name)
        page = self.patch(page, plan(page, "approve-context", onboarding))
        project_id = onboarding["proposal"]["project_id"]
        restored = read(page)["session"]
        project = restored["projects"][project_id]
        base = project_context.register_context(restored, project_id)
        note = "Lena agreed to complete the shelf inventory."
        review = {
            "project_name": self.project_name, "meeting_content": note,
            "meeting": {"title": "Library move", "date": "2026-12-01"},
            "findings": [{"id": "F01", "type": "summary", "text": note, "evidence": [note],
                          "disposition": "approve"}],
            "register_base": base["base"],
            "register_operations": [{"id": "U01", "operation": "create", "register": "action",
                                     "values": {"description": "Complete inventory"}, "evidence": [note],
                                     "disposition": "approve"}],
        }
        revision = review_gate.validate_review(review)
        approved = plan(page, "finalize-review",
                                     {"review": review, "confirmation": f"Approve review {revision}"})
        page = self.patch(page, approved)
        scope = {"project_id": project_id, "mode": mode, "context_revision": project["revision"],
                 "source_revision": revision}
        target = {"cloud_id": "training.example.invalid", "project_key": "LIB"}
        jira = {"kind": "jira_create", "scope": scope, "source_id": "ACT-001", "target": target,
                "issue_type": "Task", "fields": {"summary": "Complete inventory"}}

        for item in (jira, {**jira, "kind": "jira_update", "issue_key": "LIB-42",
                            "fields": {"summary": "Inventory confirmed"}, "expected": jira["fields"]}):
            if item["kind"] == "jira_create":
                preflight = {"duplicate_lookup": external_actions.duplicate_check(item)["args"],
                             "matches": [], "complete": True}
            else:
                del item["issue_type"]
                preflight = {"target": target, "issue_key": "LIB-42", "current": item["expected"], "exclusive_write_window": True}
            args = {"plan": item, "preflight": preflight,
                    "confirmation": external_actions.review(item)["confirmation"]}
            stale = {**item, "scope": {**scope, "source_revision": "0" * 64}}
            with self.assertRaisesRegex(ValueError, "source revision is not approved"):
                plan(page, "begin-external",
                                   {**args, "plan": stale, "confirmation": external_actions.review(stale)["confirmation"]})
            reservation = plan(page, "begin-external", args)
            page = self.patch(page, reservation)
            read(page, reservation["expected_state"])
            effect = reservation["result_after_verification"]
            self.assertEqual(effect["dispatch"]["mode"], dispatch_mode)
            receipt = {"mode": dispatch_mode, "status": "confirmed", "id": "LIB-42"}
            if item["kind"] == "jira_create":
                receipt["marker"], = effect["dispatch"]["args"]["labels"]
            else:
                receipt["actual"] = item["fields"]
            saved = plan(page, "record-external", {
                "project_id": project_id, "action_id": effect["action_id"], "receipt": receipt})
            page = self.patch(page, saved)
            with self.assertRaisesRegex(ValueError, "already reserved"):
                plan(page, "begin-external", args)

        with TemporaryDirectory() as directory:
            art = export_word.export(approved["result_after_verification"], Path(directory) / "Approved.docx")
            email = {"kind": "gmail_send", "scope": scope, "source_id": revision,
                     "sender": "pm@example.invalid", "to": ["lena@example.invalid"],
                     "subject": "Synthetic minutes", "body": "Approved minutes attached.",
                     "attachment": {"path": art["path"], "sha256": art["docx_sha256"]}}
            args = {"plan": email, "preflight": {"sender": email["sender"]},
                    "confirmation": external_actions.review(email)["confirmation"]}
            fake = {**email, "attachment": {**email["attachment"], "sha256": "f" * 64}}
            with self.assertRaisesRegex(ValueError, "differs from the exact approved export"):
                plan(page, "begin-external",
                                   {**args, "plan": fake, "confirmation": external_actions.review(fake)["confirmation"]})
            reservation = plan(page, "begin-external", args)
            self.assertEqual(reservation["result_after_verification"]["dispatch"]["mode"], dispatch_mode)
            page = self.patch(page, reservation)
            saved = plan(page, "record-external", {
                "project_id": project_id, "action_id": reservation["result_after_verification"]["action_id"],
                "receipt": {"mode": dispatch_mode, "status": "confirmed", "id": "simulated-message"}})
            page = self.patch(page, saved)
        session = read(page, saved["expected_state"])["session"]
        self.assertEqual(len(session["external_actions"][project_id]), 3)
        self.assertEqual(session["projects"][project_id], project)

    def test_live_storage_requires_an_approved_owner_only_workspace_page(self):
        session = project_context.start("live")
        page = self.native_page(cloud_session.encode(session))
        page["metadata"].update(drive_scope="workspace_private", owner_workspace_id="fixture-workspace",
                                access={"can_write": True})
        page["content"].update(through_sequence=2, blocks=[])
        sharing = {"page_id": self.page_id, "scope": "page_owner", "owner_only": True}
        request = dict(session=session, page_id=self.page_id, page=page, workspace_id="fixture-workspace",
                       policy_reference="PMO-approved project record rules", sharing=sharing)
        preview = cloud_session.initialize_live(**request)
        with self.assertRaisesRegex(ValueError, "exact destination"):
            cloud_session.initialize_live(**request, confirmation="yes")
        plan = cloud_session.initialize_live(**request, confirmation=preview["confirmation"])
        self.assertEqual(plan["args"]["base_sequence"], 2)
        token = plan["args"]["operations"][0]["markdown"]
        page["content"]["blocks"] = self.native_page(token)["content"]["blocks"]
        restored = cloud_session.read(self.page_id, page, plan["expected_state"], "live",
                                      "fixture-workspace", sharing)
        self.assertEqual(restored["session"]["cloud_location"]["page_id"], self.page_id)
        with self.assertRaisesRegex(ValueError, "approved live workspace"):
            cloud_session.read(self.page_id, page, workspace_id="different-workspace", sharing=sharing)
        with self.assertRaisesRegex(ValueError, "owner-only"):
            cloud_session.read(self.page_id, page, workspace_id="fixture-workspace",
                               sharing={**sharing, "owner_only": False})
        with self.assertRaisesRegex(ValueError, "fresh, empty Page"):
            cloud_session.initialize_live(**request)

    def test_reject_wrong_page_shared_destination_and_tampered_state(self):
        start = project_context.start("training")
        token = cloud_session.encode(start)
        page = self.native_page(token)
        with self.assertRaisesRegex(ValueError, "intended private Page"):
            cloud_session.read("page_other", page)
        page["metadata"]["drive_scope"] = "space"
        with self.assertRaisesRegex(ValueError, "intended private Page"):
            cloud_session.read(self.page_id, page)
        page = self.native_page(token.replace(token.split(":")[1], "0" * 64))
        with self.assertRaisesRegex(ValueError, "checksum"):
            cloud_session.read(self.page_id, page)
        with self.assertRaisesRegex(ValueError, "Explicit confirmation"):
            cloud_session.create(start, "yes")
        live = project_context.start("live")
        with self.assertRaisesRegex(ValueError, "data-handling"):
            cloud_session.create(live, cloud_session.prepare_create(live)["confirmation"])


if __name__ == "__main__":
    unittest.main()
