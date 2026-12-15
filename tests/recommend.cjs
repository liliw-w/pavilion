const fs=require('node:fs'),assert=require('node:assert/strict'),vm=require('node:vm')
const crypto=require('node:crypto')
const html=fs.readFileSync('docs/index.html','utf8')
const get=k=>JSON.parse(html.match(new RegExp('^const '+k+'=(.*);$','m'))[1])
const papers=get('papers').concat(get('pastPapers')), classics=get('foundations'),index=get('embeddingIndex')
const bytes=fs.readFileSync('docs/embeddings.bin')
assert.equal(index.ids.length,papers.length+classics.length)
assert.equal(new Set(index.ids).size,index.ids.length)
assert.equal(crypto.createHash('sha256').update(bytes).digest('hex').slice(0,16),index.version)
assert.equal(bytes.length,index.ids.length*768)
const ctx={crypto:crypto.webcrypto,console,fetch:async()=>({ok:true,arrayBuffer:async()=>bytes})}
vm.runInNewContext(fs.readFileSync('docs/recommend.js','utf8'),ctx)
vm.runInNewContext(html.slice(html.indexOf('function citationDays('),html.indexOf('function subset(p,t)')),ctx)
assert.equal(ctx.trend({history:[[100,3]]}),null)
assert.equal(ctx.trend({history:[[1,1],[8,3],[98,6]]}).delta,3)
assert.equal(ctx.trend({history:[[7,5],[14,4]]}).delta,-1)
assert.equal(ctx.trend({history:[[7,0],[14,0]]}).rate,0)
async function test(){
 let done
 const loaded=new Promise(resolve=>done=resolve)
 const engine=ctx.recommender(index,papers,classics,done)
 const first=papers.find(p=>!p.blocked)
 assert.equal(engine.score(first),first.priority)
 engine.learn({[first.i]:{liked:true}})
 await loaded
 assert(Math.abs(engine.score(first)-first.priority)<1e-8)
 assert(papers.every(p=>Number.isFinite(engine.score(p))))
 const similar=engine.similar(first)
 assert.equal(similar.length,5)
 assert(!similar.some(p=>p.blocked||p.url===first.url||p.retired))
 const next=similar.find(p=>p.i)
 if(next)assert.notEqual(engine.score(next),next.priority)
 const classic=classics.find(p=>!p.retired)
 assert(!engine.similar(classic).some(p=>p.url?.endsWith(classic.doi)))
 engine.learn({['doi:'+classic.doi]:{liked:true}})
 assert.equal(engine.score(first),first.priority)
 engine.learn({[first.i]:{saved:true}})
 assert(papers.some(p=>engine.score(p)!==p.priority))
 engine.learn({})
 assert(papers.every(p=>engine.score(p)===p.priority))
 console.log('Verified SPECTER2 ranking, related works, trend windows and profile reset')
}
test().catch(e=>{console.error(e);process.exitCode=1})

assert(!html.includes('<option value="trending">'))
ctx.Option=class{constructor(label,value){this.label=label;this.value=value}}
for(const fallback of ['personal','velocity','rank']){
 const menu={value:fallback,querySelector(key){
   return key.includes('velocity')?{index:2}:this.option
 },add(item,index){
   assert.equal(index,3)
   assert.equal(item.value,'trending')
   assert(!this.option)
   this.option=item
   item.remove=()=>delete this.option
 }}
 const ready=[{history:[[1,0],[8,0]]}]
 ctx.syncTrending(menu,[{history:[[1,0],[7,1]]}],fallback)
 assert(!menu.option)
 assert.equal(ctx.syncTrending(menu,ready,fallback),fallback)
 assert(menu.option)
 menu.value='trending'
 assert.equal(ctx.syncTrending(menu,ready,fallback),'trending')
 assert.equal(ctx.syncTrending(menu,[],fallback),fallback)
 assert(!menu.option)
}
