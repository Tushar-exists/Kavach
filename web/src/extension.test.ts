import { expect, test } from "vitest";
import shared from "../../tests/private.json";
import source from "../../extension/mask.js?raw";

const { find, Names } = new Function(`${source}; return KavachMask;`)();

test.each(shared.cases as [string, string[]][])("%s", (text, kinds) => {
  expect([...new Set(find(text).map((f: { kind: string }) => f.kind))]).toEqual(kinds);
});

test("the same value keeps its name", () => {
  const names = new Names();
  const put = (text: string) => names.pieces(text).map((piece: { put: string }) => piece.put);
  expect(put("Mail a@b.test and c@d.test")).toEqual(["<EMAIL_1>", "<EMAIL_2>"]);
  expect(put("c@d.test: password=abcd1234!")).toEqual(["<EMAIL_2>", "<SECRET_1>"]);
  expect(put("4111 1111 1111 1111 or 4111-1111-1111-1111")).toEqual(["<CARD_1>", "<CARD_1>"]);
});
