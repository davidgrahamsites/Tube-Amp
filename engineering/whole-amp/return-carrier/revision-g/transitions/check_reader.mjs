/** Inspect one offline desktop rendering and its file links. */
import {createRequire} from 'node:module'
import {homedir} from 'node:os'
import {join} from 'node:path'
import {fileURLToPath} from 'node:url'
import {existsSync} from 'node:fs'
import assert from 'node:assert/strict'
const require=createRequire(join(homedir(),'.codex/skills/playwright-skill/package.json'))
const {chromium}=require('playwright')
const browser=await chromium.launch({headless:true,executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--disable-background-networking','--disable-gpu']})
try {
 const ctx=await browser.newContext({offline:true})
 const page=await ctx.newPage()
 const errors=[]
 page.on('pageerror',e=>errors.push(e.message))
 page.on('requestfailed',r=>errors.push(r.url()))
 await page.goto(new URL('index.html',import.meta.url).href)
 await page.waitForFunction(()=>document.documentElement.dataset.mathReady==='true',null,{timeout:5000})
 const view=await page.evaluate(async()=>{
  await document.fonts.ready
  const links=[...document.querySelectorAll('a')]
  return {text:document.querySelector('main').innerText,math:document.querySelectorAll('.katex').length,
          errors:window.readerMathErrors,links:links.map(r=>r.href),
          bad:links.filter(a=>a.getAttribute('href').startsWith('#')&&!document.querySelector(a.getAttribute('href'))).length}
 })
 for(const href of view.links.filter(h=>h.startsWith('file:')))if(!existsSync(fileURLToPath(href)))errors.push(href)
 console.log(view.text.slice(0,360),view.text.slice(-390),JSON.stringify({math:view.math,errors:view.errors,broken:errors}))
 assert(view.math>=11)
 assert.equal(view.bad,0)
 assert.deepEqual(view.errors,[])
 assert.deepEqual(errors,[])
}finally{await browser.close()}
