/* Open the reader offline. Check each source and example. */
const {createRequire}=require('node:module');
const {pathToFileURL}=require('node:url');
const assert=require('node:assert/strict'),path=require('node:path');
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS)('playwright');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.RENEGADE_CHROME,timeout:180000,
   args:['--disable-background-networking','--disable-sync','--disable-extensions']});
 try{
   const page=await browser.newPage({offline:true});
   const errors=[];
   page.on('pageerror',e=>errors.push(String(e)));
   page.on('console',e=>{if(e.type()==='error')errors.push(e.text())});
   page.setDefaultTimeout(120000);
   await page.goto(pathToFileURL(path.resolve(__dirname,"index.html")).href);
   await page.waitForSelector('#view[data-ready="yes"]');
   const stats=await page.evaluate(()=>{
     let sources=0,examples=0;
     for(const k of ["source","test"]){
        const s=document.getElementById(k);
        const table=document.getElementById(k==="source"?"coeff":"cases");
        for(const opt of s.options){
          s.value=opt.value;s.dispatchEvent(new Event("change"));
          if(table.rows.length!==4||/NaN|undefined|Infinity/.test(table.innerText))throw Error(opt.value);
          if(k==="source")sources++;else examples++;
        }
     }
     return [sources,examples];
   });
   assert.deepEqual(stats,[56,38]);
   await page.locator("#source").selectOption("R642");
   await page.locator("#milliwatts").fill("1");
   assert((await page.locator("#coeff").innerText()).includes("0.13954 K"));
   await page.locator("#milliwatts").fill("-1");
   assert((await page.locator("#coeff").innerText()).includes("Check input"));
   assert.deepEqual(errors,[]);
   console.log("sensitivity_test.cjs",stats,"pass");
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
