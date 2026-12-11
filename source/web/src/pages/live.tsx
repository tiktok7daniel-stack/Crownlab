import { useState } from "react"
import { toast } from "sonner"
import { ExternalLink, Radar } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Panel, PageHeader, Stat, Dot, Empty, Section, Loading } from "@/components/cf/kit"
import { useApp } from "@/lib/app-state"
import { SessionStatus } from "@/components/cf/session-status"
import { GameplayReview } from "@/components/cf/gameplay-review"
import { call } from "@/lib/bridge"
import type { PageKey } from "@/lib/nav"

export default function Live({ go }: { go: (p: PageKey) => void }) {
  const { state, app } = useApp()
  const [opening, setOpening] = useState(false)
  const [review, setReview] = useState(false)
  const reviewControl = <Button variant="outline" aria-expanded={review} onClick={()=>setReview(v=>!v)}>{review ? "Close offline review" : "Open offline review"}</Button>
  const openLive = async () => {
    if (opening) return
    setOpening(true)
    try { const result = await call<{ error?: string; ok?: boolean }>("open_workbench", "live"); if (result?.error || result?.ok === false) throw new Error(result.error || "Live view could not be opened.") }
    catch (e) { toast.error(String(e)) } finally { setOpening(false) }
  }
  if (!app) return (
    <div className="space-y-6">
      <PageHeader title="Live" description="What the model sees and decides, while it plays or watches." />
      <Empty icon={<Radar />} title="Live data comes from the running app">Start Crownlab and press Watch or Start in Play.</Empty>
      {reviewControl}
      {review && <GameplayReview />}
    </div>
  )
  if (!state) return <Loading rows={4} />
  const busy = Boolean(state?.running || state?.analyzing)
  return (
    <div className="space-y-6">
      <SessionStatus />
      <PageHeader title="Live" description="What the model sees and decides, refreshed every second. The full picture with boxes, units and elixir is in the live view."
        actions={<Button variant="outline" disabled={opening} onClick={() => void openLive()}><ExternalLink /> {opening ? "Opening…" : "Live view"}</Button>} />
      <Panel className="flex-row flex-wrap items-center gap-3">
        <Dot tone={state?.running ? "good" : state?.analyzing ? "info" : "idle"} pulse={busy} />
        <span className="text-[14px] font-medium">{state?.running ? "Playing" : state?.analyzing ? "Watching (no taps)" : "Not running"}</span>
        <span className="min-w-0 break-words text-[13px] text-muted-foreground">{state?.model ?? ""}</span>
        {!busy && <Button size="sm" className="ml-auto" onClick={() => go("play")}>Go to Play</Button>}
      </Panel>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Answers per second" value={state?.fps ?? null} decimals={1} />
        <Stat label="Inference p50" value={state?.inference?.p50 ?? null} decimals={1} suffix="ms" hint={state?.inference ? `${state.inference.n} answers` : "no answers yet"} />
        <Stat label="Inference p95" value={state?.inference?.p95 ?? null} decimals={1} suffix="ms" />
        <Stat label="Inference p99" value={state?.inference?.p99 ?? null} decimals={1} suffix="ms" />
      </div>
      {reviewControl}
      {review && <GameplayReview />}
      <Section title="Latest decision">
        <Panel><div className="break-all font-mono text-[12.5px] leading-relaxed">{state?.decision || "No decision yet."}</div>
          {state?.status && <div className="mt-2 text-[12.5px] text-muted-foreground">{state.status}</div>}</Panel>
      </Section>
    </div>
  )
}
