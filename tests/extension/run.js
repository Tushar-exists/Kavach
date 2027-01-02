// The extension in a real Chromium, on each editor. Nothing here is on the internet: the browser
// gets a page of ours when it asks for one of the sites. Run it with: npm install && npm test
import assert from "node:assert/strict";
import { mkdtempSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const extension = fileURLToPath(new URL("../../extension", import.meta.url));
const script = readFileSync(new URL("page.js", import.meta.url), "utf8").replaceAll("</script", "<\\/script");
const EDITORS = ["prosemirror-paragraphs", "prosemirror-breaks", "quill", "lexical", "textarea"];
const TEXTS = [
  ["Pay 4111 1111 1111 1111 now", "Pay <CARD_1> now"],
  ["Hi\nmail a.b@shop.example\nand 4111 1111 1111 1111, a.b@shop.example", "Hi\nmail <EMAIL_1>\nand <CARD_1>, <EMAIL_1>"],
];

const browser = await chromium.launchPersistentContext(mkdtempSync(`${tmpdir()}/kavach-`), {
  ...(process.env.CHROMIUM ? { executablePath: process.env.CHROMIUM } : { channel: "chromium" }),
  args: ["--no-sandbox", `--disable-extensions-except=${extension}`, `--load-extension=${extension}`],
});
await browser.route("**/*", (route) =>
  route.fulfill({ contentType: "text/html", body: `<!doctype html><div id="root"></div><script>${script}</script>` }),
);

async function write(editor, text) {
  const page = await browser.newPage();
  await page.goto(`https://chatgpt.com/#${editor}`);
  await page.click('textarea, [contenteditable="true"]');
  for (const [n, line] of text.split("\n").entries()) {
    if (n) await page.keyboard.press("Shift+Enter");
    await page.keyboard.type(line);
  }
  assert.equal(await page.evaluate("model()"), text);
  return page;
}

async function send(page, way) {
  if (way === "Enter") await page.keyboard.press("Enter");
  else await page.click("button");
  await page.waitForTimeout(300); // it changes one piece after another
  return page.evaluate("sent");
}

for (const editor of EDITORS) {
  for (const way of ["Enter", "the button"]) {
    for (const [text, safe] of TEXTS) {
      const page = await write(editor, text);
      assert.deepEqual(await send(page, way), [], `${editor}, ${way}: it was sent before you saw it`);
      assert.equal(await page.evaluate("model()"), safe, `${editor}, ${way}`);
      assert.deepEqual(await send(page, way), [safe], `${editor}, ${way}`);
      await page.close();
    }
    const page = await write(editor, "Nothing private");
    assert.deepEqual(await send(page, way), ["Nothing private"], `${editor}, ${way}`);
    await page.close();
  }
  console.log(`ok  ${editor}`);
}
await browser.close();
