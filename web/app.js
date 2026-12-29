// All model and document text is written with textContent, never innerHTML.
const $ = (id) => document.getElementById(id);
let threadId = crypto.randomUUID();
let bubble = null;
let busy = false;

function el(tag, text = "", className = "") {
  const node = document.createElement(tag);
  node.textContent = text;
  node.className = className;
  return node;
}

function addMessage(text, className) {
  const node = el("div", text, `msg ${className}`);
  $("messages").append(node);
  node.scrollIntoView({ block: "end" });
  return node;
}

function setBusy(value) {
  busy = value;
  $("send").disabled = value;
}

async function call(path, body) {
  setBusy(true);
  bubble = null;
  try {
    const response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-API-Key": $("apikey").value },
      body: JSON.stringify({ thread_id: threadId, ...body }),
    });
    if (!response.ok) {
      const problem = await response.json().catch(() => ({}));
      addMessage(typeof problem.detail === "string" ? problem.detail : "Request failed", "error");
      return;
    }
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    let buffer = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += value;
      const frames = buffer.split("\n\n");
      buffer = frames.pop();
      frames.forEach((frame) => handle(JSON.parse(frame.slice(6))));
    }
  } catch {
    addMessage("Connection lost", "error");
  } finally {
    setBusy(false);
  }
}

function handle(event) {
  if (event.type === "token") {
    bubble ??= addMessage("", "draft");
    bubble.textContent += event.text;
    bubble.scrollIntoView({ block: "end" });
  } else if (event.type === "step") {
    const item = el("li", `${event.node} (${event.ms} ms)`);
    if (event.detail) item.append(document.createElement("br"), el("small", event.detail));
    $("trace").append(item);
    // A failed verification means the draft is discarded and regenerated
    if (event.node === "verify" && event.detail !== "grounded" && bubble) bubble.textContent = "";
  } else if (event.type === "error") {
    addMessage(event.message, "error");
  } else {
    finish(event);
  }
}

function finish(event) {
  // After approval the answer is already on screen; only the ticket result is new
  if (event.answer && !document.body.dataset.resuming) {
    bubble ??= addMessage("", "");
    bubble.textContent = event.answer;
    bubble.classList.remove("draft");
    bubble.append(el("div", `${event.outcome ?? ""} · ${(event.ms / 1000).toFixed(1)}s`, "note"));
  }
  $("sources").replaceChildren(
    ...event.sources.map((s) => {
      const details = el("details");
      details.append(el("summary", `${s.id} ${s.title} - ${s.section}`), s.content);
      return details;
    }),
  );
  if (event.type === "approval_required") askApproval(event.ticket);
  else if (event.ticket) addMessage(`Ticket ${event.ticket.id} created (${event.ticket.severity})`, "");
  else if (document.body.dataset.resuming) addMessage("Ticket not created.", "");
}

function askApproval(ticket) {
  const card = addMessage(`Proposed ticket [${ticket.severity}] ${ticket.title}\n\n${ticket.description}\n\n`, "");
  const decide = async (approved) => {
    if (busy) return;
    card.querySelectorAll("button").forEach((b) => (b.disabled = true));
    document.body.dataset.resuming = "1";
    await call("/api/approve", { approved });
    delete document.body.dataset.resuming;
  };
  for (const [label, approved, cls] of [["Create ticket", true, "primary"], ["Reject", false, ""]]) {
    const button = el("button", label, cls);
    button.type = "button";
    button.onclick = () => decide(approved);
    card.append(button, " ");
  }
}

function ask(text) {
  if (busy || !text.trim()) return;
  document.querySelector(".examples")?.remove();
  addMessage(text, "user");
  $("trace").replaceChildren();
  $("sources").replaceChildren();
  call("/api/chat", { message: text });
}

$("form").addEventListener("submit", (e) => {
  e.preventDefault();
  ask($("input").value);
  $("input").value = "";
});
document.querySelectorAll(".examples button").forEach((b) => (b.onclick = () => ask(b.textContent)));
$("reset").onclick = () => location.reload();
