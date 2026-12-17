// The run as a thread (D-130 (2), UI-1's run block, UI-9): the run's header, then one card per step.
import { el, go, projectPath, reason, pre, setCrumbs } from "./ui.js";

// The project's home: its name, then the open questions as the chat's first content (D-131).
export function showEmpty(name, panel) {
  setCrumbs([[name, null]]);
  document.getElementById("view").replaceChildren(el("div", { class: panel ? "home" : "empty" },
    el("h1", {}, "Locarness · " + name), el("p", { class: "muted" }, "Pick a run on the left. Its steps show as a thread; a step opens the inspector."),
    panel));
}

function reportView(rep) {
  if (!rep) return el("p", { class: "muted" }, "No run summary yet (the run has not ended).");
  const fields = Object.entries(rep.fields).flatMap(([k, v]) => [el("dt", {}, k), el("dd", {}, v)]);
  return el("div", {}, el("p", {}, rep.headline, " ", el("span", { class: "muted mono" }, "[" + rep.anchor + "]")), el("dl", {}, ...fields));
}

// One step: what the model said (its note), what it did (the action), what the harness answered (the result).
function card(name, run, s) {
  return el("article", { class: "card", onclick: () => go(projectPath(name) + "/runs/" + run.id + "/steps/" + s.n) },
    el("div", { class: "meta" }, el("span", {}, "#" + s.n), el("span", {}, s.seconds + " s"),
      el("span", {}, s.prompt_tokens + " / " + s.completion_tokens + " tokens"), el("span", {}, s.reasoning_chars + " reasoning chars")),
    s.note ? el("p", { class: "note" }, s.note) : null,
    el("p", { class: "action mono" }, el("span", { class: s.valid ? null : "invalid" }, s.action), " ", s.args),
    el("p", { class: "result mono" }, s.result_line),
    ...s.notices.map((n) => el("div", { class: "notice" }, "! " + n)));
}

export function showThread(name, run) {
  setCrumbs([[name, projectPath(name)], ["run " + run.id, null]]);
  document.getElementById("view").replaceChildren(
    el("h1", {}, "Run " + run.id + " · " + run.item_id + " · " + run.item_title + " · ", reason(run.end_label)),
    el("dl", {}, el("dt", {}, "Started"), el("dd", { class: "mono" }, run.started), el("dt", {}, "Ended"),
      el("dd", { class: "mono" }, run.ended || ""), el("dt", {}, "Acceptance"), el("dd", { class: "mono" }, run.accept),
      el("dt", {}, "Git"), el("dd", { class: "mono" }, run.git)),
    el("details", {}, el("summary", {}, "Goal"), pre(run.goal)),
    el("h2", {}, "Report"), reportView(run.report),
    el("h2", {}, "Steps"), ...run.steps.map((s) => card(name, run, s)));
}
