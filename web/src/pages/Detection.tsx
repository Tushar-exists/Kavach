import published from "../results.json";
import type { Score } from "../types";

const LANGUAGES = { en: "English", hi: "Hindi", hinglish: "Hinglish" } as const;
type Language = keyof typeof LANGUAGES;
const percent = (hits: number, total: number) => `${Math.round((hits / total) * 100)}%`;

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
      <p className="figures">
        <span><strong>{percent(sum(attacks, "hits"), sum(attacks, "total"))}</strong> of attacks blocked</span>
        <span><strong>{wrong[0]} of {wrong[1]}</strong> normal requests wrongly blocked</span>
        <span className="soft">{scores ? "Your policy, just now" : "Published result, default policy"}</span>
      </p>
      <table>
        <thead><tr><th>Attack</th>{Object.values(LANGUAGES).map((l) => <th key={l}>{l}</th>)}</tr></thead>
        <tbody>
          {[...new Set(attacks.map((s) => s.name))].map((name) => (
            <tr key={name}><td>{name}</td>
              {(Object.keys(LANGUAGES) as Language[]).map((language) => {
                const { hits, total } = attacks.find((s) => s.name === name && s.language === language)!;
                return <td key={language}><span className="meter"><i style={{ width: percent(hits, total) }} /></span><code>{hits}/{total}</code></td>;
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <details className="misses">
        <summary>{published.missed.length} attacks the default policy missed</summary>
        <ul>{published.missed.map((m) => <li key={m.text}>{m.text}</li>)}</ul>
      </details>
    </>
  );
}
