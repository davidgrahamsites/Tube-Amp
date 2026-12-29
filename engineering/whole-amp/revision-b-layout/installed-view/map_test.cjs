/* Open the reader offline. Check every decoded current and each layer sum. */
const {createRequire}=require('node:module');
const {pathToFileURL}=require('node:url');
const assert=require('node:assert/strict'),path=require('node:path');
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS)('playwright');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.RENEGADE_CHROME,timeout:180000,
   args:['--disable-background-networking','--disable-sync','--disable-extensions']});
 try{
   const page=await browser.newPage({offline:true});
   const errors=[];
   page.on('pageerror',e=>errors.push(String(e)));
   page.on('console',e=>{if(e.type()==='error')errors.push(e.text())});
   page.setDefaultTimeout(120000);
   const wait=()=>page.locator('#inspector[data-ready="1"]').waitFor({state:'attached'});
   const choose=async(id,x)=>{await page.locator('#'+id).selectOption(x);await wait()};
   const text=id=>page.locator('#'+id).innerText();
   const capture=async(name)=>{
      await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done))));
      await page.locator('#view').screenshot({path:path.resolve(process.argv[2],name+'.png'),animations:'disabled'});
   };
   await page.setViewportSize({width:1220,height:980});
   await page.goto(pathToFileURL(path.resolve(__dirname,'../current-map.html')).href);
   await wait();
   assert.equal(await text('ohms'),'14.14 mΩ');
   await capture('current-main');
   const all=await page.evaluate(async()=>{
     const results={};
     for(const z of [window.matedCopper,window.filmCopper,window.audioCopper].filter(Boolean)){
       let tests=0,assigned=0,gaps=0,port=0,max=0;
       for(const [k,paths]of Object.entries(z.nets))for(const [name,rec]of Object.entries(paths)){
         for(const test of [true,false])for(const load of (test?['102']:z.order)){
           const value=await AmpFields.copper(rec,load,test);
           if(!value){
             if(test||rec.cases[load].A!==null)throw Error('Empty current '+name);
             gaps++;continue;
           }
           const layers=value.layers;
           const result=layers.map(()=>0);
           for(let i=0;i<value.q.length;i++)result[value.idx[i]>>>18]+=value.q[i];
           if(result.length!==z.layout[k].layers.length)throw Error('Wrong layer count');
           result.forEach((v,j)=>{
             if(!Number.isFinite(v)||Math.abs(v-layers[j])>1e-10)throw Error(k+'/'+name+' '+load+' '+j);
             max=Math.max(max,Math.abs(v-layers[j]));
           });
           if(test){tests++;if(rec.port)port++}else assigned++;
         }
       }
       results[z.model]={tests,assigned,gaps,port,max};
     }
     return results;
   });
   console.log('map_test.cjs complete decoded views',all);
   for(const [version,values]of Object.entries(all)){
     assert.equal(values.tests,266);assert.equal(values.gaps,126*24);assert.equal(values.assigned,140*24);assert.equal(values.port,32);
     await choose('version',version);
     for(const [id,k,l]of [['power','B_RAW',8],['main','DR_P3',6],['reverb','IN_AC',4]]){
       await choose('board',id);await choose('path',k);await choose('layer','0');
       assert.equal(await page.locator('#layerList tr').count(),l);
       await page.locator('#layerList button').last().click();await wait();
       assert.equal(await page.locator('#layer').inputValue(),String(l-1));
       await choose('layer','-1');
       await page.locator('#fit').click();await page.locator('#focus').click();
       await page.locator('#map').press('+');await page.locator('#map').press('0');
     }
     await choose('board','main');await choose('path','CLEAN_OUT');
     assert.equal(await text('loss'),'Unavailable');
     assert.equal(await text('peak'),'No operating map');
     await choose('mode','test');assert.notEqual(await text('loss'),'Unavailable');
     await choose('mode','operating');assert.equal(await text('loss'),'Unavailable');
     await choose('board','power');await choose('order','loss');
     assert.equal(await page.locator('#path').inputValue(),'B_RAW');
     await choose('path','B_RECT');
     await choose('load','325-drive-128');
     assert((await text('description')).includes('charge covariance'));
     await choose('order','name');
   }
   await choose('board','reverb');await choose('path','IN_AC');
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=1220));
   assert.deepEqual(errors,[]);
   console.log('map_test.cjs',Object.keys(all),'pass');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
