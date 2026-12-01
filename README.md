# AI PM Marketplace

A local catalog of reusable project-management skills. PM Meeting Assistant v0.6.0 extracts evidence-linked findings, guides explicit Project Manager review, and generates an approved minutes of meeting (MOM) from confirmed findings.

## v0.6.0 accepted synthetic pilot MVP

Use the [MVP release and desktop acceptance guide](docs/MVP_RELEASE.md) for installation, rollback, and verification status.

## Session-based project registers

The release includes seven shared project registers, cross-meeting follow-up, and one revision-bound approval for the minutes and selected register changes. Existing project context retains its separate revision. Quick analysis still works without a project. See the [register contract](plugins/pm-meeting-assistant/shared/PROJECT_REGISTERS.md) and [008A verification report](docs/IMPLEMENTATION_008A.md).

## Use the skill

Supply a **project name** and **meeting content**. Relevant project context is optional and can improve interpretation of terminology and roles. The skill extracts supported meeting details and flags gaps. It covers summary, progress, actions, risks, issues, blockers, dependencies, confirmed decisions, scope change requests, and open questions.

Review evidence and approve, modify, reject, or add findings. The skill displays changes and the current revision. Reply with the exact displayed approval phrase after all findings have dispositions. The bundled Python 3 gate produces two outputs in chat, an approved stakeholder MOM and a separate internal approval record. The stakeholder MOM preserves supplied metadata, confirmed summary wording, and all approved sections and fields. Evidence excerpts stay internal, with source locations available in the MOM if selected during review. Publishing requires separate approval for the exact content and destination. The v0.6.0 candidate can export an editable DOCX from the approved result.

## Layout

- `.agents/plugins/marketplace.json` is the local catalog.
- `plugins/pm-meeting-assistant/` contains both manifests and the `draft-meeting-record` skill, including its templates, references, and in-memory review gate.
- `scenarios/` contains synthetic training inputs. `tests/` contains automated gate and structure tests plus the installed-skill smoke test.
- `AGENTS.md` and `docs/` contain project instructions, decision log, backlog, compatibility matrix and migration assessment.

## v0.4.1 corrective release — session onboarding and contextual insights

The accepted workflow baseline is v0.3.1. Session onboarding, introduced in v0.4.0, uses the `project-onboarding` skill in the same plugin. It offers new project setup, continuation, quick meeting analysis, and synthetic training. A project name or alias and a live/training choice are required for project setup. The quick analysis path still takes just a project name and meeting content.

Quick setup uses the required fields. Guided setup offers optional questions, and document setup proposes sourced fields from approved uploads. Review the fields, resolve their dispositions, and confirm the displayed project-context revision explicitly. The first project approved with no current selection becomes selected. Later approvals preserve the selection until the PM requests a switch. A context-aware review shows evidence-linked assessments separately from meeting findings. Context stays in the same conversation and is separated by project ID and mode. Meeting discussions can inform proposed edits through a separate review.

The [versioned contract](plugins/pm-meeting-assistant/shared/PROJECT_CONTEXT.md) defines the JSON passed between skills. Downloadable packs and existing register import/export are scheduled for 008B. Persistent workspaces are scheduled for 008C. Session, pack, and workspace modes are all required for V1.0.

### Product Owner pilot

Use a disposable Codex profile to keep the accepted active-profile install available. Follow the local install commands below from the marketplace folder and verify that the disposable profile reports the intended version. Start a fresh chat from that profile, invoke `$pm-meeting-assistant:project-onboarding`, and follow the [synthetic onboarding scenario](scenarios/project-onboarding.md). In the same chat, invoke `$pm-meeting-assistant:draft-meeting-record` after selecting a project, then repeat quick analysis without context. Verify each context approval is separate from meeting approval. Review the [compatibility limits](docs/COMPATIBILITY.md).

For a disposable profile, set `CODEX_HOME` in a dedicated terminal before installing. On macOS or Linux use `export CODEX_HOME="$(mktemp -d)"`. In PowerShell use `$env:CODEX_HOME = (New-Item -ItemType Directory -Path (Join-Path ([System.IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString()))).FullName`. Sign in to Codex in that profile if prompted. Close that terminal after testing to return to the standard profile in new terminals.

## Local installation and testing

