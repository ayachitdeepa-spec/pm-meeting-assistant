"""Stateless validation and transitions for version 1 of session project context."""

import argparse
import hashlib
import json
import sys
from copy import deepcopy
from uuid import uuid4

import project_registers as registers


SCHEMA_VERSION = 1
MODES = {"live", "training"}
APPROACHES = {"quick", "guided", "document"}
TEXT_FIELDS = {
    "name", "project_manager", "description", "objectives", "scope", "methodology",
    "phase", "planned_start", "planned_end",
}
LIST_FIELDS = {
    "milestones", "deliverables", "team", "stakeholders", "distribution_preferences",
    "documents", "integration_preferences", "exclusions", "risks", "issues",
    "dependencies", "constraints", "governance", "responsibilities",
}
FIELDS = TEXT_FIELDS | LIST_FIELDS
DOCUMENT_REFERENCE_FIELDS = {"document_name", "document_version", "draft_status", "section", "page"}
DISPOSITIONS = {"pending", "approve", "modify", "reject", "add"}
MEETING_BACKGROUND_FIELDS = {
    "description", "objectives", "scope", "methodology", "phase",
    "planned_start", "planned_end", "milestones", "deliverables", "team", "stakeholders",
    "exclusions", "risks", "issues", "dependencies", "constraints", "governance", "responsibilities",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def fields(value, required, optional=()):
    require(isinstance(value, dict) and set(required) <= value.keys() <= set(required) | set(optional),
            "Missing or unexpected object fields.")


def digest(value):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def start(mode):
    require(mode in MODES, "Choose live or training mode.")
    return {
        "schema_version": SCHEMA_VERSION, "session_id": str(uuid4()), "mode": mode,
        "projects": {}, "selected_project_id": None,
    }


def validate_entry(name, entry):
    fields(entry, ("state",), ("value", "alternatives", "evidence"))
    state = entry["state"]
    require(state in {"known", "missing", "conflict"}, "Unknown field state.")
    if state == "known":
        value = entry.get("value")
        if name in LIST_FIELDS:
            require(isinstance(value, list) and bool(value), "List fields need one or more entries.")
            if name == "team":
                for member in value:
                    fields(member, ("role",), ("name",))
                    require(all(text(item) for item in member.values()), "Team roles and names must be text.")
            else:
                require(all(text(item) for item in value), "List entries must be text.")
        else:
            require(text(value), "A known field needs a value.")
    else:
        require("value" not in entry, "Missing and conflicting fields cannot carry a confirmed value.")
    if state == "conflict":
        options = entry.get("alternatives")
        require(isinstance(options, list) and len(options) >= 2 and all(text(option) for option in options)
                and len(set(options)) == len(options), "A conflict needs at least two distinct alternatives.")
    else:
        require("alternatives" not in entry, "Only conflicting fields carry alternatives.")
    evidence = entry.get("evidence", [])
    require(isinstance(evidence, list), "Evidence must be a list.")
    require(state == "missing" or bool(evidence), "Known and conflicting fields need source references.")
    for reference in evidence:
        fields(reference, ("source_id", "excerpt"), DOCUMENT_REFERENCE_FIELDS)
        require(all(text(value) for value in reference.values()), "Evidence needs a source ID and excerpt with text locators.")
        require(not (reference.keys() & DOCUMENT_REFERENCE_FIELDS - {"document_name"})
                or "document_name" in reference, "Document locators need a document name.")


def validate_session(session):
    fields(session, ("schema_version", "session_id", "mode", "projects", "selected_project_id"), ("registers", "external_actions", "cloud_location", "meeting_deliveries"))
    require(session["schema_version"] == SCHEMA_VERSION and text(session["session_id"])
            and session["mode"] in MODES and isinstance(session["projects"], dict), "Invalid context session.")
    for project_id, project in session["projects"].items():
        fields(project, ("project_id", "mode", "status", "version", "revision", "context", "approval"))
        require(text(project_id) and project_id == project["project_id"] and project["mode"] == session["mode"]
                and project["status"] in {"active", "archived"}, "Project does not belong to this session mode.")
        require(type(project["version"]) is int and project["version"] >= 1, "Invalid project version.")
        context = project["context"]
        require(isinstance(context, dict) and context.keys() <= FIELDS and "name" in context,
                "Invalid approved context fields.")
        for key, entry in context.items():
            validate_entry(key, entry)
        require(context["name"]["state"] == "known", "An approved project needs a name or alias.")
        approval = project["approval"]
        fields(approval, ("review_revision", "context_revision"))
        snapshot = {key: value for key, value in project.items() if key not in {"revision", "approval"}}
        require(project["revision"] == approval["context_revision"] == digest(snapshot)
                and text(approval["review_revision"]), "Approved context revision does not match its content.")
    registers.validate_books(session.get("registers", {}), session["projects"])
    external = session.get("external_actions", {})
    require(isinstance(external, dict) and external.keys() <= session["projects"].keys()
            and all(isinstance(ledger, dict) for ledger in external.values()),
            "External action ledgers must belong to a project in this session.")
    deliveries = session.get("meeting_deliveries", {})
    require(isinstance(deliveries, dict) and deliveries.keys() <= session["projects"].keys()
            and all(isinstance(delivery, dict) for delivery in deliveries.values()),
            "Pending deliveries must belong to a project in this session.")
    if "cloud_location" in session:
        location = session["cloud_location"]
        fields(location, ("page_id", "workspace_id", "policy_reference"))
        require(session["mode"] == "live" and text(location["page_id"]) and text(location["policy_reference"])
                and (location["workspace_id"] is None or text(location["workspace_id"])),
                "Invalid live cloud location.")
    selected = session["selected_project_id"]
    if selected is not None:
        require(text(selected) and selected in session["projects"] and session["projects"][selected]["status"] == "active",
                "The selected project must be active in this session.")


def propose(session, changes, sources, approach, project_id=None, archive=False):
    validate_session(session)
    require(approach in APPROACHES, "Choose quick, guided or document setup.")
    require(isinstance(archive, bool), "Archive must be true or false.")
    existing = None
    if project_id is not None:
        require(text(project_id), "Supply the project ID.")
        existing = session["projects"].get(project_id)
        require(existing is not None and existing["status"] == "active", "Choose an active project in this session.")
    else:
        project_id = str(uuid4())
    proposal = {
        "session_id": session["session_id"], "mode": session["mode"],
        "project_id": project_id, "base_revision": existing["revision"] if existing else None,
        "approach": approach, "archive": archive, "changes": changes,
    }
    review(session, proposal, sources)
    return proposal


def review(session, proposal, sources):
    validate_session(session)
    fields(proposal, ("session_id", "mode", "project_id", "base_revision", "approach", "archive", "changes"))
    require(proposal["session_id"] == session["session_id"] and proposal["mode"] == session["mode"],
            "Proposal belongs to a different session or mode.")
    require(text(proposal["project_id"]) and proposal["approach"] in APPROACHES
            and isinstance(proposal["archive"], bool), "Invalid proposal.")
    existing = session["projects"].get(proposal["project_id"])
    require(proposal["base_revision"] == (existing["revision"] if existing else None),
            "Project changed since this proposal. Rebuild the review.")
    require(existing is None or existing["status"] == "active", "Archived projects cannot be changed.")
    changes = proposal["changes"]
    require(isinstance(changes, dict) and changes.keys() <= FIELDS, "Unknown context field.")
    if proposal["archive"]:
        require(existing is not None and not changes, "Archive is a separate review for an active project.")
    else:
        require(bool(changes), "Propose at least one context field.")
    require(isinstance(sources, dict) and all(text(key) and text(value) for key, value in sources.items()),
            "Sources must map IDs or document locators to actual supplied text.")
    for name, change in changes.items():
        fields(change, ("disposition", "entry"))
        require(change["disposition"] in DISPOSITIONS, "Invalid field disposition.")
        entry = change["entry"]
        validate_entry(name, entry)
        for reference in entry.get("evidence", []):
            require(reference["excerpt"] in sources.get(reference["source_id"], ""),
                    "Evidence must match the cited supplied source.")
    if existing is None:
        name = changes.get("name", {})
        require(name.get("entry", {}).get("state") == "known", "A new project needs a name or alias.")
    return digest({"proposal": proposal, "sources": sources})


def approve(session, proposal, sources, confirmation):
    revision = review(session, proposal, sources)
    require(confirmation == f"Approve project context {revision}", "Explicit PM confirmation of the current revision is required.")
    require(all(change["disposition"] != "pending" for change in proposal["changes"].values()),
            "Resolve every pending field before approving.")
    updated = deepcopy(session)
    project_id = proposal["project_id"]
    existing = session["projects"].get(project_id)
    context = deepcopy(existing["context"]) if existing else {}
    for key, change in proposal["changes"].items():
        if change["disposition"] != "reject":
            context[key] = deepcopy(change["entry"])
    require(context.get("name", {}).get("state") == "known", "An approved project needs a name or alias.")
    archived = proposal["archive"]
    project = {
        "project_id": project_id, "mode": session["mode"], "status": "archived" if archived else "active",
        "version": existing["version"] + 1 if existing else 1,
        "context": context,
    }
    project["revision"] = digest(project)
    project["approval"] = {"review_revision": revision, "context_revision": project["revision"]}
    updated["projects"][project_id] = project
    if archived and updated["selected_project_id"] == project_id:
        updated["selected_project_id"] = None
    if existing is None and not archived and updated["selected_project_id"] is None:
        updated["selected_project_id"] = project_id
    return registers.initialize(updated, project_id)


def select(session, project_id):
    validate_session(session)
    require(text(project_id) and project_id in session["projects"] and session["projects"][project_id]["status"] == "active",
            "Choose an approved active project in this session.")
    return registers.initialize({**session, "selected_project_id": project_id}, project_id)


def meeting_context(session, project_id):
    validate_session(session)
    require(text(project_id) and project_id == session["selected_project_id"],
            "Select this project explicitly before using it in a meeting.")
    return approved_background(session["projects"][project_id])


def approved_background(project):
    project_id = project["project_id"]
    confirmed = {
        key: entry["value"] for key, entry in project["context"].items()
        if key in MEETING_BACKGROUND_FIELDS and entry["state"] == "known"
    }
    document_sources = {
        key: [reference for reference in project["context"][key]["evidence"] if "document_name" in reference]
        for key in confirmed
    }
    document_sources = {key: refs for key, refs in document_sources.items() if refs}
    return {
        "schema_version": SCHEMA_VERSION, "project_id": project_id, "mode": project["mode"],
        "context_revision": project["revision"], "project_name": project["context"]["name"]["value"],
        "context": confirmed,
        **({"document_sources": document_sources} if document_sources else {}),
    }


def register_context(session, project_id, analysis_date=None):
    validate_session(session)
    require(text(project_id), "Supply the project ID.")
    result = registers.snapshot(session, project_id, analysis_date)
    result["project_context"] = approved_background(session["projects"][project_id])
    return result


def main():
    commands = {
        "start": start, "propose": propose, "review": review,
        "approve": approve, "select": select, "meeting-context": meeting_context,
        "register-context": register_context,
    }
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=commands)
    args = parser.parse_args()
    try:
        payload = json.load(sys.stdin.buffer)
        result = commands[args.command](**payload)
        if args.command == "review":
            result = {"revision": result}
    except (TypeError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
