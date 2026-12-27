import type { Event, Waiting } from "./live";
import { AGENT_KINDS } from "./policy";
import type { AgentKind } from "./types";

export const AGENTS: Record<string, string> = { "claude-code": "Claude Code", codex: "Codex", app: "Your app" };
export const last = (folder: string) => folder.split(/[\\/]/).filter(Boolean).at(-1) ?? "";
const SHELLS = /^(bash|shell|powershell|exec|exec_command|local_shell|local_shell_call|shell_command)$/i;

/** "mcp__mail__send_email" is "send email" to a person. One word, like WebFetch, is only a name. */
const plain = (tool: string) => tool.split("__").at(-1)!.replace(/[_-]+/g, " ").trim();
export const wants = ({ tool }: Waiting) => (SHELLS.test(tool) ? "wants to run a command" : `wants to ${plain(tool).includes(" ") ? "" : "use "}${plain(tool)}`);

/** Kavach's own reasons name patterns and arguments. These say what they mean. */
export function why(reason: string): string {
  const pattern = /^It matches "(.+)"\.$/.exec(reason)?.[1];
  if (pattern) return `Your rules say to ask you before "${pattern}".`;
  const argument = /^The user never typed what is in "(.+)"\.$/.exec(reason)?.[1];
  return argument ? `You never typed what is in "${argument}", so it may come from something the agent read.` : reason;
}

const count = (n: number, kind: string) => {
  const name = AGENT_KINDS[kind as AgentKind]?.replace(/^(?!API|PAN|Aadhaar)./, (c) => c.toLowerCase()) ?? "private value";
  if (kind === "secret") return n > 1 ? `${n} keys or passwords` : "1 key or password";
  return `${n} ${name}${n > 1 ? (name.endsWith("address") ? "es" : "s") : ""}`;
};

export type Mark = "yes" | "no" | "hid" | "cut" | "held" | "stop";
export function tell(event: Event): [Mark, string, string?] {
  if (event.action === "pause") return ["stop", "You stopped everything"];
  if (event.action === "resume") return ["yes", "You started it again"];
  const tool = event.tools?.[0];
  if (tool) {
    const what = SHELLS.test(tool.name) ? "a command" : `"${plain(tool.name)}"`;
    if (tool.by_you) return tool.decision === "allow" ? ["yes", `You allowed ${what}`, tool.reason] : ["no", `You stopped ${what}`, tool.reason];
    return event.action === "hold" ? ["held", `Held ${what}, because nobody answered`, tool.reason] : ["no", `Refused ${what}`, tool.reason];
  }
  if (event.action === "block") return ["no", `Refused the model ${event.model}`, "It isn't on your list."];
  const hidden = Object.entries(event.masked ?? {}).filter(([, n]) => n).map(([kind, n]) => count(n, kind));
  const hid = hidden.length ? `id ${hidden.join(" and ")} from the model` : "";
  if (event.planted) return ["cut", `Removed ${event.planted > 1 ? `${event.planted} pieces of text` : "text"} that gave the agent orders`, hid && `H${hid}`];
  return ["hid", hid ? `H${hid}` : "Checked a request"];
}
