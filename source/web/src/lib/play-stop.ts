export const STOP_KEY = "crownlab-play-stop-v1"
export const MIN_GAMES = 1
export const MAX_GAMES = 50
export type StopPreference = { mode: "manual" | "limited"; games: number | null }
export const DEFAULT_STOP: StopPreference = {mode:"manual",games:10}
export const validGames = (n: unknown): n is number => typeof n==="number" && Number.isInteger(n) && n>=MIN_GAMES && n<=MAX_GAMES
export function decodeStop(raw: string | null): StopPreference {
  try {
    const row=JSON.parse(raw ?? "null")
    if(row && (row.mode==="manual" || row.mode==="limited") && (row.games===null || validGames(row.games)))
      return {mode:row.mode,games:row.games}
  } catch { /* malformed preference */ }
  return {...DEFAULT_STOP}
}
export const stepGames = (n: number,delta: number) => Math.min(MAX_GAMES,Math.max(MIN_GAMES,n+delta))
export const canUseStop = (p: StopPreference) => p.mode==="manual" || validGames(p.games)
export function expectedGameLimit(p: StopPreference): number | undefined {
  if(p.mode==="manual") return undefined
  if(!validGames(p.games)) throw new Error("Choose a game limit from 1 to 50.")
  return p.games
}
