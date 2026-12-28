// Exercise the same pure counting helper as the browser, with no real files.
const assert = require('node:assert/strict')
const {test} = require('node:test')
const source = require('node:fs').readFileSync('web/app.js','utf8')
const {dayCounts} = require('node:vm').runInNewContext(
  source.slice(source.indexOf('function stagedFor('), source.indexOf('function locationStrip(')) + ';({dayCounts})'
)
const counts = (rows,jobs=[],drives={sd1:{}}) => JSON.parse(JSON.stringify(dayCounts(rows,jobs,drives)))
const row = {id:'a',states:{sd1:'yes'},details:[
  {name:'A.MP4',places:['sd1']}, {name:'A.LRF',places:['sd1']}]}
const session = record=>[{live:{records:{a:record}}}]
test('show all locations even when empty or disconnected',()=>{
  assert.deepEqual(counts([row]),{total:2,sd:2,mac:0,tg:0,temp:0,zip:0,offline:0,cached:0})
  assert.deepEqual(counts([row],[],{}),{total:2,sd:0,mac:0,tg:0,temp:0,zip:0,offline:2,cached:0})
})
test('count each source once across aliases, stages and partial receipts',()=>{
  const mixed = {...row,details:[row.details[0],{name:'A.LRF',places:['work','mac','tg'],remoteComplete:true}]}
  const status = {sent:true,localFiles:{'A.MP4':'zip','A.LRF':'raw'},receivedFiles:['A.LRF']}
  assert.deepEqual(counts([mixed],session(status)),{total:2,sd:1,mac:2,tg:1,temp:1,zip:1,offline:0,cached:0})
  assert.equal(counts([mixed],session({...status,state:'received'})).tg,2)
  assert.equal(counts([mixed],[{live:{stale:true,records:{a:status}}}]).mac,1)
})
test('cached listings and partial archives never look like deliveries',()=>{
  const partial = {id:'b',states:{tg:'partial'},details:[{name:'B',places:['tg'],remoteComplete:false}]}
  const cached = {id:'c',states:{tg:'cached'},details:[{name:'C',places:['tg'],remoteComplete:true}]}
  assert.equal(counts([partial,cached]).tg,0)
  assert.equal(counts([partial,cached]).cached,1)
})

test('Mac view includes temporary files by member name and excludes reclaimed copies',()=>{
  const {onThisMac} = require('node:vm').runInNewContext(
    source.slice(source.indexOf('function stagedFor('),source.indexOf('function locationStrip(')) + ';({onThisMac})'
  )
  assert.equal(onThisMac(row,session({localFiles:{'A.MP4':'zip'}})),true)
  assert.equal(onThisMac(row,session({localFiles:{'A.LRF':'raw'}})),true)
  assert.equal(onThisMac(row,session({localFiles:{'old.MP4':'raw'}})),false)
  assert.equal(onThisMac(row,session({localFiles:{}})),false)
  assert.equal(onThisMac({...row,states:{mac:'partial'}},[]),true)
  assert.equal(onThisMac(row,[{live:{stale:true,records:{a:{localFiles:{'A.MP4':'raw'}}}}}]),false)
})

test('day actions keep the selected store separate from the other copies',()=>{
  const {storageOptions,checkedDelivery} = require('node:vm').runInNewContext(
    source.slice(source.indexOf('function stagedFor('),source.indexOf('function locationStrip('))+';({storageOptions,checkedDelivery})'
  )
  const copy = {...row,states:{sd1:'yes',sd2:'offline',tg:'confirmed',export:'yes',mac:'yes'}}
  const opts = key=>Array.from(storageOptions([copy],key,{sd1:{},sd2:{}},session({localFiles:{'A.LRF':'raw'}})))
  assert.deepEqual(opts('sd'),['sd1'])
  assert.deepEqual(opts('mac'),['mac','export','staged'])
  assert.deepEqual(opts('tg'),['tg'])
  assert.deepEqual(opts('unknown'),[])
  assert.equal(checkedDelivery(copy),false)
  assert.equal(checkedDelivery({...copy,details:copy.details.map(f=>({...f,receiptChecked:true}))}),true)
})

test('delivery and verification count files separately, including each LRF exactly once',()=>{
  const helpers = source.slice(source.indexOf('function stagedFor('),source.indexOf('function locationStrip('))
  const parts = source.slice(source.indexOf('function fileStatus('),source.indexOf('function livePanel('))
  const {fileComposition,dayTransfer,removalReady,dayCounts} = require('node:vm').runInNewContext(
    helpers + parts + ';({fileComposition,dayTransfer,removalReady,dayCounts})',
    {t:x=>x,language:'ru',sessionProgress:()=>null,icon:()=>''})
  const clips=Array.from({length:22},(_,i)=>({...row,id:String(i),states:{tg:'confirmed'},
    details:row.details.map(f=>({...f,remoteComplete:true,receiptChecked:true,parts:f.name.endsWith('LRF')?1:5}))}))
  const status = ()=>dayTransfer('sample',clips,dayCounts(clips,[],{}))
  assert.equal(fileComposition(clips),'22 видео + 22 LRF')
  assert.equal((status().match(/44<small>\/44/g)||[]).length,2)
  assert.equal(removalReady(clips),true)
  clips[0].details[1].receiptChecked=false
  assert.equal(removalReady(clips),false)
  assert.equal(removalReady([]),false)
  assert.match(status(),/delivery done[^]*44<small>\/44[^]*audit partial[^]*43<small>\/44/)
  clips[0].details[1].receiptChecked=true
  clips[0].conflict=true
  assert.equal(removalReady(clips),false)
})

