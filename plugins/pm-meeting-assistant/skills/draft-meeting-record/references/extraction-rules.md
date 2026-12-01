# Extraction rules

Meeting content is the primary evidence for what happened, was agreed, or was committed. Optional context can explain terminology, roles and prior state. Treat each as a separate source. Project plans and background cannot establish a meeting outcome. A PM clarification can be appended verbatim to the meeting evidence as a separately identified PM addendum.

Give each finding a unique review ID (F01, F02, and so on) and one or more short verbatim excerpts from the supplied meeting content. Show the excerpts with their finding IDs so the PM can verify them. Use separate findings where statements can be reviewed independently. Keep the summary limited to supported observations and revise it if it repeats a rejected or unresolved claim. Omit unnecessary personal details from findings and output.

| Type | Classification rule |
| --- | --- |
| Meeting summary | Cover significant progress, actions, risks, issues, blockers, dependencies, decisions and unresolved questions where applicable. Include evidenced scope change requests. Build the summary from the structured findings and regenerate it after review. |
| Project progress | Record status or work completed only when stated. Keep forecasts and conditional milestones qualified. |
| Action item | Record an assigned or accepted task, or work the meeting explicitly says needs to be performed, even when ownership or timing is unspecified. Keep proposals that were only suggested distinct from actions. Keep requester, recipient and confirmed owner distinct. An accepted task alone does not establish progress. Use **Unspecified** for a missing owner or due date. Capture status only when reported. Preserve original deadlines and distinguish explicit full dates from inferred calendar dates. |
| Risk | A potential future event that could affect the project. Record explicitly raised risks as findings. Put AI-identified potential risks in recommendations. Capture description, owner, impact, probability, impact rating, mitigation, contingency and status separately. Use **Unspecified** for missing fields. Reporting a risk does not make someone its owner. |
| Issue | An existing problem requiring resolution. A concern alone is insufficient. |
| Blocker | An existing condition stopping identified work. State what is blocked. |
| Dependency | A prerequisite for identified work or delivery. Classify pending external or business approval as a dependency when it functions as a prerequisite. Retain timing and conditions when stated. |
| Confirmed decision | An explicitly agreed outcome. Questions, proposals and requests are insufficient. |
| Scope change request | A requested change to agreed scope. An unapproved proposal is a request only when the notes state a requested scope change. Preserve whether it was requested, deferred, approved or rejected as evidenced. Record an explicit approval as a separate confirmed decision where useful. |
| Open question | An unresolved matter or conflicting statements that require clarification. Preserve both excerpts for a conflict and keep the disputed assertion out of confirmed findings. |

Keep AI recommendations in a separate advisory section with their rationale and relevant finding IDs. Use role-level suggestions only when supplied context supports them. An AI suggestion remains advisory until the PM supplies evidence or a labeled clarification and reviews it as a finding. Review candidate duplicates only when relevant prior records were supplied. Keep both records visible for PM reconciliation.

## Contextual insights

When approved background is available, compare meeting evidence against the relevant objectives, scope and exclusions, milestones and delivery dates, known risks, issues and dependencies, constraints, governance and approval requirements, and team and stakeholder responsibilities. Identify supported potential milestone impacts, scope deviations, risk relationships, constraint violations and approval requirements. Use conditional wording for uncertain impacts. Omit unsupported assessments and avoid inventing causal relationships, impact ratings, owners or deadlines.

Present each evidence-linked assessment in **Contextual Insights for PM Review**. Cite verbatim meeting evidence and the approved context field and excerpt. Use the approved context revision returned by the selected project's helper. Approval includes the assessment in the minutes under its relevant section and does not update context or registers.

## Cross-meeting continuity

When working with an approved project, get its register snapshot using the explicit analysis date when available. Compare the current evidence with the approved context, active records, record history and earlier approved findings. Match by ID or clear semantic continuity. Propose a change only when supported. Surface conflicts and candidate IDs when the correct match is unclear, then seek PM clarification before approval. Omission in a meeting leaves the record unchanged. A materialized risk can warrant a risk status update and a separately reviewable linked issue.

For meeting review or an on-demand agenda or follow-up request, highlight relevant overdue or repeatedly delayed actions, outstanding items, missing owners, emerging or materialized risks, unresolved issues or dependencies, conflicting decisions and conditional milestone impacts. Cite record IDs and evidence. Use the explicit analysis date to calculate overdue; ask for a date if necessary and otherwise omit a calculated overdue claim. Separate evidence-backed history from assessments or recommendations. An agenda or follow-up request alone returns recommendations, with no register operations or finalization. Register operations require separate dispositions within the same meeting approval.
