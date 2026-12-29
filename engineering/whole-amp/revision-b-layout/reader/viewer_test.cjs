const {createRequire}=require('node:module');
const {pathToFileURL} = require('node:url');
const path=require('node:path');
const assert=require('node:assert/strict');
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS||path.resolve(__dirname,'../../../../docs/engineering-reader/tools/package.json'))('playwright');
const dir=path.resolve(process.argv[2]||path.join(__dirname,'..')),s=process.argv[3]||'flow',thermal=s==='flow';
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.RENEGADE_CHROME,timeout:240000,headless:true,args:['--disable-extensions','--disable-background-networking','--disable-sync']});
 try{
  const p=await browser.newPage({offline:true});
  p.setDefaultTimeout(210000);
  const errors=[];p.on('pageerror',e=>{console.log(e.stack);errors.push(String(e))});
  for(let width of [1270,390]){
    await p.setViewportSize({width,height:980});
    await p.goto(pathToFileURL(path.join(dir,s+'.html')).href,{waitUntil:'load',timeout:240000});
    await p.evaluate(()=>document.fonts.ready);
    const ui=k=>p.locator('#'+k),text=async()=>ui('readout').textContent();
    const check=async()=>{
     assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth+1),false);
     assert.deepEqual(errors,[]);
     assert.equal(await p.locator('.katex-error').count(),0);
    };
    await check();
    if(process.argv[4])await ui('inspection').screenshot({path:path.join(process.argv[4],s+'-'+width+'.png'),timeout:210000});
    assert((await text()).includes('PowerControl_B'));
    for(let [tag,nets,parts] of [['main',88,138],['reverb',57,94],['power',115,212]]){
      await p.locator('[data-tag="'+tag+'"]').click();
      assert.equal(await ui('all-nets').locator('button').count(),nets);
      assert.equal(await ui('all-parts').locator('button').count(),parts);
      await ui('layer').selectOption("1");
      assert.equal((await ui('legend').textContent()).includes('In1.Cu'),true);
    }
    await ui('layer').selectOption("-1");
    await check();
    await p.locator('[data-jump="D201"]').click();
    assert.match(await text(),/STPST10/);
    await ui('readout').locator('[data-net="BRIDGE_POS"]').first().click();
    assert.match(await text(),/D201\.2/);
    assert.match(await text(),/JC021\.3/);
    await ui('find').fill('JR3');
    await ui('find').press('Enter');
    assert.match(await text(),/PICKUP_REF/);
    await p.locator('[data-action="clear"]').click();
    assert.match(await text(),/Reverb_B/);
    await ui('find').fill('R803');
    await ui('suggest').locator('button').first().click();
    assert.match(await text(),/SQP10/);
    if(thermal){
      assert(await ui('zones').isDisabled());
      await ui('mode').selectOption('plain');
      assert(await ui('zones').isEnabled())
    }
    for(let test of ['labels','traces','zones']){
      await ui(test).click();await ui(test).click();
    }
    await p.locator('[data-action="fit"]').click();
    await ui('circuit').focus();
    await ui('circuit').press('+');
    await ui('circuit').press('ArrowLeft');
    await ui('circuit').press('0');
    if(thermal){
      await ui('mode').selectOption('steady');
      await checkHeat(p,width)
    }
    await check();
    console.log(s,width,'3 boards 444 footprints 260 nets, local search and link navigation checked')
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});

