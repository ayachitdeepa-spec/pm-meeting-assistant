"""Validate Jira and Gmail actions before a host dispatches a native connector call."""

import argparse
from datetime import date
import hashlib
import json
from copy import deepcopy
from pathlib import Path
import re
import sys

HASH = re.compile(r"[a-f0-9]{64}")
PROJECT = re.compile(r"[A-Z][A-Z0-9_]{1,30}")
EMAIL = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
ADDRESS_FIELDS = ("to", "cc", "bcc")
JIRA_FIELDS = {"summary", "description", "duedate", "priority", "assignee"}
APPROVAL = {"jira_create": "Approve Jira", "jira_update": "Approve Jira", "gmail_send": "Approve send"}
STATUSES = {"reserved", "unknown", "confirmed", "failed"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def matches(pattern, value):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def fields(value, required, optional=()):
    require(isinstance(value, dict) and set(required) <= value.keys() <= set(required) | set(optional),
            "Missing or unexpected action fields.")


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode("utf-8")).hexdigest()


def validate_scope(scope):
    fields(scope, {"project_id", "mode", "context_revision", "source_revision"})
    require(text(scope["project_id"]) and scope["mode"] in ("live", "training")
            and all(matches(HASH, scope[key]) for key in ("context_revision", "source_revision")),
            "An approved project and source revision are required.")


def validate_target(target):
    fields(target, {"cloud_id", "project_key"})
    require(matches(r"[A-Za-z0-9][A-Za-z0-9.-]{0,252}", target["cloud_id"])
            and matches(PROJECT, target["project_key"]), "Use the approved Jira site hostname or UUID and project key.")


def validate_issue_key(target, key):
    require(matches(re.escape(target["project_key"]) + r"-[1-9][0-9]*", key),
            "The Jira issue must belong to the approved destination project.")


def validate_recipients(plan):
    all_recipients = []
    for key in ADDRESS_FIELDS:
        addresses = plan.get(key, [])
        require(isinstance(addresses, list) and all(matches(EMAIL, item) for item in addresses)
                and (key != "to" or bool(addresses)), "Provide exact individual email addresses without display names.")
        all_recipients.extend(address.casefold() for address in addresses)
    require(len(all_recipients) == len(set(all_recipients)), "Remove duplicate addresses before email review.")


def validate_issue_fields(changes):
    require(isinstance(changes, dict) and bool(changes) and changes.keys() <= JIRA_FIELDS,
            "MVP Jira updates support summary, description, due date, priority and assignee.")
    for key, value in changes.items():
        if key == "assignee" and value is None:
            continue
        if key in ("priority", "assignee"):
            field = "id" if key == "priority" else "accountId"
            require(isinstance(value, dict) and set(value) == {field} and text(value[field]),
                    f"Use a Jira-confirmed {key} identifier.")
        elif key == "description":
            require(isinstance(value, str), "Jira description must be text.")
        elif key == "duedate":
            require(matches(r"\d{4}-\d{2}-\d{2}", value), "Jira due date must use YYYY-MM-DD.")
            date.fromisoformat(value)
        else:
            require(text(value), "Jira summary is required.")


