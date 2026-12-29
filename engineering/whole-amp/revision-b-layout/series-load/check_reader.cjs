// Validate the eleven case choices, four comparison resistances and reset in an offline reader.
const {createRequire}=require('node:module');
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS)('playwright');
const path=require('node:path');
const fs=require('node:fs');
const assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const record=JSON.parse(fs.readFileSync(path.join(__dirname,'evidence','controls.json'),'utf8'));
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.RENEGADE_CHROME,timeout:150000,
     args:['--disable-background-networking','--disable-sync','--disable-extensions']});
 try{
  const page=await browser.newPage({offline:true});page.setDefaultTimeout(120000);
  const errors=[];page.on('pageerror',err=>errors.push(String(err)));
  await page.goto(pathToFileURL(path.join(__dirname,'index.html')).href);
  await page.evaluate(()=>document.fonts.ready);
  let count=0;
  for(const width of [1250]){
   await page.setViewportSize({width,height:940});
   const status=await page.evaluate(()=>[document.documentElement.scrollWidth,document.querySelectorAll('.katex').length,window.readerMathErrors,document.querySelectorAll('.katex-error').length]);
   assert(status[0]<=width+1,JSON.stringify(status));assert(status[1]>=5);assert.deepEqual(status[2],[]);assert.equal(status[3],0);
   const scans=await page.evaluate(()=>{
    const get=id=>document.getElementById(id);
    const text=id=>get(id).textContent;
    const controls=get('extra'),res=get('joint');
    let attempts=[];
    for(let i=0;i<controls.options.length;i++){
     controls.selectedIndex=i;controls.dispatchEvent(new Event('change'));
     for(const val of [0,10,50,60]){
      res.value=String(val);res.dispatchEvent(new Event('input'));
      attempts.push([Number(controls.value),val,text('original'),text('wider'),text('volts'),get('sourceResult').classList.contains('low'),text('fixed')]);
     }
    }
    get('reset').click();
    return {attempts,base:[controls.value,res.value],loaded:document.documentElement.innerText.includes('undefined')};
   });
   assert.equal(scans.attempts.length,44);assert.deepEqual(scans.base,['36','10']);assert(!scans.loaded);
   for(const [ma,r,a,b,v,bad,d]of scans.attempts){
    const p=record.rows.find(row=>row.ma===ma);assert(p);
    assert.equal(v,p.raw.toFixed(6)+' V');assert.equal(bad,!p.usable);
    for(const [sign,read] of [['original',a],['wider',b]]){
     const q=p[sign];
     const m=r===50?q.joint.drop_V*1000:r===10?q.normal.drop_V*1000:q.drop_V*1000+r*(p.ip+p.ip+p.im);
     assert.equal(read,m.toFixed(3)+' mV');
    }
    const x=(p.ip*p.ip+p.im*p.im+(p.ip+p.im)**2)*r;
    assert(d.includes(x.toFixed(3)+' mW'));
    count++;
   }
   if(process.env.RENEGADE_METER_IMAGES)await page.locator('#meter').screenshot({path:path.join(process.env.RENEGADE_METER_IMAGES,'meter-'+width+'.png')});
   console.log('check_reader.cjs',width,scans.attempts.length,status[1]);
  }
  assert.equal(count,44);assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
