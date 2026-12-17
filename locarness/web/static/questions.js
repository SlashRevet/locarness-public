// The questions panel (D-131, UI-6, D-016): the project's open Q records, options as clicks, free text on every one.
import { el, api } from "./ui.js";

async function post(path, payload) {
  const r = await fetch("/api" + path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
  const body = await r.json();
  if (!r.ok) throw new Error(body.detail || r.statusText);
  return body;
}

// One question: title, body, its options as buttons (the recommendation marked), a text field, one Answer button.
function card(name, q, onAnswered) {
  const text = el("textarea", { placeholder: "Your answer…", "aria-label": "Answer to " + q.id, rows: 2 });
  const status = el("span", { class: "tag" });
  const send = async (payload) => {
    try { await post("/p/" + encodeURIComponent(name) + "/questions/" + encodeURIComponent(q.id) + "/answer", payload); onAnswered(); }
    catch (e) { status.textContent = e.message; status.classList.add("error"); }
  };
  const options = q.options.map((o) => el("button", { type: "button", class: o.recommended ? "option on" : "option",
    onclick: () => send({ option: o.key, text: text.value }) }, "(" + o.key + ") " + o.text + (o.recommended ? " · recommended" : "")));
  return el("article", { class: "card question" },
    el("div", { class: "meta" }, el("span", { class: "mono" }, q.id), el("span", {}, q.domains.join(", ")), el("span", {}, q.created)),
    // The initial run's title is the body's first line clipped, so the body alone is shown then (never twice).
    el("p", { class: "note" }, q.body.startsWith(q.title.replace(/…$/, "")) ? q.body : q.title),
    q.body.startsWith(q.title.replace(/…$/, "")) ? null : el("p", { class: "result" }, q.body),
    options.length ? el("div", { class: "options" }, ...options) : null,
    el("div", { class: "answer-row" }, text, el("button", { type: "button", onclick: () => send({ text: text.value }) }, "Answer"), status));
}

export async function questionsPanel(name) {
  const list = await api("/p/" + encodeURIComponent(name) + "/questions");
  const box = el("section", { class: "questions" });
  const render = (qs) => box.replaceChildren(
    el("h2", {}, qs.length ? "Open questions (" + qs.length + ")" : "No open questions"),
    ...qs.map((q) => card(name, q, async () => render(await api("/p/" + encodeURIComponent(name) + "/questions")))));
  render(list);
  return box;
}
