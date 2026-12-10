import type { BuilderCard, Variant } from "./types"

type DeckSnapshot = {
  name: string; slots: (string | null)[]; flex: "evo" | "hero"
  presetId?: string; forms?: (Variant | null)[]
}
export type DeckDraft = DeckSnapshot & { dirty?: boolean; original?: DeckSnapshot }

/** Keep the original deck immutable while editing a personal draft. */
export function editDraft(previous: DeckDraft, next: DeckDraft): DeckDraft {
  const original = previous.original ?? (previous.dirty !== true ? {
    name: previous.name, slots: [...previous.slots], flex: previous.flex,
    presetId: previous.presetId, forms: previous.forms ? [...previous.forms] : undefined,
  } : undefined)
  const copy = previous.dirty !== true && previous.presetId &&
    !previous.presetId.startsWith("preset:") && next.name === previous.name
  return { ...next, name: copy ? previous.name + " (my copy)" : next.name, dirty: true, original }
}

export function restoreDraft(draft: DeckDraft): DeckDraft | null {
  return draft.original ? { ...draft.original, slots: [...draft.original.slots],
    forms: draft.original.forms ? [...draft.original.forms] : undefined, dirty: false } : null
}
export type SelectedDeck = { name: string; cards: string[]; playable: boolean }

export const DRAFT = "crownlab-deck-draft"
export const ACTIVE = "crownlab-active-deck"
export const CONFIRM = "crownlab-confirmed-deck"

export function deckReceipt(account: string | null | undefined,
  device: { emulator: string; index: number | string } | null | undefined, cards: string[]) {
  return JSON.stringify([account, device?.emulator, device?.index, cards])
}
export const emptyDraft = (): DeckDraft => ({ name: "", slots: Array(8).fill(null), flex: "evo" })

const record = (value: unknown): value is Record<string, unknown> =>
  !!value && typeof value === "object" && !Array.isArray(value)
const cardKey = (value: unknown): value is string => typeof value === "string" && value.trim().length > 0
const formValue = (value: unknown): value is Variant | null =>
  value === null || value === "base" || value === "evo" || value === "hero"

function readSnapshot(value: unknown): DeckSnapshot | null {
  if (!record(value) || typeof value.name !== "string" || !Array.isArray(value.slots) ||
      value.slots.length !== 8 || !value.slots.every(slot => slot === null || cardKey(slot))) return null
  if (value.flex !== undefined && value.flex !== "evo" && value.flex !== "hero") return null
  if (value.presetId !== undefined && !cardKey(value.presetId)) return null
  if (value.forms !== undefined && (!Array.isArray(value.forms) || value.forms.length > 8 || !value.forms.every(formValue))) return null
  const result: DeckSnapshot = { name: value.name, slots: [...value.slots], flex: value.flex === "hero" ? "hero" : "evo" }
  if (typeof value.presetId === "string") result.presetId = value.presetId
  if (Array.isArray(value.forms)) result.forms = [...value.forms] as (Variant | null)[]
  return result
}

/** Parse known storage keys before consumers assume array or string fields.
 *  Never delete or overwrite stored data during a read; a rejected record remains available for recovery.
 */
export function readDeckValue<T>(key: string): T | null {
  try {
    const value: unknown = JSON.parse(localStorage.getItem(key) ?? "null")
    if (key === DRAFT) {
      const snapshot = readSnapshot(value)
      if (!snapshot || !record(value)) return null
      const draft: DeckDraft = snapshot
      if (typeof value.dirty === "boolean") draft.dirty = value.dirty
      else if (value.dirty !== undefined) draft.dirty = true
      const original = readSnapshot(value.original)
      if (original) draft.original = original
      else if (value.original !== undefined) draft.dirty = true
      return draft as T
    }
    if (key === ACTIVE) {
      if (!record(value) || typeof value.name !== "string" || !Array.isArray(value.cards) ||
          value.cards.length !== 8 || !value.cards.every(cardKey)) return null
      return { name: value.name, cards: [...value.cards], playable: value.playable === true } as T
    }
    return value as T | null
  } catch { return null }
}

export function draftFromDeck(name: string, cards: string[], presetId?: string): DeckDraft {
  const clean = cards.map((card) => card.replace(/[-_:](hero|ev[12]|evo|evolution)$/i, ""))
  const forms = cards.map((card): Variant => /[-_:]hero$/i.test(card) ? "hero"
    : /[-_:](ev[12]|evo|evolution)$/i.test(card) ? "evo" : "base")
  return { name, slots: Array.from({ length: 8 }, (_, i) => clean[i] ?? null),
    flex: forms[2] === "hero" ? "hero" : "evo", presetId, forms, dirty: false }
}

export function editDeck(name: string, cards: string[], presetId?: string) {
  localStorage.setItem(DRAFT, JSON.stringify(draftFromDeck(name, cards, presetId)))
}

export function slotForm(card: BuilderCard, index: number, flex: DeckDraft["flex"]): Variant {
  const forms = card.forms.filter((form) => form.variant !== "base" && form.verified).map((form) => form.variant)
  if (index === 0) return forms.includes("evo") ? "evo" : "base"
  if (index === 1) return forms.includes("hero") ? "hero" : "base"
  if (index === 2) return forms.includes(flex) ? flex : forms[0] ?? "base"
  return "base"
}

export function moveCard(slots: DeckDraft["slots"], from: number, to: number) {
  const next = [...slots]
  next[from] = slots[to]
  next[to] = slots[from]
  return next
}

