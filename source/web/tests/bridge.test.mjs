import assert from "node:assert/strict"
import test from "node:test"
const nativeTimer = globalThis.setTimeout
const nativeClear = globalThis.clearTimeout
const pause = ms => new Promise(resolve => nativeTimer(resolve, ms))
const signal = () => ({ connect(fn) { this.fn = fn } })
const fresh = async (window, suffix) => {
  globalThis.window = window
  return import("../src/lib/bridge.ts?" + suffix)
}
function transport() {
  const answered = signal(), pushed = signal(), windowSignal = signal(), requests = []
  const cf = { answered, pushed, window: windowSignal, request(id, name, args) { requests.push({id,name,args}) } }
  const window = { qt: { webChannelTransport: {} }, QWebChannel: function (_, cb) { cb({objects:{cf}}) } }
  return { window, cf, requests, answered, pushed, windowSignal }
}
const accelerated = async fn => {
  const timers = new Set()
  globalThis.setTimeout = (cb, ms, ...args) => {
    const id = nativeTimer(() => { timers.delete(id); cb(...args) }, Math.min(ms, 35))
    timers.add(id)
    return id
  }
  globalThis.clearTimeout = id => { timers.delete(id); nativeClear(id) }
  try { await fn(timers) } finally {
    for (const id of timers) nativeClear(id)
    globalThis.setTimeout = nativeTimer; globalThis.clearTimeout = nativeClear
  }
}

test("QA-001/002 normal, invalid and duplicate Qt replies settle exactly once", async () => {
  const t = transport()
  const b = await fresh(t.window, "valid")
  const good = b.call("info")
  await pause(0)
  t.answered.fn(t.requests.at(-1).id, '{"data":{"version":"fixture"}}')
  assert.deepEqual(await good,{version:"fixture"})
  for (const invalid of ["{","null","[]","{}",'{"error":5}']) {
    const p = b.call("info")
    const rejected = assert.rejects(p,/Invalid bridge response/)
    await pause(0)
    const id = t.requests.at(-1).id
    assert.doesNotThrow(() => t.answered.fn(id,invalid))
    await rejected
    assert.doesNotThrow(() => t.answered.fn(id,'{"data":"late"}'))
  }
  const err = b.call("info"); const rejected = assert.rejects(err,/Backend error/)
  await pause(0); t.answered.fn(t.requests.at(-1).id,'{"error":"Backend error"}')
  await rejected
})

test("QA-001 request timeout removes timer and ignores a late reply; next request works", async () => {
  const t = transport()
  const b = await fresh(t.window,"timeout")
  await accelerated(async timers => {
    await assert.rejects(b.call("info"),/timed out/)
    const expired = t.requests.at(-1).id
    assert.equal(timers.size,0)
    const next = b.call("info")
    await pause(0)
    t.answered.fn(expired,'{"data":"old"}')
    t.answered.fn(t.requests.at(-1).id,'{"data":"new"}')
    assert.equal(await next,"new")
    assert.equal(timers.size,0)
    assert.equal(t.requests.length,2)
  })
})

test("QA-001 connection timeout permits new handshake; obsolete callback ignored", async () => {
  const t = transport()
  let old
  const w = {...t.window,QWebChannel:function(_,cb){old=cb}}
  const b = await fresh(w,"connect")
  await accelerated(async timers => {
    await assert.rejects(b.call("info"),/connection timed out/)
    assert.equal(timers.size,0)
    w.QWebChannel=t.window.QWebChannel
    const next=b.call("info")
    await pause(0)
    const invalid=transport()
    old({objects:{cf:invalid.cf}})
    t.answered.fn(t.requests.at(-1).id,'{"data":"recovered"}')
    assert.equal(await next,"recovered")
    assert.equal(invalid.requests.length,0)
    assert.equal(timers.size,0)
  })
})

test("QA-001 synchronous dispatch error cleans up pending timer", async () => {
  const t=transport(); const b=await fresh(t.window,"dispatch")
  t.cf.request=()=>{throw new Error("transport failed")}
  await accelerated(async timers => {
    await assert.rejects(b.call("info"),/transport failed/)
    assert.equal(timers.size,0)
  })
})

test("QA-002 malformed push does not escape callback and valid push still arrives",async()=>{
  const t=transport(); const b=await fresh(t.window,"push")
  const received=[]; const off=b.onState(v=>received.push(v))
  const p=b.call("info"); await pause(0)
  t.answered.fn(t.requests.at(-1).id,'{"data":null}'); await p
  assert.doesNotThrow(()=>t.pushed.fn("{"))
  assert.doesNotThrow(()=>t.pushed.fn("null"))
  t.pushed.fn('{"t":1}')
  off(); t.pushed.fn('{"t":2}')
  assert.deepEqual(received,[{t:1}])
})

test("browser bridge HTTP, malformed response, and abort timeout are rejected",async()=>{
  const b=await fresh({},"browser")
  const original=globalThis.fetch
  try {
    globalThis.fetch=async()=>new Response('{"data":false}')
    assert.equal(await b.call("info"),false)
    globalThis.fetch=async()=>new Response('{"data":1}',{status:500})
    await assert.rejects(b.call("info"),/HTTP error 500/)
    globalThis.fetch=async()=>new Response("{")
    await assert.rejects(b.call("info"),/Invalid bridge response/)
    globalThis.fetch=async()=>new Response('{"error":"needs the app","app":false}')
    await assert.rejects(b.call("info"),e=>e.needsApp===true)
    let signal
    globalThis.fetch=(_,opts)=>{signal=opts.signal;return new Promise(()=>{})}
    await accelerated(async timers=>{
      await assert.rejects(b.call("info"),/timed out/)
      assert.equal(signal.aborted,true)
      assert.equal(timers.size,0)
    })
  } finally { globalThis.fetch=original }
})
