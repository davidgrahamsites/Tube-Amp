/* Exercise the offline reader in two viewport sizes. Check each board calculation and cooling choice. */
const {createRequire}=require('node:module');
const path=require('node:path');
const fs=require('node:fs');
const {fileURLToPath,pathToFileURL}=require('node:url');
const assert=require('node:assert/strict');
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS)('playwright');
const where=path.resolve(process.argv[2]);
const pilot=process.argv.includes('--preview');
const revised=process.argv.includes('--discharge');
assert(!pilot||!revised);
const file=revised?path.resolve(__dirname,'../discharge-cans.html'):pilot?path.join(where,'can-preview.html'):path.resolve(__dirname,'../reservoir-heat.html');
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.RENEGADE_CHROME,headless:true,timeout:120000,
    args:['--disable-background-networking','--disable-extensions','--disable-sync']});
  try{
    for(const width of [1210,390]){
      const p=await browser.newPage({viewport:{width,height:1000},offline:true});
      const errors=[];p.on('pageerror',e=>errors.push(String(e)));
      await p.goto(pathToFileURL(file).href,{waitUntil:'load'});
      await p.evaluate(()=>document.fonts.ready);
      assert.deepEqual(errors,[]);
      assert.equal(await p.locator('.katex-error').count(),0);
      assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1));
      await p.locator('#can-reader').screenshot({path:path.join(where,(revised?'discharge-case-':'can-case-')+width+'.png')});
      const number=await p.evaluate(()=>{
        const get=i=>document.getElementById(i), data=window.reservoirInputs, seen=Object.keys(data.groups);
        let n=0;
        for(const id of seen){
          const [a,b,c]=id.split('/');
          get('cooling').value=a;get('pitch').value=b;get('supply').value=c;
          get('supply').dispatchEvent(new Event('input'));
          if(get('can-reader').dataset.case!==id)throw Error(id);
          for(const name of data.forms){
            get('rule').value=name;
            for(const [button,key]of [['equal','uniform'],['left','less_C29'],['right','less_C30'],['maximum','full']]){
              const ref=data.groups[id].checks[name][key];
              get('lead0').value=ref.lead_K_W[0];get('lead1').value=ref.lead_K_W[1];
              get('fraction').value=Math.round(ref.C29_fraction*100);get('ohm').value=ref.esr_ohm;
              get(button).click();
              if(get(button).getAttribute('aria-pressed')!=='true')throw Error('preset');
              if(Math.abs(+get('can-reader').dataset.hot-ref.max_C)>1e-7)throw Error(id+name+button);
              if((get('guard').dataset.fail==='true')!==(ref.max_C>=105))throw Error('surface reference');
              n++;
            }
          }
        }
        return n;
      });
      assert.equal(number,(pilot?48:96)*8);
      await p.locator('#reset').click();
      assert.equal(await p.locator('#guard').getAttribute('data-fail'),'true');
      await p.locator('#equal').click();
      assert.equal(await p.locator('#guard').getAttribute('data-fail'),'false');
      await p.locator('#g1').press('ArrowLeft');
      assert.equal(await p.inputValue('#g1'),'74');
      for(const u of await p.locator('a[href],link[href],script[src]').evaluateAll(x=>x.map(t=>t.href||t.src))){
        if(!u.startsWith('file:')||pilot&&u.endsWith('/reservoir-heat.html'))continue;
        const x=new URL(u),f=fileURLToPath(x);
        assert.ok(fs.existsSync(f),f);
        if(x.hash&&f.endsWith('.html')&&!pilot)assert.ok(fs.readFileSync(f,'utf-8').includes('id="'+x.hash.slice(1)+'"'),x.hash);
      }
      assert.deepEqual(errors,[]);
      console.log('reservoir_test.cjs',width,number,'controls');
      await p.close();
    }
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
