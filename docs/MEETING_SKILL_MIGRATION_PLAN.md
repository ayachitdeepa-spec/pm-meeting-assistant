# Implementation 002 — Meeting skill migration assessment

**Status:** Ready for Product Owner review, 29 November 2026.

## Source baseline

The only `SKILL.md` found within the requested source tree is [Reusable_MOM_Pack/SKILL.md](../../AI_PM_MeetingPack/AI_PM_Meeting_Management_Folders/Reusable_MOM_Pack/SKILL.md). Its header declares **v2.9** and its first changelog entry identifies the **v2.9 corrective patch**. The local modification timestamp is 28 November 2026. The declared version and change history establish the baseline within the inspected folder. Older review and promoted output files are workflow history.

This was a read-only assessment of the instructions, templates, reference material, register headers, handoff schemas, scripts and test coverage. Generated Office files were inventoried with their sidecar metadata. The workflow and connectors were not executed.

## What to preserve

- Use supplied notes or transcripts as primary meeting evidence. Project references can explain roles and context. Keep proposals, conditions and expected dates distinct from confirmed decisions, commitments and completed work. Trace findings to a source statement and flag conflicting or missing evidence.
- Preserve classifications for progress, decisions, actions, risks, issues, blockers, dependencies and open questions. Keep inferred risks visibly provisional. Capture stated ownership, due dates and status only where supported. Keep stated, suggested and PM-confirmed owners distinct.
- Show potential duplicate actions or recurring risks to the PM. For future register writes, require explicit Create, Reuse or Update against the current target, preserve stable IDs and unrelated fields, and confirm the actual result. Denied items belong in the approval audit only. Draft findings can use local labels without allocating official IDs.
- Bind explicit PM dispositions and finalization to the exact reviewed revision and selected destinations. A changed review requires fresh confirmation. Keep finalized minutes immutable. Report independent publication results separately, including pending and failed operations. Before retrying, reconcile prior outcomes to avoid duplicate records and sends.
- Preserve separate authorization to send the exact approved document with the current recipients, subject and body. A change requires renewed approval. Record distribution only after confirmed send. If sending succeeds and logging fails, retry logging only. Resolve an uncertain send before attempting another.

## Comparison with the marketplace scaffold

| Capability | Existing v2.9 | Marketplace today | Proposed migration |
| --- | --- | --- | --- |
| Evidence and classification | A–K meeting record with source references, typed findings and PM verification | Summary, decisions, actions and open questions from supplied notes | Extend the existing draft skill and keep source tracing and validation in its reference files |
| Review and approval | Structured per-finding dispositions and explicit Create MOM, bound to the review hash | Draft returned in chat for human review | Use a structured in-chat table and an explicit confirmation of the displayed revision. Leave official finalization and writes outside the first increment |
| Project context | Reads configured project files and all six registers, with Jira team and destination identifiers | Supplied notes only | Allow optional user-supplied context and register excerpts for advisory review and matching |
| Final record | Required editable Approved DOCX and approval manifest | Draft Markdown | Ask the PO whether DOCX parity is required for first release. If required, qualify it as a separate export capability with artifact integrity checks |
| Publication and distribution | Jira, local CSVs, native Gmail and manual JSON handoffs between ChatGPT and Codex | No connectors or writes | Retain authorization and verification rules. Qualify native integrations separately on each target surface |

## Platform dependencies and consolidation

- The v2.9 review assumes a UI with Approve, Deny, Update, Create MOM and Send MOM controls. The handoff explicitly transfers JSON and document identity between ChatGPT and Codex. A text confirmation can be used for reviewing a displayed draft. Treat authorization for any later write as a separately tested host capability.
- Local execution assumes the legacy project directory layout and six CSV schemas. The two workflow scripts import `fcntl` and use POSIX locking, which blocks direct reuse in native Windows Python. They duplicate locking and atomic-write mechanics, and `record_send.py` imports register helpers from the Create MOM orchestrator. Revisit file storage and locking only if register writes are approved for the plugin.
- Local DOCX generation uses Python and `python-docx`, Office Open XML checks, filesystem paths and hashes. The historic draft DOCX and promotion commands are superseded by direct approved generation. Some code in the older generator is still imported by the approved generator. Reuse the relevant rendering and validation pieces only if DOCX export is approved.
- PDF conversion, reference DOCX styling for PDF, visual promotion and their external tooling belong to the inactive PDF workflow. The SMTP sender and its credential setup are also inactive. The changelog identifies Google Sheets and Apps Script as superseded register approaches.
- The same Jira outcome and CSV update rule appears twice in the final validation list. Register fields are repeated in the skill and hard-coded in the local writer while the skill calls CSV headers authoritative. Use one internal findings model and keep destination field mappings with any future adapter. The risk template also differs from the current register header and should not be used as its write schema.
- The legacy local workflow README can read as though the orchestration script creates Jira tickets. The code consumes results from a separate handoff and reports missing results as pending. Any future Jira adapter must confirm the environment, live assignability and duplicates before an authorized write. A native Gmail adapter must establish exact attachment and send capabilities on the intended surface.
- The orchestrator inserts publishing outcomes into the Markdown used to render the initial Approved DOCX. Keep reviewed minutes and mutable execution receipts distinct in the proposed design. If the approved artifact is required to embed outcomes, define which outcome fields may be added after review and how those additions are authorized.

