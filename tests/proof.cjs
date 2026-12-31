/**
 * Verify the generated typography proof in Chrome and WebKit with networking disabled.
 *
 * Run `make proof`, then `node tests/proof.cjs` from the repository root
 * with Chrome, Playwright WebKit and the project's Python environment available.
 */
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium, webkit } = require("playwright");

const sections = [
  "Overview",
  "Reading",
  "Glyphs",
  "Languages",
  "Diacritics",
  "Punctuation",
  "Numbers",
  "Symbols",
  "OpenType",
  "Spacing",
  "Layout",
  "Playground",
];

const [family, ps, faces, sheet] = JSON.parse(
  execFileSync("python", [
    "-c",
    [
      "import json, sys",
      "sys.path.insert(0, 'scripts')",
      "from metadata import NAME, PS, STYLES, postscript_name, CSS",
      "print(json.dumps([NAME, PS, {w: [postscript_name(w, it) for it in (False, True)] for w in STYLES}, CSS]))",
    ].join("\n"),
  ]),
);
const weights = Object.keys(faces).map(Number);

async function checkFace(page, selector, weight, italic) {
  const cdp = await page.context().newCDPSession(page);
  try {
    await cdp.send("DOM.enable");
    await cdp.send("CSS.enable");
    const { root } = await cdp.send("DOM.getDocument");
    const { nodeId } = await cdp.send("DOM.querySelector", { nodeId: root.nodeId, selector });
    const { fonts } = await cdp.send("CSS.getPlatformFontsForNode", { nodeId });
    assert.equal(fonts.length, 1, JSON.stringify(fonts));
    assert.ok(fonts[0].isCustomFont && fonts[0].glyphCount > 0);
    assert.equal(fonts[0].postScriptName, faces[weight][Number(italic)]);
  } finally {
    await cdp.detach();
  }
}

async function checkReading(page) {
  const weight = page.locator("#weight");
  const size = page.locator("#size");
  const italic = page.locator("#italic");

  async function verify(w, px, slant) {
    assert.equal(await weight.inputValue(), String(w));
    assert.equal(await size.inputValue(), String(px));
    assert.equal(await italic.isChecked(), slant);
    const rendering = await page.locator("#sample").evaluate(async (sample) => {
      const style = getComputedStyle(sample);
      const family = style.fontFamily.split(",")[0];
      const fonts = await document.fonts.load(
        style.fontStyle + " " + style.fontWeight + " " + style.fontSize + " " + family,
        "Romboli",
      );
      return {
        weight: style.fontWeight,
        size: style.fontSize,
        style: style.fontStyle,
        embedded: fonts.some((face) => face.status === "loaded"),
      };
    });
    await checkFace(page, "#sample", w, slant);
    assert.deepEqual(rendering, {
      weight: String(w),
      size: px + "px",
      style: slant ? "italic" : "normal",
      embedded: true,
    });
  }

  await verify(400, 18, false);
  await weight.fill("700");
  await size.fill("24");
  await italic.focus();
  await italic.press("Space");
  await verify(700, 24, true);
  await page.locator("#reset").press("Enter");
  await verify(400, 18, false);
}

async function checkGlyphs(page) {
  const expected = Number(
    execFileSync("python", [
      "-c",
      [
        "from pathlib import Path",
        "from fontTools.ttLib import TTFont",
        'font = next(Path("fonts/variable").glob("*.ttf"))',
        "print(len(TTFont(font).getGlyphOrder()))",
      ].join("\n"),
    ]),
  );
  const search = page.locator("#search");
  const glyphs = page.locator(".glyph:visible");
  assert.equal(await glyphs.count(), expected);
  await search.fill("U+0133");
  await page.waitForFunction(
    () =>
      Array.from(document.querySelectorAll(".glyph")).filter(
        (glyph) => glyph.getClientRects().length,
      ).length === 1,
  );
  assert.match(await glyphs.innerText(), /ĳ|U\+0133/i);
  for (const [query, code] of [
    ["#", "U+0023"],
    ["#42", "#42"],
    ["U+0023", "U+0023"],
    ["İ", "U+0130"],
    [" ", "U+0020"],
    ["\u00a0", "U+00A0"],
  ]) {
    await search.fill(query);
    assert.equal(await glyphs.count(), 1);
    assert.ok((await glyphs.innerText()).includes(code));
  }
  await search.fill("");
  await glyphs.nth(expected - 1).waitFor();
}

