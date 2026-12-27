// Render only the synthetic demo. The production port is deliberately excluded.
const {chromium} = require('playwright')
const assert = require('node:assert/strict')
;(async () => {
  const browser = await chromium.launch({channel:'chrome',headless:true})
  try {
    const page = await browser.newPage({viewport:{width:1440,height:990},locale:'ru-RU'})
    const errors = []
    page.on('pageerror', e=>errors.push(e.message))
    await page.route('**/*', r=>r.request().url().startsWith('http://127.0.0.1:17847/') &&
      r.request().method()==='GET' ? r.continue() : r.abort())
    await page.goto('http://127.0.0.1:17847/')
    await page.getByRole('heading',{name:'North Coast'}).waitFor({timeout:90000})
    assert.equal(await page.locator('tbody tr').count(),6)
    assert.match(await page.locator('.folder.chosen').innerText(),/Передано 2 из 6/)
    await page.screenshot({path:'assets/library.png'})
    await page.locator('#qicon').click()
    await page.locator('.transfer-footer').waitFor()
    assert.equal(await page.locator('.live-transfer').count(),1)
    await page.screenshot({path:'assets/queue.png',clip:{x:280,y:70,width:1140,height:530}})
    assert.deepEqual(errors,[])
  } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
