"""Approve the exact meeting delivery once and persist progress in its project Page."""
from copy import deepcopy
from pathlib import Path

import external_actions as actions
import project_registers
import review_gate
import export_word


def preview(delivery):
    actions.fields(delivery, {"review", "email", "jira", "word_path"}, {"assignee_labels"})
    review = delivery["review"]
    revision = review_gate.validate_review(review)
    actions.require("register_base" in review and (review.get("register_source") or {}).get("kind") != "document",
                    "Combined delivery requires a project meeting review.")
    actions.require(all(item["disposition"] != "pending" for item in
                        review["findings"] + review.get("register_operations", [])),
                    "Resolve all findings and register operation dispositions before delivery.")
    word_path = delivery["word_path"]
    actions.require(actions.text(word_path) and Path(word_path).is_absolute()
                    and Path(word_path).suffix.lower() == ".docx", "Provide an absolute Word output path.")
    base = review["register_base"]
    scope = {key: base[key] for key in ("project_id", "mode", "context_revision")}
    scope["source_revision"] = revision
    email = delivery["email"]
    actions.fields(email, {"sender", "to", "subject", "body"}, {"cc", "bcc"})
    actions.validate_plan({**email, "kind": "gmail_send", "scope": scope, "source_id": revision,
                           "attachment": {"path": word_path, "sha256": "0" * 64}})
    approved_actions = {item["id"] for item in review["findings"]
                        if item["type"] == "action" and item["disposition"] != "reject"}
    jira = delivery["jira"]
    actions.require(isinstance(jira, list), "Jira creates must be a list.")
    seen = set()
    for ticket in jira:
        actions.fields(ticket, {"source_id", "target", "issue_type", "fields"})
        actions.validate_plan({**ticket, "kind": "jira_create", "scope": scope})
        source_id = ticket["source_id"]
        actions.require(source_id in approved_actions and source_id not in seen,
                        "Select each approved action at most once for Jira.")
        seen.add(source_id)
    labels = delivery.get("assignee_labels", {})
    actions.require(isinstance(labels, dict) and labels.keys() <= seen
                    and all(actions.text(value) for value in labels.values()),
                    "Assignee labels must describe displayed Jira tickets.")
    for source_id in seen:
        linked = [item for item in review.get("register_operations", [])
                  if item["register"] == "action" and item["disposition"] != "reject"
                  and source_id in item.get("finding_ids", [])]
        actions.require(len(linked) == 1, "Link each Jira-selected finding to one reviewed Action Register operation.")
    digest = actions.digest(delivery)
    return {"revision": digest, "review_revision": revision, "confirmation": f"Approve delivery {digest}",
            "email": email, "jira": jira, "assignee_labels": labels, "word_filename": Path(word_path).name}


def approve(session, delivery, confirmation):
    proposed = preview(delivery)
    actions.require(confirmation == proposed["confirmation"], "Explicit approval for the exact meeting delivery is required.")
    review = delivery["review"]
    project_id = review["register_base"]["project_id"]
    actions.require(project_id not in session.get("meeting_deliveries", {}),
                    "This project already has a pending delivery. Resume it from the Page.")
    result = review_gate.finalize_confirmed({"review": review, "session": session}, proposed["review_revision"])
    approval = result["approval_record"]
    approval["delivery_revision"] = proposed["revision"]
    approval["external_publishing_authorized"] = True
    approval["scope"] = "Approve this MOM, exact distribution, selected Jira creates, and register changes"
    approved = result["session"]["registers"][project_id]
    record = approved["approval_log"][approval["review_revision"]]
    record["delivery_revision"] = proposed["revision"]
    # Use stable register IDs for ticket identity, including records assigned in this approval.
    operations = {item["id"]: item for item in review.get("register_operations", []) if item["register"] == "action"}
    record_by_finding = {}
    for effect in approval["register_results"]:
        if effect.get("record_id") and effect["operation_id"] in operations:
            for finding_id in operations[effect["operation_id"]].get("finding_ids", []):
                record_by_finding.setdefault(finding_id, set()).add(effect["record_id"])
    for ticket in delivery["jira"]:
        actions.require(len(record_by_finding.get(ticket["source_id"], set())) == 1,
                        "Link each Jira-selected finding to one reviewed Action Register operation.")
    record_ids = [next(iter(record_by_finding[ticket["source_id"]])) for ticket in delivery["jira"]]
    actions.require(len(record_ids) == len(set(record_ids)), "Select at most one Jira ticket for each action record.")
    artifact = export_word.export(result, Path(delivery["word_path"]))
    base = review["register_base"]
    scope = {key: base[key] for key in ("project_id", "mode", "context_revision")}
    scope["source_revision"] = approval["review_revision"]
    email = {**delivery["email"], "kind": "gmail_send", "scope": scope, "source_id": approval["review_revision"],
             "attachment": {"path": artifact["path"], "sha256": artifact["docx_sha256"]}}
    plans = [email] + [{**ticket, "source_id": record_id, "kind": "jira_create", "scope": scope}
                      for ticket, record_id in zip(delivery["jira"], record_ids)]
    session.setdefault("meeting_deliveries", {})[project_id] = {
        "base": base, "revision": proposed["revision"], "book": approved,
        "approval": approval, "word": artifact, "plans": plans, "actions": [],
    }
    return session, {"project_id": project_id, "delivery_revision": proposed["revision"], "word": artifact,
                     "steps": [plan["kind"] for plan in plans]}


