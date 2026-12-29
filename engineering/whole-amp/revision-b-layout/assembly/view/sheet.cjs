const {chromium}=process.env.PP?require('module').createRequire(process.env.PP)('playwright'):require('playwright');
const {pathToFileURL}=require('url'),path=require('path'),assert=require('assert/strict');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CH,headless:true});
 try{
  const page=await browser.newPage({viewport:{width:1450,height:700},deviceScaleFactor:1.5});
  await page.goto(pathToFileURL(path.resolve(__dirname,'gallery.html')).href);
  await page.evaluate(()=>Promise.all(Array.from(document.images,x=>x.decode())));
  assert.equal(await page.locator('a img').count(),6);
  console.log('sheet',await page.locator('main').boundingBox());
  if(process.argv.includes('--save'))await page.screenshot({path:path.resolve(__dirname,'..','evidence','all-boards.png'),fullPage:true});
  for(const width of [1450,1280,1115,1024]){
   await page.setViewportSize({width,height:800});
   assert.equal(await page.evaluate(()=>document.body.scrollWidth<=innerWidth),true);
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
