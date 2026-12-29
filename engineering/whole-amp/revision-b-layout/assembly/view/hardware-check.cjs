// Check the triangles, projection, source links, selector, controls and fallback with a local browser.
const {chromium}=process.env.PP?require('module').createRequire(process.env.PP)('playwright'):require('playwright');
const fs=require('fs'),path=require('path'),assert=require('assert/strict'),{pathToFileURL,fileURLToPath}=require('url'),crypto=require('crypto');
const docs=path.join(__dirname,'..','evidence');
const target=pathToFileURL(path.join(__dirname,'hardware.html')).href;
const keys=JSON.parse(fs.readFileSync(path.join(docs,'mesh.json'))).triangles;
const write=process.argv.includes('--save');
const flags=['--ignore-gpu-blocklist','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'];
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CH,headless:true,args:flags});
 const page=await browser.newPage({viewport:{width:1436,height:939},deviceScaleFactor:1.55});
 const errors=[],receipts={};
 page.on('pageerror',e=>{console.log('JS',e.message);errors.push(e.message);});
 page.on('console',m=>{if(m.type()==='error'||m.type()==='warning')console.log(m.text().slice(0,118))});
 try{
  await page.goto(target+'#V56');
  await page.waitForFunction(()=>['3d','still'].includes(document.body.dataset.ready),null,{timeout:25000});
  assert.equal(await page.locator('body').getAttribute('data-ready'),'3d');
  if(process.env.f)await page.screenshot({path:process.env.f+'/HW.png'});
  assert.equal(await page.locator('#catalog a').count(),Object.keys(keys).length);
  const order=['MATR0206','CONV','V56','V12','T1','LRS','EXP',...Object.keys(keys).filter(k=>!['MATR0206','CONV','V56','V12','T1','LRS','EXP'].includes(k))];
  for(const k of order){
   await page.locator('#catalog [data-code="'+k+'"]').click();
   await page.waitForFunction(key=>document.body.dataset.key===key&&document.body.dataset.ready==='3d',k,{timeout:30000});
   const stats=await page.evaluate(()=>{
     const q=s=>document.querySelector(s),c=q('#partView');
     const box=document.createElement('canvas');box.width=c.width;box.height=c.height;
     const ctx=box.getContext('2d');ctx.drawImage(c,0,0);
     const pix=ctx.getImageData(0,0,c.width,c.height).data;
     let x1=c.width,y1=c.height,x2=0,y2=0,n=0;
     for(let y=0;y<c.height;y+=3)for(let x=0;x<c.width;x+=3){
       if(pix[4*(y*c.width+x)+3]<45)continue;
       x1=Math.min(x1,x);x2=Math.max(x2,x);y1=Math.min(y1,y);y2=Math.max(y2,y);n++;
     }
     return {triangles:+c.dataset.triangles,area:n,limits:[x1,y1,c.width-x2,c.height-y2],
      step:q('#stepFile').href,links:[...document.querySelectorAll('#sources a')].map(a=>a.href),
      rendered:box.toDataURL('image/webp',.94).split(',')[1]};
   });
   const {rendered,step,links,...info}=stats;
   assert.equal(info.triangles,keys[k]);assert(info.area>120,k);
   assert(info.limits.every(n=>n>2),k+JSON.stringify(info.limits));
   assert(fs.existsSync(fileURLToPath(step)));
   for(const link of links)if(link.startsWith('file:'))assert(fs.existsSync(fileURLToPath(link)),link);
   const out=path.join(docs,k+'-view.webp');
   if(write)fs.writeFileSync(out,Buffer.from(rendered,'base64'));
   assert(fs.statSync(out).size>300);
   receipts[k]={...info,sha256:crypto.createHash('sha256').update(fs.readFileSync(out)).digest('hex')};
   console.log(k,info.triangles,info.area);
   if(['B3B','RV10','LRS50','LRS'].includes(k)){
    assert(links.at(-1).endsWith('coverage.html#changed'));
    if(k==='RV10')assert(links[2].endsWith('#panel/RV1'));
    if(k==='B3B')assert(links[2].endsWith('#panel/J902'));
    if(k==='LRS'||k==='LRS50')assert(links[1].endsWith(k==='LRS'?'#LRS50':'#LRS'));
   }
   if(k==='LP1K'||k==='CA10'){
    const end=(k==='LP1K'?['3','57']:['34','8']);
    for(const [i,x] of end.entries())assert(links[i].endsWith('#page='+x),k+' source '+i);
   }
   if(k==='RC96'||k==='RC109'){
    const other=k==='RC96'?'RC109':'RC96';
    assert(links[2].endsWith('#'+other));
    await page.locator('#sources a').last().click();
    await page.waitForFunction(id=>document.body.dataset.key===id&&document.body.dataset.ready==='3d',other);
   }
   if(k==='MATR0206'){
    assert.equal(links.length,6);
    if(process.env.f)await page.screenshot({path:process.env.f+'/MV-cover.png'});
    await page.locator('#lift').click();
    assert.equal(await page.locator('#partView').getAttribute('data-view'),'rear');
    await page.locator('#lift').click();
    assert.equal(await page.locator('#partView').getAttribute('data-view'),'elevation');
    await page.locator('#cage').click();
    assert.equal(await page.locator('#partView').getAttribute('data-frame'),'true');
    await page.locator('#cage').click();
    assert.equal(await page.locator('#partView').getAttribute('data-frame'),'false');
    for(const width of [1420, 1215, 1024]){
      await page.setViewportSize({width,height:845});
      const ok=await page.evaluate(()=>{const box=document.querySelector('.stage').getBoundingClientRect();return Array.from(document.querySelectorAll('.tools button:not([hidden])')).every(t=>{const r=t.getBoundingClientRect();return r.x>=box.x&&r.right<=box.right&&r.bottom<=box.bottom})});
      assert.ok(ok,'Mable controls '+width);
    }
    await page.setViewportSize({width:1436,height:939});
   }
   if(k==='CLIP'){
    assert.equal(links.length,5);
    const canvas=page.locator('#partView');
    assert.equal(await canvas.getAttribute('data-reference'),'shown');
    await page.locator('#lift').click();
    assert.equal(await canvas.getAttribute('data-reference'),'hidden');
    if(process.env.f)await page.screenshot({path:process.env.f+'/clipview.png'});
    await page.locator('#lift').click();
    assert.equal(await canvas.getAttribute('data-reference'),'shown');
   }
   if(k==='V56'||k==='V12'){
    await page.locator('#lift').click();
    assert.equal(await page.locator('#lift').getAttribute('aria-pressed'),'true');
    await page.locator('#lift').click();
   }
  }
  await page.locator('#filter').fill('J3');assert.equal(await page.locator('#catalog a').count(),1);
  await page.locator('#filter').press('Enter');await page.waitForFunction(()=>document.body.dataset.key==='CL1130');
  await page.locator('#filter').fill('');
  for(const view of ['plan','base','elevation','angle'])await page.locator('[data-view="'+view+'"]').click();
  for(const id of ['closer','back','fit'])await page.locator('#'+id).click();
  for(const width of [1450,1280,1190,1024]){
   await page.setViewportSize({width,height:821});
   assert(await page.evaluate(()=>document.body.scrollWidth<=innerWidth),'overflow '+width);
  }
  await page.setViewportSize({width:1436,height:939});
  await page.locator('#catalog [data-code="T1"]').click();
  await page.waitForFunction(()=>document.body.dataset.key==='T1'&&document.body.dataset.ready==='3d');
  if(process.env.f)await page.screenshot({path:process.env.f+'/HWdesktop.png'});
  await page.addInitScript(()=>{const g=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(k,...rest){if(k.includes('webgl'))return null;return g.call(this,k,...rest);};});
  await page.reload({waitUntil:'load'});
  await page.waitForFunction(()=>document.body.dataset.ready==='still'&&document.getElementById('stillHardware').naturalWidth>0);
  assert.deepEqual(errors,[]);
  if(write)fs.writeFileSync(path.join(docs,'hardware_checks.json'),JSON.stringify(receipts,null,2)+'\n');
  console.log('All part views, controls, desktop layout and offline fallback passed');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
