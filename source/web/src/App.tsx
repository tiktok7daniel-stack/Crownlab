import { lazy, Suspense, useCallback, useEffect, useState, useRef, type ComponentType, type LazyExoticComponent } from "react"
import type { PageKey, PageProps } from "@/lib/nav"
import { MotionConfig, motion } from "motion/react"
import {
  Bot, Wrench, Download, Dumbbell, Cpu, FlaskConical, History, Layers, LayoutDashboard, Moon, Play, Radar, Search, Settings as SettingsIcon, TabletSmartphone,
  Sun,
} from "lucide-react"
import { CrownlabMark } from "@/components/cf/brand"
import { Toaster } from "@/components/ui/sonner"
import { toast } from "sonner"
import { usePlayLanguage } from "@/lib/play-language"
import { TooltipProvider } from "@/components/ui/tooltip"
import { Button } from "@/components/ui/button"
import {
  Sidebar, SidebarContent, SidebarFooter, SidebarGroup, SidebarGroupContent, SidebarGroupLabel, SidebarHeader,
  SidebarInset, SidebarMenu, SidebarMenuButton, SidebarMenuItem, SidebarProvider, SidebarTrigger, useSidebar,
} from "@/components/ui/sidebar"
import { Command, CommandDialog, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList } from "@/components/ui/command"
import { Dot, type Tone } from "@/components/cf/kit"
import { TitleBar } from "@/components/cf/titlebar"
import { AppStateProvider, useApp } from "@/lib/app-state"
import { call, init } from "@/lib/bridge"
import { requireOk } from "@/lib/action-confirmation"
import { Loading } from "@/components/cf/kit"

/** Page code, loaded on first use and prefetched when the window is idle after the first paint. */
const load: Record<PageKey, () => Promise<{ default: ComponentType<PageProps> }>> = {
  dashboard: () => import("@/pages/dashboard"),
  play: () => import("@/pages/play"),
  live: () => import("@/pages/live"),
  decks: () => import("@/pages/decks"),
  cards: () => import("@/pages/cards"),
  models: () => import("@/pages/models"),
  firstlight: () => import("@/pages/firstlight"),
  crforge: () => import("@/pages/crforge"),
  history: () => import("@/pages/records"),
  matches: () => import("@/pages/matches"),
  setup: () => import("@/pages/setup"),
  device: () => import("@/pages/setup").then(module => ({ default: module.SetupDevices })),
  settings: () => import("@/pages/settings"),
}
// Each route shares one import promise across lazy render, hover and idle prefetch.
const pending = new Map<PageKey, Promise<{ default: ComponentType<PageProps> }>>()
function loadPage(key: PageKey) {
  const existing = pending.get(key)
  if (existing) return existing
  const task = load[key]().catch((error: unknown) => {
    pending.delete(key)
    throw error
  })
  pending.set(key, task)
  return task
}
const pages = Object.fromEntries(Object.keys(load).map((key) => [key, lazy(() => loadPage(key as PageKey))])) as Record<PageKey, LazyExoticComponent<ComponentType<PageProps>>>
function prefetchPage(key: PageKey) {
  void loadPage(key).catch(() => {})
}
export type { PageKey }

type NavItem = { key: PageKey; name: string; icon: ComponentType<{ className?: string }> }
/** Primary navigation: gameplay, preparation, preferences, then the lab. */
export const MAIN: NavItem[] = [
  { key: "play", name: "Play", icon: Play },
  { key: "decks", name: "Decks", icon: Layers },
  { key: "matches", name: "Match history", icon: History },
  { key: "setup", name: "Setup", icon: Wrench },
  { key: "settings", name: "Settings", icon: SettingsIcon },
]
export const NAV: { group: string; items: NavItem[] }[] = [
  { group: "Research Lab", items: [
    { key: "models", name: "AI models", icon: Bot },
    { key: "firstlight", name: "Training Lab", icon: Dumbbell },
    { key: "crforge", name: "CRForge Simulator", icon: Cpu },
  ] },
  { group: "Monitoring", items: [
    { key: "dashboard", name: "Overview", icon: LayoutDashboard },
    { key: "live", name: "Live view", icon: Radar },
    { key: "history", name: "Replay analysis", icon: FlaskConical },
  ] },
]
/** Device diagnostics remain part of Setup; Settings has its own route. */
const INNER: NavItem[] = [
  { key: "device", name: "Device", icon: TabletSmartphone },
]
const SYSTEM: NavItem[] = []
const ALL = [...MAIN, ...NAV.flatMap((g) => g.items), ...INNER]
const SECTION: Partial<Record<PageKey, PageKey>> = { device: "setup" }

