// Exercise the account lifecycle with separate browser and server stores.
const vm=require('node:vm'), fs=require('node:fs'), assert=require('node:assert/strict')
const buttons={}, $=id=>buttons[id]??={classList:{toggle(){},remove(){}},setAttribute(){}}
let local={'4':{liked:true,note:'guest'}}, auth={}, who, listen, late
const cloud={'a/4':{saved:true,note:'existing'}}
function snapshot(uid){
  return {metadata:{fromCache:false},docs:Object.entries(cloud).filter(([k])=>k.startsWith(uid+'/')).map(([k,v])=>({id:k.slice(2),data:()=>v}))}
}
const app={$,auth:undefined,initializeApp(){},getAuth:()=>auth,getFirestore(){},onAuthStateChanged(_,cb){who=cb},
  collection:(_,users,id)=>id, doc:(uid,id)=>uid+'/'+id,
  onSnapshot(uid,opt,cb){listen=()=>cb(snapshot(uid));listen();return ()=>{}},
  async runTransaction(_,fn){await fn({get:k=>({data:()=>cloud[k]}),set:(k,v)=>cloud[k]=v});listen()},
  async setDoc(k,v){cloud[k]={...cloud[k],...v};listen()},
  navigator:{onLine:true},localStorage:{getItem:()=>JSON.stringify(local),setItem:(_,v)=>local=JSON.parse(v)},key:'test',
  allPapers:[],open:new Set(),notes:new Set(),state:{},syncEdit:null,undoID:null,
  render(){},learn(){},document:{addEventListener(){}},window:{addEventListener(){}},confirm:()=>true,alert:assert.fail,setTimeout,clearTimeout}
vm.runInNewContext(fs.readFileSync('docs/account.js','utf8').replace(/^import .*$/gm,''),app)
async function test(){
  who(null)
  assert(app.state[4].liked)
  who(auth.currentUser={uid:'a',email:'a@example.com'})
  assert(!app.state[4].liked)
  await $('importLocal').onclick()
  assert.equal(cloud['a/4'].note,'existing\nguest')
  assert(cloud['a/4'].saved&&cloud['a/4'].liked)
  assert.deepEqual(local,{})
  app.state[4].liked=false
  app.syncEdit('4','liked')
  assert(!cloud['a/4'].liked&&cloud['a/4'].saved)
  app.state[4].note='draft'
  app.syncEdit('4','note')
  await new Promise(done=>setTimeout(done,600))
  assert.equal(cloud['a/4'].note,'draft')
  late=listen
  who(null)
  assert(!app.state[4])
  who(auth.currentUser={uid:'b',email:'b@example.com'})
  late()
  assert(!app.state[4])
  app.state['doi:10.1000/demo']={saved:true}
  app.syncEdit('doi:10.1000/demo','saved')
  assert(cloud['b/doi%3A10.1000%2Fdemo'].saved)
  who(auth.currentUser={uid:'a',email:'a@example.com'})
  assert.equal(app.state[4].note,'draft')
  assert(!app.state['doi:10.1000/demo'])
}
test().catch(e=>{console.error(e);process.exitCode=1})
