// Run via check_day.py. All writes stay on the disposable test server and its fixture.
const {chromium} = require('playwright')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const [origin,root] = process.argv.slice(2)
assert.match(origin,/^http:\/\/127\.0\.0\.1:[1-9]\d{3,4}$/)
assert(![17846,17847].includes(Number(new URL(origin).port)))
const camera = path.join(root,'camera','DCIM')
const downloads = path.join(root,'Downloads')
const dest = path.join(downloads,'DJI','2024-04-25')
const packet = path.join(root,'fixture')
const files = fs.readdirSync(packet).sort()
assert.equal(files.length,5)
assert.equal(fs.readdirSync(downloads).length,0)
const name = 'CAM_20240425125000_0001_D.MP4'
assert(fs.existsSync(path.join(camera,name)))

;(async()=>{
  const browser = await chromium.launch({channel:'chrome',headless:true})
  try {
    const ctx = await browser.newContext({viewport:{width:1240,height:920},locale:'ru-RU'})
    let page = await ctx.newPage()
    const errors = []
    page.on('pageerror', e=>errors.push(e.message))
    await ctx.route('**/*', r=>r.request().url().startsWith(origin+'/') ? r.continue() : r.abort())
    await page.goto(origin)
    const loc = k=>page.locator('.folder[data-v="2024-04-25"] [data-location="'+k+'"]')
    let modal = page.locator('dialog[open]')
    const act = v=>modal.locator('[data-act="'+v+'"]').first()
    await loc('mac').waitFor()
    const labels = {
      ru: ['Удалить','Подтвердить удаление','Удаление недоступно','УДАЛИТЬ'],
      en: ['Delete','Confirm deletion','Deletion is locked','DELETE'],
      zh: ['删除','确认删除','删除已锁定','删除']
    }
    const language = async code=>{
      if(await page.locator('#language').inputValue()!==code)
        await Promise.all([page.waitForEvent('load'),page.locator('#language').selectOption(code)])
      await loc('mac').waitFor()
      assert.equal(await page.locator('#language').inputValue(),code)
    }
    const translated = async code=>{
      // Paths are user data and can contain localized directory names.
      const text = (await modal.innerText()).split('\n').filter(s=>!s.startsWith('/')).join('\n')
      if(code!=='ru')assert.doesNotMatch(text,/[а-яё]/i)
      assert.doesNotMatch(text,/undefined|\$\{t\(/)
    }
    for (const code of ['en','zh','ru']) {
      await language(code)
      const [remove, confirm, locked] = labels[code]
      const warning = await page.evaluate(() => {
        const previous = state.queueError
        state.queueError = 'Не удалось сохранить очередь. Проверь место на Mac. Запись повторится автоматически.'
        render()
        const text = document.querySelector('#notice').textContent
        state.queueError = previous
        render()
        return text
      })
      assert(warning.includes({ru:'сохранить очередь',en:'save the queue',zh:'保存队列'}[code]))
      for (const k of ['mac','sd']) {
        await loc(k).click()
        assert.equal(await act('planDay').innerText(),remove)
        await translated(code)
        await act('planDay').click()
        await act('confirmDelete').waitFor()
        assert.equal(await act('confirmDelete').innerText(),confirm)
        assert.equal(await modal.locator('.file').count(),2)
        await translated(code)
        await act('close').click()
      }
      for (const [day,k] of [['24','mac'],['24','tg'],['23','mac']]) {
        await page.locator('.folder[data-v="2024-04-'+day+'"] [data-location="'+k+'"]').click()
        if(day==='23') {
          await act('planDay').click()
          await act('confirmDelete').waitFor()
          assert.equal(await act('confirmDelete').innerText(),confirm)
          assert.equal(await modal.locator('#answer').count(),1)
        } else {
          assert(await act('planDay').isDisabled())
          assert((await modal.innerText()).includes(locked))
        }
        assert.equal(await modal.locator('.file').count(),48)
        await translated(code)
        for (const [width,height] of [[390,568],[1240,820]]) {
          await page.setViewportSize({width,height})
          const ok = await modal.evaluate(node=>{
            const body=node.querySelector('.modal-body'), foot=node.querySelector('footer')
            const y=foot.getBoundingClientRect().top
            body.scrollTop=body.scrollHeight
            const bottom=node.querySelector('.file:last-child').getBoundingClientRect().bottom
            const valid=body.scrollTop>0 && bottom<=y+1 && foot.getBoundingClientRect().top===y &&
              (!node.querySelector('#answer') || node.querySelector('#answer').getBoundingClientRect().bottom<=y+1) &&
              node.scrollHeight<=node.clientHeight+1 && body.scrollWidth<=body.clientWidth+1 &&
              foot.getBoundingClientRect().bottom<=innerHeight && foot.scrollWidth<=foot.clientWidth+1
            body.scrollTop=0
            return valid
          })
          assert(ok,'Scrolling, footer and file visibility: '+[code,k,width])
        }
        await act('close').click()
      }
      await page.locator('.folder[data-v="2024-04-24"] .open-day').click()
      await page.locator('tbody [data-act="info"]').first().click()
      assert(await act('remove').isDisabled())
      await act('close').click()
      assert(await page.locator('#dock [data-act=remove]').isDisabled())
      await page.locator('.folder[data-v="2024-04-25"] .open-day').click()
      await loc('tg').click()
      await act('reportRemoval').click()
      await act('confirmReport').waitFor()
      assert.equal(await modal.locator('.file').count(),5)
      await translated(code)
      await act('close').click()
      await page.locator('aside button[data-act=telegram]').click()
      assert(await act('importIndex').isVisible())
      assert(await act('exportIndex').isVisible())
      await translated(code)
      await act('close').click()
      await page.locator('.folder.chosen .download-day').click()
      assert(await act('desktopDay').isVisible())
      await translated(code)
      await act('close').click()
      await page.locator('#qicon').click()
      const handed=page.locator('button[data-act=submitted]')
      assert(await handed.isVisible())
      if (code==='ru') {
        await handed.click()
        await handed.waitFor({state:'hidden'})
        await page.locator('.batch-meter details').first().waitFor()
      }
      await page.locator('button[data-act=sent]').click()
      assert(await modal.locator('#tagTv').isChecked())
      await translated(code)
      assert(await act('audit').isDisabled())
      for(const checkbox of await modal.locator('.audit-checks input').all()) await checkbox.check()
      assert(await act('audit').isEnabled())
      if(code==='ru') await act('audit').click()
      else await act('close').click()
      await modal.waitFor({state:'hidden'})
      await page.reload()
      await loc('mac').waitFor()
      console.log(code, 'Verified and locked flows, translations and scrolling passed')
    }
    await page.locator('.folder[data-v="2024-04-22"] .audit.done').waitFor()
    await page.locator('.folder[data-v="2024-04-25"] .open-day').click()
    await loc('tg').click()
    assert.equal(await act('confirmDelete').count(),0)
    await act('close').click()
    await page.locator('.folder.chosen .locations + .download-day').click()
    await act('startDay').click()
    await page.locator('.job .hold summary').waitFor()
    assert.equal(await page.locator('.job .hold .transferName').count(),5)
    assert.match(await page.locator('.restored').innerText(),/0 \/ 2/)
    for (const f of files.reverse()) fs.copyFileSync(path.join(packet,f),path.join(downloads,f))
    await page.locator('.restored').filter({hasText:'2 / 2'}).waitFor()
    assert.deepEqual(fs.readdirSync(dest).sort(),fs.readdirSync(camera).sort())
    for (const file of fs.readdirSync(camera)) {
      assert.deepEqual(fs.readFileSync(path.join(dest,file)),fs.readFileSync(path.join(camera,file)))
    }
    await page.reload()
    await loc('mac').click()
    await modal.locator('button[data-v$="|export"]').click()
    await act('confirmDelete').click()
    await modal.waitFor({state:'hidden'})
    await page.locator('.removal.running [aria-valuenow="1"]').waitFor()
    await page.close()
    page=await ctx.newPage()
    page.on('pageerror', e=>errors.push(e.message))
    modal=page.locator('dialog[open]')
    await page.goto(origin)
    for (const code of ['en','zh','ru']) {
      await language(code)
      await page.locator('.removal.running [aria-valuenow="1"]').waitFor()
      const notice=await page.locator('#removal').innerText()
      assert.match(notice,/50%/)
      assert.match(notice,/1\/2/)
      if(code!=='ru') assert.doesNotMatch(notice,/[а-яё]/i)
    }
    await page.close()
    fs.writeFileSync(path.join(root,'continue-test'),'go',{flag:'wx'})
    for(let i=0; i<200 && fs.readdirSync(dest).length; i++) await new Promise(resolve=>setTimeout(resolve,50))
    assert.equal(fs.readdirSync(dest).length,0)
    assert.equal(fs.readdirSync(camera).length,2)
    page=await ctx.newPage()
    page.on('pageerror', e=>errors.push(e.message))
    modal=page.locator('dialog[open]')
    await page.goto(origin)
    await page.locator('.removal.done [aria-valuenow="2"]').waitFor()
    assert.match(await page.locator('#removal').innerText(),/100%/)
    await page.locator('[data-act=dismissRemoval]').click()
    await page.locator('#removal:empty').waitFor({state:'attached'})
    await loc('sd').click()
    await act('planDay').click()
    await act('confirmDelete').click()
    await modal.waitFor({state:'hidden'})
    await page.locator('.removal.done').waitFor()
    for (const code of ['en','zh','ru']) {
      await language(code)
      await loc('mac').click()
      await act('planDay').click()
      await page.locator('#answer').fill('not confirmed')
      await act('confirmDelete').click()
      await page.locator('#err:not(:empty)').waitFor()
      assert((await modal.innerText()).includes(labels[code][3]))
      await translated(code)
      assert(await modal.isVisible())
      await act('close').click()
    }
    assert.deepEqual(errors,[])
    console.log('PASS: restored exact clip and LRF, checked scope and last-copy challenge.')
  } finally {
    await browser.close()
  }
})().catch(e=>{console.error(e);process.exitCode=1})
