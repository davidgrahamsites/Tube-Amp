/* Analytical signals and an offline worksheet. All data here are synthetic. */
"use strict";
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const {createRequire}=require("node:module");
const {pathToFileURL}=require("node:url");
const {createHash}=require("node:crypto");
const wave=require("../signal/loose_wave.js");
const root=path.resolve(__dirname,"..");
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS||path.resolve("docs/engineering-reader/tools/package.json"))("playwright");
function series(n,cycles,fn) {
  const lines=[];
  for(let i=0;i<n;i++) {
    const v=fn(2*Math.PI*cycles*i/n);
    if (!i) lines.push(v.length===2?"time_s,ch1_V,ch2_V":"time_s,ch1_V");
    lines.push([((i-n/2)*cycles/(n*1000)).toExponential(13),...v].join(","));
  }
  return "\uFEFF"+lines.join("\r\n")+"\r\n";
}
const input=series(137,3,t=>[.1*Math.SQRT2*Math.sin(t)]);
const level=series(600,6,t=>[.79*Math.SQRT2*Math.sin(t),-.79*Math.SQRT2*Math.sin(t)]);
const pair=series(203,5,t=>[Math.sin(t),Math.sin(t)]);
const bad=level.split("\r\n");
function check(){
  const close=(a,b)=>assert(Math.abs(a-b)<1.e-11,a+" versus "+b);
  const r=wave.analyze(input,"input");
  close(r.rms_V,.1);
  close(r.fundamental_rms_V,.1);
  close(r.mean_V,0);
  close(r.other_rms_V,0);
  assert.equal(r.samples,137);
  assert.equal(r.cycles,3);
  close(wave.analyze(pair,"pair").rms_V,0);
  const opp=wave.analyze(level,"loaded");
  close(opp.ch1_rms_V,.79);
  close(opp.ch2_rms_V,.79);
  close(opp.rms_V,1.58);
  close(opp.ac_rms_V,1.58);
  close(opp.fundamental_rms_V,1.58);
  let signals=3;
  for (const shift of [0,.1,.5,Math.PI/2,2.2,Math.PI]) {
    for (const count of [149,200,501,2037]) {
      const source=series(count,4,t=>[.7+2.2*Math.cos(t)+.27*Math.sin(3*t),.5+1.5*Math.cos(t+shift)]);
      const q=wave.analyze(source,"loaded");
      const a=(2.2**2+1.5**2-2*2.2*1.5*Math.cos(shift))/2;
      close(q.mean_V,.2);
      close(q.fundamental_rms_V,Math.sqrt(a));
      close(q.other_rms_V,.27/Math.SQRT2);
      close(q.ac_rms_V,Math.sqrt(a+.27**2/2));
      close(q.rms_V,Math.sqrt(a+.27**2/2+.2**2));
      assert(!q.hardware_verified&&!q.release);
      signals++;
    }
  }
  function changed(i,value){const v=bad.slice();v[i]=value;return v.join("\n");}
  const invalid=[
    ["", "pair"],[level,"other"],[input,"loaded"],[level,"input"],
    ["index,ch1_raw_code\n0,127\n1,123","loaded"],
    [level.replace("ch2_V","ch2_mV"),"pair"],
    [changed(2,bad[1]),"loaded"],[changed(40,""),"pair"],
    [changed(2,"1,1"),"loaded"],[changed(2,"1,1,1,1"),"loaded"],
    [changed(2,"0,NaN,1"),"loaded"],[changed(2,"1e200,1,0"),"pair"],
    [changed(2,"-0.00299,0,1e999"),"loaded"],[changed(2,"-0.00299,,0"),"loaded"],
    [changed(2,"-0.00299,0x88,0"),"pair"],[changed(2,"-0.00299,1e200,0"),"pair"],
    [bad.slice(0,-2).join("\n"),"pair"],[level+"0.003,0,0","pair"],
    [changed(8,"-0.002928,0,0"),"pair"],[series(20,10,t=>[Math.sin(t)]),"input"]
  ];
  for (const args of invalid)assert.throws(()=>wave.analyze(...args));
  return {signals,rejections:invalid.length,opposite_V:opp.rms_V};
}
async function open(browser,width) {
  const page=await browser.newPage({viewport:{width,height:960}});
  const errors=[];
  page.on("pageerror",e=>errors.push(e.message));
  await page.route(/^https?:/,r=>r.abort());
  await page.goto(pathToFileURL(path.join(root,"loose.html")).href+"#wave");
  const form=()=>page.locator("#rig").evaluate(f=>JSON.stringify(Array.from(f.elements,e=>[e.value,e.checked])));
  const before=await form();
  const mode=page.locator("#wave-mode"), note=page.locator("#wave-note"), panel=page.locator("#wave-panel");
  const rows=page.locator("#wave-rows");
  const read=async text=>{
    await page.locator("#wave-file").setInputFiles({name:"test.csv",mimeType:"text/csv",buffer:Buffer.from(text)});
    await note.filter({hasText:/test.csv|Hold\./}).waitFor();
  };
  await page.locator("#wave-practice").click();
  assert.match(await rows.textContent(),/P minus B RMS1\.580000 V/);
  assert.match(await note.textContent(),/Practice only/);
  assert.equal(await page.locator("#wave-chart polyline").count(),3);
  assert.match(await page.locator("#wave-rows .wave-main").textContent(),/^P minus B RMS/);
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  if (process.env.RENEGADE_PREVIEW) {
    await page.locator("#wave").screenshot({path:path.join(process.env.RENEGADE_PREVIEW,"sample-"+width+".png")});
  }
  await mode.selectOption("pair");
  assert(await panel.isHidden());
  await read(pair);
  assert.match(await rows.textContent(),/Pair residual RMS0\.000000 mV/);
  await read(input);
  assert(await panel.isHidden());
  assert.equal(await rows.textContent(),"");
  await mode.selectOption("input");
  await read(input);
  assert.match(await rows.textContent(),/Input RMS100\.0000 mV/);
  assert.equal(await page.locator("#wave-chart polyline").count(),1);
  assert.match(await page.locator("#wave-rows .wave-main").textContent(),/^Input RMS/);
  await mode.selectOption("loaded");
  await read(level);
  assert.match(await rows.textContent(),/P minus B RMS1\.580000 V/);
  await page.locator("#wave-clear").click();
  assert(await panel.isHidden());
  assert.equal(await form(),before);
  assert(await page.locator("#save").isDisabled());
  await page.locator("#wave summary").click();
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  assert.equal(await page.locator(".katex-error").count(),0);
  assert.deepEqual(errors,[]);
  await page.close();
  return {width,manual_fields_unchanged:true,bad_input_cleared:true};
}
(async()=>{
  const analytical=check();
  const browser=await chromium.launch({executablePath:process.env.RENEGADE_CHROME});
  try{
    const views=[];
    for (const w of [1210,390])views.push(await open(browser,w));
    const files=["signal/loose_wave.js","tools/loose_wave_view.js","tools/loose_wave_test.cjs","loose.html"];
    const hashes=Object.fromEntries(files.map(f=>[f,createHash("sha256").update(fs.readFileSync(path.join(root,f))).digest("hex")]));
    const doc={synthetic:true,hardware_verified:false,release:false,analytical,views,hashes};
    const output=path.join(root,"evidence/loose-wave.json");
    const s=JSON.stringify(doc,null,2)+"\n";
    assert(["--write","--check"].includes(process.argv[2]));
    if (process.argv[2]==="--write")fs.writeFileSync(output,s);
    assert.equal(fs.readFileSync(output,"utf8"),s);
    console.log(analytical,views);
  }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
