// Run the project reader checks in an isolated, offline, headless context.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import {createRequire} from 'node:module'
import {fileURLToPath} from 'node:url'
import {homedir} from 'node:os'
import path from 'node:path'

const root = path.dirname(fileURLToPath(import.meta.url))
const deps = process.env.RENEGADE_READER_DEPS || path.join(homedir(),'.codex/skills/playwright-skill/package.json')
const {chromium} = createRequire(deps)('playwright')
const browser = await chromium.launch({
    headless:true,
    executablePath: process.env.RENEGADE_CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
})
const evidence = JSON.parse(fs.readFileSync(path.join(root,'evidence/current.json'),'utf8'))
try {
    const ctx = await browser.newContext({offline:true})
    const page = await ctx.newPage()
    const errors = []
    page.on('pageerror', e => errors.push(e.message))
    page.on('requestfailed', q => errors.push(q.url()))
    for(const report of ['index','pin4','drive','rails']) {
    await page.goto(new URL(report+'.html',import.meta.url).href)
    await page.waitForFunction(()=> document.documentElement.dataset.mathReady === 'true')
    await page.evaluate(()=>document.fonts.ready)
    for (const width of [1280,390]) {
        await page.setViewportSize({width,height:940})
        if(report==='drive') await page.locator('details').evaluateAll(nodes=>nodes.forEach(n=>n.open=true))
        const audit = await page.evaluate(()=>({
            errors: window.readerMathErrors,
            equations: document.querySelectorAll('.katex-display').length,
            overflow: document.documentElement.scrollWidth>innerWidth+1,
            pairOverflow:[...document.querySelectorAll('table.pair td')].filter(x=>
                x.scrollWidth>x.clientWidth+1).map(x=>x.innerText),
            links: [...document.querySelectorAll('a[href],link[href],script[src]')].map(x=>x.href||x.src),
            missingTargets: [...document.querySelectorAll('a[href^="#"]')]
                .filter(a=>!document.getElementById(a.hash.slice(1))).map(a=>a.hash),
            rows: [...document.querySelectorAll('tbody tr')].filter(tr=>
                tr.querySelector('th a[href^="../evidence/loss-"]')).length,
            text:document.querySelector('main').innerText
        }))
        for (const url of audit.links.filter(u=>u.startsWith('file:'))) {
            const file=new URL(url)
            file.hash=''
            assert.ok(fs.existsSync(fileURLToPath(file)),url)
        }
        assert.deepEqual(audit.errors,[])
        assert.deepEqual(audit.missingTargets,[])
        assert.equal(audit.overflow,false)
        assert.deepEqual(audit.pairOverflow,[])
        assert.equal(audit.rows,report==='index' ? evidence.summary.profiles : 0)
        if(report==='drive') {
            assert.equal(await page.locator('svg polyline').count(),4)
            assert.match(audit.text,/2,633–2,634/)
        }
        if(report==='rails') {
            assert.match(audit.text,/53\.658/)
            assert.match(audit.text,/26 W/)
            assert.equal(await page.locator('tr.group').count(),3)
            assert.equal(await page.locator('#levels tbody tr').count(),10)
            for(const file of ['load-bank.html','load-parts/index.html'])
                assert.equal(await page.locator('#load + p a[href="../'+file+'"]').count(),1)
            for(const trial of Object.values(evidence.half_clean)) {
                const q=trial.windows.at(-1)
                assert.ok(audit.text.includes(q.plate_terminal_W.half_W.toFixed(3)))
                assert.ok(audit.text.includes(q.resistor_W.retained_pct.toFixed(2)+'%'))
            }
        }
        assert.ok(audit.equations>=10)
        assert.match(audit.text,/Hold fabrication and power/)
        assert.match(audit.text,/Vocabulary key/)
        if(process.argv[2]){
            const folder=process.argv[2]
            await page.screenshot({path:path.join(folder,report+'-'+width+'.png')})
            await page.locator('#pins').scrollIntoViewIfNeeded()
            await page.screenshot({path:path.join(folder,report+'-pins-'+width+'.png')})
            fs.writeFileSync(path.join(folder,report+'-body-'+width+'.txt'),audit.text)
            if(report==='pin4') {
                await page.locator('figure').evaluate(x=>x.scrollIntoView({block:'center'}))
                await page.screenshot({path:path.join(folder,'branch-'+width+'.png')})
            }
            if(report==='rails') {
                await page.locator('#levels').evaluate(x=>x.scrollIntoView({block:'center'}))
                await page.screenshot({path:path.join(folder,'half-'+width+'.png')})
            }
            await page.evaluate(()=>window.scrollTo(0,0))
        }
        console.log({report,width, displayEquations:audit.equations, links:audit.links.length, rows:audit.rows,
            overflow:audit.overflow, errors:audit.errors})
    }
    }
    assert.deepEqual(errors,[])
} finally {
    await browser.close()
}
