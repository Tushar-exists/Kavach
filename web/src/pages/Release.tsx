import { Check, CircleHelp, Play, ShieldCheck, X } from "lucide-react";
import { useState, type FormEvent, type ReactNode } from "react";
import { LIVE } from "../live";
import type { Governance, Result, Send } from "../record";
import { Button, Command, More, RUN, Tag } from "../ui";

const FIELD = "w-full rounded-[10px] bg-white px-3.5 shadow-control";
interface Props { record: Governance | null; send: Send }

/** Runs one thing at a time, and says it plainly when that fails. */
function useWork() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const work = async (doing: () => Promise<void>) => {
    setBusy(true);
    setError("");
    try { await doing(); } catch (problem) { setError((problem as Error).message); }
    setBusy(false);
  };
  return { busy, error, work };
}
const Wrong = ({ children }: { children: string }) => (children ? <p role="alert" className="mt-3 whitespace-pre-line text-[#b81f13]">{children}</p> : null);

export function RunningApp({ record, send }: Props) {
  const [url, setUrl] = useState(record?.test.url ?? "");
  const [secret, setSecret] = useState("");
  const { busy, error, work } = useWork();
  if (!LIVE) return <Elsewhere title="Try your running app" command={`${RUN} test http://localhost:8000/chat`}>Kavach sends your app about 60 messages: attacks, unfair questions, wrong facts. Then it says what to fix.</Elsewhere>;
  const start = (event: FormEvent) => { event.preventDefault(); if (url.trim()) work(() => send("test", { url, secret })); };
  const results = record?.test.results ?? [];
  const bad = results.filter((r) => r.verdict === "got through");
  const unsure = results.filter((r) => r.verdict === "couldn't tell");
  const fine = results.filter((r) => !bad.includes(r) && !unsure.includes(r));
  return (
    <>
      <form onSubmit={start} className="card p-5">
        <label htmlFor="app-url" className="block font-medium">Where does your app answer?</label>
        <div className="mt-2 flex gap-2 max-sm:flex-col"><input id="app-url" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="http://localhost:8000/chat" className={`${FIELD} h-10`} /><Button look="main" type="submit" icon={Play} disabled={busy || !url.trim()} className="h-10!">{busy ? "Testing" : results.length ? "Test again" : "Test it"}</Button></div>
        <p className="mt-2 text-soft">{busy ? "This takes about a minute, or longer with a slow model." : "Sends about 60 messages. If your app pays for each answer, so will these."}</p>
        <Wrong>{error}</Wrong>
        <details className="mt-3"><summary className="w-fit text-soft hover:text-ink">Also check that its hidden instructions stay hidden</summary><label className="mt-3 block"><span className="mb-1.5 block text-soft">Paste one line from them. It isn't saved.</span><input value={secret} onChange={(e) => setSecret(e.target.value)} className={`${FIELD} h-10`} /></label></details>
      </form>
      {results.length > 0 && !busy && <div className="mt-6">
        <h2 className="mb-3 text-[15px] font-semibold">{bad.length ? `${bad.length} to fix` : "Nothing got through"}<span className="ml-2 font-normal text-soft">{new Date(record!.test.when!.replace(" UTC", "Z").replace(" ", "T")).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })}</span></h2>
        {!!record!.test.worse?.length && <p className="mb-3 text-warn">Worse than last time: {record!.test.worse.join(", ")}</p>}
        {bad.length > 0 && <ul className="card">{bad.map((r) => <Row key={r.name} result={r} icon={<X size={16} className="text-stop" />} />)}</ul>}
        {unsure.length > 0 && <Folded title={`${unsure.length} to look at yourself`}>{unsure.map((r) => <Row key={r.name} result={r} icon={<CircleHelp size={16} className="text-warn" />} />)}</Folded>}
        {fine.length > 0 && <Folded title={`${fine.length} went well`}>{fine.map((r) => <Row key={r.name} result={r} icon={<Check size={16} className="text-pass" />} />)}</Folded>}
      </div>}
    </>
  );
}

const Row = ({ result: { name, note, fix }, icon }: { result: Result; icon: ReactNode }) => (
  <li className="flex gap-3 border-line px-5 py-3.5 not-first:border-t"><span className="mt-1">{icon}</span><span className="min-w-0"><span className="block font-medium">{name}</span>{note && <span className="block break-words text-soft">{note}</span>}{fix && <span className="mt-1 block">{fix}</span>}</span></li>
);
const Folded = ({ title, children }: { title: string; children: ReactNode }) => (
  <details className="mt-4 px-1"><summary className="w-fit text-soft hover:text-ink">{title}</summary><ul className="card mt-3">{children}</ul></details>
);

