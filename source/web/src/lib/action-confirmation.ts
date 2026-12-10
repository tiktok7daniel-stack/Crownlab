/** Explicit acknowledgements for mutations. Transport success is not action success. */
export function requireOk(value: unknown, fallback = "Action was not confirmed."): void {
  if (!value || typeof value !== "object" || Array.isArray(value)) throw new Error(fallback)
  const result = value as { ok?: unknown; error?: unknown }
  if (typeof result.error === "string" && result.error) throw new Error(result.error)
  if (result.ok !== true) throw new Error(fallback)
}
export function requireDeckActivation(value: unknown): void {
  if (!value || typeof value !== "object" || Array.isArray(value)) throw new Error("Deck activation was not confirmed.")
  const result = value as { deck_set?: unknown; error?: unknown; note?: unknown }
  if (typeof result.error === "string" && result.error) throw new Error(result.error)
  if (result.deck_set !== true) throw new Error(typeof result.note === "string" && result.note ? result.note : "Deck activation was not confirmed.")
}
export async function copyConfirmed(text: string | null | undefined, write: ((text: string) => Promise<unknown>) | undefined, native: boolean): Promise<void> {
  if (!text) throw new Error("No deck link available.")
  if (!write) throw new Error("Clipboard is unavailable.")
  const result = await write(text)
  if (native) requireOk(result, "Clipboard copy was not confirmed.")
}
