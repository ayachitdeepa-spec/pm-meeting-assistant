"""Build a local browser review and stage PM selections through the existing gate."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys

import review_gate
import external_actions
import meeting_delivery


def rows(review):
    yield from review["findings"]
    yield from review.get("register_operations", [])


def render(review, path, delivery=None):
    revision = review_gate.validate_review(review)
    data = {"base_revision": revision, "project": review["project_name"], "meeting": review.get("meeting", {}),
            "rows": list(rows(review))}
    if delivery is not None:
        data["delivery"] = {key: delivery[key] for key in ("email", "jira")}
        data["delivery"]["assignee_labels"] = delivery.get("assignee_labels", {})
        data["delivery"]["word_filename"] = Path(delivery["word_path"]).name
        data["delivery"]["base"] = external_actions.digest(delivery)
    # Keep untrusted strings inside inert JSON, even when they contain closing tags.
    json_text = json.dumps(data).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    template = Path(__file__).resolve().parents[1] / "assets/browser-review.html"
    if path.suffix.lower() != ".html":
        raise ValueError("Choose a local .html output path.")
    with path.open("x", encoding="utf-8") as output:
        output.write(template.read_text(encoding="utf-8").replace("__PMA_REVIEW_JSON__", json_text, 1))
    return {"path": str(path.resolve()), "base_revision": revision}


def stage(review, decisions):
    revision = review_gate.validate_review(review)
    review_gate.require_fields(decisions, {"base_revision", "decisions"}, set(), "Browser decisions")
    if decisions["base_revision"] != revision:
        raise ValueError("The review changed after this browser file was generated. Export the latest review.")
    items = decisions["decisions"]
    if not isinstance(items, list):
        raise ValueError("Browser decisions must be a list.")
    updated = deepcopy(review)
    indexed = {row["id"]: row for row in rows(updated)}
    seen = set()
    for item in items:
        review_gate.require_fields(item, {"id", "disposition"}, {"text", "values"}, "Browser decision")
        identifier = item["id"]
        review_gate.require_text(identifier, "Review item ID")
        if identifier not in indexed or identifier in seen:
            raise ValueError("Browser decision references a duplicate or unknown item.")
        seen.add(identifier)
        disposition = item["disposition"]
        row = indexed[identifier]
        if disposition not in ("approve", "reject", "modify"):
            raise ValueError("Choose Approve, Deny, or Update.")
        if disposition == "modify":
            key = "text" if "text" in row else "values"
            if item.keys() != {"id", "disposition", key}:
                raise ValueError("Update must contain the editable fields for this item.")
            value = item[key]
            if key == "values" and (not isinstance(value, dict) or value.keys() != row[key].keys()):
                raise ValueError("Use the chat review to add or remove register fields.")
            if value == row[key]:
                raise ValueError("Update must change at least one value.")
            row[key] = value
        elif item.keys() != {"id", "disposition"}:
            raise ValueError("Approve and Deny accept no edited fields.")
        row["disposition"] = "add" if disposition == "approve" and row["disposition"] == "add" else disposition
    revised = review_gate.validate_review(updated)
    pending = [row["id"] for row in rows(updated) if row["disposition"] == "pending"]
    return {"review": updated, "revision": revised, "pending_ids": pending}


def stage_delivery(delivery, selections):
    review_gate.require_fields(selections, {"base_revision", "decisions", "delivery"}, set(), "Delivery selections")
    picked = selections["delivery"]
    review_gate.require_fields(picked, {"base", "recipients", "jira_ids"}, set(), "Delivery options")
    if picked["base"] != external_actions.digest(delivery):
        raise ValueError("The delivery changed after this browser file was generated.")
    staged = stage(delivery["review"], {key: selections[key] for key in ("base_revision", "decisions")})
    updated = deepcopy(delivery)
    updated["review"] = staged["review"]
    recipients = picked["recipients"]
    review_gate.require_fields(recipients, {"to", "cc", "bcc"}, set(), "Email recipients")
    updated["email"].update(recipients)
    ids = picked["jira_ids"]
    allowed = {row["source_id"] for row in delivery["jira"]}
    if (not isinstance(ids, list) or not all(isinstance(i, str) and i in allowed for i in ids)
            or len(set(ids)) != len(ids)):
        raise ValueError("Select only the displayed Jira tickets.")
    updated["jira"] = [row for row in delivery["jira"] if row["source_id"] in ids]
    if "assignee_labels" in updated:
        updated["assignee_labels"] = {key: value for key, value in updated["assignee_labels"].items() if key in ids}
    if staged["pending_ids"]:
        return {"delivery": updated, "pending_ids": staged["pending_ids"]}
    return {"delivery": updated, **meeting_delivery.preview(updated)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("render", "stage", "delivery-render", "delivery-stage"))
    parser.add_argument("path", type=Path, help="output HTML for render or selected decisions JSON for stage")
    args = parser.parse_args()
    try:
        review = json.load(sys.stdin)
        if args.operation == "render":
            result = render(review, args.path)
        elif args.operation == "delivery-render":
            result = render(review["review"], args.path, review)
        else:
            selections = json.loads(args.path.read_text(encoding="utf-8"))
            result = (stage_delivery(review, selections) if args.operation == "delivery-stage"
                      else stage(review, selections))
        print(json.dumps(result, ensure_ascii=False))
    except (ValueError, TypeError, KeyError, OSError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