## File disposition

Paths in this table are relative to the legacy project unless marked **Marketplace**. Dispositions are proposals for a future implementation.

| Disposition | Files | Planned treatment |
| --- | --- | --- |
| Reuse in concept | `Reusable_MOM_Pack/SKILL.md` classification, source, ownership and validation sections | Use the governance and extraction logic as the source for portable reference material. Carry over rules with synthetic examples. |
| Modify | `Reusable_MOM_Pack/MOM_Template.md` and **Marketplace** `skills/draft-meeting-record/assets/meeting-record.md` | Map relevant A–K fields into a concise findings and PM review template. Move the validation checklist to a reference, keep integration receipts separate, and defer Jira-specific columns. |
| Modify | **Marketplace** `skills/draft-meeting-record/SKILL.md` and `references/extraction-rules.md` | Keep the existing entry point and extend it with typed findings, evidence, uncertainty and a review checkpoint. Update the existing plugin package in place in the migration milestone. |
| Modify | `Project_Reference/Project_Context_Template.md`, `Team_and_Roles_Template.md`, and `Distribution_List_Template.md` | Derive blank optional context and role forms from the first two. Strip site, account and filesystem fields from core templates. Defer any distribution form to an approved distribution workflow. |
| Replace | Legacy project, pack and `Project_Reference/README.md` workflow instructions, `Risk_Register_Template.csv` | Document the new workflow in the marketplace and skill. Use the official register headers as mapping references if a future adapter is needed. |
| Replace | `workflow_handoff/{review_data,pm_decisions,execution_result,send_result}.schema.json` and its README | Derive a minimal review model with findings, evidence, revision and dispositions. Defer execution and send contracts until needed. Keep project configuration and connector payloads out of core review fields. |
| Replace for initial migration | `workflow_tools/create_mom.py`, `record_send.py` and workflow README | Preserve reconciliation, idempotency and audit rules in the design and tests. Revisit only for approved adapters with cross-platform behavior and clear ownership of connector outcomes. |
| Defer for separate export capability | `docx_tools/generate_approved_mom_docx.py`, rendering helpers in `generate_mom_docx.py`, and `DOCX_WORKFLOW.md` | Use as references if editable DOCX is required. Qualify final-only generation, exact-version binding and immutable retries independently. |
| Replace as test inputs | `Sample_Meeting_Notes.md`, `Sample_MOM_Output.md`, `Test_Inputs/`, and `workflow_tools/tests/` | Use scenarios or assertions as design references. Write new synthetic fixtures and retain tests for approvals, ambiguity, duplicates, isolation and retries as appropriate to the increment. |
| Exclude from plugin | Populated `Project_Reference/{Project_Context,Team_and_Roles,Distribution_List}.md`, all six `Project_Data/` registers and logs, and `MOM_Output/` documents and sidecars | Keep these as internal project records. Even the header-only risk register belongs to the source project. |
| Exclude from plugin | `email_tools/`, `pdf_tools/`, `pdf_assets/`, `docx_tools/promote_approved_mom_docx.py`, the legacy review-generation entry point, caches and OS metadata | Omit inactive email/PDF paths, historical promotion workflow and generated files from the package. |

## Confidentiality boundary

The source contains project-specific names, scope and delivery details, directory and file paths, team mappings, Jira keys and account IDs, recipient addresses and defaults, approval and distribution audit information, and document metadata. The skill itself embeds project identity and account mappings. A local SMTP environment file is present and was left unopened. Treat existing samples and test handoffs as internal until independently sanitized. Create fresh fixtures with fictional project details and identifiers. Before any release, inspect packaged text, JSON, document properties and packaged file lists for private data, credentials and accidentally included output.

## Portable architecture and migration sequence

1. **Approve the first increment.** Confirm mandatory meeting fields, the meaning of PM approval, whether editable DOCX is a release requirement, and the scope of the synthetic pilot.
2. **Extend one draft skill.** Keep `SKILL.md` focused on inputs, producing findings and presenting review. Keep classification and evidence rules under `references/` and the Markdown review template under `assets/`. The review should link evidence to each finding and make Approve, Deny or Update explicit per finding. The first increment ends in chat with a reviewable record and no official writes.
3. **Verify the draft on target surfaces.** Use fresh synthetic inputs to test conditional statements, unsupported owners and dates, conflicts, inferred risks, recurring items, stale approval and instructions embedded in notes. Record results separately for Codex and ChatGPT Work, with Windows verification tracked separately. Assess Claude packaging and behavior when that target enters scope.
4. **Revisit export and publishing after separate approval.** If needed, add independently testable export, register and native Jira/Gmail capabilities. Maintain approval binding and audit receipts per destination, separate authorization for sending, no duplicate side effects on retry, and explicit pending states when capabilities or data are missing. The portable review skill remains usable independently of those capabilities.

The Product Owner should decide the launch fields and whether to retain the full A–K structure, the approval record required for a pilot, DOCX parity, and whether register or connector writes belong in a later milestone. Set real-data access and retention rules, and approve the release audience before external distribution.
