"""Shared, in-memory project register transitions. The host retains returned snapshots."""

from copy import deepcopy
from datetime import date
import hashlib
import json
import re


SCHEMA = {
    "action": ("ACT", ("due_date", "priority"), ("Open", "In Progress", "Blocked", "Completed", "Cancelled")),
    "risk": ("RSK", ("probability", "impact", "mitigation", "contingency"), ("Open", "Monitoring", "Materialized", "Closed")),
    "issue": ("ISS", ("impact", "priority", "target_resolution_date"), ("Open", "In Progress", "Resolved", "Closed")),
    "decision": ("DEC", ("decision_date", "decision_maker"), ("Confirmed", "Superseded", "Revoked")),
    "dependency": ("DEP", ("dependent_activity", "required_by_date"), ("Pending", "At Risk", "Blocked", "Satisfied")),
    "open_question": ("QST", ("response_required_by", "resolution"), ("Open", "Answered", "Closed")),
    "change_request": ("CR", ("impact_assessment", "approval_status"), ("Proposed", "Under Review", "Approved", "Rejected", "Implemented")),
}
UNSPECIFIED = "Unspecified"
DISPOSITIONS = {"pending", "approve", "modify", "reject", "add"}


def valid_record_id(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", value) is not None


def digest(value):
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def require(valid, message):
    if not valid:
        raise ValueError(message)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def initialize(session, project_id):
    """Return a copy that backfills missing collections while retaining all existing records."""
    updated = deepcopy(session)
    book = updated.setdefault("registers", {}).setdefault(project_id, {})
    for kind in SCHEMA:
        book.setdefault(kind, {})
    book.setdefault("approval_log", {})
    return updated


def validate_books(books, projects):
    require(isinstance(books, dict) and books.keys() <= projects.keys(), "Registers must belong to a project in this session.")
    for book in books.values():
        require(isinstance(book, dict) and book.keys() <= SCHEMA.keys() | {"approval_log"},
                "Invalid project register collections.")
        for kind, records in book.items():
            require(isinstance(records, dict), "Register collections must be keyed objects.")
            if kind == "approval_log":
                for key, record in records.items():
                    require(isinstance(record, dict) and record.get("review_revision") == key, "Invalid register approval entry.")
                continue
            require(len(records) == len({key.casefold() for key in records}), "Register IDs cannot differ only by case.")
            for identifier, record in records.items():
                require(valid_record_id(identifier)
                        and isinstance(record, dict) and record.get("id") == identifier
                        and text(record.get("description")) and isinstance(record.get("history"), list),
                        "Invalid register record.")


def iso_date(value):
    try:
        parsed = date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError("Use an explicit date in YYYY-MM-DD format.") from None
    require(parsed.isoformat() == value, "Use an explicit date in YYYY-MM-DD format.")
    return parsed


def snapshot(session, project_id, analysis_date=None):
    project = session["projects"].get(project_id)
    require(project is not None and project["status"] == "active", "Choose an approved active project in this session.")
    updated = initialize(session, project_id)
    book = updated["registers"][project_id]
    base = {
        "session_id": session["session_id"], "mode": session["mode"], "project_id": project_id,
        "context_revision": project["revision"], "register_revision": digest(book),
    }
    overdue = []
    if analysis_date is not None:
        day = iso_date(analysis_date)
        for record in book["action"].values():
            due = record.get("due_date", UNSPECIFIED)
            if due != UNSPECIFIED and record.get("status", "").casefold() not in {"completed", "cancelled"}:
                try:
                    is_overdue = iso_date(due) < day
                except ValueError:
                    continue  # Preserve original or ambiguous date wording without inferring a deadline.
                if is_overdue:
                    overdue.append(record["id"])
    return {"session": updated, "base": base, "book": book, "overdue_action_ids": overdue}


def validate_operations(review):
    base = review.get("register_base")
    operations = review.get("register_operations", [])
    if not ({"register_base", "register_operations", "register_source", "register_approver"} & review.keys()):
        return
    require(isinstance(base, dict) and base.keys() == {
        "session_id", "mode", "project_id", "context_revision", "register_revision",
    } and all(text(v) for v in base.values()), "Register review needs an approved project register snapshot.")
    context = review.get("project_context")
    if context is not None:
        require(isinstance(context, dict) and all(context.get(k) == base[k] for k in ("mode", "project_id", "context_revision")),
                "Meeting context and register review must reference the same project.")
    source = review.get("register_source")
    if source is not None:
        require(isinstance(source, dict) and "label" in source and source.keys() <= {
            "label", "section", "page", "version", "draft_status", "kind", "format",
        } and all(text(v) for v in source.values())
                and source.get("kind", "meeting") in {"meeting", "document"}, "Invalid register source reference.")
    if "register_approver" in review:
        require(text(review["register_approver"]), "Register approver identity must be text.")
    require(isinstance(operations, list), "Register operations must be a list.")
    seen = set()
    targets = set()
    findings = {finding["id"]: finding for finding in review["findings"]}
    for operation in operations:
        required = {"id", "register", "operation", "values", "evidence", "disposition"}
        require(isinstance(operation, dict) and required <= operation.keys()
                <= required | {"record_id", "related_risk_id", "reason", "finding_ids", "candidate_ids", "source_locator", "import_id", "extra_fields"},
                "Invalid register operation fields.")
        identifier, kind, method = (operation[key] for key in ("id", "register", "operation"))
        require(text(identifier) and re.fullmatch(r"U[0-9]{2,}", identifier) and identifier not in seen,
                "Each register operation needs a unique review ID such as U01.")
        seen.add(identifier)
        require(text(kind) and kind in SCHEMA and method in ("create", "update")
                and text(operation["disposition"]) and operation["disposition"] in DISPOSITIONS,
                "Unknown register, operation or disposition.")
        target = operation.get("record_id")
        require((method == "create" and "record_id" not in operation) or
                (method == "update" and text(target)), "Updates must name an existing record ID.")
        if method == "update" and operation["disposition"] != "reject" and not operation.get("candidate_ids"):
            key = (kind, target)
            require(key not in targets, "Combine proposed updates for the same record into one reviewed operation.")
            targets.add(key)
        values = operation["values"]
        extra = operation.get("extra_fields", {})
        importing = (source or {}).get("kind") == "document" and (source or {}).get("format") == "xlsx"
        if "import_id" in operation:
            require(importing and method == "create" and valid_record_id(operation["import_id"]),
                    "An existing register ID may only be supplied when importing a new Excel record.")
        if "extra_fields" in operation:
            require(importing and isinstance(extra, dict) and all(text(k) and text(v) for k, v in extra.items()),
                    "Additional fields require a reviewed Excel import.")
        require(isinstance(values, dict) and bool(values or extra) and values.keys() <= {
            "description", "owner", "status", *SCHEMA[kind][1],
        } and all(text(v) for v in values.values()), "Invalid register record values.")
        require(method != "create" or text(values.get("description")), "New records need a description.")
        evidence = operation["evidence"]
        require(isinstance(evidence, list) and bool(evidence) and all(
            text(q) and (q in review["meeting_content"] or any(q in a for a in review.get("pm_addenda", [])))
            for q in evidence
        ), "Register evidence must match supplied source or PM input.")
        links = operation.get("finding_ids", [])
        require(isinstance(links, list) and all(text(i) and i in findings for i in links),
                "Register operation references an unknown finding.")
        candidates = operation.get("candidate_ids", [])
        require(isinstance(candidates, list) and all(text(i) for i in candidates),
                "Ambiguous matches need candidate record IDs.")
        require(not candidates or operation["disposition"] in ("pending", "reject"),
                "Resolve ambiguous matches with the PM before approval.")
        require("related_risk_id" not in operation or kind == "issue" and text(operation["related_risk_id"]),
                "Only issues can link to a materialized risk.")
        require("reason" not in operation or text(operation["reason"]), "Change reason must be text.")
        locator = operation.get("source_locator", {})
        require(isinstance(locator, dict) and locator.keys() <= {"section", "page"}
                and all(text(v) for v in locator.values()), "Invalid register source locator.")


def normalized(value):
    return " ".join(value.casefold().split()).rstrip(".!?").rstrip()


def apply(session, review, approval, mom=None):
    """Apply one fully reviewed batch atomically to a fresh copy of the latest session."""
    base = review["register_base"]
    result = snapshot(session, base["project_id"])
    book = result["book"]
    revision = approval["review_revision"]
    require(base["session_id"] == session["session_id"] and base["mode"] == session["mode"],
            "Register approval belongs to a different session or mode.")
    require(revision not in book["approval_log"], "This approval revision was already recorded. Keep the latest session.")
    require(result["base"] == base, "Project context or registers changed since review. Build a fresh review.")
    project = session["projects"][base["project_id"]]
    require(project["context"]["name"]["value"] == review["project_name"], "Register review names a different project.")
    operations = review.get("register_operations", [])
    require(all(op["disposition"] != "pending" for op in operations),
            "Resolve all pending register operations before final approval.")
    timestamp = approval["approved_at_utc"]
    approver = review.get("register_approver", approval["approver_role"])
    meeting = review.get("meeting", {})
    source = review.get("register_source", {
        "label": meeting.get("title") or meeting.get("type", "Meeting"),
        **({"date": meeting["date"]} if "date" in meeting else {}),
    })
    source_key = digest({"content": review["meeting_content"], "source": source, "meeting": review.get("meeting", {})})
    effects = []
    reserved_ids = {kind: set() for kind in SCHEMA}
    for op in operations:
        if op["disposition"] != "reject" and "import_id" in op:
            reserved_ids[op["register"]].add(op["import_id"].casefold())
    for op in operations:
        if op["disposition"] == "reject":
            effects.append({"operation_id": op["id"], "result": "rejected"})
            continue
        kind = op["register"]
        records = book[kind]
        values = dict(op["values"])
        current = records.get(op.get("record_id"), {})
        if op.get("extra_fields"):
            values["extra_fields"] = {**current.get("extra_fields", {}), **op["extra_fields"]}
        if "related_risk_id" in op:
            require(op["related_risk_id"] in book["risk"], "Linked risk must exist in this project. Apply its operation first.")
            values["related_risk_id"] = op["related_risk_id"]
        if op["operation"] == "create":
            require(not any(normalized(values["description"]) == normalized(record["description"]) for record in records.values()),
                    "Possible duplicate register record. Review the existing record and propose an update.")
            prefix = SCHEMA[kind][0]
            existing_ids = {key.casefold() for key in records}
            max_number = max((int(match[1]) for key in existing_ids | reserved_ids[kind]
                              if (match := re.fullmatch(rf"{prefix}-([0-9]+)", key, re.IGNORECASE))), default=0)
            identifier = op.get("import_id") or f"{prefix}-{max_number + 1:03d}"
            require(identifier.casefold() not in existing_ids, "A register record with this ID already exists.")
            record = {key: UNSPECIFIED for key in ("owner", "status", *SCHEMA[kind][1])}
            record.update(id=identifier, created_date=timestamp[:10], history=[])
            records[identifier] = record
        else:
            identifier = op["record_id"]
            require(identifier in records, "Register record was not found in this project and category.")
            record = records[identifier]
            values = {key: value for key, value in values.items() if record.get(key) != value}
            if not values:
                effects.append({"operation_id": op["id"], "record_id": identifier, "result": "unchanged"})
                continue
            require(not any(
                change.get("source_key") == source_key and change["updated"] == values
                for change in record["history"]
            ), "This source change was already recorded. Review current values and cite new evidence.")
        record_source = {**source, **op.get("source_locator", {})}
        event = {
            "previous": {key: record.get(key, UNSPECIFIED) for key in values} if op["operation"] == "update" else {},
            "updated": values, "changed_at": timestamp, "approved_at": timestamp,
            "approver": approver, "review_revision": revision,
            "source_key": source_key, "source_reference": record_source, "evidence": op["evidence"],
        }
        if "reason" in op:
            event["reason"] = op["reason"]
        record.update(values, last_updated=timestamp[:10], source_reference=record_source)
        record["history"].append(event)
        effects.append({"operation_id": op["id"], "record_id": identifier, "result": op["operation"]})
    book["approval_log"][revision] = {
        "review_revision": revision, "approved_at": timestamp, "approver": approver,
        "source_reference": source, "meeting": review.get("meeting", {}),
        "source_key": source_key, "sequence": len(book["approval_log"]) + 1,
        "included_finding_ids": approval["included_finding_ids"], "results": effects,
        "operations": operations,
        **({"draft_mom": mom, "mom_sha256": approval["mom_sha256"]} if mom is not None else {}),
        "findings": [finding for finding in approval["findings"] if finding["disposition"] != "reject"],
    }
    return result["session"], effects
