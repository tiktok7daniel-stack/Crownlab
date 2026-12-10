import assert from "node:assert/strict"
import test from "node:test"
import { draftFromDeck, editDraft, restoreDraft, emptyDraft, moveCard, slotForm } from "../src/lib/deck-workspace.ts"

const cards = ["cannon:evo", "knight:hero", "bats:evo", "giant", "icewizard", "fireball", "skeletons", "barbarianbarrel"]

test("first edit of a library deck creates a personal draft without changing its original", () => {
  const initial = draftFromDeck("Library deck", cards, "model:example")
  const edited = editDraft(initial, { ...initial, slots: initial.slots.map((v, i) => i === 2 ? null : v) })
  assert.equal(edited.name, "Library deck (my copy)")
  assert.equal(edited.dirty, true)
  assert.equal(edited.slots[2], null)
  assert.equal(initial.slots[2], "bats")
  assert.deepEqual(restoreDraft(edited), initial)
})

test("successive edits preserve original and do not duplicate copy suffix", () => {
  const initial = draftFromDeck("Library deck", cards, "model:example")
  const first = editDraft(initial, { ...initial, slots: moveCard(initial.slots, 0, 1) })
  const second = editDraft(first, { ...first, flex: "hero" })
  const reloaded = JSON.parse(JSON.stringify(second))
  assert.equal(reloaded.name, "Library deck (my copy)")
  assert.deepEqual(restoreDraft(reloaded), initial)
})

test("explicit rename and existing personal preset preserve their intended names", () => {
  const library = draftFromDeck("Library deck", cards, "model:example")
  assert.equal(editDraft(library, { ...library, name: "My chosen name" }).name, "My chosen name")
  const personal = draftFromDeck("Personal", cards, "preset:example")
  const edited = editDraft(personal, { ...personal, slots: moveCard(personal.slots, 2, 3) })
  assert.equal(edited.name, "Personal")
  assert.deepEqual(restoreDraft(edited), personal)
})

test("empty draft can be discarded to eight empty slots", () => {
  const initial = emptyDraft()
  const edited = editDraft(initial, { ...initial, name: "New deck", slots: ["cannon", ...initial.slots.slice(1)] })
  assert.deepEqual(restoreDraft(edited)?.slots, Array(8).fill(null))
})

test("verified variants and slot positions determine eligible forms", () => {
  const card = { forms: [{ variant: "base", verified: true }, { variant: "evo", verified: true }, { variant: "hero", verified: true }] }
  assert.equal(slotForm(card, 0, "hero"), "evo")
  assert.equal(slotForm(card, 1, "evo"), "hero")
  assert.equal(slotForm(card, 2, "hero"), "hero")
  assert.equal(slotForm(card, 2, "evo"), "evo")
  assert.equal(slotForm(card, 3, "hero"), "base")
  assert.equal(slotForm({ forms: [{ variant: "hero", verified: false }] }, 1, "hero"), "base")
})