/** Old addresses of pages that moved (Crownlab 8.0) still lead somewhere. */
const MOVED: Record<string, PageKey> = { training: "firstlight", simulation: "crforge", replays: "history", knowledge: "history", performance: "history" }
function readPage(): PageKey {
  const h = window.location.hash.replace(/^#\/?/, "")
  if (Object.hasOwn(MOVED, h)) return MOVED[h]
  if (Object.hasOwn(pages, h)) return h as PageKey
  return "play"
}

function initialTheme(): "light" | "dark" {
  const q = new URLSearchParams(window.location.search).get("theme")
  const saved = localStorage.getItem("cf-theme")
  return (saved ?? q) === "dark" ? "dark" : "light"
}

export default function App() {
  const [motionPreference, setMotionPreference] = useState(() => localStorage.getItem("cf-motion") ?? "system")
  useEffect(() => {
    const media = window.matchMedia("(prefers-reduced-motion: reduce)")
    const apply = () => {
      document.documentElement.classList.toggle("large-text", localStorage.getItem("cf-text-size") === "large")
      document.documentElement.dataset.deckLayout = localStorage.getItem("cf-deck-layout") === "2" ? "2" : "1"
      const preference = localStorage.getItem("cf-motion") ?? "system"
      setMotionPreference(preference)
      document.documentElement.dataset.motion = preference === "reduced" || (preference !== "full" && media.matches) ? "reduced" : "full"
    }
    apply()
    window.addEventListener("cf-ui-preferences", apply)
    media.addEventListener("change", apply)
    return () => { window.removeEventListener("cf-ui-preferences", apply); media.removeEventListener("change", apply) }
  }, [])
  return (
    <MotionConfig transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }} reducedMotion={motionPreference === "reduced" ? "always" : motionPreference === "full" ? "never" : "user"}>
      <TooltipProvider delayDuration={250}>
        <AppStateProvider>
          <Shell />
          <Toaster position="bottom-right" />
        </AppStateProvider>
      </TooltipProvider>
    </MotionConfig>
  )
}

let lastNotice = 0

