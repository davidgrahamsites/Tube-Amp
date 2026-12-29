// Headless review renders. Use PP for a package.json with Playwright and CH for headless Chromium.
const {chromium}=process.env.PP?require('module').createRequire(process.env.PP)('playwright'):require('playwright');
const {pathToFileURL}=require('url'),fs=require('fs'),assert=require('assert/strict'),path=require('path'),crypto=require('crypto');
const out=path.resolve(__dirname,'..','evidence');
const file=pathToFileURL(path.resolve(__dirname,'index.html')).href;
const digest=f=>crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');
const sizes={pair:[1400,980],direct:[1300,810],main:[1300,588],power:[1300,630],reverb:[1090,958],return:[1100,834],panel:[1300,500]};
const flags=['--enable-unsafe-swiftshader','--use-gl=angle','--use-angle=swiftshader','--ignore-gpu-blocklist'];
const write=process.argv.includes('--save');
const targets=process.argv.slice(2).filter(k=>!k.startsWith('-'));
const keys=targets.length?targets:Object.keys(sizes);
const load=async(page,key)=>{
 await page.goto(file+'?show='+key+'#'+key,{waitUntil:'load'});
 await page.waitForFunction(()=>['3d','still','failed'].includes(document.body.dataset.ready),null,{timeout:60000});
 assert.equal(await page.locator('body').getAttribute('data-ready'),'3d');
 assert.equal(await page.locator('nav [aria-current]').getAttribute('data-key'),key);
 return page.title();
};
const frames=page=>page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))));
async function render(browser,key,errors){
 const [width,height]=sizes[key];
 const page=await browser.newPage({viewport:{width,height},deviceScaleFactor:2});
 page.on('pageerror',e=>errors.push(e.message));
 const title=await load(page,key);
 await page.addStyleTag({content:
    'body,html{margin:0!important;overflow:hidden!important;background:#f5f4f0!important}'+
    'header,nav,aside,footer,.tools,.note,.status,.gloss,#mast,.stage:before{display:none!important}'+
    'main,.layout,.stage,#viewer{display:block!important;position:fixed!important;inset:0!important;'+
    'border:0!important;border-radius:0!important;background:transparent!important;height:100vh!important;width:100vw!important;'+
    'max-width:100vw!important;max-height:100vh!important;padding:0!important;margin:0!important;transform:none!important}'});
 await frames(page);
 const details=await page.evaluate(()=>{
  const canvas=document.getElementById('viewer');
  const {width:w,height:h}=canvas;
  const proxy=document.createElement('canvas'),g=proxy.getContext('2d');
  proxy.width=w;proxy.height=h;
  g.drawImage(canvas,0,0);
  const a=g.getImageData(0,0,w,h).data;
  let count=0,minx=w,miny=h,maxx=-1,maxy=-1;
  for(let y=0;y<h;y+=2)for(let x=0;x<w;x+=2){
   if(a[(y*w+x)*4+3]<150)continue;
   count+=4;minx=Math.min(x,minx);miny=Math.min(y,miny);maxx=Math.max(x,maxx);maxy=Math.max(y,maxy);
  }
  return {w,h,content:[minx,miny,maxx,maxy],fill:Math.round(1e4*count/(w*h))/100};
 });
 assert.equal(details.w,2*width);
 assert.equal(details.h,2*height);
 assert.ok(details.fill>9);
 const [l,t,r,b]=details.content;
 assert(l>9&&t>9&&r<details.w-9&&b<details.h-9,JSON.stringify(details));
 const output=path.join(out,key+'.png');
 if(write)await page.screenshot({path:output});
 assert(fs.existsSync(output));
 const el=await page.locator('#specs').innerText();
 const receipt={title,summary:el,...details,sha256:digest(output),packet:key==='pair'?['panel','direct'].map(n=>digest(path.join(out,n+'.js'))):digest(path.join(out,key+'.js'))};
 console.log(key,el,details.content,details.fill);
 await page.close();
 return receipt;
}
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CH,headless:true,args:flags});
 const checks={},errors=[];
 try{
  for(const k of keys)checks[k]=await render(browser,k,errors);
  assert.deepEqual(errors,[]);
  if(write&&!targets.length)fs.writeFileSync(path.join(out,'stills.json'),JSON.stringify(checks,null,2)+'\n');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
