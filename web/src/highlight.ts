import highlighter from "highlight.js/lib/core";
import ini from "highlight.js/lib/languages/ini";
import json from "highlight.js/lib/languages/json";
import python from "highlight.js/lib/languages/python";
import typescript from "highlight.js/lib/languages/typescript";
import yaml from "highlight.js/lib/languages/yaml";

for (const [name, language] of Object.entries({ ini, json, python, typescript, yaml })) highlighter.registerLanguage(name, language);
const BY_ENDING: Record<string, string> = {
  py: "python", ts: "typescript", tsx: "typescript", js: "typescript", jsx: "typescript", mjs: "typescript",
  json: "json", ipynb: "json", yaml: "yaml", yml: "yaml", toml: "ini", ini: "ini", env: "ini",
};

const escape = (text: string) => text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

/** Highlighted HTML, one string per line. A span that crosses lines is closed and opened again. */
export function highlight(path: string, text: string): string[] {
  const language = BY_ENDING[path.split(".").at(-1) ?? ""];
  const html = language && text.length < 100_000 ? highlighter.highlight(text, { language }).value : escape(text);
  let open: string[] = [];
  return html.split("\n").map((line) => {
    const start = open.join("");
    for (const tag of line.match(/<span[^>]*>|<\/span>/g) ?? []) open = tag === "</span>" ? open.slice(0, -1) : [...open, tag];
    return start + line + "</span>".repeat(open.length);
  });
}
