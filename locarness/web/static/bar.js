// The chat bar (D-130 (3), UI-9): the message field, the Plan | Execute switch, the model label.
// Nothing is sent yet: starting the loop from the UI is step 2 (its own decision); the field says so.
import { el, remember, recall } from "./ui.js";

const MODE_KEY = "locarness.mode";  // "plan" | "execute"
const STEP2 = "sending arrives with step 2: the loop started from the UI";

export function currentMode() { return recall(MODE_KEY, "execute"); }

function modeSwitch() {
  const buttons = ["plan", "execute"].map((m) => el("button", { type: "button", "data-mode": m }, m === "plan" ? "Plan" : "Execute"));
  const paint = () => buttons.forEach((b) => b.classList.toggle("on", b.dataset.mode === currentMode()));
  buttons.forEach((b) => { b.onclick = () => { remember(MODE_KEY, b.dataset.mode); paint(); }; });
  paint();
  return el("span", { class: "switch", role: "group", "aria-label": "Mode" }, ...buttons);
}

export function initBar() {
  const field = el("textarea", { placeholder: "Message Locarness…", "aria-label": "Message" });
  const box = el("div", { class: "bar-box" }, field,
    el("div", { class: "bar-row" }, el("span", { class: "tag" }, STEP2), modeSwitch()));
  document.getElementById("bar").replaceChildren(box);
}

// The top bar's model label: the config's model and profile, or the fact that a bare store has none.
export function showModel(project) {
  const label = project && project.model ? project.model + " · " + project.profile : "no model configured";
  document.getElementById("model").textContent = label;
}