async function checkDistributedFonts(page) {
  // The proof embeds fonts, so exercise the shipped stylesheet independently.
  const css = pathToFileURL(path.resolve("fonts/webfonts", sheet));
  const loaded = new Set();
  page.on("response", (response) => {
    if (response.request().resourceType() === "font" && response.ok())
      loaded.add(decodeURIComponent(new URL(response.url()).pathname.split("/").pop()));
  });
  await page.goto(css.href);
  await page.setContent(
    `<!doctype html><link rel="stylesheet" href="./${sheet}"><body><span></span></body>`,
  );
  for (const style of ["normal", "italic"]) {
    const stem = ps + (style === "italic" ? "-Italic" : "");
    const widths = new Set();
    for (const weight of weights) {
      const width = await page.evaluate(
        async ({ family, style, weight }) => {
          const el = document.querySelector("span");
          el.textContent = "Ação Ĩ ḹ Ĵ 123";
          el.style.font = `${style} ${weight} 40px "${family}", sans-serif`;
          el.style.fontSynthesis = "none";
          await document.fonts.load(el.style.font, el.textContent);
          return el.getBoundingClientRect().width;
        },
        { family, style, weight },
      );
      widths.add(width);
      await checkFace(page, "span", weight, style === "italic");
      assert.ok(loaded.has(stem + "[wght].woff2"), stem);
    }
    assert.equal(widths.size, weights.length, style);
  }
  assert.equal(loaded.size, 2);
}

async function checkLayout(page) {
  // Exercise the actual proof controls on a line whose width we can predict.
  await page.locator("main").evaluate((main) => {
    const probe = document.createElement("div");
    probe.className = "type";
    probe.id = "measure";
    probe.style.cssText = "width:320px;white-space:nowrap;overflow-wrap:normal";
    main.append(probe);
  });
  const measure = (text) =>
    page.locator("#measure").evaluate(async (el, text) => {
      el.textContent = text;
      const css = getComputedStyle(el);
      const faces = await document.fonts.load(
        css.fontStyle + " " + css.fontWeight + " " + css.fontSize + " Proof",
        text,
      );
      if (!faces.length) throw Error("Proof font missing");
      const range = document.createRange();
      range.selectNodeContents(el);
      const origin = el.getBoundingClientRect().left;
      return Array.from(range.getClientRects(), (r) => ({
        x: r.left - origin,
        width: r.width,
        y: Math.round(r.top),
      }));
    }, text);
  const width = async (text) => {
    const line = await measure(text);
    assert.equal(line.length, 1, text);
    return line[0].width;
  };
  await page.locator("#size").fill("40");
  const tracking = page.locator("#tracking");
  for (const italic of [false, true]) {
    await page.locator("#italic").setChecked(italic);
    for (const w of weights) {
      await page.locator("#weight").fill(String(w));
      const style = await page.locator("#measure").evaluate((el) => {
        const css = getComputedStyle(el);
        return [css.fontWeight, css.fontStyle, css.fontSize];
      });
      assert.deepEqual(style, [String(w), italic ? "italic" : "normal", "40px"]);
      const samples = ["HHHHHHHH", "ÁVé.Wa0)", "R$ 1.234,56", "«São» [j]"];
      const base = [];
      for (const text of samples) base.push(await width(text));
      for (const value of [-50, -20, 20, 50, 0]) {
        await tracking.fill(String(value));
        for (const [i, text] of samples.entries()) {
          const delta = (await width(text)) - base[i];
          assert.ok(
            Math.abs(delta - (40 * text.length * value) / 1000) < 0.5,
            JSON.stringify({ w, italic, text, value, delta }),
          );
        }
      }
      const pair = "AVATAR To";
      const kerned = await width(pair);
      await page.locator("#kern").uncheck();
      assert.ok((await width(pair)) > kerned + 5, "Kerning " + w);
      await page.locator("#kern").check();
      const word = "office ffi";
      const ligated = await width(word);
      await page.locator("#liga").uncheck();
      assert.ok(Math.abs((await width(word)) - ligated) > 0.1, "Ligatures " + w);
      await page.locator("#liga").check();
    }
  }
  await page.locator("#reset").click();
  await page.locator("#measure").evaluate((el) => {
    el.style.whiteSpace = "normal";
  });
  for (const [align, factor] of [
    ["Left", 0],
    ["Center", 0.5],
    ["Right", 1],
  ]) {
    await page.locator("#align").selectOption({ label: align });
    const [{ x, width }] = await measure("Água e pão");
    assert.ok(Math.abs(x - (320 - width) * factor) < 1, align);
  }
  await page.locator("#align").selectOption({ label: "Justify" });
  const lines = await measure("casa ".repeat(11) + "fim");
  assert.ok(
    lines.length > 1 && Math.abs(lines[0].width - 320) < 1 && lines.at(-1).width < 300,
    JSON.stringify(lines),
  );
  await page.locator("#reset").click();
  await page.locator("#measure").evaluate((el) => {
    el.style.width = "35px";
  });
  for (const space of ["\u00a0", "\u202f", " "]) {
    const rows = await measure("123" + space + "456");
    assert.equal(new Set(rows.map((r) => r.y)).size, space === " " ? 2 : 1, JSON.stringify(rows));
  }
  await page.locator("#measure").evaluate((el) => el.remove());
}

async function checkWebKit() {
  const browser = await webkit.launch();
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(5000);
    await page.context().setOffline(true);
    await page.setContent(require("node:fs").readFileSync("Build/work/proof/index.html", "utf8"));
    await checkLayout(page);
    console.log("WebKit layout passed.");
  } finally {
    await browser.close();
  }
}