test('only DJI file metadata leaves a Saved Messages export',()=>{
  const {parseIndex} = require('node:vm').runInNewContext(
    source.slice(source.indexOf('function parseIndex('),source.indexOf('async function readIndex('))+';({parseIndex})')
  const entry={type:"message",file_name:"CAM_20240515130101_0001_D.MP4.zip.002",
        file_size:3701234567,date:"2024-05-15T10:00:00",text:"Private",from_id:"user"}
  const user={type:"personal_chat",messages:[entry]}
  const saved={type:"saved_messages",messages:[entry,{...entry,file_name:"other.txt"}]}
  assert.equal(parseIndex(user).length,0)
  const files=JSON.parse(JSON.stringify(parseIndex({chats:{list:[user,saved]}})))
  assert.deepEqual(files,[{name:entry.file_name,size:entry.file_size,day:"2024-05-15"}])
  assert.deepEqual(JSON.parse(JSON.stringify(parseIndex({format:'dji-index-v1',files}))),files)
})

test('regular day bar counts transfer offsets separately from delivery',()=>{
  const helpers=source.slice(source.indexOf('function fileStatus('),source.indexOf('function livePanel('))
  const {dayTransfer}=require('node:vm').runInNewContext(helpers+';({dayTransfer})',
    {t:k=>k,icon:()=>'',meter:n=>'meter:'+n,amount:String,percentage:(n,total)=>100*n/total,sessionProgress:()=>null})
  const data={action:'archive',state:'waiting',meter:{days:{shoot:{total:120,at:75}}}}
  const html=dayTransfer('shoot',[{details:[{receiptChecked:true},{}]}],{tg:1,total:2},[data])
  assert.match(html,/Осталось 45/)
  assert.match(html,/62.5%/)
  assert.match(html,/meter:0.625/)
  assert.equal((html.match(/1<small>\/2/g)||[]).length,2)
})

test('a hung state response times out, mutations are never retried',async()=>{
  const requests = []
  let timer, cleared = 0
  const api = require('node:vm').runInNewContext(
    source.slice(source.indexOf('async function api('), source.indexOf('function nav(')) + ';api',
    {AbortController,token:'test',
     setTimeout(callback,ms){assert.equal(ms,15000);timer=callback;return 1},
     clearTimeout(){cleared++},
     async fetch(path,options){
       requests.push([path,options.method])
       if(path==='/state' && requests.length===1) return {ok:true,json:()=>new Promise((_,reject)=>{
         options.signal.addEventListener('abort',()=>reject(new Error('timeout')))
       })}
       if(options.method==='POST'){assert.equal(options.signal,undefined); throw Error('disconnected')}
       return {ok:true,json:async()=>({ready:true})}
     }}
  )
  const stalled=api('/state')
  await new Promise(resolve=>setImmediate(resolve))
  timer()
  await assert.rejects(stalled,/timeout/)
  assert.equal((await api('/state')).ready,true)
  await assert.rejects(api('/delete',{token:'test'}),/disconnected/)
  assert.equal(cleared,2)
  assert.deepEqual(requests,[['/state','GET'],['/state','GET'],['/delete','POST']])
})

test('a late polling error cannot obscure a newer dashboard',async()=>{
  let rejectOld
  const notice = {textContent:''}
  const reload = require('node:vm').runInNewContext(
    'let pending=0,painted="",state;'+source.slice(source.indexOf('async function reload('),
      source.indexOf('function dialog('))+';reload',
    {api:()=>rejectOld?Promise.resolve({ready:false}):new Promise((_,reject)=>{rejectOld=reject}),
     $:()=>notice,t:key=>key,render:()=>{}}
  )
  const old=reload()
  await reload()
  rejectOld(Error('late'))
  await old
  assert.equal(notice.textContent,'')
})

test('a late removal plan cannot replace a different selection or reopen a closed dialog',async()=>{
  const responses=[], shown=[]
  const modal={open:true,querySelector:()=>footer}
  let footer={isConnected:true}
  const requestReview=require('node:vm').runInNewContext(
    source.slice(source.indexOf('let plan, reviewId'), source.indexOf('function review()'))+
      ';function review(){shown.push(plan.day)};requestReview',
    {modal,shown,api:()=>new Promise((resolve,reject)=>responses.push({resolve,reject}))})
  const old=requestReview('/plan',{},'old')
  const next=requestReview('/plan',{},'new')
  responses[1].resolve({})
  await next
  responses[0].resolve({})
  await old
  const closed=requestReview('/plan',{},'closed')
  modal.open=false
  responses[2].resolve({})
  await closed
  modal.open=true
  const changed=requestReview('/desktop-removal',{},'changed')
  footer.isConnected=false
  footer={isConnected:true}
  responses[3].reject(Error('expired'))
  await changed
  assert.deepEqual(shown,['new'])
})
