/* Check the actual K pin graph, both sides of the local feedback and the winding. */
const assert=require('node:assert/strict');
const {createRequire}=require('node:module');
const {pathToFileURL}=require('node:url');
const path=require('node:path');
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS)('playwright');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.RENEGADE_CHROME,
   timeout:180000,args:['--disable-background-networking','--disable-sync','--disable-extensions']});
 try {
  const p=await browser.newPage({offline:true,viewport:{width:1440,height:1160}});
  p.setDefaultTimeout(60000);
  const errors=[];
  p.on('pageerror',x=>errors.push(String(x)));
  await p.goto(pathToFileURL(path.join(__dirname,'index.html')).href);
  await p.evaluate(()=>document.fonts.ready);
  const data=await p.evaluate(()=>{
    const {b,refs,names,endpoints,planes}=window.GModel;
    assertValues(); function assertValues(){if (b.parts.R219.name!=='10'||b.parts.R220.name!=='267'||b.parts.C148.name!=='2.2n')throw Error('Incorrect part values');} const nets=names.map(n=>endpoints(n));
    if(nets.some(q=>q.length<2))throw Error('Dangling net');
    return [b.revision,refs.length,names.length,nets.flat().length,planes.length,b.tracks.length,b.vias.length,
        endpoints('FB').sort(),endpoints('COMP').sort(),endpoints('EQMID').sort(),
        endpoints('LO_P').sort(),endpoints('LO_N').sort()];
  });
  assert.deepEqual(data,['T05-K',291,179,787,5,1868,501,['R219.2','R220.1','U1.6'],['C148.1','R220.2'],
    ['C7.2','C8.2','C9.2','R119.1','R219.1','R4.2','TP1.1','U1.7'].sort(),
    ['C17.1','J3.1','L1.2'],['C18.1','J3.2','L2.2']]);
  assert.equal(await p.inputValue('#net'),'FB');
  assert.equal(await p.inputValue('#layer'),'0');
  if(process.argv[2])await p.locator('#board').screenshot({path:path.join(process.argv[2],'k-feedback.png')});
  for(const [ref,net,z] of [['R219','EQMID',0],['R220','COMP',7],['C148','GND',7],['U1','FB',0]]){
    await p.click('button[data-gref="'+ref+'"][data-signal="'+net+'"]');
    assert.equal(await p.inputValue('#ref'),ref);
    assert.equal(await p.inputValue('#net'),net);
    assert.equal(await p.inputValue('#layer'),String(z));
    assert.equal(await p.isChecked('#back'),z===7);
    if(ref==='R220'&&process.argv[2])await p.locator('#board').screenshot({path:path.join(process.argv[2],'k-rear.png')});
  }
  await p.getByRole('button',{name:'R220.1',exact:true}).click();
  assert.equal(await p.inputValue('#ref'),'R220');
  await p.getByRole('button',{name:'U1.6',exact:true}).click();
  assert.equal(await p.inputValue('#ref'),'U1');
  assert.equal(await p.locator('.katex-error').count(),0);
  assert.deepEqual(errors,[]);
  console.log('check_k.cjs',data.slice(0,7),'FB, COMP, EQMID and isolated output endpoints matched');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
