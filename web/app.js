'use strict'
// Only application labels and known status messages pass through this catalog.
// User-entered trip titles, media filenames and filesystem paths are left intact.
const messages = translationCatalog()
const languages = {ru: 'ru-RU', en: 'en-US', zh: 'zh-CN'}
const storedLanguage = localStorage.getItem('dji.language')
const language = Object.hasOwn(languages, storedLanguage) ? storedLanguage : 'ru'
const locale = languages[language]
const t = key => language === 'ru' ? key : messages.get(key)?.[language === 'en' ? 0 : 1] ?? key
const serverPhrases = [...messages.keys()].filter(key=>key.length>3).sort((a,b)=>b.length-a.length)
function message(source) {
  if (!source || language==='ru') return source
  if (messages.has(source)) return t(source)
  let result=source
  for (const key of serverPhrases) {
    if (result.includes(key)) result=result.replaceAll(key,t(key))
  }
  return result.replace(/(\d) ГБ/g,'$1 GB').replace(/(\d) с\.$/,'$1 s.')
}
const tripLabel = value => value.replace(/^Поездка (?=\d\d\.\d\d\.\d{4}$)/,t('Поездка')+' ')
document.documentElement.lang = locale
document.title = 'DJI · ' + t('Медиатека')
const chooser = document.querySelector('#language')
chooser.value = language
chooser.title = t('Сменить язык')
chooser.setAttribute('aria-label',chooser.title)
chooser.addEventListener('change', () => {
  if (Object.hasOwn(languages,chooser.value)) {
    localStorage.setItem('dji.language',chooser.value)
    location.reload()
  }
})
for(const key of ['placeholder','aria-label','title']) {
  for(const el of document.querySelectorAll('['+key+']')) {
    if(el!==chooser) el.setAttribute(key,t(el.getAttribute(key)))
  }
}
const opening = document.querySelector('#page .empty')
opening.textContent = t(opening.textContent)

const $ = (q) => document.querySelector(q),
  modal = $('#modal'),
  search = $('#search')
const glyphs = {
  sidebar: 'M5 4h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V6q0-2 2-2ZM9 4v16M5.5 8h1M5.5 11h1',
  search: 'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0ZM15 15l6 6',
  refresh: 'M20 10a8 8 0 1 0-.6 6M20 4v6h-6',
  download: 'M12 3v12m-5-5 5 5 5-5M3 15v5h18v-5',
  queue: 'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 7v5l3 2',
  library: 'M3 4h7v7H3zM14 4h7v7h-7zM3 15h7v6H3zM14 15h7v6h-7z',
  new: 'M4 13H2l4-9h12l4 9h-7a3 3 0 0 1-6 0H4M2 13v6q0 1 2 1h16q2 0 2-1v-6',
  folder: 'M2 7V5q0-1 2-1h5l2 3h9q2 0 2 2v9q0 2-2 2H4q-2 0-2-2V7ZM2 10h20',
  mac: 'M4 5h16v12H4zM2 19h20M10 17h4',
  sd: 'M4 21V9l6-6h8q2 0 2 2v16H4ZM10 8V6m3 2V6m3 2V6',
  camera: 'M4 7h3l2-3h6l2 3h3q2 0 2 2v9q0 2-2 2H4q-2 0-2-2V9q0-2 2-2ZM16 13a4 4 0 1 1-8 0 4 4 0 1 1 8 0Z',
  tg: 'M2 11 21 3l-4 18-7-6 7-7-10 6-5-3Z',
  next: 'm9 5 7 7-7 7',
  down: 'm6 9 6 6 6-6',
  up: 'm6 15 6-6 6 6',
  edit: 'M5 15 16 4q1-1 2 0l2 2q1 1 0 2L9 19l-6 2 2-6ZM14 6l4 4',
  more: 'M5 12h.1m6.9 0h.1m6.9 0h.1',
  video: 'M4 6h10q1 0 1 1v10q0 1-1 1H4q-2 0-2-2V8q0-2 2-2ZM15 10l6-4v12l-6-4',
  photo: 'M3 4h18v16H3ZM3 17l6-6 5 5 2-2 5 5M17 9a1.5 1.5 0 1 1-3 0 1.5 1.5 0 1 1 3 0Z',
  close: 'M6 6l12 12M18 6 6 18',
  warning: 'M10.3 4a2 2 0 0 1 3.4 0l8 14a2 2 0 0 1-1.7 3H4a2 2 0 0 1-1.7-3ZM12 9v4m0 4v.1',
  trash: 'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7',
  copy: 'M12 3v12m-5-5 5 5 5-5M3 15v5h18v-5',
  upload: 'M12 16V3m-5 5 5-5 5 5M3 15v5h18v-5',
  check: 'm5 12 4 4 10-10',
  select: 'M4 4h16v16H4ZM8 12l3 3 5-6',
  pause: 'M8 5v14m8-14v14',
  play: 'M6 4v16l14-8Z',
}
const icon = (name, cls = '') =>
  `<svg aria-hidden="true" viewBox="0 0 24 24" class="${cls}" fill="none" stroke="currentColor" stroke-width="${name === 'more' ? 4 : 1.8}" stroke-linecap="round" stroke-linejoin="round"><path d="${glyphs[name] || glyphs.folder}"/></svg>`
const art = (i) =>
  `<svg class="art" viewBox="0 0 60 50" aria-hidden="true"><defs><linearGradient x2="0" y2="1" id="b${i}"><stop stop-color="#84d5ff"/><stop offset="1" stop-color="#369ced"/></linearGradient></defs><path d="M2 9Q2 4 7 4H21Q24 4 27 8L29 10H53Q58 10 58 15V39Q58 45 51 45H8Q2 45 2 39Z" fill="#2a98e9"/><rect x="5" y="12" width="50" height="27" rx="3" fill="#eaf9ff"/><rect x="2" y="15" width="56" height="31" rx="5" fill="url(#b${i})" stroke="#268fea" stroke-width=".45"/><path d="M5 16H55" stroke="#b4ecff" stroke-linecap="round"/></svg>`