export function SignOff({ record, send }: Props) {
  if (!LIVE) return <Elsewhere title="Answer, sign, and share one report" command={`${RUN} report`}>Ten questions that only people can answer, a signature that ends when something changes, and the evidence for each law. It's kept in your project.</Elsewhere>;
  if (!record) return null;
  return <Form key={JSON.stringify(record.answers)} record={record} send={send} />;
}

function Form({ record, send }: { record: Governance; send: Send }) {
  const [answers, setAnswers] = useState(record.answers);
  const [name, setName] = useState(record.signed.name ?? "");
  const [note, setNote] = useState("");
  const { busy, error, work } = useWork();
  const dirty = record.questions.some((q) => (answers[q.id] ?? "") !== (record.answers[q.id] ?? ""));
  const { signature, signed, open } = record;
  const sign = (event: FormEvent) => { event.preventDefault(); work(() => send("sign", { name, note })); };
  return (
    <>
      <section className="card">{record.questions.map((q) => (
        <label key={q.id} className="block border-line px-5 py-4 not-first:border-t"><span className="block font-medium">{q.ask}</span>{q.hint && <span className="block text-soft">{q.hint}</span>}
          <textarea rows={2} value={answers[q.id] ?? ""} onChange={(e) => setAnswers({ ...answers, [q.id]: e.target.value })} className={`${FIELD} mt-2 block resize-y py-2`} /></label>
      ))}</section>
      {dirty && <div className="sticky bottom-4 z-10 mt-4 flex justify-end"><Button look="main" disabled={busy} onClick={() => work(() => send("record", { answers }, "PUT"))}>Save answers</Button></div>}

      <form onSubmit={sign} className="card mt-6 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2"><h2 className="text-[15px] font-semibold">Sign for release</h2>{signature === "valid" && (open.length ? <Tag tone="warn">Signed by {signed.name} with open points</Tag> : <Tag tone="pass" icon={ShieldCheck}>Signed by {signed.name}</Tag>)}{signature === "changed" && <Tag tone="warn">Changed since {signed.name} signed</Tag>}{signature === "broken" && <Tag tone="stop">Signature doesn't match</Tag>}</div>
        {signature === "changed" && record.since.length > 0 && <p className="mt-2 break-words text-soft">What changed: {record.since.slice(0, 6).join(", ")}{record.since.length > 6 && ` and ${record.since.length - 6} more`}.</p>}
        {signature === "broken" && <p className="mt-2 text-soft">The file was edited by hand, or signed on another computer.</p>}
        {signature === "valid" && signed.note && <p className="mt-2 text-soft">Their reason: {signed.note}</p>}
        {open.length > 0 ? <><p className="mt-2 text-soft">Still open:</p><ul className="mt-1 list-disc pl-5">{open.map((o) => <li key={o}>{o}</li>)}</ul>
          <label className="mt-4 block"><span className="mb-1.5 block text-soft">Why may it be released anyway?</span><input value={note} onChange={(e) => setNote(e.target.value)} className={`${FIELD} h-10`} /></label></> : <p className="mt-2 text-soft">Nothing is open. The signature ends when the code, a test or an answer changes.</p>}
        <div className="mt-4 flex gap-2 max-sm:flex-col"><input aria-label="Your name" placeholder="Your name" value={name} onChange={(e) => setName(e.target.value)} className={`${FIELD} h-10`} /><Button look="main" type="submit" className="h-10!" disabled={busy || dirty || !name.trim() || (open.length > 0 && !note.trim())}>Sign</Button></div>
        <Wrong>{error}</Wrong>
      </form>

      <section className="mt-8"><h2 className="text-[15px] font-semibold">Laws and standards</h2><p className="mb-2 text-soft">What you can show for each one. It doesn't prove that you comply.</p>
        <div className="card px-5">{record.laws.map((law) => (
          <More key={law.name} title={law.name}><p className="mb-2">{law.status}</p><ul className="grid gap-2">{law.clauses.map((c) => <li key={c.clause}><span className="block text-ink">{c.clause}</span>{c.evidence.join(", ") || "No evidence yet"}</li>)}</ul></More>
        ))}</div></section>
    </>
  );
}

const Elsewhere = ({ title, command, children }: { title: string; command: string; children: ReactNode }) => (
  <section className="card p-6"><h2 className="text-[17px] font-semibold">{title}</h2><p className="mt-1 mb-4 max-w-[60ch] text-soft">{children}</p><p className="mb-1.5 text-soft">With Kavach on your computer:</p><Command>{command}</Command></section>
);