function Shell() {
  const [page, setPage] = useState<PageKey>(readPage)
  const [theme, setTheme] = useState(initialTheme)
  const [version, setVersion] = useState("")
  const [palette, setPalette] = useState(false)
  const [compact, setCompact] = useState(false)
  const [compactPending, setCompactPending] = useState(false)
  const switchingCompact = useRef(false)
  const [compactTab, setCompactTab] = useState<"Live" | "Session" | "Enemy">("Live")
  const { state, app } = useApp()
  const wasActive = useRef<boolean | null>(null)
  useEffect(() => {
    if (!state?.session) { wasActive.current = null; return }
    const active = state.session.active
    if (wasActive.current === true && !active && localStorage.getItem("cf-session-notice") !== "0") {
      toast.message("Session ended", { description: state.session.reason || undefined })
    }
    wasActive.current = active
  }, [state?.session?.active, state?.session?.reason, Boolean(state?.session)])
  const { rtl } = usePlayLanguage()
  useEffect(() => {
    document.documentElement.lang = rtl ? "ar" : "en"
  }, [rtl])
  useEffect(() => {
    for (const notice of state?.notices ?? []) {
      if (notice.id <= lastNotice) continue
      lastNotice = notice.id
      const show = notice.kind === "bad" ? toast.error : notice.kind === "warn" ? toast.warning : toast.message
      const text = rtl && notice.text === "Save failed" ? "الحفظ فشل" : notice.text
      show(text, notice.persistent ? { duration: Infinity, closeButton: true } : undefined)
    }
  }, [state?.notices, rtl])

  useEffect(() => { document.documentElement.classList.toggle("dark", theme === "dark") }, [theme])
  useEffect(() => {
    const sync = () => setTheme(document.documentElement.classList.contains("dark") ? "dark" : "light")
    const observer = new MutationObserver(sync)
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] })
    return () => observer.disconnect()
  }, [])
  useEffect(() => {
    init().then((i) => setVersion(i.version)).catch(() => setVersion(""))
    call("page_ready").catch(() => {})

  }, [])
  useEffect(() => {
    const onHash = () => setPage(readPage())
    window.addEventListener("hashchange", onHash)
    return () => window.removeEventListener("hashchange", onHash)
  }, [])
  const go = useCallback((p: PageKey) => {
    const target = MOVED[p] ?? p
    if (window.location.hash !== `#/${target}`) window.location.hash = `/${target}`
    setPage(target)
  }, [])
  useEffect(() => { window.cfGo = (p: string) => go(MOVED[p] ?? (Object.hasOwn(pages, p) ? p as PageKey : "dashboard")) }, [go])
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setPalette((v) => !v) }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "t") { e.preventDefault(); toggleTheme() }
      if ((e.ctrlKey || e.metaKey) && /^[1-9]$/.test(e.key)) { e.preventDefault(); const it = ALL[Number(e.key) - 1]; if (it) go(it.key) }
    }
    window.addEventListener("keydown", onKey)
    return () => window.removeEventListener("keydown", onKey)
  })
  const toggleTheme = () => {
    const next = theme === "dark" ? "light" : "dark"
    setTheme(next)
    localStorage.setItem("cf-theme", next)
    if (app) void call("set_theme", next).then(result => requireOk(result, "Desktop theme save was not confirmed.")).catch(e => toast.error(String(e)))
  }

  const Page = pages[page]
  useEffect(() => {
    // Speculative imports must not compete with first paint or navigation.
    // Hover/focus and direct navigation still load a route immediately.
    const candidates = (["play", "decks", "setup"] as const).filter((key) => key !== page && !pending.has(key))
    let stopped = false
    let idle: number | undefined
    const warm = () => {
      if (stopped || document.visibilityState !== "visible") return
      const next = candidates.shift()
      if (next && !pending.has(next)) prefetchPage(next)
      if (candidates.length && "requestIdleCallback" in window) idle = window.requestIdleCallback(warm)
    }
    const timer = window.setTimeout(() => {
      if ("requestIdleCallback" in window) idle = window.requestIdleCallback(warm)
    }, 2500)
    return () => {
      stopped = true
      window.clearTimeout(timer)
      if (idle !== undefined && "cancelIdleCallback" in window) window.cancelIdleCallback(idle)
    }
  }, [page])
  const current = ALL.find((i) => i.key === (SECTION[page] ?? page))
  void SYSTEM
  const switchCompact = async (value: boolean) => {
    if (switchingCompact.current) return false
    switchingCompact.current = true
    setCompactPending(true)
    try {
      if (app) {
        const result = await call<{ ok?: boolean; error?: string }>("win_compact", value)
        if (!result.ok) throw new Error(result.error || "Window mode unavailable")
      }
      setCompact(value)
      return true
    } catch (e) { toast.error(String(e)); return false }
    finally { switchingCompact.current = false; setCompactPending(false) }
  }
  if (compact) return (
    <div className="crown-window-shell crown-compact flex flex-col overflow-hidden" aria-busy={compactPending}>
      <TitleBar />
      <div className="flex items-center gap-2 px-4 py-2"><CrownlabMark className="size-7" /><span className="font-semibold">Crownlab</span></div>
      <div className="mx-3 grid grid-cols-3 gap-1 rounded-full bg-muted p-1" role="tablist" aria-label="Compact views">
        {(["Live", "Session", "Enemy"] as const).map((t, i, tabs) => <button type="button" key={t} role="tab" id={"compact-tab-" + t} aria-controls="compact-panel" aria-selected={compactTab === t} tabIndex={compactTab === t ? 0 : -1} onClick={() => setCompactTab(t)} onKeyDown={event => {
          const next = event.key === "ArrowRight" ? (i + 1) % tabs.length : event.key === "ArrowLeft" ? (i + tabs.length - 1) % tabs.length : event.key === "Home" ? 0 : event.key === "End" ? tabs.length - 1 : -1
          if (next >= 0) { event.preventDefault(); setCompactTab(tabs[next]); document.getElementById("compact-tab-" + tabs[next])?.focus() }
        }} className={"rounded-full py-2 text-sm focus-visible:outline-2 focus-visible:outline-ring " + (compactTab === t ? "bg-background font-semibold" : "text-muted-foreground")}>{t}</button>)}
      </div>
      <div className="flex min-h-0 flex-1 flex-col items-center gap-5 overflow-y-auto p-5 text-center" role="tabpanel" id="compact-panel" aria-labelledby={"compact-tab-" + compactTab} tabIndex={0}>
        {compactTab === "Live" && <>
          <span className="text-xs font-medium uppercase tracking-widest text-muted-foreground">Live status</span>
          <h2 className="text-xl font-semibold">{state?.running ? "Session active" : state?.can_start ? "Ready" : "Not ready to start"}</h2>
          <dl className="grid w-full grid-cols-[auto_1fr] gap-x-3 gap-y-3 text-left text-sm"><dt className="text-muted-foreground">Deck</dt><dd className="min-w-0 break-words text-right">{state?.active_deck?.name || "Not selected"}</dd><dt className="text-muted-foreground">Device</dt><dd className="min-w-0 break-words text-right">{state?.device?.emulator === "mumu" ? state.device.title || "MuMu Player" : "MuMu not selected"}</dd></dl>
          <p className="break-words text-sm text-muted-foreground" aria-live="polite">{!app ? "Desktop connection unavailable." : state?.start_reason || state?.model_problem || (state?.can_start ? "Setup checks permit starting from Play." : "Open the full window for setup.")}</p>
        </>}
        {compactTab === "Session" && <><h2 className="text-xl font-semibold">Session</h2><p>{state?.session?.active ? "Active" : "No active session"}</p><p className="text-sm text-muted-foreground">{state?.session?.reason || "No session details available."}</p></>}
        {compactTab === "Enemy" && <><h2 className="text-xl font-semibold">Enemy</h2><p className="text-sm text-muted-foreground">No verified opponent data available.</p></>}
      </div>
      <div className="space-y-2 px-4 pb-4"><Button disabled={compactPending} className="w-full rounded-full" onClick={async () => { if (await switchCompact(false)) go("play") }}>Open Play</Button><Button disabled={compactPending} variant="outline" className="w-full rounded-full" onClick={() => void switchCompact(false)}>{compactPending ? "Changing window…" : "Open full window"}</Button><div className="flex justify-between text-xs text-muted-foreground"><span>{state?.running ? "Active" : "Idle"}</span><span>{version ? "v"+version : ""}</span></div></div>
    </div>
  )
  return (
    <div className="crown-window-shell flex flex-col overflow-hidden bg-background">
    <TitleBar />
    <SidebarProvider className="crown-window-content relative min-h-0 min-w-0 flex-1" style={{ "--sidebar-width": "clamp(10rem, 19vw, 15.5rem)" } as React.CSSProperties}>
      <Sidebar collapsible="icon" className="border-r border-sidebar-border">
        <SidebarHeader className="px-3 pt-4 pb-2">
          <button type="button" onClick={() => go("play")} className="crown-brand" aria-label="Crownlab: go to Play">
            <CrownlabMark className="size-9 shrink-0 drop-shadow-sm" />
            <span className="min-w-0 text-left group-data-[collapsible=icon]:hidden">
              <span className="block truncate text-[15px] font-semibold leading-tight tracking-[-0.01em]">Crownlab</span>
              <span className="block truncate text-[12px] text-muted-foreground">Clash Royale AI</span>
            </span>
          </button>
        </SidebarHeader>
        <SidebarContent className="px-1">
          <SidebarGroup className="py-1">
            <SidebarGroupContent>
              <SidebarMenu>
                {MAIN.map((it) => <NavButton key={it.key} it={it} active={(SECTION[page] ?? page) === it.key} go={go}
                  badge={it.key === "setup" && app && !state?.device ? "Start" : undefined} />)}
              </SidebarMenu>
            </SidebarGroupContent>
          </SidebarGroup>
          <StatusList />
          {NAV.map((g) => (
            <SidebarGroup key={g.group} className="py-1">
              <SidebarGroupLabel className="h-7 text-[12px] font-medium text-muted-foreground">{g.group}</SidebarGroupLabel>
              <SidebarGroupContent>
                <SidebarMenu>
                  {g.items.map((it) => <NavButton key={it.key} it={it} active={page === it.key} go={go} />)}
                </SidebarMenu>
              </SidebarGroupContent>
            </SidebarGroup>
          ))}
        </SidebarContent>
        <SidebarFooter className="px-2 pb-3">
          <div className="mt-1 flex items-center justify-between gap-2 px-2 text-[11.5px] text-muted-foreground group-data-[collapsible=icon]:hidden">
            <span className="tabular" title="Screen-derived model input; optional read-only memory observation">{version ? `v${version}` : ""}</span>
            <UpdateButton />
          </div>
        </SidebarFooter>
      </Sidebar>

      <SidebarInset className="min-h-0 min-w-0 overflow-hidden">
        <header className="flex h-14 shrink-0 items-center gap-2 border-b px-2 sm:px-4">
          <SidebarTrigger aria-label="Toggle navigation" />
          <div className="flex min-w-0 items-center gap-2 text-[13px]">
            {current && <current.icon className="size-4 text-muted-foreground" />}
            <span className="font-medium">{current?.name}</span>
          </div>
          <div className="ml-auto flex items-center gap-2">
            <Button variant="outline" size="sm" aria-label="Search navigation" className="h-8 gap-2 text-muted-foreground" onClick={() => setPalette(true)}>
              <Search /> <span className="hidden md:inline">Search</span>
              <kbd className="hidden rounded border bg-muted px-1.5 text-[10.5px] font-medium md:inline">Ctrl K</kbd>
            </Button>
            <Button disabled={compactPending} variant="outline" size="sm" onClick={() => void switchCompact(true)}>Compact</Button>
            <Button variant="ghost" size="icon" className="size-8" onClick={toggleTheme} aria-label={theme === "dark" ? "Light theme" : "Dark theme"} title="Light / dark (Ctrl+T)">
              {theme === "dark" ? <Sun /> : <Moon />}
            </Button>
          </div>
        </header>
        <main className="min-h-0 flex-1 overflow-y-auto" id="main">
          {/* enter-only: the new page never waits for the old one to fade out */}
            <motion.div key={page} initial={{ opacity: 0, y: 7 }} animate={{ opacity: 1, y: 0 }}
              transition={{ opacity: { duration: 0.14 }, y: { type: "spring", stiffness: 440, damping: 38, mass: 0.65 } }}
              className="mx-auto w-full max-w-[1400px] px-3 py-5 sm:px-6 lg:px-8">
              <Suspense fallback={<Loading rows={6} />}>
                <Shown page={page}><Page go={go} /></Shown>
              </Suspense>
            </motion.div>
        </main>
      </SidebarInset>

      <CommandDialog open={palette} onOpenChange={setPalette} title="Go to" description="Pages of Crownlab">
        <Command>
        <CommandInput placeholder="Go to a page…" />
        <CommandList>
          <CommandEmpty>No page found.</CommandEmpty>
          {[{ group: "Crownlab", items: MAIN }, ...NAV, { group: "Setup", items: INNER }].map((g) => (
            <CommandGroup key={g.group} heading={g.group}>
              {g.items.map((it) => (
                <CommandItem key={it.key} onSelect={() => { setPalette(false); go(it.key) }}>
                  <it.icon className="size-4" /> {it.name}
                </CommandItem>
              ))}
            </CommandGroup>
          ))}
        </CommandList>
        </Command>
      </CommandDialog>
    </SidebarProvider>
    </div>
  )
}

