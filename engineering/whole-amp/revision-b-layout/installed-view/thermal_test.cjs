/* Open the reader offline. Check the field peaks, selected readings and each signed tile. */
const {createRequire}=require('node:module');
const {pathToFileURL}=require('node:url');
const assert=require('node:assert/strict'),path=require('node:path');
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS)('playwright');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.RENEGADE_CHROME,timeout:180000,
   args:['--disable-background-networking','--disable-sync','--disable-extensions']});
 try{
   const page=await browser.newPage({offline:true});
   const errors=[];
   page.on('pageerror',e=>errors.push(String(e)));
   page.on('console',e=>{if(e.type()==='error')errors.push(e.text())});
   page.setDefaultTimeout(120000);
   const sample=process.argv.includes("--sample");
   const root=path.resolve(process.argv[2]);
   const file=sample?path.join(root,"check/site/b/layout/heat-map.html"):path.resolve(__dirname,"../heat-map.html");
   const wait=async()=>page.waitForFunction(()=>{
     const $=id=>document.getElementById(id);
     return $("view").dataset.ready===["version","board","load","cool","face","range"].map(k=>$(k).value).join("/")
         ||$("view").dataset.ready==="error";
   });
   const choose=async(id,x)=>{await page.locator("#"+id).selectOption(x);await wait()};
   const text=id=>page.locator("#"+id).textContent();
   const capture=async name=>{
     await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done))));
     await page.locator("#view").screenshot({path:path.join(root,name+".png"),animations:"disabled"});
   };
   await page.setViewportSize({width:1220,height:980});
   await page.goto(pathToFileURL(file).href);
   await wait();assert.deepEqual(errors,[]);
   assert.equal(await text("facePeak"),"96.37 °C");
   if(process.env.RENEGADE_HEAT_CAPTURE)await capture("installed-heat");
   const stats=await page.evaluate(async pilot=>{
     const counts={};
     for(const db of [window.matedHeat,window.filmHeat,window.returnHeat,window.ladderHeat,window.directHeat,window.audioHeat].filter(Boolean)){
       const ok=(flag,msg)=>{if(!flag)throw Error(msg)};
       let grids=0,parts=0,tiles=0,heat=0;
       for(const e of db.entries){
         ok(Math.abs(e.watts.net_in-e.watts.net_out)<1e-6,"heat balance");
         for(const [key,z] of Object.entries(e.land)){
           ok(Number.isFinite(e.before[key])&&z.mean_C<=z.peak_C+1e-7,"land "+key);
           ok(db.inputs[e.tag][key]!==undefined,"source "+key);parts++;
         }
         if(!e.fields)continue;
         for(const [key,board] of Object.entries(db.boards)){
           const group=e.flow[key],w=group.w,rows=group.rows;
           ok(group.gap_to_next_foil.length+1===board.layers.length,"layers");
           ok(group.w*group.h===rows.length,"tiles");
           let peak=0;
           rows.forEach(([x,y,net,right,down],i)=>{
             const left=i%w?rows[i-1][3]:0,up=i>=w?rows[i-w][4]:0;
             ok(Math.abs(net-right-down+left+up)<1e-8,"tile balance");
             ok(Math.abs(2*x-right-left)<1e-8&&Math.abs(2*y-down-up)<1e-8,"tile mean");
             peak=Math.max(peak,Math.hypot(x,y));tiles++;
           });
           ok(Math.abs(peak-group.peak_W)<1e-8,"peak vector");
           for(const face of ["front","back"]){
             const f=e.fields[key][face],arr=await AmpFields.heat(f);
             const [x,y]=f.xy;
             const center=arr[Math.floor(2*y)*f.w+Math.floor(2*x)];
             ok(center!==65535&&Math.abs(.01*center-f.peak)<.0051,"peak at "+key+" "+face);
             grids++;
           }
         }
         heat++;
       }
       ok(db.entries.length===(pilot?2:107)&&heat===(pilot?1:48),"coverage");
       ok(parts===db.entries.length*435&&grids===heat*6,"records");
       counts[db.set]={grids,heat,parts,tiles};
     }
     return counts;
   },sample);
   console.log("thermal_test.cjs",stats);
   for(const name of Object.keys(stats)){
     await choose("version",name);
     for(const [board,part] of [["power","R525"],["main","R21"],["reverb","R642"]]){
       await choose("board",board);await choose("part",part);
       assert((await text("partTitle")).startsWith(part+" · "));
       for(const face of ["front","back"]){
         await choose("face",face);
         for(const mode of sample?["target"]:["target","shielded"]){
           await choose("cool",mode);
           assert.equal(await page.locator("#heatLayers tr").count(),{power:7,main:5,reverb:3}[board]);
           assert.equal(await page.locator("#hotTable tr").count(),7);
           assert((await text("vname")).toLowerCase().includes(face));
           assert(!(await text("view")).match(/NaN|undefined|Infinity/));
         }
       }
       await choose("sort","peak");
       for(const id of ["focus","arrows","outlines","zoomIn","zoomOut","peakFit","fit","arrows","outlines"])
          await page.locator("#"+id).click();
       await choose("range","fit");await choose("range","fixed");
       await page.locator("#map").press("ArrowUp");await page.locator("#map").press("0");
       await page.locator("#hotTable button").first().click();
       await page.locator("#fit").click();
       assert((await text("partTitle")).startsWith(await page.locator("#part").inputValue()));
     }
     if(!sample){
       await choose("load","325-drive-64");
       assert.equal(await page.locator("#meshTable tr").count(),6);
       await choose("cool","target");assert.equal(await page.locator("#meshTable tr").count(),9);
       await choose("load","102-drive-64");
     }
   }
   await choose("board","power");await choose("part","R803");await page.locator("#focus").click();
   assert.deepEqual(errors,[]);
   console.log("thermal_test.cjs",Object.keys(stats),"pass");
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
