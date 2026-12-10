import { test } from "node:test"
import assert from "node:assert/strict"
import { displayInputsValid, resolutionInRange, densityInRange, setupActionResult } from "../src/lib/setup-contract.ts"
test("display ranges match the supported configuration contract",()=>{
  for(const a of [["720","1280","240"],["1080","1920","270"],["540","960","120"]]) assert.equal(displayInputsValid(a),true)
  for(const a of [["1920","1080","270"],["539","958","240"],["720","1280","0"],["720","1280","641"],["720","1280","240.5"],["720","1280"]]) assert.equal(displayInputsValid(a),false)
  assert.equal(resolutionInRange("720",1280),false)
  assert.equal(densityInRange(null),false)
})
test("setup actions require explicit confirmation; guided stops are distinct",()=>{
  for(const row of [undefined,null,[],{}, {ok:false}, {ok:"true"}, {ok:true,error:"failed"}]) assert.throws(()=>setupActionResult("setup_apply_display",row))
  assert.deepEqual(setupActionResult("setup_locate_mumu",{cancelled:true}),{cancelled:true})
  assert.equal(setupActionResult("setup_apply_display",{ok:true}).cancelled,false)
  assert.equal(setupActionResult("setup_auto_mumu",{ok:false,step:"device",message:"Choose device"}).step,"device")
  assert.throws(()=>setupActionResult("setup_auto_mumu",{ok:false,step:"invalid",message:"x"}))
  assert.throws(()=>setupActionResult("setup_apply_display",{ok:false,step:"device",message:"x"}))
})
