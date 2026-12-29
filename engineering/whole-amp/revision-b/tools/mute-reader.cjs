'use strict'
const fs=require('node:fs')
const path=require('node:path')
const {createRequire}=require('node:module')
const {pathToFileURL}=require('node:url')
const assert=require('node:assert/strict')
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS||path.resolve('docs/engineering-reader/tools/package.json'))('playwright')
const rev=path.resolve(__dirname,'..')
const head=fs.readFileSync(path.join(rev,'interfaces/mute.csv'),'utf8').trim()
const record=Array.from({length:2001},(_,i)=>{
  const g=i<1770?16.25390-(i/10-20)*.004:18
  return [i/10,+(i>=200&&i<1770),+(i<500),+(i<510),+(i>=1850),i<550?3:.01,i<650?3:.01,g,g+.1].join(',')
})
async function test(browser,width){
  const page=await browser.newPage({viewport:{width,height:970}})
  const errors=[]
  page.on('pageerror',err=>errors.push(err.message))
  await page.route(/^https?:/,route=>route.abort())
  await page.goto(pathToFileURL(path.join(rev,'mute.html')).href)
  const field=n=>page.locator('[name="'+n+'"]')
  const check=()=>page.getByRole('button',{name:'Check capture'}).click()
  const msg=()=>page.locator('#message').textContent()
  const save=page.locator('#export')
  await check()
  assert.match(await msg(),/^Hold/)
  const values={id:'TEST/1',dt:0.5,dfloor:0.6}
  for(const lane of ['A','B'])Object.assign(values,{['v'+lane]:3,['r'+lane]:1000,['p'+lane]:10,['c'+lane]:12,
    ['i'+lane.toLowerCase()]:.055,['u'+lane.toLowerCase()]:.02,['reserve'+lane]:2.16,['resI'+lane]:147})
  for(const [n,v] of Object.entries(values))await field(n).fill(String(v))
  await field('fault').selectOption('both')
  await field('controls').check()
  await field('independent').check()
  await field('trace').setInputFiles({name:'practice.csv',mimeType:'text/csv',buffer:Buffer.from([head,...record].join('\n'))})
  await check()
  await page.waitForFunction(()=>document.querySelector('#message').dataset.state)
  assert.match(await msg(),/^Within/)
  assert.match(await page.locator('#reading').textContent(),/30.5000 µs/)
  const request=page.waitForEvent('download')
  await save.click()
  const dl=await request
  const receipt=JSON.parse(fs.readFileSync(await dl.path()))
  assert.equal(receipt.approved_for_power,false)
  assert.equal(receipt.source_filename,'practice.csv')
  assert.equal(receipt.inputs.pA,10)
  assert.equal(receipt.sides.length,2)
  assert.equal(dl.suggestedFilename(),'mute-TEST-1.json')
  await field('dt').fill('75')
  assert(await save.isDisabled())
  await check()
  await page.waitForFunction(()=>document.querySelector('#message').dataset.state)
  assert.match(await msg(),/^Hold/)
  await page.getByRole('button',{name:'Clear',exact:true}).click()
  assert(await save.isDisabled())
  assert.equal(await field('id').inputValue(),'')
  assert.deepEqual(errors,[])
  await page.close()
  return {width,checks:13}
}
;(async()=>{
  const browser=await chromium.launch({executablePath:process.env.RENEGADE_CHROME})
  try {
    const results=[]
    for(const w of [1210,390])results.push(await test(browser,w))
    console.log(results)
    fs.writeFileSync(path.join(rev,'evidence/mute-reader.json'),JSON.stringify({synthetic:true,results},null,2)+'\n')
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
