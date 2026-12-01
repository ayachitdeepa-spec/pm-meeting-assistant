import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile


SCRIPTS = Path(__file__).resolve().parents[1] / "plugins/pm-meeting-assistant/skills/draft-meeting-record/scripts"
NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


class WordExportTests(unittest.TestCase):
    def invoke(self, arguments, payload, expected=0):
        result = subprocess.run(
            [sys.executable, "-B", *arguments], input=json.dumps(payload),
            capture_output=True, encoding="utf-8",
        )
        self.assertEqual(result.returncode, expected, result.stderr)
        return result

    def approved_result(self):
        action = "Lena will finish the inventory by 4 December 2026."
        risk = "The loading dock may be late."
        rejected = "Use an unapproved supplier."
        review = {
            "project_name": "Harbor Library Move",
            "meeting_content": "\n".join([action, risk, rejected]),
            "meeting": {"date": "2026-12-01"},
            "findings": [
                {"id": "F01", "type": "action", "text": "Finish the inventory.",
                 "owner": "Lena", "due": "4 December 2026", "due_date": "2026-12-04",
                 "due_date_basis": "explicit", "disposition": "approve", "evidence": [action]},
                {"id": "F02", "type": "risk", "text": risk,
                 "disposition": "approve", "evidence": [risk]},
                {"id": "F03", "type": "action", "text": rejected,
                 "disposition": "reject", "evidence": [rejected]},
            ],
        }
        gate = str(SCRIPTS / "review_gate.py")
        revision = json.loads(self.invoke([gate, "review"], review).stdout)["revision"]
        return json.loads(self.invoke([gate, "finalize"], {
            "review": review, "confirmation": f"Approve review {revision}",
        }).stdout)

    def test_word_export_has_editable_tables_and_only_approved_content(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "Minutes.docx"
            export = [str(SCRIPTS / "export_word.py"), str(destination)]
            approved = self.approved_result()
            self.assertEqual(json.loads(self.invoke(export, approved).stdout)["status"], "created")
            with ZipFile(destination) as archive:
                doc = ElementTree.fromstring(archive.read("word/document.xml"))
            tables = doc.findall(".//w:tbl", NS)
            self.assertEqual(len(tables), 2)
            action = " ".join(node.text for node in tables[0].findall(".//w:t", NS))
            risk = " ".join(node.text for node in tables[1].findall(".//w:t", NS))
            self.assertIn("Due date: 2026-12-04", action)
            self.assertIn("The loading dock may be late.", risk)
            all_text = " ".join(node.text for node in doc.findall(".//w:t", NS))
            self.assertNotIn("unapproved supplier", all_text)
            self.assertNotIn(approved["approval_record"]["review_revision"], all_text)
            before = destination.read_bytes()
            self.assertEqual(json.loads(self.invoke(export, approved).stdout)["status"], "reused")
            self.assertEqual(destination.read_bytes(), before)
            destination.write_bytes(b"existing content")
            self.invoke(export, approved, expected=1)
            self.assertEqual(destination.read_bytes(), b"existing content")

    def test_changed_text_or_missing_approval_cannot_write_docx(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "Minutes.docx"
            export = [str(SCRIPTS / "export_word.py"), str(destination)]
            approved = self.approved_result()
            for result in ({}, {**approved, "draft_mom": approved["draft_mom"] + "Extra text\n"}):
                self.invoke(export, result, expected=1)
                self.assertFalse(destination.exists())
