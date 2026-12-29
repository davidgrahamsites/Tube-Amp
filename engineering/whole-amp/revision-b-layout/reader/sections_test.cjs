/* Verify every circuit sum against part data, then follow the links in the actual viewer. */
const {createRequire}=require('node:module');
const path=require('node:path');
const {pathToFileURL}=require('node:url');
const assert=require('node:assert/strict');
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS)('playwright');
const where=path.resolve(process.argv[2]);
const trial=process.argv[3]==='discharge';
const input=path.resolve(__dirname,trial?'../discharge-heat.html':'../review-heat.html');
const tag=trial?'discharge-':'';
(async()=>{
  const b=await chromium.launch({executablePath:process.env.RENEGADE_CHROME,headless:true,timeout:120000,
      args:['--disable-background-networking','--disable-extensions','--disable-sync']});
  try{
    for(const width of [1210,390]){
      const p=await b.newPage({viewport:{width,height:1000},offline:true});
      const errors=[];
      p.on('pageerror',e=>errors.push(String(e)));
      await p.goto(pathToFileURL(input).href,{waitUntil:'load',timeout:120000});
      const ready=(board,load)=>p.waitForFunction(k=>document.querySelector('#review').dataset.ready===k,board+'/'+load+'/front');
      await ready(trial?'power':'main','325-drive-64');
      assert.deepEqual(errors,[]);
      await p.locator('#sheet-drive').click();
      assert.equal(await p.locator('#sheet-rows tr').count(),50);
      assert.match(await p.locator('#sheet-rows tr:first-child th').innerText(),/High voltage rectifier/i);
      assert.equal(await p.locator('#sheet-summary strong').evaluate(e=>getComputedStyle(e).color),'rgb(255, 255, 255)');
      if(width===390)assert.ok(await p.locator('.sheet-scroll').evaluate(e=>e.scrollWidth<=e.clientWidth+1));
      await p.locator('#sheet-study').screenshot({path:path.join(where,tag+'circuit-heat-'+width+'.png')});
      await p.fill('#sheet-find','Drive   R145');
      assert.equal(await p.locator('#sheet-rows tr').count(),1);
      assert.equal(await p.locator('#sheet-rows tr').getAttribute('data-id'),'main-06');
      await p.fill('#sheet-find','NO-SUCH-PART');
      assert.equal(await p.locator('#sheet-rows tr').count(),0);
      await p.locator('#sheet-idle').click();
      await ready(trial?'power':'main','102-quiet-64');
      assert.equal(await p.inputValue('#sheet-base'),'0-quiet-64');
      assert.match(await p.locator('#sheet-rows tr:first-child th').innerText(),/12 V regulator/);
      for(const board of ['power','reverb','main']){
        const first=p.locator('#sheet-rows button[data-board='+board+']').first();
        const part=await first.getAttribute('data-part');
        await first.click();
        await ready(board,'102-quiet-64');
        assert.equal(await p.inputValue('#ref'),part);
        assert.ok((await p.locator('#selected').textContent()).startsWith(part+' ·'));
      }
      await p.selectOption('#sheet-order','open');
      await p.locator('#sheet-rows td:last-child button').first().click();
      assert.equal(await p.evaluate(()=>window.reviewSet.loss[document.querySelector('#load').value][document.querySelector('#ref').value].type),'open');
      const n=await p.evaluate(()=>{
        const test=(ok,what)=>{if(!ok)throw Error(what)};
        const d=window.reviewSet,a=window.sheetHeat,all=Object.values(a.groups).flatMap(x=>x.refs);
        test(new Set(all).size===432&&all.length===432,'location count');
        let n=0;
        for(const tag of d.signalOrder){
          let p=d.loss[tag],summary=a.loads[tag];
          for(const mode of ['target','shielded']){
            const r=d.records.find(x=>x.signal===tag&&x.fields&&x.mode===mode);
            for(const [key,g]of Object.entries(a.groups)){
              const x=summary.sections[key],refs=g.refs,active=refs.filter(i=>p[i].W!==null);
              const sum=active.reduce((s,i)=>s+p[i].W,0);
              test((x.W===null)===(active.length===0),'null handling');
              test(Math.abs(sum-(x.W||0))<1e-9,'loss');
              test(Math.abs(Math.max(...refs.map(i=>r.lands[i].peak_C))-x.peak_C[mode])<1e-9,'pad peak');
              test(r.lands[x.hot[mode]].peak_C===x.peak_C[mode],'pad reference');
              test(x.unknown.length===refs.filter(i=>p[i].type==='open').length,'unknown');
              test(!x.source||Math.max(...active.map(i=>p[i].W))===p[x.source].W,'top loss');
              n++;
            }
          }
        }
        return n;
      });
      assert.equal(n,2400);
      for(const value of ['target','shielded','W','sheet','delta'])await p.selectOption('#sheet-order',value);
      await p.selectOption('#board','main');
      await p.selectOption('#sheet-load','453-drive-64');
      await ready('main','453-drive-64');
      await p.selectOption('#load','325-fine');
      await ready('main','325-fine');
      assert.equal(await p.inputValue('#sheet-load'),'325-fine');
      assert.deepEqual(errors,[]);
      assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1));
      console.log('sections_test.cjs',width,n,'heat results, 3 boards, two directions, open part and filters');
      await p.close();
    }
  }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
