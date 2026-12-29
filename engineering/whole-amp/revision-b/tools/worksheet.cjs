// Check the operator worksheet offline. Never start playback or contact the instruments.
const fs = require('node:fs')
const path = require('node:path')
const assert = require('node:assert/strict')
const { createRequire } = require('node:module')
const { pathToFileURL } = require('node:url')
const required = createRequire(process.env.RENEGADE_READER_DEPS || path.resolve('docs/engineering-reader/tools/package.json'))
const { chromium } = required('playwright')
const sheet = path.resolve('engineering/component-selection/current-build/1608a-bench-parts.html')

async function check(browser, width) {
  const page = await browser.newPage({ viewport: {width, height: 980} })
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.route(/^https?:/, route => route.abort())
  await page.goto(pathToFileURL(sheet).href + '#mable-readings')
  const field = name => page.locator('#mable-' + name)
  const fill = (name, value) => field(name).fill(String(value))
  const form = field('reading-form')
  const steady = field('steady')
  const result = () => field('result').textContent()
  const tests = []
  async function held(title, pattern) {
    assert.equal(await field('copy').isDisabled(), true)
    assert.equal(await field('download').isDisabled(), true)
    if (pattern) assert.match(await field('decision').textContent(), pattern)
    tests.push(title)
  }
  await held('empty')
  for (const [key,value] of Object.entries({
    unit:'OFFLINE EXAMPLE',p1:171,p2:172,'p1-limit':.6,'p2-limit':.5,
    'load-ohm':50,'load-ohm-limit':.01,cap:'Practice only',meter:'Example',
    before:100,'before-limit':.5,after:100,'after-limit':.5,high:1.58,'high-limit':.01
  })) await fill(key,value)
  await field('end').selectOption('P1')
  await field('load').selectOption({index:2})
  await field('tap').check()
  await steady.check()
  await held('overlap',/overlap/)
  await fill('p2-limit',.4)
  await held('touch',/overlap/)
  await fill('p2-limit',.39)
  await held('invalidate on change')
  await steady.check()
  assert.match(await result(),/Gain before  15.8 V\/V.*after  15.8/)
  assert.match(await result(),/Gain range with reading errors  15.6219–15.9799/)
  tests.push('parallel gain interval')
  await field('end').selectOption('P2')
  await steady.check()
  await held('wrong end',/Use P1/)
  await fill('p1',174)
  await fill('load-ohm',49.50)
  await steady.check()
  await held('pair crosses minimum',/Recheck the load/)
  await fill('load-ohm',49.51)
  await steady.check()
  assert.match(await result(),/Selected P2/)
  tests.push('pair exact minimum')
  await field('load').selectOption({index:1})
  await steady.check()
  await held('single wrong range',/Recheck the load/)
  for (const value of [49.8601,49.9399]) {
    await fill('load-ohm',value)
    await steady.check()
    assert.match(await result(),/Gain range/)
    tests.push('single edge ' + value)
  }
  await fill('after',98)
  await steady.check()
  assert.match(await result(),/HOLD.*input change/)
  tests.push('drift')
  await fill('before',98)
  await steady.check()
  assert.match(await result(),/HOLD.*100 mV RMS/)
  tests.push('wrong target')
  await fill('high',0)
  await steady.check()
  await held('zero output')
  await fill('high',1.58)
  await fill('before',100)
  await fill('after',100)
  await steady.check()
  const get = page.waitForEvent('download')
  await field('download').click()
  const saved = await get
  assert.equal(fs.readFileSync(await saved.path(),'utf8').trim(),(await result()).trim())
  await saved.delete()
  tests.push('saved plain text')
  assert.equal(await form.evaluate(e => e.scrollWidth <= e.clientWidth + 1), true)
  assert.equal(await page.evaluate(() => [...document.querySelectorAll('audio')].every(a=>a.paused)), true)
  assert.deepEqual(errors, [])
  if (process.argv[2]) await form.screenshot({path:path.join(process.argv[2],'worksheet-'+width+'.png')})
  await page.close()
  return {width, tests}
}

async function main() {
  const browser = await chromium.launch({headless:true, executablePath:process.env.RENEGADE_CHROME})
  try {
    const rows=[]
    for (const width of [1210,390]) rows.push(await check(browser,width))
    const evidence = {hardware_verified:false, source:'Synthetic form data. Playback disabled.',rows}
    fs.writeFileSync(path.join(__dirname,'../evidence/worksheet.json'),JSON.stringify(evidence,null,2)+'\n')
    console.log(rows.map(r=>[r.width,r.tests.length]))
  } finally { await browser.close() }
}
main().catch(err=>{console.error(err);process.exitCode=1})
