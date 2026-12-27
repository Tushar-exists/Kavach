import { expect, test } from "vitest";
import { habit, tell, wants, why } from "./events";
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
  expect(tell(event({ masked: { otp: 1 } }))[1]).toBe("Hid 1 OTP, PIN or CVV from the model");
  expect(tell(event({ masked: { secret: 2, aadhaar: 1 } }))[1]).toBe("Hid 2 keys or passwords and 1 Aadhaar number from the model");
  const tool = { name: "Bash", decision: "deny", reason: "", by_you: true };
  expect(tell(event({ action: "deny", tools: [tool] }))[1]).toBe("You stopped a command");
  expect(tell(event({ action: "hold", tools: [{ ...tool, by_you: undefined }] }))[1]).toContain("nobody answered");
});

test("an app and a model that changed are told apart from a refused model", () => {
  expect(tell(event({ action: "block", rules: ["KV-INJ-01"], agent: "app" }))[1]).toContain("trick your app");
  expect(tell(event({ action: "block", rules: ["KV-MODEL-01"], model: "gpt-x" }))[1]).toContain("gpt-x");
  expect(tell(event({ action: "changed", model: "gpt-5", was: "gpt-5-a", now: "gpt-5-b" }))[2]).toContain("gpt-5-b");
});

test("your habits are only named once there are enough answers", () => {
  const answered = (seconds: number) => event({ tools: [{ name: "Bash", decision: "allow", reason: "", by_you: true, seconds }] });
  expect(habit([answered(1)])).toBe("");
  expect(habit([1, 1, 1, 1, 9].map(answered))).toContain("under 2 seconds");
  expect(habit([9, 8, 7, 6, 5].map(answered))).toBe("You usually answer in 7 seconds.");
  expect(habit([event({ action: "practice", caught: true }), event({ action: "practice", caught: false })])).toBe("You caught 1 of 2 practice commands.");
});

test("a call that waits is described for a person", () => {
  expect(wants({ tool: "mcp__mail__send_email" } as Waiting)).toBe("wants to send email");
  expect(wants({ tool: "Read" } as Waiting)).toBe("wants to open a file");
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
