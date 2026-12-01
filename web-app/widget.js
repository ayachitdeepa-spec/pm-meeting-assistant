import { App } from "@modelcontextprotocol/ext-apps";

const app = new App({ name: "Meeting delivery review", version: "0.1.0" });
const root = document.getElementById("app");
const providers = ["to", "cc", "bcc"];
let demoId;

function el(tag, text) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  return node;
}

function button(label, callback) {
  const node = el("button", label);
  node.type = "button";
  node.addEventListener("click", callback);
  return node;
}

function render(view, confirmation = null, message = "") {
  let approvedPhrase = confirmation;
  let busy = false;
  const choices = new Map();
  const emailFields = new Map();
  const jiraChoices = new Map();
  const status = el("p", message);
  status.setAttribute("role", "status");
  const confirm = button("Confirm training approval", async () => {
    if (!approvedPhrase || busy) return;
    busy = true;
    confirm.disabled = true;
    try {
      const result = await app.callServerTool({ name: "confirm_delivery_demo",
        arguments: { demo_id: demoId, confirmation: approvedPhrase } });
      status.textContent = result.content?.[0]?.text || "No confirmation was returned.";
      approvedPhrase = null;
    } catch {
      status.textContent = "The confirmation outcome could not be verified.";
    } finally {
      busy = false;
    }
  });
  confirm.className = "primary";
  const invalidate = () => {
    approvedPhrase = null;
    confirm.hidden = true;
    status.textContent = "Selections changed. Review the delivery again before confirming.";
  };
  confirm.hidden = !approvedPhrase;
  root.replaceChildren(el("h1", view.project), el("p", `${view.meeting.title} · ${view.meeting.date} · Training demo`));
  for (const row of view.rows) {
    const card = el("article");
    card.append(el("h2", `${row.id} · ${(row.type || row.register).replaceAll("_", " ")}`));
    const values = row.values || { text: row.text };
    card.append(el("pre", Object.entries(values).map(([key, value]) => row.values ? `${key}: ${value}` : value).join("\n")));
    const evidence = el("details");
    evidence.append(el("summary", "Evidence"));
    for (const passage of row.evidence) evidence.append(el("blockquote", passage));
    card.append(evidence);
    const editor = el("div");
    editor.hidden = true;
    const fields = new Map();
    for (const [key, value] of Object.entries(values)) {
      const title = el("label", key === "text" ? "Finding text" : key);
      const input = el("textarea");
      input.value = value;
      input.addEventListener("input", invalidate);
      title.append(input);
      editor.append(title);
      fields.set(key, input);
    }
    const buttons = new Map();
    const select = (decision) => {
      choices.set(row.id, { id: row.id, ...decision });
      for (const [key, control] of buttons) control.setAttribute("aria-pressed", String(key === decision.disposition));
      editor.hidden = true;
      invalidate();
    };
    for (const [caption, disposition] of [["Approve", "approve"], ["Deny", "reject"], ["Update", "modify"]]) {
      const control = button(caption, () => {
        if (disposition === "modify") {
          editor.hidden = !editor.hidden;
          return;
        }
        select({ disposition });
      });
      control.setAttribute("aria-pressed", String(row.disposition === disposition));
      buttons.set(disposition, control);
      card.append(control);
    }
    editor.append(button("Stage update", () => {
      const edits = Object.fromEntries([...fields].map(([key, input]) => [key, input.value]));
      select(row.values ? { disposition: "modify", values: edits } : { disposition: "modify", text: edits.text });
    }));
    card.append(editor);
    root.append(card);
  }
  const delivery = el("section");
  delivery.append(el("h2", "Email distribution"), el("p", "Use synthetic addresses ending in @example.invalid."));
  for (const name of providers) {
    const label = el("label", name.toUpperCase());
    const input = el("input");
    input.type = "text";
    input.value = (view.email[name] || []).join(", ");
    input.addEventListener("input", invalidate);
    label.append(input);
    emailFields.set(name, input);
    delivery.append(label);
  }
  const messageDetails = el("details");
  messageDetails.append(el("summary", "Message and Word attachment"));
  messageDetails.append(el("pre", `From: ${view.email.sender}\nSubject: ${view.email.subject}\nAttachment: ${view.word_filename}\n\n${view.email.body}`));
  delivery.append(messageDetails, el("h2", "Jira tickets"));
  for (const ticket of view.jira) {
    const label = el("label");
    const input = el("input");
    input.type = "checkbox";
    input.checked = true;
    input.addEventListener("change", invalidate);
    label.append(input, document.createTextNode(` ${ticket.target.project_key} · ${ticket.fields.summary} · ${view.assignees[ticket.source_id] || "Unassigned"}`));
    jiraChoices.set(ticket.source_id, input);
    delivery.append(label);
  }
  root.append(delivery);
  const stage = button("Review delivery", async () => {
    if (busy) return;
    busy = true;
    stage.disabled = true;
    confirm.disabled = true;
    root.inert = true;
    try {
      const recipients = Object.fromEntries([...emailFields].map(([key, input]) =>
        [key, input.value.split(/[,;\n]+/).map(x => x.trim()).filter(Boolean)]));
      const result = await app.callServerTool({ name: "stage_delivery_demo", arguments: {
        demo_id: demoId, selections: { base_revision: view.base_revision, decisions: [...choices.values()],
          delivery: { base: view.base, recipients, jira_ids: [...jiraChoices].filter(([, input]) => input.checked).map(([id]) => id) } },
      } });
      if (result.isError || !result.structuredContent) {
        status.textContent = result.content?.[0]?.text || "Review could not be staged.";
        return;
      }
      const staged = result.structuredContent;
      render(staged.view, staged.confirmation, staged.confirmation ? "Review the current details, then confirm the training approval." : "Resolve the remaining decisions.");
    } catch {
      status.textContent = "The review service did not respond.";
    } finally {
      busy = false;
      stage.disabled = false;
      confirm.disabled = false;
      root.inert = false;
    }
  });
  root.append(stage, confirm, status);
}

app.ontoolresult = (result) => {
  const data = result.structuredContent;
  if (!data?.view || !data.demo_id) return;
  demoId = data.demo_id;
  render(data.view);
};
app.connect().catch(() => root.replaceChildren(el("p", "The ChatGPT review connection is unavailable.")));
