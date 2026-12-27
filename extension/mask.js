// Finds private details in a text and swaps them for names such as <EMAIL_1>.
// The same made-up cases, in tests/private.json, check this file and Kavach's Python code.
"use strict";

const KavachMask = (() => {
  const digits = (text) => text.replace(/\D/g, "");

  function luhn(text) {
    const all = digits(text);
    let sum = 0;
    for (let at = 0; at < all.length; at++) {
      let n = +all[all.length - 1 - at];
      if (at % 2) n = n > 4 ? n * 2 - 9 : n * 2;
      sum += n;
    }
    return sum % 10 === 0 && new Set(all).size > 1;
  }

  const TIMES = ["0123456789", "1234067895", "2340178956", "3401289567", "4012395678", "5987604321", "6598710432", "7659821043", "8765932104", "9876543210"];
  const MOVES = ["0123456789", "1576283094", "5803796142", "8916043527", "9453126870", "4286573901", "2793806415", "7046913258"];
  const verhoeff = (text) => [...digits(text)].reverse().reduce((check, n, at) => +TIMES[check][+MOVES[at % 8][+n]], 0) === 0;

  function iban(text) {
    const code = text.replace(/ /g, "");
    if (code.length < 15 || code.length > 34) return false;
    const number = [...code.slice(4) + code.slice(0, 4)].map((c) => parseInt(c, 36)).join("");
    return [...number].reduce((rest, n) => (rest * 10 + +n) % 97, 0) === 1;
  }

  const NAMED = "(?:pass(?:word|wd|phrase|code)?|secret|token|(?:secret|access|api|private)[_-]?key)";
  // Earlier kinds claim their place first. A group called `value` is the part to hide.
  const KINDS = [
    ["secret", /(?<![\w-])(?:sk-(?=[\w-]*\d)[\w-]{20,}|AIza[\w-]{35}|hf_[A-Za-z0-9]{30,}|gsk_[A-Za-z0-9]{40,}|A(?:KI|SI)A[A-Z0-9]{16}|gh[opsur]_[A-Za-z0-9]{36}|github_pat_\w{60,}|glpat-[\w-]{20,}|[sr]k_(?:live|test)_[A-Za-z0-9]{16,}|xox[abeoprs]-[\w-]{10,}|npm_[A-Za-z0-9]{36})/g],
    ["secret", /-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----/g],
    ["secret", /\beyJ[\w-]{10,}\.eyJ[\w-]{10,}\.[\w-]{10,}/g],
    ["secret", /\b[a-z][a-z0-9+.-]{1,30}:\/\/[^\s:/@'"<>]*:(?<value>[^\s/@'"<>${}]{3,})@/g],
    ["secret", new RegExp(`(?<![A-Za-z])${NAMED}["']?[ \\t]*[:=][ \\t]*["']?(?<value>(?=\\S*\\d)[^\\s"'\`<>(){}\\[\\],;]{8,})`, "gi")],
    ["iban", /\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,3})?\b/g, iban],
    ["ssn", /(?<![\w.-])(?!000|666|9)\d{3}-(?!00)\d\d-(?!0000)\d{4}(?![\w-])/g],
    ["email", /(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+/g],
    ["card", /(?<![\d+])\d(?:[ -]?\d){12,18}(?!\d)/g, luhn],
    ["aadhaar", /(?<!\d)[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}(?!\d)/g, verhoeff],
    ["pan", /\b[A-Z]{3}[ABCFGHJLPT][A-Z]\d{4}[A-Z]\b/gi],
    ["phone", /(?<![\d+])(?:\+?91[ -]?|0)?[6-9](?:\d{9}|\d{4}[ -]\d{5}|\d{2}[ -]\d{3}[ -]\d{4})(?!\d)|(?<![\w+])\+[1-9]\d{0,2}(?:[ .-]?\(?\d{1,4}\)?){2,5}(?![\d-])|(?<![\w.+-])(?:1[ .-])?(?:\([2-9]\d\d\) ?|[2-9]\d\d[.-])[2-9]\d\d[.-]\d{4}(?![\w-])/g, (text) => !text.startsWith("+") || (digits(text).length > 7 && digits(text).length < 16)],
  ];

  function find(text) {
    const found = [];
    for (const [kind, pattern, valid] of KINDS) {
      for (const hit of text.matchAll(pattern)) {
        if (valid && !valid(hit[0])) continue;
        const value = hit.groups?.value ?? hit[0];
        const start = hit.index + hit[0].lastIndexOf(value);
        const end = start + value.length;
        if (!found.some((f) => start < f.end && f.start < end)) found.push({ kind, start, end });
      }
    }
    return found.sort((a, b) => a.start - b.start);
  }

  /** Remembers which name stands for what, for as long as this page is open. */
  class Names {
    constructor() { this.names = new Map(); this.values = new Map(); }
    mask(text) {
      let out = "", last = 0;
      const hidden = [];
      for (const { kind, start, end } of find(text)) {
        const value = text.slice(start, end), key = `${kind} ${kind === "secret" ? value : value.toLowerCase().replace(/[ -]/g, "")}`;
        if (!this.names.has(key)) {
          const count = [...this.names.keys()].filter((k) => k.startsWith(`${kind} `)).length + 1;
          this.names.set(key, `<${kind.toUpperCase()}_${count}>`);
          this.values.set(this.names.get(key), value);
        }
        hidden.push(kind);
        out += text.slice(last, start) + this.names.get(key);
        last = end;
      }
      return { text: out + text.slice(last), hidden };
    }
  }
  return { find, Names };
})();

if (typeof module !== "undefined") module.exports = KavachMask;
