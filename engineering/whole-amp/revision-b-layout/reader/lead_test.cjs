/* Check every pair of lead settings without a network. */
const {createRequire}=require('node:module');
const {pathToFileURL}=require('node:url');
const path=require('node:path');
const assert=require('node:assert/strict');
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS)('playwright');
const where=path.resolve(process.argv[2]);
const input=path.resolve(__dirname,'../lead-heat.html');
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.RENEGADE_CHROME,headless:true,timeout:120000,
      args:['--disable-background-networking','--disable-extensions','--disable-sync']});
  try{
    for(const width of [1210,390]){
      const page=await browser.newPage({viewport:{width,height:1030},deviceScaleFactor:1,offline:true});
      const errors=[];
      page.on('pageerror',e=>errors.push(e.message));
      await page.goto(pathToFileURL(input).href,{waitUntil:'load',timeout:120000});
      await page.evaluate(()=>document.fonts.ready);
      assert.equal(await page.locator('.katex-error').count(),0);
      await page.locator('#lead-view').screenshot({path:path.join(where,'leads-'+width+'.png')});
      const count=await page.evaluate(()=>{
        const get=id=>document.getElementById(id),d=window.driveLeads;
        const modes=['target','shielded'];
        if(d.release||d.installed||d.models.length!==5)throw Error('Scope');
        let n=0;
        for(const h of [.5,1]){
          get('size').value=h;
          const tables=modes.map(k=>d.models.find(r=>r.mode===k&&r.h===h));
          for(const [i,q]of tables[0].table.entries()){
            ['conduct','gauge','lift','contact'].forEach((name,j)=>get(name).value=q.k[j]);
            const j=i%4;
            get('subject').value=d.names[j];
            get('subject').dispatchEvent(new Event('change'));
            if(get('lead-view').dataset.state!==[h,d.names[j],...q.k].join('/'))throw Error('Settings');
            const rows=get('lead-table').rows;
            if(rows.length!==4||get('plot-data').rows.length!==5)throw Error('Table size');
            if(get('lead-plot').querySelectorAll('polyline').length!==2)throw Error('Plot');
            for(const [k,name]of modes.entries()){
              const c=tables[k].table[i];
              if(get(name+'-body').textContent!==c.body[j].toFixed(2)+' °C')throw Error('Body selection');
              if(!get(name+'-file').href.endsWith(tables[k].file))throw Error('Data source');
              for(let y=0;y<4;y++){
                if(rows[y].cells[k+1].textContent!==c.body[y].toFixed(2))throw Error('Table body');
                const f=1000*(c.lead[2*y]+c.lead[2*y+1]);
                if(rows[y].cells[k+3].textContent!==f.toFixed(1))throw Error('Lead transfer')
              }
              n++
            }
          }
        }
        return n
      });
      assert.equal(count,540);
      await page.selectOption('#size','0.5');await page.selectOption('#subject','R145');
      for(const [id,v]of [['weak','231.94 °C'],['strong','98.73 °C'],['base','132.73 °C']]){
        await page.click('#'+id);
        assert.equal(await page.locator('#shielded-body').textContent(),v)
      }
      await page.locator('#lead-view summary').click();
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),true);
      assert.deepEqual(errors,[]);
      console.log('lead_test.cjs',width,count,'conditions',count*4,'temperatures');
      await page.close()
    }
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
