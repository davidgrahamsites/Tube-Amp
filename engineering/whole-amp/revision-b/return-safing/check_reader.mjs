/** Read only the local study with all network access disabled. */
import {createRequire} from 'node:module'
import {homedir} from 'node:os'
import {join} from 'node:path'
import {fileURLToPath} from 'node:url'
import {existsSync} from 'node:fs'
import assert from 'node:assert/strict'

const require=createRequire(join(homedir(),'.codex/skills/playwright-skill/package.json'))
const {chromium}=require('playwright')
const browser=await chromium.launch({headless:true,executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--disable-background-networking','--disable-gpu']})
const files=['index.html','fit.html','parts.html','logic.html','feed.html']
try {
  const context=await browser.newContext({offline:true})
  const page=await context.newPage()
  const errors=[]
  page.on('pageerror',err=>errors.push(err.message))
  page.on('requestfailed',req=>errors.push(req.url()))
  for(const file of files) {
    for(const width of [390,1280]) {
      await page.setViewportSize({width,height:860})
      await page.goto(new URL(file,import.meta.url).href)
      await page.waitForFunction(()=>document.documentElement.dataset.mathReady==='true',null,{timeout:3000})
      const check=await page.evaluate(async()=>{
        await document.fonts.ready
        const anchors=[...document.querySelectorAll('a')]
        const ids=[...document.querySelectorAll('[id]')].map(e=>e.id)
        return {
          math:document.querySelectorAll('.katex').length,
          failures:window.readerMathErrors,
          width:document.documentElement.scrollWidth,
          terms:document.querySelectorAll('#key ~ dl dt').length,
          malformed:anchors.filter(e=>e.getAttribute('href').startsWith('#')&&!ids.includes(e.hash.slice(1))).map(e=>e.href),
          links:anchors.map(e=>e.href).filter(url=>url.startsWith('file:')),
          duplicate:ids.filter((id,i)=>ids.indexOf(id)!==i),
          title:document.querySelector('h1').innerText,
          hold:/hold/i.test(document.querySelector('main').innerText)
        }
      })
      assert.ok(check.math>=4 && check.terms>=4 && check.hold,JSON.stringify(check))
      assert.ok(check.width<=width,check.title+' width '+check.width)
      for(const key of ['failures','malformed','duplicate'])assert.deepEqual(check[key],[])
      for(const link of check.links)assert.ok(existsSync(fileURLToPath(link)),link)
      assert.deepEqual(errors,[])
      console.log(file,width,check.math+' equations',check.terms+' terms',check.links.length+' local links')
    }
  }
} finally {
  await browser.close()
}
