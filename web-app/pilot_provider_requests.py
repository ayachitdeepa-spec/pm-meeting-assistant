"""Build provider requests only. Calling code must enforce approval and send them."""
from base64 import urlsafe_b64encode
from email.message import EmailMessage
from email.policy import SMTP
from hashlib import sha256
from pathlib import Path
from urllib.parse import quote
from uuid import UUID


def jira_request(dispatch):
    connector, args = dispatch["connector"], dispatch["args"]
    site = str(UUID(args["cloudId"]))
    url = f"https://api.atlassian.com/ex/jira/{site}/rest/api/3/issue"
    if connector == "createJiraIssue":
        fields = {
            **args.get("additional_fields", {}),
            "project": {"key": args["projectKey"]},
            "issuetype": {"name": args["issueType"]},
            "summary": args["summary"],
            "labels": args["labels"],
        }
        if "assignee" in args:
            fields["assignee"] = {"accountId": args["assignee"]}
        method = "POST"
        if "description" in args:
            fields["description"] = args["description"]
    elif connector == "editJiraIssue":
        fields = dict(args["fields"])
        url += "/" + quote(args["issueIdOrKey"], safe="")
        method = "PUT"
    else:
        raise ValueError("Expected an approved Jira create or edit dispatch.")
    if isinstance(fields.get("description"), str):
        paragraphs = [{"type": "paragraph", "content": [{"type": "text", "text": line}]} if line
                      else {"type": "paragraph", "content": []} for line in fields["description"].split("\n")]
        fields["description"] = {"version": 1, "type": "doc", "content": paragraphs}
    return {"method": method, "url": url, "json": {"fields": fields}}


def gmail_request(dispatch, approved_digest):
    if dispatch["connector"] != "send_email":
        raise ValueError("Expected an approved Gmail send dispatch.")
    args = dispatch["args"]
    path, = map(Path, args["attachment_files"])
    with path.open("rb") as stream:
        attachment = stream.read(25 * 1024 * 1024 + 1)
    if (path.suffix.lower() != ".docx" or len(attachment) > 25 * 1024 * 1024
            or sha256(attachment).hexdigest() != approved_digest):
        raise ValueError("The Word attachment differs from the approved file or exceeds the allowed size.")
    message = EmailMessage(policy=SMTP)
    for key, header in (("from_address", "From"), ("to", "To"), ("cc", "Cc"),
                        ("bcc", "Bcc"), ("subject", "Subject")):
        if key in args:
            message[header] = args[key]
    message.set_content(args["payload"]["body"]["content"])
    message.add_attachment(attachment, maintype="application",
                           subtype="vnd.openxmlformats-officedocument.wordprocessingml.document", filename=path.name)
    # Gmail's raw JSON request still needs to fit the provider's message limit after MIME encoding.
    wire = message.as_bytes()
    if len(wire) > 25 * 1024 * 1024:
        raise ValueError("The encoded message exceeds the pilot's Gmail size limit.")
    return {"method": "POST", "url": "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
            "json": {"raw": urlsafe_b64encode(wire).decode("ascii")}}
