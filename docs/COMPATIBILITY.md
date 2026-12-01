# Platform compatibility

| Surface | Officially documented | Evidence for this package and open assumptions |
| --- | --- | --- |
| Codex CLI | Configurable local marketplaces and plugin browsing. | On macOS, v0.3.1 is installed and enabled in the active profile. The installed gate produced the complete synthetic MOM from outside the marketplace folder. Fresh-session model invocation was verified for v0.3.0. Windows and Linux remain unverified. |
| Codex in the ChatGPT desktop app | Local marketplaces appear as selectable sources, and plugins can bundle skills. | Standalone Codex desktop qualification is tracked separately from the local ChatGPT Work desktop result below. |
| ChatGPT Work in the desktop app | Direct local marketplace installation and bundled skills are documented. Local shell and file access depend on the execution mode and policy. | Passed Product Owner validation on macOS with local execution of installed v0.3.1. See the [test record](../tests/SMOKE.md#implementation-006-validation-record). |
| ChatGPT web and mobile | Eligible workspace plugins can be distributed through workspace-managed sources. | A desktop local catalog does not establish cloud access to the package or to its script. Work web and mobile runtime remain unverified. |
| Claude Code | A native marketplace uses `.claude-plugin/marketplace.json`. Plugins can carry root-level skills and optional Claude manifest metadata. | Skill reuse is a design assumption until validated. Claude catalog packaging and runtime testing are planned. Other Claude surfaces are outside this milestone. |

Sources reviewed on 29 November 2026. [OpenAI plugin packaging and marketplace](https://developers.openai.com/plugins/build/plugins) · [ChatGPT and Codex plugin surfaces](https://learn.chatgpt.com/docs/plugins) · [Claude Code manifest](https://code.claude.com/docs/en/plugins/manifest-reference) · [Claude Code marketplace](https://code.claude.com/docs/en/plugins/create-marketplace)

## Milestone 003 runtime

The workflow uses Markdown instructions and a Python 3 gate that reads JSON on stdin and emits JSON on stdout. It operates in memory with synthetic inputs. A host needs access to the bundled script and local Python execution to complete the review. The gate binds a submitted confirmation to the exact review payload. The host must supply the actual PM message from the conversation. The gate checks evidence excerpts against supplied text and leaves semantic classification and ownership interpretation to the skill and PM review.

The offline functional suite verifies the gate on macOS. The installed CLI smoke test verifies discovery, explicit skill invocation, and pending review generation. Multi-turn approval has offline coverage and passed in local ChatGPT Work desktop during Implementation 006. Standalone Codex desktop qualification remains separate. Windows, Linux and Claude remain unverified.

## Milestone 005 review surfaces

| Surface | Feasibility and limits |
| --- | --- |
| Codex CLI | Text review uses Markdown tables or labeled fields, plus explicit revision confirmation. A fresh Codex CLI 0.139.0 App Server process discovered the namespaced v0.3.0 skill under the installed cache while its working directory was outside the marketplace. The desktop-bundled CLI 0.171.0-alpha.13.2 then invoked the skill in a fresh session from an empty folder and ran the cached gate on synthetic notes. |
| Codex desktop | Native chat provides tables, a skill picker on supported clients, and follow-up messages. Codex App Server documents typed skill input and host-mediated prompts. Those prompts are client and mode dependent. A skills-only package cannot assume availability or use a prompt as a replacement for explicit revision confirmation. |
| ChatGPT Work | Structured chat is feasible where the host can read the skill and execute the bundled gate. Native interactive artifacts could present findings when available, with the PM confirming the revision in chat. Installed skill execution passed in local desktop testing during Implementation 006. Artifact-to-skill state remains unverified. |
| Custom embedded review UI | OpenAI documents editable plugin widgets via UI resources from an MCP server. That packaging requires components outside this milestone, so the plugin ships text review. |

The prior v0.2.0 CLI install was in a temporary profile that was removed. The active CLI initially reported an empty catalog and no installed copy. For v0.3.0 the active local profile was registered and the plugin installed. The earlier desktop session's exact profile and skill snapshot were not available to inspect. The older terminal binary discovered the installed skill, but its backend rejected the tested model IDs. The desktop-bundled binary completed the cached-gate check.

[ChatGPT and Codex plugins](https://learn.chatgpt.com/docs/plugins) · [Codex App Server](https://learn.chatgpt.com/docs/app-server) · [ChatGPT Work capabilities](https://learn.chatgpt.com/docs/use-chatgpt) · [OpenAI plugin UI](https://developers.openai.com/plugins/build/chatgpt-ui)

## Implementation 006 — ChatGPT compatibility

Reviewed 29 November 2026. **The recommended pilot is the existing local marketplace in ChatGPT Work desktop, using local execution.** The checked-in catalog and v0.3.1 manifests match the documented layout and reference the plugin within the marketplace folder. No package change or hosted repository is required for this documented route. The Product Owner completed runtime qualification in the local ChatGPT desktop app on macOS. Cloud execution, private workspace rollout, Windows, Linux, and other operating systems remain untested for Implementation 006.

| Capability | Documented support and qualification |
| --- | --- |
| Packaged resources | OpenAI documents `SKILL.md`, `assets/` for templates, `references/` for supporting material and `scripts/` for executable helpers. The v0.3.1 package contains these paths. The Product Owner verified discovery and invocation from the installed copy. |
| Python approval gate | Work supports shell and code execution subject to permissions. The existing gate uses Python 3 and the standard library, and takes JSON through stdin. It is an ordinary skill script. Running it as packaged is feasible if Work can read the installed skill folder and invoke Python in the same execution environment. Installing the plugin alone does not establish either condition. Cloud execution does not inherit the desktop cache or interpreter. |
| Interactive PM review | Use the existing text review in Work chat. The PM can approve, reject, modify, or add findings by ID in a follow-up message, then confirm the exact revised approval phrase. Custom row controls and an editable embedded review form are not provided by this package. OpenAI's documented embedded plugin UI is served through MCP, outside this milestone. |
| Private workspace distribution | An eligible workspace admin can import the marketplace from a private repository on github.com, with access to the repository and eligible permission settings for members. An eligible admin can instead upload a single plugin ZIP privately if that option is available. Both are separate from local installation. Neither proves that the approval gate will execute in Work. |

Sources for the package, execution and UI assessment. [OpenAI plugin packaging](https://developers.openai.com/plugins/build/plugins) · [Build skills](https://developers.openai.com/plugins/build/skills) · [Work execution overview](https://learn.chatgpt.com/docs/enterprise/chatgpt-work-overview) · [Local Work shell permissions](https://learn.chatgpt.com/docs/enterprise/chatgpt-work-local-security) · [Plugin UI](https://developers.openai.com/plugins/build/chatgpt-ui)

### Product Owner setup on this Mac

1. Start the current **ChatGPT desktop app**, sign in to the intended account and workspace, and select **Work** in the product switcher. Keep the complete `ai-pm-marketplace` folder on the computer. The marketplace entry resolves its plugin relative to that folder. Codex on this Mac already reports the local catalog and v0.3.1 enabled.
2. Quit and reopen the app. In Work, open **Customize → Plugins** or the **Plugins** tab. Select the **AI PM Marketplace** source, open **PM Meeting Assistant**, then select **+** to install if the plugin is not already marked installed. The precise navigation can vary by app build.
3. If the source is missing, use the documented desktop link for a local plugin. On this Mac, paste the URI below into the browser address bar and allow it to open the ChatGPT desktop app. On another computer, have the person supplying the folder substitute its absolute manifest path, URL-encoded. If the catalog is still unavailable, ask the maintainer to register it in the desktop app's local Codex profile and check the workspace's plugin and local-execution permissions. The PM does not need to use Terminal.

   ```text
   codex://plugins/pm-meeting-assistant?marketplacePath=%2FUsers%2Fdeepa%2FDocuments%2FAI%20for%20Project%20managers%2Fai-pm-marketplace%2F.agents%2Fplugins%2Fmarketplace.json
   ```

4. Start a **new Work chat** after installation. Choose **Local** in the composer if it offers **Local / Cloud**. Use the computer containing the plugin and Python 3. Type `@`, select **PM Meeting Assistant** or its **draft-meeting-record** skill, and paste the synthetic Practice Pilot meeting content. Ask for findings for review and ask Work to identify the installed script path and the revision returned by running the bundled gate.
5. In the same chat, exercise approve, reject, modify and add with the synthetic review directions. Use the exact updated `Approve review <revision>` phrase shown by the skill only after inspecting the revised review. A passing test shows actual gate execution, rejects a generic or stale confirmation, and returns the complete stakeholder MOM and separate internal approval record after valid confirmation. Do not enter real project data for this pilot.
6. If Work cannot access the installed script or Python, keep the review pending. The simplest fallback on this Mac is **Codex in the desktop app** with the existing local installation. Use the same synthetic workflow and approval phrase. For Work cloud or team-wide delivery, get Product Owner authorization for private workspace distribution and test the runtime separately before rollout.

[Work onboarding and Local selection](https://learn.chatgpt.com/docs/get-started-with-work) · [Plugins and invocation](https://learn.chatgpt.com/docs/plugins) · [Desktop local plugin link](https://learn.chatgpt.com/docs/app/commands) · [Synthetic notes](../scenarios/practice-pilot-review.md) · [Smoke test](../tests/SMOKE.md)

### Admin-managed alternative, if requested

For private marketplace distribution, an authorized maintainer places only the approved marketplace content in an approved private GitHub repository. An eligible workspace admin selects the intended workspace in **Admin Console → Plugins → Add → Import marketplace**, enters the repository URL, leaves **Path** blank if the marketplace is at the repo root or enters the containing directory if nested, and optionally pins the accepted commit. Select **Import marketplace**, authorize the GitHub connection when prompted, inspect the import results, then set availability for the intended role. The PM opens the workspace tab in **Plugins**, installs **PM Meeting Assistant**, and starts a new Work chat. For a single plugin without a hosted repository, an eligible admin can use **Admin Console → Plugins → Add → Upload plugin** with the approved plugin ZIP if the control is available. Use the same synthetic gate checks for either route.

[Private GitHub marketplace import](https://help.openai.com/en/articles/20001504-importing-and-syncing-plugin-marketplaces-from-github) · [Private plugin ZIP upload](https://help.openai.com/en/articles/20001256-plugins-in-chatgpt)

## Milestone 007 — Session context in the v0.4.0 candidate

Both skills use an explicit JSON handoff through a bundled Python helper in the same plugin. Offline tests run the context helper and the unchanged meeting gate as separate subprocesses, select a specific approved project, and verify the meeting output with and without context. This verifies the handoff format and controls without relying on a platform cross-plugin API. Future plugins can implement or consume the same contract when the host can provide an approved snapshot.

| Surface or mechanism | Qualification |
| --- | --- |
| Codex CLI on macOS | Verified v0.4.0 installation and cached discovery of both skills with Codex CLI 0.139.0 in a temporary profile. Both installed scripts completed a synthetic context-to-MOM handoff from an empty directory. Interactive v0.4.0 onboarding and same-chat continuity still need the Product Owner pilot. |
| ChatGPT Work desktop | The same conversation and packaged script access are required. Actual invocation, document access, and execution in Work remain unverified. |
| Other plugins, chats, devices, and cloud | Automatic state transfer is unverified. Use the explicit handoff where the host can pass it. If session context is unavailable, use quick analysis or onboard again. |
| Documents and training | Source matching, conflict handling, and live/training isolation have automated coverage. The host extracts candidate fields from supplied documents. Real attachment reading and model extraction need the interactive pilot. |

No project packs or persistent workspace storage ship in the candidate. Same-chat recovery depends on the host retaining the helper-returned state. Session separation is a workflow check, with access control and retention for persistent data deferred to 008.

## Implementation 007A — v0.4.1

Local macOS validation on 30 November 2026 used Codex CLI 0.139.0. The marketplace installed v0.4.1 in a temporary profile, both skill files were present, and the installed package passed the Python suite from outside the source directory. The active local CLI profile reports v0.4.1 installed and enabled. The Product Owner reported successful conversational acceptance in ChatGPT desktop on 30 November 2026. Closure verification independently reran the runtime tests against the active installed cache. No separate desktop conversation logs or desktop build number were available for independent verification. Cloud, web, mobile and other operating systems remain unverified for v0.4.1. See the [007A implementation report](IMPLEMENTATION_007A.md).

## Implementation 008A — v0.5.0 candidate

The Project Foundation register mapping extends the version 1 session contract and backfills older snapshots on access. The existing gate accepts v0.4.1 meeting review shapes. Apps and hosts must retain the latest helper-returned snapshot for revision checks and retry recovery within a conversation. Cross-chat retention, portable imports and exports, and durable or concurrent storage are outside 008A. See the [008A report](IMPLEMENTATION_008A.md) for historical verification and the v0.6.0 synthetic pilot closure.