async function checkHeat(p,width){
  const change=async (key,val)=>p.locator('#'+key).selectOption(val);
  const val=async key=>p.locator('#'+key).inputValue();
  const read=async key=>p.locator('#'+key).innerText();
  const flip=async b=>p.locator('[data-tag="'+b+'"]').click();
  const count=await p.locator('#heat-case option').count();
  assert(count>=3);
  assert.equal(await p.locator('#heat-part option').count(),430);
  assert.match(await read('thermal-balance'),/Heat rejected/);
  assert.equal(await p.locator('#section-rows tr').count(),50);
  assert.match(await read('section-count'),/50 of 50/);
  await p.fill('#section-search','R616');
  assert.equal(await p.locator('#section-rows tr:visible').count(),1);
  await change('section-sort','pad');
  await p.locator('#section-rows tr:visible td:first-child summary').click();
  await p.locator('td:first-child button[data-scan="R616"]').click();
  assert.match(await read('readout'),/560/);
  if(count>3)assert.match(await read('readout'),/What heats the pads/);
  await p.fill('#section-search','');
  await change('section-sort','watts');
  await flip('power');
  const result=await p.evaluate(()=>{
    const loads=Object.values(window.B1_HEAT.profiles);
    let grids=0,checks=0,areas=0;
    for(const row of loads){
      const out=Object.values(row.rejected).reduce((s,v)=>s+v,0);
      if(Math.abs(row.loss-out)>1.e-6||Object.keys(row.parts).length!==430)throw Error('Source or boundary mismatch');
      for(const [board,f] of Object.entries(row.flow)){
        if(f.w*f.h!==f.rows.length)throw Error('Arrow count');
        let sum=0;
        for(let [n,[a,b,d,r,t]] of f.rows.entries()){
          const west=n%f.w?f.rows[n-1][3]:0;
          const north=n>=f.w?f.rows[n-f.w][4]:0;
          sum+=d;
          if(Math.max(Math.abs(r+t-west-north-d),Math.abs(r+west-2*a),Math.abs(t+north-2*b))>5.e-9)throw Error('Heat arrow direction or conservation');
          areas++
        }
        if(Math.abs(sum)>1.e-6)throw Error('Net heat crossing');
        grids++
      }
      for(const cell of Object.values(row.maps)){
        const q=B1colors.temperatures(cell,row.mm,1,0);
        let m=-Infinity;
        for(const v of q.a)if(Number.isFinite(v))m=Math.max(m,v);
        if(Math.abs(m-q.peak)>.0055)throw Error('Surface temperature peak')
      }
    }
    for(const q of Object.values(window.B1_HEAT.influence.items)){
      for(const x of Object.values(q.maps)){
        const a=B1colors.temperatures(x,8,1,0).a;
        let peak=-1;
        for(const y of a)if(Number.isFinite(y))peak=Math.max(peak,y);
        if(Math.abs(peak-x.peak)>Math.max(.000011,x.quantum*.6+.00001))throw Error('Source map quantization');
      }
    }
    const atlas=window.boardReader.boards;
    for(const [tag,nets] of Object.entries(window.B1_LOSS.boards)){
      for(let row of Object.values(nets)){
        const drop=B1colors.trace(row,atlas[tag],-1,.7);
        if(Math.abs(drop.total-.49*.001*row.mohm)>Math.max(1.e-14,drop.total*1.e-6))throw Error('Path power');
        checks++
      }
    }
    return {grids,checks,areas}
  });
  assert.equal(result.checks,264);
  assert.equal(result.grids,3*count);
  await flip('main');
  await change('arrows','off');
  await change('heat-face','back');
  await change('heat-air','35');
  await change('heat-scale','compare');
  await change('heat-scale','local');
  assert.match(await read('heat-note'),/Shift all boundaries/);
  await change('heat-air','70');
  await change('arrows','on');
  const switchCase=async word=>change('heat-case',await p.evaluate(word=>[...document.getElementById('heat-case').options].find(q=>q.value.includes(word)).value,word));
  await switchCase('leads');
  await p.locator('[data-jump="R22"]').click();
  assert.match(await read('readout'),/Body|body/);
  await p.locator('[data-inject="R22"]').click();
  assert.equal(await val('mode'),'single');
  await p.locator('#heat-in').fill('200');
  await p.locator('#heat-in').press('Tab');
  assert.match(await read('heat-stats'),/200\.00 mW/);
  await flip('reverb');
  assert.equal(await val('heat-part'),'R22');
  await change('heat-part','U630');
  assert.match(await read('heat-stats'),/U630/);
  await change('mode','steady');
  assert.match(await read('heat-note'),/70 °C/);
  const option=key=>p.locator('#heat-case option[value="'+key+'"]').count();
  if(await option('spread_mixed-1-272')){
    await switchCase('spread_mixed');
    await flip('main');
    assert.match(await read('heat-note'),/R22 trial/);
    await p.locator('[data-jump="R22"]').click();
    assert.match(await read('readout'),/Additional DR_CF/);
    if(await option('spread_pair-1-272')){
      await switchCase('spread_pair');
      assert.match(await read('heat-note'),/R21 and R22/);
      await p.locator('#thermal-balance [data-seek="R21"]').first().evaluate(node=>node.click());
      assert.match(await read('readout'),/Additional B_PRE/);
    }
  }
  if(await option('target_mute_resistor-1-272')){
    await switchCase('mute_resistor');
    await flip('reverb');
    assert.match(await read('heat-note'),/R616/);
    await switchCase('mute_junction');
    assert.match(await read('heat-note'),/U12/);
  }
  await switchCase('fault-both');
  assert.match(await read('heat-note'),/Failure to interrupt/);
  await flip('power');
  await p.locator('#heat-peak').click();
  await change('mode','copper');
  for(const [b,n] of [['main',88],['reverb',57],['power',119]]){
    await flip(b);
    assert.equal(await p.locator('#heat-path option').count(),n);
    await change('layer','0');
    await p.locator('#probe-current').fill('0.715');await p.locator('#probe-current').press('Tab');
    assert.match(await read('heat-stats'),/All layers/);
    await change('layer','-1')
  }
  await change('mode','plain');
  assert.equal(await p.locator('#thermal-balance').isVisible(),false);
  await change('mode','steady');
  await switchCase('leads');
  await p.locator('#thermal-balance details').first().locator('summary').click();
  await p.locator('#thermal-balance details').nth(1).locator('summary').click();
  await p.locator('#thermal-balance [data-seek="U4"]').first().click();
  assert.match(await read('readout'),/U4/);
  console.log('thermal',width,result,'arrow, temperature, route, heat source, fault and control checks')
}
