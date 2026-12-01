# Project context contract v1

The session snapshot contains `schema_version: 1`, a generated UUID `session_id`, a `mode` of `live` or `training`, an ID-keyed `projects` object, and a nullable `selected_project_id`. A project snapshot carries its UUID `project_id`, mode, active or archived status, sequential `version`, hashed `revision`, approved `context`, and `approval` identifying the confirmed review and resulting context revisions. Names and aliases are display values and can repeat. Selection uses IDs. Approving a new project selects it when the session has no selection and otherwise preserves the current selection. Archived projects remain visible for the session and cannot become meeting context.

A context field contains `state` of `known`, `missing` or `conflict`. Known entries have a `value`. Conflicts carry two or more `alternatives` and no confirmed value. Missing entries carry no value. Known and conflicting entries cite one or more exact excerpts in `evidence`, each with `source_id` and `excerpt`. Document citations may also include `document_name`, `document_version`, `draft_status`, `section`, and `page` as text when available. Supply the document name with any structured locator. The meeting handoff includes these citations in `document_sources` for relevant known fields when present. Use locators such as `Brief § Scope` or `PM reply 2` as source IDs. Text values may preserve original date wording. Team values are arrays of objects with required `role` and optional `name`. Other list fields take arrays of text.

The supported keys are `name`, `project_manager`, `description`, `objectives`, `scope`, `methodology`, `phase`, `planned_start`, `planned_end`, `milestones`, `deliverables`, `team`, `stakeholders`, `distribution_preferences`, `documents`, and `integration_preferences`. Optional assessment context also supports `exclusions`, `risks`, `issues`, `dependencies`, `constraints`, `governance`, and `responsibilities` as arrays of text. Only the name or alias and mode are required. Use titles or other minimal document references instead of duplicating document contents. The mode is fixed for the session.

## JSON command inputs and results

| Command | Inputs | Result |
| --- | --- | --- |
| `start` | `mode` | Empty session |
| `propose` | `session`, `changes`, `sources`, `approach`, optional `project_id` and `archive` | Proposal with assigned or existing project ID and base revision |
| `review` | `session`, `proposal`, `sources` | Review revision |
| `approve` | `session`, `proposal`, `sources`, `confirmation` | Updated approved session |
| `select` | `session`, `project_id` | Session with new active selection |
| `meeting-context` | `session`, `project_id` | Approved name, ID, mode, revision and relevant known background for the explicitly selected project |

The approach is `quick`, `guided` or `document`. Changes are keyed by context field. Each change has an `entry` and `disposition` of `pending`, `approve`, `modify`, `reject` or `add`. Sources are a map from locator to actual supplied text. The proposal binds the current approved version of its target. Keep the last helper-returned state and pass it explicitly for every operation. Never pass the proposal as approved context.

The format separates state from transport. This milestone uses the current conversation and stateless JSON input/output without file writes. Implementation 008 will add downloadable project packs and persistent workspace storage. The helper validates structure, evidence matching and revision consistency. Human message origin, document access, semantic extraction and conversation continuity are supplied by the host. A hash binds content to a review and does not authenticate a copied or externally modified snapshot. Trust only state returned by this workflow in the current conversation.

Project approval and selection backfill missing session register collections. See [session project registers](PROJECT_REGISTERS.md) for the optional registers mapping and `register-context` command.