function NavButton({ it, active, go, badge }: { it: NavItem; active: boolean; go: (p: PageKey) => void; badge?: string }) {
  const { setOpenMobile } = useSidebar()
  return (
    <SidebarMenuItem className="relative">
      {active && <motion.span layoutId="crown-nav-active" className="crown-nav-active" transition={{ type: "spring", stiffness: 520, damping: 36, mass: 0.65 }} />}
      <SidebarMenuButton isActive={active} tooltip={it.name} onPointerEnter={() => prefetchPage(it.key)} onFocus={() => prefetchPage(it.key)} onClick={() => { go(it.key); setOpenMobile(false) }}
        className="relative h-9 gap-3 rounded-lg text-[13.5px] data-[active=true]:bg-transparent data-[active=true]:font-medium data-[active=true]:text-sidebar-accent-foreground [&>svg]:size-[18px] data-[active=true]:[&>svg]:text-primary">
        <it.icon />
        <span className="flex-1 truncate">{it.name}</span>
        {badge && <span className="crown-nav-badge">{badge}</span>}
      </SidebarMenuButton>
    </SidebarMenuItem>
  )
}

/** Three lights under the main pages: the AI model, the emulator, the game. From the pushed state only. */
function StatusList() {
  const { state, app } = useApp()
  const device = state?.device
  const rows: { name: string; tone: Tone; text: string; pulse?: boolean }[] = [
    { name: "AI model", tone: !state?.model ? "idle" : state.model_problem ? "warn" : "good",
      text: !state?.model ? "Waiting" : state.model_problem ? "Needs setup" : "Ready" },
    { name: device?.name || "Emulator", tone: device?.adb_ready ? "good" : device?.running === false ? "warn" : "idle",
      text: device?.adb_ready ? "Connected" : device?.running === false ? "Stopped" : device ? "Selected" : "Not selected" },
    { name: "Game", tone: state?.running || device?.game_open ? "good" : state?.analyzing ? "info" : "idle",
      text: state?.running ? "Playing" : state?.analyzing ? "Watching" : device?.game_open ? "Open" : "Waiting",
      pulse: Boolean(state?.running || state?.analyzing) },
  ]
  return (
    <SidebarGroup className="mt-2 py-1 group-data-[collapsible=icon]:hidden">
      <SidebarGroupLabel className="h-7 px-2 text-[10px] font-semibold uppercase tracking-[.13em] text-muted-foreground">Status</SidebarGroupLabel>
      <SidebarGroupContent>
        <dl className="mx-1 divide-y rounded-xl border border-sidebar-border bg-card/60 px-2.5" aria-label="Status">
          {rows.map((r) => <div key={r.name} className="grid min-h-8 grid-cols-[minmax(0,1fr)_auto] items-center gap-2 text-[12px]">
            <dt className="flex min-w-0 items-center gap-2"><Dot tone={app ? r.tone : "idle"} pulse={r.pulse} /><span className="break-words [overflow-wrap:anywhere]">{r.name}</span></dt>
            <dd className="text-end font-medium text-muted-foreground">{app ? r.text : "–"}</dd>
          </div>)}
        </dl>
      </SidebarGroupContent>
    </SidebarGroup>
  )
}
/** Tells the app (and ui_perf.py) when a page has been drawn. */
function Shown({ page, children }: { page: string; children: React.ReactNode }) {
  useEffect(() => {
    let frame = 0
    const drawn = () => {
      if (!document.querySelector("#main h1")) return
      observer.disconnect()
      frame = requestAnimationFrame(() => { call("page_shown", page).catch(() => {}) })
    }
    const observer = new MutationObserver(drawn)
    const main = document.querySelector("#main")
    if (main) observer.observe(main, { childList: true, subtree: true })
    drawn()
    return () => { observer.disconnect(); cancelAnimationFrame(frame) }
  }, [page])
  return <>{children}</>
}

