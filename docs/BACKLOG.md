# Implementation backlog

| Priority | Item | Acceptance |
| --- | --- | --- |
| Complete | Assess ChatGPT Work distribution for frozen v0.3.1 | Document direct local desktop installation, private workspace options, and runtime requirements in the compatibility matrix. |
| Complete | Qualify v0.3.1 in local ChatGPT desktop on macOS | Product Owner accepted the installed skill and gate workflow. See the [validation record](../tests/SMOKE.md#implementation-006-validation-record) for scope. |
| P1 | Qualify Work Cloud or private workspace rollout if approved | Select GitHub import or private ZIP, verify role access and repeat the gate smoke test in the intended execution mode. Preserve the frozen package. |
| Complete | Migrate core meeting logic and PM review | Evidence-linked findings, structured review, approval record and approved-findings-only draft. Offline functional tests use synthetic data. |
| Complete | Accept session onboarding and contextual meeting review in v0.4.1 | Product Owner desktop acceptance and local technical verification recorded in the [closure report](IMPLEMENTATION_007A.md#final-acceptance-and-closure). |
| Complete · 008A | Accept the v0.6.0 synthetic pilot MVP | Desktop acceptance complete, including Excel and Word editability. See the [release closure](MVP_RELEASE.md#final-desktop-acceptance). |
| Delivered in pilot · 008B | Editable Excel register interchange | Export editability accepted on desktop. Import round trips covered by automation. Broader portable project packs remain deferred. |
| Delivered for synthetic pilot · 008C | Approved Page persistence | Guarded save and restore validated for synthetic data only. Real-data workspace qualification, access and retention remain deferred. |
| Complete for pilot | Editable Word MOM export | Product Owner verified download, desktop opening and editability. Existing automation covers content and revision binding. |
| P1 | Expand synthetic evaluation | Run broader meeting examples on target surfaces and document evidence and classification quality. |
| P1 | Plan Claude Code packaging | Agree on target surface, add its catalog and packaging as needed, then validate installation and skill execution. |
| Deferred live acceptance | Native Jira and Gmail writes | Live Jira reads passed. Jira creates and updates and Gmail distribution passed simulation. Live provider writes and Gmail delivery remain unverified. |
| P2 | Decide on distribution | Obtain brand, license, audience and release approval before external publishing. |
| P2 | Qualify register writes and persistent storage separately | Obtain authorization for official records, reconciliation, audit, access and retention before testing writes. |

## Shared requirement for 008B and 008C

PMs must be able to access, edit, and share project registers independently of ChatGPT. Evaluate native spreadsheet capabilities for these workflows before choosing the storage architecture for portable project packs and persistent workspaces. Verify that the chosen approach preserves stable record IDs, provenance, and project isolation when registers are edited outside ChatGPT.

## Non-blocking observations from Implementation 006

| Observation | Acceptance for future work |
| --- | --- |
| A task missing an owner or due date can be captured only as an open question. | Track a supported task as an action where appropriate. Mark missing fields Unspecified and retain any associated open question for reconciliation. |
| The editable Word MOM needs structured action and risk sections. | Use editable tables for actions and risks in the Word MOM. |
| Stakeholder communications need a consistent professional tone. | Use professional third-person language in stakeholder communications. |


## Non-blocking observations from Implementations 007 and 007A

- Ensure approved progress findings appear consistently in the Project Progress section.
- Classify future resource unavailability as a dependency or risk where the evidence supports it.
- Keep governance findings under a relevant governance or decision section.
- Improve classification of unfinished acceptance criteria based on their role in the meeting.
- Evaluate consolidating contextual assessments under relevant MOM sections to reduce section fragmentation.
