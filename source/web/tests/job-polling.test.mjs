import assert from "node:assert/strict"
import test from "node:test"
import { JobPolling } from "../src/lib/job-polling.ts"

const view = (id, seq, status = "running", events = []) => ({ id, seq, status, events })
const deferred = () => { let resolve, reject; const promise = new Promise((a,b) => { resolve=a; reject=b }); return { promise, resolve, reject } }

test("QA-007 slow requests never overlap, including force refresh", async () => {
  const p = new JobPolling()
  await p.start(async () => view("j1", 0))
  const slow = deferred()
  let calls = 0
  const request = (id,since) => { calls++; assert.equal(id,"j1"); assert.equal(since,0); return slow.promise }
  const first = p.poll(request)
  await Promise.all([p.poll(request), p.poll(request, true), p.poll(request)])
  assert.equal(calls,1)
  slow.resolve(view("j1",2,"running",[{seq:1},{seq:2}]))
  await first
  assert.equal(p.getSnapshot().job.seq,2)
  await p.poll(async (id,since) => { assert.equal(since,2); return view(id,3,"running",[{seq:2},{seq:3}]) })
  assert.deepEqual(p.getSnapshot().log.map(e=>e.seq),[1,2,3])
})

test("QA-007 old job success cannot overwrite new job; next poll waits for old one", async () => {
  const p = new JobPolling()
  await p.start(async () => view("old",0))
  const slow = deferred()
  const pending = p.poll(() => slow.promise)
  await p.start(async () => view("new",1,"running",[{seq:1}]))
  let calls = 0
  await p.poll(async () => { calls++; return view("new",2) })
  assert.equal(calls,0)
  slow.resolve(view("old",100,"finished",[{seq:100}]))
  await pending
  assert.equal(p.getSnapshot().job.id,"new")
  assert.deepEqual(p.getSnapshot().log,[{seq:1}])
  await p.poll(async (id,since) => { assert.equal(id,"new"); assert.equal(since,1); return view(id,2) })
  assert.equal(p.getSnapshot().job.seq,2)
})

test("QA-007 old job error is ignored after replacement", async () => {
  const p = new JobPolling()
  await p.start(async () => view("old",0))
  const slow = deferred()
  const pending = p.poll(() => slow.promise)
  await p.start(async () => view("new",0))
  slow.reject(new Error("old error"))
  await pending
  assert.equal(p.getSnapshot().job.id,"new")
  assert.equal(p.getSnapshot().error,null)
})

test("QA-007 wrong identity, malformed events and lower sequence are rejected", async () => {
  const p = new JobPolling()
  await p.start(async () => view("j1",5))
  await p.poll(async () => view("j2",9))
  assert.match(p.getSnapshot().error.message,/mismatched/)
  await p.poll(async () => view("j1",9,"running",[{seq:10}]))
  assert.match(p.getSnapshot().error.message,/Invalid/)
  await p.poll(async () => view("j1",3))
  assert.equal(p.getSnapshot().job.seq,5)
  await p.poll(async () => view("j1",6))
  assert.equal(p.getSnapshot().error,null)
  assert.equal(p.getSnapshot().job.seq,6)
})

test("QA-007 terminal status does not regress; remount keeps snapshot and subscriptions clean up", async () => {
  const p = new JobPolling()
  let updates = 0
  const off = p.subscribe(() => updates++)
  await p.start(async () => view("j1",1))
  await p.poll(async () => view("j1",2,"finished"))
  off()
  await p.poll(async () => { throw new Error("terminal job must not poll") })
  await p.poll(async () => view("j1",2), true)
  assert.equal(p.getSnapshot().job.status,"finished")
  assert.equal(updates,3)
})

test("duplicate start does not create another job and failed start preserves previous job", async () => {
  const p = new JobPolling()
  await p.start(async () => view("j1",1))
  const slow = deferred()
  const pending = p.start(() => slow.promise)
  assert.equal(await p.start(async () => { throw new Error("duplicate request") }),null)
  slow.reject(new Error("start failed"))
  assert.equal(await pending,null)
  assert.equal(p.getSnapshot().job.id,"j1")
  assert.match(p.getSnapshot().error.message,/start failed/)
  await p.poll(async () => view("j1",2))
  assert.equal(p.getSnapshot().job.seq,2)
  assert.equal(p.getSnapshot().error,null)
})
