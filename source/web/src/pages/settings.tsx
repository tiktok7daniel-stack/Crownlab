import { useEffect, useState } from "react"
import { ExternalLink, Keyboard, Moon, ShieldCheck, Sun, Image as ImageIcon, Wrench } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Panel, PageHeader, Section, Pill, ErrorState, Loading, Seg } from "@/components/cf/kit"
import { useApp } from "@/lib/app-state"
import type { PageProps } from "@/lib/nav"
import { call } from "@/lib/bridge"
import { useCall } from "@/lib/use-call"
import { useWindowState } from "@/components/cf/titlebar"
import { toast } from "sonner"
import { Versions } from "@/components/cf/versions"
import { FrameDiagnostics } from "@/components/cf/frame-diagnostics"
import { LocalSummary } from "@/components/cf/local-summary"

type Assets = { manifest: { source: string; source_commit: string; licence: string; count: number; built: string; missing_forms: unknown[]; cards_without_picture: unknown[] }; verify: { pictures: number; bad: string[] } }
const KEYS: [string, string][] = [["F9", "Stop everything, anywhere in Windows"], ["Ctrl K", "Go to any page"], ["Ctrl 1 … 9", "Open a page in the sidebar's order"], ["Ctrl T", "Light / dark"], ["F11", "Full screen (Escape leaves it)"]]

function PowerSettings() {
  const { data, error, loading, reload } = useCall<{ name: string | null; active: boolean; ready: boolean; installing: boolean }>("gpu_status")
  return <Section title="Speed & power">
    {error ? <ErrorState error={error} retry={reload} /> : loading ? <Loading rows={2} /> : <Panel className="flex-row flex-wrap items-center justify-between gap-3">
      <div><p className="font-medium">Graphics acceleration</p><p className="text-sm text-muted-foreground">{data?.name ?? "No NVIDIA GPU detected"}</p></div>
      <Pill tone={data?.active ? "good" : "idle"}>{data?.installing ? "Installing" : data?.active ? "Active" : data?.ready ? "Ready after restart" : "Inactive"}</Pill>
    </Panel>}
  </Section>
}

