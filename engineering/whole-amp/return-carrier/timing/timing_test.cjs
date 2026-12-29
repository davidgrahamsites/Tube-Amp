/* Exercise the real copper selector and the fitted tolerance rule with networking disabled. */
const {createRequire}=require('node:module');
const {pathToFileURL}=require('node:url');
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS)('playwright');
const where=path.resolve(process.argv[2]);
const report=path.resolve(__dirname,'../timing.html');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.RENEGADE_CHROME,timeout:120000,
  args:['--disable-background-networking','--disable-sync','--disable-extensions']});
 try{
  for(const width of [1210,390]){
   const p=await browser.newPage({offline:true,viewport:{width,height:1070},deviceScaleFactor:1});
   const errors=[];
   p.setDefaultTimeout(90000);
   p.on('pageerror',e=>errors.push(String(e)));
   await p.goto(pathToFileURL(report).href,{waitUntil:'load'});
   await p.evaluate(()=>document.fonts.ready);
   await p.waitForSelector('#fit[data-ready="yes"]');
   assert.deepEqual(errors,[]);
   await p.locator('#board').screenshot({path:path.join(where,'field-'+width+'.png')});
   await p.locator('#sorted').click();
   await p.locator('#fit').screenshot({path:path.join(where,'trim-'+width+'.png')});
   const counts=await p.evaluate(()=>{
    const d=window.TimingEvidence,el=k=>document.getElementById(k);
    const update=(k,v,cmd='change')=>{el(k).value=v;el(k).dispatchEvent(new Event(cmd))};
    const ok=(v,k)=>{if(!v)throw Error(k)};
    let paths=0,cells=0,settings=0,bands=0;
    for(const [key,mat] of Object.entries(d.matrices)){
     update('scene',key);
     for(const net of d.ports){
      update('node',net);
      ok(el('reading').textContent.includes(net),'Net');
      ok(el('window').querySelectorAll('.selected').length===1,'Highlight');
      ok(el('window').querySelector('.selected').getAttribute('d')===d.plot.paths[net],'Path');
      const rows=Array.from(el('mutual').rows);
      ok(rows.length===8,'Coupling count');
      let sum=0;
      for(const p of mat){
        if(!p.slice(0,2).includes(net))continue;
        const source=p[0]===net?p[1]:p[0],r=rows.find(q=>q.cells[0].textContent===source);
        ok(!!r,'Pair');
        ok(r.cells[1].textContent===(p[2]<.000005?'<0.000005':p[2].toFixed(6)),'Value');
        cells++;sum+=p[2]
      }
      ok(el('total').textContent===sum.toFixed(4)+' pF','Total');
      paths++
     }
     for(const [i,row]of d.table.entries()){
      update('load-fit',i);
      const margin=Math.min(...row.screen.filter(x=>x.model===key).map(x=>x.margin_V));
      ok(el('screen-v').textContent.includes((1000*margin).toFixed(1)+' mV'),'Margin');
      for(const item of d.stock){
       update('vendor',item.code);
       ok(el('stock').querySelector('a').href===item.link,'Supplier');
       ok(el('pair-note').textContent.includes((row.banks_pF[1]-item.nominal_pF).toFixed(3)),'Pair total');
       if(i===0&&key==='center')ok(!el('stock').textContent.includes('undefined'),'Seller');
       settings++
      }
      update('vendor',row.nominal_choice);
      el('sorted').click();
      for(const [j,tag]of ['f','g'].entries()){
        const value=row.banks_pF[j]-Number(el('fixed-'+tag).value);
        for(const u of [0,.20,.39,.4,.61]){
          update('uncertainty',u,'input');
          for(const x of [-.51,-.25,-.20,0,.15,.30,.8]){
            update('trim-'+tag,value+x,'input');
            const expect=(Math.abs(x)+u<=.0005*row.goal_pF[j]+1e-10)?'yes':'no';
            ok(el('result-'+tag).dataset.fit===expect,'Band');
            bands++
          }
        }
        update('trim-'+tag,'','input');
        ok(el('result-'+tag).dataset.fit==='unknown','Empty input');
        update('trim-'+tag,value,'input')
      }
      el('example').click();
      ok(el('fixed-g').value==='736'&&el('trim-g').value==='47','Reset');
      ok(document.documentElement.scrollWidth<=innerWidth+1,'Width')
     }
    }
    return [paths,cells,settings,bands]
   });
   assert.deepEqual(counts,[15,120,675,3150]);
   assert.deepEqual(errors,[]);
   assert.equal(await p.locator('.katex-error').count(),0);
   for(const f of await p.locator('a[href]').evaluateAll(a=>a.map(x=>x.href))){
     if(f.startsWith('file:'))assert(fs.existsSync(new URL(f)),f)
   }
   console.log('timing_test.cjs',width,counts);
   await p.close()
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
