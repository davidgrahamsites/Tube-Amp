// Verify offline page geometry, math, local links and coordinates without opening a user tab.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const {pathToFileURL, fileURLToPath} = require("node:url");
const {chromium} = require(require.resolve("playwright", {paths:[
    __dirname, path.join(os.homedir(), ".codex/skills/playwright-skill")
]}));
const cache = path.join(os.homedir(), "Library/Caches/ms-playwright");
const shells = fs.existsSync(cache) ? fs.readdirSync(cache)
    .filter(x => x.startsWith("chromium_headless_shell-")).sort().reverse()
    .map(x => path.join(cache,x,"chrome-headless-shell-mac-arm64/chrome-headless-shell"))
    .filter(x => fs.existsSync(x)) : [];
const spec = require("./evidence/identity.json");

async function verify(browser, width) {
    const page = await browser.newPage({viewport:{width, height:820}, offline:true});
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    page.on("requestfailed", r => errors.push(r.url()));
    await page.goto(pathToFileURL(path.resolve(__dirname,"index.html")).href);
    await page.waitForFunction(() => document.documentElement.dataset.mathReady === "true");
    await page.locator("details > summary").click();
    await page.locator("#locations").waitFor({state:"visible"});
    const result = await page.evaluate(() => ({
        width:document.documentElement.scrollWidth, math:document.querySelectorAll(".katex").length,
        failures:window.readerMathErrors, images:Array.from(document.images).map(i => i.naturalWidth),
        moves:Array.from(document.querySelectorAll("#locations tbody tr")).map(tr =>
            Array.from(tr.cells,td => td.textContent.trim())),
        links:Array.from(document.links,a => a.href).filter(uri => uri.startsWith("file:")),
        missing:Array.from(document.querySelectorAll('a[href^="#"]'),a => a.hash.slice(1))
          .filter(id => !document.getElementById(id))
    }));
    assert.deepEqual(errors,[]);
    assert.deepEqual(result.failures,[]);
    assert.deepEqual(result.missing,[]);
    assert(result.math >= 12);
    assert(result.width <= width, result.width);
    assert.equal(result.images.length,3);
    assert(result.images.every(w => w > 0));
    for (const url of result.links) assert(fs.existsSync(fileURLToPath(url)), url);
    assert.equal(result.moves.length,Object.keys(spec.moves).length);
    for (const [key, a, b, ta, tb] of result.moves) {
        const triplet = (q, turn) => [...q.split(",").map(Number), Number(turn.replace("°",""))];
        assert.deepEqual([triplet(a,ta),triplet(b,tb)],[spec.moves[key].from,spec.moves[key].to]);
    }
    console.log("reader.cjs", width, "pixels", result.math, "equations",
                result.links.length, "local links", result.moves.length, "positions");
    await page.close();
}

(async () => {
    const browser = await chromium.launch({headless:true, executablePath:process.env.HEADLESS_SHELL || shells[0]});
    try {
        for (const width of [375, 768, 1280]) await verify(browser, width);
    } finally {
        await browser.close();
    }
})().catch(error => {
    console.error(error);
    process.exitCode = 1;
});
