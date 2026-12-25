import { expect, test } from "vitest";
import { repository, wanted } from "./source";

test.each([
  ["Tushar-exists/Kavach", "Tushar-exists/Kavach"],
  ["https://github.com/Tushar-exists/Kavach", "Tushar-exists/Kavach"],
  ["github.com/Tushar-exists/Kavach.git", "Tushar-exists/Kavach"],
  ["https://github.com/a/b/tree/main/src?x=1", "a/b"],
  ["not a repo", null],
  ["https://example.com/a/b", null],
])("reads %s", (input, expected) => expect(repository(input)).toBe(expected));

test("reads code and settings, not dependencies, images or lock files", () => {
  expect(["app.py", "a/.env.example", "Dockerfile", ".github/workflows/ci.yml"].every((p) => wanted(p, 10))).toBe(true);
  expect(["node_modules/a.js", "logo.png", "package-lock.json", "web/dist/x.js"].some((p) => wanted(p, 10))).toBe(false);
  expect(wanted("big.json", 1e7)).toBe(false);
});