def validate_plan(plan):
    require(isinstance(plan, dict) and text(plan.get("kind")) and plan["kind"] in APPROVAL,
            "Choose a supported Jira or Gmail action.")
    kind = plan["kind"]
    common = {"kind", "scope", "source_id"}
    if kind == "jira_create":
        fields(plan, common | {"target", "issue_type", "fields"})
        validate_target(plan["target"])
        validate_issue_fields(plan["fields"])
        require(text(plan["fields"].get("summary")) and text(plan["issue_type"]), "A Jira issue needs a type and summary.")
    elif kind == "jira_update":
        fields(plan, common | {"target", "issue_key", "fields", "expected"})
        validate_target(plan["target"])
        validate_issue_key(plan["target"], plan["issue_key"])
        validate_issue_fields(plan["fields"])
        require(isinstance(plan["expected"], dict) and plan["expected"].keys() == plan["fields"].keys(),
                "Record the current value of each requested Jira field before approval.")
        require(plan["expected"] != plan["fields"], "There are no Jira changes to approve.")
    else:
        fields(plan, common | {"sender", "to", "subject", "body", "attachment"}, {"cc", "bcc", "resend_of", "resend_reason"})
        validate_recipients(plan)
        require(("resend_of" in plan) == ("resend_reason" in plan),
                "An explicit resend needs the prior action ID and a reason.")
        if "resend_of" in plan:
            require(matches(HASH, plan["resend_of"]) and text(plan["resend_reason"]),
                    "An explicit resend needs the prior action ID and a reason.")
        require(matches(EMAIL, plan["sender"]), "Specify the confirmed Gmail sender account.")
        require(text(plan["subject"]) and not any(c in plan["subject"] for c in "\r\n")
                and text(plan["body"]), "Provide a valid subject line and message body.")
        attachment = plan["attachment"]
        fields(attachment, {"path", "sha256"})
        require(text(attachment["path"]) and Path(attachment["path"]).is_absolute()
                and Path(attachment["path"]).suffix.casefold() == ".docx"
                and matches(HASH, attachment["sha256"]), "Bind the approved Word minutes file and its SHA-256.")
    validate_scope(plan["scope"])
    require(text(plan["source_id"]), "Name the approved register record, finding, or minutes artifact.")


def review(plan):
    validate_plan(plan)
    revision = digest(plan)
    return {"revision": revision, "confirmation": f"{APPROVAL[plan['kind']]} {revision}"}


def jira_read(target, issue_key=None):
    validate_target(target)
    args = {"cloudId": target["cloud_id"]}
    if issue_key is None:
        args["jql"] = f'project = "{target["project_key"]}"'
        connector = "searchJiraIssuesUsingJql"
    else:
        validate_issue_key(target, issue_key)
        args["issueIdOrKey"] = issue_key
        connector = "getJiraIssue"
    return {"connector": connector, "args": args}


def jira_marker(plan):
    target = plan["target"]
    return "pma-" + digest([plan["scope"]["project_id"], target, plan["source_id"]])


def duplicate_check(plan):
    validate_plan(plan)
    require(plan["kind"] == "jira_create", "Duplicate marker lookup applies to Jira creation.")
    result = jira_read(plan["target"])
    result["args"]["jql"] += f' AND labels = "{jira_marker(plan)}"'
    return result


def validate_ledger(ledger, project_id=None):
    require(isinstance(ledger, dict), "An external action ledger is required.")
    for key, entry in ledger.items():
        require(matches(HASH, key) and isinstance(entry, dict) and entry.get("action_id") == key
                and text(entry.get("status")) and entry["status"] in STATUSES
                and text(entry.get("kind")) and entry["kind"] in APPROVAL
                and matches(HASH, entry.get("revision")) and text(entry.get("project_id"))
                and entry.get("mode") in ("native", "simulate")
                and text(entry.get("source_id"))
                and (project_id is None or entry["project_id"] == project_id), "Invalid external action ledger entry.")
        if entry["kind"].startswith("jira_"):
            validate_target(entry.get("target"))
        if entry["kind"] == "jira_create":
            require(matches(r"pma-[a-f0-9]{64}", entry.get("marker")), "Invalid Jira creation marker.")
        if entry["kind"] == "jira_update":
            validate_issue_key(entry["target"], entry.get("issue_key"))
            validate_issue_fields(entry.get("jira_fields"))
    return ledger


def identity(plan):
    kind = plan["kind"]
    project = plan["scope"]["project_id"]
    if kind == "jira_create":
        return digest([project, kind, plan["target"], plan["source_id"]])
    if kind == "jira_update":
        return digest([project, kind, plan["target"], plan["issue_key"], plan["expected"], plan["fields"]])
    return digest([project, kind, plan["attachment"]["sha256"], plan["sender"].casefold(),
                   [sorted(address.casefold() for address in plan.get(key, [])) for key in ADDRESS_FIELDS],
                   plan["subject"], plan["body"], *([plan["resend_of"]] if "resend_of" in plan else [])])


