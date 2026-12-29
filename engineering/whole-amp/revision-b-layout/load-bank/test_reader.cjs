/* Check every switch position, source value, part count and fault flag without a network. */
const {createRequire}=require('node:module');
const {pathToFileURL}=require('node:url');
const path=require('node:path');
const assert=require('node:assert/strict');
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS)('playwright');
const where=path.resolve(process.argv[2]);
const input=path.resolve(__dirname,'../load-bank.html');
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.RENEGADE_CHROME,headless:true,timeout:120000,
      args:['--disable-background-networking','--disable-extensions','--disable-sync']});
  try{
    for(const width of [1210,390]){
      const page=await browser.newPage({viewport:{width,height:1030},deviceScaleFactor:1,offline:true});
      const errors=[];
      page.on('pageerror',e=>errors.push(e.message));
      await page.goto(pathToFileURL(input).href,{waitUntil:'load',timeout:120000});
      await page.evaluate(()=>document.fonts.ready);
      assert.equal(await page.locator('.katex-error').count(),0);
      await page.locator('#bank').screenshot({path:path.join(where,'speaker-'+width+'.png')});
      const n=await page.evaluate(()=>{
        const d=window.speakerFixture,el=k=>document.getElementById(k),seen=new Set();
        if(d.order||d.operation_authorized||d.release||d.bench_verified)throw Error('Release');
        for(const r of d.comparisons){
          const key=[r.count,r.state,r.drift_fraction,r.held_W===60?'trial':'drive'];
          ['group','corner','mode','source'].forEach((name,i)=>el(name).value=key[i]);
          el('source').dispatchEvent(new Event('change'));
          seen.add(el('bank').dataset.state);
          if(el('bank').dataset.state!==key.join('/'))throw Error(key.join('/'));
          if(el('wire').querySelectorAll('rect').length!==r.count)throw Error('Missing resistor');
          if(el('wheat').textContent!==r.held_W_part_W.toFixed(3)+' W'||el('vheat').textContent!==r.held_V_part_W.toFixed(3)+' W')throw Error('Wrong part power');
          if(el('power').textContent.indexOf('Count all')===-1)throw Error('Overwritten header');
          if((r.state!=='intact')!==el('alert').textContent.startsWith('Reject'))throw Error('Fault warning');
          if(document.documentElement.scrollWidth>innerWidth+1)throw Error('Width');
        }
        return seen.size;
      });
      assert.equal(n,36);assert.deepEqual(errors,[]);
      console.log('speaker inspect',width,n,'cases');
      await page.close();
    }
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