def current(session, project_id, delivery_revision):
    entry = session.get("meeting_deliveries", {}).get(project_id)
    actions.require(entry and entry["revision"] == delivery_revision, "No matching approved delivery is pending.")
    actions.require(project_registers.snapshot(session, project_id)["base"] == entry["base"],
                    "The approved register baseline changed. Reconcile the pending delivery before continuing.")
    return entry


def outcomes(session, project_id, entry):
    ledger = session.get("external_actions", {}).get(project_id, {})
    result = [ledger[item] if isinstance(item, str) else item for item in entry["actions"]]
    actions.require(all(item["status"] in ("confirmed", "failed", "unknown", "skipped") for item in result),
                    "Reconcile and record the previous connector outcome before continuing.")
    return result


def begin_step(session, authorize_external, project_id, delivery_revision, preflight):
    entry = current(session, project_id, delivery_revision)
    index = len(outcomes(session, project_id, entry))
    actions.require(index < len(entry["plans"]), "All delivery steps already have an outcome.")
    plan = entry["plans"][index]
    if plan["kind"] == "gmail_send":
        approval = entry["approval"]
        markdown = entry["book"]["approval_log"][approval["review_revision"]]["draft_mom"]
        export_word.export({"approval_record": approval, "draft_mom": markdown}, Path(entry["word"]["path"]))
    staged = {**session, "registers": {**session.get("registers", {}), project_id: entry["book"]},
              "external_actions": deepcopy(session.get("external_actions", {}))}
    staged, dispatch = authorize_external(staged, plan, preflight,
                                         lambda *args: actions.reserve(plan, *args))
    session["external_actions"] = staged["external_actions"]
    entry["actions"].append(dispatch["action_id"])
    return session, dispatch


def skip_step(session, project_id, delivery_revision, reason):
    entry = current(session, project_id, delivery_revision)
    index = len(outcomes(session, project_id, entry))
    actions.require(index < len(entry["plans"]) and actions.text(reason), "Name a blocker for the pending step.")
    plan = entry["plans"][index]
    event = {"kind": plan["kind"], "source_id": plan["source_id"], "status": "skipped", "detail": reason}
    entry["actions"].append(event)
    return session, event


def finish(session, project_id, delivery_revision):
    entry = current(session, project_id, delivery_revision)
    result = outcomes(session, project_id, entry)
    actions.require(len(result) == len(entry["plans"]), "Record every approved delivery attempt before committing registers.")
    supported = entry["book"]["approval_log"][entry["approval"]["review_revision"]]
    supported["delivery_action_ids"] = [item for item in entry["actions"] if isinstance(item, str)]
    supported["delivery_skips"] = [item for item in entry["actions"] if isinstance(item, dict)]
    session.setdefault("registers", {})[project_id] = entry["book"]
    del session["meeting_deliveries"][project_id]
    if not session["meeting_deliveries"]:
        del session["meeting_deliveries"]
    return session, {"draft_mom": supported["draft_mom"], "word": entry["word"],
                     "approval_record": entry["approval"], "external_results": result}
