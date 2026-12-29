const assert=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs');
const {pathToFileURL}=require('node:url');
const {createRequire}=require('node:module');
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS||path.resolve(__dirname,'../../../../docs/engineering-reader/tools/package.json'))('playwright');
const estimate=require('./heater_calc.js');
const root=path.resolve(__dirname,'..');
const evidence=n=>JSON.parse(fs.readFileSync(path.join(root,'evidence',n+'.json'),'utf8'));
const wire=evidence('heater-wire'),cases=evidence('heater-profiles');
(async()=>{
 const b=await chromium.launch({headless:true,executablePath:process.env.RENEGADE_CHROME,timeout:180000,args:['--disable-extensions','--disable-sync','--disable-background-networking']});
 try{
  const page=await b.newPage({offline:true});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  for(const width of [1210,390]){
   await page.setViewportSize({width,height:900});
   await page.goto(pathToFileURL(path.join(root,'heater-heat.html')).href,{timeout:90000});
   await page.evaluate(()=>document.fonts.ready);
   const data=await page.evaluate(()=>window.heaterData);
   assert(data.profiles.length===cases.rows.length);
   assert.equal(await page.locator('#profiles tr').count(),cases.rows.length);
   for(const v of wire.cable){
    const q=estimate(data,v.length_m,v.area_mm2,v.surface,v.temperature_C,0);
    assert(Math.abs(q.copper-v.both_mohm)<1e-10);
    assert(Math.abs(q.spare-v.contact_budget_mohm)<1e-10);
    assert.equal(q.spare<0,v.exceeds_without_joints);
    const atBudget=estimate(data,v.length_m,v.area_mm2,v.surface,v.temperature_C,q.spare);
    if(q.spare>=0)assert(Math.abs(atBudget.margin-wire.low_margin_V*1000)<1e-8);
    else assert.equal(atBudget,null);
   }
   assert.equal(estimate(data,2.1,2.5,'coated',80,6),null);
   assert.equal(estimate(data,0.6,2.5,'coated',19,6),null);
   const read=async id=>page.locator('#'+id).innerText();
   assert.equal(await read('series'),'18.175 mΩ');
   assert.equal(await read('verdict'),'Wiring margin 1.825 mΩ');
   assert.deepEqual(await page.evaluate(()=>window.readerMathErrors),[]);
   assert((await page.evaluate(()=>document.documentElement.scrollWidth))<=width);
   if(process.argv[2])await page.locator('.instrument').screenshot({path:path.join(process.argv[2],'heater-'+width+'.png')});
   await page.locator('#joint').fill('0');
   await page.locator('#area').selectOption('1.5');
   assert((await read('verdict')).includes('Over the wiring limit by 0.317 mΩ'));
   await page.locator('#hot').fill('105');
   await page.locator('#joint').fill('10');
   assert((await read('warning')).includes('misses'));
   await page.locator('#hot').fill('');
   assert(await page.locator('#pair-values').isHidden());
   await page.locator('#hot').fill('80');
   await page.locator('#finish').selectOption('plain');
   await page.locator('#distance').fill('0.25');
   assert.equal(await read('series'),'18.218 mΩ');
   console.log('heater_test.cjs',width,wire.cable.length,'cables',cases.rows.length,'profiles');
  }
  assert.deepEqual(errors,[]);
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
