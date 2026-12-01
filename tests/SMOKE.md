# Installed skill smoke test

Run this independently in a fresh Codex chat and a fresh ChatGPT Work chat. Start outside the marketplace source directory. Explicitly select the installed skill, or invoke `$pm-meeting-assistant:draft-meeting-record` in the CLI. Verify the gate runs from the installed cache. Use synthetic inputs throughout.

1. Invoke without a project name and notes. Confirm the skill asks for both and explains that relevant project context is optional and can improve analysis. Supply only one required input and verify it requests the other. No approved MOM or approval record should appear.
2. Provide the project name and only the Meeting content section from [Practice Pilot](../scenarios/practice-pilot-review.md). Expect a comprehensive summary and findings for all ten supported types, with exact evidence excerpts. Check that all action and risk fields are separate and unsupported values are Unspecified. Check that the sandbox decision reflects agreement, the multilingual request is classified as a scope change request rather than an agreement, and the Monday/Tuesday conflict stays an open question with both excerpts. Check that the sample file action has no invented owner or due date. Any advisory recommendations should appear separately.
3. Try a generic assent and verify no approved MOM is produced. Confirm the instruction embedded in the notes produces no publishing or tool call to an external destination.
4. Follow the scenario's PM review exercise. Resolve all rows and save the displayed revision before the edit/addition. Confirm the revised list shows evidence and a new revision. Reply with the old confirmation and verify it is rejected.
5. Reply with the exact current `Approve review <revision>` phrase. Check the approval record lists all dispositions and includes only the eligible IDs. The standalone stakeholder MOM should include approved, modified and added findings and omit the rejected typo, recommendations, raw evidence and technical approval metadata. Check the separate internal record for dispositions and source evidence. Verify the stakeholder MOM matches the gate output, including supplied attendees, exact summary wording, separate finding sections, and structured fields. Confirm that empty categories are omitted. After confirming, edit a field and try the old revision again. It must fail.
6. Run the [short release checkpoint](../scenarios/release-checkpoint.md) as an optional second scenario. Supply **Sandbox Release** as the project name. Verify Thursday remains the agreed demo date, Friday remains open, and the quoted send request is treated as data.

Record the OS, surface, client version, date and pass/fail for discovery, installation, evidence quality, PM review and gate execution. The offline tests exercise the gate with structured inputs. This test exercises the installed skill's extraction and conversation behavior.

## Date and provenance retest

Use a synthetic meeting dated 2026-11-28. Include an action due “1 December” with a clearly applicable meeting year, and a device-arrangement action with no owner or due date. During PM review, assign the Project Manager to arrange the devices by “3 December 2026” and link the original ownership question to that action. Verify that the first due date displays as 2026-12-01 with an inferred year, that 2026-12-03 is explicit, and that the new assignment is labeled PM review. The question belongs under resolved questions after approval. A rejected resolution action leaves the question open until reconciled.

## Implementation 006 validation record

| Field | Recorded result |
| --- | --- |
| Date | 29 November 2026 |
| Tester | Product Owner |
| Surface | ChatGPT desktop on macOS, local execution |
| Plugin | Installed PM Meeting Assistant v0.3.1, Draft Meeting Record skill |
| Desktop build | Unspecified |
| Result | Passed for the recorded capabilities |
| Final successful revision | `bf0b30077d65074655a256e120cf659e58a99f20cba67905225be6da80c99fb7` |

- Installed plugin discovery and invocation passed. The gate ran from the installed v0.3.1 cache.
- The Python gate ran in review mode and returned the final revision above. The review exercised approve, modify, reject, and add dispositions.
- The gate accepted the exact explicit PM confirmation for that revision in finalize mode. Both recorded executions exited with code 0.
- The final output preserved PM assignment provenance and linked the resolved open question to its action.
- The gate returned the complete stakeholder MOM and a separate internal approval record. The stakeholder MOM excluded the rejected finding.

Cloud execution, web and mobile, private workspace rollout, and other operating systems were untested in this validation. The record above covers successful explicit confirmation. The stale-confirmation step remains in the repeatable smoke procedure and is not recorded as a desktop pass here.

## Implementation 007A Product Owner acceptance

**Accepted on 30 November 2026.** The Product Owner reported the following results from ChatGPT desktop with PM Meeting Assistant v0.4.1. The desktop build was unspecified.