async function checkTypography(page) {
  const unexpected = await page.evaluate(async () => {
    await document.fonts.ready;
    if (![...document.fonts].some((face) => face.family === "Proof" && face.status === "loaded"))
      throw Error("Cora interface font did not load");
    return [
      ...new Set(
        Array.from(document.querySelectorAll("body *"))
          .filter((el) => el.getClientRects().length)
          .map((el) => getComputedStyle(el).fontFamily)
          .filter((name) => name !== "Proof" && name !== "Index"),
      ),
    ];
  });
  assert.deepEqual(unexpected, [], page.url());
}

async function run() {
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(5000);
    const issues = [];
    page.on("pageerror", (error) => issues.push(error.message));
    page.on("request", (request) => {
      if (/^https?:/.test(request.url())) issues.push(request.url());
    });
    await page.context().setOffline(true);
    await checkDistributedFonts(page);
    if (process.env.CORA_REVISION) {
      for (const name of [
        "Quality",
        "fontspector",
        "googlefonts",
        "preflight",
        "variable",
        "ttf",
      ]) {
        await page.goto(pathToFileURL(path.resolve("Build/work", name + ".html")).href);
        await checkTypography(page);
      }
    }
    await page.goto(pathToFileURL(path.resolve("Build/work/proof/index.html")).href);
    const section = (name) => page.locator("nav").getByRole("button", { name, exact: true });

    for (const width of [1440, 390, 320]) {
      await page.setViewportSize({ width, height: 900 });
      for (const name of sections) {
        await section(name).click();
        if (width === 1440) await checkTypography(page);
        const overflow = await page.evaluate(async () => {
          await document.fonts.ready;
          return document.documentElement.scrollWidth - innerWidth;
        });
        assert.ok(overflow <= 1, name + " overflows by " + overflow + "px at " + width + "px");
      }
    }

    await section("Reading").press("Enter");
    await checkReading(page);
    await checkLayout(page);
    await section("Glyphs").click();
    await checkGlyphs(page);
    await section("Languages").click();
    const languages = page.locator("#language");
    const original = await languages.inputValue();
    const before = await page.locator("main").innerText();
    const index = await languages.evaluate((select) => (select.selectedIndex === 0 ? 1 : 0));
    await languages.selectOption({ index });
    assert.notEqual(await languages.inputValue(), original);
    assert.notEqual(await page.locator("main").innerText(), before);

    const kisi = await languages.evaluate((select) =>
      Array.from(select.options).findIndex((o) => o.textContent.includes("Southern Kisi")),
    );
    assert.ok(kisi >= 0);
    await languages.selectOption({ index: kisi });
    assert.doesNotMatch(await page.locator("main").innerText(), /outside this font/);
    assert.match(await page.locator("main").innerText(), /reference texts/);

    await section("Playground").click();
    const editor = page.locator("#sample");
    await editor.focus();
    await page.keyboard.press("ControlOrMeta+A");
    const line = "ĳ · São Paulo — Ǻ · 1º · ế";
    await page.keyboard.insertText(line);
    assert.equal((await editor.innerText()).trim(), line);
    await page.keyboard.insertText("KΩ\u0301");
    const status = await page.getByRole("status").last().innerText();
    assert.match(status, /U\+212A/);
    assert.doesNotMatch(status, /U\+038F/);
    await page.keyboard.insertText("漢");
    assert.match(await page.getByRole("status").last().innerText(), /U\+6F22/);
    await section("Layout").click();
    await page.selectOption("#columns", { label: "3" });
    for (const [width, expected] of [
      [320, 1],
      [1440, 3],
    ]) {
      await page.setViewportSize({ width, height: 900 });
      const count = await page
        .locator("main > div > .type")
        .evaluateAll(
          (lines) =>
            new Set(
              lines.flatMap((line) =>
                Array.from(line.getClientRects(), (rect) => Math.round(rect.left)),
              ),
            ).size,
        );
      assert.equal(count, expected);
      await page.waitForFunction(
        (expected) =>
          document.getElementById("columnHint").textContent ===
          (expected === 3 ? "" : "Showing 1 of 3 columns to fit this width."),
        expected,
      );
    }
    await section("OpenType").click();
    for (const tag of ["tnum", "locl", "frac"]) {
      const widths = await page
        .locator("h2")
        .filter({ hasText: tag + " ·" })
        .evaluate((title) => {
          const first = title.nextElementSibling;
          return [first, first.nextElementSibling].map((el) => {
            const range = document.createRange();
            range.selectNodeContents(el);
            return range.getBoundingClientRect().width;
          });
        });
      assert.notEqual(widths[0], widths[1], tag);
    }
    await section("Playground").click();
    assert.equal(await editor.innerText(), line + "KΩ\u0301漢");
    assert.deepEqual(issues, []);
    console.log("Offline proof passed at 1440, 390 and 320 px.");
  } finally {
    await browser.close();
  }
}

run()
  .then(checkWebKit)
  .catch((error) => {
    console.error(error);
    process.exitCode = 1;
  });
