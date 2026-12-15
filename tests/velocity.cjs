const assert=require('node:assert/strict')
const fs=require('node:fs')
const vm=require('node:vm')
const html=fs.readFileSync('docs/index.html','utf8')
const ctx={}
vm.runInNewContext(html.slice(html.indexOf('function citationDays('),html.indexOf('function rank(p)')),ctx)
const rate=ctx.citationVelocity
const paper={date:'2026-12-11',citedOn:'2026-12-15',citations:9}
assert.equal(rate(paper).toFixed(2),'9.00')
assert.match(ctx.citationLabel(paper,true),/9 citations in 4 days/)
assert.equal(rate({...paper,citations:0}),0)
assert.equal(rate({date:paper.date}),null)
assert.equal(rate({...paper,date:paper.citedOn,citations:1}),1)
assert.equal(rate({...paper,date:'2026-11-15'}),9)
assert.equal(rate({...paper,date:'2026-11-14'}),9/(31/30.436875))
assert.equal(rate({...paper,date:'2026-12-16'}),null)
const rows=['papers','journals2025'].flatMap(name=>JSON.parse(html.match(new RegExp('^const '+name+'=(.*);$','m'))[1]))
for(const p of rows){
 if(p.citations==null){assert.equal(rate(p),null);continue}
 const days=Math.max(30.436875,(new Date(p.citedOn)-new Date(p.date))/86400000)
 assert(Math.abs(rate(p)-p.citations*365.2425/(12*days))<1e-9)
}
console.log('Verified',rows.length,'paper rates')
