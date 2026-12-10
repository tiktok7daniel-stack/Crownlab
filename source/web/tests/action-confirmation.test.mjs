import { test } from "node:test"
import assert from "node:assert/strict"
import { requireOk, requireDeckActivation, copyConfirmed } from "../src/lib/action-confirmation.ts"

test("only explicit positive backend acknowledgement is accepted", () => {
  for (const value of [undefined, null, [], {}, {ok:false}, {ok:"true"}, {ok:true,error:"failed"}]) {
    assert.throws(() => requireOk(value))
  }
  assert.doesNotThrow(() => requireOk({ok:true}))
})
test("deck activation requires deck_set, not merely model_set or a successful envelope", () => {
  assert.throws(() => requireDeckActivation({model_set:true,deck_set:false,note:"not compatible"}), /not compatible/)
  assert.throws(() => requireDeckActivation({ok:true}))
  assert.throws(() => requireDeckActivation({deck_set:true,error:"failure"}), /failure/)
  assert.doesNotThrow(() => requireDeckActivation({deck_set:true,model_set:false}))
})
test("clipboard unavailable or missing link is rejected", async () => {
  await assert.rejects(copyConfirmed("link",undefined,false), /Clipboard/)
  await assert.rejects(copyConfirmed(null,async()=>{},false), /No deck link/)
})
test("clipboard promise must resolve; native copy requires true acknowledgement", async () => {
  await assert.rejects(copyConfirmed("link",async()=>{throw new Error("denied")},false), /denied/)
  await assert.rejects(copyConfirmed("link",async()=>({ok:false}),true), /not confirmed/)
  await assert.rejects(copyConfirmed("link",async()=>undefined,true), /not confirmed/)
  let copied=""
  await copyConfirmed("link",async text=>{copied=text},false)
  assert.equal(copied,"link")
  await copyConfirmed("link",async()=>({ok:true}),true)
})
