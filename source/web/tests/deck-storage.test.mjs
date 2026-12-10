import assert from "node:assert/strict"
import test from "node:test"
import { DRAFT, ACTIVE, emptyDraft, readDeckValue, draftFromDeck, editDraft, restoreDraft } from "../src/lib/deck-workspace.ts"

let stored
let writes = 0
globalThis.localStorage = { getItem: () => stored, setItem: () => { writes++ }, removeItem: () => { writes++ } }
const load = (key, value) => { stored = JSON.stringify(value); return readDeckValue(key) }
const cards = ["cannon:evo","knight:hero","bats:evo","giant","icewizard","fireball","skeletons","barbarianbarrel"]

test("QA-014 invalid JSON, primitives and incomplete draft fall back safely without writes", () => {
  stored = "{"
  assert.equal(readDeckValue(DRAFT),null)
  for (const value of [null, [], 42, "text", {name:"fixture"}, {...emptyDraft(),slots:[null]}, {...emptyDraft(),slots:[{},...Array(7).fill(null)]}]) {
    assert.equal(load(DRAFT,value),null)
    assert.equal(stored,JSON.stringify(value))
  }
  assert.equal(writes,0)
})

test("QA-014 valid and older drafts survive reload, including partial forms", () => {
  assert.deepEqual(load(DRAFT,emptyDraft()),emptyDraft())
  const legacy={name:"Old deck",slots:["cannon",...Array(7).fill(null)]}
  assert.deepEqual(load(DRAFT,legacy),{...legacy,flex:"evo"})
  const valid=draftFromDeck("Full deck",cards,"preset:example")
  assert.deepEqual(load(DRAFT,valid),valid)
  assert.deepEqual(load(DRAFT,{...valid,forms:["evo"]}).forms,["evo"])
})

test("QA-014 invalid form, flex or preset types cannot reach deck rendering", () => {
  for (const patch of [{forms:{}},{forms:["unverified"]},{forms:Array(9).fill(null)},{flex:"bad"},{presetId:42}]) {
    assert.equal(load(DRAFT,{...emptyDraft(),...patch}),null)
  }
})

test("QA-014 personal draft restores valid original and ignores invalid original safely", () => {
  const valid=draftFromDeck("Full deck",cards,"preset:example")
  const edited=editDraft(valid,{...valid,name:"Personal"})
  const restored=load(DRAFT,edited)
  assert.deepEqual(restoreDraft(restored),valid)
  const bad=load(DRAFT,{...valid,original:{slots:{}}})
  assert.equal(bad.name,valid.name)
  assert.equal(bad.original,undefined)
  assert.equal(bad.dirty,true)
})

test("QA-014 active deck requires eight valid card strings; missing readiness never becomes true", () => {
  for (const value of [{name:"bad",cards:{},playable:true},{name:"bad",cards:cards.slice(0,7),playable:true},{name:"bad",cards:[{},...cards.slice(1)],playable:true},{name:3,cards,playable:true}]) {
    assert.equal(load(ACTIVE,value),null)
  }
  const valid={name:"Deck",cards,playable:true}
  assert.deepEqual(load(ACTIVE,valid),valid)
  assert.deepEqual(load(ACTIVE,{name:"Legacy",cards}),{name:"Legacy",cards,playable:false})
  assert.equal(load(ACTIVE,{...valid,playable:"true"}).playable,false)
  assert.equal(writes,0)
})
