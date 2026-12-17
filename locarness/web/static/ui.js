// Shared helpers of the Locarness UI (D-071, D-130): DOM building, the API, small renderers.
// Data is only ever set as textContent, never as HTML: prompts and outputs hold arbitrary text.

// el("td", {class: "num"}, "12", otherNode): a DOM node with attributes and text/node children.
export function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k === "onclick") node.onclick = v;
    else if (v !== null && v !== undefined && v !== false) node.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children) {
    if (c === null || c === undefined) continue;
    node.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return node;
}

export async function api(path) {
  const r = await fetch("/api" + path);
  const body = await r.json();
  if (!r.ok) throw new Error(body.detail || r.statusText);
  return body;
}

export const go = (hash) => { location.hash = hash; };
export const projectPath = (name) => "/p/" + encodeURIComponent(name);
export const reason = (label) => el("span", { class: "reason reason-" + label }, label);
export const pre = (text, cls) => el("pre", { class: cls }, text);

// A per-browser convenience (a collapsed sidebar, the chosen mode): storage may be absent or throw.
export function remember(key, value) {
  try { localStorage.setItem(key, value); } catch (e) { /* private window or blocked storage: the choice lives for the page only */ }
}
export function recall(key, fallback) {
  try { return localStorage.getItem(key) ?? fallback; } catch (e) { return fallback; }
}

export function setCrumbs(parts) {
  const crumbs = document.getElementById("crumbs");
  crumbs.replaceChildren(...parts.flatMap(([text, hash], i) => [i ? " / " : "", hash ? el("a", { href: "#" + hash }, text) : text]));
}
