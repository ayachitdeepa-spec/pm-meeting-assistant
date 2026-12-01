"""Validate a meeting review and turn explicit confirmation into an in-chat draft."""

import argparse
import hashlib
import json
import re
import sys
from datetime import date, datetime, timezone


SECTIONS = {
    "summary": "Meeting summary",
    "progress": "Project progress",
    "action": "Action items",
    "risk": "Risks",
    "issue": "Issues",
    "blocker": "Blockers",
    "dependency": "Dependencies",
    "decision": "Confirmed decisions",
    "scope_change_request": "Scope change requests",
    "open_question": "Open questions",
}
CORE_MEETING_FIELDS = ("title", "date", "type", "phase")
OPTIONAL_MEETING_FIELDS = {
    "time": "Time", "timezone": "Time zone", "location": "Location",
    "chair": "Chair", "attendees": "Attendees", "apologies": "Apologies",
    "purpose": "Purpose", "meeting_number": "Meeting number",
}
DISPOSITIONS = {"pending", "approve", "modify", "reject", "add"}
UNSPECIFIED = "Unspecified"
FINDING_FIELDS = {
    "action": {
        "owner": "Owner", "due": "Due date", "status": "Status",
    },
    "risk": {
        "owner": "Owner", "impact": "Impact", "probability": "Probability",
        "impact_rating": "Impact rating", "mitigation": "Mitigation",
        "contingency": "Contingency", "status": "Status",
    },
}
MONTHS = "January February March April May June July August September October November December".split()


