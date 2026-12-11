import { useState } from "react"
import { toast } from "sonner"
import { ExternalLink, Radar, Flag, OctagonX } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Panel, PageHeader, Stat, Dot, Empty, Section, Loading } from "@/components/cf/kit"
import { useApp } from "@/lib/app-state"
import { SessionStatus } from "@/components/cf/session-status"
import { call } from "@/lib/bridge"
import type { PageKey } from "@/lib/nav"

export default function Live({ go }: { go: (p: PageKey) => void }) {
  const { state, app } = useApp()
  const [opening, setOpening] = useState(false)
  const [tab, setTab] = useState<"live" | "session" | "enemy">("live")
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
    </div>
  )
  if (!state) return <Loading rows={4} />
  const busy = Boolean(state?.running || state?.analyzing)
  const play = state.play_session
  const memory = state.memory_observation
  const modeName: Record<string, string> = { training: "Training Camp", ladder: "Seasonal Trophy Road", friendly: "Friendly Battle", current: "Current Mode" }
  const action = async (name: "stop_after_match" | "emergency_stop") => {
    try { const result = await call<{ error?: string; ok?: boolean }>(name); if (result?.error || !result?.ok) throw new Error(result?.error || "Action was not confirmed.") }
    catch (e) { toast.error(String(e)) }
  }
  return (
    <div className="space-y-6">
      <SessionStatus />
      <PageHeader title="Live" description="Battle state and model decisions, refreshed every second. The full game picture is in Live view."
        actions={<Button variant="outline" disabled={opening} onClick={() => void openLive()}><ExternalLink /> {opening ? "Opening…" : "Live view"}</Button>} />
      <div className="grid grid-cols-3 rounded-full bg-muted p-1" role="tablist" aria-label="Live details">
        {(["live", "session", "enemy"] as const).map(item => <button key={item} type="button" role="tab" aria-selected={tab === item}
          className={`rounded-full px-4 py-2 text-sm font-medium ${tab === item ? "bg-background shadow-sm" : "text-muted-foreground"}`}
          onClick={() => setTab(item)}>{item[0].toUpperCase() + item.slice(1)}</button>)}
      </div>
      <Panel className="flex-row flex-wrap items-center gap-3">
        <Dot tone={state.running ? "good" : state.analyzing ? "info" : "idle"} pulse={busy} />
        <span className="text-sm font-semibold">{state.running ? "Playing" : state.analyzing ? "Watching" : "Not running"}</span>
        <span className="text-sm text-muted-foreground">{play ? modeName[play.mode] ?? play.mode : state.model ?? ""}</span>
        {!busy && <Button size="sm" className="ml-auto" onClick={() => go("play")}>Go to Play</Button>}
      </Panel>
      {tab === "live" && <>
        <div className="grid grid-cols-3 gap-3">
          <Stat label="Match" value={play?.match ?? null} />
          <Panel className="gap-1"><span className="text-2xl font-semibold tabular-nums">{play ? `${play.wins}–${play.losses}` : "—"}</span><span className="text-sm text-muted-foreground">Won / lost</span></Panel>
          <Stat label="Elapsed" value={play?.elapsed_s != null ? Math.floor(play.elapsed_s / 60) : null} suffix=" min" />
        </div>
        <Section title="This match">
          <Panel className="gap-3 text-sm">
            <div className="flex flex-wrap justify-between gap-2"><span>{state.status || play?.stage || "Waiting"}</span><span>{play?.battle_elapsed_s != null ? `${play.battle_elapsed_s} s` : ""}</span></div>
            <div>Elixir: {memory ? memory.elixir : "Unknown"} {memory && <span className="text-muted-foreground">· memory tick {memory.tick} · {memory.age_ms} ms old</span>}</div>
            <div className="text-muted-foreground">Card and win probabilities: unavailable from CR-Bot.</div>
          </Panel>
        </Section>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          {(memory?.hand ?? ["Unknown", "Unknown", "Unknown", "Unknown"]).map((card, index) =>
            <Panel key={index} className="min-h-24 justify-center text-sm font-medium">{card}</Panel>)}
        </div>
        <Section title="Latest decision"><Panel className="gap-2"><div className="break-all font-mono text-sm">{state.decision || "No decision yet."}</div>
          <div className="text-xs text-muted-foreground">CR-Bot uses the screen picture. Memory hand is a separate observer.</div></Panel></Section>
      </>}
      {tab === "session" && <>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Stat label="Answers per second" value={state.fps ?? null} decimals={1} />
          <Stat label="Inference p50" value={state.inference?.p50 ?? null} decimals={1} suffix="ms" />
          <Stat label="Inference p95" value={state.inference?.p95 ?? null} decimals={1} suffix="ms" />
          <Stat label="Inference p99" value={state.inference?.p99 ?? null} decimals={1} suffix="ms" />
        </div>
        <Panel className="text-sm">{play?.finish_after_match ? "Stopping after this match." : state.session?.reason || "No active session."}</Panel>
      </>}
      {tab === "enemy" && <div className="space-y-4">
        <Section title="Enemy cards revealed"><div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          {(memory?.enemy_cards_seen ?? []).length ? memory?.enemy_cards_seen.map((card, index) =>
            <Panel key={`${card}-${index}`} className="min-h-24 justify-center text-sm font-medium">{card}</Panel>)
            : <Panel className="col-span-full text-sm text-muted-foreground">No opponent card has been confirmed by a fresh memory read.</Panel>}
        </div></Section>
        <Section title="Visible enemy units"><Panel className="text-sm">{memory?.enemy_units_visible.join(" · ") || "None seen in a fresh memory read."}</Panel></Section>
        <p className="text-sm text-muted-foreground">The enemy's hidden hand and next cards are unknown until a play reveals them.</p>
      </div>}
      {play && <div className="grid gap-3 sm:grid-cols-2">
        <Button size="lg" variant="outline" disabled={play.finish_after_match} onClick={() => void action("stop_after_match")}><Flag />{play.finish_after_match ? "Stopping after this match" : "Stop after this match"}</Button>
        <Button size="lg" variant="destructive" onClick={() => void action("emergency_stop")}><OctagonX />STOP NOW</Button>
      </div>}
    </div>
  )
}