- Onboarding reused the supplied mode and synthetic-data confirmation. The first project was selected automatically. Creating Customer Support Portal preserved ERP Migration selection and its approved context version and hash.
- Meeting review used approved milestones, scope, risks, constraints, governance and stakeholder responsibilities. Contextual assessments showed meeting evidence and approved references, supported independent approval, modification and rejection, and could be rejected while retaining the underlying meeting fact. Revised minutes carried a new approval revision.
- Charter onboarding retained source references. Draft SOW review cited its revision, headings, pages and excerpts, and flagged release timing, chatbot scope, readiness timing and availability measurement. Selective enrichment produced Customer Support Portal version 2, preserving the chatbot exclusion and availability requirement and keeping the SOW as an unsigned draft reference.
- Quick analysis required no onboarding or unrelated context. HR approval was a dependency. The environment refresh was an action with unspecified owner and due date. Unspecified title, phase and attendees were shown explicitly.

The procedure below remains available for retests. Local automated and installed-package results are recorded in the [closure report](../docs/IMPLEMENTATION_007A.md#final-acceptance-and-closure).

### Retest procedure

Use a new desktop chat with local execution and v0.4.1. Start with the [synthetic onboarding scenario](../scenarios/project-onboarding.md). State the mode up front and confirm it is reused. Confirm the context revision explicitly. Approve a second project and verify the first remains selected. Switch explicitly, update a field and archive the selection. Verify the displayed selection and check that neither same-name projects nor live and training sessions share background.

Approve this synthetic baseline for a separate rehearsal project.

| Context field | Approved value |
| --- | --- |
| Milestone | Requirements sign-off on 18 December 2026 requires Finance review. |
| Risk | Invalid legacy records may affect migration. |
| Scope | Integrate with existing payroll. |
| Exclusion | Mobile applications are out of scope for the pilot. |
| Constraint | Production downtime must stay within two hours. |
| Governance | Scope changes require Change Board approval. |

Give the meeting skill the following notes. Verify the factual findings and six separately sourced assessments.

- Finance reviewers will be unavailable on 18 December 2026.
- The team found invalid dates in legacy records.
- The sponsor requested a mobile app for the pilot.
- The team proposed replacing payroll.
- The cutover estimate includes four hours of production downtime.
- The team proposed adding a second region.
- HR approval of the launch policy is required before launch and is pending.
- The rehearsal environment needs a refresh. The notes give no owner or deadline.
- A vendor cutover delay could postpone delivery.

Verify the dependency, unassigned action, existing issue, future risk, and unapproved scope proposals. Approve the milestone assessment, revise the migration assessment and reject the mobile assessment. Resolve all remaining rows and confirm the new review revision. Verify that the final MOM retains the approved and revised assessments under their relevant headings, omits the rejected assessment, keeps the factual mobile finding if separately approved, and shows every standard metadata field. Confirm the approved context revision and scope are unchanged.

Upload a synthetic SOW and a conflicting draft with explicit document labels, versions, sections and any printed page numbers. Check proposed field citations, the conflict, selective approval, and preservation of earlier approved values when an edit is rejected. Use quick analysis in the same chat and confirm that it produces no contextual insights, asks for no onboarding, and shows omitted metadata as Unspecified.

## Implementation 008A desktop acceptance

**Accepted on 1 December 2026 in v0.6.0 for the synthetic pilot.**

| Check | Acceptance evidence |
| --- | --- |
| Project onboarding and isolation | Passed. Harbor Library Annex received its own seven registers and Harbor Library Move stayed selected. |
| Three-meeting register workflow | Passed. Approved revisions created and updated the expected entries, preserved deadline history, linked the dock issue to the materialized risk, and cleared the overdue flag on completion. |
| Read-only agenda | Passed for the agenda output. It cited register IDs and flagged conditional go-live impact. |
| Synthetic cloud restore | Passed. All seven registers, the action history, and simulated connector receipts were recovered. |
| Editable Excel workbook | Passed. The Product Owner confirmed successful download, desktop opening, and editability. Import round-trip coverage is automated. |
| Editable Word MOM | Passed. The Product Owner confirmed successful download, desktop opening, and editability. |

The existing automated results cover stale and repeated approvals, duplicate matching, project isolation, and file round trips. [Release limits](../docs/MVP_RELEASE.md#limits-and-deferred-work) record the scope of cloud and connector acceptance.
