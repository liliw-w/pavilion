import {initializeApp} from 'https://www.gstatic.com/firebasejs/11.10.0/firebase-app.js'
import {getAuth, onAuthStateChanged, signInWithPopup, GoogleAuthProvider, signOut} from 'https://www.gstatic.com/firebasejs/11.10.0/firebase-auth.js'
import {getFirestore, collection, doc, setDoc, onSnapshot, runTransaction} from 'https://www.gstatic.com/firebasejs/11.10.0/firebase-firestore.js'

// Public web client identifiers. Access is controlled by firestore.rules.
const app=initializeApp({
  apiKey:'AIzaSyB-YHuuI1sew2TPAXFqXEqBtQZmYbgp5Wo',
  authDomain:'the-sutra-pavilion.firebaseapp.com',
  projectId:'the-sutra-pavilion',
  appId:'1:209781097406:web:b722889a88e8de40692fef'
})
const auth=getAuth(app), db=getFirestore(app)
const login=$('login'), panel=$('profile'), merge=$('importLocal')
const aliases=new Map()
for(const p of allPapers)for(const n of p.merged||[])aliases.set(String(n),String(p.i))
function combine(a={},b={}){
  return {saved:!!(a.saved||b.saved),liked:!!(a.liked||b.liked),
    note:[...new Set([a.note,b.note].filter(Boolean))].join('\n')}
}
const useful=r=>r&&(r.saved||r.liked||r.note)
function records(){
  try{return JSON.parse(localStorage.getItem(key)||'{}')||{}}catch{return {}}
}
function stats(){
  const rows=Object.values(state)
  $('stats').textContent=['saved','liked','note'].map(k=>rows.filter(x=>x[k]).length+' '+(k==='note'?'notes':k)).join(' · ')
}
function repaint(reset=false){
  if(reset){open.clear();notes.clear();$('feedback').hidden=true;undoID=null}
  stats()
  learn()
  if(!reset&&document.activeElement?.tagName==='TEXTAREA'){
    document.activeElement.onblur=()=>setTimeout(()=>{if(document.activeElement?.tagName!=='TEXTAREA')render()},0)
  }else render()
}

