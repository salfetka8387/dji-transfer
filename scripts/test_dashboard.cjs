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
