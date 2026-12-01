# Session project registers

Project Foundation exposes `register-context` in `project_context.py` with `session`, `project_id`, and optional `analysis_date` (YYYY-MM-DD). Pass the latest helper-returned snapshot for the mode. This returns an updated session with any missing collections backfilled, a revision-bound `base`, the project `book`, the target project’s approved background as `project_context`, and `overdue_action_ids`. An action is overdue when its normalized due date precedes the analysis date and its status is neither Completed nor Cancelled. Missing or unnormalized dates cannot establish overdue. Use the latest returned session for later operations. Accessing an active project by ID does not switch selection.

The optional session `registers` map is keyed by project ID. Each book contains the seven ID-keyed collections and a revision-keyed `approval_log`. Approved context retains its separate revision and schema. Existing version 1 sessions without registers are accepted and are backfilled on project approval, selection or register access. Register history and approval log are in-chat session state. The contract has no file or service storage.

All records have an ID, description, owner, status, created date, last updated date, source reference and history. The table gives the record category, ID prefix, extra fields and default status vocabulary. Text can remain Unspecified. Only a new description is required. Supply dates in YYYY-MM-DD when the full date is known and retain source wording when normalization is not supported.

| Category | Prefix | Additional fields | Default statuses |
| --- | --- | --- | --- |
| `action` | ACT | `due_date`, `priority` | Open, In Progress, Blocked, Completed, Cancelled |
| `risk` | RSK | `probability`, `impact`, `mitigation`, `contingency` | Open, Monitoring, Materialized, Closed |
| `issue` | ISS | `impact`, `priority`, `target_resolution_date` | Open, In Progress, Resolved, Closed |
| `decision` | DEC | `decision_date`, `decision_maker` | Confirmed, Superseded, Revoked |
| `dependency` | DEP | `dependent_activity`, `required_by_date` | Pending, At Risk, Blocked, Satisfied |
| `open_question` | QST | `response_required_by`, `resolution` | Open, Answered, Closed |
| `change_request` | CR | `impact_assessment`, `approval_status` | Proposed, Under Review, Approved, Rejected, Implemented |

IDs start at 001 within a category and project. Retain every record, including completed, closed and cancelled records. There is no delete operation or required transition sequence. Accept evidenced organization-specific statuses. An issue can link to an existing risk in its own project using `related_risk_id`. An approved change request record does not alter the approved project context.

## Review and commit

Add `register_base` from the project snapshot and `register_operations` to the existing meeting gate review payload. A review of project document evidence uses the same payload and gate, with actual source text in `meeting_content` and `register_source` including `kind: "document"` and a `label`. Optional document reference fields are `section`, `page`, `version`, and `draft_status`. Document reviews return the approval record and updated session. Meeting reviews additionally return their approved MOM.

Each operation has a unique review `id` such as U01, `register`, `operation` (`create` or `update`), `values` (changed fields only on update), verbatim `evidence` from source or PM addenda, and a `disposition` using the existing review vocabulary. Updates require `record_id`. Optional keys are `related_risk_id`, `reason`, `finding_ids`, `candidate_ids` and `source_locator` (section and page). Candidate IDs mark an ambiguous match whose pending disposition must be resolved or rejected. Finding dispositions are independent from register operations. Use evidence-supported PM edits and show revised content before confirmation.

Run the existing `review` command and display findings, insights and operation dispositions together. After confirmation of the current revision, call `finalize` with the review, actual confirmation, and latest session. Replace the session only after successful validation and commit. A rejected operation changes no record. A repeated revision, stale context or register book, or invalid batch returns an error without committing any operation. Re-read the latest state, reconcile, and present a new revision. Exact duplicate descriptions are rejected at commit. Combine multiple prospective changes to one record into a single reviewed operation. The skill and PM reconcile semantic duplicates and conflicts before approval. A revision-bound snapshot protects against stale inputs when the host passes the latest session. It does not authenticate or coordinate competing host copies.

When explicitly supplied by the PM, include the approver identity as `register_approver` in the review. Otherwise use the Project Manager role. History records changed fields, old and new values, timestamps, approver and revision, source reference and evidence, and any supplied reason. Show current state by default and history on request. In quick analysis leave all register keys and session out.
