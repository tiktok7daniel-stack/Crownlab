// The one way the page talks to the Python app.
// In the app: Qt WebChannel object `cf` (src/qt_ui/web/bridge.py). In tests / Storybook: POST /bridge on
// scripts/web_bridge_server.py, which serves the same real data and answers "needs the app" for live actions.

type Answer = { data?: unknown; error?: string; app?: boolean; where?: string[] }
type QtBridge = {
  request: (rid: string, name: string, args: string) => void
  answered: { connect: (fn: (rid: string, json: string) => void) => void }
  pushed: { connect: (fn: (json: string) => void) => void }
  window?: { connect: (fn: (json: string) => void) => void }
}

declare global {
  interface Window {
    qt?: { webChannelTransport: unknown }
    QWebChannel?: new (t: unknown, cb: (ch: { objects: { cf: QtBridge } }) => void) => unknown
    cfGo?: (page: string) => void
  }
}

export class BridgeError extends Error {
  needsApp: boolean
  constructor(message: string, needsApp = false) {
    super(message)
    this.needsApp = needsApp
  }
}

let qt: QtBridge | null = null
let root = ""
let officialRoot = ""
const waiting = new Map<string, { ok: (v: unknown) => void; bad: (e: Error) => void; timer: ReturnType<typeof setTimeout> }>()
const listeners = new Set<(state: AppState) => void>()
const windowListeners = new Set<(w: WindowState) => void>()
let seq = 0
let ready: Promise<void> | null = null

export const inApp = () => Boolean(window.qt?.webChannelTransport)

// A timeout is not evidence that the underlying action stopped. Never retry mutations automatically.
const CONNECT_TIMEOUT = 10_000
const REQUEST_TIMEOUT = 30_000
const LONG_REQUEST_TIMEOUT = 300_000
const LONG_ACTIONS = new Set(["setup_auto_mumu", "setup_open_mumu", "setup_locate_mumu", "setup_apply_display", "setup_check", "scan_collection", "update_apply", "job_start"])
const timeoutFor = (name: string) => LONG_ACTIONS.has(name) ? LONG_REQUEST_TIMEOUT : REQUEST_TIMEOUT

function parseObject(value: unknown): Record<string, unknown> {
  const decoded: unknown = typeof value === "string" ? JSON.parse(value) : value
  if (!decoded || typeof decoded !== "object" || Array.isArray(decoded)) throw new BridgeError("Invalid bridge response.")
  return decoded as Record<string, unknown>
}
function parseAnswer(value: unknown): Answer {
  const a = parseObject(value)
  if (typeof a.error === "string" && a.error.length > 0) return a as Answer
  if (Object.hasOwn(a, "error") || !Object.hasOwn(a, "data")) throw new BridgeError("Invalid bridge response envelope.")
  return a as Answer
}
function asError(e: unknown): Error {
  return e instanceof Error ? e : new BridgeError(String(e))
}
function settle(rid: string, value: unknown, failure = false) {
  const w = waiting.get(rid)
  if (!w) return
  waiting.delete(rid)
  clearTimeout(w.timer)
  if (failure) w.bad(asError(value))
  else w.ok(value)
}
function receive(rid: string, json: string) {
  if (!waiting.has(rid)) return // timed-out, duplicate or unsolicited reply
  try {
    const a = parseAnswer(json)
    if (a.error) settle(rid, new BridgeError(a.error), true)
    else settle(rid, a.data)
  } catch { settle(rid, new BridgeError("Invalid bridge response."), true) }
}
function broadcast<T>(json: string, subscribers: Set<(value: T) => void>) {
  let value: T
  try { value = parseObject(json) as T } catch { return }
  for (const fn of subscribers) {
    try { fn(value) } catch (e) { console.error("Bridge subscriber failed", e) }
  }
}

function connect(): Promise<void> {
  if (!inApp()) return Promise.resolve()
  if (ready) return ready
  const channel = new Promise<void>((resolve, reject) => {
    let finished = false
    const finish = (error?: Error) => {
      if (finished) return
      finished = true
      clearTimeout(timer)
      if (error) reject(error)
      else resolve()
    }
    const timer = setTimeout(() => finish(new BridgeError("Desktop connection timed out. Reopen or retry the connection.")), CONNECT_TIMEOUT)
    try {
      if (!window.QWebChannel) throw new BridgeError("Desktop bridge is not available.")
      new window.QWebChannel(window.qt!.webChannelTransport, (ch) => {
        if (finished) return
        try {
          const candidate = ch.objects.cf
          candidate.answered.connect(receive)
          candidate.pushed.connect(json => broadcast(json, listeners))
          candidate.window?.connect(json => broadcast(json, windowListeners))
          qt = candidate
          finish()
        } catch (e) { finish(asError(e)) }
      })
    } catch (e) { finish(asError(e)) }
  })
  ready = channel
  void channel.catch(() => { if (ready === channel) { ready = null; qt = null } })
  return channel
}

