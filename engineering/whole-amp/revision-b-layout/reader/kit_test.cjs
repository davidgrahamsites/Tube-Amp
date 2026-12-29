const {createRequire}=require('node:module');
const {pathToFileURL} = require('node:url');
const path=require('node:path');
const assert=require('node:assert/strict');
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS||path.resolve(__dirname,'../../../../docs/engineering-reader/tools/package.json'))('playwright');
const dir=path.resolve(__dirname,'..'),s='parts';
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.RENEGADE_CHROME,timeout:240000,headless:true,args:['--disable-extensions','--disable-background-networking','--disable-sync']});
 try{
  const p=await browser.newPage({offline:true});
  p.setDefaultTimeout(210000);
  const errors=[];p.on('pageerror',e=>errors.push(String(e)));
  for(let width of [1270,390]){
    await p.setViewportSize({width,height:980});
    await p.goto(pathToFileURL(path.join(dir,s+'.html')).href,{waitUntil:'load',timeout:240000});
    await p.evaluate(()=>document.fonts.ready);
    const ui=k=>p.locator('#'+k),text=async()=>ui('catalog').textContent();
    const check=async()=>{
     assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth+1),false);
     assert.deepEqual(errors,[]);
     assert.equal(await p.locator('.katex-error').count(),0);
    };
    await check();

    assert.equal(await ui('plug').locator('option').count(),57);
    const test=async(n,qty)=>{
      assert.equal(await ui('catalog').locator('tbody tr').count(),n);
      if(qty!==null)assert.equal(await ui('howmany').textContent(),n+' of 185 identities · '+qty+' pieces in view')
    };
    await test(185,564);
    await ui('scope').selectOption('missing');
    let qty=await p.evaluate(()=>window.B1_KIT.entries.filter(x=>!x.mainland).length);
    await test(qty,null);
    await ui('query').fill("C861279");
    await test(1,1);
    assert.match(await text(),/RT0603BRD07287KL/);
    await ui('query').fill("");
    await ui('scope').selectOption('linked');
    await test(185-qty,null);
    await ui('scope').selectOption('mating');
    assert.match(await ui('howmany').textContent(),/135 pieces/);
    await ui('scope').selectOption('all');
    let sum=0;
    for(const board of ['reverb','main','power']){
      await ui('board').selectOption(board);
      let result=await ui('howmany').textContent();
      sum+=Number(result.match(/(\d+) pieces/)[1]);
      assert(await p.evaluate(board=>[...document.querySelectorAll('#catalog td a[href^="index.html"]')].every(a=>new URL(a.href).searchParams.get('board')===board),board))
    }
    assert.equal(sum,564);
    await ui('board').selectOption('main');
    await ui('query').fill('R22');
    assert.match(await text(),/FMP200/);
    await ui('plug').selectOption('J1109');
    assert.match(await ui('connections').textContent(),/Hold J1109/);
    await ui('plug').selectOption('J1001');
    await p.locator('[data-peer="J1002"]').click();
    assert.equal(await ui('plug').inputValue(),'J1002');
    const result=await p.evaluate(()=>{
      let empty=0,used=0,pairs=0;
      const menu=document.querySelector('#plug');
      for(const part of window.B1_KIT.plugs){
        menu.value=part.ref;
        menu.dispatchEvent(new Event('change'));
        const rows=[...document.querySelectorAll('#connections tbody tr')];
        if(rows.length!==part.positions.length)throw Error(part.ref);
        pairs+=document.querySelectorAll('[data-peer]').length;
        part.positions.forEach((pin,i)=>{
          const cols=rows[i].cells;
          if(cols[0].innerText!==String(i+1)||cols[1].innerText!==(pin.net||'Leave empty'))throw Error(part.ref+' '+i);
          if(pin.net)used++;else empty++
        })
      }
      return {empty,used,pairs}
    });
    assert.deepEqual(result,{empty:20,used:162,pairs:292});
    await check();
    console.log(s,width,'board counts, search, 57 plugs, 182 pin positions and 146 family pairs agree')
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
