// Render only the synthetic demo. The production port is deliberately excluded.
const {chromium} = require('playwright')
const assert = require('node:assert/strict')
const generate = !process.argv[2]
const origin = process.argv[2] || 'http://127.0.0.1:17847'
assert.match(origin,/^http:\/\/127\.0\.0\.1:[1-9]\d{3,4}$/)
assert.notEqual(new URL(origin).port,'17846')
;(async () => {
  const browser = await chromium.launch({channel:'chrome',headless:true})
  try {
    const page = await browser.newPage({viewport:{width:1440,height:990},locale:'ru-RU'})
    const errors = []
    page.on('pageerror', e=>errors.push(e.message))
    await page.route('**/*', r=>r.request().url().startsWith(origin+'/') &&
      r.request().method()==='GET' ? r.continue() : r.abort())
    await page.goto(origin+'/')
    await page.getByRole('heading',{name:'North Coast'}).waitFor({timeout:90000})
    assert.equal(await page.locator('tbody tr').count(),6)
    page.setDefaultTimeout(30000)
    const expected = {ru:['Доставлено','Сверено'], zh:['已送达','已核对'], en:['Delivered','Checked']}
    for (const code of ['ru','zh','en']) {
      if (code!=='ru') {
        await Promise.all([page.waitForEvent('load'),page.locator('#language').selectOption(code)])
      }
      await page.locator('tbody tr').first().waitFor({timeout:90000})
      assert.deepEqual(await page.locator('.folder.chosen .receipt-row span').allTextContents(),expected[code])
      assert.deepEqual(await page.locator('.folder.chosen .receipt-row b').allTextContents(),['4/12','4/12'])
      assert.deepEqual(await page.locator('.folder').first().locator('.receipt-row.done b').allTextContents(),['11/11','11/11'])
      assert.deepEqual(await page.locator('.folder.chosen .location-count b').allTextContents(),['12/12','6/12','4/12'])
      assert.equal(await page.locator('.location-count').count(),12)
      assert.equal(await page.locator('.language-flag svg:visible').getAttribute('data-lang'),code)
      assert.equal(await page.locator('#language').evaluate(e=>getComputedStyle(e).appearance),'none')
      for (const width of [390,700,980,990,1024,1100,1240,1440]) {
        await page.setViewportSize({width,height:990})
        // The media-query change event can land after a resize on a busy runner.
        await page.waitForFunction(w => innerWidth === w &&
          (document.querySelector('aside').getClientRects().length > 0) === (w > 990),
          width, {timeout:10000})
        await page.evaluate(() => document.fonts.ready.then(() => true))
        assert.equal(await page.locator('aside').isVisible(),width>990)
        assert.deepEqual(await page.locator('.folder,.folders,.location-count,.locations,.receipt-row,header').evaluateAll(elements=>
          elements.filter(e=>e.scrollWidth>e.clientWidth+2).map(e=>[innerWidth,e.clientWidth,e.scrollWidth,e.textContent.trim().slice(0,16)])),[])
      }
      const inspect=async(selector)=>{
        const scope=page.locator(selector)
        const attrs=await scope.locator('[title],[aria-label],[placeholder]').evaluateAll(nodes=>
          nodes.flatMap(n=>['title','aria-label','placeholder'].map(k=>n.getAttribute(k)||'')).join(' '))
        const content=(await scope.innerText())+' '+attrs
        assert(!content.includes('${t('))
        if(code!=='ru')assert.deepEqual(content.replaceAll('Русский','').match(/[а-яё]+/gi),null)
      }
      await inspect('body')
      assert(!(await page.locator('body').innerText()).includes('≈'))
      for(const target of ['[data-location=mac]','[data-location=sd]','[data-location=tg]','.download-day']) {
        await page.locator('.folder.chosen '+target).click()
        await inspect('dialog')
        assert.equal(await page.locator('dialog [data-act="confirmDelete"]').count(),0)
        if(target==='.download-day') assert.match(await page.locator('dialog').innerText(),/Downloads\/DJI\/2024-04-04/)
        else assert(await page.locator('dialog [data-act=planDay]').isDisabled())
        await page.locator('dialog [data-act=close]').first().click()
      }
      for(const v of ['info','telegram','bulkcopy']) {
        await page.locator('[data-act="'+v+'"]').first().click()
        await inspect('dialog')
        await page.locator('dialog [data-act=close]').first().click()
        if(await page.locator('[data-act=reset]').count())await page.locator('[data-act=reset]').first().click()
      }
      await page.locator('#qicon').click()
      await inspect('.live-transfer')
      await page.locator('aside [data-v="North Coast"]').first().click()
      await page.locator('.folder .open-day').last().click()
      console.log(code,await page.locator('#language').inputValue(),await page.locator('article.folder').last().innerText())
      if(generate && code==='zh')await page.screenshot({path:'assets/library-zh.png'})
    }
    if(generate) await page.screenshot({path:'assets/library.png'})
    await page.locator('#qicon').click()
    await page.locator('.transfer-footer').waitFor()
    assert.equal(await page.locator('.live-transfer').count(),1)
    if(generate) await page.screenshot({path:'assets/queue.png',clip:{x:280,y:70,width:1140,height:530}})
    assert.deepEqual(errors,[])
  } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
