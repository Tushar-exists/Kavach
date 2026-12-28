/** Reads the part of Markdown that the pages in docs/ use, so both GitHub and the website show the same file. */
export type Block =
  | { kind: "heading"; level: number; text: string; id: string }
  | { kind: "text"; text: string }
  | { kind: "code"; text: string }
  | { kind: "list"; ordered: boolean; items: string[] }
  | { kind: "table"; head: string[]; rows: string[][] };

/** The same names GitHub gives to headings. */
export const slug = (text: string) => text.toLowerCase().replace(/[^\p{L}\p{N} _-]/gu, "").trim().replace(/ /g, "-");
const cells = (line: string) => line.replace(/^\||\|$/g, "").split(/(?<!\\)\|/).map((cell) => cell.trim().replace(/\\\|/g, "|"));
const STARTS = /^(#{1,4} |```|\||[-*] |\d+\. )/;

export function blocks(text: string): Block[] {
  const lines = text.replace(/\r/g, "").split("\n");
  const found: Block[] = [];
  for (let i = 0; i < lines.length; ) {
    const line = lines[i];
    const heading = /^(#{1,4}) (.+)$/.exec(line);
    const item = /^([-*]|\d+\.) /.exec(line);
    if (!line.trim()) i++;
    else if (heading) { found.push({ kind: "heading", level: heading[1].length, text: heading[2], id: slug(heading[2]) }); i++; }
    else if (line.startsWith("```")) {
      const end = lines.indexOf("```", i + 1);
      found.push({ kind: "code", text: lines.slice(i + 1, end).join("\n") });
      i = end + 1;
    } else if (line.startsWith("|")) {
      const from = i;
      while (lines[i]?.startsWith("|")) i++;
      const [head, , ...rows] = lines.slice(from, i).map(cells);
      found.push({ kind: "table", head, rows });
    } else if (item) {
      const items: string[] = [];
      for (; i < lines.length && lines[i].trim(); i++) {
        const next = /^(?:[-*]|\d+\.) (.*)$/.exec(lines[i]);
        if (next) items.push(next[1]);
        else items[items.length - 1] += ` ${lines[i].trim()}`;
      }
      found.push({ kind: "list", ordered: /\d/.test(item[1]), items });
    } else {
      const from = i++;
      while (i < lines.length && lines[i].trim() && !STARTS.test(lines[i])) i++;
      found.push({ kind: "text", text: lines.slice(from, i).join(" ") });
    }
  }
  return found;
}

export type Piece = { kind: "text" | "bold" | "code"; text: string } | { kind: "link"; text: string; to: string };
export function pieces(text: string): Piece[] {
  const found: Piece[] = [];
  let at = 0;
  for (const hit of text.matchAll(/`([^`]+)`|\*\*(.+?)\*\*|\[((?:[^\]`]|`[^`]*`)+)\]\(([^)]+)\)/g)) {
    if (hit.index > at) found.push({ kind: "text", text: text.slice(at, hit.index) });
    if (hit[1] !== undefined) found.push({ kind: "code", text: hit[1] });
    else if (hit[2] !== undefined) found.push({ kind: "bold", text: hit[2] });
    else found.push({ kind: "link", text: hit[3], to: hit[4] });
    at = hit.index + hit[0].length;
  }
  if (at < text.length) found.push({ kind: "text", text: text.slice(at) });
  return found;
}

/** Where a link in docs/ leads on the website. Other files are on GitHub. */
export function target(to: string, pages: string[], repo: string): string {
  if (/^https?:/.test(to)) return to;
  const [, page, part] = /^([\w-]+)\.md(?:#(.+))?$/.exec(to) ?? [];
  if (page && pages.includes(page)) return `#docs/${page}${part ? `/${part}` : ""}`;
  const clean = to.startsWith("../") ? to.slice(3) : `docs/${to}`;
  return `${repo}/tree/main/${clean}`;
}
