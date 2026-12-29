// Check the offline parts lookup. Never follow a supplier link.
import {createRequire} from "node:module";
import {fileURLToPath} from "node:url";
import {existsSync,readFileSync} from "node:fs";
import assert from "node:assert/strict";
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS)("playwright");
const url=new URL("../one-list.html",import.meta.url);
const browser=await chromium.launch({headless:true,executablePath:process.env.RENEGADE_CHROME});
try {
  for (const width of [390,1210]) {
    const page=await browser.newPage({viewport:{width,height:860},offline:true});
    const faults=[];
    page.on("pageerror",e=>faults.push(String(e)));
    page.on("request",req=>{if (/^https?:/.test(req.url())) faults.push(req.url())});
    await page.goto(url.href);
    await page.evaluate(()=>document.fonts.ready);
    const status=()=>page.locator("#count").textContent();
    const narrow=async()=>assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
    assert.match(await status(),/^230 of 230 .*673 pieces$/);
    await narrow();
    for(const [key,want] of [["R36","MFR50SFTE52-1K5"],["C173144","R37"],["R549","FMP200JR-52-220K"],["C1759543","R544"],["C2865072","LM7915CT/NOPB"],["R234","TR35FDE2R70"],["08055A821FAT2A","Filter shunt"],["08055A152FAT2A","Filter feedback"],["C81488","2N7002P,215"],
                           ["C3034942","1-2199298-3"],["C280291","C241J155J2SC000"],["C861240","RT0603BRD07232KL"],["C861489","R909"],["541-4414-2-ND","TNPW080510K0BYEN"],["399-15013-1-ND","C240"],["MKS2B041001C00JI00","C221"]]) {
      await page.locator("#find").fill(key);
      assert.equal(await page.locator("details[open]").count(),1,key);
      assert.ok((await page.locator("details[open]").innerText()).includes(want),key);
      await narrow();
    }
    const extra=await page.locator("#parts").evaluate(el=>JSON.parse(el.textContent).filter(q=>q.cross));
    assert.equal(extra.length,19);
    assert.equal(extra.filter(q=>q.cross.local).length,17);
    assert.equal(extra.reduce((v,r)=>v+Number(r.fit),0),21);
    assert.ok(extra.every(q=>q.china_class==="Search only" && !q.china_catalog && !q.code));
    for (const q of extra) {
      await page.locator("#find").fill(q.cross.number);
      const row=page.locator("details[open]");
      assert.equal(await row.count(),1);
      assert.ok((await row.innerText()).includes(q.mpn));
      if (q.cross.local) assert.equal(await row.getByText("Search LCSC China by code").getAttribute("href"),
                       "https://so.szlcsc.com/global.html?k="+q.cross.number);
      else assert.equal(await row.getByText("Related parts table only").getAttribute("href"),q.cross.ref);
      await narrow();
    }
    await page.locator("#find").fill("R440");
    assert.match(await page.locator("details[open]").innerText(),/HVR3700002204FR500/);
    await page.locator("#find").fill("invalid-9999");
    assert.match(await status(),/^No matching/);
    await page.getByRole("button",{name:"Clear"}).click();
    assert.match(await status(),/^230 of 230 .*673 pieces$/);
    for(const [key,n] of [["Mainland tier",13],["Historic estimate",47],["open",170]]) {
      await page.locator("#state").selectOption(key);
      assert.equal(await page.locator("#rows details").count(),n);
    }
    await page.getByRole("button",{name:"Clear"}).click();
    assert.match(await status(),/^230 of 230 .*673 pieces$/);
    for (const [key,n] of [["LCSC China",148],["Mable Audio",4],["Other China catalog",31],["Search only",47],["Zero stock recorded",12]]) {
      await page.locator("#route").selectOption(key);
      assert.equal(await page.locator("#rows details").count(),n,key);
      await narrow();
    }
    await page.locator("#find").fill("372JX");
    const chosen=page.locator("details[open]");
    assert.equal(await chosen.count(),1);
    assert.match(await chosen.innerText(),/Zero stock recorded/);
    assert.match(await chosen.getByText("Technical reference only").getAttribute("href"),/tubetown/);
    assert.match(await chosen.getByText("Search Taobao").getAttribute("href"),/q=372JX$/);
    await page.getByRole("button",{name:"Clear"}).click();
    for (const [mpn,host] of [["TLV1805DBVR","item.szlcsc.com"],["RT0603BRD0726K7L","www.ibselectronics.cn"],["AC03000003008JAC00","www.mouser.cn"],["FB15ANEP4-FA","www.icgoo.net"],["B4B-PH-K-S(LF)(SN)","www.hangtongtech.com.cn"]]) {
      await page.locator("#find").fill(mpn);
      assert.equal(await chosen.count(),1);
      const urls=await chosen.locator("a").evaluateAll(nodes=>nodes.map(n=>n.href));
      assert.ok(urls.some(href=>new URL(href).hostname===host),mpn);
      await page.getByRole("button",{name:"Clear"}).click();
    }
    await page.locator("#find").fill("KGM21BCG1H152FT");
    assert.match(await chosen.innerText(),/08055A152FAT2A/);
    await page.getByRole("button",{name:"Clear"}).click();
    await page.locator("#route").selectOption("Search only");
    await page.locator("#state").selectOption("Mainland tier");
    assert.match(await status(),/^No matching/);
    await page.getByRole("button",{name:"Clear"}).click();
    assert.match(await status(),/^230 of 230 .*673 pieces$/);
    await page.locator("#rows summary").first().click();
    await page.waitForSelector("#rows details[open] ul");
    const report=await page.evaluate(()=>{
      const rows=[...document.querySelectorAll("#rows details")];
      for (const el of rows) {
        el.open=true;
        el.dispatchEvent(new Event("toggle"));
      }
      return [rows.length,document.querySelectorAll("#rows details ul").length,
              rows.filter(x=>x.querySelector("ul")===null).map(el=>el.textContent.slice(0,55)).slice(0,3)];
    });
    assert.deepEqual(report,[230,230,[]],JSON.stringify([report,faults.slice(0,3)]));
    assert.equal(await page.locator("#rows li").count(),586);
    const links=await page.locator("a").evaluateAll(rows=>rows.map(a=>a.href));
    for (const link of new Set(links)) {
      const here=new URL(link);
      if (here.protocol!=="file:") continue;
      const target=fileURLToPath(here);
      assert.ok(existsSync(target),target);
      if (here.hash && target.endsWith(".html")) {
        const anchor=decodeURIComponent(here.hash.slice(1));
        assert.ok(readFileSync(target,"utf8").includes('id="'+anchor+'"'),target+" "+anchor);
      }
    }
    await narrow();
    assert.deepEqual(faults,[]);
    console.log(width,"px. Verified search, reset, all cost groups, 586 uses and",new Set(links).size,"link targets.");
    await page.close();
  }
} finally {
  await browser.close();
}
