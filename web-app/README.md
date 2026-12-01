# ChatGPT meeting approval interface prototype

This synthetic-only prototype renders the meeting approval panel from an MCP Apps UI resource. It includes Approve, Deny, Update, editable recipients, and selected Jira tickets. Staging uses the existing review gate, and a recipient change invalidates the earlier confirmation. The demo records simulated confirmation in memory. It does not connect providers or change project storage.

## Run and test

Requires Node.js 22 or newer and Python 3.9 or newer.

```sh
cd web-app
npm ci
npm test
npm start
```

The server binds to 127.0.0.1:8787 and serves the component through `/mcp`. In a compatible ChatGPT custom MCP test environment, connect an authorized remote HTTPS endpoint for this service, invoke `open_delivery_demo`, and verify the inline panel. Change an example.invalid address after staging and verify that the confirmation needs to be restaged. Browser installation and rendering on the target Plus surface require an eligible distribution route. The local MCP test verifies the exported resource and server-side revision checks.

The prototype uses fictional data, expires sessions after 45 minutes and is not a public production endpoint. Do not expose it for real project data. The desktop plugin remains v0.7.4. The web prototype is available in `web-app/` on `main` and requires its own hosted connection to appear in ChatGPT.
