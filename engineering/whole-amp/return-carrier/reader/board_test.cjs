/* Exercise all controls in an offline, headless browser. No user profile or tabs. */
const {createRequire}=require("node:module"),{pathToFileURL}=require("node:url");
const assert=require("node:assert/strict"),path=require("node:path");
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS)("playwright");
const study=process.argv[3]||"A";
assert.ok(["F","A"].includes(study));
const isF=study==="F";
(async()=>{
 const b=await chromium.launch({headless:true,executablePath:process.env.RENEGADE_CHROME,timeout:100000,
    args:["--disable-background-networking","--disable-sync","--no-first-run"]});
 try{
  for(const width of [1210,390]){
   const p=await b.newPage({offline:true,viewport:{width,height:1000}});
   const errors=[];p.on("pageerror",e=>errors.push(String(e)));
   p.setDefaultTimeout(40000);
   await p.goto(pathToFileURL(path.resolve(__dirname,isF?"../contact.html":"../index.html")).href);
   await p.evaluate(()=>document.fonts.ready);
   const panel=p.locator("#board-inspect");
   const shot=async name=>{if(process.argv[2])await panel.screenshot({path:path.join(process.argv[2],"t05-"+study+"-"+name+"-"+width+".png")})};
   await shot("board");
   assert.deepEqual(errors,[]);
   assert.equal(await p.locator("#net-view option").count(),isF?36:32);
   assert.equal(await p.locator(".target[data-pin='U2.23']").count(),1);
   assert.equal(await p.locator("#reading").innerText(),isF?"12.610 mΩ":"2.542 mΩ");
   if(isF){
     const buttons=p.locator("[data-follow]");
     assert.equal(await buttons.count(),8);
     for(const [i,k]of ["R1_TOP","MID_RAW","BIAS5","AC_P","LINP","AC_N","LINN","PAIR"].entries()){
       await buttons.nth(i).click();
       assert.equal(await p.locator("#net-view").inputValue(),k);
       assert.match(await p.locator("#reading").innerText(),/^\d+\.\d{3} mΩ$/);
     }
     await p.click("#zreset");
   }
   await p.locator(".target[data-pin='U2.23']").dispatchEvent("click");
   assert.equal(await p.locator("#net-view").inputValue(),"OUTPL");
   await p.selectOption("#net-view","LO_P");
   await p.selectOption("#sink","J3.1");
   assert.equal(await p.locator("#reading").innerText(),"1.557 mΩ");
   await p.click("#focus-path");
   assert.ok(await p.locator(".window").evaluate(a=>a.scrollWidth>a.clientWidth));
   await shot("positive");
   await p.click("#zreset");
   const checks=await p.evaluate(()=>{
    const select=document.querySelector("#net-view"),bad=[];
    for(const [key,values]of Object.entries(window.T05_BOARD.paths)){
     select.value=key; select.dispatchEvent(new Event("change"));
     const target=document.querySelector("#sink");
     for(let i=0;i<values[1].length;i++){
       target.value=values[1][i];target.dispatchEvent(new Event("change"));
       if(document.querySelector("#reading").innerText!==values[2][i].toFixed(3)+" mΩ")bad.push([key,i]);
     }
    }
    return bad;
   });
   assert.deepEqual(checks,[]);
   await p.selectOption("#net-view","ALL");
   for(const [i,count]of (isF?[153,24,24,24]:[141,22,22,22]).entries()){
    await p.click("[data-layer='"+i+"']");
    const n=await p.locator(".target[data-pin]:not([data-pin=''])").count();
    assert.equal(n,count);
    assert.equal(await p.locator("#board-toggle").isDisabled(),i===1||i===2);
    if(i===2)await shot("inner");
   }
   await p.check("#board-flip");
   assert.match(await p.locator("#plane-text").innerText(),/Back view/);
   await p.click("[data-layer='0']");
   await p.locator(".target[data-pin='U2.16']").dispatchEvent("click");
   assert.equal(await p.locator("#reading").innerText(),"No connection");
   assert.deepEqual(errors,[]);
   assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
   console.log("board_test.cjs",study,width,"px,",isF?34:30,"nets, all ports, four layers and open pin passed");
   await p.close();
  }
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