def iso_date(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError("Normalized dates must use YYYY-MM-DD.") from None


def validate_due(finding, meeting):
    if "due_date" not in finding and "due_date_basis" not in finding:
        return
    basis = finding.get("due_date_basis")
    if basis not in ("explicit", "inferred"):
        raise ValueError("A normalized due date needs an explicit or inferred basis.")
    value = finding.get("due_date")
    normalized = iso_date(value)
    if value != normalized.isoformat():
        raise ValueError("Normalized dates must use YYYY-MM-DD.")
    stated = finding.get("due", "")
    month = MONTHS[normalized.month - 1]
    day_first = f"{normalized.day} {month}"
    month_first = f"{month} {normalized.day}"
    if basis == "explicit" and stated not in (
        value, f"{day_first} {normalized.year}", f"{month_first}, {normalized.year}",
    ):
        raise ValueError("An explicit due date must match the full date in the evidence.")
    if basis == "inferred":
        if stated not in (day_first, month_first) or not re.search(rf"\b{normalized.year}\b", meeting.get("date", "")):
            raise ValueError("An inferred due date must match the stated day and month and established meeting year.")


def require_fields(value, required, optional, label):
    if not isinstance(value, dict) or not required <= value.keys() <= required | optional:
        raise ValueError(f"{label} has missing or unexpected fields.")


def require_text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be non-empty text.")


def validate_review(review):
    require_fields(
        review, {"project_name", "meeting_content", "findings"},
        {"meeting", "pm_addenda", "include_evidence"}, "Review",
    )
    require_text(review["project_name"], "Project name")
    require_text(review["meeting_content"], "Meeting content")
    if not isinstance(review.get("include_evidence", False), bool):
        raise ValueError("The stakeholder evidence choice must be true or false.")
    meeting = review.get("meeting", {})
    require_fields(meeting, set(), set(CORE_MEETING_FIELDS) | OPTIONAL_MEETING_FIELDS.keys(), "Meeting details")
    for field, value in meeting.items():
        if field in ("attendees", "apologies") and isinstance(value, list):
            for person in value:
                require_text(person, field)
        else:
            require_text(value, field)
    addenda = review.get("pm_addenda", [])
    if not isinstance(addenda, list):
        raise ValueError("PM addenda must be an array of actual PM statements.")
    for addendum in addenda:
        require_text(addendum, "PM addendum")
    if not isinstance(review["findings"], list):
        raise ValueError("Findings must be an array.")
    by_id = {}
    for finding in review["findings"]:
        require_fields(
            finding, {"id", "type", "text", "evidence", "disposition"},
            {"owner", "due", "status", "impact", "probability", "impact_rating", "mitigation", "contingency",
             "due_date", "due_date_basis", "origin", "resolved_by"}, "Finding",
        )
        for field in ("id", "type", "text", "disposition"):
            require_text(finding[field], f"Finding {field}")
        identifier = finding["id"]
        if not re.fullmatch(r"F[0-9]{2,}", identifier) or identifier in by_id:
            raise ValueError("Each finding must have a unique ID such as F01.")
        by_id[identifier] = finding
        kind = finding["type"]
        if kind not in SECTIONS or finding["disposition"] not in DISPOSITIONS:
            raise ValueError(f"{identifier} has an unsupported type or disposition.")
        evidence = finding["evidence"]
        if not isinstance(evidence, list) or not evidence:
            raise ValueError(f"{identifier} needs at least one evidence excerpt.")
        origin = finding.get("origin", "meeting")
        if origin not in ("meeting", "pm_review"):
            raise ValueError(f"{identifier} has an unsupported origin.")
        has_addendum = False
        for quote in evidence:
            require_text(quote, f"{identifier} evidence")
            if quote in review["meeting_content"]:
                continue
            if any(quote in addendum for addendum in addenda):
                has_addendum = True
            else:
                raise ValueError(f"{identifier} evidence must occur verbatim in the meeting content.")
        if has_addendum != (origin == "pm_review"):
            raise ValueError(f"{identifier} must identify PM review origin when it cites a PM addendum.")
        if kind == "action" and finding["disposition"] == "add" and origin != "pm_review":
            raise ValueError(f"{identifier} is an added action and needs a PM review addendum.")
        fields = FINDING_FIELDS.get(kind, {})
        allowed = set(fields)
        if kind == "action":
            allowed.update(("due_date", "due_date_basis"))
            validate_due(finding, meeting)
        if kind == "open_question":
            allowed.add("resolved_by")
        common = {"id", "type", "text", "evidence", "disposition", "origin"}
        if not finding.keys() <= common | allowed:
            raise ValueError(f"{identifier} has fields unsupported for its type.")
        for field in finding.keys() & fields.keys():
            require_text(finding[field], f"{identifier} {field}")
            if finding[field] != UNSPECIFIED and not any(
                finding[field] in quote for quote in evidence
            ):
                raise ValueError(f"{identifier} {field} must appear in its evidence or be Unspecified.")
    for finding in by_id.values():
        if "resolved_by" not in finding:
            continue
        target_id = finding["resolved_by"]
        require_text(target_id, "Resolution action ID")
        target = by_id.get(target_id)
        if target is None or target["type"] != "action":
            raise ValueError("A resolved question must link to an action in the same review.")
    encoded = json.dumps(review, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def markdown_text(value):
    single_line = " ".join(value.splitlines())
    return re.sub(r"([\\`*_{}\[\]<>#|!~])", r"\\\1", single_line)


def render_fields(finding):
    lines = []
    for field, label in FINDING_FIELDS.get(finding["type"], {}).items():
        value = finding.get(field, UNSPECIFIED)
        if field == "due" and "due_date" in finding:
            value = finding["due_date"]
            if finding["due_date_basis"] == "inferred":
                value += " (inferred year)"
        lines.append(f"{label}: {markdown_text(value)}.")
    return " ".join(lines)


def render_findings(findings):
    approved_ids = {finding["id"] for finding in findings}
    for kind, heading in SECTIONS.items():
        if kind == "summary":
            continue
        items = [finding for finding in findings if finding["type"] == kind]
        for finding in items:
            resolved = finding.get("resolved_by") in approved_ids
            yield ("Questions resolved during review" if resolved else heading), finding


def summarize(findings):
    groups = {}
    for section, finding in render_findings(findings):
        description = markdown_text(finding["text"])
        if finding.get("origin") == "pm_review":
            description += " (PM review)"
        fields = render_fields(finding) if finding["type"] == "action" else ""
        groups.setdefault(section, []).append(" ".join(part for part in (description, fields) if part))
    return groups


def evidence_references(review, finding):
    references = []
    meeting = review["meeting_content"]
    for quote in finding["evidence"]:
        offset = meeting.find(quote)
        if offset >= 0:
            start = meeting.count("\n", 0, offset) + 1
            end = start + quote.count("\n")
            reference = f"Meeting text line {start}" if start == end else f"Meeting text lines {start}–{end}"
        else:
            index = next(i for i, addendum in enumerate(review.get("pm_addenda", []), 1) if quote in addendum)
            reference = f"PM review addendum {index}"
        if reference not in references:
            references.append(reference)
    return references


def render_draft(review, approved, references):
    lines = [
        "# Approved MOM", "", f"**Project:** {markdown_text(review['project_name'])}",
        "", "## Meeting details", "",
    ]
    meeting = review.get("meeting", {})
    for key in CORE_MEETING_FIELDS:
        lines.append(f"- **{key.capitalize()}:** {markdown_text(meeting.get(key, UNSPECIFIED))}")
    for key, label in OPTIONAL_MEETING_FIELDS.items():
        value = meeting.get(key)
        if value:
            text = ", ".join(value) if isinstance(value, list) else value
            lines.append(f"- **{label}:** {markdown_text(text)}")
    summaries = [finding for finding in approved if finding["type"] == "summary"]
    if summaries:
        lines.extend(["", "## Meeting summary", ""])
        for finding in summaries:
            lines.extend(markdown_text(line) for line in finding["text"].split("\n"))
            if review.get("include_evidence"):
                lines.extend(["", f"Evidence: {', '.join(references[finding['id']])}."])
            lines.append("")
        lines.pop()
    groups = {}
    by_id = {finding["id"]: finding for finding in approved}
    for heading, finding in render_findings(approved):
        groups.setdefault(heading, []).append(finding)
    for heading, items in groups.items():
        lines.extend(["", f"## {heading}", ""])
        for finding in items:
            provenance = " (PM review)" if finding.get("origin") == "pm_review" else ""
            fields = render_fields(finding)
            lines.append(f"- {markdown_text(finding['text'])}{provenance}")
            if fields:
                lines.append(f"  - {fields}")
            if "resolved_by" in finding:
                action = by_id[finding["resolved_by"]]
                lines.append(f"  - Resolution action: {markdown_text(action['text'])} {render_fields(action)}")
            if review.get("include_evidence"):
                lines.append(f"  - Evidence: {', '.join(references[finding['id']])}.")
    return "\n".join(lines) + "\n"


def finalize(payload):
    require_fields(payload, {"review", "confirmation"}, set(), "Finalization request")
    review = payload["review"]
    revision = validate_review(review)
    confirmation = payload["confirmation"]
    if not isinstance(confirmation, str) or confirmation.strip() != f"Approve review {revision}":
        raise ValueError("Explicit PM confirmation for the current review revision is required.")
    findings = review["findings"]
    if any(finding["disposition"] == "pending" for finding in findings):
        raise ValueError("Resolve all pending findings before final confirmation.")
    approved = [finding for finding in findings if finding["disposition"] != "reject"]
    approved_ids = {finding["id"] for finding in approved}
    supported_excerpts = {quote for finding in approved if finding["type"] != "summary" for quote in finding["evidence"]}
    rejected_excerpts = {quote for finding in findings if finding["disposition"] == "reject" for quote in finding["evidence"]}
    for finding in approved:
        if finding["type"] == "summary" and (set(finding["evidence"]) & rejected_excerpts) - supported_excerpts:
            raise ValueError("Revise the summary to remove rejected evidence and confirm the new revision.")
        if "resolved_by" in finding and finding["resolved_by"] not in approved_ids:
            raise ValueError("An approved resolved question needs an approved resolution action.")
    references = {finding["id"]: evidence_references(review, finding) for finding in findings}
    return {
        "approval_record": {
            "project_name": review["project_name"],
            "review_revision": revision,
            "approved_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "approver_role": "Project Manager",
            "scope": "Generate approved MOM in the current conversation",
            "external_publishing_authorized": False,
            "dispositions": [
                {"id": finding["id"], "disposition": finding["disposition"]} for finding in findings
            ],
            "included_finding_ids": [finding["id"] for finding in approved],
            "findings": findings,
            "meeting": review.get("meeting", {}),
            "evidence_references": references,
        },
        "draft_mom": render_draft(review, approved, references),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("review", "finalize"))
    args = parser.parse_args()
    try:
        payload = json.load(sys.stdin.buffer)
        if args.command == "review":
            revision = validate_review(payload)
            candidates = [finding for finding in payload["findings"] if finding["disposition"] != "reject"]
            result = {"revision": revision, "summary": summarize(candidates)}
        else:
            result = finalize(payload)
    except ValueError as error:
        print(str(error), file=sys.stderr)
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
