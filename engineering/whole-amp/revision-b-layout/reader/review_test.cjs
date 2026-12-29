/* Use the offline viewer to check every face, load, component and arrow direction. */
const {createRequire}=require('node:module');
const {pathToFileURL}=require('node:url');
const path=require('node:path');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS)('playwright');
const where=path.resolve(process.argv[2]);
const trial=process.argv[3]==='discharge';
const input=path.resolve(__dirname,trial?'../discharge-heat.html':'../review-heat.html');
const tag=trial?'discharge-':'';
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.RENEGADE_CHROME,headless:true,timeout:120000,
      args:['--disable-background-networking','--disable-extensions','--disable-sync']});
  try{
    for(const width of [1210,390]){
      const page=await browser.newPage({viewport:{width,height:1030},deviceScaleFactor:1});
      const errors=[];
      page.on('pageerror',e=>errors.push(e.message));
      await page.route(/^https?:/,r=>r.abort());
      if(trial)await require("./discharge_test.cjs").remember(page);
      await page.goto(pathToFileURL(input).href,{waitUntil:'load',timeout:120000});
      const ready=(b,v,s)=>page.waitForFunction(w=>document.querySelector('#review').dataset.ready===w,b+'/'+v+'/'+s);
      await ready(trial?'power':'main','325-drive-64','front');
      assert.equal(await page.locator('.katex-error').count(),0);
      await page.locator('#review').screenshot({path:path.join(where,tag+'board-heat-'+width+'.png')});
      let count=0,parts=0;
      const loads=await page.locator('#load option').evaluateAll(x=>x.map(o=>o.value));
      for(const board of ['main','power','reverb']){
        await page.selectOption('#board',board);
        for(const load of loads)for(const side of ['front','back']){
          await page.selectOption('#load',load);
          await page.selectOption('#face',side);
          await ready(board,load,side);
          assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),true);
          const result=await page.evaluate(({board,load,side})=>{
            const d=window.reviewSet, el=k=>document.getElementById(k);
            if(d.partial||d.release||d.hardware_verified)throw Error('Invalid state');
            const max=board==='power'?130:106;
            if(!document.querySelector('.graduations span:last-child').textContent.startsWith(String(max)))throw Error('Scale');
            if(d.records.length!==(d.startBoard==='power'?48:4*(Object.keys(d.signals).length+2)))throw Error('Missing case');
            const b=d.boards[board],parts=Object.keys(b.parts);
            if(parts.length!==el('ref').options.length)throw Error('Lost component');
            for(const m of ['target','shielded']){
              const r=d.records.find(x=>x.fields&&x.signal===load&&x.mode===m), field=r.fields[board][side];
              const q=d.loss[load],current=q[el('ref').value];
              if(!current||Object.keys(q).length!==432||parts.some(k=>!q[k]))throw Error('Part source');
              if(Object.values(q).filter(i=>i.type==='open').length!==53)throw Error('Open count');
              if(r.speaker.fundamental_W!==r.output||Math.abs(r.speaker.resistor_W-8*r.speaker.rms_A**2)>1e-8)throw Error('Speaker');
              const total=el('loadnote');
              if(total.dataset.high!==String(r.speaker.resistor_W>26))throw Error('Load warning');
              if(r.speaker.resistor_W>.001&&!total.textContent.includes(r.speaker.resistor_W.toFixed(2)))throw Error('Load power');
              const saved=el('ref').value;
              el('largest').click();
              const top=Math.max(...parts.map(k=>q[k].W??-1));
              if(q[el('ref').value].W!==top||!el('source-note').textContent)throw Error('Highest loss');
              const opens=parts.filter(k=>q[k].type==='open');
              if(Boolean(opens.length)===el('next-open').disabled)throw Error('Incorrect next state');
              if(opens.length){
                el('next-open').click();
                if(!opens.includes(el('ref').value)||el('source-loss').textContent!=='Open')throw Error('Unknown part');
              }
              el('ref').value=saved;el('ref').dispatchEvent(new Event('change'));
              if(el('source-kind').dataset.kind!==current.type||el('source-note').textContent!==current.note)throw Error('Wrong note');
              if(field.peak>max)throw Error('Color scale clipped peak');
              if(!el(m+'-peak').textContent.includes(field.peak.toFixed(2)))throw Error('Face peak');
              if(!el(m+'-file').href.endsWith(r.link||r.file))throw Error('File does not match');
              if(el('layers').rows.length!==r.boards[board].layers.length)throw Error('Layer count');
              const map=el(m+'-map'),ctx=map.getContext('2d');
              if(ctx.getImageData(0,0,map.width,map.height).data.every(q=>q===0))throw Error('Empty canvas');
              el(m+'-hot').click();
              if(!el('probe').textContent.includes(field.peak.toFixed(2)))throw Error('Peak locator');
              if(!el(m+'-vector').textContent.includes('mW'))throw Error('Tile vector');
              if(!parts.every(k=>Number.isFinite(r.lands[k].peak_C)))throw Error('Missing pad field');
            }
            return parts.length;
          },{board,load,side});
          if(trial)await require('./discharge_test.cjs').compare(page);
          count++;
          if(side==='front'&&load===loads[0])parts+=result;
        }
        await page.selectOption('#ref',board==='main'?'C14':board==='power'?'U4':'K3');
        await page.locator('#zoom').check();
        await page.locator('#parts').check();
        await page.locator('#home').click();
        const map=page.locator('#target-map');
        await map.click({position:{x:106,y:89}});
        const prior=await page.locator('#probe').innerText();
        await map.press('ArrowRight');
        assert.notEqual(await page.locator('#probe').innerText(),prior);
        await page.locator('#arrows').uncheck();
        await page.locator('#arrows').check();
        await page.locator('#home').click();
        if(board==='main')await page.locator('#review').screenshot({path:path.join(where,tag+'board-part-'+width+'.png')});
        await page.locator('#zoom').uncheck();
        await page.locator('#parts').uncheck();
      }
      if(trial)await require('./discharge_test.cjs').jump(page,ready);
      assert.equal(parts,432);assert.equal(count,6*loads.length);
      assert.deepEqual(errors,[]);
      const countLinks=await page.locator('a[href]').evaluateAll(list=>list.map(a=>a.href));
      for(const url of countLinks)if(url.startsWith('file:'))assert(fs.existsSync(new URL(url)),url);
      console.log('review_test.cjs',width,count,'front/back pairs',parts,'part selectors',countLinks.length,'links');
      await page.close()
    }
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
