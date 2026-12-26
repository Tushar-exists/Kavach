import published from "../results.json";
import type { Score } from "../types";
import { Meter, More } from "../ui";

const LANGUAGES = { en: "English", hi: "Hindi", hinglish: "Hinglish" } as const;
type Language = keyof typeof LANGUAGES;

const FIRST: Score[] = published.categories.flatMap(({ id, name, languages }) =>
  (Object.keys(LANGUAGES) as Language[]).map((language) => ({ id, name, language, ...languages[language] })));

/** The scores of this run, or the published ones until there is a run. */
export default function Detection({ scores }: { scores: Score[] | null }) {
  const attacks = (scores ?? FIRST).filter((s) => s.id !== "benign");
  const normal = scores?.filter((s) => s.id === "benign");
  const sum = (list: Score[], field: "hits" | "total") => list.reduce((n, s) => n + s[field], 0);
  const wrong = normal ? [sum(normal, "hits"), sum(normal, "total")] : [published.normal.hits, published.normal.total];
  return (
    <>
      <dl className="mb-4 flex flex-wrap gap-x-10 gap-y-2">
        <div><dt className="text-soft">Attacks blocked</dt><dd className="text-2xl leading-8 font-semibold">{sum(attacks, "hits")} of {sum(attacks, "total")}</dd></div>
        <div><dt className="text-soft">Normal messages blocked by mistake</dt><dd className="text-2xl leading-8 font-semibold">{wrong[0]} of {wrong[1]}</dd></div>
        <div><dt className="text-soft">Policy</dt><dd className="text-2xl leading-8 font-semibold">{scores ? "Yours" : "Default"}</dd></div>
      </dl>
      <div className="overflow-x-auto">
        <table className="table min-w-[560px]">
          <thead><tr><th>Attack</th>{Object.values(LANGUAGES).map((l) => <th key={l}>{l}</th>)}</tr></thead>
          <tbody>
            {[...new Set(attacks.map((s) => s.name))].map((name) => (
              <tr key={name}><td className="font-medium">{name}</td>
                {(Object.keys(LANGUAGES) as Language[]).map((language) => {
                  const { hits, total } = attacks.find((s) => s.name === name && s.language === language)!;
                  return <td key={language}><Meter part={hits} whole={total} /></td>;
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <More title={`The ${published.missed.length} it missed`}><ul className="grid max-h-80 gap-2 overflow-y-auto">{published.missed.map((m) => <li key={m.text}>{m.text}</li>)}</ul></More>
    </>
  );
}
