/* Exercise the plate selector under the desktop and phone reader widths. */
const {createRequire}=require('node:module');
const {pathToFileURL,fileURLToPath}=require('node:url');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS)('playwright');
const {bridges}=require('./evidence/result.json');
const {trials}=require('./evidence/passive.json');
const source=path.join(__dirname,'index.html');

(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.RENEGADE_CHROME,timeout:120000,
     args:['--disable-background-networking','--disable-sync','--disable-extensions']});
 try{
  const page=await browser.newPage({offline:true});
  page.setDefaultTimeout(90000);
  const errors=[];
  page.on('pageerror',err=>errors.push(err.message));
  for(const width of [1210,390]){
   await page.setViewportSize({width,height:970});
   await page.goto(pathToFileURL(source).href,{waitUntil:'load'});
   await page.evaluate(()=>{for(const e of document.querySelectorAll('details'))e.open=true});
   await page.evaluate(()=>document.fonts.ready);
   const info=await page.evaluate(()=>({
     links:[...document.querySelectorAll('a[href],img[src],script[src],link[href]')].map(e=>e.href||e.src),
     errors:window.readerMathErrors,math:document.querySelectorAll('.katex').length,
     overflow:[...document.querySelectorAll('.katex-display,.katex-display>.katex')]
       .filter(t=>t.scrollWidth>t.clientWidth+1).map(t=>[t.scrollWidth,t.clientWidth,t.innerText.slice(0,54)])}));
   assert.deepEqual(info.errors,[]);
   assert.deepEqual(info.overflow,[]);
   assert(info.math>=10);
   for(const link of info.links.filter(q=>q.startsWith('file:'))){
     const url=new URL(link),file=fileURLToPath(url);
     assert(fs.existsSync(file),file);
     if(url.hash&&file.endsWith('.html'))assert(fs.readFileSync(file,'utf8').includes('id="'+url.hash.slice(1)+'"'),link);
   }
   if(process.argv.includes('--inspect'))await page.locator('#study').screenshot({path:path.join(__dirname,'.trial-'+width+'.png')});
   let checked=0;
   for(const [group,study] of Object.entries(bridges)){
     await page.selectOption('#plate',group);
     for(const t of ['120','220']){
       await page.selectOption('#tap',t);
       for(const [h,test] of Object.entries(study.models.at(-1).models)){
         await page.selectOption('#transfer',h);
         const state=await page.evaluate(async()=>{
           const el=id=>document.getElementById(id);
           await el('size').decode();
           return {src:el('size').src,peak:el('peak').textContent,head:el('faults').textContent,
             links:el('terms').textContent,width:document.documentElement.scrollWidth,
             over:el('study').scrollWidth-el('study').clientWidth,
             values:[...document.querySelectorAll('#bars strong')].map(u=>u.innerText)};
         });
         const expected=test.taps[t];
         assert(state.src.endsWith('/'+group+'.svg'));
         assert(state.width<=width+1&&state.over<=1,JSON.stringify(state));
         assert.equal(state.peak,expected.hot+' at '+expected.peak_C.toFixed(2)+' °C');
         assert.equal(state.head,expected.over+' of '+expected.n+' cases above 97 °C');
         assert.equal(state.links,test.pair_K_W.map(r=>r.toFixed(3)).join(' / ')+' K/W');
         assert.deepEqual(state.values,Object.values(expected.row_C).map(x=>x.toFixed(2)+' °C'));
         checked++;
       }
     }
   }
   assert.equal(checked,26);
   console.log('reader_check.cjs',width,'px',checked,'combinations',info.math,'math items',info.links.length,'references');
   await page.goto(pathToFileURL(path.join(__dirname,'passive.html')).href,{waitUntil:'load'});
   await page.evaluate(()=>document.fonts.ready);
   const check=await page.evaluate(()=>({
     width:document.documentElement.scrollWidth,
     math:document.querySelectorAll('.katex').length,errors:window.readerMathErrors,
     wide:[...document.querySelectorAll('.katex-display,.katex-display>.katex')]
       .filter(t=>t.scrollWidth>t.clientWidth+1).map(t=>t.innerText.slice(0,54)),
     links:[...document.querySelectorAll('a[href],img[src],script[src],link[href]')].map(e=>e.href||e.src),
     table:[...document.querySelectorAll('table:nth-of-type(2) tbody tr')]
       .map(r=>[...r.cells].slice(1).map(c=>c.innerText))}));
   assert.deepEqual(check.errors,[]);
   assert.deepEqual(check.wide,[]);
   assert(check.width<=width+1 && check.math>=10);
   const percent=r=>r===null?'Above 100%':(Math.ceil(r*1e4)/100).toFixed(2)+'%';
   const tags=['low','central','high','resistive','partial','sheltered','poor_tab'];
   assert.deepEqual(check.table,tags.map(k=>{
     const result=trials[k].fine,t=result.points[2].taps['120'];
     return [t.peak_C.toFixed(2)+' °C',String(t.over),percent(result.minimum_for_97),percent(result.minimum_for_primary)];
   }));
   for(const link of check.links.filter(q=>q.startsWith('file:'))){
     const url=new URL(link),file=fileURLToPath(url);
     assert(fs.existsSync(file),file);
     if(url.hash&&file.endsWith('.html'))assert(fs.readFileSync(file,'utf8').includes('id="'+url.hash.slice(1)+'"'),link);
   }
   console.log('passive.html',width,'px',check.table.length,'thermal rows',check.math,'math items',check.links.length,'references');
   assert.deepEqual(errors,[]);
  }
 } finally {await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1})