export async function call<T = unknown>(name: string, ...args: unknown[]): Promise<T> {
  await connect()
  const timeoutMessage = "Bridge request timed out: " + name + ". Check current status before retrying."
  if (qt) {
    const rid = `r${++seq}`
    return new Promise<T>((ok, bad) => {
      const timer = setTimeout(() => settle(rid, new BridgeError(timeoutMessage), true), timeoutFor(name))
      waiting.set(rid, { ok: ok as (v: unknown) => void, bad, timer })
      try { qt!.request(rid, name, JSON.stringify(args)) }
      catch (e) { settle(rid, e, true) }
    })
  }
  const controller = new AbortController()
  let timer: ReturnType<typeof setTimeout> | undefined
  try {
    const deadline = new Promise<never>((_, reject) => {
      timer = setTimeout(() => { reject(new BridgeError(timeoutMessage)); controller.abort() }, timeoutFor(name))
    })
    const response = async () => {
      const res = await fetch("/bridge", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name, args }), signal: controller.signal })
      if (!res.ok) throw new BridgeError("Bridge HTTP error " + res.status)
      let a: Answer
      try { a = parseAnswer(await res.json()) } catch { throw new BridgeError("Invalid bridge response.") }
      if (a.error) throw new BridgeError(a.error === "needs the app" ? "Available in the app" : a.error, a.app === false)
      return a.data as T
    }
    return await Promise.race([response(), deadline])
  } finally { if (timer !== undefined) clearTimeout(timer) }
}

/** A picture path relative to the app folder -> a URL the page can load. */
export function fileUrl(rel?: string | null): string | undefined {
  if (!rel) return undefined
  // official pictures verified on this PC live in ~/.CoC_Bot/official_art, outside the app (never bundled)
  const official = rel.startsWith("official_art/") ? rel.slice("official_art/".length) : null
  if (inApp()) return (official != null ? `file:///${officialRoot}/${official}` : `file:///${root}/${rel}`).replace(/\/{4,}/, "///")
  return official != null ? `/official/${official}` : `/files/${rel}`
}

export async function init(): Promise<{ version: string; app: boolean }> {
  const info = await call<{ version: string; root: string; official_root?: string }>("info")
  root = info.root
  officialRoot = info.official_root ?? ""
  return { version: info.version, app: Boolean(qt) }
}

export function onState(fn: (s: AppState) => void) {
  listeners.add(fn)
  return () => listeners.delete(fn)
}

export type WindowState = { maximized: boolean; fullscreen: boolean; minimized: boolean; active: boolean; title: string }

/** The window's state (maximized / full screen) whenever it changes; only in the app. */
export function onWindow(fn: (w: WindowState) => void) {
  windowListeners.add(fn)
  return () => windowListeners.delete(fn)
}

export type AppState = {
  memory_observation?: { tick: number; hand: string[]; elixir: number; enemy_units_visible: string[]; enemy_cards_seen: string[]; enemy_hand_known: boolean; age_ms: number; source: string; device: string } | null
  play_session?: { mode: string; stage: string; match: number; wins: number; losses: number; elapsed_s: number | null; battle_elapsed_s: number | null; finish_after_match: boolean } | null
  session?: {
    active: boolean; device: string | null; model: string | null; mode: string | null; deck: string[]
    record_only: boolean; reason: string
    frame: { id: number; source: string; age_ms: number; bounds: number[] } | null
    memory: { status: string; reason: string; version?: number }
    decision: { command: string; frame: number; model: string; action_id: string } | null
    recording: { running: boolean; reason: string; folder: string | null }
  }
  memory_backend?: { modules?: Record<string, boolean>; larryzero: { present?: boolean; ready: boolean; reason: string }; access: { enabled: boolean; reason: string } }
  app: boolean
  t: number
  models: { index: number; name: string; key: string }[]
  model_index: number
  model: string | null
  model_problem: string
  decks: { index: number; name: string; cards: string[] }[]
  deck_index: number
  active_deck: { id: string; name: string; cards: string[]; playable: boolean } | null
  modes: { index: number; name: string; key: string }[]
  account: string | null
  language: "en" | "ar"
  can_record: boolean
  notices: { id: number; text: string; kind: string; persistent: boolean }[]
  mode_index: number
  matches: number
  running: boolean
  analyzing: boolean
  can_start: boolean
  can_watch: boolean
  start_reason: string
  status: string
  fps: number | null
  decision: string
  device: { emulator: string; index: number | string; name?: string; title?: string
    running?: boolean | null; adb_ready?: boolean | null; game_open?: boolean | null } | null
  server_online: boolean
  inference: { n: number; p50: number; p95: number; p99: number } | null
  theme: string
  error?: string
}
