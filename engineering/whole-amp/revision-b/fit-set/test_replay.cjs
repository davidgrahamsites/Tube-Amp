/* Exercise the complete selector grid against the independent Python totals. */
const fs=require('node:fs'), path=require('node:path'), assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const {chromium}=require('node:module').createRequire(process.env.RENEGADE_READER_DEPS)('playwright');
(async()=>{
 const report=JSON.parse(fs.readFileSync(path.join(__dirname,'evidence/response.json'),'utf8'));
 const b=await chromium.launch({headless:true,executablePath:process.env.RENEGADE_CHROME,args:['--disable-background-networking','--disable-sync','--disable-extensions']});
 try{
 const p=await b.newPage({offline:true}),errors=[];
 p.on('pageerror',e=>errors.push(String(e)));
 for(const width of [1210,390]){
   await p.setViewportSize({width,height:920});
   await p.goto(pathToFileURL(path.resolve(__dirname,'../revised-filter.html')).href);
   const v=await p.evaluate(()=>{
     const el=id=>document.getElementById(id), event=()=>el('extra').dispatchEvent(new Event('change'));
     const size=['specimen','supply','clamp','extra'].map(id=>el(id).options.length);
     const r={size,n:0,head:Infinity,errors:0,summary:{},base:{},peaks:{}};
     for(const control of el('clamp').options){
       const k=el('clamp').value=control.value;
       for(const mode of ['right_off','right_on'])r.summary[mode+'/'+k]={};
       for(const extra of el('extra').options){
         const inc=el('extra').value=extra.value;
         for(const q of el('supply').options){
           el('supply').value=q.value;
           for(const a of el('specimen').options){
             el('specimen').value=a.value;
             event();
             const state=el('state').dataset.test==='true'?'right_on':'right_off';
             const rows=[...el('matches').rows],z=r.summary[state+'/'+k];
             if(rows.length!==3||/NaN|undefined/.test(el('replay').textContent))r.errors++;
             z[inc]??=0;
             let peak=0;
             for(const row of rows){
               const amps=+row.dataset.amps,m=+row.dataset.margin;
               if(!Number.isFinite(m+amps)||row.cells[4].textContent!==(amps*1000).toFixed(3))r.errors++;
               if(row.cells[5].classList.contains('fit'))z[inc]++;
               r.head=Math.min(r.head,m);
               peak=Math.max(peak,amps)
             }
             if(el('draw').textContent!==(peak*1000).toFixed(3)+' mA')r.errors++;
             r.n++
           }
         }
       }
       for(const [id,m]of [['highest','right_off'],['stress','right_on']]){
         el(id).click();
         r.peaks[m+'/'+k]=Math.max(...[...el('matches').rows].map(row=>+row.dataset.amps))
       }
     }
     el('least').click();
     r.least=Math.min(...[...el('matches').rows].map(row=>+row.dataset.margin));
     el('extra').value='30';el('clamp').value='fault';el('highest').click();
     r.scroll=document.documentElement.scrollWidth;
     return r
   });
   assert.deepEqual(v.size,[54,12,4,4]);
   assert.equal(v.errors,0);assert.equal(v.n,10368);
   assert.equal(v.head,report.voltage.minimum.value);
   assert.equal(v.least,v.head);
   for(const [key,z]of Object.entries(v.summary)){
     const [m,k]=key.split('/'),x=report[m].summary[k];
     assert.deepEqual(z,x.within);
     assert(Math.abs(v.peaks[key]-x.peak_A)<1.e-12)
   }
   assert(v.scroll<=width+1);
   assert.match(await p.textContent('#balance'),/4\.311 mA/);
   if(process.argv[2])await p.locator('#replay').screenshot({path:path.join(process.argv[2],'review-fit-'+width+'.png')});
   console.log('test_replay.cjs',width,v.n,v.errors)
 }
 assert.deepEqual(errors,[])
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
