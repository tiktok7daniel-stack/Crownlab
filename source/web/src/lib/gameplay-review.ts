/** Offline review state. No bridge, game process, emulator, or input transport. */
export type Reaction = "Good game" | "Well played" | "Thanks" | "Wow"
export const reactions: Reaction[] = ["Good game", "Well played", "Thanks", "Wow"]
export type CardScore = { name: string; probability: number }
export type ReviewFrame = {
  frame: number | string; outcome: string; card: string | null;
  playProbability: number | null; scores: CardScore[]; source: "policy replay" | "recorded event"
}
const obj = (x: unknown): Record<string, unknown> | null =>
  x !== null && typeof x === "object" && !Array.isArray(x) ? x as Record<string, unknown> : null
const probability = (x: unknown): x is number => typeof x === "number" && Number.isFinite(x) && x >= 0 && x <= 1
export function parseReview(text: string): ReviewFrame[] {
  if (text.length > 5_000_000) throw new Error("Replay exceeds the 5 MB text limit")
  const rows: ReviewFrame[] = []
  for (const [index, raw] of text.replace(/^\uFEFF/, "").split(/\r?\n/).entries()) {
    if (!raw.trim()) continue
    let row: Record<string, unknown> | null
    try { row = obj(JSON.parse(raw)) } catch { throw new Error("Invalid JSON on line " + (index + 1)) }
    if (!row) throw new Error("Expected an object on line " + (index + 1))
    if (typeof row.outcome !== "string" || (typeof row.frame !== "string" && typeof row.frame !== "number")) continue
    const decision = obj(row.decision)
    const review = obj(row.policy_review)
    const scores: CardScore[] = []
    let playProbability: number | null = null
    let source: ReviewFrame["source"] = "recorded event"
    if (review) {
      if (review.schema !== "crownlab.policy-review/1" || review.source !== "farmer_policy_replay" ||
          !probability(review.play_probability) || !Array.isArray(review.cards) || review.cards.length > 8)
        throw new Error("Unsupported or invalid policy review on line " + (index + 1))
      const names = new Set<string>()
      for (const entry of review.cards) {
        const card = obj(entry)
        if (!card || typeof card.name !== "string" || !card.name.trim() || names.has(card.name) || !probability(card.probability))
          throw new Error("Invalid or duplicate card score on line " + (index + 1))
        names.add(card.name); scores.push({ name: card.name, probability: card.probability })
      }
      if (scores.length && Math.abs(scores.reduce((sum,c) => sum + c.probability, 0) - 1) > 0.00001)
        throw new Error("Card scores do not sum to one on line " + (index + 1))
      playProbability = review.play_probability; source = "policy replay"
    }
    rows.push({frame: row.frame, outcome: row.outcome, card: typeof decision?.card === "string" ? decision.card : null,
      playProbability, scores, source})
    if (rows.length >= 10000) throw new Error("Replay has too many decision records")
  }
  if (!rows.length) throw new Error("No recorded decision events found")
  return rows
}
export type LabState = { selected: number | null; placements: { card: string; tile: number }[]; reactions: Reaction[] }
export const emptyLab = (): LabState => ({ selected: null, placements: [], reactions: [] })
export function selectCard(state: LabState, slot: number, hand: string[]): LabState {
  if (!Number.isInteger(slot) || slot < 0 || slot >= hand.length || !hand[slot]) return state
  return {...state, selected: slot}
}
export const cancelCard = (state: LabState): LabState => ({...state, selected: null})
export function placeCard(state: LabState, tile: number, hand: string[]): LabState {
  if (state.selected === null || !hand[state.selected] || !Number.isInteger(tile) || tile < 0 || tile >= 24) return state
  return {...state, selected: null, placements: [...state.placements.slice(-49), {card: hand[state.selected], tile}]}
}
export function addReaction(state: LabState, reaction: Reaction): LabState {
  return reactions.includes(reaction) ? {...state, reactions: [...state.reactions.slice(-19), reaction]} : state
}
export function reactionShares(weights: number[]): number[] {
  if (weights.length !== 8 || weights.some(v=>!Number.isInteger(v) || v<0 || v>100)) throw new Error("Eight integer weights from 0 to 100 required")
  const total = weights.reduce((sum,v)=>sum+v,0)
  return weights.map(v=>total ? v/total : 0)
}
