/* Check values, controls and usable page width with local scripts only. */
const {createRequire}=require('node:module');
const {pathToFileURL}=require('node:url');
const path=require('node:path');
const assert=require('node:assert/strict');
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS)('playwright');
const dir=path.resolve(process.argv[2]);
const input=path.resolve(__dirname,'../match.html');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.RENEGADE_CHROME,timeout:120000,headless:true,
  args:['--disable-background-networking','--disable-extensions','--disable-sync']});
 try{
  for(const width of [1210,390]){
   const page=await browser.newPage({viewport:{width,height:1020},offline:true});
   page.setDefaultTimeout(90000);
   const errors=[];
   page.on('pageerror',e=>errors.push(e.message));
   await page.goto(pathToFileURL(input).href);
   await page.evaluate(()=>document.fonts.ready);
   assert.equal(await page.locator('.katex-error').count(),0);
   assert.equal(await page.locator('#results tr').count(),9);
   assert.equal(await page.locator('#margin').textContent(),'+324.0 mV');
   await page.locator('#select').screenshot({path:path.join(dir,'match-'+width+'.png')});
   const tested=await page.evaluate(()=>{
    const el=id=>document.getElementById(id);
    const inputs=['lp','ln','cp','cn'],groups=document.querySelectorAll('[data-preset]');
    let n=0;
    for(const preset of groups){
     preset.click();
     const start=inputs.map(id=>el(id).value).join();
     for(let i=0;i<2;i++){
      for(let j=0;j<2;j++){
       const text=el('margin').textContent;
       if(!text.endsWith(' mV')||text.includes('NaN')||el('results').rows.length!==9)throw Error('Missing output');
       if(el('reading').hidden||!el('feedback').hidden||document.documentElement.scrollWidth>innerWidth+1)throw Error('Clipped view');
       if(preset.textContent==='Aligned example'&&j===0&&text!==(i===0?'−18.4 mV':'+140.8 mV'))throw Error('Swap');
       el('fit').click();n++
      }
      el('exchange').click()
     }
     if(start!==inputs.map(id=>el(id).value).join())throw Error('Swap did not reverse');
    }
    return n;
   });
   assert.equal(tested,20);
   for(const key of ['lp','ln','cp','cn']){
    const field=page.locator('#'+key);
    const old=await field.inputValue();
    await field.fill('');
    assert.equal(await page.locator('#reading').isVisible(),false);
    assert.equal(await page.locator('#feedback').isVisible(),true);
    await field.fill('0');
    assert.equal(await page.locator('#results tr').count(),0);
    await field.fill(old);
    assert.equal(await page.locator('#results tr').count(),9);
   }
   assert.deepEqual(errors,[]);
   console.log('select_test.cjs',width,tested,'combinations',8,'invalid inputs');
   await page.close()
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
