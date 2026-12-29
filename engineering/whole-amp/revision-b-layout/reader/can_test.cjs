/* Compare every displayed heat balance with both independent saved solutions. */
const assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const fs=require('node:fs'),path=require('node:path');
const {createRequire}=require('node:module');
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS)('playwright');
(async()=>{
 const b=await chromium.launch({headless:true,executablePath:process.env.RENEGADE_CHROME,timeout:180000,args:['--disable-background-networking','--disable-sync','--disable-extensions']});
 try{
 const p=await b.newPage({offline:true});
 const errors=[];p.on('pageerror',e=>errors.push(String(e)));
 p.setDefaultTimeout(120000);
 const evidence=JSON.parse(fs.readFileSync(path.join(__dirname,'../evidence/can-limits.json')));
 const check=evidence.models.flatMap((q,k)=>q.trials.flatMap(t=>['parallel_resistance','rated_test_current'].map(m=>[k,t.esr,t.lead,t.fraction,t.share,m,t[m].case_C,t[m].pad_C,t[m].to_pad_W,t[m].leakage_limit_A])));
 for(const width of [1210,390]){
    await p.setViewportSize({width,height:1000});
    await p.goto(pathToFileURL(path.resolve(__dirname,'..','can-heat.html')).href);
    await p.evaluate(()=>document.fonts.ready);
    const result=await p.evaluate(list=>{
      const D=window.canModels;let diff=0,hot=0;
      const match=(v,expected)=>{diff=Math.max(diff,Math.abs(v-expected))};
      for(const [k,esr,lead,f,s,m,temps,pads,flow,limit]of list){
        const w=window.canStudy.solution(D.trial[k],esr,lead,f,s,m);
        w.forEach((x,i)=>{match(x.temp,temps[i]);match(x.pad,pads[i]);match(x.board,flow[i]);match(x.qair+x.board,x.watts)});
        match(Math.min(...w.map(v=>v.limit)),limit);
        if(Math.max(...w.map(v=>v.temp))>=D.limit)hot++;
      }
      return {count:list.length,diff,hot,width:document.documentElement.scrollWidth};
    },check);
    assert.equal(result.count,3564);assert.equal(result.hot,727);assert.ok(result.diff<1e-9);assert.equal(result.width,width);
    const peak=async()=>p.locator('#can1 [data-value="temp"]').innerText();
    assert.equal(await peak(),'110.13 °C');
    if(process.argv[2])await p.locator('.study').screenshot({path:path.join(process.argv[2],'cans-'+width+'.png')});
    await p.locator('#air').press('End');assert.equal(await peak(),'92.17 °C');
    await p.locator('#leak').selectOption('parallel_resistance');assert.equal(await peak(),'90.36 °C');
    await p.locator('#layout').selectOption('21');assert.equal(await peak(),'91.00 °C');
    await p.locator('#air').press('Home');assert.equal(await peak(),'135.04 °C');
    await p.locator('#share').selectOption('0.6');await p.locator('#lead').selectOption('5');await p.locator('#series').selectOption('0.5');
    assert.ok(!(await peak()).includes('135.'));
    await p.locator('#reset').click();assert.equal(await peak(),'110.13 °C');
    console.log('can_test.cjs',result);
 }
 assert.deepEqual(errors,[]);
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
