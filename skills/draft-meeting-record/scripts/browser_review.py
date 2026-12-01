"""Build a local browser review and stage PM selections through the existing gate."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys

import review_gate


def rows(review):
    yield from review["findings"]
    yield from review.get("register_operations", [])


def render(review, path):
    revision = review_gate.validate_review(review)
    data = {"base_revision": revision, "project": review["project_name"], "meeting": review.get("meeting", {}),
            "rows": list(rows(review))}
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("render", "stage"))
    parser.add_argument("path", type=Path, help="output HTML for render or selected decisions JSON for stage")
    args = parser.parse_args()
    try:
        review = json.load(sys.stdin)
        if args.operation == "render":
            result = render(review, args.path)
        else:
            result = stage(review, json.loads(args.path.read_text(encoding="utf-8")))
        print(json.dumps(result, ensure_ascii=False))
    except (ValueError, TypeError, OSError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
