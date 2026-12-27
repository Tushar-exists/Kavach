import { expect, test } from "vitest";
import { tell, wants, why } from "./events";
import type { Event, Waiting } from "./live";
import { change, read } from "./policy";

test("editing one setting keeps the comments in the rest of the file", () => {
  const text = change("name: a # ours\nframeworks: [dpdp]\n", ["scan", "fail_on"], "low");
  expect(text).toContain("# ours");
  expect(read(text)).toMatchObject({ failOn: "low", frameworks: ["dpdp"] });
});

test("text that isn't a policy is refused", () => {
  expect(read("just words")).toBeNull();
  expect(read("a: [")).toBeNull();
});

const event = (changes: Partial<Event>): Event => ({ time: "", agent: "claude-code", model: "m", action: "mask", previous: "", ...changes });

test("the list says what happened in plain words", () => {
  expect(tell(event({ masked: { secret: 2, aadhaar: 1 } }))[1]).toBe("Hid 2 keys or passwords and 1 Aadhaar number from the model");
  const tool = { name: "Bash", decision: "deny", reason: "", by_you: true };
  expect(tell(event({ action: "deny", tools: [tool] }))[1]).toBe("You stopped a command");
  expect(tell(event({ action: "hold", tools: [{ ...tool, by_you: undefined }] }))[1]).toContain("nobody answered");
});

test("a call that waits is described for a person", () => {
  expect(wants({ tool: "mcp__mail__send_email" } as Waiting)).toBe("wants to send email");
  expect(why('It matches "git push *--force".')).toContain('"git push *--force"');
  expect(why("Something new.")).toBe("Something new.");
});

test("the risks to ask about are on until you turn one off", () => {
  expect(read("name: a")!.risks).toHaveLength(5);
  expect(read("coding: {ask_before: [git]}")!.risks).toEqual(["git"]);
});

test("planted orders can be left in", () => {
  expect(read("name: a")!.cut).toBe(true);
  expect(read("coding: {planted: ignore}")!.cut).toBe(false);
});
