// run with node --test scripts/test_calendar_navigation.cjs
// this small fake browser checks calendar requests without adding a test dependency
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const source = fs.readFileSync(path.join(__dirname, "../kitlab/kitlabproj/static/js/rental_calendar.js"), "utf8");

// give each fake control the events and attributes used by the real calendar script
class Control {
  constructor(kind = "") {
    this.kind = kind;
    this.dataset = {};
    this.attributes = {};
    this.listeners = {};
    this.hidden = false;
    this.disabled = false;
    this.value = "";
    this.textContent = "";
    this.classList = { toggle() {} };
  }
  addEventListener(name, callback) { (this.listeners[name] ||= []).push(callback); }
  dispatchEvent(event) {
    for (const callback of this.listeners[event.type] || []) callback(event);
    if (event.bubbles && this.parent) this.parent.dispatchEvent(event);
  }
  setAttribute(name, value) { this.attributes[name] = value; }
  removeAttribute(name) { delete this.attributes[name]; }
  closest(selector) { return (selector === "a[data-month]" && this.kind === "link") ||
    (selector === ".calendar-day" && this.kind === "day") ? this : null; }
}

// read the previous or following month without depending on the computers timezone
function adjacentMonth(month, offset) {
  const date = new Date(month + "-01T12:00:00Z");
  date.setUTCMonth(date.getUTCMonth() + offset);
  return date.toISOString().slice(0, 7);
}

// create an isolated page so each test starts with the same dates, extra and scroll position
function page(fetchReply) {
  const start = new Control(); start.value = "2026-11-25";
  const end = new Control(); end.value = "2026-11-25";
  const hiddenMonth = new Control(); hiddenMonth.value = "2026-11";
  const form = new Control(); form.action = "http://kitlab.test/kits/1/";
  start.parent = form; end.parent = form;
  form.extras = ["8"];
  form.querySelector = () => hiddenMonth;
  const quote = new Control(), notification = new Control(), suggestions = new Control(), stale = new Control();
  stale.hidden = true;
  const document = { activeElement: null };
  const window = { scrollX: 12, scrollY: 850, scrollTo(x, y) { this.scrollX = x; this.scrollY = y; },
    location: { assign() { assert.fail("month navigation must not reload the page"); } } };
  const calendar = new Control();

  // rebuilding these controls simulates replacing a server-rendered month and losing its old buttons
  function install(month, rangeStart = start.value) {
    calendar.month = month;
    calendar.dataset.rangeStart = rangeStart;
    calendar.message = new Control();
    calendar.links = ["previous", "next"].map((direction) => {
      const link = new Control("link");
      link.dataset = { direction, month: adjacentMonth(month, direction === "next" ? 1 : -1) };
      link.focus = (options) => { document.activeElement = link; link.focusOptions = options; };
      return link;
    });
    calendar.days = [1, 2, 3].map((number) => {
      const day = new Control("day");
      day.dataset = { date: month + "-0" + number, available: "true", rangeReason: "" };
      return day;
    });
  }
  install("2026-11");
  calendar.querySelectorAll = (selector) => selector === ".calendar-day" ? calendar.days : calendar.links;
  calendar.querySelector = (selector) => selector === "#calendar-selection" ? calendar.message :
    selector === "a[data-month]" ? calendar.links[0] :
    calendar.links.find((link) => selector.includes('"' + link.dataset.direction + '"'));
  Object.defineProperty(calendar, "innerHTML", { set(text) {
    const data = JSON.parse(text);
    install(data.month, data.rangeStart);
    window.scrollY = 0; // simulate browser movement caused by the replaced layout
  } });
  const ids = { "rental-calendar": calendar, start, end, "availability-notification": notification,
    "addon-suggestions": suggestions, "suggestions-stale": stale };
  document.getElementById = (id) => ids[id];
  document.querySelector = (selector) => selector === ".quote-form" ? form : quote;
  const requests = [];
  const successful = (url) => ({ ok: true, text: async () => JSON.stringify({
    month: new URL(url).searchParams.get("calendar_month"), rangeStart: start.value,
  }) });
  const context = { document, window, AbortController, URLSearchParams,
    Event: class { constructor(type, options = {}) { this.type = type; Object.assign(this, options); } },
    FormData: class extends Array { constructor() {
      super(["start", start.value], ["end", end.value], ["calendar_month", hiddenMonth.value],
        ...form.extras.map((id) => ["addon", id]));
    } },
    // the parser fixture supplies only the server fragment and month field this script consumes
    DOMParser: class { parseFromString(text) {
      const data = JSON.parse(text);
      return { getElementById: () => data.month ? { innerHTML: text, dataset: { rangeStart: data.rangeStart } } : null,
        querySelector: () => data.month ? { value: data.month } : null };
    } },
    fetch: (url, options) => { requests.push({ url, options }); return fetchReply ?
      fetchReply(url, options, requests.length, successful) : Promise.resolve(successful(url)); },
  };
  vm.runInNewContext(source, context);
  const click = (target) => calendar.dispatchEvent({ type: "click", target, preventDefault() {} });
  return { calendar, form, start, end, hiddenMonth, quote, suggestions, stale, notification,
    document, window, requests, click, next: () => click(calendar.links[1]), previous: () => click(calendar.links[0]) };
}

