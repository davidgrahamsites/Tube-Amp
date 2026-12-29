/* Exercise the board finder offline and check winding isolation and the two-sided view. */
const assert=require('node:assert/strict');
const {createRequire}=require('node:module');
const {pathToFileURL}=require('node:url');
const path=require('node:path');
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS)('playwright');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.RENEGADE_CHROME,timeout:180000,
     args:['--disable-background-networking','--disable-sync','--disable-extensions']});
 try{
    const p=await browser.newPage({offline:true,viewport:{width:1380,height:1100}});
    p.setDefaultTimeout(60000);
    const errors=[];
    p.on('pageerror',x=>errors.push(String(x)));
    await p.goto(pathToFileURL(path.join(__dirname,'../index.html')).href);
    await p.evaluate(()=>document.fonts.ready);
    const m=await p.evaluate(()=>{
        const {b,refs,names,planes,endpoints,camera,hit,visible}=window.GModel;
        let count=0;
        for(const name of names){
            const paths=endpoints(name);
            if(paths.length<2)throw Error(name);
            count+=paths.length;
        }
        for(const r of refs) {
            const q=b.parts[r],back=q.pose[3]==='B';
            const a=camera(r,true,back,2400,1450);
            const [x,y,u,v]=q.area;
            const px=(x+u)*a.sx/2+a.tx,py=(y+v)*a.scale/2+a.ty;
            if(px<0||px>2400||py<0||py>1450||!visible(q,back?7:0))throw Error(r);
            if(!hit((x+u)/2,(y+v)/2,back?7:0))throw Error('hit '+r);
        }
        const j3=camera('J3',false,true,2400,1450);
        if(j3.tx+b.parts.J3.pose[0]*j3.sx>400)throw Error('mirror');
        if(planes.some(z=>z.z<0))throw Error('layer');
        return [refs.length,names.length,count,planes.length,endpoints('LO_P'),endpoints('LO_N'),
           b.parts.U5.pads.length,document.querySelectorAll('.katex-error').length];
    });
    assert.deepEqual(m,[288,177,781,5,['C17.1','J3.1','L1.2'],['C18.1','J3.2','L2.2'],14,0]);
    for(const z of ['0','1','2','3','4','5','6','7','-1']){
        await p.selectOption('#layer',z);
        assert.equal(await p.inputValue('#layer'),z);
    }
    await p.click('button[data-signal="LO_N"]');
    assert.equal(await p.inputValue('#net'),'LO_N');
    await p.getByRole('button',{name:'L2.2',exact:true}).click();
    assert.equal(await p.inputValue('#ref'),'L2');
    await p.selectOption('#ref','U10');
    await p.click('#pinBar button:nth-child(2)');
    assert.equal(await p.inputValue('#net'),'IOUT');
    assert.equal(await p.locator('#nodes button').count(),5);
    await p.check('#back');await p.check('#zoom');
    await p.click('#resetBoard');
    assert.equal(await p.inputValue('#ref'),'U5');
    assert.deepEqual(errors,[]);
    if(process.argv[2])await p.locator('#board').screenshot({path:process.argv[2]});
    console.log('check_map.cjs',m.slice(0,4),'9 layer selections, 2 winding groups and 5 OUT nodes');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
