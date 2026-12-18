# Three-day browser pilot

Use an independent tester's Jira Cloud and Gmail accounts. The HTTPS demo currently renders the synthetic approval panel. The new provider request builders are tested offline. The sign-in callbacks are available at `/pilot` when configured. Their provider responses were tested with fixtures. Live project execution is a separate step.

## HTTPS test host

1. Sign in to Render and connect GitHub. Grant the Render GitHub app access only to the private PM Meeting Assistant repository.
2. Once the pilot commit with `web-app/Dockerfile` is available on GitHub, choose **New → Web Service → Git Provider** and select the repository and pilot branch.
3. Leave **Root Directory** blank. Choose **Docker**, set **Dockerfile Path** to `./web-app/Dockerfile`, and use the repository root as the Docker build context. Set the health check to `/healthz`. Review the instance price before deploying.
4. Copy the service's HTTPS base URL, such as `https://your-service.onrender.com`. Open `/healthz` and expect `ok`. The prototype MCP endpoint is `/mcp`.
5. Check that the web test account offers **Add custom MCP server** under Plugins. Use the HTTPS MCP URL from that account. Personal Plus users may lack private custom MCP access. In that case use a supported test workspace for private validation and retain directory publication as the Plus distribution path.

[Render web services](https://render.com/docs/web-services) · [Docker settings](https://render.com/docs/docker) · [ChatGPT custom MCP availability](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt)

## Jira Cloud sandbox

1. In the tester's Jira Cloud site, create a dedicated project named **PM Assistant Pilot** with a key such as `PILOT`. Add a Task type if needed. Use only synthetic issues. Ensure the tester can browse, create and edit issues in that project. Use an exclusive edit window for the controlled update.
2. The pilot app owner creates one OAuth 2.0 (3LO) integration in the Atlassian developer console. Choose a resource-level grant when offered and enable Jira API permissions. Request `read:jira-work`, `write:jira-work` and the User Identity API scope `read:me` for the pilot. Add profile permissions only if needed for verified assignee lookup.
3. Under **Authorization → OAuth 2.0 (3LO)** register the exact redirect `https://YOUR-HOST/oauth/atlassian/callback`. Enable sharing for the independent tester if required. Set the client ID and secret in Render's environment settings. Set the tester's Atlassian account ID and the approved sandbox origin as well.
4. The tester consents to the sandbox site using their own Atlassian login. Record the site URL and project key. The app uses the OAuth accessible-resources response to bind the Jira site ID. Do not provide a Jira API token or credentials in chat.

[Atlassian OAuth setup](https://developer.atlassian.com/cloud/jira/platform/oauth-2-3lo-apps/) · [Jira OAuth scopes](https://developer.atlassian.com/cloud/jira/platform/scopes-for-oauth-2-3LO-and-forge-apps/)

## Gmail OAuth

1. In Google Cloud Console, create or select a pilot project and enable **Gmail API**.
2. In **Google Auth Platform**, configure Branding and choose **External** in Audience for a personal Gmail tester. Keep the app in **Testing**, add the exact tester Gmail address under **Test users**, and add the Gmail send scope `https://www.googleapis.com/auth/gmail.send` under Data Access. Send-only access does not read the inbox.
3. Under **Clients**, create a **Web application** client and register the exact redirect `https://YOUR-HOST/oauth/google/callback`. Set the client ID and secret in Render's environment settings.
4. The tester authorizes their Gmail account and supplies one named test recipient they can check. Use a separate test inbox or their own address. The tester checks the received attachment in Gmail. An ambiguous send result requires manual reconciliation before another send, since the pilot scope does not read Sent mail.

[Google web OAuth](https://developers.google.com/identity/protocols/oauth2/web-server) · [Gmail API scopes](https://developers.google.com/workspace/gmail/api/auth/scopes) · [OAuth Testing audience](https://developers.google.com/identity/protocols/oauth2/production-readiness/overview)

## Render environment settings

Set these in Render **Environment**. Set all eight together to enable `/pilot`. The running service keeps the grants in memory for up to 30 minutes. Use one service instance for the tester. A restart requires a new sign-in.

| Variable | Value |
| --- | --- |
| `PMA_PILOT_BASE_URL` | Render HTTPS origin with no path |
| `PMA_TESTER_EMAIL` | Exact tester Gmail address on the Google test-user list |
| `PMA_GOOGLE_CLIENT_ID` | Google Web application client ID |
| `PMA_GOOGLE_CLIENT_SECRET` | Google client secret |
| `PMA_ATLASSIAN_CLIENT_ID` | Atlassian 3LO client ID |
| `PMA_ATLASSIAN_CLIENT_SECRET` | Atlassian 3LO client secret |
| `PMA_JIRA_SITE_URL` | Approved sandbox site HTTPS origin with no path |
| `PMA_JIRA_TESTER_ACCOUNT_ID` | Tester’s Atlassian account ID |

After deploy, open `https://YOUR-HOST/pilot` in the tester's browser. Verify both status lines. Provider callbacks reject a different Gmail identity, Jira identity, or Jira site. Google uses the Gmail send scope plus OpenID identity to verify the tester. Do not paste tokens or client secrets into chat or GitHub.

## Acceptance order

Confirm the approved synthetic Word MOM reaches the test inbox. Create one Jira issue and verify the key and fields. Approve a specific update to that issue and verify readback. Check that a changed recipient invalidates confirmation and that replay produces no second send or ticket. Use dedicated tester accounts and exact approval before external writes.
