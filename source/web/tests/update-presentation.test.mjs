import { test } from "node:test"
import assert from "node:assert/strict"
import { remoteUpdateLabel, updateConfirmation } from "../src/lib/update-presentation.ts"

test("failed checks never appear current or ready", () => {
  assert.equal(remoteUpdateLabel(null,true),"Retry updates")
  assert.equal(remoteUpdateLabel({check_state:"unavailable",remote_available:true,auto_apply:true,new_version:"v8.2.2.29"}),"Retry updates")
  assert.equal(remoteUpdateLabel({check_state:"current"}),"Up to date")
  assert.equal(remoteUpdateLabel(null),"Check updates")
})
test("unsigned and incomplete offers are not presented as installable", () => {
  assert.equal(remoteUpdateLabel({remote_available:true,auto_apply:false,new_version:"v8.2.2.29"}),"New release")
  assert.equal(remoteUpdateLabel({remote_available:true,auto_apply:true}),"New release")
  assert.equal(remoteUpdateLabel({remote_available:true,auto_apply:true,new_version:"v8.2.2.29"}),"Update to v8.2.2.29")
})
test("confirmation reports only known byte sizes, never invented progress", () => {
  assert.match(updateConfirmation({new_version:"v8.2.2.29",download_size:606449617}),/606\.4 MB download/)
  for(const size of [undefined,0,-1,NaN,Infinity,1.5]) assert.doesNotMatch(updateConfirmation({new_version:"v8.2.2.29",download_size:size}),/MB download/)
  assert.match(updateConfirmation({new_version:"v8.2.2.29"}),/close, verify the update and restart/)
})
