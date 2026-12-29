/* Verify the saved board against both cooling cases and every selected net. */
const assert=require('node:assert/strict');
const {createRequire}=require('node:module');
const {pathToFileURL}=require('node:url');
const path=require('node:path');
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS)('playwright');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.RENEGADE_CHROME,
     timeout:180000,args:['--disable-background-networking','--disable-sync','--disable-extensions']});
 try{
    const p=await browser.newPage({offline:true,viewport:{width:1420,height:1140}});
    p.setDefaultTimeout(60000);
    const errors=[];
    p.on('pageerror',x=>errors.push(String(x)));
    await p.goto(pathToFileURL(path.join(__dirname,'index.html')).href);
    await p.evaluate(()=>document.fonts.ready);
    const summary=await p.evaluate(()=>{
        const {info,pcb,refs,nets,fields,copper,N,nearestFinite,index}=window.GHeat;
        let sum=0,terms=0,tests=0;
        if(info.hardware_verified||info.release||!info.hold||info.board!==pcb.hash)throw Error('status');
        for(const n of nets){
            const q=copper(n);
            const total=q.layers.reduce((a,b)=>a+b)*1e-6;
            if(!(q.peak>0)||Math.abs(total-info.foil[n].watts)>1.e-10)throw Error('loss '+n);
            sum+=total;
            terms+=Object.keys(info.foil[n].amps).length;
        }
        if(Math.abs(info.copper_W-sum)>1e-10)throw Error('copper total');
        if(Math.abs(info.total-sum-Object.values(info.parts).reduce((a,b)=>a+b))>1e-9)throw Error('source');
        for(const [mode,s] of Object.entries(info.modes)){
            if(Math.abs(s.sinks.front+s.sinks.rear-info.total)>1e-7)throw Error('cooling');
            for(const [i,p] of s.peaks.entries()){
                const d=fields(mode,i);
                if(Math.abs(d.t[index(...p.xy_mm)]-p.peak_C)>.002)throw Error('peak');
                if(!!d.z!==(i<7))throw Error('missing flow layer');
                if(d.z){
                    const balance=d.z.reduce((a,b)=>a+b,0)/1e3;
                    const maxError=s.grids[i].z[0]*N*.5e-3;
                    if(Math.abs(balance-s.levels[i].net_W)>maxError)throw Error('through loss');
                }
                tests++;
            }
            for(const r of refs){
                const g=fields(mode,pcb.parts[r].pose[3]==='B'?7:0);
                const at=nearestFinite(r,g);
                if(!Number.isFinite(s.lands[r])||!Number.isFinite(g.t[at]))throw Error(r);
            }
        }
        if(document.body.scrollWidth>document.documentElement.clientWidth+1)throw Error('overflow');
        return [nets.length,info.missing.length,refs.length,terms,tests];
    });
    assert.deepEqual(summary,[31,146,284,194,16]);
    assert.match(await p.innerText('#maximum'),/85\.26/);
    await p.selectOption('#mode','open');
    assert.match(await p.innerText('#maximum'),/40\.10/);
    await p.selectOption('#z','7');
    assert.match(await p.innerText('#thru'),/last modeled/);
    await p.selectOption('#net','LO_P');
    assert.match(await p.innerText('#ports'),/J3.1\s+482.487/);
    await p.selectOption('#net','GND');
    assert.equal(await p.locator('#ports tr').count(),53);
    await p.selectOption('#ref','L1');
    assert.match(await p.innerText('#partSummary'),/59\.721/);
    await p.selectOption('#ref','U2');
    await p.selectOption('#mode','restricted');
    await p.selectOption('#net','OUTNL');
    await p.click('#locate');
    assert.equal(await p.inputValue('#z'),'0');
    assert.doesNotMatch(await p.innerText('#flow'),/NaN|undefined/);
    assert.equal(await p.locator('.katex-error').count(),0);
    if(process.argv[2])await p.locator('#flow').screenshot({path:path.join(process.argv[2],'g-thermal.png')});
    assert.deepEqual(errors,[]);
    console.log('flow_test.cjs',summary);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
