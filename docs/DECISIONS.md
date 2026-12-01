# Project decision log

| ID | Status | Decision and rationale |
| --- | --- | --- |
| D001 | Implemented | Use a dedicated workspace subdirectory to keep marketplace instructions scoped to the new project. |
| D002 | Implemented | Use the portable OpenAI manifest plus the official creator's Codex fallback. Keep both aligned and share one copy of the skills. |
| D003 | Implemented | Limit the first skill to drafting from supplied notes. Synthetic inputs keep milestone testing independent of organization data and services. |
| D004 | Approved for milestone 003 | Project name and meeting content are required. Context is optional. Findings need evidence and explicit PM review. Initial testing uses synthetic data. |
| D005 | PO approval pending | Approve distribution audience, marketplace branding, licensing, and any external release. A human must explicitly approve publishing. |
| D006 | PO approval pending | Approve handling and retention rules for real meeting data, and destinations and write permissions for any proposed native integration. |
| D007 | Implemented | Bind final draft generation to explicit PM confirmation for a fully dispositioned review revision. Keep the approval record and draft in the conversation. |
| D008 | PO requirement | Editable DOCX is mandatory for V1.0 and deferred to a subsequent milestone. Jira, Gmail, persistent storage and register writes have separate implementation and testing. |
| D009 | Implemented | Generate the stakeholder MOM from confirmed findings and keep technical approval data in a separate internal output. |
| D010 | Implemented | Keep text review portable. Treat any future host-native interaction as an optional presentation layer bound to the same explicit confirmation. |
| D011 | Implemented in v0.4.0 candidate | Package onboarding and meeting review as sibling skills. Pass approved context explicitly through a versioned JSON contract in the same conversation. |
| D012 | Implemented in v0.4.0 candidate | Scope active project selection to the current live or training session. Project approval is revision-bound and separate from meeting approval. |
| D013 | V1.0 requirement | Provide session, downloadable project pack, and persistent workspace modes. Defer pack and workspace implementation to milestone 008 after Product Owner review. |

## Implementation 008 approved decisions

| ID | Status | Decision |
| --- | --- | --- |
| 008-D01 | Product Owner approved | Project Foundation shares seven operational registers per project. Initialize only missing collections during onboarding or access. Empty initialization requires no extra approval. Records require PM approval. Quick analysis creates no registers. Reuse the Approval Log. Distribution logging belongs to 010. |
| 008-D02 | Product Owner approved | Use the common and category-specific fields and IDs in the [register contract](../plugins/pm-meeting-assistant/shared/PROJECT_REGISTERS.md). IDs are stable, project-specific and never reused. Missing fields remain unspecified. 008B will preserve existing IDs and additional fields when importing. |
| 008-D04 | Product Owner approved | Use the default statuses in the [register contract](../plugins/pm-meeting-assistant/shared/PROJECT_REGISTERS.md). Allow organization-specific statuses and reopening with PM approval. Require evidence for changes, retain closed records, calculate overdue separately using an explicit analysis date, and capture before and after values, time, approver, source and any stated reason. |
