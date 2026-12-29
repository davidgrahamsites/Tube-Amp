'use strict'
const fs=require('node:fs')
const path=require('node:path')
const {createRequire}=require('node:module')
const {pathToFileURL}=require('node:url')
const assert=require('node:assert/strict')
const {chromium}=createRequire(process.env.RENEGADE_READER_DEPS||path.resolve('docs/engineering-reader/tools/package.json'))('playwright')
const rev=path.resolve(__dirname,'..')
const {evaluate}=require('../signal/loose_record.js')
const base={
  sample:'PRACTICE MAT',meter:'TEST meter',p1:'161.2',p1U:'.5',p2:'181.4',p2U:'.5',loose:true,end:'P1',
  kind:'parallel',load:'50',loadU:'.5',cap:'practice only 2.7 nF',fitted:true,
  channel:'CH1',display:'High Z',probes:'A and B simulated',reference:'Practice only',
  ground:true,pair:true,a:'100',aU:'.5',y:'1.58',yU:'.01',b:'100',bU:'.5',differential:true,steady:true
}
const cases=[
  [{},'reading'],[{p2:'159',end:'P2'},'reading'],[{p2:'162.2'},'resistance'],
  [{p2:'161'},'resistance'],[{p1U:'0'},'resistance'],[{p1U:'-1'},'resistance'],
  [{loose:false},'resistance'],[{end:'P2'},'load'],[{kind:'single',load:'49.9',loadU:'.0499'},'reading'],
  [{kind:'single',load:'49.9',loadU:'.05'},'load'],[{load:'49.5'},'load'],[{load:'49.5001',loadU:'.0001'},'reading'],
  [{load:'50.4999',loadU:'.0001'},'reading'],[{load:'50000'},'load'],[{ground:false},'instrument'],
  [{pair:false},'instrument'],[{reference:''},'instrument'],[{differential:false},'waveforms'],
  [{a:'.1',aU:'.001'},'waveforms'],[{y:'0'},'waveforms'],[{y:'2,9'},'waveforms'],
  [{b:'101.01'},'waveforms'],[{a:'100.8',b:'100.9'},'waveforms'],[{a:'99.5',b:'100.5'},'reading'],
  [{steady:false},'waveforms'],[{aU:'100'},'waveforms'],[{yU:Infinity},'waveforms'],[{kind:'toString'},'load']
]
for (const [edit,step] of cases) {
  const r=evaluate({...base,...edit})
  assert.equal(r.step,step,JSON.stringify(edit))
  assert.equal(r.release,false)
  assert.equal(r.valid,step==='reading')
}
const practice=evaluate(base)
assert.deepEqual(practice.range,[1570/100.5,1590/99.5])
assert.deepEqual(practice.ratios,[15.8,15.8])
async function test(browser,width){
  const page=await browser.newPage({viewport:{width,height:980}})
  const errors=[]
  page.on('pageerror',err=>errors.push(err.message))
  await page.route(/^https?:/,route=>route.abort())
  await page.goto(pathToFileURL(path.join(rev,'loose.html')).href)
  const name=k=>page.locator('[name="'+k+'"]')
  const text=id=>page.locator('#'+id).textContent()
  const ready=()=>page.locator('#result').getAttribute('data-ready')
  const save=page.locator('#save')
  assert(await save.isDisabled())
  assert.equal(await ready(),'false')
  async function download(){
    const [dl]=await Promise.all([page.waitForEvent('download'),save.click()])
    return JSON.parse(fs.readFileSync(await dl.path(),'utf8'))
  }
  for(const [k,v] of Object.entries(base)){
    const e=name(k)
    if (v===true) await e.check()
    else if(['kind','end','channel','display'].includes(k)) await e.selectOption(v)
    else await e.fill(v)
    if(k==='loose'){
      const partial=await download()
      assert.equal(partial.result.step,'load')
      assert.equal(partial.readings.y,'')
      assert.equal(partial.hardwareApproved,false)
    }
  }
  assert.equal(await text('chosen'),'P1')
  assert.equal(await text('span'),'15.6218 to 15.9799 V/V')
  assert.equal(await ready(),'true')
  const stored=await download()
  assert.deepEqual(stored.readings,base)
  assert.deepEqual(stored.result,practice)
  assert.equal(stored.hardwareApproved,false)
  await name('p2').fill('162.2')
  assert.equal(await ready(),'false')
  assert.equal(await text('chosen'),'Open')
  assert.equal(await text('span'),'Open')
  for (const [k,v] of Object.entries(base)) if(v===true)assert(!await name(k).isChecked())
  const input=page.locator('#import')
  const put=obj=>input.setInputFiles({name:'draft.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(obj))})
  await put({...stored,units:{...stored.units,y:'mV RMS'}})
  await page.locator('#saved').filter({hasText:'Cannot use'}).waitFor()
  assert.equal(await name('p2').inputValue(),'162.2')
  page.once('dialog',d=>d.accept())
  await put({...stored,result:{release:true},hardwareApproved:true})
  await page.locator('#saved').filter({hasText:'Loaded a local draft'}).waitFor()
  assert.equal(await name('p2').inputValue(),base.p2)
  assert.equal(await ready(),'false')
  for (const [k,v] of Object.entries(base)) if(v===true)await name(k).check()
  assert.equal(await ready(),'true')
  await name('b').fill('102')
  await name('differential').check()
  await name('steady').check()
  assert.match(await text('decision'),/exceeds/)
  assert.equal(await ready(),'false')
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true)
  assert.equal(await page.locator('.katex-error').count(),0)
  assert(await page.locator('.katex').count()>=6)
  assert.deepEqual(errors,[])
  await page.close()
  return {width,partial:true,full:true,invalidate:true,reject_unit_change:true,restore_requires_checks:true,drift_hold:true}
}
;(async()=>{
  const browser=await chromium.launch({executablePath:process.env.RENEGADE_CHROME})
  try{
    const results=[]
    for (const w of [1210,390])results.push(await test(browser,w))
    const report={practice:true,hardware_verified:false,release:false,rule_cases:cases.length,results}
    fs.writeFileSync(path.join(rev,'evidence/loose-reader.json'),JSON.stringify(report,null,2)+'\n')
    console.log(report)
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