Run these commands from the marketplace folder with Python 3 and Codex CLI installed. The skill also needs Python 3 execution on the host for review and draft generation. The marketplace add command registers the directory as a local marketplace in the selected Codex profile.

### macOS and Linux (Bash or zsh)

```sh
python3 -B -m unittest discover -s tests -v
codex plugin marketplace add .
codex plugin list --marketplace ai-pm-marketplace --available --json
codex plugin add pm-meeting-assistant@ai-pm-marketplace
```

### Windows (PowerShell)

```powershell
py -3 -B -m unittest discover -s tests -v
codex plugin marketplace add .
codex plugin list --marketplace ai-pm-marketplace --available --json
codex plugin add pm-meeting-assistant@ai-pm-marketplace
```

If the Python launcher `py` is unavailable and `python --version` reports Python 3, replace `py -3` with `python`.

Installation of v0.3.1 was verified on macOS with Codex CLI 0.139.0. The v0.3.1 installed gate generated the complete synthetic sample from outside the marketplace folder. Earlier fresh-session invocation of v0.3.0 used the desktop-bundled CLI 0.171.0-alpha.13.2. Windows and Linux installation remain unverified. For a disposable CLI profile, set `CODEX_HOME` to a temporary directory before running the Codex commands.

### Retest the installed skill

Verify that `codex plugin list --marketplace ai-pm-marketplace --available --json` reports the intended version, installed and enabled. Use **v0.6.0** for MVP acceptance and the frozen **v0.4.1** package for baseline retests. For a development update from this local catalog, repeat the install command. If the old version persists, remove this plugin with `codex plugin remove pm-meeting-assistant@ai-pm-marketplace` and install it again.

Start a **new** Codex session after installation. Launch it from an empty folder outside this repository, choose a model available to your account, and invoke `$pm-meeting-assistant:draft-meeting-record`. Paste the synthetic notes from the smoke test. Verify the skill and gate path come from the installed plugin cache. If the CLI reports that the model is unavailable, select a supported model or use the current desktop app. In the desktop composer, use the skill picker if direct mention is unavailable.

### Desktop smoke test

For desktop testing, open this marketplace folder as the project in the ChatGPT desktop app and restart the app. In Codex or Work, open the Plugins Directory, select **AI PM Marketplace**, and install **PM Meeting Assistant**. If the source is missing, check that the opened project is the marketplace folder and that the client and workspace support local marketplace sources. Open a fresh session after installation and follow [the smoke test](tests/SMOKE.md) using [the synthetic practice pilot](scenarios/practice-pilot-review.md).

## Validation

The automated suite checks manifest and asset structure and runs the review gate with synthetic findings. It covers missing inputs, conflicting evidence, unsupported owners and dates, rejected findings, edits and additions, revision-bound approval, PM provenance, resolution links, date basis, and the boundary between the stakeholder MOM and internal audit data. Use the installed-skill smoke test to evaluate model extraction and the interactive review on each target surface. See the [compatibility matrix](docs/COMPATIBILITY.md) for verified behavior and remaining checks.

## Implementation status

**Implementation 006 — ChatGPT Compatibility is complete.** On 29 November 2026, the Product Owner validated the installed PM Meeting Assistant v0.3.1 workflow in ChatGPT desktop on macOS with local execution. Cloud execution and other operating systems remain untested for this implementation. See the [compatibility matrix](docs/COMPATIBILITY.md), [validation record](tests/SMOKE.md#implementation-006-validation-record), and [development backlog](docs/BACKLOG.md).

**Implementations 007 and 007A closed on 30 November 2026 after Product Owner acceptance of v0.4.1 and local technical verification.** See the [implementation report and rollback procedure](docs/IMPLEMENTATION_007A.md) and [desktop acceptance checklist](tests/SMOKE.md#implementation-007a-product-owner-acceptance). The v0.3.1 baseline and v0.4.0 rollback package are retained.

## Official references

- [OpenAI plugin packaging, local marketplaces, and plugin creator](https://developers.openai.com/plugins/build/plugins)
- [ChatGPT and Codex plugin surfaces](https://learn.chatgpt.com/docs/plugins)
- [Codex marketplace developer commands](https://learn.chatgpt.com/docs/developer-commands)
- [Claude Code manifest reference](https://code.claude.com/docs/en/plugins/manifest-reference)
- [Claude Code marketplace guide](https://code.claude.com/docs/en/plugins/create-marketplace)
