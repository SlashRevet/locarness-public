// The context inspector (D-071, UI-2): one step, what the model was sent, said and thought, what the harness did.
import { el, pre, projectPath, setCrumbs } from "./ui.js";

function userMessage(sections) {
  return sections.map((s) => s.collapsible
    ? el("details", { open: true }, el("summary", { class: "mono" }, s.title), pre(s.text))
    : el("div", {}, el("div", { class: "muted" }, s.title), pre(s.text)));
}

function messageView(m, sections) {
  const body = m.role === "user" && sections ? userMessage(sections) : [pre(m.content)];
  return el("section", {}, el("h2", {}, "Message: " + m.role), ...body);
}

function pager(name, st) {
  const base = projectPath(name) + "/runs/" + st.run_id + "/steps/";
  return el("p", { class: "pager" },
    st.n > 1 ? el("a", { href: "#" + base + (st.n - 1) }, "previous step") : null,
    st.n < st.count ? el("a", { href: "#" + base + (st.n + 1) }, "next step") : null);
}

export function showStep(name, st) {
  setCrumbs([[name, projectPath(name)], ["run " + st.run_id, projectPath(name) + "/runs/" + st.run_id], ["step " + st.n, null]]);
  document.getElementById("view").replaceChildren(
    el("h1", {}, "Step " + st.n + " of " + st.count + " · " + st.id + " · ", el("span", { class: st.valid ? "mono" : "mono invalid" }, st.action)),
    pager(name, st),
    el("dl", {}, el("dt", {}, "Args"), el("dd", { class: "mono" }, st.args), el("dt", {}, "Note"), el("dd", {}, st.note),
      el("dt", {}, "Seconds"), el("dd", {}, st.seconds), el("dt", {}, "Tokens in / out"), el("dd", {}, st.prompt_tokens + " / " + st.completion_tokens),
      el("dt", {}, "Fed"), el("dd", { class: "mono" }, st.fed.join(", ")), el("dt", {}, "Queried"), el("dd", { class: "mono" }, st.queried.join(", "))),
    ...st.messages.map((m) => messageView(m, st.user_sections)),
    el("h2", {}, "Raw output"), pre(st.output),
    el("details", {}, el("summary", {}, "Reasoning (" + st.reasoning_chars + " chars, never shown to the model again)"), pre(st.reasoning)),
    el("h2", {}, "Result"), pre(st.result),
    ...st.notices.map((x) => el("div", { class: "notice" }, "! " + x)));
}
