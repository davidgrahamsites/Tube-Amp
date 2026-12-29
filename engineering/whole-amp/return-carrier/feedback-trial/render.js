/* Render the single electrical overlay and its dense detail from the verified KiCad SVG. */
const path=require('node:path');
const {chromium}=require(path.join(require('node:os').homedir(),'.codex/skills/playwright-skill/node_modules/playwright'));
process.chdir(__dirname);
const source=require('node:fs').readFileSync('evidence/sheet.svg','utf8');
for (const token of ['U1B trial only','R219','R220','C148']) {
 if (!source.includes(token)) throw new Error('Missing trial drawing element '+token);
}
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try{
  const page=await browser.newPage({viewport:{width:1485,height:1050},offline:true});
  await page.goto(require('url').pathToFileURL(process.cwd()+'/index.html').href);
  await page.waitForFunction(()=>document.documentElement.dataset.mathReady==='true');
  console.log(await page.evaluate(()=>[window.readerMathErrors,document.documentElement.scrollWidth-innerWidth,document.querySelector('main p.critical').innerText,Array.from(document.querySelectorAll('img'),x=>[x.naturalWidth,x.naturalHeight])]));
  for(const [width,name] of [[1485,'full'],[2970,'detail']]){
    await page.setViewportSize({width,height:width*210/297});
    await page.evaluate(async()=>{const img=document.querySelector('img'); document.body.replaceChildren(img);document.body.style='margin:0;padding:0;max-width:none;background:black';img.style='width:100vw;height:100vh;max-height:none;max-width:none;display:block;filter:invert(1);background:white;';await img.decode()});
    await page.screenshot({path:'evidence/'+name+'.png',clip:name==='full'?undefined:{x:200,y:1080,width:1250,height:680}});
  }
 }finally{await browser.close();}
})()
