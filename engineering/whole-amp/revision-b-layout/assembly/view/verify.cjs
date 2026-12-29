// Exercise the offline reader with a headless process. Use the visible controls and saved results.
const {chromium}=process.env.PP?require('module').createRequire(process.env.PP)('playwright'):require('playwright');
const {pathToFileURL}=require('url'),fs=require('fs'),assert=require('assert/strict'),path=require('path'),crypto=require('crypto');
const root=path.resolve(__dirname,'..'),payload=path.join(root,'evidence');
const partKeys=Object.keys(JSON.parse(fs.readFileSync(path.join(payload,'chassis.json'),'utf8')).parts);
const total=740+132+12+partKeys.length;
const list=['index','packages','harness','fit','coverage','print','view/gallery','../../../../sources/gerberfiles/index'];
const sha=name=>crypto.createHash('sha256').update(fs.readFileSync(path.join(root,name))).digest('hex');
const link=name=>pathToFileURL(path.join(root,name+'.html')).href;
async function inspect(page,name){
  await page.goto(link(name));
  await page.evaluate(()=>document.fonts.ready);
  const state=await page.evaluate(()=>({
    errors:window.readerMathErrors||[],eq:document.querySelectorAll('.eq').length,rendered:document.querySelectorAll('.eq .katex').length,
    broken:Array.from(document.images).filter(im=>im.src&&!im.naturalWidth).map(im=>im.src)
  }));
  assert.deepEqual(state.errors,[]);assert.deepEqual(state.broken,[]);assert.equal(state.eq,state.rendered,name);
  const widths=[1024,1280,1450];
  for(const width of widths){
    await page.setViewportSize({width,height:900});
    const extra=await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth);
    assert.ok(extra<2,name+' '+width+' overflow '+extra);
  }
  return {widths,equations:state.eq};
}
async function checkKeys(p){
  const k=await p.evaluate(()=>{
    const el=k=>document.getElementById(k);
    const set=(k,v)=>{el(k).value=v;el(k).dispatchEvent(new Event('change'));};
    const {cases,design}=window.RenegadeKey;
    let match=0,stops=0,headers=0,pins=0;
    for(const a of Object.keys(design)){
      set('sender',a);
      el('match').click();
      if(el('verdict').dataset.fit!=='match'||el('receiver').value!==a)throw Error('Bad fit '+a);
      match++;
      el('mistake').click();
      if(el('verdict').dataset.fit!=='stop')throw Error('Bad default '+a);
    }
    for(const [a,b,turn,count]of cases){
      set('sender',a);set('receiver',b);set('turn',turn);
      if(el('verdict').dataset.fit!=='stop'||el('physical').querySelectorAll('.stop').length!==count)throw Error('Bad stop '+a+' '+b);
      stops++;
    }
    for(const opt of el('location').options){
      const id=opt.value;
      set('location',id);
      const vis=[...document.querySelectorAll('[data-header]')].filter(a=>!a.hidden);
      if(vis.length!==1||vis[0].id!==id||!vis[0].querySelector('a[href*="view/index.html#"]'))throw Error('Missing header '+id);
      headers++;pins+=vis[0].querySelectorAll('tbody tr').length;
    }
    return {match,stops,headers,pins};
  });
  assert.deepEqual(k,{match:9,stops:123,headers:58,pins:185});return k;
}
async function checkDirectory(p){
  await p.goto(link('packages')+'#direct-C150');
  const id=()=>p.locator('#inspect').getAttribute('data-part');
  assert.equal(await id(),'direct-C150');
  await p.locator('#clear').click();await p.fill('#query','CL10C222JB8NNNC');
  assert.equal(await p.locator('#hits').textContent().then(t=>t.split(' / ').pop()),String(total));
  await p.fill('#query','NoPart-99ZZ01');assert.equal(await id(),null);
  assert.equal(await p.locator('#inspect h2').textContent(),'No match');
  await p.locator('#clear').click();await p.locator('#next').click();
  await p.locator('#prev').click();
  await p.selectOption('#boards','return');await p.fill('#query','C148');
  assert.equal(await id(),'return-C148');
  await p.locator('#clear').click();
  const totals=await p.evaluate(()=>{
    const d=window.RenegadeFinder,keys=new Set(),linked=new Set();
    const first=document.getElementById('inspect');
    for(const r of d.rows){
      if(keys.has(r.id))throw Error('Duplicate ID '+r.id);
      keys.add(r.id);linked.add(r.view);
      if(!r.src.length&&r.kind!=='Board feature')throw Error('Missing source '+r.id);
    }
    return {rows:keys.size,views:linked.size,boards:Object.keys(d.boards).length};
  });
  const ids=['loose-RV10','loose-LRS50','loose-B3B','main-C150','power-J1109','power-J1112','power-Q201','panel-J902','loose-FX','loose-MATR0206','loose-CONV','loose-CLIP','loose-LP1K','loose-CA10','loose-JET','loose-RC96','loose-RC109','loose-IRM','loose-F215','loose-MGJ','loose-HSA','loose-V56','loose-EXP','loose-SXH','loose-PH2','return-C17','reverb-R605'];
  for(const key of ids){
    await p.goto(link('packages')+'#'+key);
    await p.waitForFunction(v=>document.querySelector('#inspect').dataset.part===v,key);
    const bad=await p.evaluate(()=>!document.querySelector('#inspect a[href*="view/"]'));
    assert.ok(!bad,key);
  }
  assert.equal(totals.rows,total);assert.equal(totals.views,total);
  return {...totals,examples:ids.length+2};
}
async function run(){
 const app=await chromium.launch({headless:true,executablePath:process.env.CH||undefined});
 try{
  const p=await app.newPage({viewport:{width:1440,height:870}});
  const errors=[],summary={pages:{}};
  p.setDefaultTimeout(7000);
  p.on('pageerror',e=>errors.push(e.message));p.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,150))});
  p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push(r.url())});
  for(const k of list){
    summary.pages[k]=await inspect(p,k);
    console.log(k,summary.pages[k]);
    if(k==='harness')summary.harness=await checkKeys(p);
    if(k==='packages')summary.finder=await checkDirectory(p);
    if(k==='index'){
      await p.locator('a[href="#quantity"]').click();
      const sizes=await p.locator('#quantity tbody tr').evaluateAll(rows=>rows.map(tr=>Array.from(tr.cells,c=>Number(c.textContent.replaceAll(',','')))));
      assert.deepEqual(sizes,[1,5,10,20].map(n=>[n,n*4,n*3,n*436,n*9,n*27,n*145]));
      assert.equal(await p.locator('.notes table').filter({hasText:'P1 board'}).locator('tbody tr').count(),4);
    }
    if(k==='print'){
      assert.equal(summary.pages[k].equations,4);
      assert.equal(await p.locator('#j902 svg').count(),1);
      assert.equal(await p.locator('#print tbody tr').count(),4);
      assert.equal(await p.locator('#other table').count(),3);
      await p.locator('#other summary').click();
      assert.equal(await p.locator('#other details[open] tbody tr').count(),6);
    }
    if(k.endsWith('gerberfiles/index')){
      assert.equal(await p.locator('#videos tbody tr').count(),5);
      assert.equal(await p.locator('#shorts tbody tr').count(),34);
      assert.ok((await p.locator('#item-5').innerText()).includes('R605'));
    }
    if(k==='coverage'){
      const rows=await p.locator('.useTable tbody tr').count();
      const open=await p.locator('.groupTable tbody tr').count();
      const changed=await p.locator('#changed tbody tr').count();
      assert.deepEqual([rows,open,changed],[573,35,12]);
      const original=await p.locator('#changed tbody tr td:nth-child(3) a').evaluateAll(nodes=>nodes.map(a=>a.hash));
      assert.equal(original.length,12);assert.deepEqual([...new Set(original)].sort(),['#B3B','#LRS50','#RV10']);
      await p.locator('#records summary').first().click();
      assert.equal(await p.locator('#records details[open] tbody tr').count(),433);
      summary.list={rows,open,changed};
    }
    if(k==='fit'){
      for(const n of [1,2,0]){
        await p.locator('label[for="cut'+n+'"]').click();
        assert.equal(await p.locator('.plane'+n).isVisible(),true);
        assert.equal(await p.locator('.cross:visible').count(),1);
      }
      summary.section_views=3;
    }
  }
  assert.deepEqual(errors,[]);
  const files=[...list.map(k=>k+'.html'),'reader/design.css','reader/finder.js','reader/keydemo.js','evidence/finder.js','evidence/keydata.js'];
  summary.hashes=Object.fromEntries(files.map(v=>[v,sha(v)]));
  const text=JSON.stringify(summary,null,1)+'\n',receipt=path.join(payload,'reader_checks.json');
  if(process.argv.includes('--save'))fs.writeFileSync(receipt,text);
  assert.equal(fs.readFileSync(receipt,'utf8'),text);
  console.log('Passed',summary.finder,summary.harness);
 }finally{await app.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1});
