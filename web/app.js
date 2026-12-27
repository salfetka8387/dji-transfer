'use strict'
const $ = (q) => document.querySelector(q),
  modal = $('#modal'),
  search = $('#search')
const glyphs = {
  sidebar: 'M5 4h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V6q0-2 2-2ZM9 4v16M5.5 8h1M5.5 11h1',
  search: 'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0ZM15 15l6 6',
  refresh: 'M20 10a8 8 0 1 0-.6 6M20 4v6h-6',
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
if (innerWidth <= 990) document.body.classList.add('hide')
const esc = (s) =>
  String(s ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;')
const bytes = (x, prec = 1) =>
  x
    ? (x >= 1e9 ? x / 1e9 : x >= 1e6 ? x / 1e6 : x / 1e3).toLocaleString('ru-RU', {
        maximumFractionDigits: prec,
      }) + (x >= 1e9 ? ' ГБ' : x >= 1e6 ? ' МБ' : ' КБ')
    : '—'
const date = (d, y = false) =>
  new Date(d + 'T12:00:00').toLocaleDateString('ru-RU', {
    day: 'numeric',
    month: 'long',
    ...(y ? { year: 'numeric' } : {}),
  })
const range = (ds) =>
  ds.length === 1
    ? date(ds[0], true)
    : (ds[0].slice(0, 7) === ds.at(-1).slice(0, 7) ? +ds[0].slice(8) : date(ds[0])) +
      '–' +
      date(ds.at(-1), true)
const plural = (n, one, two, many) =>
  n +
  ' ' +
  (n % 100 >= 11 && n % 100 <= 14 ? many : n % 10 === 1 ? one : n % 10 >= 2 && n % 10 <= 4 ? two : many)
const count = (rows) =>
  [
    rows.some((f) => !f.photo) ? rows.filter((f) => !f.photo).length + ' видео' : '',
    rows.some((f) => f.photo) ? rows.filter((f) => f.photo).length + ' фото' : '',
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
  archive: 'Загрузить в Telegram',
  onmac: 'Скопировать на Mac',
  collect: 'Сохранить в медиатеке',
  copy: 'Скопировать на Mac',
  upload: 'Отправить в Telegram',
  download: 'Скачать из Telegram',
  sync: 'Обновить «Избранное»',
}
const labels = {
  all: 'Все материалы',
  new: 'Новые на карте',
  queue: 'Очередь',
  mac: 'На Mac',
  tg: 'Telegram',
}
const loc = (l) =>
  ({ mac: 'Медиатека Mac', work: 'Рабочая папка на Mac', tg: 'Telegram' })[l] ||
  state.drives[l]?.name ||
  'Отключённая карта'
const statuses = {
  verified: 'Проверено',
  yes: 'Есть',
  work: 'В проекте',
  cached: 'В архиве',
  confirmed: 'Отправлено',
  lrf: 'Только LRF',
  partial: 'Частично',
  offline: 'Отключена',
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
  const r = await fetch(path, {
    method: body ? 'POST' : 'GET',
    headers: { 'X-DJI': token, 'Content-Type': 'application/json' },
    body: body ? JSON.stringify(body) : undefined,
  })
  if (r.status === 403) {
    location.reload()
    throw Error('Обновление страницы')
  }
  const j = await r.json()
  if (!r.ok) throw Error(j.error || 'Не удалось выполнить действие')
  return j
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
    `<div class="line">${icon(g)}<span class="cut">${esc(name)}</span></div>${meter(1 - d.free / d.total, color)}<small>${bytes(d.free, 0)} свободно из ${bytes(d.total, 0)}</small>`,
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
 ${nav('all', 'Медиатека', 'library', state.items.length)}
 ${nav('new', 'Новые', 'new', state.items.filter(isNew).length)}
 ${nav('queue', 'Очередь', 'queue', active)}
 <h4>Путешествия</h4>
 ${trips.map((t) => nav('trip', t, 'folder', '', t)).join('')}
 <div class="grow"></div><h4>Хранилища</h4>
 ${volume('mac', 'Этот Mac', 'mac', state.mac, '#4299f9')}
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
 ${nav('tg', 'Избранное', 'tg', bytes(telegramBytes(), 0))}
 ${btn('versions','DJI Transfer · '+esc(state.release || 'dev'),'refresh','versions','','Проверить обновления и версии')}
 <div class="tg">${btn('telegram', `<span class="round">${icon('tg')}</span><span class="grow">Telegram<small>${state.telegram === 'ready' ? 'Аккаунт подключён' : 'Через Telegram Desktop'}</small></span>${icon('next')}`)}</div>`
}
function viewRows(r) {
  if (view === 'trip') return r.trip === trip
  if (view === 'new') return isNew(r)
  if (view === 'tg') return r.states.tg || receivedInSession(r)
  if (view === 'mac') return r.states.mac || r.states.work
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
function folders() {
  return `<div class="folders">${days
    .map((d, i) => {
      const rows = scope.filter((r) => r.day === d)
      const counts = [
        ['mac', (r) => r.states.mac === 'yes' || r.states.work === 'yes'],
        ['sd', (r) => Object.keys(r.states).some((k) => k.startsWith('sd') && r.states[k] === 'yes')],

      ]
        .map(([g, fn]) => {
          let n = rows.filter(fn).length
          return n
            ? `<span class="storageIcon ${n === rows.length ? 'tone' : ''}" title="${g === 'mac' ? 'Mac' : g === 'sd' ? 'Карта' : 'Telegram'}">${icon(g)}${n === rows.length ? icon('check') : n + '/' + rows.length}</span>`
            : ''
        })
        .join('')
      return `<button data-act="day" data-v="${d}" class="folder ${d === day ? 'chosen' : ''}"><div class="line">${art(i)}<div><strong>День ${i + 1}</strong><div class="meta">${date(d)}</div></div>${icon('next', 'right')}</div><div class="line foot">${counts}<b>${groupSize(rows)}</b></div>${dayTransfer(d, rows)}</button>`
    })
    .join('')}</div>`
}
const sortButton = (key, label) =>
  btn('sort', label, sort === key ? (dir === 1 ? 'up' : 'down') : '', '', key)

function liveRow(r) {
  return state.jobs.find(j => j.state === 'waiting' && j.live?.active && j.live.records?.[r.id])?.live
}
function destination(r, action, status) {
  const session = action === 'archive' && liveRow(r)
  if (session) {
    const row = session.records[r.id]
    if (row.state === 'received') return badge('confirmed', 'Доставка всех вложений подтверждена')
    if (row.state === 'checking') return btn('queue','На сверке','queue','quick','',
      'Telegram прочитал все вложения. Ждём отметку о доставке')
    const pc = percentage(session.partPos, session.partSize)
    if (row.state === 'sending' && !session.stale) {
      const part = session.sending.match(/zip\.(\d+)$/i)
      const label = part ? 'Часть ' + Number(part[1]) + '/' + session.partCount : session.sending.endsWith('.LRF')?'LRF':'Файл'
      return btn('queue',label + ' · '+pc+'%'+meter(pc/100),'','transit','',session.sending)
    }
    const title = { planned:'Запланировано', copying:'С карты', staged:'Подготовлено', queued:'В очереди',
      sending:session.stale ? 'В очереди' : '≈ ' + pc + '%' }[row.state]
    return btn('queue', title, 'queue','quick', '', row.state === 'sending'
      ? 'Текущее вложение · ' + session.sending : 'Показать ход загрузки')
  }
  const mac = action === 'onmac'
  if (mac && !status && liveRow(r)) {
    const phase = liveRow(r).records[r.id].state
    if (phase === 'copying') return btn('queue','Копируется','copy','quick')
    if (['queued','staged','sending'].includes(phase))
      return btn('rowmac','Временно','mac','quick',r.id,'Файлы для отправки на Mac. Нажми, чтобы сохранить постоянную копию')
  }
  if (!eligible(r, action))
    return badge(
      status,
      status === 'confirmed'
        ? 'Отправка подтверждена вручную'
        : status === 'cached'
          ? 'По списку из Telegram Desktop'
          : status === 'work'
            ? 'Копия в рабочей папке'
            : '',
    )
  return (
    btn(
      mac ? 'rowmac' : 'rowtg',
      mac ? 'Скачать' : 'Загрузить',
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
  const text = mac ? 'Скачать все на Mac' : 'Загрузить все в TG'
  const title = amount
    ? text + ' · ' + amount
    : mac
      ? 'Все доступные файлы уже на Mac'
      : 'Нет новых файлов для Telegram'
  const button = btn(mac ? 'bulkcopy' : 'bulktg', text, mac ? 'copy' : 'upload', 'light bulk', '', title)
  return amount ? button : button.replace('<button ', '<button disabled ')
}
function fileRows() {
  return shown
    .map((r, i) => {
      const sd = driveState(r),
        mac = r.states.mac || (r.states.work === 'yes' ? 'work' : r.states.work)
      const parts = r.details.reduce((n, f) => n + (f.parts > 1 ? f.parts : 0), 0)
      const match = r.name.match(/_(?:20\d{6})(\d\d)(\d\d)\d\d/)
      const sub = [
        match ? match[1] + ':' + match[2] : '',
        r.details.some((f) => /\.lrf$/i.test(f.name)) ? 'LRF' : '',
        parts ? 'ZIP · ' + parts + ' ч.' : '',
        r.conflict ? 'Конфликт имён' : '',
      ]
        .filter(Boolean)
        .join('  ·  ')
      return `<tr data-id="${r.id}" class="${sel.has(r.id) ? 'sel' : ''}"><td><input data-idx="${i}" type="checkbox" aria-label="Выбрать ${esc(r.name)}" ${sel.has(r.id) ? 'checked' : ''}></td>
  <td>${btn('info', `<span class="filepic ${r.photo ? 'photo' : ''}">${icon(r.photo ? 'photo' : 'video')}</span><span class="cut">${esc(r.name)}<small>${esc(sub)}</small></span>`, '', 'filename', r.id, r.name)}</td>
  ${view === 'trip' && day ? '' : `<td>${date(r.day)}</td>`}
  <td class="nums">${r.unknown ? (r.size ? '≥ ' + bytes(r.size, 2) : '—') : (r.approx ? '≈ ' : '') + bytes(r.size, 2)}</td>
  <td>${destination(r, 'onmac', mac)}</td>
  <td>${badge(r.states[sd], loc(sd))}</td><td>${destination(r, 'archive', r.states.tg)}</td>
  <td>${btn('info', '', 'more', 'muted', r.id, 'Действия с файлом')}</td></tr>`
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
  const title = view === 'trip' ? trip : labels[view] || loc(view)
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
      ? btn('scope', 'Выбрать всё', 'select', 'soft')
      : view === 'tg'
        ? btn(
            'telegram',
            state.telegram === 'ready' ? 'Синхронизация' : 'Telegram Desktop',
            'tg',
            'primary',
          )
        : view === 'mac'
          ? btn('finder', 'В Finder', 'folder', 'soft')
          : btn(
              'scope',
              view === 'trip' && !q && type === 'all' ? 'Всю поездку' : 'Выбрать всё',
              'select',
              'soft',
            )
  return `<div class="between title"><div><div class="line"><h1>${esc(title)}</h1>${view === 'trip' ? btn('edit', '', 'edit', '', trip, 'Изменить путешествие') : ''}</div><p class="sub">${meta || 'Нет материалов'}</p></div><div class="actions">${action}</div></div>
 ${live ? livePanel(live,true) : ''}
 ${view === 'trip' ? folders() : ''}
 <div class="tableTop between"><div class="line"><h2>${local ? 'День ' + (days.indexOf(day) + 1) : q ? 'Результаты поиска' : 'Файлы'}</h2><span class="counter">${shown.length}</span>${local ? btn('day', 'Все дни', '', 'blue small', '') : ''}</div>
 <div class="line batch">${shown.length ? bulk('onmac') + bulk('archive') : ''}<div class="filter">${['Все', 'Видео', 'Фото'].map((v, i) => btn('filter', v, '', type === ['all', 'video', 'photo'][i] ? 'on' : '', ['all', 'video', 'photo'][i])).join('')}</div></div></div>
 ${
   shown.length
     ? `<div class="tableWrap"><table><thead><tr><th><input type="checkbox" id="all" aria-label="Выбрать видимые файлы"></th><th>${sortButton('name', 'Имя файла')}</th>${local ? '' : '<th>' + sortButton('day', 'Дата') + '</th>'}<th>${sortButton('size', 'Размер')}</th><th>Mac</th><th>Карта</th><th>Telegram</th><th></th></tr></thead><tbody>${fileRows()}</tbody></table></div>`
     : `<div class="empty">${icon('folder')}<h3>${view === 'new' && !q ? 'Новых файлов нет' : 'Файлы не найдены'}</h3>${q ? 'Измени поисковый запрос' : view === 'new' ? 'Подключи карту или камеру DJI.' : ''}</div>`
 }`
}

// Live transfer counters. Only a Saved Messages receipt counts as delivery.
const amount = n => n ? bytes(n) : '0 Б'
const percentage = (part, total) => total ? Math.min(100, Math.floor(100 * part / total)) : 0
const duration = seconds => {
  const minutes = Math.max(1, Math.ceil(seconds / 60))
  if (minutes < 60) return minutes + ' мин'
  return Math.floor(minutes / 60) + ' ч' + (minutes % 60 ? ' ' + minutes % 60 + ' мин' : '')
}
function sessionProgress() {
  return state.jobs.find(j => j.live && j.state === 'waiting')?.live
}
function rateNote(p, step) {
  if (!p.active || p.stale || !step.speed) return ''
  return bytes(step.speed) + '/с'
}
function eta(p, steps) {
  if (p.finished) return p.summaryVerified ? 'Сверка завершена' : 'Доставка завершена'
  if (!p.active) return 'Приостановлено'
  if (p.stale) return 'Нет свежих данных'
  const unfinished = steps.filter(step=>step.at<p.total)
  if (!unfinished.length) return 'Проверяем доставку'
  if (unfinished.some(step=>!step.speed || step.eta==null)) return 'Уточняем время'
  const secs = Math.max(1,...unfinished.map(s=>s.eta))
  const end = new Date((p.timestamp + secs) * 1000)
  const tomorrow = end.toDateString() !== new Date(p.timestamp * 1000).toDateString()
  return '≈ ' + end.toLocaleTimeString('ru-RU',{hour:'2-digit',minute:'2-digit'}) + (tomorrow ? ' завтра' : '') + ' · ещё ' + duration(secs)
}
function fileLabel(name, p) {
  const m=name?.match(/_(\d{4})_D\.(\w+)(?:\.zip\.(\d+))?$/)
  if (!m) return ''
  return '№' + m[1] + (m[3] ? ' · часть ' + Number(m[3]) + ' из ' + p.partCount : ' · ' + m[2])
}
function dayTransfer(day, rows) {
  const p = sessionProgress()
  const pending = p?.daily?.find(d => d.day === day && d.delivered < d.count)
  const have = rows.filter(r => ['yes','cached','verified','confirmed'].includes(r.states.tg) ||
    receivedInSession(r)).length
  const cached = rows.some(r => r.states.tg === 'cached' && !receivedInSession(r))
  const total = rows.length
  const complete = have === total && !cached && !pending
  let label = cached ? 'Список Telegram' : have ? 'В Telegram' : 'Нет в Telegram'
  let detail = have + ' из ' + total + (complete ? ' доставлено' : cached ? ' в списке' : ' в Telegram')
  let fraction = have / total
  if (pending) {
    const prior = p.daily.filter(d => d.day < day).reduce((n,d) => n+d.size, 0)
    const sent = pending.at ?? Math.min(pending.size, Math.max(pending.confirmed, p.telegram.at - prior, 0))
    fraction = sent / pending.size
    label = p.stale ? 'Последний замер' : !p.active ? 'На паузе' :
      fraction === 1 ? 'Ждём отметку' : sent || pending.submitted ? 'Загрузка в Telegram' : 'Ждёт отправки'
    const sentCount = pending.sent ?? pending.delivered
    const left = pending.left ?? Math.max(0, pending.size - sent)
    const prepared = pending.submitted - sentCount
    detail = 'Передано ' + sentCount + ' из ' + pending.count +
      (left ? ' · ещё ' + amount(left) : '') +
      '<br>Сверено ' + pending.delivered + ' из ' + pending.count +
      (prepared ? ' · в очереди ' + prepared : '')
  }
  const right = complete ? icon('check') : cached ? '' : percentage(fraction, 1) + '%'
  return `<div class="day-status ${complete?'complete':pending?'transmitting':''}">
      <div class="day-caption"><span>${icon('tg')} ${label}</span><b>${right}</b></div>
      ${meter(fraction,complete?'#24aa79':cached?'#97abc3':'#1683f2')}
      <div class="day-details">${detail}</div>
    </div>`
}
function livePanel(p, compact = false) {
  const clock = eta(p,[p.mac,p.telegram])
  const done = p.delivered, total = p.count, sent = p.sent ?? done
  const asTime = new Date((p.ended || p.timestamp)*1000).toLocaleTimeString('ru-RU')
  const cardReady = p.readerDone || p.prepared===p.total
  const updating = p.active && !p.stale && !p.finished
  const camera = cardReady ? 'Копирование завершено' : p.reading && updating ? fileLabel(p.reading,p) : 'Подготовка файлов'
  const upload = p.finished ? 'Доставка завершена' : p.sending && updating ? fileLabel(p.sending,p) :
      (p.pendingSend ?? p.pending) ? 'В очереди '+plural(p.pendingSend ?? p.pending,'вложение','вложения','вложений') : 'Ожидание файлов'
  const steps = (kind,title,step,now,ready,when) => {
    const pct = percentage(step.at,p.total)
    const left = step.left ?? Math.max(0,p.total-step.at)
    return `<div class="stage-row ${kind}"><div class="step-name">${icon(kind)}<div><b>${title}</b><small>${esc(now)}</small></div></div>
      <div class="step-meter"><div class="side-pair"><b>${ready?'Готово':pct+'%'}</b><span>${left ? 'Осталось '+amount(left) : ready?'': 'Сверка'}</span></div>
      <div role="progressbar" aria-label="${title}" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100">${meter(step.at/p.total,ready?'#22aa78':'#1683f2')}</div></div>
      <div class="step-eta"><b>${esc(when)}</b><small>${rateNote(p,step) || (ready ? 'Все файлы' : 'Замер скорости')}</small></div>
    </div>`
  }
  const allDone=done===total
  const detail=compact ? btn('queue','Подробнее','next','blue small') : btn('desktop','Открыть Telegram','tg','light small')
  return `<section class="live-transfer ${compact?'compact':''}" aria-label="Текущая загрузка в Избранное">
      <div class="side-pair hero-head"><div><span class="hero-icon">${icon('tg')}</span><div><strong><span>${allDone?'Доставлено':'Передано'} ${sent} из ${plural(total,'записи','записей','записей')}</span></strong>
       <div class="hero-description">Вся очередь · ${amount(p.total)} · Сверено ${done} из ${total}</div></div></div>
       <div class="hero-end"><strong>${esc(clock)}</strong><small>${allDone ? 'Загрузка' : 'Окончание загрузки'}</small></div>
       ${detail}</div>
      <div class="marks" role="progressbar" aria-label="Передано записей" aria-valuenow="${sent}" aria-valuemax="${total}">${Array.from({length:total},(_,i)=>'<i'+(i<done?' class="ok"':i<sent?' class="sent"':'')+'></i>').join('')}</div>
      ${!allDone ? steps('mac','Карта → Mac',p.mac,camera,cardReady,cardReady?'Скопировано':eta(p,[p.mac])) +
        steps('tg','Mac → Telegram',p.telegram,upload,p.finished,eta(p,[p.telegram])) : ''}
      ${!compact ? `<div class="by-day">${(p.daily||[]).map(d=>`<div><b>${date(d.day)}</b><span>${d.prepared} подготовлено</span><span>${d.sent ?? d.delivered} из ${d.count} передано</span><b>Сверено ${d.delivered} из ${d.count}</b></div>`).join('')}</div>
       <div class="transfer-footer">В Telegram ждут отправки ${plural(p.pendingSend ?? p.pending,'вложение','вложения','вложений')} · Ждут сверки ${p.waitingCheck || 0} · Подтверждено ${p.received} из ${p.documents} (${amount(p.confirmed)}) · ${p.ended ? 'Завершено' : 'Замер'} в ${asTime}</div>
       <div class="transfer-help">Передачу, остаток и время оцениваем по чтению файлов. Синие деления ждут сверки. Зелёные означают, что в «Избранном» подтверждены все части записи и LRF.</div>` : ''}
    </section>`
}
function waitActions(j) {
  const w = j.wait
  if (!w || j.state !== 'waiting') return ''
  const files = (w.names || []).map((n) => `<div class="transferName">${esc(n)}</div>`).join('')
  const open = btn('desktop', 'Открыть Telegram', 'tg', 'light')
  if (w.stage === 'ordered' && j.live) return livePanel(j.live)
  if (w.stage === 'ordered')
    return `<div class="hold"><b>Отправка по порядку в «Избранное»</b>
      ${meter(j.amount ? j.at / j.amount : 0)}
      <p>Доставлено ${bytes(j.at || 0)} из ${bytes(j.size)}. Осталось добавить вложений — ${w.remaining}.</p>
      ${files ? `<details><summary>Вложения в Telegram</summary>${files}</details>` : ''}
      <div class="actions">${open}</div></div>`
  if (w.stage === 'inbox')
    return `<div class="hold"><b>Скачай вложения из «Избранного»</b><p>Сохрани их в «Загрузки / Telegram Desktop» или во «Входящие» DJI. Приложение продолжит автоматически, когда будут готовы все части.</p>${files}<div class="actions">${open}${btn('inbox', 'Входящие DJI', 'folder', 'soft')}</div></div>`
  if (w.stage === 'send' && w.submitted)
    return `<div class="hold"><b>Передано в очередь Telegram · ${w.names.length} вложений</b>
    <p>Оставь Telegram Desktop открытым. Дождись галочек у всех этих файлов в «Избранном». До подтверждения DJI сохранит временные копии и не будет отправлять их повторно.</p>
    <details><summary>Показать список</summary>${files}</details>
    <div class="actions">${open}${btn('sent','Подтвердить доставку всех','check','primary',j.id)}</div>
    <p class="muted small">После подтверждения DJI продолжит со следующей записи. Повторно прикреплять эти файлы не нужно.</p></div>`
  if (w.stage === 'send')
    return `<div class="hold"><b>Отправь файлы в «Избранное»</b><p>${w.manual ? 'Не удалось открыть окно отправки. Нажми «Показать файлы» и перетащи их в «Избранное».' : 'В Telegram Desktop выбери «Избранное». Если выбор чата не открылся, перетащи вложения из «Показать файлы».'} Отправь без сжатия.${w.groupItems || w.names.length > 1 ? ' Оставь «Группировать» включённым, чтобы части одной записи и её LRF были вместе.' : ''} После загрузки подтверди доставку здесь.</p>${files}
 <div class="actions">${btn('sent', 'Подтвердить отправку', 'check', 'primary', j.id)}${btn('resend', 'Открыть в Telegram', 'tg', 'light', j.id)}${btn('outbox', 'Показать файлы', 'folder', 'soft', j.id)}</div>
 <p class="muted small">Для проверки по SHA-256 скачай отправленные вложения обратно в папку Telegram Desktop или во «Входящие» DJI и нажми «Сверить файлы».</p></div>`
  if (w.stage === 'space')
    return `<div class="hold warn"><b>Для следующей записи не хватает места</b><p>${esc(w.upcoming)}</p><p>Нужно ${bytes(w.required, 2)} с учётом временных файлов. Свободно ${bytes(w.free, 2)}.</p>${w.cleanup.length ? `<p>Можно освободить место за счёт уже отправленных записей этой очереди. Файлы на карте сохранятся.</p>${btn('spaceplan', 'Освободить место на Mac…', 'trash', 'danger', j.id)}` : '<p>Освободи место на Mac и продолжи задачу. Файлы на карте и в медиатеке сохранены.</p>'}</div>`
  return ''
}
let spaceRequest, confirmationPacket
async function spaceReview(id) {
  const p = await api('/spaceplan', { id })
  spaceRequest = { token: p.token, id }
  const j = state.jobs.find((x) => x.id === id)
  dialog(
    'Удалить с Mac и загрузить следующее?',
    `<p>DJI удалит без корзины только перечисленные копии из этой очереди. На Mac освободится до ${bytes(sum(p.detail), 2)}.</p>
 <p>Перед удалением DJI сверит файлы с другой полной копией. Файлы на карте и в Telegram останутся.</p>
 <div class="flow">${p.detail.map((f) => `<div class="file">${esc(f.name)} · ${bytes(f.size, 2)}<small>${esc(f.path)}</small></div>`).join('')}</div>
 <p>Дальше в очереди · ${esc(j?.wait?.upcoming || '')}</p>`,
    btn('confirmSpace', 'Удалить с Mac и продолжить', 'trash', 'danger', id),
  )
}
function sentReview(id) {
  const j = state.jobs.find((x) => x.id === id)
  if (!j || j.state !== 'waiting' || j.wait?.stage !== 'send') throw Error('Задача изменилась')
  confirmationPacket = j.wait.packet
  dialog(
    'Все файлы появились в «Избранном»?',
    `<p>Проверь, что Telegram закончил отправку каждого вложения и сохранил его как файл.</p>
 <div class="flow">${j.wait.names.map((n) => `<div class="file">${esc(n)}</div>`).join('')}</div>
 <p>DJI отметит отправку по твоему подтверждению, без проверки содержимого в Telegram. Для удаления копии на Mac понадобится отдельное подтверждение.</p>`,
    btn('ack', 'Да, отправлено', 'check', 'primary', id),
  )
}
function queuePage() {
  return `<div class="between"><h1>Очередь</h1>${btn('clear', 'Убрать завершённые', '', 'soft')}</div><p class="sub">Передачи продолжаются после закрытия вкладки.</p>${
    state.jobs
      .map((j) => {
        const running = j.state === 'running',
          finished = ['done', 'cancelled'].includes(j.state)
        if (j.live && (finished || j.wait?.stage === 'ordered')) return livePanel(j.live)
        let progress = j.amount ? j.at / j.amount : 0
        return `<div class="job"><div class="between"><h3>${actions[j.action]}</h3><span class="muted">${{ done: 'Готово', waiting: j.wait?.stage === 'ordered' ? 'Передача' : 'Ждёт действия', paused: 'Пауза', cancelled: 'Отменено', queued: 'В очереди', running: 'Выполняется', error: 'Ошибка' }[j.state]}</span></div>
 <p>${esc(j.state === 'waiting' || finished ? (j.record || j.name).replace(/\.LRF$/i, '') : j.name)}</p>${j.error ? `<p class="red">${esc(j.error)}</p>` : ''}
 ${running ? `${meter(progress)}<p class="muted small">${esc(j.stage)} · ${j.total ? j.index + ' из ' + j.total : 'Найдено ' + j.at} ${j.amount ? ' · ' + Math.floor(progress * 100) + '%' : ''} ${j.speed && j.amount ? ' · ' + bytes(j.speed) + '/с' : ''}</p>` : ''}
 ${waitActions(j)}
 <div class="actions">${finished || j.wait?.stage === 'ordered' ? '' : btn(j.state === 'queued' || running ? 'pause' : 'resume', j.state === 'queued' || running ? 'Пауза' : j.state === 'waiting' && j.wait.stage === 'send' ? 'Сверить файлы' : j.state === 'waiting' && j.wait.stage === 'space' ? 'Место освобождено' : 'Продолжить', j.state === 'queued' || running ? 'pause' : 'play', 'light', j.id) + btn('cancel', 'Отменить', '', 'red', j.id)}<span class="grow"></span><small>${j.size ? bytes(j.size) + ' · ' : ''}${new Date(j.created * 1000).toLocaleTimeString('ru-RU')}</small></div></div>`
      })
      .join('') ||
    '<div class="empty">' +
      icon('queue') +
      '<h3>Очередь пуста</h3>Здесь появятся задачи копирования и отправки.</div>'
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
      : `<div>${btn('reset', '', 'close', '', '', 'Снять выделение')}<span class="count">Выбрано · ${picked.length}</span>${ops(picked)} </div>`
}
function include(r, act, f) {
  if (r.conflict) return false
  if (act === 'onmac' || act === 'archive') {
    const card = (v) => v.places.some((x) => x in state.drives && (!view.startsWith('sd') || x === view))
    const local = (v) => v.places.some((x) => x === 'mac' || x === 'work')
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
              long ? actions[a] : ['На Mac', 'В Telegram'][i],
              ['copy', 'upload'][i],
              i === 0 ? 'primary' : 'light',
              a,
            )
          : '',
      )
      .join('') +
    (rows.some((r) => eligible(r, 'collect'))
      ? btn('transfer', long ? actions.collect : 'В медиатеку', 'folder', 'soft', 'collect')
      : '') +
    btn('remove', 'Удалить', 'trash', 'red')
  )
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
  $('#notice').textContent =
    state.warning || state.tgError || (state.deleting ? 'Проверяю копии перед удалением…' : '')
  if (view !== 'queue' && state.jobs.some((j) => j.state === 'waiting' && !j.live)) {
    $('#notice').insertAdjacentHTML(
      'beforeend',
      btn('queue', state.jobs.some(j => j.wait?.stage === 'ordered') ? 'Передача в Telegram' : 'Очередь ждёт действия', 'queue', 'blue small'),
    )
  }
  $('#crumb').innerHTML =
    `<span>${view === 'trip' ? 'Путешествия' : 'DJI Transfer'}</span>${icon('next')}<b class="cut">${esc(view === 'trip' ? trip : labels[view] || loc(view))}</b>`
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
      notify('Обновление не выполнено. Проверь update.log в папке DJI Transfer.')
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
    $('#notice').textContent = 'Нет связи с DJI Transfer. Открой DJI на рабочем столе.'
    painted = ''
  }
}

