/* Check every retained layer and transfer map without network or foreground windows. */
const path=require("node:path"),fs=require("node:fs"),assert=require("node:assert/strict");
const {pathToFileURL,fileURLToPath}=require("node:url");
const {chromium}=require("node:module").createRequire(process.env.RENEGADE_READER_DEPS)("playwright");
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.RENEGADE_CHROME,
  timeout:120000,args:["--disable-background-networking","--disable-sync","--disable-extensions"]});
 try{
  const file=process.argv[3]||path.resolve(__dirname,"../heat.html");
  for(const width of [1210,390]){
   const page=await browser.newPage({viewport:{width,height:930},offline:true});
   const errors=[];
   page.setDefaultTimeout(90000);
   page.on("pageerror",ex=>errors.push(String(ex)));
   await page.goto(pathToFileURL(file).href);
   await page.waitForFunction(()=>document.querySelector("#heat-tool").dataset.loaded?.includes("/"));
   await page.evaluate(()=>document.fonts.ready);
   const key=await page.evaluate(()=>T05_HEAT.revision);
   const capture=async label=>page.locator("#heat-tool").screenshot({path:path.join(process.argv[2],key+"-"+label+"-"+width+".png")});
   await capture("heat");
   await page.locator("#ht-flow").click();
   await capture("flow");
   assert.match(await page.locator("#ht-probe").innerText(),/µW/);
   await page.locator("#ht-map").press("ArrowLeft");
   await page.locator("#ht-map").press("ArrowRight");
   await page.locator("#ht-part").selectOption("C17");
   assert.match(await page.locator("#ht-contact").innerText(),/C17/);
   await page.locator("#ht-zoom").click();
   assert(await page.locator(".ht-pan").evaluate(e=>e.scrollWidth>e.clientWidth));
   await page.locator("#ht-zoom").click();
   await page.locator("#ht-wire").uncheck();
   await page.locator("#ht-id").uncheck();
   await page.locator("#ht-idle").click();
   await page.waitForFunction(()=>document.querySelector("#heat-tool").dataset.loaded.includes("idle"));
   await page.locator("#ht-hot").click();
   await page.waitForFunction(()=>document.querySelector("#heat-tool").dataset.loaded.includes("/"));
   await page.locator("#ht-range").selectOption("fixed");
   const result=await page.evaluate(async()=>{
    const panel=document.querySelector("#heat-tool"),ui=k=>document.getElementById("ht-"+k);
    function pick(id,v){ui(id).value=v;ui(id).dispatchEvent(new Event("change"));}
    const paths=new Set();let n=0,c=0;
    const load=async()=>{
     let tries=0;
     while(panel.dataset.loaded==="pending"&&tries++<1000)await new Promise(r=>setTimeout(r,5));
     if(!panel.dataset.loaded.includes("/"))throw Error(panel.dataset.loaded);
    };
    for(const [k,gr]of Object.entries(T05_HEAT.groups)){
     const [metal,air]=k.split("-");
     ui("foil").value=metal;pick("air",air);await load();
     for(const [id,r]of Object.entries(gr.cases)){
      if(ui("pop")&&ui("pop").value!==r.control){pick("pop",r.control);await load();}
       pick("case",id);await load();
       if(ui("pop")&&Number.parseFloat(ui("power").textContent)!==Number(r.control_mW.toFixed(2)))throw Error("Control watts");
      if(panel.dataset.loaded!==gr.file+"/"+id||parseFloat(ui("peak").textContent)!==Number(r.peak.toFixed(2)))throw Error(id);
      if(Math.abs(r.front+r.back-r.watts)>1e-7)throw Error("Face sum");
      paths.add(ui("receipt").href);
      const titles=new Set();
      for(let j=0;j<7;j++){
       pick("layer",j);
       if(panel.dataset.layer!==String(j)||ui("range").disabled!==(j>3))throw Error("Layer "+j);
       titles.add(ui("title").textContent);
       n++;
      }
      if(titles.size!==7)throw Error("Label repeat");
      if(document.documentElement.scrollWidth>window.innerWidth+1)throw Error("Width overflow");
      c++;
     }
    }
    return {n,c,paths:[...paths],count:ui("part").length};
   });
   for(const url of result.paths)assert(fs.existsSync(fileURLToPath(url)),url);
   assert.deepEqual(errors,[]);
   assert.equal(result.c*7,result.n);
   if(key==="T05-A"){assert.equal(result.n,364);assert.equal(result.count,55);}
   if(["T05-B","T05-C","T05-D"].includes(key)){assert.equal(result.n,560);assert.equal(result.count,57);}
   if(key==="T05-E"){assert.equal(result.n,560);assert.equal(result.count,58);}
   if(key==="T05-F"){assert.equal(result.n,560);assert.equal(result.count,61);}
   if(key!=="T05-A")assert((await page.locator("#ht-population").textContent()).includes(key));
   assert.equal(await page.locator(".katex-error").count(),0);
   console.log("tray_test.cjs",key,width,result.n,"views",result.count,"parts");
   await page.close();
  }
 }finally{await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
