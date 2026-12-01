# PM Meeting Assistant v0.6.0 accepted synthetic pilot MVP

## Release and verification

**Frozen and accepted on 1 December 2026. Implementation 008A is closed.**

All 50 automated tests passed on 30 November 2026.

- The active local profile reports v0.6.0 installed and enabled. The installed files match the source. The frozen v0.5.0 and v0.4.1 rollback marketplaces are retained.
- The approved personal training Page passed native creation, owner-only sharing verification, guarded updates and readback across the three-meeting Harbor Library Move scenario. Restoring the Page retained all seven registers and ACT-001’s three changes. The same Page holds separately identified simulated Jira create and update receipts and a simulated Gmail receipt for the exact Word MOM.
- Native Jira read succeeded in Scrum, and the connected Gmail sender identity could be read. Jira and Gmail mutations were simulated. Live connector writes, email delivery, and real-data storage still need acceptance.
- Excel workbook and editable Word export round-trips have automated coverage. The Word exporter also passed a LibreOffice rendering check. See the checklist below for desktop checks.

- Product Owner desktop acceptance, step 1: **Passed (reported)**. A fresh chat restored Harbor Library Move in Training mode with all seven registers, ACT-001’s original and revised due dates and completion, and all three simulated connector receipts. The read-only check made no changes.

- Product Owner desktop acceptance, 008A onboarding and selection: **Passed (reported)**. Harbor Library Annex was approved with seven empty registers and an unspecified go-live. Harbor Library Move remained selected with go-live on 18 December 2026.

- Product Owner desktop acceptance, 1 December meeting: **Passed (reported)**. One approved MOM revision created ACT-001, RSK-001, DEC-001, DEP-001, QST-001 and CR-001.

- Product Owner desktop acceptance, 7 December meeting: **Approved updates passed (reported)**. ACT-001 retained both deadlines and the reason, RSK-001 materialized, and ISS-001 was created and linked to RSK-001. The packing crew suggestion remained in the MOM. The initial review flagged ACT-001 as overdue against the approved 4 December deadline.

- Product Owner desktop acceptance, 11 December meeting: **Passed (reported)**. The review flagged ACT-001 as overdue before approval. Approval completed ACT-001 and cleared the flag while preserving Lena and the revised deadline in the register. DEP-001 remained Pending and QST-001 remained Open. The MOM left owner, due date and actual completion date unspecified where the meeting evidence did not establish them.

- Product Owner desktop acceptance, read-only agenda: **Output passed (reported)**. The agenda cited the linked dock risk and issue, pending permit, open loading-hours question, Saturday shift proposal and entrance decision. It treated the 18 December go-live impact as conditional and showed no overdue actions. The response contained no register operations. A before-and-after register comparison was not supplied.

## Install and roll back

From the marketplace root, run `codex plugin marketplace add .` if needed, then `codex plugin add pm-meeting-assistant@ai-pm-marketplace`. Verify that `codex plugin list --marketplace ai-pm-marketplace --available --json` reports v0.6.0 installed and enabled. Fully quit and reopen ChatGPT desktop and start a fresh chat. Run the regression suite with `python3 -B -m unittest discover -s tests -v`.

For rollback, remove PM Meeting Assistant and its registered marketplace, add the frozen `releases/0.5.0` or `releases/0.4.1` directory as the marketplace, reinstall, and verify the intended version. Start a fresh chat. Preserve the newer cloud Page and workbooks so they remain available in v0.6.0.

## Final desktop acceptance

The Product Owner confirmed that the Excel register workbook and the approved Word MOM both downloaded, opened in their desktop applications, and were editable. Excel import round-trip coverage comes from the existing automated suite. See the [008A acceptance checklist](../tests/SMOKE.md#implementation-008a-desktop-acceptance).

The installed v0.6.0 release and frozen v0.5.0 and v0.4.1 rollback packages are preserved.

## Limits and deferred work

- Cloud persistence was validated for synthetic training data only.
- Live Jira reads passed. Jira creates and updates passed simulation. Live writes remain unverified.
- Gmail distribution passed simulation. Live sending and inbox delivery remain unverified.

The native workbook connector does not provide the guarded snapshot commits needed by project persistence. The Page is the authoritative cloud state and Excel is the editable interchange. The v0.6.1 candidate allows explicitly approved owner-only personal Pages for live-mode execution. Use synthetic data for provider acceptance. Storing real project data requires a separately approved data-handling and retention policy. The plugin records that policy reference and relies on organization controls for enforcement.

Native Jira edits lack conditional compare-and-set, so live updates require a verified exclusive write window. An authorized operator can use the reviewed before-and-after field values when that window is unavailable. Native Gmail sends require the exact separately approved message and Word attachment. If the desktop cannot transfer the attachment, provide the approved Word file and exact message for manual sending. A connector response confirms submission. Inbox delivery requires a separate check.

## v0.6.1 personal Plus candidate

The personal Page is the canonical project store and execution ledger. Users explicitly authorize an empty owner-only Page and its permitted data policy before use. Fresh native sharing checks, guarded writes, reservations and receipt verification apply. The existing workspace path remains compatible. Identical MOM distributions require an explicit resend linked to a confirmed prior action. The conversational Approve, Deny and Update workflow uses the existing revision gate.

The frozen v0.6.0 marketplace is available under `releases/0.6.0/`. To roll back, remove the active candidate and local marketplace registration, add that directory as the marketplace, and reinstall. Do not open new personal live snapshots with v0.6.0. A provider call requires exact separate PM approval. Synthetic fixture tests validate dispatch and receipts without external writes.
