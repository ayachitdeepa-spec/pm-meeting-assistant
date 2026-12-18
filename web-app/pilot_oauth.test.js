import assert from "node:assert/strict";
import test from "node:test";
import { createPilotOAuth, pilotConfig } from "./pilot_oauth.js";

const env = {
  PMA_PILOT_BASE_URL: "https://pilot.example.invalid",
  PMA_TESTER_EMAIL: "tester@example.invalid",
  PMA_GOOGLE_CLIENT_ID: "google-client",
  PMA_GOOGLE_CLIENT_SECRET: "google-secret",
  PMA_ATLASSIAN_CLIENT_ID: "jira-client",
  PMA_ATLASSIAN_CLIENT_SECRET: "jira-secret",
  PMA_JIRA_SITE_URL: "https://sandbox.atlassian.net",
  PMA_JIRA_TESTER_ACCOUNT_ID: "tester-atlassian",
};
const gmailSend = "https://www.googleapis.com/auth/gmail.send";

async function request(handler, url, cookie) {
  const output = {
    headers: {}, setHeader(name, value) { this.headers[name] = value; },
    writeHead(status, headers) { this.status = status; Object.assign(this.headers, headers); return this; },
    end(body) { this.body = body; },
  };
  assert.equal(await handler({ url, method: "GET", headers: { cookie } }, output), true);
  return output;
}

test("tester sign-in binds provider grants to the same browser and consumes state", async () => {
  let profileEmail = "other@example.invalid";
  let jiraSite = "https://other.atlassian.net";
  let tokenCalls = 0;
  const handler = createPilotOAuth(pilotConfig(env), async (url, options) => {
    assert.equal(options.redirect, "error");
    if (url.endsWith("/token")) {
      tokenCalls++;
      if (url.startsWith("https://oauth2.googleapis.com")) {
        assert.equal(options.body.get("redirect_uri"), env.PMA_PILOT_BASE_URL + "/oauth/google/callback");
        assert.ok(options.body.get("code_verifier"));
        return Response.json({ access_token: "google-fixture-token", expires_in: 3600, scope: gmailSend });
      }
      assert.equal(JSON.parse(options.body).redirect_uri, env.PMA_PILOT_BASE_URL + "/oauth/atlassian/callback");
      return Response.json({ access_token: "jira-fixture-token", expires_in: 3600 });
    }
    if (url.endsWith("/userinfo")) return Response.json({ email_verified: true, email: profileEmail });
    if (url.endsWith("/me")) return Response.json({ account_id: env.PMA_JIRA_TESTER_ACCOUNT_ID });
    return Response.json([{ id: "sandbox-cloud", url: jiraSite, scopes: ["read:jira-work", "write:jira-work"] }]);
  });
  const begin = (provider, cookie) => request(handler, `/oauth/${provider}/start`, cookie);
  const callback = (provider, start, cookie) => request(handler,
    `/oauth/${provider}/callback?code=synthetic&state=${new URL(start.headers.Location).searchParams.get("state")}`, cookie);
  assert.equal((await begin("atlassian")).status, 403);
  const first = await begin("google");
  assert.match(first.headers["Set-Cookie"], /Secure; HttpOnly; SameSite=Lax/);
  const cookie = first.headers["Set-Cookie"].split(";")[0];
  assert.equal(new URL(first.headers.Location).searchParams.get("code_challenge_method"), "S256");
  assert.equal((await callback("google", first)).status, 400);
  assert.equal(tokenCalls, 0);
  assert.equal((await callback("google", first, cookie)).status, 403);
  assert.equal((await callback("google", first, cookie)).status, 400);
  profileEmail = env.PMA_TESTER_EMAIL;
  assert.equal((await callback("google", await begin("google", cookie), cookie)).status, 303);
  assert.equal((await callback("atlassian", await begin("atlassian", cookie), cookie)).status, 403);
  jiraSite = env.PMA_JIRA_SITE_URL;
  assert.equal((await callback("atlassian", await begin("atlassian", cookie), cookie)).status, 303);
  const status = await request(handler, "/pilot", cookie);
  assert.match(status.body, /Connected as the approved tester/);
  assert.match(status.body, /Connected to the approved sandbox/);
  assert.doesNotMatch(status.body, /fixture-token|secret/);
});

test("pilot setup requires an HTTPS origin and complete configuration", async () => {
  assert.equal(pilotConfig({}), null);
  assert.throws(() => pilotConfig({ PMA_PILOT_BASE_URL: env.PMA_PILOT_BASE_URL }), /incomplete/);
  assert.throws(() => pilotConfig({ ...env, PMA_PILOT_BASE_URL: "http://pilot.example.invalid" }), /HTTPS/);
  assert.equal((await request(createPilotOAuth(null), "/pilot")).status, 503);
});
