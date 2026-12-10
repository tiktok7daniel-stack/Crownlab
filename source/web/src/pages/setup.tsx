// Setup: preparation checklist and device diagnostics. General preferences live on the separate Settings route.
import { lazy, Suspense, useEffect, useMemo, useRef, useState } from "react"
import { AnimatePresence, motion } from "motion/react"
import { toast } from "sonner"
import {
  ArrowRight, Check, Layers, Loader2, Lock, Play, RefreshCw, ScanEye, TabletSmartphone, Wand2, X,
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { type EmulatorCopy } from "@/components/cf/emulator-choices"
import { SessionStatus } from "@/components/cf/session-status"
import { DeckStrip, Loading, Panel } from "@/components/cf/kit"
import { useApp } from "@/lib/app-state"
import { call, inApp } from "@/lib/bridge"
import { ACTIVE, CONFIRM, deckReceipt, readDeckValue, type SelectedDeck } from "@/lib/deck-workspace"
import { useCall } from "@/lib/use-call"
import type { DeckPicture } from "@/lib/types"
import type { PageProps } from "@/lib/nav"

const Device = lazy(() => import("@/pages/device"))

type MuMuCopy = EmulatorCopy & { boot_ready?: boolean; root_status?: string; root_shell?: boolean | null; connection?: string; device_id?: string | null; chosen?: boolean; manager_running?: boolean | null; manager_android_started?: boolean | null }
type State = "pass" | "todo" | "wait" | "fail" | "idle" | "busy"
type Step = { key: string; title: string; state: State; summary: string; detail?: string; version?: string | null; version_code?: number | null; module_files_present?: number; module_files_expected?: number; helper_files_present?: number; observer_files_present?: boolean; screenshot_verified?: boolean; live_memory_verified?: boolean }
type Answer = { steps: Step[]; devices: MuMuCopy[]; installed: { emulator: string; name: string; copies: number; error?: string }[]
  chosen: { emulator: string; index: number | string; name: string; title: string } | null; checked_at: string
  manager?: string | null; manager_version?: string | null; discovery_error?: string;
  preview?: { source: string; size: [number, number]; url: string } | null }

const PLAN: [string, string, string][] = [
  ["emulator", "MuMu Player", "Not checked yet."], ["device", "Dedicated emulator", "Not checked yet."],
  ["android", "Android 12 or 15", "Not checked yet."], ["display", "Display and root", "Not checked yet."],
  ["game", "Clash Royale", "Not checked yet."], ["observer", "Observer helpers", "Not checked yet."],
  ["deck", "Your deck", "Not checked yet."], ["ready", "Readiness", "Not checked yet."],
]
const WORD: Record<State, string> = { pass: "Passed", todo: "Your turn", wait: "Waiting", fail: "Fix this", idle: "To do", busy: "Checking" }
const DISPLAY_PROFILE = [1080, 1920, 270] as const
const REFERENCE_BUILD = 172612006 // Historical version from the supplied reference package; not a current compatibility claim.
type SetupTab = "setup" | "device"
const SETUP_TABS: { key: SetupTab; label: string; detail: string }[] = [
  { key: "setup", label: "Game setup", detail: "Prepare and verify the selected MuMu device in eight steps." },
  { key: "device", label: "Devices", detail: "Choose the dedicated emulator and inspect connected devices." },
]

function SetupShell({ go, tab }: PageProps & { tab: SetupTab }) {
  const active = SETUP_TABS.find(item => item.key === tab)!
  return (
    <div className="space-y-5">
      <SessionStatus />
      <div className="space-y-2">
        <h1 className="text-[clamp(1.5rem,2.4vw,2rem)] font-semibold tracking-[-0.025em]">Setup</h1>
        <p className="text-[13.5px] text-muted-foreground">Prepare your device and verify that Crownlab is ready.</p>
        <nav className="flex flex-wrap gap-2 border-b pb-3" aria-label="Setup sections">
          {SETUP_TABS.map(item => (
            <button key={item.key} type="button" className="crown-pill"
              aria-pressed={tab === item.key} aria-current={tab === item.key ? "page" : undefined}
              onClick={() => go(item.key)}>{item.label}</button>
          ))}
        </nav>
        <p className="text-sm text-muted-foreground">{active.detail}</p>
      </div>
      <Suspense fallback={<Loading rows={5} />}>
        {tab === "setup" && <Checks go={go} />}
        {tab === "device" && <Device />}
      </Suspense>
    </div>
  )
}

export default function Setup(props: PageProps) {
  return <SetupShell {...props} tab="setup" />
}

export function SetupDevices(props: PageProps) {
  return <SetupShell {...props} tab="device" />
}

function Checks({ go }: PageProps) {
  const { app, state, refresh } = useApp()
  const scope = JSON.stringify([state?.account ?? "", state?.device?.emulator ?? "", state?.device?.index ?? ""])
  const scopeRef = useRef(scope)
  scopeRef.current = scope
  const checking = useRef(false)
  const attemptedScope = useRef<string | null>(null)
  const [rawAnswer, setAnswer] = useState<Answer | null>(null)
  const [answerScope, setAnswerScope] = useState("")
  const answer = answerScope === scope ? rawAnswer : null
  const [checkError, setCheckError] = useState("")
  const [busy, setBusy] = useState(false)
  const [action, setAction] = useState("")
  const actionRef = useRef(false)
  const [autoMessage,setAutoMessage] = useState("")
  const [display, setDisplay] = useState(DISPLAY_PROFILE.map(String))
  const [previewError, setPreviewError] = useState(false)
  const [previewAccount, setPreviewAccount] = useState<string | null>(null)
  const [shown, setShown] = useState(0)
  const [open, setOpen] = useState<string | null>(null)
  const [legacyActive] = useState(() => readDeckValue<SelectedDeck>(ACTIVE))
  const active = state?.active_deck ?? legacyActive
  const backend = state?.decks.find((d) => d.index === state.deck_index)
  const deck = active ?? (backend ? { name: backend.name, cards: backend.cards, playable: true } : null)
  const confirmed = Boolean(state?.device && deck?.cards.length === 8 &&
    localStorage.getItem(CONFIRM) === deckReceipt(state.account, state.device, deck.cards))
  const preview = previewAccount === state?.account && answer?.chosen &&
    answer.chosen.emulator === state?.device?.emulator &&
    String(answer.chosen.index) === String(state?.device?.index) ? answer.preview : null
  const pictures = useCall<{ pictures: DeckPicture[] }>("deck_pictures", deck?.cards ?? [])

  const check = async (preview = false) => {
    if (checking.current) return
    checking.current = true
    const requestedScope = scope
    attemptedScope.current = requestedScope
    setBusy(true); setShown(0); setPreviewError(false); setCheckError(""); setAnswer(null)
    try {
      const result = await call<Answer>("setup_check", state?.account ?? "", ...(preview ? [true] : []))
      if (scopeRef.current !== requestedScope) return
      setAnswerScope(requestedScope); setAnswer(result)
      setPreviewAccount(preview ? state?.account ?? null : null)
      setPreviewError(preview && !result.preview)
      refresh()
      return result
    } catch (e) { if (scopeRef.current === requestedScope) { setCheckError((e as Error).message); toast.error("Check failed", { description: (e as Error).message }) } }
    finally { checking.current = false; setBusy(false) }
  }
  useEffect(() => { setOpen(null); setCheckError(""); setPreviewError(false) }, [scope])
  useEffect(() => {
    if (!busy && !action && inApp() && attemptedScope.current !== scope) void check()
  }, [scope, busy, action, state?.account])           // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {                                                     // the results arrive one after the other
    if (!answer || shown >= 8) return
    const id = window.setTimeout(() => setShown((n) => n + 1), 70)
    return () => window.clearTimeout(id)
  }, [answer, shown])

  const perform = async (name: string, ...args: unknown[]) => {
    if (checking.current || actionRef.current || !app) return
    actionRef.current=true
    setAction(name); setCheckError(""); setAutoMessage("")
    try {
      const result = await call<{ok?: boolean; error?: string; cancelled?: boolean; step?: string; message?: string}>(name, ...args)
      if (result?.error || (result?.ok === false && !result?.cancelled && !result?.step)) throw new Error(result.error || "Setup action did not complete.")
      if (["setup_apply_display", "setup_open_mumu", "setup_locate_mumu", "select_emulator"].includes(name) && !result?.cancelled && result?.ok !== true) throw new Error("Setup action was not confirmed.")
      if (!result?.cancelled) {
        refresh(); const fresh=await check()
        if (result?.step) {
          const first=fresh?.steps.find(s=>s.state!== "pass")?.key
          setOpen(first || result.step); setAutoMessage(result.message || "")
        }
      }
    } catch (e) { setCheckError(String(e)); toast.error(String(e)) }
    finally { actionRef.current=false; setAction("") }
  }
  useEffect(() => {
    if (!app || busy || action || state?.running || state?.analyzing || !answer?.chosen) return
    const id = window.setInterval(() => { if (document.visibilityState === "visible" && !actionRef.current && !checking.current) void check() }, 20000)
    return () => window.clearInterval(id)
  }, [app, busy, action, answer, state?.running, state?.analyzing])
  const steps = useMemo<Step[]>(() => {
    const fresh = answerScope === scope ? answer : null
    const base = PLAN.map(([key, title, summary]) => fresh?.steps.find((s) => s.key === key)
      ?? { key, title, state: "idle" as State, summary })
    const deckOk = Boolean(deck && deck.cards.length === 8)
    base[6] = { key: "deck", title: "Your deck", state: deckOk && deck?.playable && confirmed ? "pass" : "todo",
      summary: !deckOk ? "No deck chosen yet." : !deck?.playable ? "Choose a model that supports this deck."
        : confirmed ? `Deck confirmed: ${deck.name}.` : `Confirm ${deck.name} in Play.`,
      detail: deckOk ? "Before the first battle, set the same deck in Clash Royale and confirm it in Play." : "Pick a deck in Decks and press Save and use." }
    const before = base.slice(0, 7).every((s) => s.state === "pass")
    const model = app ? Boolean(state?.model && !state.model_problem) : false
    base[7] = { key: "ready", title: "Readiness", state: !fresh || shown < 6 ? "idle" : before && model ? "pass" : model ? "wait" : "todo",
      summary: !fresh || shown < 6 ? "Not checked yet." : before && model ? "Setup inventory and screen checks passed. Live memory is not verified." : !model
        ? (state?.model_problem ? `AI model: ${state.model_problem}` : "No AI model is ready.") : "Waiting for the checks above.",
      detail: "These checks report local setup status only. Root detection, a screenshot, and helper files do not establish live memory access, gameplay compatibility, or model accuracy." }
    return base.map((s, i) => busy ? { ...s, state: "busy" as State } : i < shown || i >= 6 ? s : { ...s, state: "idle" as State })
  }, [answer, answerScope, scope, busy, shown, deck?.name, deck?.cards.length, deck?.playable, confirmed, app, state?.model, state?.model_problem])
  const passed = steps.filter((s) => s.state === "pass").length
  const first = steps.find((s) => s.state !== "pass")?.key ?? "ready"
  const current = steps.find((s) => s.key === (open ?? first)) ?? steps[0]
  const index = steps.indexOf(current)
  const locked = busy || Boolean(action) || !app || Boolean(state?.running || state?.analyzing)
  const selected = answerScope === scope && answer?.chosen ? answer.devices.find(d => d.emulator === answer.chosen?.emulator && String(d.index) === String(answer.chosen?.index)) : undefined

  const displayRows = [
    { label: "Resolution", needed: `${DISPLAY_PROFILE[0]} × ${DISPLAY_PROFILE[1]}`, value: selected?.size?.join(" × "), match: selected?.size ? selected.size[0] === DISPLAY_PROFILE[0] && selected.size[1] === DISPLAY_PROFILE[1] : null },
    { label: "DPI", needed: String(DISPLAY_PROFILE[2]), value: selected?.dpi, match: selected?.dpi == null ? null : Number(selected.dpi) === DISPLAY_PROFILE[2] },
    { label: "RAM", needed: "Report available", value: selected?.ram_mb == null ? null : selected.ram_mb + " MiB", match: null },
    { label: "Root", needed: "Status only", value: selected?.root_status, match: null },
    { label: "Android", needed: "12 or 15", value: selected?.android, match: selected?.android == null ? null : /^(12|15)(?:\.|$)/.test(String(selected.android)) },
    { label: "Hyper-V", needed: "Not required by this check", value: "Not checked", match: null },
  ]
  const validDisplay = display.length === DISPLAY_PROFILE.length && display.every((x, i) => /^\d+$/.test(x) && Number(x) === DISPLAY_PROFILE[i])

  return (
    <div className="crown-reference-setup @container max-w-[1400px] space-y-6">
      <section id="game-setup" className="space-y-2 scroll-mt-4">
        <h2 className="text-xs font-semibold uppercase tracking-[.13em] text-muted-foreground">Game setup</h2>
        <p className="text-sm text-muted-foreground">Check the selected emulator, installed game and local components. Each step reports the result from this PC.</p>
      </section>
      <div className="flex flex-wrap items-center justify-between gap-3 border-b pb-4">
        <div className="min-w-0">
          <h3 className="text-sm font-semibold">Game target</h3>
          <p className="text-sm text-muted-foreground">{state?.device?.emulator === "mumu" ? "Selected MuMu Android emulator." : "Choose a MuMu device to begin setup."}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded-full border bg-muted px-4 py-2 text-sm font-medium">MuMu Emulator</span>
          <Button variant="outline" className="rounded-full" onClick={() => go("device")}>Devices</Button>
        </div>
      </div>
      <div className="crown-setup-automation flex flex-wrap items-center gap-4 border-y py-4">
        <Button size="lg" onClick={() => void perform("setup_auto_mumu")} disabled={locked} className="crown-cta">
          {action === "setup_auto_mumu" ? <Loader2 className="animate-spin" /> : <Wand2 />}{action === "setup_auto_mumu" ? "Setting up…" : "Set up everything"}
        </Button>
        <p className="min-w-0 flex-1 text-sm text-muted-foreground">Checks MuMu, opens the selected device when needed, and stops when you need to choose a device, approve settings or complete a manual step.</p>
      </div>
      {!app && <p role="status" className="rounded-lg border p-3 text-sm text-muted-foreground">Desktop connection is unavailable. Open Crownlab on Windows to check or change emulator settings.</p>}
      {autoMessage && <p role="status" className="text-sm text-muted-foreground">{autoMessage}</p>}
      {checkError && <p role="alert" className="rounded-lg border border-destructive/40 p-3 text-sm text-destructive">Check failed: {checkError}</p>}

      <div className="flex items-center gap-3" aria-live="polite">
        <div className="crown-progress" role="progressbar" aria-valuemin={0} aria-valuemax={8} aria-valuenow={passed} aria-label="Checks passed">
          <motion.span initial={false} animate={{ scaleX: passed / 8 }} style={{ width: "100%", originX: 0 }} transition={{ type: "spring", stiffness: 160, damping: 26 }} />
        </div>
        <span className="shrink-0 text-[13px] text-muted-foreground tabular">{passed} of 8 steps done</span>
      </div>

      <div className="grid min-w-0 gap-6 @min-[850px]:grid-cols-[minmax(220px,30%)_minmax(0,1fr)]">
        <ol className="crown-steps grid min-w-0 grid-cols-1 content-start gap-1.5 @min-[460px]:grid-cols-2 @min-[650px]:grid-cols-3 @min-[850px]:grid-cols-1" aria-label="Setup checks">
          {steps.map((s, i) => {
            return <li key={s.key}>
              <button type="button" className="crown-step" data-state={s.state} aria-current={s.key === current.key ? "step" : undefined}
                onClick={() => setOpen(s.key)}>
                <span className="crown-step-mark" aria-hidden>
                  <AnimatePresence mode="wait" initial={false}>
                    {s.state === "pass" ? <motion.span key="ok" initial={{ scale: 0.4, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} exit={{ scale: 0.4, opacity: 0 }}
                      transition={{ type: "spring", stiffness: 600, damping: 26 }}><Check className="size-3.5" strokeWidth={3} /></motion.span>
                      : s.state === "busy" ? <motion.span key="busy" initial={{ opacity: 0 }} animate={{ opacity: 1 }}><Loader2 className="size-3.5 animate-spin" /></motion.span>
                      : s.state === "fail" ? <motion.span key="bad" initial={{ scale: 0.4 }} animate={{ scale: 1 }}><X className="size-3.5" strokeWidth={3} /></motion.span>
                      : <motion.span key="n" initial={{ opacity: 0 }} animate={{ opacity: 1 }}>{i + 1}</motion.span>}
                  </AnimatePresence>
                </span>
                <span className="min-w-0 text-left">
                  <span className="block text-[15px] font-medium">{s.title}</span>
                  <span className="block text-[14px] leading-relaxed text-muted-foreground">{s.state === "busy" ? "Checking…" : s.summary}</span>
                </span>
              </button>
            </li>
          })}
        </ol>

        <AnimatePresence mode="wait" initial={false}>
          <motion.section key={current.key} initial={{ opacity: 0, x: 6 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -6 }}
            transition={{ duration: 0.13, ease: [0.22, 1, 0.36, 1] }} className="crown-step-panel min-w-0 self-start" aria-busy={busy || Boolean(action)} aria-label={current.title}>
            <div className="flex flex-wrap items-center gap-2 text-[12.5px]">
              <span className="text-muted-foreground tabular">Step {index + 1} of 8</span>
              <span className="crown-state" data-state={current.state}>{WORD[current.state]}</span>
            </div>
            <h2 className="mt-3 text-[22px] font-semibold tracking-[-0.01em]">{current.title}</h2>
            <p className="mt-2 max-w-[68ch] text-[14.5px] leading-relaxed">{current.state === "busy" ? "Checking…" : current.summary}</p>
            {current.detail && <p className="mt-1.5 max-w-[68ch] text-[13.5px] leading-relaxed text-muted-foreground">{current.detail}</p>}

            {current.key === "emulator" && answer && <ul className="mt-4 flex flex-wrap gap-2">
              {answer.installed.filter(i => i.emulator === "mumu").map((i) => <li key={i.emulator} className="crown-chip" data-tone={i.copies ? "good" : "idle"}>
                {i.name} · {i.copies} {i.copies === 1 ? "copy" : "copies"}</li>)}
              {!answer.installed.length && <li className="text-[13px] text-muted-foreground">None found.</li>}
            </ul>}

            {current.key === "emulator" && <div className="mt-4 space-y-3">
              <p className="text-sm leading-relaxed text-muted-foreground">Install MuMu from its official publisher if it is missing. If it is already installed, use Locate MuMu to select the manager, or Load MuMu to refresh the installation check.</p>
              <dl className="crown-setup-facts"><dt>Installation</dt><dd>{answer?.manager || "Not detected"}</dd><dt>MuMu version</dt><dd>{answer?.manager_version || "Not verified"}</dd></dl>
              <div className="flex flex-wrap gap-2"><Button disabled={locked} onClick={() => void perform("setup_locate_mumu")}>Locate MuMu</Button><Button variant="outline" disabled={locked} onClick={() => void check()}>{busy ? "Loading MuMu…" : "Load MuMu"}</Button><Button variant="outline" disabled={locked} onClick={() => void perform("setup_download_mumu")}>Download MuMu</Button></div>
              {answer?.discovery_error && <p role="status" className="text-sm text-muted-foreground">{answer.discovery_error}</p>}
            </div>}
            {current.key === "device" && <div className="mt-4 space-y-3">
              {(answer?.devices ?? []).map(d => <div key={d.index} className="crown-copy" data-chosen={d.chosen || undefined}>
                <TabletSmartphone className="size-5 text-primary" /><div className="min-w-0 flex-1"><div className="font-medium">{d.title}</div><div className="text-xs text-muted-foreground">Instance {d.index} · {d.android ? "Android "+d.android+" · " : ""}{d.connection || (d.manager_running === null ? "Unknown" : d.running ? "Running" : "Stopped")}{d.root_shell === true ? " · Root shell" : d.root_shell === false ? " · Non-root shell" : ""}</div></div>
                {d.chosen ? <span className="crown-chip" data-tone="info">Dedicated</span> : <Button size="sm" variant="outline" disabled={locked || !state?.account} onClick={() => void perform("select_emulator","mumu",d.index)}>Choose</Button>}
              </div>)}
              {!answer?.devices.length && <p className="text-sm text-muted-foreground">No MuMu device found.</p>}
              <Button disabled={locked || !answer?.chosen} onClick={() => void perform("setup_open_mumu")}>Open emulator</Button>
              <Button variant="outline" disabled={locked} onClick={() => void check()}>Refresh devices</Button>
              {action === "setup_open_mumu" && <p role="status">Waiting for the selected Android device…</p>}
            </div>}
            {current.key === "game" && <ol className="mt-4 list-decimal space-y-1 pl-5 text-sm leading-relaxed">
              <li>Open the selected emulator.</li>
              <li>Install the game from Google Play if needed, and sign in yourself.</li>
              <li>Return here and choose Check game to refresh the detected status.</li>
            </ol>}
            {current.key === "game" && <dl className="crown-setup-facts mt-5">
              <dt>Package detection</dt><dd>{selected?.game_package_status === "installed" ? "Installed" : selected?.game_package_status === "missing" ? "Not installed" : "Not verified"}</dd>
              <dt>Game process</dt><dd>{selected?.game_process_status === "running" ? "Running" : selected?.game_process_status === "not_detected" ? "Not detected" : selected?.game_process_status === "not_installed" ? "Not installed" : "Not verified"}</dd>
              <dt>Game foreground</dt><dd>{selected?.game_foreground === true ? "Verified" : selected?.game_foreground === false ? "Not in foreground" : "Not verified"}</dd>
              <dt>Installed version</dt><dd>{selected?.game_version ?? "Not detected"}</dd>
              <dt>Installed build code</dt><dd>{selected?.game_version_code ?? "Not detected"}</dd>
              <dt>Historical reference build</dt><dd>{REFERENCE_BUILD}</dd>
              <dt>Build comparison</dt><dd>{selected?.game_version_code == null ? "Not checked" : selected.game_version_code === REFERENCE_BUILD ? "Matches reference" : "Different from reference"}</dd>
              <dt>Last package update</dt><dd>{selected?.game_updated ?? "Not detected"}</dd>
            </dl>}
            {current.key === "game" && <p className="mt-3 text-xs text-muted-foreground">The reference is from the supplied package, not the latest published release. A match does not establish runtime compatibility.</p>}
            {current.key === "android" && <dl className="crown-setup-facts mt-5">
              <dt>Android</dt><dd>{selected?.android ?? "Not detected"}</dd><dt>CPU architecture</dt><dd>{selected?.abi ?? "Not detected"}</dd>
              <dt>Display</dt><dd>{selected?.size?.join(" × ") ?? "Not detected"}</dd><dt>Density</dt><dd>{selected?.dpi ?? "Not detected"}</dd><dt>Guest memory (MiB)</dt><dd>{selected?.ram_mb ?? "Not detected"}</dd><dt>ADB connection</dt><dd>{selected?.connection || "Not checked"}</dd><dt>Device ID</dt><dd>{selected?.device_id || "Not verified"}</dd><dt>Root status (ADB shell)</dt><dd>{selected?.root_status || "Not checked"}</dd>
            </dl>}

            {current.key === "android" && <div className="mt-5 flex flex-wrap gap-2"><Button disabled={locked || !answer?.chosen} onClick={() => void perform("setup_open_mumu")}>Prepare Android</Button><Button variant="outline" disabled={locked} onClick={() => void perform("setup_android_help")}>Android help</Button></div>}
            {current.key === "display" && <div className="mt-5 space-y-3">
              <div className="overflow-x-auto">
                <table className="crown-display-compare w-full text-sm" aria-label="Display requirements">
                  <thead><tr><th scope="col">Setting</th><th scope="col">Needed</th><th scope="col">{selected?.title || "Selected device"}</th><th scope="col">Status</th></tr></thead>
                  <tbody>{displayRows.map(({ label, needed, value, match }) => <tr key={label}>
                    <th scope="row">{label}</th><td>{needed}</td><td>{value ?? "Not checked"}</td>
                    <td><span className="crown-state" data-state={match === true ? "pass" : match === false ? "fail" : "idle"}>{match === true ? "Matches" : match === false ? "Differs" : value == null || value === "Not checked" ? "Not checked" : "Reported"}</span></td>
                  </tr>)}</tbody>
                </table>
              </div>
              <p className="text-xs text-muted-foreground">Values are read from the selected device. Required profile: 1080 × 1920, 270 DPI (portrait), matching the supplied reference. Game compatibility still needs runtime validation. Root is reported, not enabled.</p>
              <div className="grid grid-cols-3 gap-2">{["Width","Height","DPI"].map((label,i) => <label key={label} className="text-sm">{label}<input type="number" min={1} value={display[i]} disabled={locked || !selected?.boot_ready} className="mt-1 w-full rounded-md border bg-background p-2" onChange={e => setDisplay(v => v.map((x,j)=>i===j?e.target.value:x))}/></label>)}</div>
              {!validDisplay && <p role="status" className="text-sm text-destructive">Required: 1080 × 1920 at 270 DPI.</p>}
              <Button disabled={locked || !selected?.boot_ready || !validDisplay} onClick={() => { if (window.confirm("Apply display settings to the selected MuMu device?")) void perform("setup_apply_display",...display.map(Number)) }}>Apply display settings</Button>
            </div>}
            {current.key === "observer" && <dl className="crown-setup-facts mt-5"><dt>Screen capture</dt><dd>{current.screenshot_verified === true ? "Verified dimensions" : current.screenshot_verified === false ? "Not verified" : "Not checked"}</dd><dt>Observer module files</dt><dd>{current.module_files_expected == null ? "Not checked" : `${current.module_files_present ?? 0}/${current.module_files_expected} present`}</dd><dt>Helper files</dt><dd>{current.helper_files_present ?? "Not checked"}</dd><dt>Live memory validation</dt><dd>Not verified by Setup — file presence only</dd></dl>}
            {current.key === "observer" && !busy && preview && <figure className="mt-4 space-y-2">
              <img src={preview.url} alt="Clash Royale on the selected emulator" className="max-h-96 max-w-full rounded-lg border object-contain" />
              <figcaption className="text-sm text-muted-foreground">{preview.source} · {preview.size.join(" × ")} · {answer?.checked_at}</figcaption>
            </figure>}
            {current.key === "observer" && previewError && <p role="status" className="mt-3 text-sm text-muted-foreground">
              Open Clash Royale in the foreground on the selected emulator, then capture again.
            </p>}
            {current.key === "deck" && deck && pictures.data && <div className="mt-4 max-w-[560px]"><DeckStrip pictures={pictures.data.pictures} size={64} /></div>}

            <div className="mt-6 flex flex-wrap items-center gap-2">
              {current.key === "observer" && app && <Button disabled={locked || !selected?.boot_ready} onClick={() => void check(true)}><ScanEye />Capture preview</Button>}

              {current.key === "deck" && <Button variant={current.state === "pass" ? "outline" : "default"} onClick={() => go("decks")}><Layers />{deck ? "Change deck" : "Choose a deck"}</Button>}
              {current.key === "deck" && deck?.playable && !confirmed && <Button onClick={() => go("play")}><Check />Confirm in Play</Button>}
              {current.key === "ready" && current.state === "pass" && <Button onClick={() => go("play")}><Play />Go to Play</Button>}
              {current.key !== "deck" && current.key !== "device" && <Button variant={current.key === "game" || current.key === "ready" ? "default" : "outline"} disabled={locked} onClick={() => void check()}><RefreshCw />{current.key === "game" ? "Check game" : current.key === "ready" ? "Check readiness" : answer ? "Check again" : "Check now"}</Button>}
              {index < 7 && <Button variant="ghost" onClick={() => setOpen(steps[index + 1].key)}>Next: {steps[index + 1].title}<ArrowRight /></Button>}
            </div>
          </motion.section>
        </AnimatePresence>
      </div>

      <Panel className="crown-note flex-row items-start gap-3">
        <Lock className="mt-0.5 size-5 shrink-0 text-primary" aria-hidden />
        <div className="text-[13.5px]"><div className="font-medium">Crownlab never asks for your passwords</div>
          <div className="text-muted-foreground">Sign in to Google and Clash Royale yourself, inside the emulator. Crownlab supports screen observation and optional read-only memory observation. Only use integrations in authorized test environments.</div></div>
      </Panel>
    </div>
  )
}

