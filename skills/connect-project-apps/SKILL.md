---
name: connect-project-apps
description: Guide users through the Jira and Gmail sign-ins during PM Meeting Assistant setup and report which connections still need attention.
---

On Run setup, show both connections in the first response. Explain that users authorize the provider accounts they intend to use.

1. **Jira (Atlassian Rovo).** Use the Atlassian Connect or Sign in control when the host exposes it. Have the user finish the official Atlassian OAuth flow and choose the site containing the intended Jira project. If the desktop setup shows no sign-in control, direct them to the Atlassian entry under connected tools or MCP settings where available. For a user of the Codex CLI with the bundled Atlassian server loaded, the equivalent is `codex mcp login atlassian`.
2. **Gmail.** Use the Gmail Connect control when the host exposes it. If the missing prompt was skipped or is unavailable in the setup dialog, have the user open the native Gmail entry in Plugins, select Connect, and choose the intended sender account. If Gmail is unavailable on their plan or client, report that it cannot be connected on that surface.

Do not request a password, API token or OAuth secret. Use a verified host connection status only when the host exposes one. A loaded tool or an installed plugin does not establish that the user signed in. If statuses are unavailable, ask which provider flows completed and label those results as user-reported. When setup is incomplete, show the outstanding step for each provider. A connected provider remains separate from authorization for Jira changes and Gmail sends.

This onboarding skill guides sign-in only. Do not read project or mailbox data, send email, change Jira, create project records or approve anything during setup.
