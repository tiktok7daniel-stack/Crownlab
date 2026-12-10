import { createContext, useContext, useEffect, useRef, useCallback, useState, type ReactNode } from "react"
import { call, inApp, onState, type AppState } from "./bridge"

type Live = { state: AppState | null; app: boolean; refresh: () => void }
const Ctx = createContext<Live>({ state: null, app: false, refresh: () => {} })

/** The live status of the app: pushed by Python once a second (in the app); absent on the test server. */
export function AppStateProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AppState | null>(null)
  const revision = useRef(0)
  const mounted = useRef(false)
  const refreshing = useRef(false)
  const queued = useRef(false)
  const accept = useCallback((next: AppState) => {
    if (!mounted.current || !next || next.app !== true || !Array.isArray(next.modes) || !Array.isArray(next.decks) || !Array.isArray(next.models) || !Array.isArray(next.notices)) return
    setState(previous => previous && typeof previous.t === "number" && typeof next.t === "number" && previous.t > next.t ? previous : next)
  }, [])
  const refresh = useCallback(async () => {
    if (!inApp() || !mounted.current) return
    if (refreshing.current) { queued.current = true; return }
    refreshing.current = true
    try {
      do {
        queued.current = false
        const request = ++revision.current
        try {
          const next = await call<AppState>("state")
          if (mounted.current && request === revision.current) accept(next)
        } catch { /* subsequent push or explicit refresh can recover */ }
      } while (mounted.current && queued.current)
    } finally { refreshing.current = false }
  }, [accept])
  useEffect(() => {
    mounted.current = true
    const off = onState(next => { if (!next || next.app !== true || !Array.isArray(next.modes) || !Array.isArray(next.decks) || !Array.isArray(next.models) || !Array.isArray(next.notices)) return; ++revision.current; accept(next) })
    void refresh()
    return () => { mounted.current = false; queued.current = false; ++revision.current; off() }
  }, [accept, refresh])
  return <Ctx.Provider value={{ state, app: inApp(), refresh }}>{children}</Ctx.Provider>
}

export const useApp = () => useContext(Ctx)