export default function Settings({ embedded = false }: Partial<PageProps> & { embedded?: boolean } = {}) {
  const { app, state, refresh } = useApp()
  const windowState = useWindowState()
  const [windowBusy, setWindowBusy] = useState(false)
  const [section, setSection] = useState("general")
  const [sessionNotice, setSessionNotice] = useState(() => localStorage.getItem("cf-session-notice") !== "0")
  const toggleFullScreen = async () => {
    if (!app || windowBusy) return
    setWindowBusy(true)
    try { await call("win_fullscreen") } catch (e) { toast.error((e as Error).message) } finally { setWindowBusy(false) }
  }
  const [dark, setDark] = useState(document.documentElement.classList.contains("dark"))
  const [textSize, setTextSizeState] = useState(() => localStorage.getItem("cf-text-size") ?? "default")
  const [deckLayout, setDeckLayoutState] = useState(() => localStorage.getItem("cf-deck-layout") ?? "2")
  const [motionPreference, setMotionPreference] = useState(() => localStorage.getItem("cf-motion") ?? "system")
  const [timeFormat, setTimeFormat] = useState(() => localStorage.getItem("cf-time-format") ?? "24")
  const applyPreference = (key: string, value: string) => { localStorage.setItem(key, value); window.dispatchEvent(new Event("cf-ui-preferences")) }

  const setTextSize = (s: string) => { applyPreference("cf-text-size", s); setTextSizeState(s); document.documentElement.classList.toggle("large-text", s === "large") }
  const setDeckLayout = (s: string) => { applyPreference("cf-deck-layout", s); setDeckLayoutState(s) }

  useEffect(() => { const o = new MutationObserver(() => setDark(document.documentElement.classList.contains("dark"))); o.observe(document.documentElement, { attributes: true }); return () => o.disconnect() }, [])
  const theme = (d: boolean) => { document.documentElement.classList.toggle("dark", d); localStorage.setItem("cf-theme", d ? "dark" : "light"); call("set_theme", d ? "dark" : "light").catch(() => {}) }
  const resetAppearance = () => {
    theme(false); setTextSize("default"); setDeckLayout("2"); setMotionPreference("system"); applyPreference("cf-motion", "system"); setTimeFormat("24"); applyPreference("cf-time-format", "24")
    toast.success("Appearance defaults restored")
  }
  const assets = useCall<Assets>("assets")
  return (
    <div className="crown-settings max-w-5xl space-y-6">
      {!embedded && <PageHeader title="Settings" description="Appearance, display performance, local notices and device diagnostics." />}
      <nav aria-label="Settings sections" className="crown-settings-nav flex flex-wrap gap-2">
        {[["general", "General"], ["performance", "Performance"], ["notifications", "Notifications"], ["playing", "Playing"], ["hotkeys", "Hotkeys"], ["updates", "Updates"], ["advanced", "Advanced"], ["access", "Access"], ["leaderboard", "Leaderboard"], ["streamer", "Streamer Mode"]].map(([id, label]) => <button key={id} type="button" className="crown-pill" aria-pressed={section === id} onClick={() => { setSection(id); document.getElementById(`settings-${id}`)?.scrollIntoView({ block: "start" }) }}>{label}</button>)}
      </nav>
      <Section title="General" id="settings-general" description="Preferences are saved on this device." actions={<Button variant="outline" size="sm" onClick={resetAppearance}>Reset appearance</Button>}>
        <Panel className="flex-row items-center justify-between">
          <label htmlFor="play-language">Play &amp; Decks language / اللغة</label>
          <select id="play-language" className="rounded border bg-background p-2" value={state?.language ?? "en"} disabled={!app}
            onChange={(event) => { void call("set_language", event.target.value).then(refresh).catch((e) => toast.error(String(e))) }}>
            <option value="ar">العربية</option><option value="en">English</option>
          </select>
        </Panel>
        <Panel className="flex-row items-center gap-4">
          <div className="flex-1"><div className="text-[13.5px] font-medium">Theme</div><div className="text-[12.5px] text-muted-foreground">Kept for the next start. Animations follow Windows' "reduce motion" setting.</div></div>
          <div className="inline-flex rounded-lg bg-muted p-[3px]" role="radiogroup" aria-label="Theme">
            <button type="button" role="radio" aria-checked={!dark} onClick={() => theme(false)} className={`inline-flex h-8 items-center gap-1.5 rounded-md px-3 text-[13px] ${!dark ? "bg-card shadow-sm" : "text-muted-foreground"}`}><Sun className="size-4" /> Light</button>
            <button type="button" role="radio" aria-checked={dark} onClick={() => theme(true)} className={`inline-flex h-8 items-center gap-1.5 rounded-md px-3 text-[13px] ${dark ? "bg-card shadow-sm" : "text-muted-foreground"}`}><Moon className="size-4" /> Dark</button>
          </div>
        </Panel>
        <Panel className="flex-row items-center gap-4">
          <div className="flex-1"><div className="text-[13.5px] font-medium">Text size</div></div>
          <div className="inline-flex rounded-lg bg-muted p-[3px]" role="radiogroup" aria-label="Text size">
            <button type="button" role="radio" aria-checked={textSize === "default"} onClick={() => setTextSize("default")} className={`inline-flex h-8 items-center gap-1.5 rounded-md px-3 text-[13px] ${textSize === "default" ? "bg-card shadow-sm" : "text-muted-foreground"}`}>Default</button>
            <button type="button" role="radio" aria-checked={textSize === "large"} onClick={() => setTextSize("large")} className={`inline-flex h-8 items-center gap-1.5 rounded-md px-3 text-[13px] ${textSize === "large" ? "bg-card shadow-sm" : "text-muted-foreground"}`}>Large</button>
          </div>
        </Panel>
        <Panel className="flex-row items-center gap-4">
          <div className="flex-1"><div className="text-[13.5px] font-medium">Deck layout</div><div className="text-[12.5px] text-muted-foreground">How your 8 cards show on Play and Decks.</div></div>
          <div className="inline-flex rounded-lg bg-muted p-[3px]" role="radiogroup" aria-label="Deck layout">
            <button type="button" role="radio" aria-checked={deckLayout === "1"} onClick={() => setDeckLayout("1")} className={`inline-flex h-8 items-center gap-1.5 rounded-md px-3 text-[13px] ${deckLayout === "1" ? "bg-card shadow-sm" : "text-muted-foreground"}`}>1 row</button>
            <button type="button" role="radio" aria-checked={deckLayout === "2"} onClick={() => setDeckLayout("2")} className={`inline-flex h-8 items-center gap-1.5 rounded-md px-3 text-[13px] ${deckLayout === "2" ? "bg-card shadow-sm" : "text-muted-foreground"}`}>2 rows</button>
          </div>
        </Panel>
        <Panel className="flex-row flex-wrap items-center justify-between gap-3">
          <div><p className="font-medium">Motion</p><p className="text-sm text-muted-foreground">Reduce interface animations and transitions.</p></div>
          <Seg label="Motion" value={motionPreference} set={(v) => { setMotionPreference(v); applyPreference("cf-motion", v) }} items={[{ k: "system", n: "Match Windows" }, { k: "reduced", n: "Reduced" }, { k: "full", n: "Full" }]} />
        </Panel>
        <Panel className="flex-row flex-wrap items-center justify-between gap-3">
          <div><p className="font-medium">Time format</p><p className="text-sm text-muted-foreground">Display format for dated match history entries.</p></div>
          <Seg label="Time format" value={timeFormat} set={(v) => { setTimeFormat(v); applyPreference("cf-time-format", v) }} items={[{ k: "12", n: "7:30 PM" }, { k: "24", n: "19:30" }]} />
        </Panel>
        <Panel className="flex-row items-center justify-between gap-3"><div><p className="font-medium">Full screen</p><p className="text-sm text-muted-foreground">Change the actual desktop window, or press F11.</p></div><button type="button" className="crown-switch" role="switch" aria-label="Full screen" aria-checked={windowState.fullscreen} disabled={!app || windowBusy} onClick={() => void toggleFullScreen()}><span aria-hidden /></button></Panel>
      </Section>
      <Section title="Display performance" id="settings-performance"><FrameDiagnostics /></Section>
      {app && <PowerSettings />}
      <Section title="Notifications" id="settings-notifications"><Panel className="gap-3"><div className="flex items-center justify-between gap-3"><div><p className="font-medium">Notice when a session ends</p><p className="text-sm text-muted-foreground">Show a local notification. Errors and critical notices stay enabled.</p></div><button type="button" className="crown-switch" role="switch" aria-label="Notice when a session ends" aria-checked={sessionNotice} onClick={() => { const next = !sessionNotice; setSessionNotice(next); applyPreference("cf-session-notice", next ? "1" : "0") }}><span aria-hidden /></button></div><div className="flex items-center justify-between gap-3"><p className="text-sm text-muted-foreground">External notification delivery is not configured.</p><Button variant="outline" size="sm" onClick={() => toast.message("Crownlab notification test", { description: "Local notifications are working in this window." })}>Test notification</Button></div></Panel></Section>
      <Section title="Playing" id="settings-playing" description="Unavailable options are clearly marked; no inactive controls pretend to change session behavior.">
        <Panel className="gap-0 divide-y divide-border">
          {[["Switch mode to match the deck", "Not connected to session logic."], ["Auto-replay challenge", "Not available in this build."], ["Remember my last limits", "Not connected to session limits."]].map(([label, detail]) =>
            <div key={label} className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
              <div><p className="text-[13.5px] font-medium">{label}</p><p className="text-[12.5px] text-muted-foreground">{detail}</p></div>
              <Pill tone="idle">Unavailable</Pill>
            </div>)}
        </Panel>
      </Section>
      <Section title="Hotkeys" id="settings-hotkeys">
        <Panel className="gap-2.5">
          {KEYS.map(([k, v]) => <div key={k} className="flex items-center gap-3 text-[13px]"><Keyboard className="size-4 text-muted-foreground" /><kbd className="min-w-24 rounded border bg-muted px-2 py-0.5 text-center text-[12px] font-medium">{k}</kbd><span className="text-muted-foreground">{v}</span></div>)}
        </Panel>
      </Section>
      <Section title="Updates & component versions" id="settings-updates" description="Statuses: Available, Compatible, Verified, Unsupported, Update required, Not tested.">
        <Versions />
      </Section>
      <Section title="Advanced tools" id="settings-advanced" description="The complete engineering screens: every option of the bot, logs and diagnostics.">
        <Panel className="flex-row flex-wrap gap-2">
          <Button variant="outline" disabled={!app} onClick={() => void call("open_workbench", "settings").catch((e) => toast.error(String(e)))}><Wrench /> Bot settings & diagnostics</Button>
          <Button variant="outline" disabled={!app} onClick={() => void call("open_workbench", "live").catch((e) => toast.error(String(e)))}><ExternalLink /> Live view</Button>
        </Panel>
      </Section>
      <Section title="Card pictures" description="Shown in the interface only. The pictures vision and training use are separate and unchanged.">
        {assets.error ? <ErrorState error={assets.error} /> : assets.loading || !assets.data ? <Loading rows={2} /> : (
          <Panel className="gap-3 text-[13px]">
            <div className="flex flex-wrap items-center gap-2">
              <Pill tone={assets.data.verify.bad.length ? "bad" : "good"}><ImageIcon className="size-3.5" />{assets.data.verify.pictures - assets.data.verify.bad.length} / {assets.data.verify.pictures} pictures match their checksum</Pill>
              <Pill>{assets.data.manifest.missing_forms.length} forms without their own picture</Pill>
              <Pill>built {assets.data.manifest.built}</Pill>
            </div>
            <p className="text-muted-foreground">{assets.data.manifest.licence}</p>
            <p className="font-mono text-[11.5px] text-muted-foreground">{assets.data.manifest.source} @ {assets.data.manifest.source_commit.slice(0, 10)}</p>
          </Panel>
        )}
      </Section>
      <Section title="Access" id="settings-access"><Panel className="gap-2"><p className="font-medium">Model service access</p><Pill tone="idle">{state?.memory_backend?.access.enabled ? "Configured" : state?.memory_backend ? "Disabled" : "Not checked"}</Pill><p className="text-sm text-muted-foreground">{state?.memory_backend?.access.reason ?? "Open Crownlab on Windows to check local access status."}</p><p className="text-sm text-muted-foreground">Use only a service and model you are authorized to access.</p></Panel></Section>
      <Section title="Leaderboard" id="settings-leaderboard"><Panel className="gap-2"><div className="flex items-center justify-between gap-3"><p className="font-medium">Public rankings</p><Pill tone="idle">Not connected</Pill></div><p className="text-sm text-muted-foreground">A Crownlab leaderboard service is not configured. No results are published from this section.</p></Panel><LocalSummary /></Section>
      <Section title="Streamer Mode" id="settings-streamer"><Panel className="gap-2"><div className="flex items-center justify-between gap-3"><p className="font-medium">OBS overlay</p><Pill tone="idle">Not configured</Pill></div><p className="text-sm text-muted-foreground">A live streaming overlay integration is not configured in this build.</p></Panel><LocalSummary overlay /></Section>
      <Section title="Privacy and fair play">
        <Panel className="flex-row items-start gap-3">
          <ShieldCheck className="mt-0.5 size-5 shrink-0 text-primary" />
          <div className="text-[13px] text-muted-foreground">Crownlab includes screen observation and an optional read-only memory observation backend. Screen-based model input remains screen-derived. Remote access requires explicit configuration and valid authorization. Crownlab is not affiliated with, endorsed by or representative of Supercell.</div>
        </Panel>
      </Section>
    </div>
  )
}
