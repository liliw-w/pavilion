// No account state leaves the browser. Embeddings contain public paper text only.
function recommender(index, papers, classics, repaint) {
  const id=p=>String(p.i??'doi:'+p.doi)
  const url=p=>p.url||'https://doi.org/'+p.doi
  const work=p=>url(p).toLowerCase().replace(/^https?:\/\/(dx\.)?doi.org\//,'')
  const eligible=p=>!p.blocked&&!p.retired&&p.eligible!==false
  const library=[...papers,...classics].filter(eligible)
  const vectors=new Map(), scores=new Map(), related=new Map()
  let loading, failed=false, current={}
  async function load(){
    if(loading)return loading
    failed=false
    loading=(async()=>{
      const response=await fetch('embeddings.bin?v='+index.version)
      if(!response.ok)throw Error('No embeddings')
      const bytes=new Int8Array(await response.arrayBuffer())
      if(bytes.length!==index.ids.length*768)throw Error('Incomplete embeddings')
      const digest=new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))
      if(Array.from(digest.slice(0,8),x=>x.toString(16).padStart(2,'0')).join('')!==index.version)throw Error('Embedding version mismatch')
      index.ids.forEach((key,i)=>{
        const v=bytes.slice(i*768,i*768+768)
        vectors.set(key,{v,n:Math.sqrt(dot(v,v))})
      })
      learn(current)
    })().catch(err=>{console.warn(err);failed=true;loading=null}).finally(repaint)
    return loading
  }
  function dot(a,b){
    let sum=0
    for(let i=0;i<a.length;i++)sum+=a[i]*b[i]
    return sum
  }
  function profile(rows){
    const mean=new Float64Array(768),ids=new Set()
    for(const p of rows){
      const {v,n}=vectors.get(id(p))
      ids.add(id(p))
      for(let j=0;j<v.length;j++)mean[j]+=v[j]/n
    }
    const norm2=dot(mean,mean)
    return (key,x)=>{
      const self=ids.has(key)?1:0
      if(rows.length===self)return null
      const projection=dot(mean,x.v)/x.n
      return Math.max(0,Math.min(1,(projection-self)/Math.sqrt(Math.max(1e-9,norm2+self-2*self*projection))))
    }
  }
  function learn(state){
    current=state
    scores.clear()
    const likes=papers.filter(p=>eligible(p)&&state[p.i]?.liked)
    const saves=papers.filter(p=>eligible(p)&&state[p.i]?.saved)
    if(!likes.length&&!saves.length)return
    if(!vectors.size){load();return}
    const liked=profile(likes), saved=profile(saves)
    const counts=new Map()
    for(const p of likes)counts.set(p.subtopic,(counts.get(p.subtopic)||0)+1)
    for(const p of papers){
      const key=id(p), x=vectors.get(key), self=state[key]?.liked?1:0
      const l=liked(key,x),s=saved(key,x)
      const affinity=likes.length>self?((counts.get(p.subtopic)||0)-self)/(likes.length-self):null
      const base=p.priority/100
      scores.set(key,40*base+40*(l??base)+10*(affinity??base)+10*(s??base))
    }
  }
  function similar(p){
    if(!vectors.size){if(!failed)load();return null}
    const key=id(p)
    if(!related.has(key)){
      const x=vectors.get(key), seen=new Set([work(p)])
      const ranked=library.map(q=>{
        const y=vectors.get(id(q))
        return [q,dot(x.v,y.v)/(x.n*y.n)]
      }).sort((a,b)=>b[1]-a[1])
      const result=[]
      for(const [q] of ranked){
        if(seen.has(work(q)))continue
        seen.add(work(q));result.push(q)
        if(result.length===5)break
      }
      related.set(key,result)
    }
    return related.get(key)
  }
  function panel(p){
    if(!eligible(p))return ''
    return '<details class="similar"><summary>Similar papers</summary><div></div></details>'
  }
  function show(el,p){
    const rows=similar(p)
    el.innerHTML=rows?rows.map(q=>'<p><a href="'+esc(url(q))+'" target="_blank" rel="noopener noreferrer">'+esc(q.t||q.title)+' ↗</a> <span class="hint">'+esc(q.venue)+' · '+esc(q.date.slice(0,4))+'</span></p>').join(''):
      failed?'Unable to load similar papers. Reopen to retry.':'Finding similar papers…'
  }
  return {learn,similar,panel,score:p=>scores.get(id(p))??p.priority,
    expand(el,key){
      const p=library.find(q=>id(q)===key)
      if(!p)return
      if(failed)load()
      show(el,p)
      if(!vectors.size)loading.then(()=>{if(el.isConnected)show(el,p)})
    }}
}
