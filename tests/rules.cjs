const {initializeTestEnvironment,assertSucceeds,assertFails}=require('@firebase/rules-unit-testing')
const {doc,setDoc,getDoc,deleteDoc,getDocs,collection}=require('firebase/firestore')
const fs=require('node:fs')
async function test(){
  const env=await initializeTestEnvironment({projectId:'demo-sutra',firestore:{rules:fs.readFileSync('firestore.rules','utf8')}})
  try{
    const user=(uid,provider='google.com')=>env.authenticatedContext(uid,{firebase:{sign_in_provider:provider,identities:{}}}).firestore()
    const alice=user('alice'), bob=user('bob'), guest=env.unauthenticatedContext().firestore()
    const path='users/alice/papers/doi%3A10.1000%2Fdemo'
    const item=doc(alice,path)
    await assertSucceeds(setDoc(item,{saved:true,liked:false,note:'test'}))
    await assertSucceeds(setDoc(item,{liked:true},{merge:true}))
    await assertSucceeds(getDocs(collection(alice,'users/alice/papers')))
    await assertFails(setDoc(item,{liked:'yes'}))
    await assertFails(setDoc(item,{other:1}))
    for(const db of [bob,guest,user('alice','anonymous')]){
      await assertFails(getDoc(doc(db,path)))
      await assertFails(getDocs(collection(db,'users/alice/papers')))
      await assertFails(setDoc(doc(db,path),{saved:false}))
      await assertFails(deleteDoc(doc(db,path)))
    }
    await assertSucceeds(deleteDoc(item))
  }finally{await env.cleanup()}
}
test().catch(e=>{console.error(e);process.exitCode=1})
