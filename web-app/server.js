import { createServer } from "node:http";
import { randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { z } from "zod/v4";
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/streamableHttp.js";
import { registerAppResource, registerAppTool } from "@modelcontextprotocol/ext-apps/server";
import { createPilotOAuth, pilotConfig } from "./pilot_oauth.js";

const resourceUri = "ui://pm-meeting-assistant/delivery-demo-v1.html";
const adapter = fileURLToPath(new URL("./review_adapter.py", import.meta.url));
const template = new URL("./widget.html", import.meta.url);
const bundle = new URL("./dist/widget.js", import.meta.url);
const demoTimeout = 45 * 60_000;
const demoLimit = 128;

function callAdapter(payload) {
  const result = spawnSync(process.env.PMA_PYTHON || "python3", ["-B", adapter], {
    input: JSON.stringify(payload), encoding: "utf8", timeout: 5000, maxBuffer: 256 * 1024,
  });
  if (result.status !== 0) throw new Error(result.stderr?.trim() || "The review helper is unavailable.");
  return JSON.parse(result.stdout);
}

const text = (message) => ({ content: [{ type: "text", text: message }] });
const toolError = (message) => ({ ...text(message), isError: true });
const short = z.string().min(1).max(2048);
const selection = z.object({
  base_revision: z.string().regex(/^[a-f0-9]{64}$/),
  decisions: z.array(z.object({
    id: short, disposition: z.enum(["approve", "reject", "modify"]),
    text: short.optional(), values: z.record(short, short).optional(),
  }).strict()).max(20),
  delivery: z.object({
    base: z.string().regex(/^[a-f0-9]{64}$/),
    recipients: z.object({to: z.array(short).max(20), cc: z.array(short).max(20), bcc: z.array(short).max(20)}).strict(),
    jira_ids: z.array(short).max(20),
  }).strict(),
}).strict();

function makeMcp(demos) {
  const mcp = new McpServer({ name: "PM Meeting Assistant training prototype", version: "0.1.0" });
  const resourceMeta = { ui: { csp: { connectDomains: [], resourceDomains: [] } } };

  registerAppResource(mcp, "meeting-delivery-demo", resourceUri, { _meta: resourceMeta }, async () => {
    const js = readFileSync(bundle, "utf8").replace(/<\/script/gi, "<\\/script");
    const html = readFileSync(template, "utf8").replace("<!-- widget-bundle -->", () => "<script>" + js + "</script>");
    return { contents: [{ uri: resourceUri, mimeType: "text/html;profile=mcp-app", text: html, _meta: resourceMeta }] };
  });

  registerAppTool(mcp, "open_delivery_demo", {
    title: "Open meeting delivery review",
    description: "Open the fictional Harbor Library Move meeting. This training review contains no user project or provider data.",
    inputSchema: {},
    annotations: { readOnlyHint: true, destructiveHint: false, openWorldHint: false },
    _meta: { ui: { resourceUri } },
  }, async () => {
    const now = Date.now();
    for (const [id, entry] of demos) {
      if (entry.expires < now) demos.delete(id);
    }
    if (demos.size >= demoLimit) return toolError("The training demo is busy. Try again later.");
    const state = callAdapter({ operation: "open" });
    const id = randomUUID();
    demos.set(id, { delivery: state.delivery, expires: now + demoTimeout });
    return { ...text("Opened the synthetic meeting review. No provider is connected."),
      structuredContent: { demo_id: id, view: state.view } };
  });

  registerAppTool(mcp, "stage_delivery_demo", {
    title: "Stage training review decisions",
    description: "Stage the selected review decisions, synthetic recipients and Jira ticket choices for this demo only.",
    inputSchema: { demo_id: z.uuid(), selections: selection },
    annotations: { readOnlyHint: false, destructiveHint: false, openWorldHint: false },
    _meta: { ui: { visibility: ["app"] } },
  }, async ({ demo_id, selections }) => {
    const entry = demos.get(demo_id);
    if (!entry || entry.expires < Date.now() || entry.confirmed) return toolError("Open a new training review.");
    try {
      const result = callAdapter({ operation: "stage", delivery: entry.delivery, selections });
      entry.delivery = result.delivery;
      entry.confirmation = result.confirmation;
      return { ...text(result.confirmation ? "Review staged for synthetic confirmation." : "Resolve the pending review items."),
        structuredContent: { view: result.view, confirmation: result.confirmation, pending_ids: result.pending_ids } };
    } catch (error) {
      return toolError(error.message);
    }
  });

  registerAppTool(mcp, "confirm_delivery_demo", {
    title: "Confirm synthetic delivery",
    description: "Accept the current synthetic review confirmation. This records a temporary demo result without provider calls.",
    inputSchema: { demo_id: z.uuid(), confirmation: z.string().regex(/^Approve delivery [a-f0-9]{64}$/) },
    annotations: { readOnlyHint: false, destructiveHint: false, openWorldHint: false },
    _meta: { ui: { visibility: ["app"] } },
  }, async ({ demo_id, confirmation }) => {
    const entry = demos.get(demo_id);
    if (!entry || entry.expires < Date.now() || entry.confirmed) return toolError("No open training review to confirm.");
    if (confirmation !== entry.confirmation) return toolError("This approval is stale. Review the current recipients and stage again.");
    entry.confirmed = true;
    return { ...text("Training approval recorded. No email sent and no Jira updates applied."),
      structuredContent: { status: "simulated" } };
  });
  return mcp;
}

export function createDemoServer(config = null) {
  const demos = new Map();
  const pilot = createPilotOAuth(config);
  return createServer(async (req, res) => {
    if (await pilot(req, res)) return;
    if (req.url === "/healthz" && req.method === "GET") {
      res.writeHead(200, { "Content-Type": "text/plain" }).end("ok");
      return;
    }
    if (req.url !== "/mcp") {
      res.writeHead(404).end();
      return;
    }
    // This demo needs stateless POST only; it holds temporary review state by opaque ID.
    if (req.method !== "POST") {
      res.writeHead(405, { Allow: "POST" }).end();
      return;
    }
    const mcp = makeMcp(demos);
    const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: undefined, enableJsonResponse: true });
    res.once("close", () => { void mcp.close(); });
    try {
      await mcp.connect(transport);
      await transport.handleRequest(req, res);
    } catch {
      if (!res.headersSent) res.writeHead(500).end();
    }
  });
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  createDemoServer(pilotConfig(process.env)).listen(Number(process.env.PORT || 8787), process.env.PMA_HOST || "127.0.0.1",
    () => console.log("PM Meeting Assistant synthetic demo is available on /mcp"));
}