def dispatch_for(plan, preflight):
    kind = plan["kind"]
    require(isinstance(preflight, dict), "Supply connector preflight evidence.")
    if kind == "jira_create":
        require(preflight.get("duplicate_lookup") == duplicate_check(plan)["args"] and preflight.get("matches") == []
                and preflight.get("complete") is True, "An exact, complete Jira duplicate search returned an uncertain or existing match.")
        target = plan["target"]
        args = {"cloudId": target["cloud_id"], "projectKey": target["project_key"],
                "issueType": plan["issue_type"], "summary": plan["fields"]["summary"], "labels": [jira_marker(plan)]}
        extra = {key: value for key, value in plan["fields"].items() if key not in ("summary", "description")}
        if "description" in plan["fields"]:
            args["description"] = plan["fields"]["description"]
        if extra:
            assignee = extra.pop("assignee", None)
            if assignee is not None:
                args["assignee"] = assignee["accountId"]
            elif "assignee" in plan["fields"]:
                extra["assignee"] = None
            if extra:
                args["additional_fields"] = extra
        return {"connector": "createJiraIssue", "args": args}
    if kind == "jira_update":
        if plan["scope"]["mode"] == "live":
            require(preflight.get("exclusive_write_window") is True,
                    "Native Jira edits require a verified exclusive write window; this connector has no conditional edit.")
        require(preflight.get("target") == plan["target"] and preflight.get("issue_key") == plan["issue_key"]
                and preflight.get("current") == plan["expected"], "Jira state changed since review. Read it again and prepare a new approval.")
        return {"connector": "editJiraIssue", "args": {"cloudId": plan["target"]["cloud_id"],
                "issueIdOrKey": plan["issue_key"], "fields": plan["fields"]}}
    require(preflight.get("sender") == plan["sender"], "The authenticated Gmail sender differs from the approved account.")
    path = Path(plan["attachment"]["path"])
    require(path.is_file(), "The approved attachment is unavailable.")
    with path.open("rb") as stream:
        actual = hashlib.sha256(stream.read(25 * 1024 * 1024 + 1)).hexdigest()
    require(path.stat().st_size <= 25 * 1024 * 1024 and actual == plan["attachment"]["sha256"],
            "Attachment bytes changed since approval or exceed the supported limit.")
    args = {"from_address": plan["sender"], "subject": plan["subject"],
            "payload": {"mime_type": "text/plain", "charset": "UTF-8", "body": {"content": plan["body"]}},
            "attachment_files": [str(path)], "response_fields": ["id", "thread_id"]}
    args.update({key: ", ".join(plan[key]) for key in ADDRESS_FIELDS if plan.get(key)})
    return {"connector": "send_email", "args": args}


def gmail_distribution_key(plan):
    recipients = sorted({address.casefold() for field in ADDRESS_FIELDS for address in plan.get(field, [])})
    return digest([plan["scope"]["project_id"], plan["source_id"], plan["attachment"]["sha256"], recipients])


def validate_distribution(plan, ledger):
    key = gmail_distribution_key(plan)
    prior = {action_id: item for action_id, item in ledger.items()
             if item["kind"] == "gmail_send" and item["status"] != "failed"
             and (item.get("distribution_key") == key
                  or ("distribution_key" not in item and item["source_id"] == plan["source_id"]))}
    resend_of = plan.get("resend_of")
    if prior:
        require(all(entry["status"] == "confirmed" for entry in prior.values()),
                "Reconcile the earlier reserved or uncertain Gmail send before another send.")
        require(resend_of in prior and not any(entry.get("resend_of") == resend_of for entry in prior.values()),
                "This MOM distribution was already confirmed. Review and explicitly approve a resend.")
    else:
        require(resend_of is None, "An explicit resend must reference a confirmed distribution.")
    return key


