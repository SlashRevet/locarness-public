// The sidebar (D-130 (1), UI-13's first cut): the project picker and the runs, newest first; collapses to an icon rail.
import { el, go, projectPath, remember, recall } from "./ui.js";

const SIDEBAR_KEY = "locarness.sidebar";  // "full" | "mini"

export function initSidebar() {
  const shell = document.getElementById("shell");
  // A narrow screen starts collapsed unless the viewer chose otherwise (the sidebar overlays the content there).
  const narrow = window.matchMedia("(max-width: 768px)").matches;
  shell.classList.toggle("mini", recall(SIDEBAR_KEY, narrow ? "mini" : "full") === "mini");
  document.getElementById("side-toggle").onclick = () => {
    const mini = shell.classList.toggle("mini");
    remember(SIDEBAR_KEY, mini ? "mini" : "full");
  };
}

// One row per run: the end-reason dot, the run id, the item id, its title muted.
export function renderRuns(name, runs, activeId) {
  const list = document.getElementById("runs");
  const rows = runs.map((r) => el("li", { class: r.id === activeId ? "active" : null, title: r.started,
                                          onclick: () => go(projectPath(name) + "/runs/" + r.id) },
    el("span", { class: "dot dot-" + r.end_label }), el("span", { class: "mono nowrap" }, "run " + r.id),
    el("span", { class: "mono nowrap" }, r.item_id), el("span", { class: "title" }, r.item_title)));
  list.replaceChildren(...(rows.length ? rows : [el("li", { class: "muted" }, "No runs yet.")]));
}
