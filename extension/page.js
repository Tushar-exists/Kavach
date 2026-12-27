// Stops a message just before it is sent, if it holds something private, and shows it again with
// names in place of the values. You then send it yourself. Nothing is stored or sent anywhere.
"use strict";

(() => {
  const names = new KavachMask.Names();
  const WORDS = { secret: "password or key", email: "email address", card: "card number", aadhaar: "Aadhaar number", pan: "PAN", phone: "phone number", ssn: "Social Security number", iban: "bank account" };
  const SEND = 'button[data-testid="send-button"], #composer-submit-button, button[type="submit"], button[aria-label^="Send" i], button[aria-label^="Submit" i]';
  let asIs = ""; // the text you chose to send unchanged
  let held = 0; // until when the press that was stopped is still going on

  const box = () => {
    const now = document.activeElement?.closest?.('textarea, [contenteditable="true"]');
    return now ?? [...document.querySelectorAll('textarea, [contenteditable="true"]')].filter((el) => el.offsetParent).at(-1);
  };
  const read = (el) => (el.tagName === "TEXTAREA" ? el.value : el.innerText);

  function write(el, text) {
    el.focus();
    if (el.tagName === "TEXTAREA") {
      // The page's own code watches the setter of this one element, so the original is used.
      Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value").set.call(el, text);
      el.dispatchEvent(new Event("input", { bubbles: true }));
      return;
    }
    getSelection().selectAllChildren(el);
    document.execCommand("insertText", false, text);
  }

  function check(event, el) {
    if (!el) return;
    const text = read(el);
    if (asIs && text.trim() === asIs) {
      setTimeout(() => (asIs = ""), 2000); // one press can be a pointerdown, a click and a submit
      return;
    }
    const { text: safe, hidden } = names.mask(text);
    if (!hidden.length) { if (names.values.size) small(); return; }
    event.preventDefault();
    event.stopImmediatePropagation();
    write(el, safe);
    show(hidden, () => { asIs = text.trim(); write(el, text); });
  }

  addEventListener("keydown", (event) => {
    if (event.key !== "Enter" || event.shiftKey || event.isComposing) return;
    const el = event.target.closest?.('textarea, [contenteditable="true"]');
    if (el) check(event, el);
  }, true);
  addEventListener("pointerdown", (event) => {
    if (!event.target.closest?.(SEND)) return;
    check(event, box());
    held = event.defaultPrevented ? Date.now() + 1000 : 0;
  }, true);
  addEventListener("click", (event) => {
    if (!event.target.closest?.(SEND)) return;
    if (Date.now() > held) return check(event, box());
    held = 0;
    event.preventDefault();
    event.stopImmediatePropagation();
  }, true);

  // A closed shadow root, so that the page can't read the values in it.
  let host = null;
  function close() { host?.remove(); host = null; }
  function open() {
    close();
    host = document.createElement("div");
    const root = host.attachShadow({ mode: "closed" });
    const style = document.createElement("style");
    style.textContent = `
      :host { all: initial; position: fixed; z-index: 2147483647; right: 20px; bottom: 20px; }
      section { box-sizing: border-box; width: min(360px, calc(100vw - 40px)); padding: 18px 20px; border-radius: 16px; background: #0c1a1d; color: #fff; font: 15px/1.5 system-ui, sans-serif; box-shadow: 0 16px 40px -12px rgb(12 26 29 / .5); }
      b { display: block; font-weight: 600; } p { margin: 2px 0 14px; color: #c3cfd1; }
      dl[hidden] { display: none !important; } dl { display: grid; grid-template-columns: auto 1fr; gap: 4px 14px; margin: 0 0 14px; font: 13px/1.5 ui-monospace, monospace; overflow-wrap: anywhere; } dd { margin: 0; } dt { color: #c3cfd1; }
      button { margin: 0 6px 0 0; padding: 8px 14px; border: 0; border-radius: 9px; background: #fff; color: #0c1a1d; font: 500 14px/1.4 system-ui, sans-serif; cursor: pointer; }
      button + button { background: #24373b; color: #fff; } button:focus-visible { outline: 2px solid #ffc24a; outline-offset: 2px; }`;
    const card = document.createElement("section");
    card.setAttribute("role", "status");
    root.append(style, card);
    document.documentElement.append(host);
    return (tag, text, into = card) => { const el = document.createElement(tag); el.textContent = text; into.append(el); return el; };
  }

  /** What stays once the message is gone, to look up a name that the answer uses. */
  function small() {
    const add = open();
    add("b", `Kavach hides ${names.values.size} private ${names.values.size > 1 ? "details" : "detail"} here`).style.marginBottom = "12px";
    lookUp(add);
    add("button", "Close").onclick = close;
  }

  function show(hidden, undo) {
    const add = open();
    const counts = Object.entries(Object.groupBy(hidden, (kind) => kind)).map(([kind, all]) => `${all.length} ${WORDS[kind]}${all.length > 1 ? (WORDS[kind].endsWith("s") ? "es" : "s") : ""}`);
    add("b", `Kavach hid ${counts.join(" and ")}`);
    add("p", "Press send again. The AI sees a name in its place, such as " + [...names.values.keys()].at(-1) + ".");
    lookUp(add);
    add("button", "Put them back").onclick = () => { close(); undo(); };
  }

  function lookUp(add) {
    const list = add("dl", "");
    list.hidden = true;
    for (const [name, value] of names.values) { add("dt", name, list); add("dd", value, list); }
    const look = add("button", "Show which is which");
    look.onclick = () => { list.hidden = !list.hidden; look.textContent = list.hidden ? "Show which is which" : "Hide them"; };
  }
})();
