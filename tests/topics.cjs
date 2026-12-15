const assert=require('node:assert/strict')
const vm=require('node:vm')
const html=require('node:fs').readFileSync('docs/index.html','utf8')
const data=name=>JSON.parse(html.match(new RegExp('^const '+name+'=(.*);$','m'))[1])
const select=()=>Object.assign([{}],{value:'',add(item){this.push(item)}})
const menus={tag:select(),kind:select()}
const ctx={dirs:[],view:2,$:id=>menus[id],Option:class{constructor(label,value){Object.assign(this,{label,value})}}}
vm.runInNewContext(html.slice(html.indexOf('const topics='),html.indexOf('function citationDays('))+
 html.slice(html.indexOf('const coreIds='),html.indexOf('function defaultSort(')),ctx)
function check(rows){
 ctx.topicOptions(rows)
 const options=menus.tag.slice(1)
 assert.equal(new Set(options.map(o=>o.value)).size,13)
 assert.equal(options.length,13)
 let total=0
 for(const {label,value} of options){
  menus.tag.value=value
  const count=rows.filter(ctx.matchesTopic).length
  assert.equal(label,value+' ('+count+')')
  assert.equal(count,rows.filter(p=>p.subtopic===value).length)
  total+=count
 }
 assert.equal(total,rows.length)
 menus.tag.value=''
}
const past=data('pastPapers')
check(past)
check(data('papers'))
const year=past.filter(p=>p.date.startsWith('2023'))
menus.kind.value='Nature'
ctx.updateSources(year,year)
const journal=year.filter(ctx.matchesSource)
assert.equal(journal.length,9)
check(journal)
menus.tag.value=journal[0].subtopic
ctx.topicOptions(journal)
assert.equal(menus.tag.value,journal[0].subtopic)
ctx.updateSources(year,year.filter(ctx.matchesTopic))
assert.equal(menus.kind.find(o=>o.value==='Nature').label,'Nature ('+journal.filter(ctx.matchesTopic).length+')')
