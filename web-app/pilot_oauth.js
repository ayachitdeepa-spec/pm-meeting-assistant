import { createHash, randomBytes } from "node:crypto";

const SESSION_TTL = 30 * 60_000;
const FLOW_TTL = 10 * 60_000;
const SESSION_LIMIT = 64;
const COOKIE = "__Host-pma-pilot";
const GMAIL_SEND = "https://www.googleapis.com/auth/gmail.send";
const JIRA_SCOPES = ["read:me", "read:jira-work", "write:jira-work"];

function httpsOrigin(value) {
  const url = new URL(value);
  if (url.protocol !== "https:" || url.username || url.password ||
      url.pathname !== "/" || url.search || url.hash) {
    throw new Error("Pilot URLs must be HTTPS origins.");
  }
  return url.origin;
}

export function pilotConfig(env) {
  const names = ["PMA_PILOT_BASE_URL", "PMA_TESTER_EMAIL", "PMA_GOOGLE_CLIENT_ID", "PMA_GOOGLE_CLIENT_SECRET",
    "PMA_ATLASSIAN_CLIENT_ID", "PMA_ATLASSIAN_CLIENT_SECRET", "PMA_JIRA_SITE_URL", "PMA_JIRA_TESTER_ACCOUNT_ID"];
  const values = names.map((name) => env[name]?.trim());
  if (values.every((value) => !value)) return null;
  if (values.some((value) => !value)) throw new Error("Pilot OAuth settings are incomplete.");
  const [base, email, googleId, googleSecret, jiraId, jiraSecret, site, accountId] = values;
  if (!/^[^\s@]+@[^\s@]+$/.test(email)) throw new Error("Specify the tester's exact Google email.");
  return {
    base: httpsOrigin(base), testerEmail: email.toLowerCase(), jiraSite: httpsOrigin(site), jiraAccount: accountId,
    google: { id: googleId, secret: googleSecret },
    atlassian: { id: jiraId, secret: jiraSecret },
  };
}

function nonce() {
  return randomBytes(32).toString("base64url");
}

function googleChallenge(verifier) {
  return createHash("sha256").update(verifier).digest("base64url");
}

function cookieId(request) {
  return (request.headers.cookie || "").split(";").map((item) => item.trim())
    .find((item) => item.startsWith(COOKIE + "="))?.slice(COOKIE.length + 1);
}

function response(res, status, message) {
  res.writeHead(status, { "Content-Type": "text/plain; charset=utf-8" }).end(message);
}

function page(res, session) {
  const google = session?.google ? "Connected as the approved tester." : "Awaiting tester sign-in.";
  const jira = session?.atlassian ? "Connected to the approved sandbox." : "Awaiting tester sign-in.";
  res.writeHead(200, {
    "Content-Type": "text/html; charset=utf-8",
    "Content-Security-Policy": "default-src 'none'; base-uri 'none'; frame-ancestors 'none'",
  }).end(`<!doctype html><html lang="en"><meta charset="utf-8"><title>PM Meeting Assistant pilot</title>
<h1>PM Meeting Assistant pilot</h1>
<p>Connect the two accounts designated for this test. Signing in here makes no provider changes.</p>
<ul><li>Gmail · ${google} <a href="/oauth/google/start">Connect Gmail</a></li>
<li>Jira · ${jira} <a href="/oauth/atlassian/start">Connect Jira</a></li></ul></html>`);
}

async function jsonRequest(fetcher, url, options) {
  const request = await fetcher(url, { ...options, redirect: "error", signal: AbortSignal.timeout(10000) });
  if (!request.ok) throw new Error("Provider rejected the connection.");
  return request.json();
}

function authorizationUrl(config, provider, flow) {
  const redirect = `${config.base}/oauth/${provider}/callback`;
  const common = { client_id: config[provider].id, redirect_uri: redirect, state: flow.state, response_type: "code" };
  const google = provider === "google";
  const url = new URL(google ? "https://accounts.google.com/o/oauth2/v2/auth" : "https://auth.atlassian.com/authorize");
  const params = google ? {
    scope: `openid email ${GMAIL_SEND}`, code_challenge: googleChallenge(flow.verifier),
    code_challenge_method: "S256", prompt: "select_account", login_hint: config.testerEmail,
  } : { scope: JIRA_SCOPES.join(" "), audience: "api.atlassian.com", prompt: "consent" };
  url.search = new URLSearchParams({ ...common, ...params });
  return url.href;
}

