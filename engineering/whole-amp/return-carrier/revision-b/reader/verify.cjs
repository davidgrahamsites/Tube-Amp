/* Offline acceptance test. Use a temporary headless shell and one tab at a time. */
const {createRequire}=require("node:module"),{pathToFileURL,fileURLToPath}=require("node:url");
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {createHash}=require("node:crypto");
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS)("playwright");
const exe=process.env.RENEGADE_HEADLESS_SHELL;
assert.equal(path.basename(exe),"chrome-headless-shell");
const pagePath=path.join(__dirname,"../../candidate.html");
const sha=p=>createHash("sha256").update(fs.readFileSync(p)).digest("hex");

async function verify(browser,width) {
  const p=await browser.newPage({offline:true,viewport:{width,height:1040},hasTouch:width<500});
  p.setDefaultTimeout(12000);
  const errors=[];p.on("pageerror",e=>errors.push(e.message));
  await p.goto(pathToFileURL(pagePath).href);
  await p.waitForSelector("#board-vector path[data-pin='R15.1']");
  await p.evaluate(async()=>{await document.fonts.ready});
  const card=p.locator("#copper");
  const capture=async tag=>{
    if(process.argv.includes("--inspect")) {
      const bytes=await card.screenshot({type:"jpeg",quality:72});
      console.log("IMAGE "+width+" "+tag+" "+bytes.toString("base64"));
    }
  };
  const summary=await p.evaluate(()=>{
    const b=window.T05B,front=document.getElementById("board-vector");
    return {pins:Object.keys(b.pads).length,parts:Object.keys(b.parts).length,board:b.board,seal:b.seal,
      links:Object.values(b.nets).reduce((s,t)=>s+t.length-1,0),equations:document.querySelectorAll(".katex").length,
      katex:window.readerMathErrors,issues:document.querySelectorAll(".katex-error").length,
      traces:front.querySelectorAll("line.hit").length,vias:front.querySelectorAll("circle[data-net]").length,
      refs:front.querySelectorAll("path[data-pin]:not([data-pin=''])").length,
      pictures:[...document.images].filter(i=>i.naturalWidth>1).length,
      files:[...document.querySelectorAll("a[href],link[href],img[src],script[src]")].map(n=>n.href||n.src),
      page:document.documentElement.scrollWidth,markers:front.querySelectorAll("circle.marker").length};
  });
  assert.equal(summary.board,sha(path.join(__dirname,"../board/T05_Return.kicad_pcb")));
  assert.equal(summary.seal,sha(path.join(__dirname,"../evidence/seal.json")));
  assert.deepEqual([summary.parts,summary.pins,summary.links,summary.traces,summary.refs,summary.vias,summary.markers,summary.pictures],[61,145,114,204,145,63,6,5]);
  assert.equal(summary.issues,0);assert.deepEqual(summary.katex,[]);assert.ok(summary.equations>=2);
  assert.ok(summary.page<=width+1);
  for(const url of summary.files) {
    const u=new URL(url);assert.equal(u.protocol,"file:");
    const local=fileURLToPath(u);assert.ok(fs.existsSync(local),local);
    if(u.hash)assert.ok(fs.readFileSync(local,"utf8").includes('id="'+u.hash.slice(1)+'"'),url);
  }
  assert.equal(await p.locator("#net option").count(),34);
  assert.equal(await p.locator("#part option").count(),62);
  if(width===390)await capture("board");
  const click=sel=>width<500?p.tap(sel):p.click(sel);
  const route=()=>p.inputValue("#net");
  for(const [layer,name,count]of [[1,"GND",0],[2,"BENCH_15V",0],[3,"GND",1],[0,"CHANGES",1]]) {
    await click("button[data-layer='"+layer+"']");
    assert.equal(await route(),name);assert.equal(await p.locator("#board-vector .silk").count(),count);
    assert.equal(await p.locator("#board-vector line.hit").count(),layer?0:204);
    if(layer)assert.equal(await p.locator("#board-vector path.hit[data-pin=''][data-net='"+name+"']").count(),1);
    assert.equal(await p.isChecked("#flip"),layer===3);
    assert.match(await p.innerText("#surface"),[1,2].includes(layer)?/18 µm/:/70 µm/);
  }
  await click("#ink");assert.equal(await p.locator(".silk").count(),0);await click("#ink");
  await p.selectOption("#part","R15");assert.equal(await route(),"MUTE");
  assert.match(await p.innerText("#about"),/C2692823/);
  await click("#pins [data-pick='R15.2']");assert.equal(await route(),"GND");
  await p.selectOption("#part","R16");assert.equal(await route(),"MODE_BD");
  const probe=()=>p.locator("#viewport").evaluate(el=>[el.scrollWidth,el.scrollLeft,el.scrollTop]);
  const r16=await probe();
  await click("button[data-layer='2']");
  assert.deepEqual(await probe(),r16);
  const through=await p.locator("circle[data-net='GND'][cx='150.475'][cy='88.62']").evaluate(v=>{
    const c=v.getBoundingClientRect(),edge=document.getElementById("viewport").getBoundingClientRect();
    return c.top>=edge.top&&c.bottom<=edge.bottom&&c.left>=edge.left&&c.right<=edge.right;
  });
  assert.ok(through);
  await click("button[data-layer='0']");
  assert.equal(await route(),"MODE_BD");
  await click("#contacts [data-pick='U2.1']");assert.equal(await p.inputValue("#part"),"U2");
  assert.equal(await p.locator("#pins button").count(),33);
  await click("#pins [data-pick='U2.16']");assert.equal(await route(),"NC");
  assert.match(await p.innerText("#route"),/Intentional open/);
  await p.selectOption("#net","PAIR");await click("#reset");
  await click("#board-vector [data-pin='U2.23']");assert.equal(await route(),"OUTPL");
  await click("#contacts [data-pick='L1.1']");await click("#pins [data-pick='L1.2']");
  assert.equal(await route(),"LO_P");assert.match(await p.innerText("#contacts"),/J3.1/);
  await click("#fit");assert.ok(await p.locator("#viewport").evaluate(el=>el.scrollWidth>el.clientWidth));
  await click("#flip");assert.match(await p.innerText("#surface"),/Back view/);await click("#flip");
  await click("#reset");await click("#plus");assert.equal(await p.isDisabled("#minus"),false);
  await click("#minus");assert.equal(await p.isDisabled("#minus"),true);
  await p.selectOption("#part","L2");assert.equal(await route(),"OUTNL");
  await click("#pins [data-pick='L2.2']");assert.equal(await route(),"LO_N");
  assert.match(await p.innerText("#contacts"),/J3.2/);
  await click("[data-jump='R4.1']");assert.match(await p.innerText("#focus-title"),/5.10k/);
  await p.selectOption("#part","H1");assert.match(await p.innerText("#route"),/unplated/);
  const checks=await p.evaluate(()=>{
    const b=window.T05B;
    function use(id,value) {
      const node=document.getElementById(id);node.value=value;node.dispatchEvent(new Event("change"));
      if(document.documentElement.scrollWidth>window.innerWidth+1)throw Error("Overflow "+value);
    }
    for(const [name,pins]of Object.entries(b.nets)) {
      use("net",name);
      if(document.querySelectorAll("#contacts button").length!==pins.length)throw Error(name);
    }
    for(const [ref,meta]of Object.entries(b.parts)) {
      use("part",ref);
      if(document.querySelectorAll("#pins button").length!==Object.keys(meta.pads).length)throw Error(ref);
    }
    return {routes:Object.keys(b.nets).length,refs:Object.keys(b.parts).length};
  });
  assert.deepEqual(errors,[]);
  await p.close();
  return {width,links:summary.files.length,equations:summary.equations,checked:checks};
}
(async()=>{
  const b=await chromium.launch({headless:true,executablePath:exe,timeout:100000,args:["--disable-background-networking","--disable-sync","--disable-extensions","--renderer-process-limit=1"]});
  const results=[];
  try{for(const width of [1210,390])results.push(await verify(b,width))}
  finally{await b.close()}
  const receipt={status:"PASS",hardware_verified:false,release:false,viewports:results,
    sha256:Object.fromEntries(["../../candidate.html","../evidence/seal.json","evidence/copper.js","vectors.py","board.css","inspect.js","draw.js","verify.cjs"].map(f=>[f,sha(path.join(__dirname,f))]))};
  fs.writeFileSync(path.join(__dirname,"evidence/reader.json"),JSON.stringify(receipt,null,2)+"\n");
  console.log("PASS",JSON.stringify(results));
})().catch(e=>{console.error(e);process.exitCode=1});