function dialog(title, body, footer = '', after = '') {
  modal.innerHTML = `<div class="between"><h2 id="mt">${esc(title)}</h2>${btn('close', '', 'close', 'muted', '', 'Закрыть')}</div>${body}<div id="err" class="error" role="alert"></div>${footer ? '<footer>' + btn('close', 'Отмена', '', 'soft') + footer + '</footer>' : ''}${after}`
  if (!modal.open) modal.showModal()
}
function info(id) {
  const r = state.items.find((r) => r.id === id)
  sel = new Set([id])
  updateDock()
  const locations = unique(r.details.flatMap((d) => Object.keys(d.paths)))
  dialog(
    r.name,
    `<p>${esc(r.trip)} · ${date(r.day, true)}</p>
 ${r.details
   .map(
     (f) =>
       `<div class="file"><div class="between"><b>${esc(f.name)}</b><span>${f.size ? bytes(f.size, 2) : '—'}</span></div>${Object.values(
         f.paths,
       )
         .map((p) => '<small>' + esc(p) + '</small>')
         .join(
           '',
         )}${f.parts ? '<small>Избранное · ' + (f.parts === 1 ? 'целый файл' : plural(f.parts, 'часть ZIP', 'части ZIP', 'частей ZIP')) + '</small>' : ''}</div>`,
   )
   .join('')}
 ${r.approx ? '<p>Размер вложений в «Избранном» указан по данным Telegram Desktop и может быть округлён.</p>' : ''}
 ${r.conflict ? '<p class="warn">Обнаружены разные файлы с одним именем. Разреши конфликт в Finder.</p>' : ''}
 <div class="options">${locations.map((l) => btn('finder', esc(loc(l)) + ' в Finder', 'folder', 'soft', l)).join('')}${r.conflict ? '' : ops([r], true)}</div>`,
  )
}
function telegramDialog() {
  if (state.telegram === 'ready') return connect()
  dialog(
    'Telegram Desktop',
    `<p>Используется «Избранное» в Telegram на этом Mac. Список вложений сохранён в DJI и не обновляется в реальном времени.</p>
 <p><b>Скачать на Mac</b><br>Загрузи перечисленные в очереди вложения из «Избранного». DJI найдёт их в «Загрузки / Telegram Desktop» или во «Входящих» и распакует ZIP.</p>
 <p><b>Загрузить в Telegram</b><br>Выбери «Избранное», отправь как файл и дождись окончания отправки. Вернись в очередь DJI для подтверждения.</p>
 <div class="actions">${btn('inbox', 'Входящие DJI', 'folder', 'soft')}${btn('desktop', 'Открыть Telegram', 'tg', 'primary')}</div>`,
    '',
    btn('advanced', 'Настроить Telegram API', '', 'blue small'),
  )
}
function connect(step = state.telegram) {
  if (step === 'ready') {
    dialog(
      'Telegram',
      `<p>Подключено «Избранное». Сканируются вложения DJI в «Избранном».</p><p>${state.synced ? 'Обновлено ' + new Date(state.synced * 1000).toLocaleString('ru-RU') : 'Сверка ещё не выполнена.'}</p>`,
      btn('sync', 'Обновить «Избранное»', 'refresh', 'primary'),
    )
    return
  }
  const inputs =
    step === 'start'
      ? `<p>Для доступа к «Избранному» создай приложение в разделе <a href="https://my.telegram.org/apps" target="_blank" rel="noreferrer">API development tools</a>. Введи данные здесь, на этом Mac.</p>
 <label>API ID<input name="api" inputmode="numeric" autocomplete="off"></label>
 <label>API Hash<input name="hash" type="password" autocomplete="off"></label>
 <label>Телефон Telegram<input name="phone" type="tel" placeholder="+7 000 000 00 00"></label>
 <small>После входа DJI сверит список вложений DJI в «Избранном». Сессия сохраняется в личной папке приложения на Mac.</small>`
      : step === 'code'
        ? '<label>Код входа из Telegram<input autocomplete="one-time-code" inputmode="numeric" name="code"></label>'
        : '<label>Пароль двухэтапной проверки<input type="password" autocomplete="off" name="password"></label>'
  dialog(
    'Подключить Telegram',
    inputs,
    btn('login', step === 'start' ? 'Получить код' : 'Продолжить', '', 'primary', step),
    step !== 'start' ? btn('login', 'Начать заново', '', 'blue', 'reset') : '',
  )
}
function tripEdit() {
  dialog(
    'Путешествие',
    `<p>Выбери дни и задай общее название. Можно объединить поездки или перенести один день. Файлы на диске останутся на месте.</p>
 <label>Название<input id="title" maxlength="70" value="${esc(trip)}" list="trips"></label><datalist id="trips">${trips.map((t) => '<option value="' + esc(t) + '">').join('')}</datalist>
 <div class="flow">${unique(state.items.map((f) => f.day))
   .sort()
   .reverse()
   .map(
     (d) =>
       `<label class="check"><input type="checkbox" value="${d}" ${days.includes(d) ? 'checked' : ''}>${date(d, true)} <small class="cut">${esc(state.items.find((f) => f.day === d).trip)}</small></label>`,
   )
   .join('')}</div>`,
    btn('saveTrip', 'Сохранить', '', 'primary'),
  )
}

