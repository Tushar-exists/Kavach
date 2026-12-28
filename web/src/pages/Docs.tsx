import { Check, Copy } from "lucide-react";
import { Fragment, useEffect, type ReactNode } from "react";
import { blocks, pieces, target, type Block } from "../markdown";
import { REPO, RUN, useCopied } from "../ui";

const RAW = import.meta.glob<string>("../../../docs/*.md", { query: "?raw", import: "default", eager: true });
/** In the order people need them. */
const GROUPS: [string, [string, string][]][] = [
  ["Use it", [["start", "Start"], ["guards", "What it guards"], ["asks", "When Kavach asks you"], ["online", "My app is online"], ["help", "Something's wrong"]]],
  ["Go deeper", [["check", "Check code and app"], ["teams", "Teams and reviews"], ["commands", "Commands and rules"], ["proof", "Results and limits"]]],
];
const ORDER = GROUPS.flatMap(([, pages]) => pages);
const NAMES = ORDER.map(([id]) => id);

export default function Docs({ at }: { at: string }) {
  const [asked, part] = at.split("/");
  const page = NAMES.includes(asked) ? asked : "start";
  const here = NAMES.indexOf(page);
  const next = ORDER[here + 1];
  useEffect(() => { const place = part && document.getElementById(part); if (place) place.scrollIntoView(); else scrollTo(0, 0); }, [page, part]);
  const text = RAW[`../../../docs/${page}.md`].replace(/kavach-\d+\.\d+\.\d+-py3/g, `kavach-${__VERSION__}-py3`);
  return (
    <div className="gap-14 lg:grid lg:grid-cols-[190px_minmax(0,1fr)]">
      <nav aria-label="Docs" className="max-lg:mb-8 lg:sticky lg:top-24 lg:self-start">
        <label className="lg:hidden"><span className="sr-only">Page</span><select className="field w-full" value={page} onChange={(e) => { location.hash = `docs/${e.target.value}`; }}>{ORDER.map(([id, title]) => <option key={id} value={id}>{title}</option>)}</select></label>
        <div className="max-lg:hidden">{GROUPS.map(([name, pages]) => <div key={name} className="mb-6"><p className="mb-1.5 px-3 text-[13px] text-soft">{name}</p>{pages.map(([id, title]) => <a key={id} href={`#docs/${id}`} aria-current={id === page ? "page" : undefined} className="block rounded-[8px] px-3 py-1.5 text-[14.5px] text-soft transition-colors hover:text-ink aria-[current]:bg-wash aria-[current]:font-medium aria-[current]:text-ink">{title}</a>)}</div>)}</div>
      </nav>
      <article className="max-w-[720px] min-w-0 text-[16px] leading-[27px]">
        {blocks(text).map((block, i) => <Show key={`${page}${i}`} block={block} lead={i === 1} />)}
        <footer className="mt-14 flex flex-wrap items-center justify-between gap-4 border-t border-line pt-6 text-[14.5px]"><a className="text-soft hover:text-ink" href={`${REPO}/edit/main/docs/${page}.md`}>Improve this page</a>{next && <a className="font-medium text-safe hover:underline" href={`#docs/${next[0]}`}>Next: {next[1]}</a>}</footer>
      </article>
    </div>
  );
}

function Show({ block, lead }: { block: Block; lead: boolean }) {
  if (block.kind === "heading") {
    const inside = <Inline text={block.text} />;
    if (block.level === 1) return <h1 className="mb-3 text-[clamp(30px,4vw,40px)] leading-[1.12] font-semibold tracking-[-0.04em]">{inside}</h1>;
    if (block.level === 2) return <h2 id={block.id} className="mt-12 mb-3 scroll-mt-24 text-[23px] leading-8 font-semibold tracking-[-0.025em]">{inside}</h2>;
    return <h3 id={block.id} className="mt-8 mb-2 scroll-mt-24 text-[17px] font-semibold">{inside}</h3>;
  }
  if (block.kind === "text") return <p className={lead ? "mb-6 text-[18px] leading-[29px] text-pretty text-soft" : "my-4 text-pretty"}><Inline text={block.text} /></p>;
  if (block.kind === "code") return <Code text={block.text.replace(/^kavach /gm, `${RUN} `)} />;
  if (block.kind === "list") {
    const items = block.items.map((item) => <li key={item} className="pl-1.5"><Inline text={item} /></li>);
    return block.ordered ? <ol className="my-4 grid list-decimal gap-2 pl-6 marker:text-soft">{items}</ol> : <ul className="my-4 grid list-disc gap-2 pl-5 marker:text-ink/30">{items}</ul>;
  }
  const named = block.head.some(Boolean);
  return (
    <div className="my-5 overflow-x-auto rounded-[12px] shadow-card"><table className="w-full text-left text-[15px] leading-6">
      {named && <thead className="bg-wash"><tr>{block.head.map((cell, i) => <th key={i} className="px-4 py-2.5 font-medium text-soft"><Inline text={cell} /></th>)}</tr></thead>}
      <tbody>{block.rows.map((row, i) => <tr key={i} className="border-line not-first:border-t">{row.map((cell, j) => <td key={j} className="min-w-[110px] px-4 py-3 align-top"><Inline text={cell} /></td>)}</tr>)}</tbody>
    </table></div>
  );
}

function Code({ text }: { text: string }) {
  const { copied, copy } = useCopied();
  return (
    <div className="relative my-5 rounded-[12px] bg-ink text-white"><pre tabIndex={0} aria-label="Text to copy" className="max-h-[420px] overflow-auto py-4 pr-14 pl-5 text-[13.5px]! leading-6! whitespace-pre-wrap [overflow-wrap:anywhere]">{text}</pre>
      <button aria-label={copied ? "Copied" : "Copy"} className="absolute top-2 right-2 grid size-9 place-items-center rounded-lg text-white/70 hover:bg-white/10 hover:text-white" onClick={() => copy(text)}>{copied ? <Check size={16} /> : <Copy size={16} />}</button></div>
  );
}

const Inline = ({ text }: { text: string }): ReactNode => pieces(text).map((piece, i) => {
  if (piece.kind === "bold") return <b key={i} className="font-semibold"><Inline text={piece.text} /></b>;
  if (piece.kind === "code") return <code key={i} className="rounded-[5px] bg-ink/6 px-1.5 py-0.5 text-[0.88em]! [overflow-wrap:anywhere]">{piece.text}</code>;
  if (piece.kind === "link") return <a key={i} href={target(piece.to, NAMES, REPO)} className="font-medium text-safe underline decoration-safe/30 underline-offset-4 hover:decoration-safe"><Inline text={piece.text} /></a>;
  return <Fragment key={i}>{piece.text}</Fragment>;
});
