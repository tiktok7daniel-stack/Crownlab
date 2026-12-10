/** Shared setup UI validation. Keep the range aligned with the backend display-apply contract. */
export function resolutionInRange(w: unknown, h: unknown): boolean {
  return typeof w === "number" && typeof h === "number" && Number.isSafeInteger(w) && Number.isSafeInteger(h)
    && w >= 540 && w <= 2160 && h > w && h <= 3840 && Math.abs(h / w - 16 / 9) < .03
}
export function densityInRange(dpi: unknown): boolean {
  return typeof dpi === "number" && Number.isSafeInteger(dpi) && dpi >= 120 && dpi <= 640
}
export function displayInputsValid(fields: string[]): boolean {
  return fields.length === 3 && fields.every(s => /^\d+$/.test(s))
    && resolutionInRange(Number(fields[0]), Number(fields[1])) && densityInRange(Number(fields[2]))
}
type SetupResult = { cancelled: boolean; step?: string; message?: string }
const STEPS = new Set(["emulator","device","android","display","game","observer","deck","ready"])
export function setupActionResult(name: string, value: unknown): SetupResult {
  if (!value || typeof value !== "object" || Array.isArray(value)) throw new Error("Setup action was not confirmed.")
  const row = value as Record<string, unknown>
  if (typeof row.error === "string" && row.error) throw new Error(row.error)
  if (row.cancelled === true) return {cancelled:true}
  const step = typeof row.step === "string" && STEPS.has(row.step) ? row.step : undefined
  const message = typeof row.message === "string" ? row.message : undefined
  if (name === "setup_auto_mumu" && row.ok === false && step && message) return {cancelled:false,step,message}
  if (row.ok !== true) throw new Error("Setup action was not confirmed.")
  return {cancelled:false,step,message}
}
