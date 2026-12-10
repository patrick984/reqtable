const fs = require("fs");
const html = fs.readFileSync(process.argv[2], "utf8");
const scripts = [...html.matchAll(/<script([^>]*)>([\s\S]*?)<\/script>/g)];
const dataText = scripts.find(m => /reqtable-data/.test(m[1]))[2];
const app = scripts.find(m => !/reqtable-data/.test(m[1]))[2];

const registry = new Map();
globalThis.El = class El {
  constructor(key) {
    this.key = key; this.tag = key; this.dataset = {}; this.style = {}; this.children = []; this.listeners = {};
    this.attrs = {}; this.hidden = false; this.value = ""; this.checked = false; this.textContent = "";
    this._html = ""; this.parentNode = null; this.open = false; this.disabled = false;
    this.classes = new Set(); this.tabIndex = 0; this.offsetHeight = 40; this.offsetWidth = 100;
    this.clientWidth = 1200; this.clientHeight = 700; this.scrollTop = 0; this.scrollLeft = 0;
    this.options = [];
    const self = this;
    this.classList = {
      add: (...c) => c.forEach(x => self.classes.add(x)), remove: (...c) => c.forEach(x => self.classes.delete(x)),
      toggle: (c, on) => { const want = on === undefined ? !self.classes.has(c) : on; want ? self.classes.add(c) : self.classes.delete(c); return want; },
      contains: c => self.classes.has(c),
    };
  }
  get innerHTML() { return this._html; }
  set innerHTML(v) { this._html = v; this.children = []; }
  get className() { return [...this.classes].join(" "); }
  set className(v) { this.classes = new Set(String(v).split(/\s+/).filter(Boolean)); }
  get parentElement() { return this.parentNode ?? (this.static ? get("parent:" + this.key) : null); }
  get rows() { return []; }
  get firstElementChild() { return this.children[0] ?? null; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return this.attrs[k] ?? null; }
  removeAttribute(k) { delete this.attrs[k]; }
  hasAttribute(k) { return k in this.attrs; }
  append(...c) { for (const x of c) { x.parentNode = this; this.children.push(x); } }
  appendChild(c) { this.append(c); return c; }
  replaceChildren(...c) { this.children = []; this.append(...c); }
  remove() { if (this.parentNode) this.parentNode.children = this.parentNode.children.filter(c => c !== this); }
  addEventListener(t, h) { (this.listeners[t] ??= []).push(h); }
  removeEventListener() {}
  dispatch(type, event) {
    const e = { type, target: this, defaultPrevented: false, preventDefault() { this.defaultPrevented = true; }, stopPropagation() {}, ...event };
    for (const h of this.listeners[type] ?? []) h(e);
    return e;
  }
  querySelector(sel) { return sel.startsWith("#") ? get(sel) : fakeChild(this, sel); }
  querySelectorAll() { return []; }
  closest(sel) {
    const parts = sel.split(",").map(p => p.trim());
    const match = (n, p) => p.startsWith("[data-") ? (p.slice(6, -1).replace(/-./g, m => m[1].toUpperCase()) in n.dataset)
      : p.startsWith(".") ? n.classes.has(p.slice(1)) : p.startsWith("#") ? n.key === p : n.tag === p;
    for (let n = this; n; n = n.parentNode) if (parts.some(p => match(n, p))) return n;
    return this.static ? get("closest:" + this.key + ":" + sel) : null;
  }
  contains() { return false; }
  matches() { return false; }
  focus() { document.activeElement = this; }
  blur() {}
  select() {}
  click() { this.dispatch("click"); }
  scrollIntoView() {}
  showModal() { this.open = true; }
  show() { this.open = true; }
  close() { this.open = false; }
  getBoundingClientRect() { return { left: 0, top: 0, right: 100, bottom: 40, width: 100, height: 40, x: 0, y: 0 }; }
  setPointerCapture() {}
  animate() {}
  cloneNode() { const e = new El(this.key); e.value = this.value; return e; }
  insertAdjacentHTML() {}
  prepend() {}
  before() {}
  after() {}
  setSelectionRange() {}
  getContext() { return { font: "", measureText: t => ({ width: String(t).length * 7 }) }; }
  requestSubmit() { this.dispatch("submit"); }
}
function fakeChild(parent, sel) {
  const k = parent.key + " " + sel;
  return get(k);
}
function get(sel) {
  if (!registry.has(sel)) { const e = new El(sel); e.static = true; registry.set(sel, e); }
  return registry.get(sel);
}
const document = {
  activeElement: null, hidden: false, readyState: "complete",
  documentElement: Object.assign(new El("html"), { clientWidth: 1200, clientHeight: 800 }),
  body: new El("body"), head: new El("head"),
  querySelector: get, querySelectorAll: () => [],
  getElementById: id => get("#" + id),
  createElement: tag => new El(tag),
  createTextNode: t => ({ textContent: t }),
  addEventListener(t, h) { (document.listeners[t] ??= []).push(h); }, listeners: {},
  removeEventListener() {}, fonts: { ready: Promise.resolve() },
  execCommand() { return false; },
};
get("#reqtable-data").textContent = dataText;
const noop = () => {};
const win = {
  addEventListener: noop, removeEventListener: noop, matchMedia: () => ({ matches: false, addEventListener: noop, addListener: noop }),
  innerWidth: 1200, innerHeight: 800, getComputedStyle: () => ({ getPropertyValue: () => "" }),
  history: { state: null, replaceState: noop, pushState: noop }, location: { hash: "", href: "file:///x.html", search: "" },
  localStorage: { getItem: () => null, setItem: noop, removeItem: noop }, sessionStorage: { getItem: () => null, setItem: noop, removeItem: noop },
  requestAnimationFrame: f => setTimeout(f, 0), cancelAnimationFrame: noop, scrollTo: noop,
  alert: m => { throw new Error("alert: " + m); }, confirm: () => true, prompt: () => null,
  navigator: { clipboard: {}, userAgent: "node", platform: "Linux" },
  ResizeObserver: class { observe() {} disconnect() {} }, IntersectionObserver: class { observe() {} },
  Option: class { constructor(text, value) { this.textContent = text; this.value = value; this.text = text; } cloneNode() { return new win.Option(this.text, this.value); } },
  Blob: class {}, URL: { createObjectURL: () => "blob:x", revokeObjectURL: noop },
};
Object.assign(globalThis, win, { document, window: globalThis });
globalThis.matchMedia = win.matchMedia;
globalThis.getComputedStyle = win.getComputedStyle;
globalThis.history = win.history;
globalThis.location = win.location;
globalThis.localStorage = win.localStorage;
globalThis.sessionStorage = win.sessionStorage;
globalThis.navigator = win.navigator;
globalThis.__reg = registry;
globalThis.__get = get;
globalThis.assert = require("node:assert/strict");
(0, eval)(app + "\n" + fs.readFileSync(process.argv[3], "utf8"));
