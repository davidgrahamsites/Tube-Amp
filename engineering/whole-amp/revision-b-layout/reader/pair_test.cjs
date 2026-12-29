const {createRequire}=require('node:module');
const {pathToFileURL} = require('node:url');
const path=require('node:path');
const assert=require('node:assert/strict');
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS||path.resolve(__dirname,'../../../../docs/engineering-reader/tools/package.json'))('playwright');
const dir=path.resolve(process.argv[2]||path.join(__dirname,'..')),s='thermal-method';
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.RENEGADE_CHROME,timeout:240000,headless:true,args:['--disable-extensions','--disable-background-networking','--disable-sync']});
 try{
  const p=await browser.newPage({offline:true});
  p.setDefaultTimeout(210000);
  const errors=[];p.on('pageerror',e=>{console.log(e.stack);errors.push(String(e))});
  for(let width of [1270,390]){
    await p.setViewportSize({width,height:980});
    await p.goto(pathToFileURL(path.join(dir,s+'.html')).href,{waitUntil:'load',timeout:240000});
    await p.evaluate(()=>document.fonts.ready);
    const ui=k=>p.locator('#'+k),text=async()=>ui('readout').textContent();
    const check=async()=>{
     assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth+1),false);
     assert.deepEqual(errors,[]);
     assert.equal(await p.locator('.katex-error').count(),0);
    };
    await check();
    assert.equal(await p.locator('#ct-source option').count(),430);
    assert.equal(await p.locator('#ct-sensor option').count(),430);
    const result=async()=>ui('ct-results').innerText();
    const select=async(k)=>p.locator('[data-src="'+k+'"]').click();
    assert.match(await result(),/1\.285 K/);
    await ui('ct-mw').fill('200');assert.match(await result(),/2\.569 K/);
    await ui('ct-reverse').click();
    assert.equal(await ui('ct-sensor').inputValue(),'R22');
    assert.match(await result(),/2\.569 K/);
    await select('U4');assert.match(await result(),/U7 junction/);
    const cross=await p.locator('#ct-results strong').last().textContent();
    await ui('ct-reverse').click();
    assert.equal(await p.locator('#ct-results strong').last().textContent(),cross);
    await select('R616');assert.match(await result(),/4\.719 K/);
    await ui('ct-scope').selectOption('main');
    assert.equal(await p.locator('#ct-sequence button').count(),7);
    const first=p.locator('#ct-sequence button').first();
    const ref=await first.getAttribute('data-at');
    await first.click();
    assert.equal(await ui('ct-sensor').inputValue(),ref);
    await ui('ct-mw').fill('-20');await ui('ct-mw').press('Tab');
    assert.equal(await ui('ct-mw').inputValue(),'0');
    await ui('ct-mw').fill('1200');await ui('ct-mw').press('Tab');
    assert.equal(await ui('ct-mw').inputValue(),'1000');
    await ui('ct-mw').fill('100');await select('R22');
    assert((await p.evaluate(()=>document.getElementById('heat-pair').scrollWidth<=document.getElementById('heat-pair').clientWidth+2)));
    await check();
    if(process.argv[3])await ui('heat-pair').screenshot({path:path.join(process.argv[3],'receiver-'+width+'.png'),timeout:180000});
    console.log('pair_test.cjs',width,'430 locations, crossing, power, filter and reversal');
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
