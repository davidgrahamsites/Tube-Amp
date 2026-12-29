const assert=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs');
const {createRequire}=require('node:module'),{pathToFileURL,fileURLToPath}=require('node:url');
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS)('playwright');
(async()=>{
const b=await chromium.launch({headless:true,executablePath:process.env.RENEGADE_CHROME});
try{
 const p=await b.newPage({offline:true,viewport:{width:1360,height:960}});
 const errors=[];p.on('pageerror',e=>errors.push(e.message));
 await p.goto(pathToFileURL(path.resolve(__dirname,'index.html')).href);
 await p.evaluate(()=>document.fonts.ready);
 assert.equal(await p.locator('#matches tr').count(),23);
 await p.uncheck('#only');
 assert.equal(await p.locator('#matches tr').count(),449);
 for(const [q,answer]of [['R605','empty'],['J1011','430450414'],['R146','200k'],['JR7','WET_ENABLE'],['R551','1M']]){
   await p.fill('#query',q);await p.getByRole('button',{name:q,exact:true}).click();
   assert.ok((await p.innerText('#detail')).includes(answer),q);
 }
 for(const [board,n]of [['power',6],['main',4],['reverb',4]]){
    await p.selectOption('#face',board);assert.equal(await p.locator('#room tr').count(),n);
 }
 await p.selectOption('#face','power');await p.locator('#dia').press('End');
 assert.match(await p.innerText('#room'),/Interference/);
 assert.equal(await p.locator('.katex-error').count(),0);
 assert.deepEqual(errors,[]);
 const links=await p.evaluate(()=>[...document.links].map(x=>x.href));
 for(const href of links.filter(x=>x.startsWith('file:'))){
    const q=new URL(href),f=fileURLToPath(q);assert.ok(fs.existsSync(f),f);
    if(q.hash&&f.endsWith('.html'))assert.ok(fs.readFileSync(f,'utf8').includes('id="'+q.hash.slice(1)+'"'),href);
 }
 assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth),1360);
 console.log('check_reader.cjs',links.length,'links, 449 parts, five reference lookups, all three board views, oversize rejection.');
}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
