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
      const attrs=await modal.locator('[title],[aria-label]').evaluateAll(nodes=>
        nodes.map(n=>[n.title,n.getAttribute('aria-label')].join(' ')).join(' '))
      if(code!=='ru')assert.doesNotMatch(text+' '+attrs,/[а-яё]/i)
      assert.doesNotMatch(text,/undefined|\$\{t\(/)
    }
    const checkWord = async (code,action='confirmDelete')=>{
      const word=labels[code][3]
      const field=modal.getByRole('textbox',{name:new RegExp(word)})
      const submit=act(action)
      assert(await field.evaluate(el=>el===document.activeElement))
      assert(await submit.isDisabled())
      assert((await submit.getAttribute('title')).includes(word))
      await field.fill(word+'!')
      assert(await submit.isDisabled())
      assert.equal(await field.getAttribute('aria-invalid'),'true')
      assert((await modal.locator('#err').innerText()).includes(word))
      await field.fill(word)
      assert(await submit.isEnabled())
      assert.equal(await modal.locator('#err').innerText(),'')
      await field.fill(word.slice(0,-1))
      assert(await submit.isDisabled())
      await field.fill(word)
    }
    // Hold the response to check the exact interval between clicking and acceptance.
    const rejectOnce = async (code,switchDialog=false)=>{
      let release
      const gate=new Promise(resolve=>{release=resolve})
      const endpoint=origin+'/delete'
      await page.route(endpoint,async route=>{
        await gate
        if (switchDialog) await route.abort()
        else await route.fulfill({status:400,json:{error:'Подтверди удаление заново'}})
      },{times:1})
      try {
        const request=page.waitForRequest(endpoint)
        await act('confirmDelete').click()
        assert.equal((await request).postDataJSON().answer,'УДАЛИТЬ')
        const wait={ru:'Отправляю подтверждение…',en:'Sending confirmation…',zh:'正在提交确认…'}[code]
        const progress=modal.getByRole('progressbar',{name:wait})
        assert(await progress.isVisible())
        assert(await progress.locator('i').evaluate(el=>el.offsetWidth>0 && el.offsetHeight>0 &&
          getComputedStyle(el).backgroundColor!=='rgba(0, 0, 0, 0)'))
        assert.equal(await progress.getAttribute('aria-valuenow'),null)
        assert.equal(await act('confirmDelete').count(),0)
        assert(await modal.locator('#answer').evaluate(el=>el.readOnly))
        if (switchDialog) {
          await page.keyboard.press('Escape')
          await loc('mac').click()
          await act('planDay').waitFor()
        }
      } finally {
        release()
      }
      if (switchDialog) {
        await act('close').click()
        const toast=page.locator('#toast')
        await toast.waitFor()
        assert((await toast.innerText()).includes({ru:'Нет ответа от службы',en:'No response from the service',zh:'本地服务未响应'}[code]))
        return
      }
      const error=modal.locator('#err:not(:empty)')
      await error.waitFor()
      assert.equal(await error.innerText(),{ru:'Подтверди удаление заново',en:'Confirm deletion again',zh:'请重新确认删除'}[code])
      assert(await error.evaluate(el=>el.clientHeight>=el.scrollHeight &&
        el.getBoundingClientRect().bottom<=document.querySelector('dialog footer').getBoundingClientRect().top))
      await translated(code)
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
        assert.equal(await modal.locator('#answer').count(),0)
        assert(await act('confirmDelete').isEnabled())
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
          assert.equal(await modal.getByRole('button',{name:confirm,exact:true}).count(),1)
          assert((await modal.locator('.delete-summary').innerText()).includes({ru:'48 файлов',en:'48 files',zh:'48 个文件'}[code]))
          assert((await modal.locator('.file').first().innerText()).includes({ru:'В списке Telegram',en:'Listed in Telegram',zh:'已列入 Telegram 清单'}[code]))
          assert((await modal.locator('#deleteWarning').innerText()).includes({ru:'навсегда',en:'forever',zh:'永久丢失'}[code]))
          assert((await modal.locator('.delete-summary b').innerText()).includes(code==='ru'?'КБ':'KB'))
        } else {
          assert(await act('planDay').isDisabled())
          assert((await modal.innerText()).includes(locked))
        }
        assert.equal(await modal.locator('.file').count(),48)
        await translated(code)
        for (const [width,height] of [[360,512],[390,568],[912,802],[1240,820]]) {
          await page.setViewportSize({width,height})
          const ok = await modal.evaluate(node=>{
            const body=node.querySelector('.modal-body'), foot=node.querySelector('footer')
            const y=foot.getBoundingClientRect().top
            const field=node.querySelector('#answer')
            const top=field?.getBoundingClientRect().top
            const visible=()=>{
              if (!field) return true
              const r=field.getBoundingClientRect()
              return r.top===top && r.top>=body.getBoundingClientRect().bottom && r.bottom<=y &&
                document.elementFromPoint(r.left+5,r.top+r.height/2)===field
            }
            if (body.scrollTop!==0 || !visible()) return false
            body.scrollTop=body.scrollHeight
            const bottom=node.querySelector('.file:last-child').getBoundingClientRect().bottom
            const valid=body.scrollTop>0 && bottom<=body.getBoundingClientRect().bottom+1 &&
              foot.getBoundingClientRect().top===y && visible() && body.clientHeight>=70 &&
              node.scrollHeight<=node.clientHeight+1 && body.scrollWidth<=body.clientWidth+1 &&
              foot.getBoundingClientRect().bottom<=innerHeight && foot.scrollWidth<=foot.clientWidth+1 &&
              foot.scrollHeight<=foot.clientHeight+1
            body.scrollTop=0
            return valid
          })
          assert(ok,'Scrolling, footer and file visibility: '+[code,k,width])
        }
        if(day==='23') {
          await page.setViewportSize({width:390,height:568})
          await checkWord(code)
          await rejectOnce(code)
          await page.setViewportSize({width:1240,height:820})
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
      assert(await act('confirmDelete').isDisabled())
      await page.locator('#err:not(:empty)').waitFor()
      assert((await modal.innerText()).includes(labels[code][3]))
      await translated(code)
      assert(await modal.isVisible())
      await modal.locator('#answer').fill(labels[code][3])
      await rejectOnce(code,true)
    }
    const sampleFiles=()=>fs.readdirSync(path.join(root,'DJI')).filter(f=>f.startsWith('CAM_20240423'))
    assert.equal(sampleFiles().length,48)
    const sampleDay=page.locator('.folder[data-v="2024-04-23"]')
    for (const [i,code] of ['en','zh','ru'].entries()) {
      await language(code)
      await page.locator('[data-act=dismissRemoval]').click()
      await page.locator('#removal:empty').waitFor({state:'attached'})
      // Two individual confirmations, then the remaining long list in one go.
      if (code==='ru') {
        await sampleDay.locator('[data-location=mac]').click()
        await act('planDay').click()
      } else {
        await sampleDay.locator('.open-day').click()
        await page.getByRole('button',{name:sampleFiles()[0],exact:true}).click()
        await act('remove').click()
        await modal.locator('input[value=mac]').check()
        await act('plan').click()
      }
      await act('confirmDelete').waitFor()
      const n=code==='ru'?46:1
      assert.equal(await modal.locator('.file').count(),n)
      await checkWord(code)
      await act('confirmDelete').click()
      await modal.waitFor({state:'hidden'})
      await page.locator('.removal.done [aria-valuenow="'+n+'"]').waitFor()
      assert.equal(sampleFiles().length,48-i-n)
      assert.match(await page.locator('#removal').innerText(),/100%/)
      await sampleDay.locator('[data-location=tg]').click()
      await act('reportRemoval').click()
      await act('confirmReport').waitFor()
      await checkWord(code,'confirmReport')
      await translated(code)
      await act('close').click()
    }
    assert.deepEqual(errors,[])
    console.log('PASS: restored exact clip and LRF, checked scope and last-copy challenge.')
  } finally {
    await browser.close()
  }
})().catch(e=>{console.error(e);process.exitCode=1})
