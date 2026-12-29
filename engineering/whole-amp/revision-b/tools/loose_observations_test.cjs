/* Compare the owner-reading shortcut with the unfilled form. All actions stay in this local page. */
'use strict';
const assert=require('node:assert/strict');
const path=require('node:path');
const {createRequire}=require('node:module');
const {pathToFileURL}=require('node:url');
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS||path.resolve('docs/engineering-reader/tools/package.json'))('playwright');
const url=pathToFileURL(path.resolve(__dirname,'../loose.html')).href;
(async()=>{
  const b=await chromium.launch({executablePath:process.env.RENEGADE_CHROME,timeout:240000,args:['--disable-background-networking','--disable-gpu']});
  try{
    for(const width of [1210,390]){
      const page=await b.newPage({viewport:{width,height:880}});
      page.setDefaultTimeout(200000);
      let errors=[];
      page.on('pageerror',e=>errors.push(String(e)));
      const field=k=>page.locator('#rig [name="'+k+'"]');
      await page.goto(url+'#reported',{waitUntil:'load'});
      await page.waitForSelector('#observed tr');
      assert.equal(await page.locator('#observed-load').textContent(),'49.725 kΩ');
      assert.equal(await page.locator('#observed-gap').textContent(),'2.7 Ω');
      assert.equal(await page.locator('#batch tr').count(),5);
      assert.match(await page.locator('#batch tr').nth(3).innerText(),/C4.*2.59 nF.*2.58 nF.*FB-425/);
      assert.equal(await page.locator('#expected tr').count(),3);
      assert.equal(await page.locator('#expected tr').first().locator('td').count(),5);
      assert.equal(await page.locator('#estimate-cap_nF').textContent(),'2.47575 to 2.66425 nF');
      assert.equal(await page.locator('#estimate-parallel_kohm').textContent(),'49.2024 to 50.1976 kΩ');
      await page.locator('#accuracy>summary').click();
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth+1),false);
      assert.match(await page.locator('#expected tr').first().innerText(),/1\.570[45].*1\.570[56] V/);
      assert.equal(await field('p1').inputValue(),'');
      await page.locator('#reported-use').click();
      assert.equal(await field('p1').inputValue(),'164.2');
      assert.equal(await field('p2').inputValue(),'166.9');
      assert.equal(await field('p1U').inputValue(),'');
      assert.equal(await field('end').inputValue(),'');
      assert.equal(await field('load').inputValue(),await page.evaluate(()=>String(window.MATR0206_READINGS.bench.parallel_kohm??'')));
      assert.equal(await page.locator('#rig input:checked').count(),0);
      assert.equal(await page.locator('#result').getAttribute('data-ready'),'false');
      await field('p1U').fill('1.35');await field('p2U').fill('1.35');
      await field('loose').check();
      assert.equal(await page.locator('#chosen').textContent(),'Open');
      await field('p1U').fill('1.34');await field('loose').check();
      assert.equal(await page.locator('#chosen').textContent(),'P1');
      await field('p1').fill('163.7');
      await page.locator('#reported-use').click();
      assert.equal(await field('p1').inputValue(),'163.7');
      assert.equal(await page.locator('#rig input:checked').count(),0);
      assert.equal(await page.locator('.katex-error').count(),0);
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1),false);
      assert.deepEqual(errors,[]);
      console.log('loose_observations_test',width,'raw data, withheld estimates, contact limits, draft preservation and width OK');
      await page.close();
    }
  }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
