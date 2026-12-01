"""Prepare guarded native Page calls for the approved project session."""
import argparse
import base64
import binascii
import hashlib
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import zlib

import external_actions
import project_context

sys.path.insert(0, str(Path(__file__).resolve().parents[1] /
                      "skills/draft-meeting-record/scripts"))
import review_gate

PREFIX = "PMA-S1:"
MAX_JSON = 8 * 1024 * 1024
MAX_TOKEN = 120 * 1024
MARKER = re.compile(r"PMA-S1:([0-9a-f]{64}):([A-Za-z0-9_-]+)")


def encode(session):
    project_context.validate_session(session)
    raw = json.dumps(session, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                     allow_nan=False).encode()
    token = PREFIX + hashlib.sha256(raw).hexdigest() + ":" + base64.urlsafe_b64encode(
        zlib.compress(raw)).decode().rstrip("=")
    if len(raw) > MAX_JSON or len(token) > MAX_TOKEN:
        raise ValueError("Session exceeds the single-Page safety limit. Preserve the current cloud state.")
    return token


def decode(token):
    match = MARKER.fullmatch(token)
    if not match or len(token) > MAX_TOKEN:
        raise ValueError("Invalid cloud session token.")
    digest, data = match.groups()
    try:
        compressed = base64.b64decode(data + "=" * (-len(data) % 4), altchars=b"-_", validate=True)
        stream = zlib.decompressobj()
        raw = stream.decompress(compressed, MAX_JSON + 1)
        if len(raw) > MAX_JSON or not stream.eof or stream.unused_data:
            raise ValueError("Invalid or oversized cloud session.")
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("Cloud session checksum is invalid.")
        session = json.loads(raw)
    except (binascii.Error, zlib.error, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError("Invalid cloud session encoding.") from error
    project_context.validate_session(session)
    return session


def prepare_create(session):
    token = encode(session)
    return {"confirmation": "Save project session " + MARKER.fullmatch(token)[1],
            "mode": session["mode"], "session_id": session["session_id"],
            "projects": [p["context"]["name"]["value"] for p in session["projects"].values()]}


def create(session, confirmation):
    preview = prepare_create(session)
    if confirmation != preview["confirmation"]:
        raise ValueError("Explicit confirmation for this exact cloud session is required.")
    if session["mode"] != "training":
        raise ValueError("Live cloud storage requires approval of the workspace and data-handling policy.")
    token = encode(session)
    return {"method": "create_page",
            "args": {"title": "PM Meeting Assistant training session",
                     "initial_blocks": [token], "idempotency_key": "pma-session-" + session["session_id"]},
            "expected_state": MARKER.fullmatch(token)[1]}


def native_page(page_id, page):
    """Accept only a complete success response from the native Page reader."""
    metadata = page.get("metadata", {})
    content = page.get("content") or {}
    if (not isinstance(page_id, str) or not page_id.startswith("page_")
            or metadata.get("page_id") != page_id or content.get("page_id") != page_id
            or metadata.get("drive_scope") not in {"personal", "workspace_private"}
            or metadata.get("stream_kind", "content") != "content"
            or (page.get("selection") and not page["selection"].get("whole_page_complete"))):
        raise ValueError("Use the intended private Page and its complete content stream.")
    return metadata, content


def require_owner_only(page_id, sharing):
    if not isinstance(sharing, dict) or sharing.get("page_id") != page_id:
        raise ValueError("Read the latest sharing settings for this exact Page.")
    if sharing.get("scope") == "page_owner" and sharing.get("owner_only") is True:
        return
    inherited = ("inherited_access", "inherited_workspace_link_access")
    if (sharing.get("scope") != "page_and_backing_library_folder" or sharing.get("sharing_available") is not True
            or sharing.get("shares") != [] or sharing.get("next_cursor") is not None
            or any(sharing.get(key, {}).get("complete") is not True or sharing[key].get("sources") != []
                   for key in inherited)):
        raise ValueError("Cloud storage requires an owner-only Page with no inherited access.")


def live_page(page_id, page, workspace_id, sharing):
    metadata, content = native_page(page_id, page)
    scope = metadata.get("drive_scope")
    owner_workspace = metadata.get("owner_workspace_id")
    personal = workspace_id is None and scope == "personal" and owner_workspace is None
    managed = (isinstance(workspace_id, str) and bool(workspace_id.strip())
               and scope == "workspace_private" and owner_workspace == workspace_id)
    if not (personal or managed) or not metadata.get("access", {}).get("can_write"):
        raise ValueError("Use an owner-only writable personal Page or a Page in the approved live workspace.")
    require_owner_only(page_id, sharing)
    if sharing.get("workspace_id") not in (None, workspace_id):
        raise ValueError("Page sharing belongs to a different workspace.")
    return content


def initialize_live(session, page_id, page, policy_reference, sharing, workspace_id=None, confirmation=None):
    content = live_page(page_id, page, workspace_id, sharing)
    if session.get("mode") != "live" or not isinstance(policy_reference, str) or not policy_reference.strip():
        raise ValueError("Live cloud storage requires an approved data-handling policy reference.")
    sequence = content.get("through_sequence")
    if sequence is None:
        # Empty personal Pages report the observed sequence on metadata.
        metadata = page["metadata"]
        observed = metadata.get("current_sequence")
        if observed == metadata.get("projection_through_sequence"):
            sequence = observed
    if content.get("blocks") != [] or type(sequence) is not int or sequence < 0:
        raise ValueError("Live initialization requires a fresh, empty Page with a native sequence guard.")
    location = {"page_id": page_id, "workspace_id": workspace_id, "policy_reference": policy_reference}
    if session.get("cloud_location", location) != location:
        raise ValueError("This session is already bound to a different cloud location.")
    token = encode({**session, "cloud_location": location})
    digest = MARKER.fullmatch(token)[1]
    expected = "Save live project session " + digest
    if confirmation is None:
        return {"confirmation": expected, "location": location,
                "projects": [p["context"]["name"]["value"] for p in session["projects"].values()]}
    if confirmation != expected:
        raise ValueError("Explicit confirmation for the exact destination and live session is required.")
    return {"method": "edit_page", "args": {
        "page_id": page_id, "base_sequence": sequence, "stream_kind": "content",
        "operations": [{"op": "insert_markdown", "at": {"kind": "between_blocks",
                        "preceding_block_id": None, "following_block_id": None}, "markdown": token}],
    }, "expected_state": digest}


def read(page_id, page, expected_state=None, expected_mode=None, workspace_id=None, sharing=None):
    _, content = native_page(page_id, page)
    matches = []
    for block in content.get("blocks", []):
        markdown = block.get("markdown", "")
        match = MARKER.fullmatch(markdown.strip())
        if match and block.get("kind") == "markdown" and block.get("id") and block.get("hash"):
            matches.append((block, match))
    if len(matches) != 1:
        raise ValueError("The Page needs one intact PM Meeting Assistant session block.")
    block, match = matches[0]
    if expected_state is not None and match[1] != expected_state:
        raise ValueError("The expected approved state was not found. Re-read and reconcile before retrying.")
    session = decode(match[0])
    if expected_mode is not None and expected_mode != session["mode"]:
        raise ValueError("Cloud session mode is not authorized for this request.")
    if session["mode"] == "live":
        live_page(page_id, page, workspace_id, sharing)
        location = session.get("cloud_location", {})
        if location.get("page_id") != page_id or location.get("workspace_id") != workspace_id:
            raise ValueError("The stored live session is bound to another Page or workspace.")
    elif sharing is not None:
        require_owner_only(page_id, sharing)
    if workspace_id is not None and session["mode"] != "live":
        raise ValueError("Cloud session mode is not authorized for this request.")
    return {"session": session, "state": match[1], "block_id": block["id"], "block_hash": block["hash"],
            "token": match[0]}


def external_scope(session, project_id):
    project = session["projects"].get(project_id)
    if not project or project["status"] != "active":
        raise ValueError("Choose an active project in this cloud session.")
    return project, session.get("external_actions", {}).get(project_id, {})


def begin_external(session, plan, confirmation, preflight):
    return authorize_external(session, plan, preflight, lambda *args: external_actions.begin(plan, confirmation, *args))


def authorize_external(session, plan, preflight, reserve):
    external_actions.validate_plan(plan)
    project_id = plan["scope"]["project_id"]
    project, ledger = external_scope(session, project_id)
    book = session.get("registers", {}).get(project_id, {})
    approvals = book.get("approval_log", {})
    source_revision = plan["scope"]["source_revision"]
    approval = approvals.get(source_revision)
    if approval is None:
        raise ValueError("The source revision is not approved for this project.")
    if approval.get("meeting", {}).get("date") and any(
        (other.get("sequence", 0), other["approved_at"]) > (approval.get("sequence", 0), approval["approved_at"])
        and other.get("source_reference") == approval.get("source_reference")
        and other.get("meeting") == approval.get("meeting")
        for other in approvals.values()
    ):
        raise ValueError("Use the latest approval for this source.")
    scope = {"project_id": project_id, "mode": session["mode"], "context_revision": project["revision"],
             "source_revision": source_revision}
    if plan["kind"] == "gmail_send":
        import export_word

        approved_markdown = approval.get("draft_mom")
        if plan["source_id"] != source_revision or not isinstance(approved_markdown, str):
            raise ValueError("Attach the approved Word minutes for this source revision.")
        approved_digest = hashlib.sha256(approved_markdown.encode("utf-8")).hexdigest()
        if approved_digest != approval.get("mom_sha256"):
            raise ValueError("Minutes text does not match the stored approval.")
        with TemporaryDirectory(prefix="pma-verify-word-") as directory:
            expected_doc = export_word.export({
                "draft_mom": approved_markdown,
                "approval_record": {"review_revision": source_revision, "mom_sha256": approved_digest},
            }, Path(directory) / "Approved.docx")
        if plan["attachment"]["sha256"] != expected_doc["docx_sha256"]:
            raise ValueError("Word attachment differs from the exact approved export.")
        approved_ids = [source_revision]
    else:
        approved_ids = list(approval["included_finding_ids"])
        current_records = {key: record for kind, collection in book.items() if kind != "approval_log"
                           for key, record in collection.items()}
        for effect in approval.get("results", []):
            record_id = effect.get("record_id")
            current = current_records.get(record_id)
            if current and current["history"] and current["history"][-1]["review_revision"] == source_revision:
                approved_ids.append(record_id)
    result = reserve(scope, ledger, preflight, approved_ids)
    session.setdefault("external_actions", {})[project_id] = result.pop("ledger")
    return session, result


def record_external(session, project_id, action_id, receipt):
    _, ledger = external_scope(session, project_id)
    result = external_actions.record(ledger, action_id, receipt)
    session.setdefault("external_actions", {})[project_id] = result.pop("ledger")
    return session, result


def plan(page_id, page, operation, payload, workspace_id=None, sharing=None):
    old = read(page_id, page, workspace_id=workspace_id, sharing=sharing)
    session = old["session"]
    if "session" in payload:
        raise ValueError("Use the session read from the cloud Page.")
    if operation in ("approve-context", "finalize-review", "begin-external"):
        review = payload.get("review", {})
        proposal = payload.get("proposal", {})
        action = payload.get("plan", {})
        project_id = (proposal.get("project_id") or review.get("register_base", {}).get("project_id")
                      or action.get("scope", {}).get("project_id"))
        if project_id in session.get("meeting_deliveries", {}):
            raise ValueError("Finish the approved delivery for this project before changing its state.")
    if operation == "approve-context":
        updated = project_context.approve(session=session, **payload)
        output = {}
    elif operation == "select":
        updated = project_context.select(session=session, **payload)
        output = {}
    elif operation == "finalize-review":
        result = review_gate.finalize({**payload, "session": session})
        updated = result["session"]
        output = {key: value for key, value in result.items() if key != "session"}
    elif operation == "begin-external":
        updated, output = begin_external(session, **payload)
    elif operation == "record-external":
        updated, output = record_external(session, **payload)
    elif operation in ("approve-delivery", "begin-delivery-step", "skip-delivery-step", "finish-delivery"):
        import meeting_delivery

        if operation == "approve-delivery":
            updated, output = meeting_delivery.approve(session, **payload)
        elif operation == "begin-delivery-step":
            updated, output = meeting_delivery.begin_step(session, authorize_external, **payload)
        elif operation == "skip-delivery-step":
            updated, output = meeting_delivery.skip_step(session, **payload)
        else:
            updated, output = meeting_delivery.finish(session, **payload)
    else:
        raise ValueError("Unknown cloud operation.")
    token = encode(updated)
    patch = None
    if token != old["token"]:
        patch = {"page_id": page_id, "stream_kind": "content", "changes": [{
            "block_id": old["block_id"], "expected_hash": old["block_hash"],
            "replacements": [{"old": old["token"], "new": token}],
        }]}
    return {"method": "patch_page" if patch else None, "args": patch,
            "expected_state": MARKER.fullmatch(token)[1], "result_after_verification": output}


def preview_delivery(delivery):
    import meeting_delivery

    return meeting_delivery.preview(delivery)


def main():
    commands = {"preview-create": prepare_create, "create": create, "restore": read, "plan": plan,
                "initialize-live": initialize_live, "preview-delivery": preview_delivery}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=commands)
    args = parser.parse_args()
    try:
        result = commands[args.command](**json.load(sys.stdin))
        print(json.dumps(result, ensure_ascii=False))
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
