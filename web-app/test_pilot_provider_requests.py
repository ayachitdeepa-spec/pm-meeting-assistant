from base64 import urlsafe_b64decode
from email import message_from_bytes, policy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pilot_provider_requests import gmail_request, jira_request


class PilotProviderRequestTests(unittest.TestCase):
    def test_jira_create_and_edit_keep_approved_fields(self):
        args = {"cloudId": "35273b54-3f06-40d2-880f-dd28cf8daafa", "projectKey": "TEST", "issueType": "Task", "summary": "Inventory",
                "labels": ["pma-marker"], "description": "Approved note", "assignee": "tester"}
        result = jira_request({"connector": "createJiraIssue", "args": args})
        fields = result["json"]["fields"]
        self.assertEqual(fields["project"], {"key": "TEST"})
        self.assertEqual(fields["labels"], ["pma-marker"])
        self.assertEqual(fields["assignee"], {"accountId": "tester"})
        self.assertEqual(fields["description"]["content"][0]["content"][0]["text"], "Approved note")
        edit = jira_request({"connector": "editJiraIssue", "args": {
            "cloudId": "35273b54-3f06-40d2-880f-dd28cf8daafa", "issueIdOrKey": "TEST-1", "fields": {"summary": "Approved update"}}})
        self.assertEqual(edit["method"], "PUT")
        self.assertTrue(edit["url"].endswith("/issue/TEST-1"))
        self.assertEqual(edit["json"], {"fields": {"summary": "Approved update"}})

    def test_gmail_raw_mime_preserves_attachment_and_recipients(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Approved.docx"
            approved = b"synthetic fixture bytes"
            path.write_bytes(approved)
            dispatch = {"connector": "send_email", "args": {
                "from_address": "tester@example.invalid", "to": "inbox@example.invalid",
                "bcc": "audit@example.invalid", "subject": "Pilot Word minutes",
                "payload": {"body": {"content": "Approved minutes attached."}},
                "attachment_files": [str(path)],
            }}
            digest = sha256(approved).hexdigest()
            packed = gmail_request(dispatch, digest)
            msg = message_from_bytes(urlsafe_b64decode(packed["json"]["raw"]), policy=policy.default)
            attachment, = msg.iter_attachments()
            self.assertEqual(attachment.get_filename(), "Approved.docx")
            self.assertEqual(attachment.get_payload(decode=True), approved)
            self.assertEqual(str(msg["Bcc"]), "audit@example.invalid")
            path.write_bytes(b"changed after approval")
            with self.assertRaisesRegex(ValueError, "differs from the approved"):
                gmail_request(dispatch, digest)
