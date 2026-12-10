import assert from "node:assert/strict";
import test from "node:test";
import { DRAFT, ACTIVE, emptyDraft, readDeckValue, deckReceipt } from "../../web/src/lib/deck-workspace.ts";

let value;
globalThis.localStorage = { getItem: () => value };

test("malformed JSON falls back", () => {
  value = "{";
  assert.equal(readDeckValue(DRAFT), null);
});
test("valid draft survives reload", () => {
  value = JSON.stringify(emptyDraft());
  assert.deepEqual(readDeckValue(DRAFT), emptyDraft());
});
test("valid JSON with missing draft slots is rejected", () => {
  value = JSON.stringify({name: "fixture"});
  const draft = readDeckValue(DRAFT);
  assert.ok(draft === null || (Array.isArray(draft.slots) && draft.slots.length === 8));
});
test("active deck with non-array cards is rejected", () => {
  value = JSON.stringify({name: "fixture", cards: {}, playable: true});
  const deck = readDeckValue(ACTIVE);
  assert.ok(deck === null || (Array.isArray(deck.cards) && deck.cards.every(c => typeof c === "string")));
});
test("deck receipt binds account and device", () => {
  const cards = ["fixture"];
  assert.notEqual(deckReceipt("a", {emulator:"mumu",index:1}, cards), deckReceipt("b", {emulator:"mumu",index:1}, cards));
  assert.notEqual(deckReceipt("a", {emulator:"mumu",index:1}, cards), deckReceipt("a", {emulator:"mumu",index:2}, cards));
});
