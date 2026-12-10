import { useEffect, useRef, useState } from "react"
import { Button } from "@/components/ui/button"
import { Panel } from "@/components/cf/kit"

type Sample = { fps: number; p95: number; slow: number; count: number }
const WINDOW_MS = 2500
const BUDGET_MS = 1000 / 120

/** Measures foreground animation callbacks, not physical display presentation. No permanent frame loop. */
export function FrameDiagnostics() {
  const [busy, setBusy] = useState(false)
  const [sample, setSample] = useState<Sample | null>(null)
  const [message, setMessage] = useState("")
  const cancel = useRef<(() => void) | null>(null)
  useEffect(() => () => cancel.current?.(), [])

  function start() {
    cancel.current?.()
    setSample(null)
    setMessage("")
    if (document.visibilityState !== "visible") {
      setMessage("Keep the window visible during the test.")
      return
    }
    setBusy(true)
    const intervals: number[] = []
    let previous: number | null = null
    let frame = 0
    let active = true
    let elapsed = 0
    const cleanup = () => {
      active = false
      cancelAnimationFrame(frame)
      window.clearTimeout(timeout)
      document.removeEventListener("visibilitychange", visibility)
      cancel.current = null
    }
    const fail = (reason: string) => {
      cleanup()
      setBusy(false)
      setMessage(reason)
    }
    const visibility = () => {
      if (document.visibilityState !== "visible") fail("Test interrupted: the window was hidden.")
    }
    const tick = (now: number) => {
      if (!active) return
      if (previous !== null) {
        const delta = now - previous
        if (delta > 0) { intervals.push(delta); elapsed += delta }
      }
      previous = now
      if (elapsed < WINDOW_MS) { frame = requestAnimationFrame(tick); return }
      cleanup()
      const ordered = [...intervals].sort((a, b) => a - b)
      setSample({ fps: intervals.length * 1000 / elapsed,
        p95: ordered[Math.ceil(ordered.length * .95) - 1],
        slow: intervals.filter(ms => ms > BUDGET_MS * 1.5).length,
        count: intervals.length })
      setBusy(false)
    }
    const timeout = window.setTimeout(() => fail("No usable frame samples. Keep the window visible and retry."), 8000)
    cancel.current = cleanup
    document.addEventListener("visibilitychange", visibility)
    frame = requestAnimationFrame(tick)
  }

  return <Panel className="gap-3">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div><p className="font-medium">High refresh rate diagnostics</p><p className="text-sm text-muted-foreground">120 Hz target · 8.33 ms frame budget. Follows the display and renderer.</p></div>
      <Button variant="outline" size="sm" disabled={busy} onClick={start}>{busy ? "Measuring…" : "Measure UI frames"}</Button>
    </div>
    <div className="relative h-6 overflow-hidden rounded-md bg-muted" aria-hidden="true">
      {busy && <span className="crown-frame-probe absolute inset-y-1 left-0 w-1/4 rounded bg-primary/70" />}
    </div>
    <div aria-live="polite">
      {sample ? <div data-testid="frame-sample" className="grid gap-2 sm:grid-cols-3 text-sm tabular">
        <div><p className="text-muted-foreground">Callback rate</p><p className="font-semibold">{sample.fps.toFixed(1)} fps</p></div>
        <div><p className="text-muted-foreground">P95 interval</p><p className="font-semibold">{sample.p95.toFixed(2)} ms</p></div>
        <div><p className="text-muted-foreground">Over 12.5 ms</p><p className="font-semibold">{sample.slow} / {sample.count}</p></div>
      </div> : <p className="text-sm text-muted-foreground">{message || (busy ? "Sampling visible frame intervals…" : "Not measured yet.")}</p>}
    </div>
    <p className="text-xs text-muted-foreground">Short UI callback test, not a guarantee of 120 presented frames or game FPS. Windows display mode, GPU and Qt WebEngine can limit the result.</p>
  </Panel>
}
