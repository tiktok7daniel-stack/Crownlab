import assert from "node:assert/strict"
import test from "node:test"
const delay=ms=>new Promise(r=>setTimeout(r,ms))
test("100 concurrent bridge calls resolve to their own IDs after reordered replies",async()=>{
  const signal=()=>({connect(fn){this.fn=fn}})
  const answered=signal(),pushed=signal(),requests=[]
  globalThis.window={qt:{webChannelTransport:{}},QWebChannel:function(_,cb){cb({objects:{cf:{answered,pushed,request(id,name,args){requests.push({id,args:JSON.parse(args)})}}}})}}
  const {call}=await import("../../web/src/lib/bridge.ts?phase3")
  const promises=Array.from({length:100},(_,i)=>call("fixture",i))
  await delay(0)
  assert.equal(requests.length,100)
  assert.equal(new Set(requests.map(r=>r.id)).size,100)
  for(const r of requests.reverse()) {
    answered.fn(r.id,JSON.stringify({data:r.args[0]}))
    answered.fn(r.id,'{"data":"duplicate"}')
  }
  assert.deepEqual(await Promise.all(promises),Array.from({length:100},(_,i)=>i))
  const next=call("fixture",101);await delay(0)
  answered.fn(requests.at(-1).id,'{"data":101}')
  assert.equal(await next,101)
})
