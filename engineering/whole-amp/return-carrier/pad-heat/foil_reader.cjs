/* Use an isolated, offline Chromium headless shell. Never touch an installed browser. */
const {createRequire}=require('node:module');
const {pathToFileURL,fileURLToPath}=require('node:url');
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS)('playwright');
const docs=[require('./evidence/foil-35.json'),require('./evidence/foil-70.json')];
const shell=process.env.RENEGADE_HEADLESS_SHELL;
assert.equal(path.basename(shell),'chrome-headless-shell');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:shell,
   args:['--disable-background-networking','--disable-sync','--disable-extensions','--disable-gpu','--renderer-process-limit=1']});
 try{
  const page=await browser.newPage({offline:true});
  const errors=[];
  page.on('pageerror',e=>errors.push(String(e)));
  for(const width of [1210,390]){
   await page.setViewportSize({width,height:960});
   await page.goto(pathToFileURL(path.join(__dirname,'foil.html')).href);
   await page.evaluate(async()=>{
    for(const d of document.querySelectorAll('details'))d.open=true;
    await document.fonts.ready;
   });
   const r=await page.evaluate(()=>({
     width:document.documentElement.scrollWidth,errors:window.readerMathErrors,
     math:document.querySelectorAll('.katex').length,bad:document.querySelectorAll('.katex-error').length,
     wide:[...document.querySelectorAll('.katex-display>.katex')].filter(m=>m.scrollWidth>m.clientWidth+1).length,
     rows:[...document.querySelectorAll('tbody')].map(b=>[...b.rows].map(t=>[...t.cells].slice(1).map(c=>c.innerText))),
     links:[...document.querySelectorAll('a[href],img[src],link[href],script[src]')].map(x=>x.href||x.src),
     image:document.images[0].naturalWidth}));
   assert(r.width<=width+1);
   assert.deepEqual(r.errors,[]);
   assert.equal(r.wide+r.bad,0);
   assert(r.math>=7 && r.image>0);
   for(const href of r.links.filter(x=>x.startsWith('file:'))){
     const url=new URL(href),file=fileURLToPath(url);
     assert(fs.existsSync(file),href);
     if(url.hash&&file.endsWith('.html'))assert(fs.readFileSync(file,'utf8').includes('id="'+url.hash.slice(1)+'"'),href);
   }
   for(const [i,field]of ['local_K_W','in1_edge_W','back_edge_W','first_vias_W','deep_vias_W'].entries())
      assert.deepEqual(r.rows[0][i+3],docs.map(d=>d.results.nominal[field].toFixed(i===0?2:3)));
   for(const [i,k]of ['thin_barrels','thick_barrels','finished_hole','half_joint','center_only','no_power','smaller','larger','refined'].entries())
      assert.deepEqual(r.rows[1][i],docs.map(d=>d.results[k].local_K_W.toFixed(2)));
   console.log(width,'px,',r.math,'math items,',r.links.length,'references, 14 numerical rows');
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
