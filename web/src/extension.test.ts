import { expect, test } from "vitest";
import shared from "../../tests/private.json";
import source from "../../extension/mask.js?raw";

const { find, Names } = new Function(`${source}; return KavachMask;`)();

test.each(shared.cases as [string, string[]][])("%s", (text, kinds) => {
  expect([...new Set(find(text).map((f: { kind: string }) => f.kind))]).toEqual(kinds);
});

test("the same value keeps its name, and the text around it stays", () => {
  const names = new Names();
  expect(names.mask("Mail a@b.test and c@d.test").text).toBe("Mail <EMAIL_1> and <EMAIL_2>");
  expect(names.mask("c@d.test: password=abcd1234!").text).toBe("<EMAIL_2>: password=<SECRET_1>");
  expect(names.mask("4111 1111 1111 1111 or 4111-1111-1111-1111").text).toBe("<CARD_1> or <CARD_1>");
});