function transfer(action) {
  const rows = selected().filter((r) => eligible(r, action))
  if (!rows.length) throw Error('Нет новых файлов для этого действия.')
  const relevant = rows.flatMap((r) => r.details.filter((f) => include(r, action, f)))
  const archive = action === 'archive',
    desktop = state.telegram !== 'ready'
  const fromTG = (f) => !f.places.some((l) => l in state.drives) && f.remoteComplete
  const n = sum(relevant)
  const toStage = archive
    ? sum(relevant.filter((f) => !f.places.some((l) => ['work', 'mac'].includes(l))))
    : n
  const extra = archive
    ? Math.min(3.9e9, Math.max(0, ...relevant.map((f) => f.size)))
    : action === 'onmac' && !desktop
      ? Math.max(0, ...relevant.filter((f) => f.parts > 1 && fromTG(f)).map((f) => f.size))
      : 0
  const low = toStage + extra + 536870912 > state.mac.free
  const offer = low && action === 'onmac' && rows.some((r) => eligible(r, 'archive'))
  const text = archive
    ? 'DJI обработает записи по одной. Каждую запись с карты сначала скопирует на Mac вместе с LRF, затем подготовит для «Избранного». Большие файлы разделит на части.'
    : action === 'collect'
      ? 'Рабочие файлы попадут в «Фильмы / DJI». Исходный проект останется на месте.'
      : 'DJI скопирует недостающие файлы в «Фильмы / DJI» по поездкам и дням. Файлы на карте останутся на месте.'
  const tip =
    desktop && archive
      ? 'В Telegram Desktop выбери «Избранное». Отправляй каждую запись отдельной группой файлов без сжатия. Если вложений больше десяти, DJI подготовит несколько групп. Подтверди доставку в очереди DJI.'
      : desktop && action === 'onmac' && relevant.some(fromTG)
        ? 'Для записей из Telegram скачай вложения в «Избранном». DJI подхватит их и автоматически распакует все части.'
        : ''
  dialog(
    actions[action],
    `<p>${count(rows)} · ${plural(relevant.length, 'файл', 'файла', 'файлов')} · ${bytes(n)}</p><p>${text}</p>
 ${tip ? '<p>' + tip + '</p>' : ''}<p>Свободно на Mac · ${bytes(state.mac.free, 2)}</p>
 ${archive ? `<p class="${low ? 'warn' : ''}">${low ? 'Вся группа на Mac не поместится. ' : ''}Если места для следующей записи не хватит, DJI предложит удалить с Mac уже отправленные копии из этой очереди. Каждый раз потребуется подтверждение. Оригиналы на карте сохранятся.</p>` : low ? `<p class="warn">На всю группу с временными файлами места не хватит. Можно подобрать часть записей.${offer ? ' Или отправить через Mac только то, чего ещё нет в Telegram.' : ''}</p>` : ''}
 <div class="flow">${relevant.map((f) => `<div class="file between"><span>${esc(f.name)}</span><small>${bytes(f.size, 2)}</small></div>`).join('')}</div>`,
    !archive && low
      ? btn('fit', 'Подобрать группу', '', 'soft', action) +
          (offer ? btn('serial', 'По очереди в Telegram', '', 'primary') : '')
      : btn('enqueue', 'В очередь', '', 'primary', action),
  )
}
function chooseRemoval() {
  const places = unique(selected().flatMap((r) => Object.keys(r.states)))
  dialog(
    'Откуда удалить?',
    `<p>Выбрано материалов · ${selected().length}. Оригиналы и LRF будут удалены вместе в отмеченных местах.</p>
 ${places
   .map((l) => {
     let disabled = l === 'tg' ? state.telegram !== 'ready' : l.startsWith('sd') && !state.drives[l]
     let text =
       l === 'work'
         ? 'Файлы из проекта монтажа'
         : disabled
           ? l === 'tg'
             ? 'Управляй удалением в Telegram Desktop'
             : 'Подключи носитель'
           : ''
     return `<label class="check"><input type="checkbox" value="${esc(l)}" ${disabled ? 'disabled' : ''}><span>${esc(loc(l))}${text ? '<br><small>' + text + '</small>' : ''}</span></label>`
   })
   .join('')}`,
    btn('plan', 'Продолжить', '', 'danger'),
  )
}
let plan
function review(last = false) {
  const danger = plan.last.length > 0
  let locations = unique(plan.detail.map((f) => loc(f.loc)))
  dialog(
    last ? 'Подтверди удаление последней копии' : 'Удалить выбранные файлы?',
    `<p>${esc(locations.join(' · '))} · ${bytes(sum(plan.detail))}</p>
 ${danger ? `<p class="warn">Для ${plan.last.length} из выбранных файлов не подтверждена другая полная копия. Их можно потерять навсегда.</p>` : ''}
 <div class="flow">${plan.detail
   .filter((x) => !last || plan.last.includes(x.name))
   .map(
     (f) =>
       `<div class="file">${esc(f.name)}<small>${esc(f.path || 'Избранное · ' + plural(f.count, 'вложение', 'вложения', 'вложений'))}</small></div>`,
   )
   .join('')}</div>
 ${last ? '<label>Введи УДАЛИТЬ, чтобы подтвердить<input id="answer" autocomplete="off" spellcheck="false"></label>' : '<p>Файлы будут удалены без корзины. Перед удалением приложение ещё раз проверит копии.</p>'}`,
    danger && !last
      ? btn('last', 'Далее', '', 'danger')
      : btn('confirmDelete', 'Удалить безвозвратно', 'trash', 'danger'),
  )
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
  dialog('Версии DJI Transfer','<p>Проверяю релизы на GitHub…</p>')
  const data = await api('/versions', {})
  if (!modal.open || $('#mt').textContent !== 'Версии DJI Transfer') return
  const pendingUpdate = state.update?.state === 'preparing' && Date.now()/1000 - state.update.time < 1200
  const busy = state.deleting || state.jobs.some(j => !['done','cancelled'].includes(j.state))
  const status = data.latest ? 'На GitHub ' + esc(data.latest) : 'Не удалось получить список релизов.'
  const note = !data.installed ? 'Открыта версия для разработки. Установи релиз через manage.py.' :
    pendingUpdate ? 'Обновление готовится. Окно обновится после перезапуска.' :
    busy ? 'Сначала заверши все передачи.' :
    'Меняется только приложение. Медиатека и файлы останутся на месте.'
  const links = '<p><a href="https://github.com/salfetka8387/dji-transfer/releases" target="_blank" rel="noreferrer">История версий ↗</a></p>'
  const buttons = !data.installed || busy || pendingUpdate ? '' :
    (data.previous ? btn('rollback','Вернуть '+esc(data.previous),'','soft',data.previous) : '') +
    (data.newer ? btn('update','Обновить до '+esc(data.latest),'','primary',data.latest) : '')
  dialog('Версии DJI Transfer',`<p>На Mac ${esc(state.release)} · ${status}</p><p>${note}</p>${links}`,buttons)
}
async function doAction(a, v) {
  if (a === 'versions') return versions()
  if (a === 'update' || a === 'rollback') {
    await api('/switch', {op:a,version:v})
    modal.close()
    notify('Готовлю '+v+'. Приложение перезапустится после проверки.')
    return
  }
  if (a === 'sidebar') document.body.classList.toggle('hide')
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
      notify('Список на Mac и карте обновлён')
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
    if (!fit.length) throw Error('Даже один из выбранных файлов не помещается.')
    sel = new Set(fit)
    updateDock()
    transfer(v)
  }
  if (a === 'transfer') transfer(v)
  if (a === 'remove') chooseRemoval()
  if (a === 'plan') {
    const locations = [...modal.querySelectorAll('input:checked')].map((f) => f.value)
    if (!locations.length) throw Error('Отметь хотя бы одно место')
    plan = await api('/plan', { locations, ids: [...sel] })
    review()
  }
  if (a === 'last') review(true)
  if (a === 'confirmDelete') {
    const answer = $('#answer')?.value || 'ok'
    if (plan.last.length && answer !== 'УДАЛИТЬ') throw Error('Введи слово УДАЛИТЬ')
    $('#err').textContent = 'Проверяю файлы. Это может занять несколько минут.'
    await api('/delete', { token: plan.token, answer })
    modal.close()
    sel.clear()
    await reload(true)
    notify('Выбранные копии удалены')
  }
  if (a === 'enqueue' || a === 'sync') {
    await api('/add', {
      action: a === 'sync' ? 'sync' : v,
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

  if (a === 'sent') sentReview(v)
  if (a === 'spaceplan') await spaceReview(v)
  if (a === 'confirmSpace') {
    if (spaceRequest?.id !== v) throw Error('Проверь список заново')
    $('#err').textContent = 'Сверяю копии перед удалением…'
    await api('/delete', { token: spaceRequest.token, answer: 'ok' })
    spaceRequest = null
    modal.close()
    await api('/control', { id: v, op: 'resume' })
    await reload(true)
  }
  if (['pause', 'resume', 'resend', 'ack', 'cancel', 'clear'].includes(a)) {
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
async function poll() {
  await reload()
  routeTelegram()
  setTimeout(poll, state?.jobs.some((j) => j.state === 'running') || !state?.ready ? 900 : state?.jobs.some(j => j.live?.active) ? 2000 : 3500)
}
poll()
