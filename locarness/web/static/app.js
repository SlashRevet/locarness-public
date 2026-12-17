// Locarness UI (D-071, D-130): a thin client (FE-1) that fetches the JSON views and renders them.
// Routing: #/p/<name>[/runs/<id>[/steps/<n>]] mirrors the API paths.
import { el, api, go, projectPath } from "./ui.js";
import { initSidebar, renderRuns } from "./sidebar.js";
import { initBar, showModel } from "./bar.js";
import { showEmpty, showThread } from "./thread.js";
import { showStep } from "./inspector.js";
import { questionsPanel } from "./questions.js";

const view = document.getElementById("view");
const picker = document.getElementById("project");
let projects = [];

async function showProject(name, runId, stepN) {
  const runs = await api(projectPath(name) + "/runs");
  renderRuns(name, runs, runId);
  showModel(projects.find((p) => p.name === name));
  if (stepN) showStep(name, await api(projectPath(name) + "/runs/" + runId + "/steps/" + stepN));
  else if (runId) showThread(name, await api(projectPath(name) + "/runs/" + runId));
  else showEmpty(name, await questionsPanel(name));
}

async function route() {
  const parts = location.hash.replace(/^#\/?/, "").split("/").map(decodeURIComponent);
  try {
    if (parts[0] !== "p" || !parts[1]) {
      if (picker.options.length) go(projectPath(picker.options[0].value));
      return;
    }
    picker.value = parts[1];
    const runId = parts[2] === "runs" ? Number(parts[3]) : null;
    await showProject(parts[1], runId, parts[4] === "steps" ? Number(parts[5]) : null);
    view.scrollTo(0, 0);
  } catch (e) {
    view.replaceChildren(el("p", { class: "error" }, "Error: " + e.message));
  }
}

async function start() {
  initSidebar();
  initBar();
  try {
    projects = await api("/projects");
    picker.replaceChildren(...projects.map((p) => el("option", { value: p.name, title: p.workspace || "store opened by path" }, p.name)));
  } catch (e) {
    view.replaceChildren(el("p", { class: "error" }, "Error: " + e.message));
    return;
  }
  picker.onchange = () => go(projectPath(picker.value));
  window.onhashchange = route;
  route();
}

start();