let current=null
function status(s){
  if(s!==current)return
  const busy=s.edits.size||s.merging
  const text=s.error?'Sync failed. Retry before leaving.':!navigator.onLine?'Offline · Keep this tab open':busy?'Saving…':!s.ready?'Connecting…':'Synced'
  $('syncStatus').textContent=text
  login.title='Account · '+text
  login.classList.toggle('warn',!!s.error||!navigator.onLine)
  $('retrySync').hidden=!s.error
  merge.disabled=!s.ready||!!busy||s.error
  $('logout').disabled=!!busy
}
const ref=(s,id)=>doc(s.col,encodeURIComponent(id))
function send(s,k,edit){
  if(current!==s||s.edits.get(k)!==edit||edit.sending)return
  edit.sending=true
  setDoc(ref(s,edit.id),{[edit.field]:edit.value},{merge:true}).then(()=>{
    if(s.edits.get(k)===edit)s.edits.delete(k)
    status(s)
  }).catch(()=>{
    edit.sending=false
    if(s.edits.get(k)===edit)s.error=true
    status(s)
  })
}
function editField(s,id,field){
  const k=id+'|'+field
  clearTimeout(s.edits.get(k)?.timer)
  const edit={id,field,value:state[id][field]}
  s.edits.set(k,edit)
  stats()
  status(s)
  if(field==='note')edit.timer=setTimeout(()=>send(s,k,edit),500)
  else send(s,k,edit)
}
async function transfer(s,source,id,old){
  await runTransaction(db,async t=>{
    const target=ref(s,id)
    const extra=old?(await t.get(ref(s,old))).data():source
    if(!useful(extra))return
    const before=(await t.get(target)).data()||{}
    const joined=combine(before,extra)
    if(before.note?.split('\n').includes(extra.note)||before.note?.endsWith('\n'+extra.note))joined.note=before.note
    if(current!==s)throw Error('Account changed')
    t.set(target,joined)
    if(old)t.delete(ref(s,old))
  })
}
function listen(s){
  s.stop?.()
  s.stop=onSnapshot(s.col,{includeMetadataChanges:true},snap=>{
    if(s!==current)return
    const next=Object.create(null)
    for(const row of snap.docs){
      let id
      try{id=decodeURIComponent(row.id)}catch{continue}
      if(!/^(?:-?\d+|doi:.+)$/.test(id))continue
      const dest=aliases.get(id)||id
      next[dest]=combine(next[dest],row.data())
      if(dest!==id&&!snap.metadata.fromCache&&!s.migrating.has(id)&&useful(row.data())){
        s.migrating.add(id)
        transfer(s,null,dest,id).catch(()=>{s.error=true;s.migrating.delete(id);status(s)})
      }
    }
    for(const e of s.edits.values())(next[e.id]??={})[e.field]=e.value
    if(!snap.metadata.fromCache)s.ready=true
    if(JSON.stringify(next)!==JSON.stringify(state)){state=next;repaint()}
    status(s)
  },()=>{s.error=true;status(s)})
}
onAuthStateChanged(auth,user=>{
  current?.stop?.()
  current=null
  syncEdit=null
  panel.hidden=true
  login.hidden=false
  login.classList.remove('warn')
  $('person').textContent=user?.email||''
  $('syncStatus').textContent=''
  login.textContent=user?'Account':'Sign in'
  login.title=user?'Account':'Sign in with Google'
  login.setAttribute('aria-label',login.title)
  if(!user){state=records();repaint(true);return}
  if(user.photoURL?.startsWith('https://')){
    const img=new Image()
    img.alt='Account'
    img.referrerPolicy='no-referrer'
    img.src=user.photoURL
    img.onerror=()=>img.replaceWith('Account')
    login.replaceChildren(img)
  }
  const s=current={col:collection(db,'users',user.uid,'papers'),edits:new Map(),migrating:new Set()}
  state=Object.create(null)
  syncEdit=(id,field)=>editField(s,id,field)
  merge.hidden=!Object.values(records()).some(useful)
  panel.hidden=merge.hidden
  repaint(true)
  status(s)
  listen(s)
})
login.onclick=async()=>{
  if(current){panel.hidden=!panel.hidden;return}
  login.disabled=true
  try{await signInWithPopup(auth,new GoogleAuthProvider())}
  catch(e){if(!['auth/popup-closed-by-user','auth/cancelled-popup-request'].includes(e.code))alert('Google sign-in failed. Check pop-ups and your connection. '+(e.code||''))}
  finally{login.disabled=false}
}
merge.onclick=async()=>{
  const s=current
  if(!s||!confirm('Move browser bookmarks, likes and notes to '+auth.currentUser.email+'? Existing account records will be kept. Imported records will no longer appear when signed out.'))return
  const local=records()
  s.merging=true
  status(s)
  try{
    for(const [id,row] of Object.entries(local)){
      if(current!==s)return
      if(useful(row))await transfer(s,row,aliases.get(id)||id)
    }
    const left=records()
    for(const id of Object.keys(local))if(JSON.stringify(left[id])===JSON.stringify(local[id]))delete left[id]
    localStorage.setItem(key,JSON.stringify(left))
    if(current===s)merge.hidden=!Object.values(left).some(useful)
  }catch{alert('Import incomplete. Your browser records are still available. Please retry.')}
  finally{s.merging=false;status(s)}
}
$('retrySync').onclick=()=>{
  const s=current
  s.error=false
  listen(s)
  for(const [k,e] of s.edits)send(s,k,e)
  status(s)
}
$('logout').onclick=()=>signOut(auth).catch(()=>alert('Could not sign out. Please try again.'))
document.addEventListener('click',e=>{if(!e.target.closest('.account'))panel.hidden=true})
document.addEventListener('keydown',e=>{if(e.key==='Escape')panel.hidden=true})
for(const type of ['online','offline'])window.addEventListener(type,()=>{if(current)status(current)})
window.addEventListener('beforeunload',e=>{
  if(current?.edits.size||current?.merging){e.preventDefault();e.returnValue=true}
})