type UpdateInfo = { packaged: boolean; available: boolean; count?: number; changes?: string[]; new_version?: string; rebuild?: boolean; why?: string; channel?: string; check_state?: string; remote_available?: boolean; version?: string; download_size?: number; auto_apply?: boolean }

/** Check private GitHub preview metadata on startup and every minute. Local developer mode is separate. */
function UpdateButton() {
  const { app } = useApp()
  const [info, setInfo] = useState<UpdateInfo | null>(null)
  const [busy, setBusy] = useState(false)
  const [checking, setChecking] = useState(false)
  const pendingCheck = useRef<Promise<UpdateInfo> | null>(null)
  const actionInFlight = useRef(false)

  // Share an in-flight status request between the timer and a manual click.
  // Never apply an update using a stale status or silently open a browser.
  const refresh = useCallback((): Promise<UpdateInfo> => {
    if (pendingCheck.current) return pendingCheck.current
    const request = call<UpdateInfo>("update_status").then(next => {
      if (!next || typeof next.packaged !== "boolean") {
        throw new Error("Invalid update status received.")
      }
      setInfo(next)
      return next
    }).catch(error => {
      setInfo(null)
      throw error
    }).finally(() => {
      pendingCheck.current = null
    })
    pendingCheck.current = request
    return request
  }, [])

  useEffect(() => {
    if (!app) return
    const check = () => {
      if (!actionInFlight.current) void refresh().catch(() => {})
    }
    const first = window.setTimeout(check, 2500)
    const id = window.setInterval(check, 60_000)
    return () => { window.clearTimeout(first); window.clearInterval(id) }
  }, [app, refresh])

  if (app && (!info || info.channel === "github-preview")) {
    const label = info?.remote_available
      ? info.auto_apply && info.new_version ? `Update to ${info.new_version}` : "New release"
      : info?.check_state === "current" ? "Up to date" : "Check updates"
    const handleClick = async () => {
      if (actionInFlight.current) return
      actionInFlight.current = true
      setChecking(true)
      let handedOff = false
      try {
        const fresh = await refresh()
        if (fresh.channel !== "github-preview") {
          toast.message(fresh.why ?? "Update status refreshed.")
          return
        }
        if (fresh.check_state === "current" && !fresh.remote_available) {
          toast.success(fresh.why ?? "Crownlab is up to date.")
          return
        }
        if (!fresh.remote_available) {
          toast.error(fresh.why ?? "Could not check for updates. Please try again.")
          return
        }
        if (!fresh.auto_apply || !fresh.new_version) {
          toast.warning(fresh.why ?? "A newer release exists, but automatic installation is unavailable.")
          return
        }
        if (!window.confirm("Install " + fresh.new_version + "? Crownlab will close, verify the update and restart.")) return
        setChecking(false)
        setBusy(true)
        const result = await call<{ ok?: boolean; error?: string }>("update_apply", fresh.new_version)
        if (result?.ok !== true) {
          toast.error(result?.error ?? "Update request failed.")
          return
        }
        handedOff = true
        toast.message("Update requested. Crownlab will close and restart.")
      } catch (error) {
        toast.error(error instanceof Error ? error.message : String(error))
      } finally {
        setChecking(false)
        if (!handedOff) {
          setBusy(false)
          actionInFlight.current = false
        }
      }
    }
    return <button type="button" className="crown-update" disabled={busy || checking} onClick={handleClick} title={info?.why}><Download className="size-3.5" />{busy ? "Updating…" : checking ? "Checking…" : label}</button>
  }
  if (!info?.packaged || !(info.available || info.rebuild)) return <span>Screen-only AI</span>
  const apply = () => {
    if (!info.available) { toast.warning(info.why ?? "This update needs a full rebuild."); return }
    setBusy(true)
    call<{ ok?: boolean; error?: string }>("update_apply").then((r) => {
      if (r?.ok) toast.message("Updating: Crownlab will open again in a few seconds.", { duration: Infinity })
      else { toast.error(r?.error ?? "Could not start the update."); setBusy(false) }
    }).catch((e) => { toast.error(String(e)); setBusy(false) })
  }
  const head = `${info.count} new ${info.count === 1 ? "change" : "changes"}${info.new_version ? ` · v${info.new_version}` : ""}`
  const title = info.available ? [head, ...(info.changes ?? []).slice(0, 6)].join(String.fromCharCode(10)) : info.why
  return (
    <motion.button type="button" className="crown-update" onClick={apply} disabled={busy} title={title}
      initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.18 }}>
      <Download className="size-3.5" />{busy ? "Updating…" : "Update"}
    </motion.button>
  )
}
