'use strict'
const fs=require('node:fs')
const path=require('node:path')
const {createRequire}=require('node:module')
const {pathToFileURL}=require('node:url')
const assert=require('node:assert/strict')
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS||path.resolve('docs/engineering-reader/tools/package.json'))('playwright')
const rev=path.resolve(__dirname,'..')
const {evaluate}=require('../signal/trim_bins.js')
const clean='A1,1000,1001,1\nB1,470,469,.75\nC1,820,820.2,.6\nD1,1500,1500,1'
const group=evaluate(clean)
assert(group.trialSetAvailable && group.baselineSetAvailable && !group.release)
assert.equal(group.trial.top[0].remaining_pF,1.925)
assert.deepEqual(group.trial.top[0].bounds_pF,[1468.25,1471.75])
assert.deepEqual(group.shunt.top[0].bounds_pF,[819.6,820.8])
const cases=[
  '','A,470,470,0','A,470,470,-1','A,470,470,1\na,820,820,1','A,470,470,.00001',
  'A,820,0,0.5','A,1000,1.0,1.1','A,1500,1.5n,1','A,472,473,.2','A,470,470',
  '<tag>,470,470,1',Array.from({length:201},(_,i)=>i+',820,820,1').join('\n')
]
for(const s of cases)assert(evaluate(s).error)
for(const dir of [1,-1]) {
  for(const [delta,pass] of [[0,true],[.0001,false]]){
    const edge=(820+dir*(1.55+delta)).toFixed(4)
    assert.equal(evaluate('C,820,'+edge+',.5').shunt.inside,Number(pass))
    const val=(470+dir*(2.675+delta)).toFixed(4)
    assert.equal(evaluate('A,1000,1000,.5\nB,470,'+val+',.5').trial.inside,Number(pass))
  }
}
assert(!evaluate('T,820,820,.05').trialSetAvailable)
assert(!evaluate(clean.replace('1001,1','1001,3')).trialSetAvailable)
assert.deepEqual(evaluate('B,470,465,.1\nC,820,820,.5').excluded,['B'])
assert.equal(evaluate(clean+'\nA2,1000,1001,.2').trial.top[0].ids[0],'A2')
assert.equal(evaluate(clean+'\nA2,1000,1001,.2').trial.inside,2)
async function test(browser,width){
  const page=await browser.newPage({viewport:{width,height:900}})
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  await page.route(/^https?:/,route=>route.abort())
  await page.goto(pathToFileURL(path.join(rev,'grading.html')).href)
  const box=page.locator('#measure'),save=page.locator('#export')
  const msg=()=>page.locator('#bin-result').textContent()
  assert(await save.isDisabled())
  await box.fill(clean)
  assert.match(await msg(),/1\.925/)
  assert.match(await msg(),/A1 \+ B1/)
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true)
  const [dl]=await Promise.all([page.waitForEvent('download'),save.click()])
  const record=JSON.parse(fs.readFileSync(await dl.path(),'utf8'))
  assert.equal(record.hardwareApproved,false)
  assert.deepEqual(record.selection,group)
  await box.fill(clean+'\nA1,1000,1000,1')
  assert.match(await msg(),/once/)
  assert(await save.isDisabled())
  await box.fill(clean.replace('1001,1','1001,3'))
  assert.match(await msg(),/No complete/)
  await page.locator('#clear').click()
  assert.equal(await box.inputValue(),'')
  assert(await save.isDisabled())
  assert.equal(await page.locator('.katex-error').count(),0)
  assert.deepEqual(errors,[])
  await page.close()
  return {width,exported:true,stale_removed:true,clear:true}
}
;(async()=>{
  const browser=await chromium.launch({executablePath:process.env.RENEGADE_CHROME})
  try{
    const results=[]
    for(const w of [1210,390])results.push(await test(browser,w))
    const doc={practice:true,hardware_verified:false,release:false,invalid:cases.length,boundary:8,results}
    fs.writeFileSync(path.join(rev,'evidence/trim-bins.json'),JSON.stringify(doc,null,2)+'\n')
    console.log(doc)
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
