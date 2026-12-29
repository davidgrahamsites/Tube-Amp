// Verify the actual browser payload with the checked connector coordinates.
const {chromium}=process.env.PP?require('module').createRequire(process.env.PP)('playwright'):require('playwright');
const {pathToFileURL}=require('url'),fs=require('fs'),assert=require('assert/strict'),path=require('path'),crypto=require('crypto');
const out=path.resolve(__dirname,'..','evidence');
const data=JSON.parse(fs.readFileSync(path.join(out,'poses.json'))).rows;
const url=pathToFileURL(path.join(__dirname,'index.html')).href;
async function run() {
  const app=await chromium.launch({headless:true,executablePath:process.env.CH||undefined,args:['--enable-unsafe-swiftshader','--use-gl=angle','--use-angle=swiftshader','--ignore-gpu-blocklist']});
  try{
    const errors=[],results={},drift={};
    const rows=JSON.parse(fs.readFileSync(path.join(out,'mating.json'))).rows;
    const changes=JSON.parse(fs.readFileSync(path.join(out,'loose.json')));
    const p=await app.newPage({viewport:{width:1440,height:892},deviceScaleFactor:.9});
    p.setDefaultTimeout(25000);p.on('pageerror',e=>errors.push(e.message));
    p.on('console',x=>{if(x.type()==='error'){errors.push(x.text());console.log(x.text().slice(0,180))}});
    const file=(name)=>path.join(out,name);
    const wait=async()=>p.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done()))));
    async function choose(br,k){
      await p.goto(url+'#'+br+'/'+k);
      await p.waitForFunction(([k,br])=>document.body.dataset.ready==='3d'&&document.querySelector('nav [aria-current]')?.dataset.key===br&&document.querySelector('#detail h2')?.textContent===k,[k,br]);
    }
    async function pose(k,raised){
      const status=await p.evaluate(async([k,raised])=>{
        const canvas=document.querySelector('#viewer');
        const button=document.querySelector(raised?'#liftMate':'#mate');if(!button)return 'Missing button at '+k;
        button.click();
        while(button.disabled)await new Promise(r=>requestAnimationFrame(r));
        return canvas.dataset.mate===k&&canvas.dataset.pose===(raised?'lifted':'trial')?'pass':document.querySelector('#matenote').textContent;
      },[k,raised]);assert.equal(status,'pass',k+' '+status);
      const sample=await p.evaluate(()=>{
        const node=document.querySelector('#viewer');
        return {travel:node.dataset.travel,difference:Number(node.dataset.difference),description:document.querySelector('#matenote').textContent};
      });
      const expected=raised?(k==='J1109'?[Number(changes.chosen),changes.additional_height_mm]:[data[k].pull,0]):[rows[k].first,0];
      assert.equal(sample.travel,expected.join(','),k);
      assert.ok(sample.difference<=.04,k);
      if(rows[k].first)assert.ok(sample.description.includes(rows[k].first.toFixed(2)+' mm'),k);
      if(rows[k].unseated)assert.ok(sample.description.includes('Loose housing'),k);
      drift[k]=Math.max(drift[k]||0,sample.difference);
    }
    const highlights=['J1112','JC031','J902','J1109','J1006','JR6','J1011'];
    for(const br of ['power','panel','reverb','main']){
      const keys=Object.keys(data).filter(k=>data[k].board===br);
      const list=[...highlights.filter(k=>keys.includes(k)),...keys.filter(k=>!highlights.includes(k))];
      for(const k of list){
        await choose(br,k);await pose(k,false);
        if(highlights.includes(k)){
          await wait();
          if(process.env.f)await p.screenshot({path:path.join(process.env.f,'pose_'+k+'.png')});
          if(['J1112','JC031'].includes(k)&&process.argv.includes('--save'))await p.locator('#viewer').screenshot({path:file(k+'-seated.png')});
        }
        await pose(k,true);
        if(['J1112','J902','J1109'].includes(k)){
          await wait();
          if(process.env.f)await p.screenshot({path:path.join(process.env.f,'up_'+k+'.png')});
          if(process.argv.includes('--save'))await p.locator('#viewer').screenshot({path:file(k+'-lifted.png')});
        }
        await p.locator('#liftMate').evaluate(b=>b.click());
        await p.waitForFunction(ref=>document.querySelector('#viewer').dataset.pose==='trial'&&document.querySelector('#viewer').dataset.mate===ref&&!document.querySelector('#mate').disabled,k);
        await p.locator('#mate').evaluate(b=>b.click());
        assert.equal(await p.locator('#viewer').getAttribute('data-mate'),null);
        results[k]=[br,data[k].part,'trial','lifted','returned','cleared'];
        if(highlights.includes(k))console.log('Displayed',k);
      }
      console.log('Passed',br,list.length);
    }
    await choose('direct','J1006');await pose('J1006',false);
    await p.locator('#label').evaluate(b=>b.click());
    assert.equal(await p.locator('#viewer').getAttribute('data-mate'),null);
    assert.equal(await p.locator('#mate').innerText(),'Show plug');
    assert.equal(Object.keys(results).length,58);
    assert.deepEqual(errors,[]);
    const sha=f=>crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');
    const receipt=JSON.stringify({results,maximum_error_mm:Math.max(...Object.values(drift)),display_stops:Object.values(rows).filter(r=>r.first).length,viewer:sha(file('viewer.js')),engine:sha(file('three.js')),poses:sha(file('poses.js')),parts:sha(file('hardware.js')),
      scope:'Browser poses for 58 housings. Check the mesh against its intended location within 0.04 mm. Check the seven stop offsets and the loose projections at JR6 and J1109. The lifted view separates the parts for inspection only. No physical or electrical approval.'},null,1)+'\n';
    if(process.argv.includes('--save'))fs.writeFileSync(file('plug_views.json'),receipt);
    assert.equal(fs.readFileSync(file('plug_views.json'),'utf8'),receipt);
    console.log('PASS',Object.keys(results).length);
  }finally{await app.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1});
