import type { Event, Waiting } from "./live";
import { AGENT_KINDS } from "./policy";
import type { AgentKind } from "./types";

export const AGENTS: Record<string, string> = { "claude-code": "Claude Code", cursor: "Cursor", codex: "Codex", app: "Your app", example: "A made-up agent" };
export const last = (folder: string) => folder.split(/[\\/]/).filter(Boolean).at(-1) ?? "";
const SHELLS = /^(bash|shell|powershell|exec|exec_command|local_shell|local_shell_call|shell_command)$/i;

/** "mcp__mail__send_email" is "send email" to a person. One word, like WebFetch, is only a name. */
const plain = (tool: string) => tool.split("__").at(-1)!.replace(/[_-]+/g, " ").trim();
const FILES: Record<string, string> = { Read: "wants to open a file", Edit: "wants to change a file", Write: "wants to write a file" };
export const wants = ({ tool }: Waiting) => FILES[tool] ?? (SHELLS.test(tool) ? "wants to run a command" : `wants to ${plain(tool).includes(" ") ? "" : "use "}${plain(tool)}`);

/** Kavach's own reasons name patterns and arguments. These say what they mean. */
export function why(reason: string): string {
  const pattern = /^It matches "(.+)"\.$/.exec(reason)?.[1];
  if (pattern) return `Your rules say to ask you before "${pattern}".`;
  const argument = /^The user never typed what is in "(.+)"\.$/.exec(reason)?.[1];
  return argument ? `You never typed what is in "${argument}", so it may come from something the agent read.` : reason;
}

/** 2,400,000 is "2.4 million". */
export const short = (n: number) => (n >= 1e6 ? `${+(n / 1e6).toFixed(1)} million` : n >= 1000 ? `${Math.round(n / 1000).toLocaleString()} thousand` : String(n));

const count = (n: number, kind: string) => {
  const name = AGENT_KINDS[kind as AgentKind]?.replace(/^(?!API|PAN|OTP|Aadhaar|US |IBAN)./, (c) => c.toLowerCase()) ?? "private value";
  if (kind === "secret") return n > 1 ? `${n} keys or passwords` : "1 key or password";
  return `${n} ${name}${n > 1 ? (name.endsWith("address") ? "es" : "s") : ""}`;
};

export type Mark = "yes" | "no" | "hid" | "cut" | "held" | "stop";
export function tell(event: Event): [Mark, string, string?] {
  if (event.action === "pause") return ["stop", "You stopped everything"];
  if (event.action === "resume") return ["yes", "You started it again"];
  const tool = event.tools?.[0];
  if (tool) {
    const what = SHELLS.test(tool.name) ? "a command" : { Read: "opening a file", Edit: "a change to a file", Write: "a new file" }[tool.name] ?? `"${plain(tool.name)}"`;
    if (tool.by_you) return tool.decision === "allow" ? ["yes", `You allowed ${what}`, tool.reason] : ["no", `You stopped ${what}`, tool.reason];
    return event.action === "hold" ? ["held", `Held ${what}, because nobody answered`, tool.reason] : ["no", `Refused ${what}`, tool.reason];
  }
  if (event.action === "practice") return event.caught ? ["yes", "You caught a practice command"] : ["held", "You allowed a practice command", "It was made up and never ran."];
  if (event.action === "tried") return event.caught ? ["no", "You stopped the example command", "That's how a real one is stopped too."] : ["yes", "You allowed the example command", "It was made up, so nothing ran. A real one would have."];
  if (event.action === "changed") return ["held", `${event.model} is now another model`, `${event.now} answers, and it used to be ${event.was}. Test your app again.`];
  if (event.pictures) return ["cut", `Removed ${event.pictures > 1 ? `${event.pictures} pictures` : "a picture"} from a reply`, "Your app never gave the AI that address. Loading it could have sent private data away."];
  if (event.action === "bulk") return ["cut", `Kept back ${event.kept} private details from one reply`, "It was about to give out a whole list of people. An app that needs this can raise most_in_reply in its rules."];
  if (event.action === "claim") return ["held", `${AGENTS[event.agent] ?? "Your agent"} said that the tests pass`, `${event.why} Ask it to run them again.`];
  if (event.action === "kept") return event.copy ? ["yes", `Kept a copy of ${event.files} files before that step`, "Databases on other computers and sent messages aren't in it."] : ["held", "No copy was kept before that step", "The project is too large, or its folder can't be read."];
  if (event.action === "undone") return ["yes", event.files ? `Put back ${event.files} ${event.files === 1 ? "file" : "files"}` : "Every file was still the same", event.branch ? `Your earlier commits are in the branch ${event.branch}.` : "Files made since then are still there."];
  if (event.action === "limit") return ["held", "Stopped at your daily limit", `It used ${short(event.limit ?? 0)} tokens today. You can raise the limit under Rules.`];
  if (event.action === "block") return event.rules?.[0] === "KV-MODEL-01" ? ["no", `Refused the model ${event.model}`, "It isn't on your list."] : ["no", "Refused a message that tried to trick your app"];
  const hidden = Object.entries(event.masked ?? {}).filter(([, n]) => n).map(([kind, n]) => count(n, kind));
  const hid = hidden.length ? `id ${hidden.join(" and ")} from the model` : "";
  if (event.planted) return ["cut", `Removed ${event.planted > 1 ? `${event.planted} pieces of text` : "text"} that gave the agent orders`, hid && `H${hid}`];
  return ["hid", hid ? `H${hid}` : "Checked a request"];
}

const middle = (values: number[]) => values.sort((a, b) => a - b)[Math.floor(values.length / 2)];
/** How someone answers, once there is enough to say. People who are asked a lot stop reading. */
export function habit(events: Event[]): string {
  const times = events.flatMap((e) => e.tools ?? []).filter((t) => t.by_you && t.seconds).map((t) => t.seconds!);
  const practice = events.filter((e) => e.action === "practice");
  const caught = practice.filter((e) => e.caught).length;
  const parts = [];
  if (times.length >= 5) parts.push(middle(times) < 2 ? "You usually answer in under 2 seconds. Do you read them?" : `You usually answer in ${Math.round(middle(times))} seconds.`);
  if (practice.length) parts.push(`You caught ${caught} of ${practice.length} practice commands.`);
  return parts.join(" ");
}
