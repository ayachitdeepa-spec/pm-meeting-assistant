"""Reuse desktop review validation for the synthetic ChatGPT web prototype."""
import json
from pathlib import Path
import sys

REPOSITORY = Path(__file__).resolve().parents[1]
ROOT = REPOSITORY if (REPOSITORY / "skills").is_dir() else REPOSITORY / "plugins/pm-meeting-assistant"
sys.path.insert(0, str(ROOT / "skills/draft-meeting-record/scripts"))
import browser_review
import external_actions
import project_context
import review_gate


def fixture():
    name = "Harbor Library Move"
    session = project_context.start("training")
    sources = {"PM": name}
    changes = {"name": {"disposition": "approve", "entry": {
        "state": "known", "value": name, "evidence": [{"source_id": "PM", "excerpt": name}]}}}
    proposal = project_context.propose(session, changes, sources, "quick")
    revision = project_context.review(session, proposal, sources)
    session = project_context.approve(session, proposal, sources, f"Approve project context {revision}")
    pid = session["selected_project_id"]
    action = "Lena agreed to complete the shelf inventory."
    risk = "The loading dock handover may be late."
    decision = "The team agreed to keep the main entrance open."
    return {
        "review": {
            "project_name": name, "meeting_content": "\n".join((action, risk, decision)),
            "meeting": {"date": "2026-12-07", "title": "Weekly status meeting"},
            "register_base": project_context.register_context(session, pid)["base"],
            "findings": [
                {"id": identifier, "type": kind, "text": quote, "evidence": [quote], "disposition": "approve"}
                for identifier, kind, quote in (("F01", "action", action), ("F02", "risk", risk),
                                               ("F03", "decision", decision))
            ],
            "register_operations": [{"id": "U01", "operation": "create", "register": "action",
                                     "values": {"description": "Complete shelf inventory", "owner": "Lena"},
                                     "finding_ids": ["F01"], "evidence": [action], "disposition": "approve"}],
        },
        "email": {"sender": "pm@example.invalid", "to": ["lena@example.invalid"], "subject": "Weekly status MOM",
                  "body": "Please see the approved minutes."},
        "jira": [{"source_id": "F01", "target": {"cloud_id": "fixture.example.invalid", "project_key": "LIB"},
                  "issue_type": "Task", "fields": {"summary": "Complete shelf inventory", "assignee": {"accountId": "fixture-lena"}}}],
        "assignee_labels": {"F01": "Lena"},
        "word_path": "/tmp/harbor-library-training.docx",
    }


def view(delivery):
    review = delivery["review"]
    return {"project": review["project_name"], "meeting": review["meeting"],
            "rows": list(browser_review.rows(review)), "email": delivery["email"], "jira": delivery["jira"],
            "assignees": delivery.get("assignee_labels", {}),
            "word_filename": Path(delivery["word_path"]).name,
            "base_revision": review_gate.validate_review(review), "base": external_actions.digest(delivery)}


def run(payload):
    operation = payload["operation"]
    if operation == "open":
        delivery = fixture()
        return {"delivery": delivery, "view": view(delivery)}
    if operation != "stage":
        raise ValueError("Unknown demo operation.")
    choices = payload["selections"]
    for group in choices["delivery"]["recipients"].values():
        if not isinstance(group, list) or not all(isinstance(address, str) and address.lower().endswith("@example.invalid")
                                                   for address in group):
            raise ValueError("Use only synthetic @example.invalid recipient addresses.")
    result = browser_review.stage_delivery(payload["delivery"], choices)
    return {"delivery": result["delivery"], "view": view(result["delivery"]),
            "confirmation": result.get("confirmation"), "pending_ids": result.get("pending_ids", [])}


if __name__ == "__main__":
    try:
        print(json.dumps(run(json.load(sys.stdin))))
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