async function exchange(config, provider, flow, code, fetcher) {
  const redirect_uri = `${config.base}/oauth/${provider}/callback`;
  const params = { grant_type: "authorization_code", code, redirect_uri,
    client_id: config[provider].id, client_secret: config[provider].secret };
  const google = provider === "google";
  const options = google
    ? { "Content-Type": "application/x-www-form-urlencoded" }
    : { "Content-Type": "application/json" };
  const token = await jsonRequest(fetcher, google ? "https://oauth2.googleapis.com/token" : "https://auth.atlassian.com/oauth/token", {
    method: "POST", headers: options,
    body: google ? new URLSearchParams({ ...params, code_verifier: flow.verifier }) : JSON.stringify(params),
  });
  if (typeof token.access_token !== "string" || !token.access_token || !Number.isFinite(token.expires_in)
      || token.expires_in <= 0) throw new Error("Invalid provider session.");
  const headers = { Authorization: `Bearer ${token.access_token}`, Accept: "application/json" };
  let account;
  if (google) {
    if (!token.scope?.split(" ").includes(GMAIL_SEND)) throw new Error("Gmail send permission is required.");
    const profile = await jsonRequest(fetcher, "https://openidconnect.googleapis.com/v1/userinfo", { headers });
    if (profile.email_verified !== true || profile.email?.toLowerCase() !== config.testerEmail)
      throw new Error("Wrong Gmail account.");
    account = { email: config.testerEmail };
  } else {
    const profile = await jsonRequest(fetcher, "https://api.atlassian.com/me", { headers });
    if (profile.account_id !== config.jiraAccount) throw new Error("Wrong Atlassian account.");
    const sites = await jsonRequest(fetcher, "https://api.atlassian.com/oauth/token/accessible-resources", { headers });
    const site = Array.isArray(sites) && sites.find((item) => item.url?.replace(/\/$/, "") === config.jiraSite
      && ["read:jira-work", "write:jira-work"].every((scope) => item.scopes?.includes(scope)));
    if (!site || typeof site.id !== "string") throw new Error("The approved Jira sandbox was not authorized.");
    account = { accountId: config.jiraAccount, cloudId: site.id };
  }
  return { ...account, accessToken: token.access_token,
    expires: Date.now() + Math.min(token.expires_in * 1000, SESSION_TTL) };
}

export function createPilotOAuth(config, fetcher = fetch) {
  const sessions = new Map();

  function current(req, now) {
    const session = sessions.get(cookieId(req));
    if (!session || session.expires < now) return null;
    for (const provider of ["google", "atlassian"]) {
      if (session[provider]?.expires < now) delete session[provider];
    }
    return session;
  }

  return async (req, res) => {
    if (req.url !== "/pilot" && !req.url?.startsWith("/oauth/")) return false;
    res.setHeader("Cache-Control", "no-store");
    res.setHeader("Referrer-Policy", "no-referrer");
    if (!config) {
      response(res, 503, "Tester sign-in has not been configured.");
      return true;
    }
    if (req.method !== "GET") {
      response(res, 405, "Use a browser to complete tester sign-in.");
      return true;
    }
    const now = Date.now();
    let session = current(req, now);
    if (req.url === "/pilot") {
      page(res, session);
      return true;
    }
    const url = new URL(req.url, config.base);
    const route = /^\/oauth\/(google|atlassian)\/(start|callback)$/.exec(url.pathname);
    if (!route) {
      response(res, 404, "Unknown connection page.");
      return true;
    }
    const [, provider, path] = route;
    if (provider === "atlassian" && !session?.google) {
      response(res, 403, "Connect the approved tester's Gmail account first.");
      return true;
    }
    if (path === "start") {
      if (!session) {
        for (const [id, entry] of sessions) if (entry.expires < now) sessions.delete(id);
        if (sessions.size >= SESSION_LIMIT) {
          response(res, 429, "Too many pilot sessions. Try again later.");
          return true;
        }
        const id = nonce();
        session = { expires: now + SESSION_TTL, flows: {} };
        sessions.set(id, session);
        res.setHeader("Set-Cookie", `${COOKIE}=${id}; Path=/; Max-Age=1800; Secure; HttpOnly; SameSite=Lax`);
      }
      const flow = { state: nonce(), verifier: nonce(), expires: now + FLOW_TTL };
      session.flows[provider] = flow;
      res.writeHead(303, { Location: authorizationUrl(config, provider, flow) }).end();
      return true;
    }
    const flow = session?.flows[provider];
    const code = url.searchParams.get("code");
    if (!flow || flow.expires < now || flow.state !== url.searchParams.get("state") || !code) {
      response(res, 400, "Sign-in was cancelled, expired, or belongs to another browser. Start again from /pilot.");
      return true;
    }
    delete session.flows[provider];
    delete session[provider];
    if (provider === "google") delete session.atlassian;
    try {
      session[provider] = await exchange(config, provider, flow, code, fetcher);
      res.writeHead(303, { Location: "/pilot" }).end();
    } catch {
      response(res, 403, "Could not verify the approved tester account or sandbox. Check provider access and start again from /pilot.");
    }
    return true;
  };
}
