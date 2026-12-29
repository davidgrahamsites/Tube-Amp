/* Verify the selectors against the plotted fields without a web server or hardware. */
const {createRequire}=require('node:module');
const {pathToFileURL} = require('node:url');
const path=require('node:path');
const assert=require('node:assert/strict');
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS||path.resolve(__dirname,'../../../../docs/engineering-reader/tools/package.json'))('playwright');
const dir=path.resolve(process.argv[2]||path.join(__dirname,'..'));
(async()=>{
  const b=await chromium.launch({executablePath:process.env.RENEGADE_CHROME,headless:true,timeout:120000,args:['--disable-extensions','--disable-sync','--disable-background-networking']});
  try{
    const page=await b.newPage({offline:true});
    const faults=[];
    page.on('pageerror',e=>faults.push(e.message));
    for(const width of [1210,390]){
      await page.setViewportSize({width,height:970});
      await page.goto(pathToFileURL(path.join(dir,'plug-heat.html')).href,{waitUntil:'load',timeout:120000});
      await page.evaluate(()=>document.fonts.ready);
      const plots=page.locator('#plates canvas');
      assert.equal(await plots.count(),3);
      const temperatures=page.locator('.temperature');
      assert.deepEqual(await temperatures.allTextContents(),['100.77 °C','105.73 °C','95.62 °C']);
      if(process.argv[3])await page.locator('.plug').screenshot({path:path.join(process.argv[3],'power-'+width+'.png')});
      const stats=await page.evaluate(()=>{
        const $=id=>document.getElementById(id);
        const change=(id,v)=>{const el=$(id);el.value=v;el.dispatchEvent(new Event('change'))};
        const heat=()=>[...document.querySelectorAll('.temperature')].map(x=>x.textContent);
        let total=0,bad=0;
        for(const [j,q] of window.plugFields.cases.entries()){
          change('condition',j);
          for(const side of ['front','back']){
            change('face',side);
            for(const ref of ['D5','C30','J1109','peak']){
              change('follow',ref);
              const read=heat();
              q.layouts.forEach((r,i)=>{
                const target=ref==='peak'?r.fields[side].peak:r.land[ref];
                if(read[i]!==target.toFixed(2)+' °C')bad++;
                total++
              });
            }
          }
        }
        return {total,bad,n:$('follow').options.length};
      });
      assert.deepEqual(stats,{total:192,bad:0,n:14});
      await page.selectOption('#condition','0');
      await page.selectOption('#face','front');
      await page.locator('#boxes').uncheck();
      await plots.first().click({position:{x:42,y:40}});
      assert.equal(await page.locator('#follow').inputValue(),'point');
      const before=await page.locator('#reading').innerText();
      await plots.first().press('ArrowRight');
      const after=await page.locator('#reading').innerText();
      assert(after!==before && after.includes('Cell center'));
      assert(!/undefined|NaN/.test(await page.locator('.plug').innerText()));
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
      assert.deepEqual(faults,[]);
      console.log('plug_test.cjs',width,stats.total,'readings, pointer and keyboard passed');
    }
  }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
