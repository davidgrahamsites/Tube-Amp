/* Exercise the local reader offline. Verify the 22 pairs against the independent JSON record. */
const {createRequire}=require('node:module');
const assert=require('node:assert/strict');
const path=require('node:path');
const {pathToFileURL,fileURLToPath}=require('node:url');
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS)('playwright');
const {boards}=require('./evidence/comparison.json');
const target=pathToFileURL(path.join(__dirname, 'index.html')).href;

(async()=>{
  const browser=await chromium.launch({headless:true,executablePath:process.env.RENEGADE_CHROME,
    timeout:120000,args:['--disable-background-networking','--disable-sync','--disable-extensions']});
  try {
    const page=await browser.newPage({offline:true});
    const errors=[];
    page.on('pageerror',error=>errors.push(error.message));
    page.setDefaultTimeout(90000);
    for (const width of [1210,390]){
      await page.setViewportSize({width,height:970});
      await page.goto(target,{waitUntil:'load'});
      await page.evaluate(()=>document.fonts.ready);
      await page.locator('details > summary').click();
      const start=await page.evaluate(()=>({math:document.querySelectorAll('.katex').length,
        failures:window.readerMathErrors, images:[...document.images].map(el=>el.complete&&el.naturalWidth>0)}));
      assert.equal(start.math,documentMath());
      assert.deepEqual(start.failures,[]);
      const over=await page.evaluate(()=>[...document.querySelectorAll('.katex-display,.katex-display > .katex')]
        .filter(n=>n.scrollWidth>n.clientWidth+1).map(n=>[n.scrollWidth,n.clientWidth,n.innerText.slice(0,42)]));
      assert.deepEqual(over,[]);
      assert.deepEqual(start.images,[true,true,true,true]);
      const links=await page.evaluate(()=>[...document.querySelectorAll('a[href],script[src],img[src],link[href]')].map(t=>t.href||t.src));
      for(const link of links.filter(q=>q.startsWith('file:'))){
        const url=new URL(link),file=fileURLToPath(url);
        assert(require('node:fs').existsSync(file),file);
        if(url.hash&&file.endsWith('.html')){
          assert(require('node:fs').readFileSync(file,'utf8').includes('id="'+decodeURIComponent(url.hash.slice(1))+'"'),link);
        }
      }
      if (process.argv.includes('--inspect')) {
        for(const [name,selector] of [['cuts','#inspector'],['art','main > .figure-grid:not(#switch-view)'],['switch','#switch-view'],['timing','details']]){
          await page.locator(selector).screenshot({path:path.join(__dirname,'.inspect-'+name+'-'+width+'.png')});
        }
      }
      let count=0;
      for(const [key,record] of Object.entries(boards)){
        await page.selectOption('#board',key);
        assert.equal(await page.locator('#pair option').count(),record.trials.length);
        for(const [i,p] of record.trials.entries()){
          await page.selectOption('#pair',String(i));
          const read=await page.evaluate(()=>{
            const pick=id=>document.getElementById(id).textContent;
            const outer=document.getElementById('inspector');
            return {layers:[...document.querySelectorAll('li.gone span:first-child')].map(e=>e.textContent),
              width:document.documentElement.scrollWidth,extra:pick('extra'),hit:pick('hits'),gone:pick('lost'),
              wide:outer.scrollWidth-outer.clientWidth,move:pick('move'),example:pick('example')};
          });
          assert(read.width<=width+1 && read.wide<=1, JSON.stringify(read));
          assert.deepEqual(read.layers,p.remove);
          assert.equal(+read.extra,p.no_layer-p.overlap);
          assert.equal(read.hit,p.overlap+' segments · '+p.shorted_nets.length+' nets');
          assert.equal(read.gone,Object.entries(p.plane_losses).map(([a,b])=>b+' on '+a).join(' and ')||'None');
          assert(read.move.startsWith(p.count+' segments · '+p.nets.length+' nets'));
          assert(read.example.includes(p.examples[0]?.net||'No single-segment'));
          count++;
        }
      }
      assert.equal(count,22);
      assert.deepEqual(errors,[]);
      console.log('reader_check.cjs',width,'px',count,'pairs',start.math,'math items',start.images.length,'drawings',links.length,'references');
    }
  } finally { await browser.close() }
})().catch(error=>{console.error(error);process.exitCode=1});

function documentMath(){
  const doc=require('node:fs').readFileSync(path.join(__dirname,'index.html'),'utf8');
  return doc.split('\\[').length+doc.split('\\(').length-2;
}
