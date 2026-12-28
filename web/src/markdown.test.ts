import { expect, test } from "vitest";
import { blocks, pieces, slug, target } from "./markdown";

const RAW = import.meta.glob<string>("../../docs/*.md", { query: "?raw", import: "default", eager: true });
const PAGES = Object.fromEntries(Object.entries(RAW).map(([path, text]) => [path.split("/").at(-1)!.replace(".md", ""), text]));

test("headings get the names GitHub gives them", () => {
  expect(slug("It doesn't install")).toBe("it-doesnt-install");
  expect(slug('"kavach" isn\'t found, or Windows blocks it')).toBe("kavach-isnt-found-or-windows-blocks-it");
});

test("tables, lists and code come out whole", () => {
  const [table, list, code] = blocks("| a | b |\n|---|---|\n| `x \\| y` | 2 |\n\n1. one\n   more\n2. two\n\n```bash\n# not a heading\n```");
  expect(table).toEqual({ kind: "table", head: ["a", "b"], rows: [["`x | y`", "2"]] });
  expect(list).toEqual({ kind: "list", ordered: true, items: ["one more", "two"] });
  expect(code).toEqual({ kind: "code", text: "# not a heading" });
});

test("bold, code and links", () => {
  expect(pieces("**Read** `a` [here](b.md).").map((p) => p.kind)).toEqual(["bold", "text", "code", "text", "link", "text"]);
});

test("every link between the pages leads somewhere", () => {
  const names = Object.keys(PAGES);
  const wrong: string[] = [];
  for (const [name, text] of Object.entries(PAGES)) {
    for (const [, to] of text.matchAll(/\]\(([^)]+)\)/g)) {
      const [, page, part] = /^#docs\/([\w-]+)(?:\/(.+))?$/.exec(target(to, names, "")) ?? [];
      const ids = page ? blocks(PAGES[page]).flatMap((b) => (b.kind === "heading" ? [b.id] : [])) : [];
      if (part && !ids.includes(part)) wrong.push(`${name}: ${to}`);
      if (/^[\w-]+\.md/.test(to) && !page) wrong.push(`${name}: ${to}`);
    }
  }
  expect(wrong).toEqual([]);
});
