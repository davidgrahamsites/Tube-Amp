/* Evaluate every fixed circuit at every supply assumption in the offline reader. */
const fs=require("node:fs"), path=require("node:path"), assert=require("node:assert/strict");
const {pathToFileURL}=require("node:url");
const {chromium}=require("node:module").createRequire(process.env.RENEGADE_READER_DEPS)("playwright");
(async()=>{
 const file=path.resolve(__dirname,"../fixed-audio.html");
 const report=JSON.parse(fs.readFileSync(path.resolve(__dirname,"../evidence/fixed-audio.json"),"utf8"));
 const b=await chromium.launch({headless:true,executablePath:process.env.RENEGADE_CHROME,args:["--disable-background-networking","--disable-sync","--disable-extensions"]});
 try {
 const p=await b.newPage({offline:true}),errors=[];
 p.on("pageerror",e=>errors.push(String(e)));
 for(const width of [1210,390]){
   await p.setViewportSize({width,height:960});
   await p.goto(pathToFileURL(file).href);
   const results=await p.evaluate(()=>{
     const el=k=>document.getElementById(k),sel=el("specimen"),scenario=el("scenario"),limit=el("allowance");
     const r={n:0,min:1e30,peak:0,errors:0,ok:{"0":0,"30":0,"35":0},sets:[]};
     for(let i=0;i<sel.options.length;i++){
       sel.selectedIndex=i;
       for(let j=0;j<scenario.options.length;j++){
         scenario.selectedIndex=j;
         for(let v of ["0","30","35"]){
           limit.value=v;
           limit.dispatchEvent(new Event("change"));
           const rows=Array.from(el("tone-rows").rows);
           if(rows.length!==3 || /NaN|undefined/.test(el("fixed-reader").textContent))r.errors++;
           for(const row of rows){
             const a=Number(row.dataset.amps),g=Number(row.dataset.margin);
             if(row.cells[4].classList.contains("ok"))r.ok[v]++;
             if(!Number.isFinite(a+g) || row.cells[3].textContent!==(a*1000).toFixed(3))r.errors++;
             r.min=Math.min(r.min,g);
             r.peak=Math.max(r.peak,a);
           }
           r.n++;
         }
       }
     }
     el("least-margin").click();
     r.least=+el("tone-rows").rows[2].dataset.margin;
     el("peak-current").click();
     r.high=+el("tone-rows").rows[2].dataset.amps;
     r.sets=[sel.options.length,scenario.options.length,limit.options.length];
     r.scroll=document.documentElement.scrollWidth;
     return r;
   });
   const a=report.aggregate;
   assert.deepEqual(results.sets,[54,12,3]);
   assert.equal(results.errors,0);
   assert.equal(results.n,1944);
   assert.deepEqual(results.ok,a.within);
   assert.equal(results.least,a.minimum.value);
   assert.equal(results.min,results.least);
   assert(Math.abs(results.high-a.worst.peak.A)<1.e-12);
   assert.equal(results.high,results.peak);
   assert(results.scroll<=width+1);
   await p.locator("#allowance").selectOption("35");
   assert.match(await p.textContent("#verdict"),/1\.139 mA/);
   if (process.argv[2])await p.locator("#fixed-reader").screenshot({path:path.join(process.argv[2],"reader-"+width+".png")});
   console.log("fixed_reader.cjs",width,results.n,results.ok);
 }
 assert.deepEqual(errors,[]);
 }finally{await b.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
