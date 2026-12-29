/* Exercise the illustrated reading copies in an offline browser. */
const fs = require("node:fs");
const path = require("node:path");
const { createRequire } = require("node:module");
const { pathToFileURL } = require("node:url");
const { chromium } = createRequire(process.env.RENEGADE_READER_DEPS || require.resolve("playwright"))("playwright");
const journal = path.resolve(__dirname, "..");

async function inspect(page) {
  return page.evaluate(async () => {
    const headings = [...document.querySelectorAll("h1,h2,h3,h4,h5,h6")].filter(
      h => h.tagName === "H1" || /\b(?:CB|FB|VAL|CU|VS|FIT|HD)[-‑–]\d+/.test(h.textContent) || /^(Steered-bias follow-up|Loaded-tube follow-up|26 November 2026 — exact pot-rating source review)$/.test(h.textContent.trim())
    );
    const ids = [...document.querySelectorAll("[id]")].map(x => x.id);
    const duplicate = [...new Set(ids.filter((id, i) => ids.indexOf(id) < i))];
    const imgs = [...document.querySelectorAll("article img,main img")];
    const files = new Set(imgs.map(x => x.currentSrc || x.src));
    await Promise.all([...files].map(async src => {
      const im = new Image();
      im.src = src;
      await im.decode();
      if (!im.naturalWidth) throw Error(src);
    }));
    const overflow = imgs.filter(img => {
      const bounds = img.getBoundingClientRect();
      return bounds.right > document.documentElement.clientWidth + 1 || bounds.left < -1;
    }).map(img => img.getAttribute("src"));
    return {entries: headings.length, images: imgs.length, duplicate, overflow,
      mathErrors: window.readerMathErrors || []};
  });
}
(async () => {
  const browser = await chromium.launch({headless: true, ...(process.env.RENEGADE_CHROME ?
    {executablePath:process.env.RENEGADE_CHROME} : {})});
  const pages = ["chapters","calculations"].flatMap(dir => fs.readdirSync(path.join(journal,dir))
    .filter(file => file.endsWith(".html")).map(file => path.join(journal,dir,file)));
  let entries = 0, images = 0;
  const errors = [];
  for (const width of [1280,390]) {
    const page = await browser.newPage({offline:true, viewport:{width, height:900}});
    for (const file of pages) {
      await page.goto(pathToFileURL(file).href);
      await page.waitForFunction(() => document.documentElement.dataset.mathReady === "true");
      await page.waitForFunction(() => [...document.querySelectorAll('link[rel="stylesheet"]')].every(link => link.sheet));
      await page.evaluate(async () => {
        await document.fonts.ready;
        const imgs = [...document.querySelectorAll("article img,main img")];
        imgs.forEach(img => { img.loading = "eager"; });
        await Promise.all(imgs.map(img => img.decode().catch(() => {})));
      });
      const result = await inspect(page);
      if (width===1280) {entries += result.entries; images += result.images;}
      if (result.duplicate.length || result.overflow.length || result.mathErrors.length)
        errors.push([width,path.basename(file),result.duplicate,result.overflow.slice(0,3),result.mathErrors]);
    }
    const large = pathToFileURL(path.join(journal,"chapters","composite-return-feasibility.html")).href;
    await page.goto(large+"#cb427");
    const section = page.locator("section").filter({has:page.locator("h2", {hasText:/CB-427/})}).last();
    await section.locator("img").first().scrollIntoViewIfNeeded();
    if (process.env.RENEGADE_JOURNAL_SCREENSHOTS)
      await page.screenshot({path:path.join(process.env.RENEGADE_JOURNAL_SCREENSHOTS,"renegade-journal-j4-"+width+".png")});
    await page.close();
  }
  await browser.close();
  if (errors.length) throw Error(JSON.stringify(errors));
  console.log(pages.length+" offline pages, "+entries+" reading locations, "+images+" image placements. Image decoding, figure layout, anchors and equation rendering passed at 390 and 1280 px.");
})().catch(error => {console.error(error);process.exit(1)});
