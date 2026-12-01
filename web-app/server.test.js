import assert from "node:assert/strict";
import { once } from "node:events";
import test from "node:test";
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";
import { createDemoServer } from "./server.js";

test("MCP exposes the ChatGPT widget and rejects an approval after a recipient edit", async () => {
  const server = createDemoServer();
  server.listen(0, "127.0.0.1");
  await once(server, "listening");
  const client = new Client({ name: "prototype-check", version: "1.0.0" });
  try {
    await client.connect(new StreamableHTTPClientTransport(new URL(`http://127.0.0.1:${server.address().port}/mcp`)));
    const tools = await client.listTools();
    const entry = tools.tools.find((tool) => tool.name === "open_delivery_demo");
    const uri = entry._meta.ui.resourceUri;
    const resource = await client.readResource({ uri });
    assert.equal(resource.contents[0].mimeType, "text/html;profile=mcp-app");
    assert.match(resource.contents[0].text, /Confirm training approval/);
    const demo = (await client.callTool({ name: "open_delivery_demo", arguments: {} })).structuredContent;
    const stage = (view, to, demo_id = demo.demo_id) => client.callTool({ name: "stage_delivery_demo", arguments: {
      demo_id, selections: { base_revision: view.base_revision, decisions: [], delivery: {
        base: view.base, jira_ids: ["F01"], recipients: { to: [to], cc: [], bcc: [] },
      } },
    } });
    assert.equal((await stage(demo.view, "real@example.com")).isError, true);
    const other = (await client.callTool({ name: "open_delivery_demo", arguments: {} })).structuredContent;
    assert.equal((await stage(demo.view, "lena@example.invalid", other.demo_id)).isError, true);
    const before = (await stage(demo.view, "lena@example.invalid")).structuredContent;
    const after = (await stage(before.view, "operations@example.invalid")).structuredContent;
    assert.notEqual(before.confirmation, after.confirmation);
    assert.equal((await stage(demo.view, "lena@example.invalid")).isError, true);
    const confirm = (confirmation) => client.callTool({ name: "confirm_delivery_demo", arguments: {
      demo_id: demo.demo_id, confirmation,
    } });
    assert.equal((await confirm(before.confirmation)).isError, true);
    assert.equal((await confirm(after.confirmation)).structuredContent.status, "simulated");
    assert.equal((await confirm(after.confirmation)).isError, true);
  } finally {
    await client.close();
    server.close();
  }
});
