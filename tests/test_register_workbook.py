import copy
import importlib.util
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins/pm-meeting-assistant"
sys.path.insert(0, str(PLUGIN / "shared"))

import project_context as context
import register_workbook as workbook

spec = importlib.util.spec_from_file_location(
    "workbook_review_gate", PLUGIN / "skills/draft-meeting-record/scripts/review_gate.py"
)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


class RegisterWorkbookTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.path = Path(self.tempdir.name) / "Harbor.xlsx"
        session = context.start("training")
        self.session, self.project_id = self.add_project(session, "Harbor")
        self.session, self.other_id = self.add_project(self.session, "Annex")
        source = "Lena owns the shelf count."
        review = {
            "project_name": "Harbor", "meeting_content": source, "findings": [],
            "register_base": context.register_context(self.session, self.project_id)["base"],
            "register_operations": [{
                "id": "U01", "register": "action", "operation": "create",
                "values": {"description": "=Count shelves _x000A_ 雪", "owner": "Lena",
                           "status": "Open", "due_date": "2026-12-04"},
                "evidence": [source], "disposition": "approve",
            }],
        }
        self.session = self.finalize(review)["session"]
        workbook.export_workbook(self.session, self.project_id, self.path)

    @staticmethod
    def add_project(session, name):
        sources = {"PM": name}
        changes = {"name": {"disposition": "add", "entry": {
            "state": "known", "value": name,
            "evidence": [{"source_id": "PM", "excerpt": name}],
        }}}
        proposal = context.propose(session, changes, sources, "quick")
        revision = context.review(session, proposal, sources)
        return context.approve(session, proposal, sources, f"Approve project context {revision}"), proposal["project_id"]

    def finalize(self, review):
        revision = gate.validate_review(review)
        return gate.finalize({"review": review, "confirmation": f"Approve review {revision}", "session": self.session})

    def edited_book(self, action_rows):
        snapshot = context.register_context(self.session, self.project_id)
        base = snapshot["base"]
        sheets = {
            title: [["id", "description", "owner", "status", *workbook.SCHEMA[kind][1]],
                    *(action_rows if kind == "action" else [])]
            for kind, title in workbook.SHEETS.items()
        }
        sheets[workbook.META] = [
            ["Field", "Value"], ["format_version", workbook.VERSION],
            *([key, base[key]] for key in ("project_id", "context_revision", "register_revision", "mode")),
        ]
        path = self.path.with_name("Edited.xlsx")
        workbook.write_xlsx(path, sheets)
        return path

    def test_roundtrip_retains_scope_history_and_literal_values(self):
        result = workbook.import_workbook(self.session, self.project_id, self.path)
        self.assertEqual(result["review"]["register_operations"], [])
        self.assertEqual(result["omitted_records"], {})
        sheets, _ = workbook.read_xlsx(self.path)
        action = sheets["Action Register"][1][1]
        self.assertEqual(action[1][0], "=Count shelves _x000A_ 雪")
        with workbook.ZipFile(self.path) as archive:
            self.assertIn(b"Lena owns the shelf count.", archive.read("xl/worksheets/sheet8.xml"))
            self.assertNotIn(b"<f>", archive.read("xl/worksheets/sheet1.xml"))
            self.assertNotIn(self.other_id.encode(), archive.read("xl/worksheets/sheet9.xml"))

    def test_edits_require_explicit_register_approval(self):
        edited = self.edited_book([
            ("ACT-001", "=Count shelves _x000A_ 雪", "Lena", "In Progress", "2026-12-09", ""),
            ("", "Pack computers", "", "Open", "", ""),
        ])
        unchanged = copy.deepcopy(self.session)
        review = workbook.import_workbook(self.session, self.project_id, edited)["review"]
        self.assertEqual(self.session, unchanged)
        first, second = review["register_operations"]
        self.assertEqual(first["values"], {"status": "In Progress", "due_date": "2026-12-09"})
        self.assertEqual(second["operation"], "create")
        with self.assertRaisesRegex(ValueError, "pending register operations"):
            self.finalize(review)
        first["disposition"] = "approve"
        second["disposition"] = "reject"
        result = self.finalize(review)
        self.assertNotIn("draft_mom", result)
        new_session = result["session"]
        new_book = new_session["registers"][self.project_id]
        self.assertEqual(list(new_book["action"]), ["ACT-001"])
        self.assertEqual(new_book["action"]["ACT-001"]["history"][-1]["previous"]["due_date"], "2026-12-04")
        self.assertEqual(new_session["registers"][self.other_id], self.session["registers"][self.other_id])
        with self.assertRaisesRegex(ValueError, "stale"):
            workbook.import_workbook(new_session, self.project_id, edited)

    def test_wrong_project_and_removed_rows(self):
        with self.assertRaisesRegex(ValueError, "another project"):
            workbook.import_workbook(self.session, self.other_id, self.path)
        edited = self.edited_book([])
        self.assertEqual(workbook.import_workbook(self.session, self.project_id, edited)["omitted_records"],
                         {"action": ["ACT-001"]})

    def test_existing_workbook_ids_and_extra_fields_survive_approval(self):
        path = self.path.with_name("Legacy.xlsx")
        workbook.write_xlsx(path, {"Actions": [
            ["Action ID", "Action Description", "Status", "Legacy Code"],
            ["LEGACY-47", "Verify truck route", "Open", "route-101"],
            ["ACT-125", "Validate dock", "Open", "dock-2"],
            ["", "Confirm driver briefing", "Open", ""],
        ]})
        review = workbook.import_workbook(self.session, self.project_id, path)["review"]
        self.assertEqual([item.get("import_id") for item in review["register_operations"]],
                         ["LEGACY-47", "ACT-125", None])
        for operation in review["register_operations"]:
            operation["disposition"] = "approve"
        self.session = self.finalize(review)["session"]
        records = self.session["registers"][self.project_id]["action"]
        self.assertEqual(list(records), ["ACT-001", "LEGACY-47", "ACT-125", "ACT-126"])
        self.assertEqual(records["LEGACY-47"]["extra_fields"], {"Legacy Code": "route-101"})
        exported = self.path.with_name("Updated.xlsx")
        workbook.export_workbook(self.session, self.project_id, exported)
        self.assertFalse(workbook.import_workbook(self.session, self.project_id, exported)["review"]["register_operations"])
        with self.assertRaisesRegex(ValueError, "Export a fresh bound workbook"):
            prohibited = self.path.with_name("Prohibited.xlsx")
            workbook.write_xlsx(prohibited, {"Actions": [["id", "description"], ["LEGACY-47", "Change imported record"]]})
            workbook.import_workbook(self.session, self.project_id, prohibited)


if __name__ == "__main__":
    unittest.main()