document.querySelectorAll('[data-icon]').forEach((x) => (x.innerHTML = icon(x.dataset.icon)))
const compactNav = matchMedia('(max-width: 990px)')
let wideNavHidden = false
function syncNavigation() {
  document.body.classList.toggle('hide',compactNav.matches || wideNavHidden)
}
compactNav.addEventListener('change',syncNavigation)
syncNavigation()
const esc = (s) =>
  String(s ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;')
const bytes = (x, prec = 1) =>
  x
    ? (x >= 1e9 ? x / 1e9 : x >= 1e6 ? x / 1e6 : x / 1e3).toLocaleString(locale, {
        maximumFractionDigits: prec,
      }) + (x >= 1e9 ? ' ' + t('ГБ') : x >= 1e6 ? ' ' + t('МБ') : ' ' + t('КБ'))
    : '—'
const dayName = n => language === 'zh' ? '第 ' + n + ' 天' : t('День') + ' ' + n
const date = (d, y = false) =>
  new Date(d + 'T12:00:00').toLocaleDateString(locale, {
    day: 'numeric',
    month: 'long',
    ...(y ? { year: 'numeric' } : {}),
  })
const range = (ds) => language !== 'ru' ? (ds.length===1 ? date(ds[0],true) : date(ds[0]) + ' – ' + date(ds.at(-1),true)) :
  ds.length === 1
    ? date(ds[0], true)
    : (ds[0].slice(0, 7) === ds.at(-1).slice(0, 7) ? +ds[0].slice(8) : date(ds[0])) +
      '–' +
      date(ds.at(-1), true)
const plural = (n, one, two, many) => language !== 'ru' ? n + ' ' + (n === 1 ? one : many) :
  n +
  ' ' +
  (n % 100 >= 11 && n % 100 <= 14 ? many : n % 10 === 1 ? one : n % 10 >= 2 && n % 10 <= 4 ? two : many)
const count = (rows) =>
  [
    rows.some((f) => !f.photo) ? rows.filter((f) => !f.photo).length + ' ' + (language==='en' && rows.filter(f=>!f.photo).length===1?'video':t('видео')) : '',
    rows.some((f) => f.photo) ? rows.filter((f) => f.photo).length + ' ' + (language==='en' && rows.filter(f=>f.photo).length===1?'photo':t('фото')) : '',
  ]
    .filter(Boolean)
    .join(' · ')
const sum = (rows) => rows.reduce((a, r) => a + r.size, 0)
const unique = (x) => Array.from(new Set(x))
const btn = (act, label, g = '', cls = '', value = '', title = '') =>
  `<button data-act="${act}" data-v="${esc(value)}" class="${cls}" ${title ? 'title="' + esc(title) + '" aria-label="' + esc(title) + '"' : ''}>${g ? icon(g) : ''}${label}</button>`
const meter = (n, c = '#2692f5') =>
  `<div class="meter"><span style="width:${Math.min(100, Math.max(0, n * 100))}%;background:${c}"></span></div>`
const token = $('meta[name=token]').content
let state,
  view = 'trip',
  trip = '',
  day = '',
  type = 'all',
  sort = 'day',
  dir = -1,
  sel = new Set(),
  shown = [],
  scope = [],
  trips = [],
  days = [],
  prev = -1,
  toastTimer,
  painted = '',
  lastConn,
  refreshing = false,
  pending = 0
const actions = {
  dayrestore: t('Скачать день'),
  archive: t('Загрузить в Telegram'),
  onmac: t('Скопировать на Mac'),
  collect: t('Сохранить в медиатеке'),
  copy: t('Скопировать на Mac'),
  upload: t('Отправить в Telegram'),
  download: t('Скачать из Telegram'),
  sync: t('Обновить «Избранное»'),
}
const labels = {
  all: t('Все материалы'),
  new: t('Новые на карте'),
  queue: t('Очередь'),
  mac: t('На Mac'),
  tg: 'Telegram',
}
const loc = (l) =>
  ({ staged: t('Временно на Mac'), export: t('Загрузки'), mac: t('Медиатека Mac'), work: t('Рабочая папка на Mac'), tg: 'Telegram' })[l] ||
  state.drives[l]?.name ||
  t('Отключённая карта')
const statuses = {
  verified: t('Проверено'),
  yes: t('Есть'),
  work: t('В проекте'),
  cached: t('В архиве'),
  confirmed: t('Отправлено'),
  lrf: t('Только LRF'),
  partial: t('Частично'),
  offline: t('Отключена'),
}
function notify(text) {
  if (modal.open) {
    $('#err').textContent = text
    return
  }
  clearTimeout(toastTimer)
  $('#toast').textContent = text
  $('#toast').style.display = 'block'
  toastTimer = setTimeout(() => ($('#toast').style.display = 'none'), 4300)
}
async function api(path, body) {
  // Bound read-only polling, including a stalled response body. Never
  // automatically retry a mutation whose result we may not have received.
  const poll = !body && path === '/state' ? new AbortController() : null
  const timer = poll && setTimeout(() => poll.abort(), 15000)
  try {
    const r = await fetch(path, {
      signal: poll?.signal,
      method: body ? 'POST' : 'GET',
      headers: { 'X-DJI': token, 'Content-Type': 'application/json' },
      body: body ? JSON.stringify(body) : undefined,
    })
    if (r.status === 403) {
      location.reload()
      throw Error(t('Обновление страницы'))
    }
    const j = await r.json()
    if (!r.ok) throw Error(message(j.error) || t('Не удалось выполнить действие'))
    return j
  } finally {
    if (poll) clearTimeout(timer)
  }
}
function nav(id, label, symbol, badge = '', v = '') {
  let active = view === id && (id !== 'trip' || trip === v)
  return btn(
    'nav',
    `<span class="cut">${esc(label)}</span>${badge ? '<b class="' + (id === 'new' ? 'badge' : '') + '">' + badge + '</b>' : ''}`,
    symbol,
    'nav' + (active ? ' on' : ''),
    id === 'trip' ? v : id,
    label,
  ).replace('data-act="nav"', id === 'trip' ? 'data-act="goTrip"' : 'data-act="nav"')
}
function volume(id, name, g, d, color) {
  return btn(
    'nav',
    `<div class="line">${icon(g)}<span class="cut">${esc(name)}</span></div>${meter(1 - d.free / d.total, color)}<small>${bytes(d.free, 0)} ${t('свободно из')} ${bytes(d.total, 0)}</small>`,
    '',
    'volume' + (id === view ? ' on' : ''),
    id,
  )
}
// Receipts can arrive between durable library checkpoints. Keep the counters,
 // location filters and table in sync while leaving deletion eligibility alone.
function receivedInSession(r) {
  return liveRow(r)?.records[r.id]?.state === 'received'
}
function isNew(r) {
  return r.new && !receivedInSession(r)
}
function telegramBytes() {
  return state.remoteBytes + sum(state.items.filter(r => !r.states.tg && receivedInSession(r)))
}
function sidebar() {
  const active = state.jobs.filter((j) =>
    ['running', 'queued', 'paused', 'waiting'].includes(j.state),
  ).length
  $('#qicon').classList.toggle('busy', !!active)
  $('#side').innerHTML = `<div class="brand line"><img src="/icon.svg" alt="">DJI Transfer</div>
 ${nav('all', t('Медиатека'), 'library', state.items.length)}
 ${nav('new', t('Новые'), 'new', state.items.filter(isNew).length)}
 ${nav('queue', t('Очередь'), 'queue', active)}
 <h4>${t('Путешествия')}</h4>
 ${trips.map((t) => nav('trip', tripLabel(t), 'folder', '', t)).join('')}
 <div class="grow"></div><h4>${t('Хранилища')}</h4>
 ${volume('mac', t('Этот Mac'), 'mac', state.mac, '#4299f9')}
 ${Object.entries(state.drives)
   .sort((a, b) => b[1].total - a[1].total)
   .map(([l, d]) =>
     volume(
       l,
       d.name,
       d.name.startsWith('Osmo') ? 'camera' : 'sd',
       d,
       d.name.startsWith('Osmo') ? '#30b994' : '#7e81f0',
     ),
   )
   .join('')}
 ${nav('tg', t('Избранное'), 'tg', bytes(telegramBytes(), 0))}
 ${btn('versions','DJI Transfer · '+esc(state.release || 'dev'),'refresh','versions','',t('Проверить обновления и версии'))}
 <div class="tg">${btn('telegram', `<span class="round">${icon('tg')}</span><span class="grow">Telegram<small>${state.telegram === 'ready' ? t('Аккаунт подключён') : t('Через Telegram Desktop')}</small></span>${icon('next')}`)}</div>`
}
function viewRows(r) {
  if (view === 'trip') return r.trip === trip
  if (view === 'new') return isNew(r)
  if (view === 'tg') return r.states.tg || receivedInSession(r)
  if (view === 'mac') return onThisMac(r,state.jobs)
  if (view.startsWith('sd')) return r.states[view]
  return true
}
const driveState = (r) =>
  Object.keys(r.states)
    .filter((l) => l.startsWith('sd'))
    .sort((a, b) => Number(r.states[a] === 'offline') - Number(r.states[b] === 'offline'))[0]
function badge(s, desc = '') {
  return s
    ? `<span class="st ${s}" title="${esc(desc)}">${statuses[s]}</span>`
    : '<span class="absent">—</span>'
}
function groupSize(rows) {
  const b = state.estimates[rows[0]?.day]
  return b &&
    rows.every((f) => f.approx) &&
    rows.length === state.items.filter((f) => f.day === rows[0].day).length
    ? bytes(b)
    : rows.some((f) => f.unknown)
      ? ''
      : bytes(sum(rows))
}
// A file is counted once per location even if it has multiple ZIP parts or
// hard links. A read offset is never evidence of receipt or local presence.
function stagedFor(row, jobs) {
  return jobs.find(j=>!j.live?.stale && j.live?.records?.[row.id])?.live.records[row.id]?.localFiles || {}
}
function onThisMac(row, jobs) {
  const staged = stagedFor(row,jobs)
  return Boolean(row.states.mac || row.states.work || row.states.export ||
    row.details.some(f=>['raw','zip'].includes(staged[f.name])))
}
function checkedDelivery(row) {
  return row.details.length>0 && row.details.every(f=>f.receiptChecked)
}
function removalReady(rows) {
  return rows.length>0 && rows.every(r=>!r.conflict && checkedDelivery(r))
}
function removalReason(rows) {
  if (rows.some(r=>r.conflict)) return t('Обнаружены разные файлы с одним именем. Разреши конфликт в Finder.')
  if (rows.some(r=>r.details.some(f=>f.snapshotMismatch))) return t('Файл изменился или нет сохранённой сверки. Удаление заблокировано.')
  return t('Удаление недоступно. Сначала заверши сверку всех выбранных файлов с «Избранным».')
}
function removeButton(rows, action='remove', value='', suffix='', style='red') {
  const allowed=removalReady(rows) && !state.deleting
  const label=t('Удалить')+suffix
  const button=btn(action,label,'trash',allowed?style:'locked',value)
  return allowed ? button : button.replace('<button ', '<button disabled title="'+esc(state.deleting?t('Дождись окончания удаления'):removalReason(rows))+'" ')
}
function dayItems(value) {
  return state.items.filter(r=>r.trip===trip && r.day===value)
}
function storageOptions(rows, key, drives, jobs) {
  if (key==='tg') return ['tg']
  if (key==='sd') return Object.keys(drives).filter(k=>k.startsWith('sd') &&
    rows.some(r=>r.states[k] && r.states[k]!=='offline'))
  if (key!=='mac') return []
  const result = ['mac','export','work'].filter(l=>rows.some(r=>r.states[l]))
  if (rows.some(r=>r.details.some(f=>stagedFor(r,jobs)[f.name]))) result.push('staged')
  return result
}

function dayCounts(rows, jobs, drives) {
  const c = {total:0, sd:0, mac:0, tg:0, temp:0, zip:0, offline:0, cached:0}
  for (const row of rows) {
    const current = jobs.find(j => !j.live?.stale && j.live?.records?.[row.id])?.live.records[row.id]
    for (const f of row.details) {
      c.total++
      const cards = f.places.filter(k => k.startsWith('sd'))
      if (cards.some(k => Object.hasOwn(drives,k) && row.states[k] !== 'offline')) c.sd++
      else if (cards.length) c.offline++
      if (f.places.some(k => k === 'mac' || k === 'work' || k === 'export')) c.mac++
      else if (['raw','zip'].includes(current?.localFiles?.[f.name])) {
        c.mac++
        c.temp++
        if (current.localFiles[f.name] === 'zip') c.zip++
      }
      if (f.receiptChecked || current?.state === 'received' || current?.receivedFiles?.includes(f.name)) c.tg++
      else if (f.remoteComplete) {
        if (row.states.tg === 'cached') c.cached++
        else c.tg++
      }
    }
  }
  return c
}

function fileComposition(rows) {
  const kinds = new Map()
  for(const file of rows.flatMap(r=>r.details)) {
    const ext=file.name.split('.').pop().toUpperCase()
    const kind=/^(OSV|MP4|MOV|M4V|AVI|MXF|MTS|INSV)$/.test(ext)?'video':
      /^(JPE?G|DNG|PNG|HEIC|TIFF?|RAW)$/.test(ext)?'photo':ext
    kinds.set(kind,(kinds.get(kind)||0)+1)
  }
  return [...kinds].map(([kind,n])=>{
    const label=kind==='video'?t('видео'):kind==='photo'?t('фото'):kind
    return n+' '+(language==='en' && n===1 && ['video','photo'].includes(kind)?kind:label)
  }).join(' + ')
}
function locationStrip(rows, restore, c) {
  const columns = [['sd',t('Карта')],['mac','Mac'],['tg','Telegram']]
  const visible = key => key === 'tg' ? c.tg+c.cached : c[key]
  const d = rows[0].day
  const notes = []
  if (c.temp) notes.push(t('Временно на Mac') + ' · ' + c.temp + (c.zip ? ' (' + c.zip + ' ' + t('в ZIP') + ')' : ''))
  if (c.cached) notes.push(t('Список Telegram') + ' · ' + c.cached)
  if (c.offline) notes.push(t('Карта отключена') + ' · ' + c.offline)
  return `<div class="day-files"><span>${esc(fileComposition(rows))}</span><span>${groupSize(rows)}</span></div>
    <div class="locations">${columns.map(([key,name]) =>
      `<button data-act="dayLocation" data-v="${d}|${key}" class="location-count ${c[key] ? 'present' : ''}" data-location="${key}">
        <span>${icon(key)}${name}</span><b>${visible(key)}<small>/${c.total}</small></b>
      </button>`).join('')}</div>${restore}${notes.map(n=>'<div class="temp-files">'+n+'</div>').join('')}`
}

function folders() {
  return `<div class="folders">${days
    .map((d, i) => {
      const rows = scope.filter((r) => r.day === d)
      const tally = dayCounts(rows,state.jobs,state.drives)
      const available = rows.some(r=>r.details.some(f=>f.remoteComplete))
      const restore = available ? btn('restoreDay',t('Скачать день'),'download','download-day',d) : ''
      return `<article data-v="${d}" class="folder ${d === day ? 'chosen' : ''}">
        <button class="line open-day" data-act="day" data-v="${d}">${art(i)}<span><strong>${dayName(i + 1)}</strong><span class="meta">${date(d)}</span></span>${icon('next','right')}</button>
        ${locationStrip(rows,restore,tally)}${dayTransfer(d,rows,tally,state.jobs)}</article>`
    })
    .join('')}</div>`
}
const sortButton = (key, label) =>
  btn('sort', label, sort === key ? (dir === 1 ? 'up' : 'down') : '', '', key)

function liveRow(r) {
  return state.jobs.find(j => j.state === 'waiting' && j.live?.active && j.live.records?.[r.id])?.live
}
function destination(r, action, status) {
  if (action==='archive' && checkedDelivery(r)) return badge('verified',t('Сверено с «Избранным»'))
  const session = action === 'archive' && liveRow(r)
  if (session) {
    const row = session.records[r.id]
    if (row.state === 'received') return badge('confirmed', t('Доставка всех вложений подтверждена'))
    if (row.state === 'checking') return btn('queue',t('На сверке'),'queue','quick','',
      t('Telegram прочитал все вложения. Ждём отметку о доставке'))
    const pc = percentage(session.partPos, session.partSize)
    if (row.state === 'sending' && !session.stale) {
      const part = session.sending.match(/zip\.(\d+)$/i)
      const label = part ? t('Часть') + ' ' + Number(part[1]) + '/' + session.partCount : session.sending.endsWith('.LRF')?'LRF':t('Файл')
      return btn('queue',label + ' · '+pc+'%'+meter(pc/100),'','transit','',session.sending)
    }
    const title = { planned:t('Запланировано'), copying:t('С карты'), staged:t('Подготовлено'), queued:t('В очереди'),
      sending:session.stale ? t('В очереди') : pc + '%' }[row.state]
    return btn('queue', title, 'queue','quick', '', row.state === 'sending'
      ? t('Текущее вложение ·') + ' ' + session.sending : t('Показать ход загрузки'))
  }
  const mac = action === 'onmac'
  if (mac && !status && r.states.export && r.details.every(f=>f.places.includes('export'))) return badge('yes',t('Загрузки'))
  if (mac && !status) {
    const saved = stagedFor(r,state.jobs)
    const count = r.details.filter(f=>saved?.[f.name]).length
    if (count) return btn('rowmac', t('Временно') + ' ' + count + '/' + r.details.length, 'mac','quick',r.id,
      t('Файлы для отправки на Mac. Нажми, чтобы сохранить постоянную копию'))
  }
  if (mac && !status && liveRow(r)) {
    const phase = liveRow(r).records[r.id].state
    if (phase === 'copying') return btn('queue',t('Копируется'),'copy','quick')
    if (phase === 'staged' || (!liveRow(r).records[r.id].localFiles && ['queued','sending'].includes(phase)))
      return btn('rowmac',t('Временно'),'mac','quick',r.id,t('Файлы для отправки на Mac. Нажми, чтобы сохранить постоянную копию'))
  }
  if (!eligible(r, action))
    return badge(
      status,
      status === 'confirmed'
        ? t('Отправка подтверждена вручную')
        : status === 'cached'
          ? t('По списку из Telegram Desktop')
          : status === 'work'
            ? t('Копия в рабочей папке')
            : '',
    )
  return (
    btn(
      mac ? 'rowmac' : 'rowtg',
      mac ? t('Скачать') : t('Загрузить'),
      mac ? 'copy' : 'upload',
      'quick',
      r.id,
      actions[action] + ' · ' + r.name,
    ) + (status ? `<small class="substatus">${statuses[status]}</small>` : '')
  )
}
function bulk(action) {
  const mac = action === 'onmac'
  const amount = shown.filter((r) => eligible(r, action)).length
  const text = mac ? t('Скачать все на Mac') : t('Загрузить все в TG')
  const title = amount
    ? text + ' · ' + amount
    : mac
      ? t('Все доступные файлы уже на Mac')
      : t('Нет новых файлов для Telegram')
  const button = btn(mac ? 'bulkcopy' : 'bulktg', text, mac ? 'copy' : 'upload', 'light bulk', '', title)
  return amount ? button : button.replace('<button ', '<button disabled ')
}
function fileRows() {
  return shown
    .map((r, i) => {
      const sd = driveState(r),
        mac = r.states.mac || r.states.export || (r.states.work === 'yes' ? 'work' : r.states.work)
      const parts = r.details.reduce((n, f) => n + (f.parts > 1 ? f.parts : 0), 0)
      const match = r.name.match(/_(?:20\d{6})(\d\d)(\d\d)\d\d/)
      const sub = [
        match ? match[1] + ':' + match[2] : '',
        r.details.some((f) => /\.lrf$/i.test(f.name)) ? 'LRF' : '',
        parts ? 'ZIP · ' + parts + ' ' + t('ч.') : '',
        r.conflict ? t('Конфликт имён') : '',
      ]
        .filter(Boolean)
        .join('  ·  ')
      return `<tr data-id="${r.id}" class="${sel.has(r.id) ? 'sel' : ''}"><td><input data-idx="${i}" type="checkbox" aria-label="${t('Выбрать')} ${esc(r.name)}" ${sel.has(r.id) ? 'checked' : ''}></td>
  <td>${btn('info', `<span class="filepic ${r.photo ? 'photo' : ''}">${icon(r.photo ? 'photo' : 'video')}</span><span class="cut">${esc(r.name)}<small>${esc(sub)}</small></span>`, '', 'filename', r.id, r.name)}</td>
  ${view === 'trip' && day ? '' : `<td>${date(r.day)}</td>`}
  <td class="nums">${r.unknown ? (r.size ? '≥ ' + bytes(r.size, 2) : '—') : bytes(r.size, 2)}</td>
  <td>${destination(r, 'onmac', mac)}</td>
  <td>${badge(r.states[sd], loc(sd))}</td><td>${destination(r, 'archive', r.states.tg)}</td>
  <td>${btn('info', '', 'more', 'muted', r.id, t('Действия с файлом'))}</td></tr>`
    })
    .join('')
}
function gallery(live) {
  const q = search.value.trim().toLowerCase()
  let focused = view === 'trip' && day && !q ? scope.filter((f) => f.day === day) : scope
  shown = focused.filter(
    (f) =>
      (!q || (f.name + ' ' + f.day + ' ' + f.trip).toLowerCase().includes(q)) &&
      (type === 'all' || (type === 'photo') === f.photo),
  )
  shown.sort(
    (a, b) =>
      dir *
        (sort === 'size'
          ? a.size - b.size
          : sort === 'day'
            ? a.day.localeCompare(b.day)
            : a.name.localeCompare(b.name)) || a.name.localeCompare(b.name),
  )
  const title = view === 'trip' ? tripLabel(trip) : labels[view] || loc(view)
  const ds = unique(scope.map((f) => f.day)).sort()
  const vol = ds.reduce(
    (a, d) =>
      a +
      (view === 'trip' || view === 'all' || view === 'tg'
        ? state.estimates[d] || sum(scope.filter((r) => r.day === d))
        : sum(scope.filter((r) => r.day === d))),
    0,
  )
  const meta = [ds.length ? range(ds) : '', count(scope), vol ? bytes(vol) : '']
    .filter(Boolean)
    .join('　·　')
  const local = view === 'trip' && day && !q
  const action =
    view === 'new' || view.startsWith('sd')
      ? btn('scope', t('Выбрать всё'), 'select', 'soft')
      : view === 'tg'
        ? btn(
            'telegram',
            state.telegram === 'ready' ? t('Синхронизация') : 'Telegram Desktop',
            'tg',
            'primary',
          )
        : view === 'mac'
          ? btn('finder', t('В Finder'), 'folder', 'soft')
          : btn(
              'scope',
              view === 'trip' && !q && type === 'all' ? t('Всю поездку') : t('Выбрать всё'),
              'select',
              'soft',
            )
  return `<div class="between title"><div><div class="line"><h1>${esc(title)}</h1>${view === 'trip' ? btn('edit', '', 'edit', '', trip, t('Изменить путешествие')) : ''}</div><p class="sub">${meta || t('Нет материалов')}</p></div><div class="actions">${action}</div></div>
 ${live ? livePanel(live,true) : ''}
 ${view === 'trip' ? folders() : ''}
 <div class="tableTop between"><div class="line"><h2>${local ? dayName(days.indexOf(day) + 1) : q ? t('Результаты поиска') : t('Файлы')}</h2><span class="counter">${shown.length}</span>${local ? btn('day', t('Все дни'), '', 'blue small', '') : ''}</div>
 <div class="line batch">${shown.length ? bulk('onmac') + bulk('archive') : ''}<div class="filter">${[t('Все'), t('Видео'), t('Фото')].map((v, i) => btn('filter', v, '', type === ['all', 'video', 'photo'][i] ? 'on' : '', ['all', 'video', 'photo'][i])).join('')}</div></div></div>
 ${
   shown.length
     ? `<div class="tableWrap"><table><thead><tr><th><input type="checkbox" id="all" aria-label="${t('Выбрать видимые файлы')}"></th><th>${sortButton('name', t('Имя файла'))}</th>${local ? '' : '<th>' + sortButton('day', t('Дата')) + '</th>'}<th>${sortButton('size', t('Размер'))}</th><th>Mac</th><th>${t('Карта')}</th><th>Telegram</th><th></th></tr></thead><tbody>${fileRows()}</tbody></table></div>`
     : `<div class="empty">${icon('folder')}<h3>${view === 'new' && !q ? t('Новых файлов нет') : t('Файлы не найдены')}</h3>${q ? t('Измени поисковый запрос') : view === 'new' ? t('Подключи карту или камеру DJI.') : ''}</div>`
 }`
}

// Live transfer counters. Only a Saved Messages receipt counts as delivery.
const amount = n => n ? bytes(n) : t('0 Б')
const percentage = (part, total) => total ? Math.min(100, Math.floor(100 * part / total)) : 0
const duration = seconds => {
  const minutes = Math.max(1, Math.ceil(seconds / 60))
  if (minutes < 60) return minutes + ' ' + t('мин')
  return Math.floor(minutes / 60) + ' ' + t('ч') + (minutes % 60 ? ' ' + minutes % 60 + ' ' + t('мин') : '')
}
function sessionProgress() {
  return state.jobs.find(j => j.live && j.state === 'waiting')?.live
}
function rateNote(p, step) {
  if (!p.active || p.stale || !step.speed) return ''
  return bytes(step.speed) + t('/с')
}
function eta(p, steps) {
  if (p.finished) return p.summaryVerified ? t('Сверка завершена') : t('Доставка завершена')
  if (!p.active) return t('Приостановлено')
  if (p.stale) return t('Нет свежих данных')
  const unfinished = steps.filter(step=>step.at<p.total)
  if (!unfinished.length) return t('Проверяем доставку')
  if (unfinished.some(step=>!step.speed || step.eta==null)) return t('Уточняем время')
  const secs = Math.max(1,...unfinished.map(s=>s.eta))
  const end = new Date((p.timestamp + secs) * 1000)
  const tomorrow = end.toDateString() !== new Date(p.timestamp * 1000).toDateString()
  return end.toLocaleTimeString(locale,{hour:'2-digit',minute:'2-digit',hour12:false}) + (tomorrow ? ' ' + t('завтра') : '') + ' ' + t('· ещё') + ' ' + duration(secs)
}
function fileLabel(name, p) {
  const m=name?.match(/_(\d{4})_D\.(\w+)(?:\.zip\.(\d+))?$/)
  if (!m) return ''
  return '№' + m[1] + (m[3] ? ' ' + t('· часть') + ' ' + Number(m[3]) + ' ' + t('из') + ' ' + p.partCount : ' · ' + m[2])
}
function fileStatus(kind,label,n,total) {
  const complete = n===total && total>0
  const hint=kind==='audit' && complete ? t('Сверка завершена') : label
  return `<div role="group" class="receipt-row ${kind}${complete?' done':n?' partial':''}" title="${hint}"
    aria-label="${hint} · ${t('Файлы')} · ${n} ${t('из')} ${total}">
    <i aria-hidden="true" style="--progress:${total?n/total*100:0}%">${complete?icon(kind==='delivery'?'tg':'check'):''}</i><span>${label}</span><b>${n}<small>/${total}</small></b></div>`
}
function dayTransfer(day, rows, tally, jobs=[]) {
  const p = sessionProgress()
  const pending = p?.daily?.find(d => d.day === day && d.delivered < d.count)
  const checked = rows.flatMap(r=>r.details).filter(f=>f.receiptChecked).length
  let transfer = ''
  const normal = jobs.filter(j=>j.action==='archive' && j.meter?.days?.[day] && !['done','cancelled'].includes(j.state))
  if (!pending && normal.length) {
    const stats=normal.map(j=>j.meter.days[day])
    const total=stats.reduce((n,d)=>n+d.total,0)
    const pos=stats.reduce((n,d)=>n+d.at,0)
    const label=normal.every(j=>['paused','error'].includes(j.state)) ? t('На паузе') :
      pos===total ? t('Ждём отметку') : t('Загрузка в Telegram')
    transfer=`<div class="day-caption"><span>${icon('tg')} ${label}</span><b>${percentage(pos,total)}%</b></div>
      ${meter(total?pos/total:0)}<div class="day-details">${t('Осталось')} ${amount(Math.max(0,total-pos))}</div>`
  }
  if (pending) {
    const prior = p.daily.filter(d => d.day < day).reduce((n,d) => n+d.size, 0)
    const sent = pending.at ?? Math.min(pending.size, Math.max(pending.confirmed, p.telegram.at - prior, 0))
    const fraction = pending.size ? Math.min(1,Math.max(0,sent/pending.size)) : 0
    const label = p.stale ? t('Последний замер') : !p.active ? t('На паузе') :
      fraction === 1 ? t('Ждём отметку') : sent || pending.submitted ? t('Загрузка в Telegram') : t('Ждёт отправки')
    const left = pending.left ?? Math.max(0, pending.size - sent)
    transfer = `<div class="day-caption"><span>${icon('tg')} ${label}</span><b>${percentage(fraction,1)}%</b></div>
      ${meter(fraction)}<div class="day-details">${t('Осталось')} ${amount(left)}</div>`
  }
  return `<div class="day-status ${transfer?'transmitting':''}">${transfer}
      ${fileStatus('delivery',t('Доставлено'),tally.tg,tally.total)}
      ${fileStatus('audit',t('Сверено'),checked,tally.total)}
    </div>`
}
function livePanel(p, compact = false) {
  const clock = eta(p,[p.mac,p.telegram])
  const done = p.delivered, total = p.count, sent = p.sent ?? done
  const asTime = new Date((p.ended || p.timestamp)*1000).toLocaleTimeString(locale)
  const cardReady = p.readerDone || p.prepared===p.total
  const updating = p.active && !p.stale && !p.finished
  const camera = cardReady ? t('Копирование завершено') : p.reading && updating ? fileLabel(p.reading,p) : t('Подготовка файлов')
  const upload = p.finished ? t('Доставка завершена') : p.sending && updating ? fileLabel(p.sending,p) :
      (p.pendingSend ?? p.pending) ? t('В очереди') + ' '+plural(p.pendingSend ?? p.pending,t('вложение'),t('вложения'),t('вложений')) : t('Ожидание файлов')
  const steps = (kind,title,step,now,ready,when) => {
    const pct = percentage(step.at,p.total)
    const left = step.left ?? Math.max(0,p.total-step.at)
    return `<div class="stage-row ${kind}"><div class="step-name">${icon(kind)}<div><b>${title}</b><small>${esc(now)}</small></div></div>
      <div class="step-meter"><div class="side-pair"><b>${ready?t('Готово'):pct+'%'}</b><span>${left ? t('Осталось') + ' '+amount(left) : ready?'': t('Сверка')}</span></div>
      <div role="progressbar" aria-label="${title}" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100">${meter(step.at/p.total,ready?'#22aa78':'#1683f2')}</div></div>
      <div class="step-eta"><b>${esc(when)}</b><small>${rateNote(p,step) || (ready ? t('Все файлы') : t('Замер скорости'))}</small></div>
    </div>`
  }
  const allDone=done===total
  const detail=compact ? btn('queue',t('Подробнее'),'next','blue small') : btn('desktop',t('Открыть Telegram'),'tg','light small')
  return `<section class="live-transfer ${compact?'compact':''}" aria-label="${t('Текущая загрузка в Избранное')}">
      <div class="side-pair hero-head"><div><span class="hero-icon">${icon('tg')}</span><div><strong><span>${allDone?t('Доставлено'):t('Передано')} ${sent} ${t('из')} ${plural(total,t('записи'),t('записей'),t('записей'))}</span></strong>
       <div class="hero-description">${t('Вся очередь ·')} ${amount(p.total)} ${t('· Сверено записей')} ${done} ${t('из')} ${total}</div></div></div>
       <div class="hero-end"><strong>${esc(clock)}</strong><small>${allDone ? t('Загрузка') : t('Окончание загрузки')}</small></div>
       ${detail}</div>
      <div class="marks" role="progressbar" aria-label="${t('Передано записей')}" aria-valuenow="${sent}" aria-valuemax="${total}">${Array.from({length:total},(_,i)=>'<i'+(i<done?' class="ok"':i<sent?' class="sent"':'')+'></i>').join('')}</div>
      ${!allDone ? steps('mac',t('Карта → Mac'),p.mac,camera,cardReady,cardReady?t('Скопировано'):eta(p,[p.mac])) +
        steps('tg','Mac → Telegram',p.telegram,upload,p.finished,eta(p,[p.telegram])) : ''}
      ${!compact ? `<div class="by-day">${(p.daily||[]).map(d=>`<div><b>${date(d.day)}</b><span>${d.prepared} ${t('подготовлено')}</span><span>${d.sent ?? d.delivered} ${t('из')} ${d.count} ${t('передано')}</span><b>${t('Сверено записей')} ${d.delivered}/${d.count}</b></div>`).join('')}</div>
       <div class="transfer-footer">${t('В Telegram ждут отправки')} ${plural(p.pendingSend ?? p.pending,t('вложение'),t('вложения'),t('вложений'))} ${t('· Ждут сверки')} ${p.waitingCheck || 0} ${t('· Подтверждено')} ${p.received} ${t('из')} ${p.documents} (${amount(p.confirmed)}) · ${p.ended ? t('Завершено') : t('Замер')} ${t('в')} ${asTime}</div>
       <div class="transfer-help">${t('Передачу, остаток и время оцениваем по чтению файлов. Синие деления ждут сверки. Зелёные означают, что в «Избранном» подтверждены все части записи и LRF.')}</div>` : ''}
    </section>`
}
function waitActions(j) {
  const w = j.wait
  if (!w || j.state !== 'waiting') return ''
  const files = (w.names || []).map((n) => `<div class="transferName">${esc(n)}</div>`).join('')
  const open = btn('desktop', t('Открыть Telegram'), 'tg', 'light')
  if (w.stage === 'ordered' && j.live) return livePanel(j.live)
  if (w.stage === 'ordered')
    return `<div class="hold"><b>${t('Отправка по порядку в «Избранное»')}</b>
      ${meter(j.amount ? j.at / j.amount : 0)}
      <p>${t('Доставлено')} ${bytes(j.at || 0)} ${t('из')} ${bytes(j.size)}${t('. Осталось добавить вложений —')} ${w.remaining}.</p>
      ${files ? `<details><summary>${t('Вложения в Telegram')}</summary>${files}</details>` : ''}
      <div class="actions">${open}</div></div>`
  const fetchDesktop = btn('desktopDownload',t('Скачать через Desktop'),'download','primary',j.id)
  if (w.stage === 'inbox' && j.downloadDay)
    return `<div class="hold"><b>${t('Скачай вложения из «Избранного»')}</b>
      <p>${t('Сохрани файлы в «Загрузки» или «Загрузки/Telegram Desktop» в любом порядке. DJI распакует каждую запись, как только получит все её части и сопутствующие файлы.')}</p>
      <details><summary>${t('Осталось скачать вложений')} · ${w.names.length}</summary>${files}</details>
      <div class="actions">${fetchDesktop}${open}${btn('inbox', t('Входящие DJI'), 'folder', 'soft')}</div></div>`
  if (w.stage === 'inbox')
    return `<div class="hold"><b>${t('Скачай вложения из «Избранного»')}</b><p>${t('Сохрани их в «Загрузки / Telegram Desktop» или во «Входящие» DJI. Приложение продолжит автоматически, когда будут готовы все части.')}</p>${files}<div class="actions">${fetchDesktop}${open}${btn('inbox', t('Входящие DJI'), 'folder', 'soft')}</div></div>`
  if (w.stage === 'send' && w.submitted)
    return `<div class="hold"><b>${t('Передано в очередь Telegram ·')} ${w.names.length} ${t('вложений')}</b>
    <p>${t('Открой группу целиком в «Избранном». DJI проверит имена, размеры и две галочки. Если распознавание недоступно, подтверди сверку вручную.')}</p>
    <details><summary>${t('Показать список')}</summary>${files}</details>
    <div class="actions">${open}${btn('sent',t('Сверить с «Избранным»'),'check','primary',j.id)}</div>
    <p class="muted small">${t('После подтверждения DJI продолжит со следующей записи. Повторно прикреплять эти файлы не нужно.')}</p></div>`
  if (w.stage === 'send')
    return `<div class="hold"><b>${t('Отправь файлы в «Избранное»')}</b><p>${w.manual ? t('Не удалось открыть окно отправки. Нажми «Показать файлы» и перетащи их в «Избранное».') : t('В Telegram Desktop выбери «Избранное». Если выбор чата не открылся, перетащи вложения из «Показать файлы».')} ${t('Отправь без сжатия.')}${w.groupItems || w.names.length > 1 ? ' ' + t('Оставь «Группировать» включённым, чтобы части одной записи и её LRF были вместе.') : ''} ${t('Следующую группу можно подготовить сразу после отправки. Сверка каждой группы остаётся обязательной.')} ${t('Автосверка и 📺 используют разрешения macOS на управление и запись экрана.')}</p>${files}
 <div class="actions">${btn('submitted',t('Отправил · готовить дальше'),'next','primary',j.id+'|'+w.packet)}${btn('sent', t('Сверить с «Избранным»'), 'check', 'light', j.id)}${btn('resend', t('Открыть в Telegram'), 'tg', 'light', j.id)}${btn('outbox', t('Показать файлы'), 'folder', 'soft', j.id)}</div>
 <p class="muted small">${t('Для проверки по SHA-256 скачай отправленные вложения обратно в папку Telegram Desktop или во «Входящие» DJI и нажми «Сверить файлы».')}</p></div>`
  if (w.stage === 'space') {
    const candidates=state.items.filter(r=>w.cleanup.includes(r.id))
    const allowCleanup=candidates.length===w.cleanup.length && removalReady(candidates)
    return `<div class="hold warn"><b>${t('Для следующей записи не хватает места')}</b><p>${esc(w.upcoming)}</p><p>${t('Нужно')} ${bytes(w.required, 2)} ${t('с учётом временных файлов. Свободно')} ${bytes(w.free, 2)}.</p>${allowCleanup ? `<p>${t('Можно освободить место за счёт уже отправленных записей этой очереди. Файлы на карте сохранятся.')}</p>${btn('spaceplan', t('Освободить место на Mac…'), 'trash', 'danger', j.id)}` : `<p>${t('Освободи место на Mac и продолжи задачу. Файлы на карте и в медиатеке сохранены.')}</p>`}</div>`
  }
  return ''
}
let spaceRequest, confirmationPacket
async function spaceReview(id) {
  const p = await api('/spaceplan', { id })
  spaceRequest = { token: p.token, id }
  const j = state.jobs.find((x) => x.id === id)
  dialog(
    t('Удалить с Mac и загрузить следующее?'),
    `<p>${t('DJI удалит без корзины только перечисленные копии из этой очереди. На Mac освободится до')} ${bytes(sum(p.detail), 2)}.</p>
 <p>${t('На карте и в Telegram файлы останутся.')}</p>
 <div class="flow">${p.detail.map((f) => `<div class="file">${esc(f.name)} · ${bytes(f.size, 2)}<small>${esc(f.path)}</small></div>`).join('')}</div>
 <p>${t('Дальше в очереди ·')} ${esc(j?.wait?.upcoming || '')}</p>`,
    btn('confirmSpace', t('Удалить с Mac и продолжить'), 'trash', 'danger', id),
  )
}
function sentReview(id) {
  const j = state.jobs.find((x) => x.id === id)
  if (!j || j.state !== 'waiting' || j.wait?.stage !== 'send') throw Error(t('Задача изменилась'))
  confirmationPacket = j.wait.packet
  dialog(
    t('Сверка при выгрузке'),
    `<p>${t('Сравни список с «Избранным» в Telegram Desktop. Размер в Telegram может округляться.')}</p>
 <div class="flow">${j.wait.names.map(n => `<div class="file">${esc(n)}<small>${bytes(j.wait.sizes?.[n],3)}</small></div>`).join('')}</div>
 <div class="audit-checks">
   <label class="check"><input type="checkbox" value="files">${t('Имена и размеры совпадают')}</label>
   <label class="check"><input type="checkbox" value="groups">${t('Все части и сопутствующие файлы на месте')}</label>
   <label class="check"><input type="checkbox" value="delivery">${t('Все вложения отмечены как доставленные')}</label>
 </div>
 <label class="check"><input type="checkbox" id="tagTv" checked>${t('Поставить 📺 этой группе через Telegram Desktop')}</label>`,
    btn('audit', t('Подтвердить сверку'), 'check', 'primary', id).replace('<button ','<button disabled '),
  )
  modal.querySelector('.audit-checks').onchange=()=>{
    modal.querySelector('[data-act=audit]').disabled=modal.querySelectorAll('.audit-checks input:checked').length!==3
  }
}
function jobMeter(j) {
  const m=j.meter
  if (!m || j.state==='cancelled') return ''
  const total=j.size, sent=m.at
  const ratio=total?Math.min(1,sent/total):0
  const left=Math.max(0,total-sent)
  const label=j.action==='archive' ? (sent>=total && m.complete<j.total ? t('Ждём отметку') : t('До конца передачи')) : t('Осталось')
  const groups=m.pending.flatMap(g=>g.names.map(n=>`<div class="transferName">${esc(n)}</div>`)).join('')
  const time=j.rate?.eta && Date.now()/1000-j.rate.measured<15 && !['paused','error'].includes(j.state) ? ' · '+duration(j.rate.eta) : ''
  return `<div class="batch-meter">
    <div class="between"><b>${label} · ${amount(left)}${time}</b><b>${percentage(sent,total)}%</b></div>
    ${meter(ratio)}
    <div class="between small"><span>${t('Завершено файлов')} · ${m.complete}/${j.total}</span>
      ${m.card?'<span>'+t('С карты на Mac')+' · '+m.copied+'/'+m.card+'</span>':''}</div>
    ${m.card && m.card===m.copied && j.state!=='done'?'<p class="card-ready">'+icon('check')+' '+t('Все файлы этой задачи скопированы с карты')+'</p>':''}
    ${j.taggedGroups?'<span class="small">📺 '+t('Групп с меткой')+' · '+j.taggedGroups+'</span>':''}
    ${m.submitted?'<details><summary>'+t('Групп на сверке')+' · '+m.submitted+'</summary>'+groups+'</details>':''}
    ${j.desktopNote?'<p class="warn">'+esc(message(j.desktopNote))+'</p>':''}
  </div>`
}
function queuePage() {
  return `<div class="between"><h1>${t('Очередь')}</h1>${btn('clear', t('Убрать завершённые'), '', 'soft')}</div><p class="sub">${t('Передачи продолжаются после закрытия вкладки.')}</p>${
    state.jobs.filter(j=>!j.hidden)
      .map((j) => {
        const running = j.state === 'running',
          finished = ['done', 'cancelled'].includes(j.state)
        if (j.live && (finished || j.wait?.stage === 'ordered')) return livePanel(j.live)
        let progress = j.amount ? j.at / j.amount : 0
        return `<div class="job"><div class="between"><h3>${actions[j.action]}</h3><span class="muted">${{ done: t('Готово'), waiting: j.wait?.stage === 'ordered' ? t('Передача') : t('Ждёт действия'), paused: t('Пауза'), cancelled: t('Отменено'), queued: t('В очереди'), running: t('Выполняется'), error: t('Ошибка') }[j.state]}</span></div>
 ${jobMeter(j)}
 ${j.downloadDay?'<p>~/Downloads/DJI/'+esc(j.downloadDay)+'/</p><p class="restored">'+t('Восстановлено файлов')+' · '+j.restored+' / '+j.total+'</p>'+(j.meter?'':meter(j.restored/j.total)):''}
 <p>${j.downloadDay && !running ? '' : esc(j.state === 'waiting' || finished ? (j.record || j.name).replace(/\.LRF$/i, '') : j.name)}</p>${j.error ? `<p class="red">${esc(message(j.error))}</p>` : ''}
 ${running ? `${meter(progress)}<p class="muted small">${esc(message(j.stage))} · ${j.total ? j.index + ' ' + t('из') + ' ' + j.total : t('Найдено') + ' ' + j.at} ${j.amount ? ' · ' + Math.floor(progress * 100) + '%' : ''} ${j.speed && j.amount && !['Сохранение вложений','Метка 📺'].includes(j.stage) ? ' · ' + bytes(j.speed) + t('/с') : ''}</p>` : ''}
 ${waitActions(j)}
 <div class="actions">${finished || j.wait?.stage === 'ordered' ? '' : btn(j.state === 'queued' || running ? 'pause' : 'resume', j.state === 'queued' || running ? t('Пауза') : j.state === 'waiting' && j.wait.stage === 'send' ? t('Сверить файлы') : j.state === 'waiting' && j.wait.stage === 'space' ? t('Место освобождено') : t('Продолжить'), j.state === 'queued' || running ? 'pause' : 'play', 'light', j.id) + (j.meter?.submitted?'':btn('cancel', t('Отменить'), '', 'red', j.id))}<span class="grow"></span><small>${j.size ? bytes(j.size) + ' · ' : ''}${new Date(j.created * 1000).toLocaleTimeString(locale)}</small></div></div>`
      })
      .join('') ||
    '<div class="empty">' +
      icon('queue') +
      `<h3>${t('Очередь пуста')}</h3>${t('Здесь появятся задачи копирования и отправки.')}</div>`
  }`
}
function selected() {
  return state.items.filter((r) => sel.has(r.id))
}
function updateDock() {
  const picked = selected()
  const visible = shown.filter((r) => sel.has(r.id)).length
  if ($('#all')) {
    $('#all').checked = visible === shown.length
    $('#all').indeterminate = visible > 0 && visible < shown.length
  }
  document.querySelectorAll('tr[data-id]').forEach((el) => {
    const y = sel.has(el.dataset.id)
    el.classList.toggle('sel', y)
    el.querySelector('input').checked = y
  })
  $('#dock').innerHTML =
    !picked.length || view === 'queue'
      ? ''
      : `<div>${btn('reset', '', 'close', '', '', t('Снять выделение'))}<span class="count">${t('Выбрано ·')} ${picked.length}</span>${ops(picked)} </div>`
}
function include(r, act, f) {
  if (r.conflict) return false
  if (act === 'onmac' || act === 'archive') {
    const card = (v) => v.places.some((x) => x in state.drives && (!view.startsWith('sd') || x === view))
    const local = (v) => v.places.some((x) => x === 'mac' || x === 'work' || x === 'export')
    const main = r.details.find((v) => v.name === r.name)
    if (main && !local(main) && !card(main) && !main.remoteComplete) return false
    if (act === 'archive') return !liveRow(r) && !f.remoteComplete && (local(f) || card(f))
    return (
      (!local(f) && (card(f) || f.remoteComplete)) ||
      (main && !local(main) && card(main) && card(f) && !f.places.includes('mac'))
    )
  }

  if (act === 'collect') return f.places.includes('work') && !f.places.includes('mac') && r.canUpload
  if ((act === 'upload' && !r.canUpload) || (act === 'download' && !r.canRestore)) return false
  const local = f.places.some((x) => ['mac', 'work'].includes(x))
  if (act === 'copy')
    return f.places.some((x) => x in state.drives) && !f.places.includes('mac') && (!local || r.new)
  return act === 'upload' ? local && (!f.parts || r.states.tg === 'partial') : f.parts && !local
}
function eligible(r, act) {
  return r.details.some((f) => include(r, act, f))
}
function ops(rows, long = false) {
  return (
    ['onmac', 'archive']
      .map((a, i) =>
        rows.some((r) => eligible(r, a))
          ? btn(
              'transfer',
              long ? actions[a] : [t('На Mac'), t('В Telegram')][i],
              ['copy', 'upload'][i],
              i === 0 ? 'primary' : 'light',
              a,
            )
          : '',
      )
      .join('') +
    (rows.some((r) => eligible(r, 'collect'))
      ? btn('transfer', long ? actions.collect : t('В медиатеку'), 'folder', 'soft', 'collect')
      : '') +
    removeButton(rows)
  )
}
async function submitRemoval(token,answer) {
  // Replace the actions synchronously. A one-use confirmation cannot be retried.
  const footer=modal.querySelector('footer')
  const error=$('#err')
  error.textContent=''
  if ($('#answer')) $('#answer').readOnly=true
  const waiting=t('Отправляю подтверждение…')
  footer.innerHTML=`<div class="submitting" role="status">${waiting}
    <div class="removal-bar" role="progressbar" aria-label="${waiting}"><i></i></div></div>`
  let result
  try {
    result=await api('/delete',{token,answer})
  } catch (e) {
    const reason=e instanceof TypeError || e instanceof SyntaxError ?
      t('Нет ответа от службы. Проверь статус на главной странице.') : e.message
    if (footer.isConnected && modal.open) {
      modal.querySelector('.delete-word')?.remove()
      error.textContent=reason
      footer.innerHTML=btn('close',t('Закрыть'),'','soft')
      footer.querySelector('button').focus()
    } else if (modal.open) {
      modal.addEventListener('close',()=>notify(reason),{once:true})
    } else notify(reason)
    await reload(true)
    return
  }
  if (footer.isConnected && modal.open) {
    modal.close()
    sel.clear()
    // A poll may already have observed this removal while the POST was in flight.
    if (state.removal?.id!==result.id) {
      state.deleting=true
      state.removal=result.removal
      $('#removal').innerHTML=removalPanel(result.removal)
    }
  }
  await reload(true)
  clearTimeout(pollTimer)
  pollTimer=setTimeout(poll,350)
}
function removalPanel(job) {
  if(!job) return ''
  const running = job.state==='running'
  const title = job.desktopReceipt && job.state!=='error' ? t('Обновление списка Telegram') : running ? t('Удаление файлов') : job.state==='error' ? t('Удаление остановлено') : t('Удаление завершено')
  const percent=job.total ? Math.floor(100*job.removed/job.total) : 0
  const where=job.locations.map(loc).join(', ')
  const close=running?'':btn('dismissRemoval','','close','muted',job.id,t('Закрыть'))
  const detail=job.error ? message(job.error) : running && !job.desktopReceipt && !job.removed ?
    t('Проверяю копии перед удалением…') : running ? t('Можно закрыть окно. Удаление продолжится в фоне.') : ''
  return `<section class="removal ${job.state}">
    <div class="between"><strong>${title}</strong><b>${percent}%</b>${close}</div>
    <div class="between"><span>${job.day ? date(job.day,true)+' · ' : ''}${esc(where)}</span>
      <span>${job.desktopReceipt?t('Убрано из списка'):t('Удалено')} ${job.removed}/${job.total}</span></div>
    <div class="removal-bar" role="progressbar" aria-label="${title}" aria-valuenow="${job.removed}" aria-valuemin="0" aria-valuemax="${job.total}">
      <i style="width:${percent}%"></i></div>
    ${detail ? '<small>'+esc(detail)+'</small>' : ''}</section>`
}
function render(reset = false) {
  if (!state?.ready) {
    $('#notice').textContent = state?.warning || ''
    return
  }
  trips = unique([...state.items].sort((a, b) => b.day.localeCompare(a.day)).map((r) => r.trip))
  if (!trips.includes(trip)) {
    trip = trips[0]
    day = undefined
  }
  if (!trip && view === 'trip') view = 'all'
  days = unique(state.items.filter((f) => f.trip === trip).map((r) => r.day)).sort()
  if (day === undefined || (day && !days.includes(day))) day = days.at(-1)
  scope = state.items.filter(viewRows)
  sidebar()
  $('#removal').innerHTML = removalPanel(state.removal)
  $('#notice').textContent = message(state.queueError || state.warning || state.tgError) || ''
  if (view !== 'queue' && state.jobs.some((j) => j.state === 'waiting' && !j.live)) {
    $('#notice').insertAdjacentHTML(
      'beforeend',
      btn('queue', state.jobs.some(j => j.wait?.stage === 'ordered') ? t('Передача в Telegram') : t('Очередь ждёт действия'), 'queue', 'blue small'),
    )
  }
  $('#crumb').innerHTML =
    `<span>${view === 'trip' ? t('Путешествия') : 'DJI Transfer'}</span>${icon('next')}<b class="cut">${esc(view === 'trip' ? tripLabel(trip) : labels[view] || loc(view))}</b>`
  const openLists = [...document.querySelectorAll('#page details')].map(el => el.open)
  const live = sessionProgress()
  $('#page').innerHTML = view === 'queue' ? queuePage() : gallery(live)
  if (!reset && view === 'queue') document.querySelectorAll('#page details').forEach((el,i) => { if (openLists[i]) el.open = true })
  if (reset) $('#scroll').scrollTop = 0
  updateDock()
}
async function reload(force = false) {
  const ticket = ++pending
  try {
    const data = await api('/state')
    if (ticket !== pending) return
    const str = JSON.stringify(data)
    if (!force && str === painted) return
    if (state?.update?.state !== 'failed' && data.update?.state === 'failed') {
      notify(t('Обновление не выполнено. Проверь update.log в папке DJI Transfer.'))
    }
    state = data
    painted = str
    if (data.ready) {
      if (
        lastConn !== undefined &&
        lastConn !== data.connection &&
        data.items.some(isNew) &&
        !modal.open &&
        !sel.size &&
        view !== 'queue'
      ) {
        view = 'new'
        type = 'all'
        search.value = ''
      }
      lastConn = data.connection
    }
    render()
  } catch (e) {
    if (ticket !== pending) return
    $('#notice').textContent = t('Нет связи с DJI Transfer. Открой DJI на рабочем столе.')
    painted = ''
  }
}

function dialog(title, body, footer = '', {after = '', intro = '', controls = ''} = {}) {
  modal.innerHTML = `<div class="between modal-head"><h2 id="mt">${esc(title)}</h2>${btn('close', '', 'close', 'muted', '', t('Закрыть'))}</div>
    ${intro}<div class="modal-body" tabindex="0" role="region" aria-labelledby="mt">${body}</div>
    ${controls}<div id="err" class="error" role="alert"></div>
    ${footer ? '<footer>' + btn('close', t('Отмена'), '', 'soft') + footer + '</footer>' : ''}${after}`
  if (!modal.open) modal.showModal()
  modal.scrollTop = 0
  modal.querySelector('.modal-body').scrollTop = 0
}
function info(id) {
  const r = state.items.find((r) => r.id === id)
  sel = new Set([id])
  updateDock()
  const locations = unique(r.details.flatMap((d) => Object.keys(d.paths)))
  dialog(
    r.name,
    `<p>${esc(tripLabel(r.trip))} · ${date(r.day, true)}</p>
 ${r.details
   .map(
     (f) =>
       `<div class="file"><div class="between"><b>${esc(f.name)}</b><span>${f.size ? bytes(f.size, 2) : '—'}</span></div>${Object.values(
         f.paths,
       )
         .map((p) => '<small>' + esc(p) + '</small>')
         .join(
           '',
         )}${stagedFor(r,state.jobs)[f.name]?'<small>'+t('Временно на Mac')+(stagedFor(r,state.jobs)[f.name]==='zip'?' · ZIP':'')+'</small>':''}${f.receiptChecked?'<small>'+t('Сверено с «Избранным»')+'</small>':''}${f.parts ? `<small>${t('Избранное ·')} ` + (f.parts === 1 ? t('целый файл') : plural(f.parts, t('часть ZIP'), t('части ZIP'), t('частей ZIP'))) + '</small>' : ''}</div>`,
   )
   .join('')}
 ${r.approx ? `<p>${t('Размер вложений в «Избранном» указан по данным Telegram Desktop и может быть округлён.')}</p>` : ''}
 ${r.conflict ? `<p class="warn">${t('Обнаружены разные файлы с одним именем. Разреши конфликт в Finder.')}</p>` : ''}
 ${!r.conflict && !checkedDelivery(r) ? '<p class="locked-note">'+removalReason([r])+'</p>' : ''}
 <div class="options">${locations.map((l) => btn('finder', esc(loc(l)) + ' ' + t('в Finder'), 'folder', 'soft', l)).join('')}${r.conflict ? '' : ops([r], true)}</div>`,
  )
}
function parseIndex(doc) {
  if (doc?.format==='dji-index-v1' && Array.isArray(doc.files))
    return doc.files.map(({name,day,size})=>({name,day,size}))
  const chats=[doc,...(Array.isArray(doc?.chats?.list)?doc.chats.list:[])]
  const saved=chats.filter(c=>c?.type==='saved_messages' && Array.isArray(c.messages))
  if (saved.length!==1) return []
  return saved[0].messages.flatMap(m=>{
    const name=m.file_name || (typeof m.file==='string'?m.file.split('/').pop():'')
    if (!/^(?:CAM|DJI)_[a-z0-9_-]+\.[a-z0-9]{2,8}(?:\.zip\.\d{3,})?$/i.test(name) ||
        !(m.file_size>0) || !Number.isSafeInteger(m.file_size)) return []
    return [{name,size:m.file_size,day:String(m.date||'').slice(0,10)}]
  })
}
async function readIndex(input) {
  const source=input.files[0]
  if (!source) return
  try {
    if (source.size>67108864) throw Error()
    const files=parseIndex(JSON.parse(await source.text()))
    if (!files.length || files.length>7000 || !input.isConnected || !modal.open) throw Error()
    dialog(t('Добавить список DJI'),`<p>${t('Вложений в списке')} · ${files.length}</p>
      <p>${t('Добавятся только новые имена, даты и размеры. Сверки и разрешения на удаление не переносятся.')}</p>
      <div class="flow">${files.map(f=>'<div class="file">'+esc(f.name)+'<small>'+bytes(f.size)+'</small></div>').join('')}</div>`,
      '<button class="primary" id="acceptIndex">'+t('Добавить список DJI')+'</button>')
    $('#acceptIndex').onclick=async function() {
      this.disabled=true
      try {
        const result=await api('/import-inventory',{files})
        modal.close()
        await reload(true)
        notify(t('Добавлено вложений')+' · '+result.added)
      } catch (e) {this.disabled=false;notify(e.message)}
    }
  } catch { notify(t('Проверь список DJI.')) }
}
function telegramDialog() {
  if (state.telegram === 'ready') return connect()
  dialog(
    'Telegram Desktop',
    `<p>${t('Используется «Избранное» в Telegram на этом Mac. Список вложений сохранён в DJI и не обновляется в реальном времени.')}</p>
 <p><b>${t('Скачать на Mac')}</b><br>${t('Загрузи перечисленные в очереди вложения из «Избранного». DJI найдёт их в «Загрузки / Telegram Desktop» или во «Входящих» и распакует ZIP.')}</p>
 <p><b>${t('Файлы Telegram Premium · до 3,9 ГБ каждый')}</b></p>
 <p><b>${t('Загрузить в Telegram')}</b><br>${t('Выбери «Избранное», отправь как файл и дождись окончания отправки. Вернись в очередь DJI для подтверждения.')}</p>
 <div class="actions">${btn('inbox', t('Входящие DJI'), 'folder', 'soft')}${btn('desktop', t('Открыть Telegram'), 'tg', 'primary')}</div>
 <p><b>${t('Медиатека на другом Mac')}</b><br>${t('Открой список DJI с другого Mac или экспорт «Избранного» в формате JSON. Список содержит имена и даты съёмки. Храни его отдельно от GitHub.')}</p>
 <div class="actions">${btn('exportIndex',t('Сохранить список DJI'),'download','light')}
 ${btn('importIndex',t('Добавить список DJI'),'folder','soft')}<input hidden type="file" id="indexFile" accept=".json"></div>`,
    '',
    {after:btn('advanced', t('Настроить Telegram API'), '', 'blue small')},
  )
}
function connect(step = state.telegram) {
  if (step === 'ready') {
    dialog(
      'Telegram',
      `<p>${t('Подключено «Избранное». Сканируются вложения DJI в «Избранном».')}</p><p>${state.synced ? t('Обновлено') + ' ' + new Date(state.synced * 1000).toLocaleString(locale) : t('Сверка ещё не выполнена.')}</p>`,
      btn('sync', t('Обновить «Избранное»'), 'refresh', 'primary'),
    )
    return
  }
  const inputs =
    step === 'start'
      ? `<p>${t('Для доступа к «Избранному» создай приложение в разделе')} <a href="https://my.telegram.org/apps" target="_blank" rel="noreferrer">API development tools</a>${t('. Введи данные здесь, на этом Mac.')}</p>
 <label>API ID<input name="api" inputmode="numeric" autocomplete="off"></label>
 <label>API Hash<input name="hash" type="password" autocomplete="off"></label>
 <label>${t('Телефон Telegram')}<input name="phone" type="tel" placeholder="+7 000 000 00 00"></label>
 <small>${t('После входа DJI сверит список вложений DJI в «Избранном». Сессия сохраняется в личной папке приложения на Mac.')}</small>`
      : step === 'code'
        ? `<label>${t('Код входа из Telegram')}<input autocomplete="one-time-code" inputmode="numeric" name="code"></label>`
        : `<label>${t('Пароль двухэтапной проверки')}<input type="password" autocomplete="off" name="password"></label>`
  dialog(
    t('Подключить Telegram'),
    inputs,
    btn('login', step === 'start' ? t('Получить код') : t('Продолжить'), '', 'primary', step),
    {after:step !== 'start' ? btn('login', t('Начать заново'), '', 'blue', 'reset') : ''},
  )
}
function tripEdit() {
  dialog(
    t('Путешествие'),
    `<p>${t('Выбери дни и задай общее название. Можно объединить поездки или перенести один день. Файлы на диске останутся на месте.')}</p>
 <label>${t('Название')}<input id="title" maxlength="70" value="${esc(trip)}" list="trips"></label><datalist id="trips">${trips.map((t) => '<option value="' + esc(t) + '">').join('')}</datalist>
 <div class="flow">${unique(state.items.map((f) => f.day))
   .sort()
   .reverse()
   .map(
     (d) =>
       `<label class="check"><input type="checkbox" value="${d}" ${days.includes(d) ? 'checked' : ''}>${date(d, true)} <small class="cut">${esc(state.items.find((f) => f.day === d).trip)}</small></label>`,
   )
   .join('')}</div>`,
    btn('saveTrip', t('Сохранить'), '', 'primary'),
  )
}

function transfer(action) {
  const rows = selected().filter((r) => eligible(r, action))
  if (!rows.length) throw Error(t('Нет новых файлов для этого действия.'))
  const relevant = rows.flatMap((r) => r.details.filter((f) => include(r, action, f)))
  const archive = action === 'archive',
    desktop = state.telegram !== 'ready'
  const fromTG = (f) => !f.places.some((l) => l in state.drives) && f.remoteComplete
  const n = sum(relevant)
  const toStage = archive
    ? sum(relevant.filter((f) => !f.places.some((l) => ['work', 'mac', 'export'].includes(l))))
    : n
  const extra = archive
    ? Math.min(3.9e9, Math.max(0, ...relevant.map((f) => f.size)))
    : action === 'onmac' && !desktop
      ? Math.max(0, ...relevant.filter((f) => f.parts > 1 && fromTG(f)).map((f) => f.size))
      : 0
  const low = toStage + extra + 536870912 > state.mac.free
  const offer = low && action === 'onmac' && rows.some((r) => eligible(r, 'archive'))
  const text = archive
    ? t('DJI обработает записи по одной. Каждую запись с карты сначала скопирует на Mac вместе с LRF, затем подготовит для «Избранного». Большие файлы разделит на части.')
    : action === 'collect'
      ? t('Рабочие файлы попадут в «Фильмы / DJI». Исходный проект останется на месте.')
      : t('DJI скопирует недостающие файлы в «Фильмы / DJI» по поездкам и дням. Файлы на карте останутся на месте.')
  const tip =
    desktop && archive
      ? t('В Telegram Desktop выбери «Избранное». Отправляй каждую запись отдельной группой файлов без сжатия. Если вложений больше десяти, DJI подготовит несколько групп. Подтверди доставку в очереди DJI.')
      : desktop && action === 'onmac' && relevant.some(fromTG)
        ? t('Для записей из Telegram скачай вложения в «Избранном». DJI подхватит их и автоматически распакует все части.')
        : ''
  dialog(
    actions[action],
    `<p>${count(rows)} · ${plural(relevant.length, t('файл'), t('файла'), t('файлов'))} · ${bytes(n)}</p><p>${text}</p>
 ${tip ? '<p>' + tip + '</p>' : ''}${archive ? '<p>'+t('Файлы Telegram Premium · до 3,9 ГБ каждый')+'</p>' : ''}<p>${t('Свободно на Mac ·')} ${bytes(state.mac.free, 2)}</p>
 ${archive ? `<p class="${low ? 'warn' : ''}">${low ? t('Вся группа на Mac не поместится.') + ' ' : ''}${t('Если места не хватит, с Mac можно будет удалить только сверенные копии из этой очереди. Каждый раз потребуется подтверждение. Оригиналы на карте сохранятся.')}</p>` : low ? `<p class="warn">${t('На всю группу с временными файлами места не хватит. Можно подобрать часть записей.')}${offer ? ' ' + t('Или отправить через Mac только то, чего ещё нет в Telegram.') : ''}</p>` : ''}
 <div class="flow">${relevant.map((f) => `<div class="file between"><span>${esc(f.name)}</span><small>${bytes(f.size, 2)}</small></div>`).join('')}</div>`,
    !archive && low
      ? btn('fit', t('Подобрать группу'), '', 'soft', action) +
          (offer ? btn('serial', t('По очереди в Telegram'), '', 'primary') : '')
      : (desktop && action==='onmac' && relevant.some(fromTG) ? btn('desktopMac',t('Скачать через Desktop'),'download','primary',action) : '')+
          btn('enqueue', t('В очередь'), '', 'primary', action),
  )
}
function inventory(rows) {
  const files=rows.flatMap(r=>r.details)
  const audited=files.filter(f=>f.receiptChecked).length
  return '<p class="inventory">'+t('Сверено с «Избранным»')+' · <b>'+audited+' / '+files.length+'</b></p>'
}
function fileList(files) {
  return '<div class="flow">'+files.map(f=>'<div class="file">'+esc(f.name)+'<small>'+
    esc(bytes(f.size,2))+' · '+(f.receiptChecked?t('Сверено'):t('Без сверки'))+'</small></div>').join('')+'</div>'
}
function dayLocation(value) {
  const [d, key] = value.split('|')
  const rows=dayItems(d)
  const options=storageOptions(rows,key,state.drives,state.jobs)
  const title=({sd:t('Карта'),mac:'Mac',tg:'Telegram'})[key]+' · '+date(d,true)
  const files=rows.flatMap(r=>r.details.filter(f=>options.some(l=>l==='staged' ?
    stagedFor(r,state.jobs)[f.name] : f.places.includes(l))))
  const desktop=key==='tg' && (state.telegram!=='ready'||files.some(f=>!f.remoteLive))
  const labels=rows.flatMap(r=>r.details.flatMap(f=>f.attachments||[]))
  const list=desktop && labels.length ? '<div class="flow">'+labels.map(n=>'<div class="file">'+esc(n)+'</div>').join('')+'</div>' : fileList(files)
  const audit=inventory(rows)+(removalReady(rows) && files.some(f=>f.deliveryAudit) ?
    '<p class="small">'+t('Сверены имена, размеры в Telegram, группы и доставка. Побайтовая проверка требует скачивания.')+'</p>':'')
  if(!files.length) return dialog(title,audit+'<p>'+t('Здесь нет доступных файлов за этот день.')+'</p>')
  if(!removalReady(rows)) return dialog(title,audit+'<p class="locked-note">'+removalReason(rows)+'</p>'+list,
    removeButton(rows,'planDay'))
  const body=audit+list
  if (desktop) return dialog(title,body+'<p>'+t('В режиме Desktop удали выбранные сообщения в самом «Избранном». Прямое удаление доступно после подключения Telegram API и обновления списка.')+'</p>',
    btn('desktop',t('Открыть Telegram'),'tg','primary')+
    (files.every(f=>!f.remoteLive) ? removeButton(rows,'reportRemoval',d,' · Telegram Desktop','danger') : ''))
  const actions=options.map(l=>removeButton(rows,'planDay',d+'|'+l,options.length>1?' · '+esc(loc(l)):'','danger')).join('')
  const scope=options.length===1 ? '<p class="scope">'+esc(loc(options[0]))+' · '+files.length+' · '+bytes(sum(files))+'</p>' : ''
  dialog(title,audit+scope+list,actions)
}
function restoreDay(d) {
  const rows=dayItems(d)
  const files=rows.flatMap(r=>r.details).filter(f=>f.remoteComplete)
  const direct=state.telegram==='ready' && files.every(f=>f.remoteLive)
  const size=sum(files)
  const count=rows.reduce((n,r)=>n+r.details.length,0)
  const required=direct ? size+Math.max(0,...files.filter(f=>f.parts>1).map(f=>f.size)) : 2*size
  const attachments=files.flatMap(f=>f.attachments||[])
  const names=!direct && attachments.length ? '<div class="flow">'+attachments.map(n=>'<div class="file">'+esc(n)+'</div>').join('')+'</div>' : fileList(files)
  const space=required+536870912>state.mac.free
  dialog(t('Скачать день')+' · '+date(d,true),
    '<p><b>Telegram → ~/Downloads/DJI/'+esc(d)+'/</b></p>'+
    '<p>'+t('Файлы')+' · '+files.length+' / '+count+' · '+bytes(size,2)+'<br>'+t('Свободно на Mac ·')+' '+bytes(state.mac.free,2)+'</p>'+
    (files.length!==count?'<p class="warn">'+t('Часть файлов отсутствует в Telegram. В очередь попадут только полные комплекты частей.')+'</p>':'')+
    (space?'<p class="warn">'+t('На весь день места не хватает. Загрузка остановится перед записью, которая не помещается.')+'</p>':'')+
    '<p>'+(direct?t('DJI скачает файлы из «Избранного» через Telegram API.'):t('В Telegram Desktop скачай указанные вложения из «Избранного» в «Загрузки» или «Загрузки/Telegram Desktop». Для ZIP потребуется место и под части, и под видео.'))+'</p>'+
    (direct?'':'<p>'+t('Разреши управление Mac и оставь «Избранное» открытым на нужной дате. DJI сохранит вложения во «Входящие» и распакует их в «Загрузки».')+'</p>')+
    '<p>'+t('Все части ZIP соберутся автоматически. Исходные вложения и существующие файлы останутся на месте.')+'</p>'+names,
    (direct?'':btn('desktopDay',t('Скачать через Desktop'),'download','primary',d))+
    btn('startDay',direct?t('Скачать день'):t('Ждать файлы и распаковать'),'download',direct?'primary':'light',d))
}

function chooseRemoval() {
  if(!removalReady(selected())) throw Error(removalReason(selected()))
  const places = unique(selected().flatMap((r) => Object.keys(r.states)))
  dialog(
    t('Откуда удалить?'),
    `<p>${t('Выбрано материалов ·')} ${selected().length}${t('. Оригиналы и LRF будут удалены вместе в отмеченных местах.')}</p>
 ${places
   .map((l) => {
     let disabled = l === 'tg' ? state.telegram !== 'ready' || selected().some(r=>r.details.some(f=>!f.remoteLive)) : l.startsWith('sd') && !state.drives[l]
     let text =
       l === 'work'
         ? t('Файлы из проекта монтажа')
         : disabled
           ? l === 'tg'
             ? t('Управляй удалением в Telegram Desktop')
             : t('Подключи носитель')
           : ''
     return `<label class="check"><input type="checkbox" value="${esc(l)}" ${disabled ? 'disabled' : ''}><span>${esc(loc(l))}${text ? '<br><small>' + text + '</small>' : ''}</span></label>`
   })
   .join('')}`,
    btn('plan', t('Удалить'), 'trash', 'danger'),
  )
}
let plan, reviewId=0
async function requestReview(path,body,day) {
  const source=modal.querySelector('footer')
  const id=++reviewId
  const current=()=>modal.open && source.isConnected && id===reviewId
  let preview
  try {
    preview=await api(path,body)
  } catch (e) {
    if (current()) throw e
    return
  }
  // Never replace another selection with a late response.
  if (!current()) return
  plan={...preview,day}
  review()
}
function review() {
  const desktop=plan.desktopReceipt
  const danger=plan.last.length>0
  const locations=unique(plan.detail.map(f=>loc(f.loc)))
  const names=desktop ? plan.detail.flatMap(f=>f.attachments) : []
  const title=desktop ? t('Удаление в Telegram Desktop') :
    danger ? t('Удаление последней копии') : t('Удалить выбранные файлы?')
  const count=n=>plural(n,t('файл'),t('файла'),t('файлов'))
  const scope=desktop ? t('Вложений в списке')+' · '+names.length :
    count(plan.detail.length)+' · '+bytes(sum(plan.detail))
  const notice=desktop ? t('Удали перечисленные вложения в «Избранном». Подтверди здесь только после удаления всей группы. DJI обновит список на этом Mac.') :
    danger ? t('Файлы будут удалены без Корзины. Их можно потерять навсегда.') : t('Файлы будут удалены без корзины. Остальные копии сохранятся.')
  const intro=`<div class="delete-summary">
    <div class="between"><span>${esc(locations.join(' · '))}${plan.day?' · '+date(plan.day,true):''}</span><b>${scope}</b></div>
    <div class="delete-warning" id="deleteWarning">${icon('warning')}<div>
      ${danger?'<strong>'+t('Без другой подтверждённой копии')+' · '+count(plan.last.length)+'</strong>':''}
      ${notice}</div></div></div>`
  const files=desktop ? names.map(n=>`<div class="file">${esc(n)}</div>`) : plan.detail.map(f=>{
    const path=f.path || t('Избранное ·')+' '+plural(f.count,t('вложение'),t('вложения'),t('вложений'))
    // A Desktop listing alone cannot promise that the file can be restored.
    const kept=(f.kept||[]).filter(l=>l!=='tg' || !danger)
    const remaining=kept.length ? [t('Останется')+' · '+kept.map(loc).join(', ')] : []
    if (danger && f.kept?.includes('tg')) remaining.push(t('В списке Telegram'))
    return `<div class="file"><div class="between"><b>${esc(f.name)}</b><span>${bytes(f.size,2)}</span></div>
      <small>${esc(path)}</small>${remaining.length?'<small>'+esc(remaining.join(' · '))+'</small>':''}</div>`
  })
  const word=t('УДАЛИТЬ')
  const prompt=t('Введи УДАЛИТЬ, чтобы подтвердить')
  const controls=danger ? `<label class="delete-word">
    <span>${prompt.replace(word,'<b>'+word+'</b>')}</span>
    <span class="word-entry"><input id="answer" autocomplete="off" spellcheck="false" required
      aria-describedby="deleteWarning err">${icon('check')}</span></label>` : ''
  const buttons=desktop ? btn('desktop',t('Открыть Telegram'),'tg','soft')+btn('confirmReport',t('Я удалил в Telegram'),'check','danger') :
    btn('confirmDelete',t('Подтвердить удаление'),'trash','danger')
  dialog(title,files.join(''),buttons,{intro,controls})
  if (!danger) return
  const input=$('#answer')
  const confirm=modal.querySelector('footer .danger')
  input.oninput=()=>{
    if (input.readOnly) return
    confirm.disabled=input.value!==word
    confirm.title=confirm.disabled ? prompt : ''
    const mismatch=!word.startsWith(input.value)
    input.setAttribute('aria-invalid',String(mismatch))
    $('#err').textContent=mismatch ? t('Введи слово УДАЛИТЬ') : ''
    input.parentElement.classList.toggle('matched',!confirm.disabled)
  }
  input.oninput()
  input.focus({preventScroll:true})
}
function switchView(v) {
  view = v
  type = 'all'
  sel.clear()
  prev = -1
  search.value = ''
  day = undefined
  if (innerWidth <= 990) document.body.classList.add('hide')
  render(true)
}
async function versions() {
  dialog(t('Версии DJI Transfer'),`<p>${t('Проверяю релизы на GitHub…')}</p>`)
  const data = await api('/versions', {})
  if (!modal.open || $('#mt').textContent !== t('Версии DJI Transfer')) return
  const pendingUpdate = state.update?.state === 'preparing' && Date.now()/1000 - state.update.time < 1200
  const busy = state.deleting || state.jobs.some(j => !['done','cancelled'].includes(j.state))
  const status = data.latest ? t('На GitHub') + ' ' + esc(data.latest) : t('Не удалось получить список релизов.')
  const note = !data.installed ? t('Открыта версия для разработки. Установи релиз через manage.py.') :
    pendingUpdate ? t('Обновление готовится. Окно обновится после перезапуска.') :
    busy ? t('Сначала заверши все передачи.') :
    t('Меняется только приложение. Медиатека и файлы останутся на месте.')
  const links = `<p><a href="https://github.com/salfetka8387/dji-transfer/releases" target="_blank" rel="noreferrer">${t('История версий ↗')}</a></p>`
  const buttons = !data.installed || busy || pendingUpdate ? '' :
    (data.previous ? btn('rollback',t('Вернуть') + ' '+esc(data.previous),'','soft',data.previous) : '') +
    (data.newer ? btn('update',t('Обновить до') + ' '+esc(data.latest),'','primary',data.latest) : '')
  dialog(t('Версии DJI Transfer'),`<p>${t('На Mac')} ${esc(state.release)} · ${status}</p><p>${note}</p>${links}`,buttons)
}
async function doAction(a, v) {
  if (a === 'dayLocation') return dayLocation(v)
  if (a === 'restoreDay') return restoreDay(v)
  if (a === 'startDay' || a === 'desktopDay') {
    const ids=dayItems(v).filter(r=>r.details.some(f=>f.remoteComplete)).map(r=>r.id)
    await api('/add',{action:'dayrestore',ids,assist:a==='desktopDay'})
    modal.close()
    await reload(true)
    switchView('queue')
    return
  }
  if (a === 'reportRemoval') {
    const rows=dayItems(v)
    if (!removalReady(rows)) throw Error(removalReason(rows))
    return requestReview('/desktop-removal',{ids:rows.map(r=>r.id)},v)
  }
  if (a === 'planDay') {
    const [d,l]=v.split('|')
    const rows=dayItems(d)
    if(!removalReady(rows)) throw Error(removalReason(rows))
    const ids=rows.map(r=>r.id)
    return requestReview('/plan',{locations:[l],ids},d)
  }
  if (a === 'versions') return versions()
  if (a === 'update' || a === 'rollback') {
    await api('/switch', {op:a,version:v})
    modal.close()
    notify(t('Готовлю') + ' '+v+t('. Приложение перезапустится после проверки.'))
    return
  }
  if (a === 'sidebar') {
    const hidden = document.body.classList.toggle('hide')
    if (!compactNav.matches) wideNavHidden = hidden
  }
  if (a === 'nav' || a === 'queue') switchView(v || 'queue')
  if (a === 'goTrip') {
    trip = v
    switchView('trip')
  }
  if (a === 'close') modal.close()
  if (a === 'finder') await api('/open', v ? { ids: [...sel], loc: v } : {})
  if (a === 'refresh') {
    if (refreshing) return
    refreshing = true
    const b = $('[data-act=refresh]')
    b.classList.add('spinning')
    try {
      await api('/scan', {})
      await reload(true)
      notify(t('Список на Mac и карте обновлён'))
    } finally {
      refreshing = false
      b.classList.remove('spinning')
    }
  }
  if (a === 'day' || a === 'filter') {
    if (a === 'day') {
      day = v
      search.value = ''
      type = 'all'
    } else type = v
    sel.clear()
    prev = -1
    render()
  }
  if (a === 'sort') {
    dir = v === sort ? -dir : 1
    sort = v
    prev = -1
    render()
  }
  if (a === 'info') info(v)
  if (a === 'edit') tripEdit()
  if (a === 'saveTrip') {
    const title = $('#title').value.trim()
    await api('/trip', { title, days: [...modal.querySelectorAll('input:checked')].map((x) => x.value) })
    modal.close()
    trip = title
    day = undefined
    sel.clear()
    await reload(true)
  }

  if (a === 'scope') {
    sel = new Set((view === 'trip' && !search.value && type === 'all' ? scope : shown).map((r) => r.id))
    updateDock()
  }
  if (['bulkcopy', 'bulktg', 'rowmac', 'rowtg', 'serial'].includes(a)) {
    const action = ['bulkcopy', 'rowmac'].includes(a) ? 'onmac' : 'archive'
    const rows =
      a === 'serial'
        ? selected().filter((r) => eligible(r, 'onmac'))
        : a.startsWith('row')
          ? shown.filter((r) => r.id === v)
          : shown
    sel = new Set(rows.filter((r) => eligible(r, action)).map((r) => r.id))
    updateDock()
    transfer(action)
  }
  if (a === 'reset') {
    sel.clear()
    updateDock()
  }
  if (a === 'fit') {
    let free = state.mac.free - 536870912,
      extra = 0
    const fit = []
    for (const r of selected().filter((r) => eligible(r, v))) {
      const fs = r.details.filter((f) => include(r, v, f))
      const needed = sum(fs)
      const high =
        v === 'onmac' && state.telegram === 'ready'
          ? Math.max(
              extra,
              ...fs
                .filter((f) => f.parts > 1 && !f.places.some((l) => l in state.drives))
                .map((f) => f.size),
            )
          : 0
      if (needed + high <= free) {
        free -= needed
        extra = high
        fit.push(r.id)
      }
    }
    if (!fit.length) throw Error(t('Даже один из выбранных файлов не помещается.'))
    sel = new Set(fit)
    updateDock()
    transfer(v)
  }
  if (a === 'transfer') transfer(v)
  if (a === 'remove') chooseRemoval()
  if (a === 'plan') {
    if(!removalReady(selected())) throw Error(removalReason(selected()))
    const locations = [...modal.querySelectorAll('input:checked')].map((f) => f.value)
    if (!locations.length) throw Error(t('Отметь хотя бы одно место'))
    return requestReview('/plan',{locations,ids:[...sel]})
  }
  if (a === 'confirmDelete' || a === 'confirmReport') {
    if (!plan || plan.desktopReceipt!==(a==='confirmReport')) throw Error(t('Проверь список заново'))
    if (plan.last.length && $('#answer')?.value!==t('УДАЛИТЬ')) throw Error(t('Введи слово УДАЛИТЬ'))
    const answer=plan.last.length ? 'УДАЛИТЬ' : 'ok'
    await submitRemoval(plan.token,plan.desktopReceipt ? 'desktop-removed:'+answer : answer)
  }
  if (a === 'dismissRemoval') {
    await api('/dismiss-removal',{id:v})
    await reload(true)
  }
  if (a === 'enqueue' || a === 'sync' || a === 'desktopMac') {
    await api('/add', {
      action: a === 'sync' ? 'sync' : v,
      assist: a==='desktopMac',
      ids:
        a === 'sync' ? [] : [...sel].filter((id) => state.items.some((r) => r.id === id && eligible(r, v))),
      source: view.startsWith('sd') ? view : null,
    })
    modal.close()
    sel.clear()
    await reload(true)
    switchView('queue')
  }
  if (a === 'telegram') telegramDialog()
  if (a === 'exportIndex') {
    const data=await api('/inventory',{})
    const url=URL.createObjectURL(new Blob([JSON.stringify(data)],{type:'application/json'}))
    const anchor=document.createElement('a')
    anchor.href=url
    anchor.download='DJI-Index.json'
    anchor.click()
    setTimeout(()=>URL.revokeObjectURL(url),30000)
  }
  if (a === 'importIndex') {
    const input=$('#indexFile')
    input.value=''
    input.onchange=()=>readIndex(input)
    input.click()
  }
  if (a === 'advanced') connect()
  if (['inbox', 'desktop', 'outbox'].includes(a)) await api('/' + a, { id: v })
  if (a === 'login') {
    const fields = Object.fromEntries([...modal.querySelectorAll('input')].map((x) => [x.name, x.value]))
    const r = await api('/login', { step: v, ...fields })
    await reload(true)
    if (r.step === 'ready') {
      modal.close()
      switchView('queue')
    } else connect(r.step)
  }

  if (a === 'submitted') {
    const [id, packet]=v.split('|')
    await api('/control',{id,op:'submitted',packet})
    await reload(true)
  }
  if (a === 'sent') sentReview(v)
  if (a === 'audit') {
    const checks=[...modal.querySelectorAll('.audit-checks input:checked')].map(i=>i.value)
    await api('/control',{op:'audit',id:v,packet:{packet:confirmationPacket,checks,tag:!!$('#tagTv')?.checked}})
    modal.close()
    await reload(true)
  }
  if (a === 'spaceplan') await spaceReview(v)
  if (a === 'confirmSpace') {
    if (spaceRequest?.id !== v) throw Error(t('Проверь список заново'))
    await submitRemoval(spaceRequest.token,'ok')
    spaceRequest = null
  }
  if (['pause', 'resume', 'resend', 'ack', 'cancel', 'clear','desktopDownload'].includes(a)) {
    await api('/control', { op: a, id: v, packet: a === 'ack' ? confirmationPacket : undefined })
    if (a === 'ack') modal.close()
    await reload(true)
  }
}
document.addEventListener('click', async (e) => {
  if (innerWidth <= 990 && !document.body.classList.contains('hide') && e.target.closest('main')) {
    document.body.classList.add('hide')
    return
  }
  let b = e.target.closest('button[data-act]')
  if (b) {
    if (b.disabled) return
    const a = b.dataset.act
    b.disabled = true
    try {
      await doAction(a, b.dataset.v)
    } catch (error) {
      notify(error.message)
    } finally {
      b.disabled = false
    }
    return
  }
  if (e.target === modal && e.target.getBoundingClientRect().left > e.clientX) modal.close()
  if (e.target.id === 'all') {
    for (const f of shown) e.target.checked ? sel.add(f.id) : sel.delete(f.id)
    updateDock()
    return
  }
  let tr = e.target.closest('tr[data-id]')
  if (tr) {
    let i = shown.findIndex((f) => f.id === tr.dataset.id)
    if (e.shiftKey && prev >= 0) {
      for (const f of shown.slice(Math.min(prev, i), Math.max(prev, i) + 1)) sel.add(f.id)
    } else if (sel.has(tr.dataset.id)) sel.delete(tr.dataset.id)
    else sel.add(tr.dataset.id)
    prev = i
    updateDock()
  }
})
search.oninput = () => {
  if (view === 'queue') view = 'all'
  sel.clear()
  prev = -1
  render(true)
}
document.addEventListener('keydown', (e) => {
  if (modal.open) return
  if (e.key === 'Escape') {
    sel.clear()
    search.value = ''
    render()
  }
  if ((e.metaKey || e.ctrlKey) && e.code === 'KeyK') {
    e.preventDefault()
    search.focus()
  }
  if (
    (e.metaKey || e.ctrlKey) &&
    e.code === 'KeyA' &&
    document.activeElement !== search &&
    view !== 'queue'
  ) {
    e.preventDefault()
    sel = new Set(shown.map((f) => f.id))
    updateDock()
  }
})
function routeTelegram() {
  if (location.hash === '#queue' && state?.ready && !modal.open) {
    history.replaceState(null, '', location.pathname)
    switchView('queue')
    return
  }
  if (location.hash !== '#telegram' || !state?.ready) return
  history.replaceState(null, '', location.pathname)
  if (!modal.open) telegramDialog()
}
window.addEventListener('hashchange', routeTelegram)
let pollTimer
async function poll() {
  await reload()
  routeTelegram()
  clearTimeout(pollTimer)
  pollTimer=setTimeout(poll, state?.deleting ? 350 : state?.jobs.some((j) => j.state === 'running') || !state?.ready ? 900 : state?.jobs.some(j => j.live?.active) ? 2000 : 3500)
}
poll()

// Keep a single JS entry point so the original Mac updater can install this release.
function translationCatalog() {
  // Russian source labels map to English and Simplified Chinese. Keep user data separate.
  return new Map([
    ["Не удалось проверить открытые файлы Telegram. Повтори попытку.",["Could not check which files Telegram has open. Try again.","无法检查 Telegram 正在使用的文件。请重试。"]],
    ["Не удалось сохранить очередь. Проверь место на Mac. Запись повторится автоматически.",["Could not save the queue. Check available space on your Mac. Saving will retry automatically.","无法保存队列。请检查 Mac 的可用空间。系统将自动重试。"]],
    ["Все файлы этой задачи скопированы с карты",["All files for this job have been copied from the card","此任务的所有文件已从存储卡复制完成"]],
    ["Удаление в Telegram Desktop",["Removal in Telegram Desktop","在 Telegram 桌面版中删除"]],
    ["Я удалил в Telegram",["I removed these in Telegram","我已在 Telegram 中删除"]],
    ["Обновление списка Telegram",["Telegram index update","更新 Telegram 清单"]],
    ["Убрано из списка",["Removed from index","已从清单中移除"]],
    ["Удали перечисленные вложения в «Избранном». Подтверди здесь только после удаления всей группы. DJI обновит список на этом Mac.",["Remove the listed attachments in Saved Messages. Confirm here only after removing the entire group. DJI will update the index on this Mac.","请在收藏夹删除列出的附件，整组删除完毕后再在此确认。DJI 将更新本机清单。"]],
    ["Проверь список DJI.",["Check the DJI index.","请检查 DJI 清单。"]],
    ["В списке есть конфликт размеров.",["File sizes conflict in the index.","清单中的文件大小存在冲突。"]],
    ["Медиатека на другом Mac",["Library on another Mac","另一台 Mac 上的媒体库"]],
    ["Добавить список DJI",["Import DJI index","导入 DJI 清单"]],
    ["Сохранить список DJI",["Save DJI index","保存 DJI 清单"]],
    ["Добавлено вложений",["Attachments added","已添加的附件"]],
    ["Вложений в списке",["Indexed attachments","清单中的附件"]],
    ["Добавятся только новые имена, даты и размеры. Сверки и разрешения на удаление не переносятся.",["Only new names, dates and sizes are imported. Verification and deletion permissions stay on the original Mac.","仅导入新的文件名、日期及大小。核对记录和删除权限保留在原来的 Mac 上。"]],
    ["Открой список DJI с другого Mac или экспорт «Избранного» в формате JSON. Список содержит имена и даты съёмки. Храни его отдельно от GitHub.",["Use an index from another Mac or a Saved Messages JSON export. The index contains filenames and shooting dates. Keep it out of GitHub.","请选择另一台 Mac 上的 DJI 清单，或从收藏夹导出的 JSON 文件。清单包含文件名和拍摄日期，请勿上传至 GitHub。"]],
    ["Открой группу целиком в «Избранном». DJI проверит имена, размеры и две галочки. Если распознавание недоступно, подтверди сверку вручную.",["Show the entire group in Saved Messages. DJI checks names, sizes and double ticks. Confirm manually if recognition is unavailable.","请在收藏夹中显示整组附件。DJI 会核对文件名、大小和双勾标记。若无法识别，请手动确认。"]],
    ["Автосверка и 📺 используют разрешения macOS на управление и запись экрана.",["Automatic checks and 📺 require macOS Accessibility and Screen Recording access.","自动核对和 📺 标签需要 macOS 辅助功能及屏幕录制权限。"]],
    ["Завершено файлов",["Files completed","已完成文件"]],
    ["Поставить 📺 этой группе через Telegram Desktop",["Tag this group with 📺 using Telegram Desktop","通过 Telegram 桌面版为这组文件添加 📺 标签"]],
    ["Скачать через Desktop",["Download via Desktop","通过桌面版下载"]],
    ["Отправил · готовить дальше",["Sent · prepare next group","已发送 · 准备下一组"]],
    ["Следующую группу можно подготовить сразу после отправки. Сверка каждой группы остаётся обязательной.",["You can prepare the next group as soon as you send this one. Check each group after delivery.","发送后即可准备下一组。每组送达后都需要核对。"]],
    ["Групп с меткой",["Tagged groups","已标记组数"]],
    ["Групп на сверке",["Groups awaiting verification","待核对组数"]],
    ["С карты на Mac",["Card to Mac","存储卡到 Mac"]],
    ["До конца передачи",["Remaining to transfer","剩余传输量"]],
    ["Разреши управление Mac и оставь «Избранное» открытым на нужной дате. DJI сохранит вложения во «Входящие» и распакует их в «Загрузки».",["Allow Accessibility on your Mac and open Saved Messages at the date you need. DJI saves attachments in its inbox and restores the files to Downloads.","请在 Mac 上允许辅助功能，并在收藏夹中打开所需日期。DJI 会将附件保存到收件箱并解压到下载文件夹。"]],
    ["Проверь имена вложений.",["Check the attachment names.","请检查附件名称。"]],
    ["Проверь размеры вложений.",["Check the attachment sizes.","请检查附件大小。"]],
    ["Сохранение вложений",["Saving attachments","正在保存附件"]],
    ["Метка 📺",["Tag 📺","标签 📺"]],
    ["Сначала подтверди отправленные группы.",["Confirm the submitted groups first.","请先确认已发送的文件组。"]],
    ["Проверь источник загрузки.",["Check the download source.","请检查下载来源。"]],
    ["Поставь 📺 в «Избранном» вручную. Доставка сохранена.",["Add 📺 manually in Saved Messages. Delivery is recorded.","请在收藏夹中手动添加 📺 标签。已记录送达状态。"]],
    ["Для всех вложений и распаковки нужно больше места. Выбери меньше записей.",["The attachments and extraction need more space. Choose fewer recordings.","保存附件及解压需要更多空间。请选择较少的素材。"]],
    ["Часть вложений не найдена. Открой нужный день в «Избранном» или сохрани файлы вручную.",["Some attachments could not be found. Open the correct date in Saved Messages or save the files manually.","未找到部分附件。请在收藏夹打开相应日期，或手动保存文件。"]],
    ["Открой «Избранное» и разреши управление Mac. Можно скачать файлы вручную.",["Open Saved Messages and grant Accessibility access on your Mac. Manual download is also available.","请打开收藏夹并在 Mac 上允许辅助功能，也可以手动下载。"]],
    ["Сверены имена, размеры в Telegram, группы и доставка. Побайтовая проверка требует скачивания.", ["Checked names, displayed sizes, groups and delivery. A byte comparison requires downloading the attachments.", "已核对名称、Telegram 显示的大小、分组与送达状态。逐字节比对需要下载附件。"]],
    ["Загрузки", ["Downloads", "下载"]],
    ["Скачать день", ["Download day", "下载当天素材"]],
    ["Сверено с «Избранным»", ["Checked against Saved Messages", "已与收藏夹核对"]],
    ["Без сверки", ["Not checked", "尚未核对"]],
    ["Здесь нет доступных файлов за этот день.", ["No files are available here for this day.", "此位置没有当天的可用文件。"]],
    ["В режиме Desktop удали выбранные сообщения в самом «Избранном». Прямое удаление доступно после подключения Telegram API и обновления списка.", ["In Desktop mode, remove selected messages in Saved Messages. To delete here, connect the Telegram API and refresh the index.", "桌面模式下，请在收藏夹中删除所选消息。连接 Telegram API 并刷新索引后可在此处删除。"]],
    ["Удаление недоступно. Сначала заверши сверку всех выбранных файлов с «Избранным».", ["Deletion is locked. Verify all selected files against Saved Messages first.", "删除已锁定。请先对照收藏夹核对所有选中的文件。"]],
    ["Подтвердить удаление", ["Confirm deletion", "确认删除"]],
    ["Далее откроется список удаления. Другие хранилища останутся без изменений.", ["Review the exact files before confirming. Other locations will stay unchanged.", "确认前请查看要删除的文件。其他位置的副本将保持不变。"]],
    ["Часть файлов отсутствует в Telegram. В очередь попадут только полные комплекты частей.", ["Some files are missing from Telegram. Only complete sets of parts will enter the queue.", "Telegram 中缺少部分文件。仅分卷完整的文件会加入队列。"]],
    ["На весь день места не хватает. Загрузка остановится перед записью, которая не помещается.", ["The full day will not fit. The queue will pause before a recording exceeds the available space.", "空间不足以保存全天素材。队列会在遇到空间不足的记录前暂停。"]],
    ["DJI скачает файлы из «Избранного» через Telegram API.", ["DJI will download the files from Saved Messages via the Telegram API.", "DJI 将通过 Telegram API 从收藏夹下载文件。"]],
    ["В Telegram Desktop скачай указанные вложения из «Избранного» в «Загрузки» или «Загрузки/Telegram Desktop». Для ZIP потребуется место и под части, и под видео.", ["In Telegram Desktop, download the listed attachments from Saved Messages to Downloads or Downloads/Telegram Desktop. Allow space for both ZIP volumes and the video.", "在 Telegram 桌面版中，将列出的收藏夹附件下载到“下载”或“下载/Telegram Desktop”。请为 ZIP 分卷和还原后的视频留出空间。"]],
    ["Все части ZIP соберутся автоматически. Исходные вложения и существующие файлы останутся на месте.", ["ZIP parts will be reassembled automatically. Downloaded attachments and existing files will be preserved.", "ZIP 分卷将自动合并解压。下载的附件和已有文件会保留。"]],
    ["Ждать файлы и распаковать", ["Watch and extract", "等待并自动解压"]],
    ["Сохрани файлы в «Загрузки» или «Загрузки/Telegram Desktop» в любом порядке. DJI распакует каждую запись, как только получит все её части и сопутствующие файлы.", ["Save files in Downloads or Downloads/Telegram Desktop in any order. DJI will extract each recording as soon as all its parts and sidecars arrive.", "文件可按任意顺序存入“下载”或“下载/Telegram Desktop”。每条记录的分卷和附属文件齐全后，DJI 会自动解压。"]],
    ["Восстановлено файлов", ["Files restored", "已还原文件"]],
    ["Осталось скачать вложений", ["Attachments still needed", "还需下载的附件"]],
    ["Останется", ["Remaining copies", "保留位置"]],
    ["Нет сверенных временных копий", ["No checked temporary copies", "没有已核对的临时副本"]],
    ["Выбери один день", ["Choose one day", "请选择一天"]],
    ["Сначала заверши очередь", ["Finish the queue first", "请先完成队列"]],
    ["Проверь папку временных файлов", ["Check the staging folder", "请检查临时文件夹"]],
    ["Выбери одно хранилище", ["Choose one location", "请选择一个位置"]],
    ["ГБ", ["GB", "GB"]],
    ["МБ", ["MB", "MB"]],
    ["КБ", ["KB", "KB"]],
    ["видео", ["videos", "段视频"]],
    ["фото", ["photos", "张照片"]],
    ["Загрузить в Telegram", ["Upload to Telegram", "上传至 Telegram"]],
    ["Скопировать на Mac", ["Copy to Mac", "拷贝到 Mac"]],
    ["Сохранить в медиатеке", ["Save to library", "保存到媒体库"]],
    ["Отправить в Telegram", ["Send to Telegram", "发送至 Telegram"]],
    ["Скачать из Telegram", ["Download from Telegram", "从 Telegram 下载"]],
    ["Обновить «Избранное»", ["Refresh Saved Messages", "刷新收藏夹"]],
    ["Все материалы", ["All media", "所有素材"]],
    ["Новые на карте", ["New on card", "存储卡上的新文件"]],
    ["Очередь", ["Queue", "传输队列"]],
    ["На Mac", ["On Mac", "Mac 上"]],
    ["Медиатека Mac", ["Mac library", "Mac 媒体库"]],
    ["Рабочая папка на Mac", ["Mac working folder", "Mac 工作文件夹"]],
    ["Отключённая карта", ["Disconnected card", "存储卡已断开"]],
    ["Проверено", ["Verified", "已验证"]],
    ["Есть", ["Present", "已有"]],
    ["В проекте", ["In project", "项目中"]],
    ["В архиве", ["Archived", "已归档"]],
    ["Отправлено", ["Sent", "已发送"]],
    ["Только LRF", ["LRF only", "仅 LRF"]],
    ["Частично", ["Partial", "不完整"]],
    ["Отключена", ["Offline", "离线"]],
    ["Обновление страницы", ["Refreshing page", "正在刷新页面"]],
    ["Не удалось выполнить действие", ["Action failed", "操作失败"]],
    ["свободно из", ["free of", "可用，共"]],
    ["Медиатека", ["Library", "媒体库"]],
    ["Новые", ["New", "新文件"]],
    ["Путешествия", ["Trips", "旅行"]],
    ["Хранилища", ["Storage", "存储空间"]],
    ["Этот Mac", ["This Mac", "这台 Mac"]],
    ["Избранное", ["Saved Messages", "收藏夹"]],
    ["Проверить обновления и версии", ["Check updates and versions", "检查更新与版本"]],
    ["Аккаунт подключён", ["Account connected", "账号已连接"]],
    ["Через Telegram Desktop", ["Via Telegram Desktop", "通过 Telegram 桌面版"]],
    ["Карта", ["Card", "存储卡"]],
    ["День", ["Day", "第"]],
    ["Доставка всех вложений подтверждена", ["All attachments confirmed", "所有附件已确认送达"]],
    ["На сверке", ["Checking", "待核对"]],
    ["Telegram прочитал все вложения. Ждём отметку о доставке", ["Telegram has read all the files. Waiting for delivery marks.", "Telegram 已读取所有附件，正在等待送达标记。"]],
    ["Часть", ["Part", "分卷"]],
    ["Файл", ["File", "文件"]],
    ["Запланировано", ["Planned", "已计划"]],
    ["С карты", ["From card", "从存储卡"]],
    ["Подготовлено", ["Prepared", "已准备"]],
    ["В очереди", ["Queued", "排队中"]],
    ["Текущее вложение ·", ["Current attachment ·", "当前附件 ·"]],
    ["Показать ход загрузки", ["View transfer progress", "查看传输进度"]],
    ["Копируется", ["Copying", "拷贝中"]],
    ["Временно", ["Temporary", "临时副本"]],
    ["Файлы для отправки на Mac. Нажми, чтобы сохранить постоянную копию", ["Staged on this Mac. Click to save a permanent copy.", "已在 Mac 上临时存储。点击以保存永久副本。"]],
    ["Отправка подтверждена вручную", ["Manually confirmed", "已手动确认"]],
    ["По списку из Telegram Desktop", ["Listed by Telegram Desktop", "来自 Telegram 桌面版列表"]],
    ["Копия в рабочей папке", ["Copy in the working folder", "工作文件夹中有副本"]],
    ["Скачать", ["Download", "下载"]],
    ["Загрузить", ["Upload", "上传"]],
    ["Скачать все на Mac", ["Copy all to Mac", "全部拷贝到 Mac"]],
    ["Загрузить все в TG", ["Upload all to TG", "全部上传至 TG"]],
    ["Все доступные файлы уже на Mac", ["All available files are on this Mac", "所有可用文件都已在这台 Mac 上"]],
    ["Нет новых файлов для Telegram", ["No new files for Telegram", "没有需要上传到 Telegram 的新文件"]],
    ["ч.", ["parts", "个分卷"]],
    ["Конфликт имён", ["Name conflict", "文件名冲突"]],
    ["Выбрать", ["Select", "选择"]],
    ["Действия с файлом", ["File actions", "文件操作"]],
    ["Выбрать всё", ["Select all", "全选"]],
    ["Синхронизация", ["Sync", "同步"]],
    ["В Finder", ["Show in Finder", "在访达中显示"]],
    ["Всю поездку", ["Entire trip", "整个旅程"]],
    ["Изменить путешествие", ["Edit trip", "编辑旅行"]],
    ["Нет материалов", ["No media", "暂无素材"]],
    ["Результаты поиска", ["Search results", "搜索结果"]],
    ["Временно на Mac", ["Temporary on Mac", "Mac 临时文件"]],
    ["в ZIP", ["in ZIP", "个已打包"]],
    ["Карта отключена", ["Card offline", "存储卡未连接"]],
    ["Файлы", ["Files", "文件"]],
    ["Все дни", ["All days", "全部日期"]],
    ["Все", ["All", "全部"]],
    ["Видео", ["Video", "视频"]],
    ["Фото", ["Photos", "照片"]],
    ["Выбрать видимые файлы", ["Select visible files", "选择可见文件"]],
    ["Имя файла", ["Filename", "文件名"]],
    ["Дата", ["Date", "日期"]],
    ["Размер", ["Size", "大小"]],
    ["Новых файлов нет", ["No new files", "没有新文件"]],
    ["Файлы не найдены", ["No files found", "未找到文件"]],
    ["Измени поисковый запрос", ["Try another search", "请尝试其他关键词"]],
    ["Подключи карту или камеру DJI.", ["Connect a card or DJI camera.", "请连接存储卡或 DJI 相机。"]],
    ["0 Б", ["0 B", "0 B"]],
    ["мин", ["min", "分钟"]],
    ["ч", ["h", "小时"]],
    ["/с", ["/s", "/秒"]],
    ["Сверка при выгрузке", ["Verify during upload", "上传时核对"]],
    ["Сначала сверь имена, размеры, группы и доставку.", ["Check names, sizes, groups and delivery first.", "请先核对名称、大小、分组与送达状态。"]],
    ["Файл изменился или нет сохранённой сверки. Удаление заблокировано.", ["A file changed or its verification record is missing. Deletion is locked.", "文件已更改或缺少核对记录。删除已锁定。"]],
    ["Сравни список с «Избранным» в Telegram Desktop. Размер в Telegram может округляться.", ["Compare these files with Saved Messages in Telegram Desktop. Telegram may round file sizes.", "请与 Telegram 桌面版收藏夹中的附件进行比对。Telegram 显示的大小可能会取整。"]],
    ["Имена и размеры совпадают", ["Names and sizes match", "名称和大小一致"]],
    ["Все части и сопутствующие файлы на месте", ["All volumes and sidecars are present", "分卷和附属文件均已齐全"]],
    ["Все вложения отмечены как доставленные", ["All attachments show delivery marks", "所有附件均显示已送达"]],
    ["Подтвердить сверку", ["Confirm verification", "确认核对结果"]],
    ["Сверить с «Избранным»", ["Check Saved Messages", "核对收藏夹"]],
    ["Удаление файлов", ["Deleting files", "正在删除文件"]],
    ["Удаление завершено", ["Deletion complete", "删除完成"]],
    ["Удаление остановлено", ["Deletion stopped", "删除已停止"]],
    ["Удалено", ["Deleted", "已删除"]],
    ["Можно закрыть окно. Удаление продолжится в фоне.", ["You can close this window. Deletion continues in the background.", "可以关闭此窗口。删除将在后台继续。"]],
    ["На карте и в Telegram файлы останутся.", ["The files will remain on the card and in Telegram.", "存储卡和 Telegram 中的文件将保留。"]],
    ["Файлы будут удалены без корзины. Остальные копии сохранятся.", ["These files will bypass the Trash. Other copies will stay in place.", "文件将被永久删除，不会移入废纸篓。其他副本会保留。"]],
    ["Сверка завершена", ["Checks complete", "核对完成"]],
    ["Доставка завершена", ["Delivery complete", "已全部送达"]],
    ["Приостановлено", ["Paused", "已暂停"]],
    ["Нет свежих данных", ["No recent data", "暂无最新数据"]],
    ["Проверяем доставку", ["Checking delivery", "正在核对送达状态"]],
    ["Уточняем время", ["Estimating time", "正在估算时间"]],
    ["завтра", ["tomorrow", "明天"]],
    ["· ещё", ["· remaining", "· 剩余"]],
    ["· часть", ["· part", "· 分卷"]],
    ["из", ["of", "/"]],
    ["Список Telegram", ["Telegram list", "Telegram 列表"]],
    ["В Telegram", ["In Telegram", "在 Telegram 中"]],
    ["Нет в Telegram", ["Missing from Telegram", "尚未上传至 Telegram"]],
    ["доставлено", ["delivered", "已送达"]],
    ["в списке", ["listed", "已列出"]],
    ["в Telegram", ["in Telegram", "已在 Telegram 中"]],
    ["Последний замер", ["Last reading", "上次测量"]],
    ["На паузе", ["Paused", "已暂停"]],
    ["Ждём отметку", ["Awaiting receipt", "等待确认"]],
    ["Загрузка в Telegram", ["Uploading to Telegram", "上传至 Telegram"]],
    ["Ждёт отправки", ["Waiting to send", "等待发送"]],
    ["Передано", ["Sent", "已传输"]],
    ["Сверено", ["Checked", "已核对"]],
    ["Сверено записей", ["Recordings checked", "已核对记录"]],
    ["· в очереди", ["· queued", "· 排队中"]],
    ["Копирование завершено", ["Copy complete", "拷贝完成"]],
    ["Подготовка файлов", ["Preparing files", "正在准备文件"]],
    ["вложение", ["attachment", "个附件"]],
    ["вложения", ["attachments", "个附件"]],
    ["вложений", ["attachments", "个附件"]],
    ["Ожидание файлов", ["Waiting for files", "等待文件"]],
    ["Готово", ["Done", "已完成"]],
    ["Осталось", ["Remaining", "剩余"]],
    ["Сверка", ["Checking", "正在核对"]],
    ["Все файлы", ["All files", "所有文件"]],
    ["Замер скорости", ["Measuring speed", "正在测速"]],
    ["Подробнее", ["Details", "详情"]],
    ["Открыть Telegram", ["Open Telegram", "打开 Telegram"]],
    ["Текущая загрузка в Избранное", ["Current transfer to Saved Messages", "正在上传至收藏夹"]],
    ["Доставлено", ["Delivered", "已送达"]],
    ["записи", ["recordings", "条记录"]],
    ["записей", ["recordings", "条记录"]],
    ["Вся очередь ·", ["Entire queue ·", "全部队列 ·"]],
    ["· Сверено записей", ["· Recordings checked", "· 已核对记录"]],
    ["Загрузка", ["Upload", "上传"]],
    ["Окончание загрузки", ["Estimated finish", "预计完成"]],
    ["Передано записей", ["Recordings sent", "已传输的记录"]],
    ["Карта → Mac", ["Card → Mac", "存储卡 → Mac"]],
    ["Скопировано", ["Copied", "已拷贝"]],
    ["подготовлено", ["prepared", "已准备"]],
    ["передано", ["sent", "已传输"]],
    ["В Telegram ждут отправки", ["Queued in Telegram", "Telegram 排队中"]],
    ["· Ждут сверки", ["· Awaiting review", "· 待核对"]],
    ["· Подтверждено", ["· Confirmed", "· 已确认"]],
    ["Завершено", ["Finished", "已完成"]],
    ["Замер", ["Measured", "已测量"]],
    ["в", ["at", "于"]],
    ["Передачу, остаток и время оцениваем по чтению файлов. Синие деления ждут сверки. Зелёные означают, что в «Избранном» подтверждены все части записи и LRF.", ["Progress, remaining bytes and time are estimated from file reads. Blue marks await review. Green marks mean all parts and the LRF were confirmed in Saved Messages.", "进度、剩余容量和时间根据读取量估算。蓝色表示待核对，绿色表示已在收藏夹中确认所有分卷及 LRF 文件。"]],
    ["Отправка по порядку в «Избранное»", ["Sending to Saved Messages in order", "按顺序发送至收藏夹"]],
    [". Осталось добавить вложений —", [". Attachments left to add —", "。待添加附件数 —"]],
    ["Вложения в Telegram", ["Telegram attachments", "Telegram 附件"]],
    ["Скачай вложения из «Избранного»", ["Download from Saved Messages", "从收藏夹下载附件"]],
    ["Сохрани их в «Загрузки / Telegram Desktop» или во «Входящие» DJI. Приложение продолжит автоматически, когда будут готовы все части.", ["Save all parts in Downloads / Telegram Desktop or the DJI inbox. The app will resume when every part is available.", "将所有分卷保存至下载目录的 Telegram Desktop 文件夹或 DJI 收件箱。所有分卷就绪后将自动继续。"]],
    ["Входящие DJI", ["DJI inbox", "DJI 收件箱"]],
    ["Передано в очередь Telegram ·", ["Queued in Telegram ·", "已加入 Telegram 队列 ·"]],
    ["Оставь Telegram Desktop открытым. Дождись галочек у всех этих файлов в «Избранном». До подтверждения DJI сохранит временные копии и не будет отправлять их повторно.", ["Keep Telegram Desktop open. Wait for every delivery mark in Saved Messages. DJI will keep temporary copies and avoid sending duplicates until you confirm.", "请保持 Telegram 桌面版开启，等待收藏夹中每个附件显示送达标记。确认前 DJI 将保留临时副本并避免重复发送。"]],
    ["Показать список", ["Show list", "显示列表"]],
    ["Подтвердить доставку всех", ["Confirm all delivered", "确认全部已送达"]],
    ["После подтверждения DJI продолжит со следующей записи. Повторно прикреплять эти файлы не нужно.", ["DJI will continue with the next recording after confirmation. You do not need to attach these files again.", "确认后 DJI 会继续处理下一条记录，无需再次添加这些文件。"]],
    ["Отправь файлы в «Избранное»", ["Send files to Saved Messages", "将文件发送至收藏夹"]],
    ["Не удалось открыть окно отправки. Нажми «Показать файлы» и перетащи их в «Избранное».", ["Could not open the send window. Click Show files and drag them to Saved Messages.", "无法打开发送窗口。请点击“显示文件”，将其拖到收藏夹。"]],
    ["В Telegram Desktop выбери «Избранное». Если выбор чата не открылся, перетащи вложения из «Показать файлы».", ["Choose Saved Messages in Telegram Desktop. If the chat picker is missing, drag the attachments from Show files.", "请在 Telegram 桌面版中选择收藏夹。如果未显示会话列表，请从“显示文件”拖入附件。"]],
    ["Отправь без сжатия.", ["Send without compression.", "请以原文件发送，不要压缩。"]],
    ["Оставь «Группировать» включённым, чтобы части одной записи и её LRF были вместе.", ["Keep Group items enabled to keep each recording and its LRF together.", "请保持开启“分组发送”，以便将同一条记录的分卷和 LRF 放在一起。"]],
    ["После загрузки сверь вложения здесь.", ["Check the attachments here after uploading.", "上传完成后请在此核对附件。"]],
    ["Подтвердить отправку", ["Confirm delivery", "确认送达"]],
    ["Открыть в Telegram", ["Open in Telegram", "在 Telegram 中打开"]],
    ["Показать файлы", ["Show files", "显示文件"]],
    ["Для проверки по SHA-256 скачай отправленные вложения обратно в папку Telegram Desktop или во «Входящие» DJI и нажми «Сверить файлы».", ["For a SHA-256 check, download the sent files back to the Telegram Desktop folder or DJI inbox, then choose Verify files.", "如需核对 SHA-256，请将已发送的附件重新下载到 Telegram Desktop 文件夹或 DJI 收件箱，然后选择“核对文件”。"]],
    ["Для следующей записи не хватает места", ["Insufficient space for the next recording", "空间不足，无法处理下一条记录"]],
    ["Нужно", ["Required", "需要"]],
    ["с учётом временных файлов. Свободно", ["including temporary files. Available", "（含临时文件）。可用"]],
    ["Можно освободить место за счёт уже отправленных записей этой очереди. Файлы на карте сохранятся.", ["You can free space by removing copies from this queue that have already been sent. Card originals will stay in place.", "可以移除此队列中已发送的副本来释放空间。存储卡上的原件将保留。"]],
    ["Освободить место на Mac…", ["Free space on Mac…", "释放 Mac 空间…"]],
    ["Освободи место на Mac и продолжи задачу. Файлы на карте и в медиатеке сохранены.", ["Free space on your Mac and resume. Files on the card and in the library are preserved.", "请释放 Mac 空间后继续。存储卡和媒体库中的文件均已保留。"]],
    ["Удалить с Mac и загрузить следующее?", ["Remove from Mac and send the next one?", "从 Mac 删除并发送下一条记录？"]],
    ["DJI удалит без корзины только перечисленные копии из этой очереди. На Mac освободится до", ["DJI will permanently delete only the listed copies from this queue, freeing up to", "DJI 仅会永久删除此队列中列出的副本，最多可释放"]],
    ["Перед удалением DJI сверит файлы с другой полной копией. Файлы на карте и в Telegram останутся.", ["DJI will compare files with another complete copy before removal. Copies on the card and in Telegram will remain.", "删除前，DJI 将与另一份完整副本进行比对。存储卡和 Telegram 中的文件将保留。"]],
    ["Дальше в очереди ·", ["Next in queue ·", "下一项 ·"]],
    ["Удалить с Mac и продолжить", ["Remove from Mac and continue", "从 Mac 删除并继续"]],
    ["Задача изменилась", ["The job changed", "任务已更改"]],
    ["Все файлы появились в «Избранном»?", ["Are all files in Saved Messages?", "所有文件都已收到并保存在收藏夹吗？"]],
    ["Проверь, что Telegram закончил отправку каждого вложения и сохранил его как файл.", ["Check that Telegram finished uploading every attachment as a document.", "请检查 Telegram 是否已将每个附件作为文件上传完成。"]],
    ["Это подтвердит только доставку. Удаление останется недоступным до сверки всех файлов с «Избранным».", ["This confirms delivery only. Deletion stays locked until all files are checked against Saved Messages.", "这仅确认送达。对照收藏夹核对全部文件后才能删除。"]],
    ["Да, отправлено", ["Yes, delivered", "是，已送达"]],
    ["Убрать завершённые", ["Clear completed", "清除已完成"]],
    ["Передачи продолжаются после закрытия вкладки.", ["Transfers continue when you close this tab.", "关闭标签页后传输仍会继续。"]],
    ["Передача", ["Transferring", "传输中"]],
    ["Ждёт действия", ["Needs attention", "等待操作"]],
    ["Пауза", ["Pause", "暂停"]],
    ["Отменено", ["Cancelled", "已取消"]],
    ["Выполняется", ["Running", "进行中"]],
    ["Ошибка", ["Error", "错误"]],
    ["Найдено", ["Found", "已找到"]],
    ["Сверить файлы", ["Verify files", "核对文件"]],
    ["Место освобождено", ["Space available", "空间已释放"]],
    ["Продолжить", ["Continue", "继续"]],
    ["Отменить", ["Cancel", "取消"]],
    ["Очередь пуста", ["Queue is empty", "队列为空"]],
    ["Здесь появятся задачи копирования и отправки.", ["Copy and upload tasks will appear here.", "拷贝和上传任务将显示在此处。"]],
    ["Снять выделение", ["Clear selection", "取消选择"]],
    ["Выбрано ·", ["Selected ·", "已选 ·"]],
    ["В медиатеку", ["Add to library", "加入媒体库"]],
    ["Удалить", ["Delete", "删除"]],
    ["Проверяю копии перед удалением…", ["Checking copies before deletion…", "正在核对副本，稍后再删除…"]],
    ["Передача в Telegram", ["Sending to Telegram", "正在发送至 Telegram"]],
    ["Очередь ждёт действия", ["Queue needs attention", "队列等待操作"]],
    ["Обновление не выполнено. Проверь update.log в папке DJI Transfer.", ["Update failed. Check update.log in the DJI Transfer folder.", "更新失败，请查看 DJI Transfer 文件夹中的 update.log。"]],
    ["Нет связи с DJI Transfer. Открой DJI на рабочем столе.", ["DJI Transfer is offline. Open the app on your Mac.", "无法连接 DJI Transfer，请在 Mac 上打开应用。"]],
    ["Закрыть", ["Close", "关闭"]],
    ["Отмена", ["Cancel", "取消"]],
    ["Избранное ·", ["Saved Messages ·", "收藏夹 ·"]],
    ["целый файл", ["whole file", "完整文件"]],
    ["часть ZIP", ["ZIP part", "个 ZIP 分卷"]],
    ["части ZIP", ["ZIP parts", "个 ZIP 分卷"]],
    ["частей ZIP", ["ZIP parts", "个 ZIP 分卷"]],
    ["Размер вложений в «Избранном» указан по данным Telegram Desktop и может быть округлён.", ["Saved Messages sizes from Telegram Desktop may be rounded.", "Telegram 桌面版显示的收藏夹附件大小可能已经四舍五入。"]],
    ["Обнаружены разные файлы с одним именем. Разреши конфликт в Finder.", ["Different files have the same name. Resolve the conflict in Finder.", "不同文件具有相同名称。请在访达中解决冲突。"]],
    ["в Finder", ["in Finder", "在访达中显示"]],
    ["Используется «Избранное» в Telegram на этом Mac. Список вложений сохранён в DJI и не обновляется в реальном времени.", ["Using Saved Messages in Telegram on this Mac. DJI stores an attachment list locally and does not refresh it in real time.", "正在使用这台 Mac 上的 Telegram 收藏夹。附件列表保存在本机，不会实时同步。"]],
    ["Скачать на Mac", ["Download to Mac", "下载到 Mac"]],
    ["Загрузи перечисленные в очереди вложения из «Избранного». DJI найдёт их в «Загрузки / Telegram Desktop» или во «Входящих» и распакует ZIP.", ["Download the queued attachments from Saved Messages. DJI will find them in Downloads / Telegram Desktop or the DJI inbox and unpack the ZIP.", "请从收藏夹下载队列中的附件。DJI 将在下载目录的 Telegram Desktop 文件夹或 DJI 收件箱中查找并解压。"]],
    ["Выбери «Избранное», отправь как файл и дождись окончания отправки. Вернись в очередь DJI для подтверждения.", ["Choose Saved Messages, send as a document and wait for delivery. Return to the DJI queue to confirm.", "请选择收藏夹，以文件形式发送并等待送达，然后返回 DJI 队列确认。"]],
    ["Настроить Telegram API", ["Set up Telegram API", "设置 Telegram API"]],
    ["Подключено «Избранное». Сканируются вложения DJI в «Избранном».", ["Saved Messages connected. Scanning DJI documents.", "已连接收藏夹。正在扫描 DJI 附件。"]],
    ["Обновлено", ["Updated", "已更新"]],
    ["Сверка ещё не выполнена.", ["No check yet.", "尚未核对。"]],
    ["Для доступа к «Избранному» создай приложение в разделе", ["For access to Saved Messages, create an application under", "如需访问收藏夹，请先在此创建应用"]],
    [". Введи данные здесь, на этом Mac.", [". Enter the details here on this Mac.", "。请在这台 Mac 上输入相关信息。"]],
    ["Телефон Telegram", ["Telegram phone number", "Telegram 手机号码"]],
    ["После входа DJI сверит список вложений DJI в «Избранном». Сессия сохраняется в личной папке приложения на Mac.", ["After sign-in DJI will check the DJI files in Saved Messages. The session stays in a private application folder on this Mac.", "登录后，DJI 会核对收藏夹中的 DJI 文件。会话将保存在此 Mac 的私有应用目录中。"]],
    ["Код входа из Telegram", ["Telegram login code", "Telegram 登录验证码"]],
    ["Пароль двухэтапной проверки", ["Two-step verification password", "两步验证密码"]],
    ["Подключить Telegram", ["Connect Telegram", "连接 Telegram"]],
    ["Получить код", ["Get code", "获取验证码"]],
    ["Начать заново", ["Start over", "重新开始"]],
    ["Путешествие", ["Trip", "旅行"]],
    ["Выбери дни и задай общее название. Можно объединить поездки или перенести один день. Файлы на диске останутся на месте.", ["Choose days and name the trip. You can merge trips or move a single day. Files on disk stay in place.", "选择日期并为旅行命名。可以合并旅行或移动单独一天，磁盘上的文件仍保留在原处。"]],
    ["Название", ["Name", "名称"]],
    ["Сохранить", ["Save", "保存"]],
    ["Нет новых файлов для этого действия.", ["No new files for this action.", "没有适用于此操作的新文件。"]],
    ["DJI обработает записи по одной. Каждую запись с карты сначала скопирует на Mac вместе с LRF, затем подготовит для «Избранного». Большие файлы разделит на части.", ["DJI processes one recording at a time. It copies each recording and its LRF to your Mac, then prepares it for Saved Messages and splits large files.", "DJI 逐条处理记录，先将每条记录及其 LRF 拷贝到 Mac，再为收藏夹准备文件并拆分大文件。"]],
    ["Рабочие файлы попадут в «Фильмы / DJI». Исходный проект останется на месте.", ["Working files will be copied into Movies / DJI. Your project stays in place.", "工作文件将拷贝到影片目录下的 DJI 文件夹，原项目保持不变。"]],
    ["DJI скопирует недостающие файлы в «Фильмы / DJI» по поездкам и дням. Файлы на карте останутся на месте.", ["DJI copies missing files to Movies / DJI by trip and day. Originals stay on the card.", "DJI 按旅行和日期将缺少的文件拷贝到影片目录下的 DJI 文件夹。存储卡原件保留。"]],
    ["В Telegram Desktop выбери «Избранное». Отправляй каждую запись отдельной группой файлов без сжатия. Если вложений больше десяти, DJI подготовит несколько групп. Подтверди доставку в очереди DJI.", ["Choose Saved Messages in Telegram Desktop. Send each recording as a group of uncompressed files. DJI prepares multiple groups for more than ten attachments. Confirm delivery in the DJI queue.", "在 Telegram 桌面版选择收藏夹，将每条记录的文件分组发送，不要压缩。超过十个附件时，DJI 会准备多个分组。请在 DJI 队列中确认送达。"]],
    ["Для записей из Telegram скачай вложения в «Избранном». DJI подхватит их и автоматически распакует все части.", ["For Telegram recordings, download the attachments from Saved Messages. DJI finds them and automatically unpacks all the parts.", "对于 Telegram 中的记录，请从收藏夹下载附件。DJI 将自动识别并解压全部分卷。"]],
    ["файл", ["file", "个文件"]],
    ["файла", ["files", "个文件"]],
    ["файлов", ["files", "个文件"]],
    ["Свободно на Mac ·", ["Free on Mac ·", "Mac 可用空间 ·"]],
    ["Вся группа на Mac не поместится.", ["The whole batch will not fit on this Mac.", "此 Mac 无法容纳整批文件。"]],
    ["Если места не хватит, с Mac можно будет удалить только сверенные копии из этой очереди. Каждый раз потребуется подтверждение. Оригиналы на карте сохранятся.", ["If space runs low, only checked Mac copies in this queue are eligible for removal. Each removal requires your confirmation. Card originals stay in place.", "空间不足时，只能从 Mac 移除本队列中已核对的副本。每次删除都需要确认。卡上的原件将保留。"]],
    ["На всю группу с временными файлами места не хватит. Можно подобрать часть записей.", ["The full batch and temporary files exceed available space. Select a smaller batch.", "整批文件及临时文件超出可用空间，请选择较小的批次。"]],
    ["Или отправить через Mac только то, чего ещё нет в Telegram.", ["You can also send only missing Telegram files via your Mac.", "也可以通过 Mac 只发送 Telegram 中缺少的文件。"]],
    ["Подобрать группу", ["Fit to free space", "按可用空间选择"]],
    ["По очереди в Telegram", ["Send in sequence", "依次发送至 Telegram"]],
    ["В очередь", ["Add to queue", "加入队列"]],
    ["Откуда удалить?", ["Where should copies be deleted?", "从哪些位置删除？"]],
    ["Выбрано материалов ·", ["Selected items ·", "已选项目 ·"]],
    [". Оригиналы и LRF будут удалены вместе в отмеченных местах.", [". Originals and LRF files will be removed together at the selected locations.", "。将同时删除所选位置中的原件和 LRF 文件。"]],
    ["Файлы из проекта монтажа", ["Editing project files", "剪辑项目文件"]],
    ["Управляй удалением в Telegram Desktop", ["Manage removal in Telegram Desktop", "请在 Telegram 桌面版中管理删除操作"]],
    ["Подключи носитель", ["Connect the drive", "连接存储设备"]],
    ["Удаление последней копии", ["Delete the last copy?", "删除最后一份副本？"]],
    ["Без другой подтверждённой копии", ["No other verified copy", "没有其他已核对的完整副本"]],
    ["Файлы будут удалены без Корзины. Их можно потерять навсегда.", ["Files will bypass the Trash and may be lost forever.", "文件将被直接删除，不会移入废纸篓，可能永久丢失。"]],
    ["В списке Telegram", ["Listed in Telegram", "已列入 Telegram 清单"]],
    ["Отправляю подтверждение…", ["Sending confirmation…", "正在提交确认…"]],
    ["Нет ответа от службы. Проверь статус на главной странице.", ["No response from the service. Check the dashboard for the result.", "本地服务未响应。请在主界面查看结果。"]],
    ["Удалить выбранные файлы?", ["Delete selected files?", "删除所选文件？"]],
    ["Введи УДАЛИТЬ, чтобы подтвердить", ["Type DELETE to confirm", "输入“删除”以确认"]],
    ["Файлы будут удалены без корзины. Перед удалением приложение ещё раз проверит копии.", ["Files will be deleted permanently, bypassing the Trash. The app will recheck copies first.", "文件将被永久删除，不会移入废纸篓。应用会先重新核对副本。"]],
    ["Далее", ["Next", "下一步"]],
    ["Удалить безвозвратно", ["Delete permanently", "永久删除"]],
    ["Версии DJI Transfer", ["DJI Transfer versions", "DJI Transfer 版本"]],
    ["Проверяю релизы на GitHub…", ["Checking GitHub releases…", "正在检查 GitHub 版本…"]],
    ["На GitHub", ["On GitHub", "GitHub 最新版"]],
    ["Не удалось получить список релизов.", ["Could not fetch releases.", "无法获取版本列表。"]],
    ["Открыта версия для разработки. Установи релиз через manage.py.", ["Development build. Install a release with manage.py.", "开发版本。请使用 manage.py 安装正式版本。"]],
    ["Обновление готовится. Окно обновится после перезапуска.", ["Preparing the update. This window will refresh after restart.", "正在准备更新。重启后此窗口将刷新。"]],
    ["Сначала заверши все передачи.", ["Finish all transfers first.", "请先完成所有传输。"]],
    ["Меняется только приложение. Медиатека и файлы останутся на месте.", ["Only the application changes. Your library and media stay in place.", "只更新应用。媒体库和文件将保留。"]],
    ["История версий ↗", ["Release history ↗", "版本历史 ↗"]],
    ["Вернуть", ["Switch to", "切换到"]],
    ["Обновить до", ["Update to", "更新至"]],
    ["Готовлю", ["Preparing", "正在准备"]],
    [". Приложение перезапустится после проверки.", [". The app will restart after verification.", "。验证后应用将重新启动。"]],
    ["Список на Mac и карте обновлён", ["Mac and card inventory refreshed", "已刷新 Mac 和存储卡列表"]],
    ["Даже один из выбранных файлов не помещается.", ["Even the smallest selected file will not fit.", "空间不足，无法容纳任何所选文件。"]],
    ["Отметь хотя бы одно место", ["Select at least one location", "请至少选择一个位置"]],
    ["УДАЛИТЬ", ["DELETE", "删除"]],
    ["Введи слово УДАЛИТЬ", ["Type DELETE", "请输入“删除”"]],
    ["Проверяю файлы. Это может занять несколько минут.", ["Checking files. This may take several minutes.", "正在核对文件，可能需要几分钟。"]],
    ["Выбранные копии удалены", ["Selected copies deleted", "已删除所选副本"]],
    ["Проверь список заново", ["Review the list again", "请重新检查列表"]],
    ["Сверяю копии перед удалением…", ["Checking copies before deletion…", "删除前正在核对副本…"]],
    ["ГБ и запас 0,54 ГБ. Свободно", ["GB plus 0.54 GB reserve. Available", "GB，另需预留 0.54 GB。可用"]],
    ["ГБ.", ["GB.", "GB。"]],
    ["с.", ["s.", "秒。"]],
    [". В настройках macOS разреши Терминалу доступ к съёмным томам в разделе «Конфиденциальность и безопасность» → «Файлы и папки».", [". In macOS Settings, allow Terminal to access removable volumes under Privacy & Security → Files and Folders.", "。在 macOS 系统设置的隐私与安全性 → 文件与文件夹中，允许终端访问可移动宗卷。"]],
    ["Telegram ещё читает файлы. Дождись окончания загрузки всех вложений.", ["Telegram is still reading files. Wait until every upload finishes.", "Telegram 仍在读取文件，请等待所有附件上传完成。"]],
    ["Telegram не подтвердил удаление", ["Telegram did not confirm deletion", "Telegram 未确认删除"]],
    ["Telegram просит подождать", ["Telegram requests a delay of", "Telegram 要求等待"]],
    ["Архив повреждён или не хватает последней части. Оригиналы сохранены.", ["Damaged archive or missing final part. Originals preserved.", "压缩包已损坏或缺少最后一个分卷。原件已保留。"]],
    ["Архив повреждён или неполон. Проверь все тома в «Избранном».", ["Incomplete or damaged archive. Check every part in Saved Messages.", "压缩包损坏或不完整，请检查收藏夹中的所有分卷。"]],
    ["Архивация · часть", ["Archiving · part", "归档 · 分卷"]],
    ["В ZIP другой файл", ["Unexpected file in ZIP", "ZIP 中存在意外文件"]],
    ["В «Избранном» уже есть другой файл с этим именем", ["A different file with this name exists in Saved Messages", "收藏夹中已有同名的其他文件"]],
    ["В выбранных местах нет этих файлов", ["No matching files in the selected locations", "所选位置中没有这些文件"]],
    ["В медиатеке есть другой файл с таким именем", ["Another file with this name exists in the library", "媒体库中已有其他同名文件"]],
    ["В пути к медиатеке есть ссылка", ["The library path contains a symbolic link", "媒体库路径包含符号链接"]],
    ["Введи телефон с кодом страны.", ["Enter a phone number with the country code.", "请输入带国家代码的手机号码。"]],
    ["Вложения изменились. Обнови «Избранное».", ["Attachments changed. Refresh Saved Messages.", "附件已更改，请刷新收藏夹。"]],
    ["Возобновление", ["Resuming", "正在继续"]],
    ["Временная часть изменилась", ["Temporary part changed", "临时分卷已更改"]],
    ["Временный файл заменён", ["Temporary file replaced", "临时文件已被替换"]],
    ["Входящие", ["Inbox", "收件箱"]],
    ["Выбери дни поездки", ["Select the trip days", "选择旅行日期"]],
    ["Демонстрация только для просмотра", ["Read-only demo", "仅供查看的演示"]],
    ["Для операции нужно", ["Space required", "此操作需要"]],
    ["Дождись завершения операции Telegram", ["Wait for the Telegram operation to finish", "请等待 Telegram 操作完成"]],
    ["Дождись окончания удаления", ["Wait for deletion to finish", "请等待删除完成"]],
    ["Дождись остановки передачи", ["Wait for the transfer to stop", "请等待传输停止"]],
    ["Другая копия отличается. Удаление остановлено.", ["The other copy differs. Deletion stopped.", "另一份副本不一致，已停止删除。"]],
    ["Есть конфликт имён или список изменился", ["Name conflict or list changed", "名称冲突或列表已更新"]],
    ["Загрузка из Telegram", ["Downloading from Telegram", "从 Telegram 下载"]],
    ["Идёт передача. Дождись завершения.", ["Transfer in progress. Wait for completion.", "正在传输，请等待完成。"]],
    ["Изменился размер тома Telegram", ["Telegram part size changed", "Telegram 分卷大小已改变"]],
    ["Источник изменился", ["Source changed", "源文件已改变"]],
    ["Источник отключён или изменился. Обнови медиатеку.", ["Source disconnected or changed. Refresh the library.", "来源已断开或更改，请刷新媒体库。"]],
    ["Источник отключён или изменился. Повтори выбор.", ["Source disconnected or changed. Select it again.", "来源已断开或更改，请重新选择。"]],
    ["Код неверен или истёк. Проверь код или запроси новый.", ["Invalid or expired code. Check it or request a new one.", "验证码无效或已过期，请检查或重新获取。"]],
    ["Контрольная сумма вложения не совпала", ["Attachment checksum mismatch", "附件校验和不匹配"]],
    ["Копии изменились. Подтверди заново.", ["Copies changed. Confirm again.", "副本已改变，请再次确认。"]],
    ["Копирование", ["Copying", "正在拷贝"]],
    ["Копия не совпадает с оригиналом", ["The copy differs from the original", "副本与原件不一致"]],
    ["Копия недоступна. Ничего не удалено.", ["Copy unavailable. Nothing was deleted.", "副本不可用，未删除任何文件。"]],
    ["Локальная копия изменилась", ["Local copy changed", "本地副本已更改"]],
    ["На Mac появилась другая копия. Обнови выбор.", ["Another local copy appeared. Refresh your selection.", "Mac 上出现了另一份副本，请重新选择。"]],
    ["Начни вход заново", ["Restart sign-in", "重新登录"]],
    ["Не все вложения отправлены", ["Some attachments are still unsent", "部分附件尚未发送"]],
    ["Не все тома архива есть в «Избранном».", ["Some archive parts are missing from Saved Messages.", "收藏夹中缺少部分分卷。"]],
    ["Не все части доступны. Обнови Telegram.", ["Some parts are unavailable. Refresh Telegram.", "部分分卷不可用，请刷新 Telegram。"]],
    ["Не совпала контрольная сумма оригинала", ["Original checksum mismatch", "原件校验和不匹配"]],
    ["Не удалось подтвердить отправку", ["Unable to confirm delivery", "无法确认送达"]],
    ["Не удалось скачать вложение полностью", ["Incomplete attachment download", "附件下载不完整"]],
    ["Неверный пароль двухэтапной проверки.", ["Incorrect two-step verification password.", "两步验证密码错误。"]],
    ["Недопустимое имя вложения", ["Invalid attachment name", "附件名无效"]],
    ["Неизвестная команда", ["Unknown command", "未知命令"]],
    ["Неизвестное действие", ["Unknown action", "未知操作"]],
    ["Некорректная папка", ["Invalid folder", "文件夹无效"]],
    ["Некорректный размер ZIP", ["Invalid ZIP size", "ZIP 大小无效"]],
    ["Некоторые файлы уже в очереди", ["Some files are already queued", "部分文件已在队列中"]],
    ["Нельзя загрузить пустой файл", ["Cannot upload an empty file", "无法上传空文件"]],
    ["Неполный архив", ["Incomplete archive", "压缩包不完整"]],
    ["Нет доступа к", ["Access denied to", "无法访问"]],
    ["Нет новых файлов для передачи", ["No new files to transfer", "没有可传输的新文件"]],
    ["Нет подготовленных файлов", ["No prepared files", "没有准备好的文件"]],
    ["Нет подходящих файлов для этого действия", ["No matching files for this action", "没有适用于此操作的文件"]],
    ["Нет соединения. Проверь интернет и повтори.", ["Offline. Check your internet connection and try again.", "网络未连接，请检查网络后重试。"]],
    ["Нет такой задачи", ["Job not found", "未找到任务"]],
    ["Носитель изменился", ["Drive changed", "存储设备已更改"]],
    ["Носитель отключён", ["Drive disconnected", "存储设备已断开"]],
    ["Нужен повторный вход в Telegram.", ["Sign in to Telegram again.", "请重新登录 Telegram。"]],
    ["Нужна независимая копия из «Избранного».", ["An independent copy from Saved Messages is required.", "需要一份来自收藏夹的独立副本。"]],
    ["Нужно дополнительное подтверждение", ["Additional confirmation required", "需要额外确认"]],
    ["Обнови «Избранное» для доступа к файлам", ["Refresh Saved Messages to access files", "请刷新收藏夹以访问文件"]],
    ["Обнови очередь", ["Refresh the queue", "请刷新队列"]],
    ["Обнови список и проверь имена файлов.", ["Refresh the list and check filenames.", "请刷新列表并检查文件名。"]],
    ["Обрыв временной копии", ["Temporary copy was interrupted", "临时拷贝已中断"]],
    ["Обрыв тома ZIP", ["Truncated ZIP part", "ZIP 分卷不完整"]],
    ["Ответ Telegram ·", ["Telegram response ·", "Telegram 响应 ·"]],
    ["Отправка ·", ["Sending ·", "正在发送 ·"]],
    ["Отправка уже идёт по порядку в Telegram Desktop.", ["An ordered Desktop transfer is already in progress.", "Telegram 桌面版已有按顺序传输的任务。"]],
    ["Отрицательное смещение в архиве", ["Negative archive offset", "压缩包偏移量为负"]],
    ["Пакет отправки недоступен", ["Upload batch unavailable", "上传批次不可用"]],
    ["Перезапусти DJI Transfer из списка приложений", ["Restart DJI Transfer from Applications", "请从应用程序中重新启动 DJI Transfer"]],
    ["Повреждена часть архива. Повтори задачу.", ["Damaged archive part. Retry the task.", "分卷已损坏，请重试任务。"]],
    ["Подготовка", ["Preparing", "正在准备"]],
    ["Подготовка к отправке", ["Preparing to send", "正在准备发送"]],
    ["Подключи Telegram в боковом меню", ["Connect Telegram in the sidebar", "请在侧边栏连接 Telegram"]],
    ["Подожди завершения входа в Telegram", ["Wait for Telegram sign-in", "请等待 Telegram 登录"]],
    ["Подтверди удаление заново", ["Confirm deletion again", "请重新确认删除"]],
    ["Поездка", ["Trip", "旅行"]],
    ["Приложение обновляется", ["The app is updating", "应用正在更新"]],
    ["Проверка", ["Verifying", "正在验证"]],
    ["Проверка из «Избранного»", ["Checking Saved Messages", "正在核对收藏夹"]],
    ["Проверка карты ·", ["Checking card ·", "正在检查存储卡 ·"]],
    ["Проверка перед отправкой", ["Preflight check", "发送前检查"]],
    ["Проверка свободного места", ["Checking free space", "正在检查可用空间"]],
    ["Проверка сохранённой части", ["Checking a saved part", "正在验证已保存的分卷"]],
    ["Проверка тома ZIP", ["Checking ZIP part", "正在验证 ZIP 分卷"]],
    ["Проверочная копия отличается.", ["Verification copy differs.", "校验副本不一致。"]],
    ["Проверь API ID и API Hash.", ["Check the API ID and API hash.", "请检查 API ID 和 API Hash。"]],
    ["Проверь версию", ["Check the release version", "请检查版本号"]],
    ["Проверь количество вложений в группе.", ["Check the number of attachments in the group.", "请检查分组中的附件数量。"]],
    ["Проверь название поездки", ["Check the trip name", "请检查旅行名称"]],
    ["Проверь номер телефона с кодом страны.", ["Check the phone number and country code.", "请检查电话号码和国家代码。"]],
    ["Проверь отправляемые файлы заново.", ["Check outgoing files again.", "请重新检查待发送文件。"]],
    ["Проверь путь отправки", ["Check the outgoing path", "请检查发送路径"]],
    ["Пустой исходный файл", ["Empty source file", "源文件为空"]],
    ["Пустой файл", ["Empty file", "空文件"]],
    ["Разные записи нужно отправлять отдельными группами.", ["Use separate groups for different recordings.", "不同的记录需要分组发送。"]],
    ["Распаковка", ["Unpacking", "正在解压"]],
    ["Сверка Telegram ·", ["Checking Telegram ·", "正在核对 Telegram ·"]],
    ["Сверка «Избранного»", ["Checking Saved Messages", "正在核对收藏夹"]],
    ["Слишком большой запрос", ["Request too large", "请求过大"]],
    ["Сначала заверши задачи и вход в Telegram. Обновление сохранит медиатеку.", ["Finish pending jobs and Telegram sign-in first. Updates preserve the library.", "请先完成任务和 Telegram 登录。更新会保留媒体库。"]],
    ["Сначала подключи Telegram", ["Connect Telegram first", "请先连接 Telegram"]],
    ["Сначала подключи и обнови Telegram", ["Connect and sync Telegram first", "请先连接并同步 Telegram"]],
    ["Содержимое файла после отправки изменилось", ["File contents changed after sending", "文件内容在发送后发生了变化"]],
    ["Соединение с Telegram", ["Connecting to Telegram", "正在连接 Telegram"]],
    ["Состав пакета изменился", ["Batch contents changed", "批次内容已改变"]],
    ["Список изменился или есть конфликт имён", ["The list changed or names conflict", "列表已更改或存在名称冲突"]],
    ["Статус задачи изменился", ["Job status changed", "任务状态已改变"]],
    ["Том ZIP отличается от отправленного", ["ZIP part differs from the one sent", "ZIP 分卷与发送的版本不一致"]],
    ["Требуется тот же личный аккаунт Telegram", ["Use the same personal Telegram account", "请使用同一 Telegram 个人账号"]],
    ["Установи приложение через manage.py", ["Install with manage.py", "请使用 manage.py 安装应用"]],
    ["Файл изменился во время проверки", ["File changed during verification", "验证过程中文件发生了变化"]],
    ["Файл изменился после отправки.", ["File changed after sending.", "文件在发送后发生了变化。"]],
    ["Файл изменился. Обнови список и повтори действие.", ["File changed. Refresh and try again.", "文件已更改，请刷新后重试。"]],
    ["Файл перемещён или заменён ссылкой", ["File moved or replaced with a symlink", "文件已移动或被符号链接替换"]],
    ["Файл с таким именем уже существует и отличается", ["A different file with this name already exists", "已有其他同名文件"]],
    ["Файл скопирован не полностью", ["File copy incomplete", "文件拷贝不完整"]],
    ["Файл уже есть в Telegram или имеет то же имя. Обнови каталог.", ["File already uploaded or name conflict. Refresh the catalog.", "文件已上传或存在同名文件，请刷新目录。"]],
    ["Файл уже загружен без архива", ["File already uploaded without an archive", "文件已以原件形式上传"]],
    ["Файлы изменились. Проверь хранилища.", ["Files changed. Check storage locations.", "文件已更改，请检查存储位置。"]],
    ["Файлы уже в очереди Telegram.", ["Files are already queued in Telegram.", "文件已在 Telegram 队列中。"]],
    ["Боковая панель", ["Sidebar", "侧边栏"]],
    ["Поиск", ["Search", "搜索"]],
    ["Поиск файлов", ["Search files", "搜索文件"]],
    ["Обновить медиатеку", ["Refresh library", "刷新媒体库"]],
    ["Открываю медиатеку…", ["Opening library…", "正在打开媒体库…"]],
    ["Сменить язык", ["Language", "语言"]],
    ["Передача в Избранное", ["Sending to Saved Messages", "正在发送至收藏夹"]],
    ["Ожидание", ["Waiting", "等待中"]],
    ["Обновления", ["Updates", "更新"]],
    ["Последняя копия", ["Last copy", "最后一份副本"]],
    ["Файлы Telegram Premium · до 3,9 ГБ каждый", ["Telegram Premium · up to 3.9 GB per file", "Telegram Premium · 每个文件最大 3.9 GB"]],
  ])
}