def begin(plan, confirmation, scope, ledger, preflight, approved_source_ids):
    approval = review(plan)
    require(confirmation == approval["confirmation"], "Explicit approval of the current action revision is required.")
    return reserve(plan, scope, ledger, preflight, approved_source_ids)


def reserve(plan, scope, ledger, preflight, approved_source_ids):
    approval = review(plan)
    validate_scope(scope)
    require(plan["scope"] == scope, "Approved project or source revision changed. Prepare a new review.")
    require(isinstance(approved_source_ids, list) and plan["source_id"] in approved_source_ids,
            "Jira and Gmail actions require a current approved finding, register record or artifact.")
    validate_ledger(ledger, scope["project_id"])
    action_id = identity(plan)
    require(action_id not in ledger, "This action was already reserved. Reconcile its result before taking further action.")
    distribution_key = validate_distribution(plan, ledger) if plan["kind"] == "gmail_send" else None
    dispatch = dispatch_for(plan, preflight)
    dispatch["mode"] = "simulate" if scope["mode"] == "training" else "native"
    updated = deepcopy(ledger)
    updated[action_id] = {"action_id": action_id, "kind": plan["kind"], "status": "reserved",
                          "revision": approval["revision"], "project_id": scope["project_id"],
                          "mode": dispatch["mode"], "source_id": plan["source_id"],
                          "receipt_id": None, "target": plan.get("target"), "issue_key": plan.get("issue_key")}
    if plan["kind"] == "jira_create":
        updated[action_id]["marker"] = jira_marker(plan)
    elif plan["kind"] == "jira_update":
        updated[action_id]["jira_fields"] = deepcopy(plan["fields"])
    if distribution_key is not None:
        updated[action_id]["distribution_key"] = distribution_key
        if "resend_of" in plan:
            updated[action_id].update(resend_of=plan["resend_of"], resend_reason=plan["resend_reason"])
    return {"action_id": action_id, "ledger": updated, "dispatch": dispatch}


def record(ledger, action_id, receipt):
    validate_ledger(ledger)
    require(text(action_id) and action_id in ledger, "Reserve this action before recording the connector result.")
    entry = ledger[action_id]
    require(entry["status"] in {"reserved", "unknown"}, "A final connector result is already recorded.")
    fields(receipt, {"status", "mode"}, {"id", "detail", "marker", "actual"})
    state = receipt["status"]
    require(state in ("confirmed", "failed", "unknown") and receipt["mode"] == entry["mode"],
            "Receipt status or dispatch mode is invalid.")
    if state == "confirmed":
        require(text(receipt.get("id")), "A confirmed action needs a native connector receipt identifier.")
        if entry["kind"].startswith("jira_"):
            validate_issue_key(entry["target"], receipt["id"])
            require(entry["issue_key"] is None or entry["issue_key"] == receipt["id"],
                    "Connector receipt refers to a different Jira issue.")
        if entry["kind"] == "jira_create":
            require(receipt.get("marker") == entry["marker"], "Verify the Jira marker on the created issue.")
        if entry["kind"] == "jira_update":
            require(receipt.get("actual") == entry["jira_fields"], "Verify the approved fields on the updated Jira issue.")
    else:
        require(text(receipt.get("detail")), "Failed and unknown outcomes require a reason.")
    updated = deepcopy(ledger)
    updated[action_id].update(status=state, receipt_id=receipt.get("id"), detail=receipt.get("detail"))
    return {"ledger": updated, "action_id": action_id, "status": state, "receipt_id": receipt.get("id")}


def main():
    commands = {"review": review, "begin": begin, "record": record, "jira-read": jira_read,
                "duplicate-check": duplicate_check}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=commands)
    args = parser.parse_args()
    try:
        result = commands[args.command](**json.load(sys.stdin))
    except (AttributeError, KeyError, TypeError, ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