// allow the real async handler to finish its fetch, body read and cleanup
const settled = () => new Promise((resolve) => setImmediate(resolve));

// check that the page and its unsaved fields survive both navigation directions
test("month changes keep scroll, dates, extras and a valid quote", async () => {
  const p = page();
  p.next(); await settled();
  assert.equal(p.calendar.month, "2026-12");
  assert.equal(p.window.scrollY, 850);
  assert.equal(p.window.scrollX, 12);
  assert.equal(p.start.value, "2026-11-25");
  assert.equal(p.end.value, "2026-11-25");
  assert.equal(new URL(p.requests[0].url).searchParams.get("addon"), "8");
  assert.equal(p.quote.hidden, false);
  assert.equal(p.hiddenMonth.value, "2026-12");
  p.previous(); await settled();
  assert.equal(p.calendar.month, "2026-11");
  assert.equal(p.window.scrollY, 850);
});

// keyboard focus should stay on a usable arrow without scrolling to it
test("keyboard month navigation preserves focus without scrolling", async () => {
  const p = page(); p.document.activeElement = p.calendar.links[1];
  p.next(); await settled();
  assert.equal(p.document.activeElement, p.calendar.links[1]);
  assert.equal(p.document.activeElement.focusOptions.preventScroll, true);
});

// repeated clicks while waiting should still request only one month
test("rapid repeated clicks cannot skip ahead or start duplicate requests", async () => {
  let finish;
  const p = page((url, options, count, success) => new Promise((resolve) => { finish = () => resolve(success(url)); }));
  p.next(); p.next();
  assert.equal(p.requests.length, 1);
  p.window.scrollY = 1234;
  finish(); await settled();
  assert.equal(p.calendar.month, "2026-12");
  assert.equal(p.window.scrollY, 1234);
});

// a failed request must leave the original month usable for another attempt
test("network failures show a retry message and recover", async () => {
  const p = page((url, options, count, success) => count === 1 ? Promise.reject(new Error("offline")) : Promise.resolve(success(url)));
  p.next(); await settled();
  assert.equal(p.calendar.month, "2026-11");
  assert.match(p.calendar.message.textContent, /Could not load that month/);
  assert.equal(p.calendar.attributes["aria-busy"], undefined);
  p.next(); await settled();
  assert.equal(p.calendar.month, "2026-12");
});

// a successful response must still contain the expected calendar before anything is replaced
test("incomplete server responses preserve the old calendar", async () => {
  const p = page(() => Promise.resolve({ ok: true, text: async () => "{}" }));
  p.next(); await settled();
  assert.equal(p.calendar.month, "2026-11");
  assert.match(p.calendar.message.textContent, /Could not load that month/);
  assert.equal(p.window.scrollY, 850);
});

// changing a form field cancels a response based on the previous choices
test("editing dates cancels stale month requests and hides the old quote", async () => {
  const p = page((url, options) => new Promise((resolve, reject) => {
    options.signal.addEventListener("abort", () => { const error = new Error("cancelled"); error.name = "AbortError"; reject(error); });
  }));
  p.next();
  p.start.value = "2026-11-26";
  p.form.dispatchEvent({ type: "input" }); await settled();
  assert.equal(p.requests[0].options.signal.aborted, true);
  assert.equal(p.calendar.month, "2026-11");
  assert.equal(p.start.value, "2026-11-26");
  assert.equal(p.quote.hidden, true);
  assert.equal(p.suggestions.hidden, true);
  assert.equal(p.calendar.attributes["aria-busy"], undefined);
});

// newly rendered buttons must still update the original date inputs
test("day selection works after replacing the month", async () => {
  const p = page(); p.next(); await settled();
  p.click(p.calendar.days[0]);
  assert.equal(p.start.value, "2026-11-25");
  assert.equal(p.end.value, "2026-12-01");
  assert.equal(p.quote.hidden, true);
});

// keep the server-provided warning when a range crosses blocked stock in another month
test("replacement months retain cross-month availability warnings", async () => {
  const p = page(); p.next(); await settled();
  p.calendar.days[0].dataset.rangeReason = "Equipment is already booked between these dates.";
  p.click(p.calendar.days[0]);
  assert.equal(p.end.value, "2026-11-25");
  assert.match(p.calendar.message.textContent, /already booked/);
});
