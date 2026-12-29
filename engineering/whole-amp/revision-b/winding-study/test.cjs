/* Offline browser check. Pass a scratch directory only when a screenshot is wanted. */
const assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const path=require('node:path');
const {createRequire}=require('node:module');
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS)('playwright');
(async()=>{
 const b=await chromium.launch({headless:true,executablePath:process.env.RENEGADE_CHROME,timeout:180000,args:['--disable-background-networking','--disable-sync','--disable-extensions']});
 try{
  const p=await b.newPage({offline:true});
  const errors=[];p.on('pageerror',e=>errors.push(String(e)));
  p.setDefaultTimeout(90000);
  for(const width of [1210,390]){
   await p.setViewportSize({width,height:1000});
   await p.goto(pathToFileURL(path.resolve(__dirname,'..','winding-heat.html')).href);
   await p.evaluate(()=>document.fonts.ready);
   assert.ok((await p.locator('#facts').textContent()).includes('275.081'));
   assert.ok((await p.locator('#facts').textContent()).includes('830.797'));
   assert.equal(await p.locator('#loss tr:last-child td:nth-child(2)').innerText(),'4.6905');
   assert.equal(await p.locator('#wire').innerText(),'269.597 mA');
   if(process.argv[2])await p.locator('.winding').screenshot({path:path.join(process.argv[2],'winding-'+width+'.png')});
   const result=await p.evaluate(()=>{
    const el=id=>document.getElementById(id),D=window.windingDisplay;
    function set(id,value,event='change'){const e=el(id);e.value=String(value);e.dispatchEvent(new Event(event))}
    const eq=(a,b,msg)=>{if(a!==b)throw Error(msg+' '+a+' vs '+b)};
    eq(D.release||D.operation_authorized||D.hardware_verified,false,'No release');
    let samples=0,cells=0;
    D.series.forEach((s,index)=>{
     set('supply',index);eq(el('source').href.endsWith(s.file),true,'Evidence');
     eq(el('loss').rows.length,5,'Rows');
     s.loss.forEach((row,i)=>row.forEach((v,j)=>eq(el('loss').rows[i].cells[j+1].textContent,j===2||j===4?(v*1000).toFixed(2):v.toFixed(4),'Loss')));
     for(const arm of ['max','Rt','Ra','Rb'])for(const corner of ['nominal','low','high']){
      set('branch',arm);set('error',corner);
      for(const k of [0,99,100,399,400,499,500,531,800]){
       set('sample',k,'input');
       const wire=arm==='max'?Math.max(s.arms.Rt[k],s.arms.Ra[k],s.arms.Rb[k]):s.arms[arm][k];
       eq(el('sensor').textContent,s.arms[corner][k].toFixed(3)+' mA','Sensor');
       eq(el('wire').textContent,wire.toFixed(3)+' mA','Wire');samples++;
      }
     }
    });
    D.options.forEach(o=>{
     set('shunt',o.key);
     eq(el('intervals').rows.length,8,'Spacings');
     o.groups.forEach((g,i)=>g.bounds.forEach(([lo,hi],j)=>{
      const c=el('intervals').rows[i].cells[j+3],limit=D.limits[j];
      eq(c.className,lo>=limit?'hit':hi>=limit?'cross':'','State');
      eq(c.firstChild.textContent,[lo,hi].map(x=>(x*1000).toFixed(3)).join('–'),'Envelope');cells++;
     }));
    });
    return {samples,cells,w:document.documentElement.scrollWidth};
   });
   assert.deepEqual(result,{samples:324,cells:400,w:width});
   console.log('winding-study/test.cjs',result);
  }
  assert.deepEqual(errors,[]);
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
