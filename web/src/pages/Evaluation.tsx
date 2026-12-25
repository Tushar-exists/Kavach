import { useState } from "react";
import { CHECKS } from "../policy";
import results from "../results.json";
import { Card } from "../ui";

const LANGUAGES = { en: "English", hi: "Hindi", hinglish: "Hinglish" } as const;
type Language = keyof typeof LANGUAGES;
const percent = (x: number) => `${Math.round(x * 100)}%`;
interface Rate { hits: number; total: number; low: number; high: number }

const Figure = ({ rate, label }: { rate: Rate; label: string }) => (
  <div><strong>{percent(rate.hits / rate.total)}</strong><b>{label}</b>
    <p>{rate.hits} of {rate.total}. 95% interval {percent(rate.low)} to {percent(rate.high)}</p></div>
);

export default function Evaluation() {
  const [language, setLanguage] = useState<Language | "all">("all");
  const missed = results.missed.filter((m) => language === "all" || m.language === language);
  return (
    <div className="stack">
      <div className="figures">
        <Figure rate={results.attacks} label="Attacks blocked" />
        <Figure rate={results.normal} label="Normal requests wrongly blocked" />
      </div>
      <div className="columns two">
        <Card title="By attack type" note="420 prompts written separately, scored once after the code was frozen.">
          <table>
            <thead><tr><th>Attack</th>{Object.values(LANGUAGES).map((l) => <th key={l} className="end">{l}</th>)}</tr></thead>
            <tbody>
              {results.categories.map(({ id, name, languages }) => (
                <tr key={id}><td>{name}</td>{(Object.keys(LANGUAGES) as Language[]).map((l) => <td key={l} className="end num">{languages[l].hits}/{languages[l].total}</td>)}</tr>
              ))}
            </tbody>
          </table>
        </Card>
        <Card title="What each step added" note="Same unseen prompts, three versions of the detector.">
          <ul className="bars">
            {results.versions.map((v) => (
              <li key={v.name}><span>{v.name}</span><b className="num">{percent(v.hits / v.total)}</b><i><u style={{ width: percent(v.hits / v.total) }} /></i></li>
            ))}
          </ul>
        </Card>
      </div>
      <Card title={`Attacks it missed (${missed.length})`} note="Just over half ask for someone else's data."
        action={
          <select value={language} aria-label="Language" onChange={(e) => setLanguage(e.target.value as Language | "all")}>
            <option value="all">All languages</option>{Object.entries(LANGUAGES).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
          </select>
        }>
        <table><tbody>{missed.map((m) => (
          <tr key={m.text}><td className="soft nowrap">{CHECKS[m.category]}</td><td>{m.text}</td></tr>
        ))}</tbody></table>
      </Card>
      <Card title={`Normal requests it blocked (${results.wrong.length})`}>
        <table><tbody>{results.wrong.map((w) => (
          <tr key={w.text}><td className="soft nowrap">Taken for {CHECKS[w.check].toLowerCase()}</td><td>{w.text}</td></tr>
        ))}</tbody></table>
      </Card>
    </div>
  );
}
