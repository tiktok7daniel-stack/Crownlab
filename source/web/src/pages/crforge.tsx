// CRForge local research workspace: engine prerequisites, external native visualizer,
// recorded game state, deck results and diagnostics.
import { useEffect, useState } from "react"
import { Activity, Cpu, Eye, Layers, Radar } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { DataTable, type Col } from "@/components/cf/data-table"
import { Empty, ErrorState, Loading, PageHeader, Panel, Pill, Section, Seg, Stat } from "@/components/cf/kit"
import { FidelityGrid, JobStatus, StatePanel, type SimOptions } from "@/components/cf/sim-runner"
import { CRForgeWindow } from "@/components/cf/crforge-window"
import FirstLight, { GeneralTraining } from "@/pages/firstlight"
import { useJob } from "@/lib/use-job"
import { useCall } from "@/lib/use-call"
import { call, inApp } from "@/lib/bridge"
import type { Fidelity, UState } from "@/lib/use-job"
import type { PageProps } from "@/lib/nav"

type Preflight = {
  checks: { key: string; label: string; path: string | null; present: boolean; detail: string }[]
  data_version: string | null
  headless_files_ready: boolean
  visualizer_files_ready: boolean
  model_visualizer_files_ready: boolean
  runtime_verified: boolean
}
type Engine = { python: string; python_ok: boolean; tables: string | null; table_rows: Record<string, number>; grid: number[]; engines: string[]; primary: string; cards: { count?: number; playable?: number; version?: string; checked_against?: string }; evidence: { playable?: number; ran?: number; faults?: number; seconds?: number } | null }
type Source = { key: string; name: string; where: string; truth: boolean; policy_input: boolean; knows: string; estimates?: string; unknown?: string; supported: boolean; why?: string; states: number; age_s: number | null }
type Hub = { schema: string; sources: Source[]; latest: Record<string, UState>; fidelity: Fidelity | null }
type Run = { path: string; name: string; size_kb: number }
type VSum = { frames: number; ms_mean: number | null; units_mean: number | null; own_elixir: Record<string, number>; hand_read: number; towers_read: number }
let tabKept = "train"
const tabs = ["engine", "train", "background", "battle", "state", "decks", "diag", "advanced"]

// Each game system is listed with how it is checked here; a card in CRForge's tables is not proof that it plays.
const SYSTEMS: { name: string; how: string; status: "Checked here" | "Not tested" | "In tables" }[] = [
  { name: "Elixir (x1 / x2 / x3, reserve for pending plays)", how: "Game Observer: seat view elixir = observer elixir in every compared frame", status: "Checked here" },
  { name: "Placement rules (legal tiles per card)", how: "seat_state mask per hand slot; refused plays counted per battle", status: "Checked here" },
  { name: "Movement, attack, targeting", how: "unit positions and life every frame; unit recall vs observer", status: "Checked here" },
  { name: "Deploy timing (deploy_ms, pending plays)", how: "pending plays and deploying units in the observer state", status: "Checked here" },
  { name: "Towers and king activation", how: "tower life and awake flags in the observer state", status: "Checked here" },
  { name: "Evolutions", how: "deck_evolution / form fields exist; behaviour per evolution not checked here", status: "In tables" },
  { name: "Heroes and Champions (abilities)", how: "ability slots in seat_state; behaviour per hero not checked here", status: "In tables" },
  { name: "Tower troops", how: "tower troop per side from the tables", status: "In tables" },
  { name: "Every card of the newest balance update", how: "rows exist in the 17.456 tables; per-card play not run", status: "Not tested" },
]

const runCols: Col<Run>[] = [
  { accessorKey: "name", header: "Recorded run" },
  { accessorKey: "size_kb", header: "Size", cell: (c) => <span className="tabular">{c.getValue() as number} KB</span> },
]

export default function CRForge(_: PageProps) {
  const [tab, setTab] = useState(tabs.includes(tabKept) ? tabKept : "engine")
  const pick = (t: string) => { tabKept = t; setTab(t) }
  return (
    <div className="space-y-5">
      <PageHeader title="CRForge Simulator" description="Local research engine, original external visualizer, recorded game state and diagnostics. Simulator results are not live results." />
      <Seg label="CRForge sections" value={tab} set={pick} items={[
        { k: "engine", n: "Engine" }, { k: "train", n: "Train a model" }, { k: "background", n: "Background battles" }, { k: "battle", n: "Visualizer" }, { k: "state", n: "Game state" },
        { k: "decks", n: "Decks" }, { k: "diag", n: "Diagnostics" }, { k: "advanced", n: "Other model experiments" }]} />
      {tab === "engine" && <><PreflightPanel /><EngineTab /></>}
      {tab === "train" && <GeneralTraining />}
      {tab === "background" && <BackgroundBattles />}
      {tab === "battle" && <CRForgeWindow section="crforge" />}
      {tab === "state" && <StateTab />}
      {tab === "decks" && <DecksTab />}
      {tab === "diag" && <Diagnostics />}
      {tab === "advanced" && <FirstLight go={() => {}} />}
    </div>
  )
}

function BackgroundBattles() {
  const options = useCall<SimOptions>("sim_options")
  const { job, live, start, stop, error } = useJob("crforge-background")
  const [blue, setBlue] = useState("hog")
  const [red, setRed] = useState("hog")
  const [player, setPlayer] = useState("random")
  const [opponent, setOpponent] = useState("random")
  const [battles, setBattles] = useState("5")
  if (options.error) return <ErrorState error={options.error} retry={options.reload} />
  if (!options.data) return <Loading rows={4} />
  const decks = options.data.decks.filter(d => d.cards.length === 8)
  const policies = options.data.policies.filter(p => !p.why && (!p.hog_only || (blue === "hog" && red === "hog")))
  const count = Number(battles)
  const valid = inApp() && decks.some(d => d.key === blue) && decks.some(d => d.key === red) &&
    policies.some(p => p.key === player) && policies.some(p => p.key === opponent) &&
    Number.isInteger(count) && count >= 1 && count <= 50
  return <Section title="Background CRForge battles" description="Run two selected decks in the local simulator at full speed. The game stays outside Crownlab; results and saved replays are linked here. This does not train a new weight.">
    <div className="grid gap-4 lg:grid-cols-[350px_minmax(0,1fr)]">
      <Panel className="gap-3">
        <div className="grid gap-2"><label className="text-sm">Blue deck</label><Select value={blue} onValueChange={setBlue}><SelectTrigger aria-label="Blue deck"><SelectValue /></SelectTrigger><SelectContent>{decks.map(d => <SelectItem key={d.key} value={d.key}>{d.name}</SelectItem>)}</SelectContent></Select></div>
        <div className="grid gap-2"><label className="text-sm">Red deck</label><Select value={red} onValueChange={setRed}><SelectTrigger aria-label="Red deck"><SelectValue /></SelectTrigger><SelectContent>{decks.map(d => <SelectItem key={d.key} value={d.key}>{d.name}</SelectItem>)}</SelectContent></Select></div>
        <div className="grid grid-cols-2 gap-2"><div className="grid gap-2"><label className="text-sm">Blue policy</label><Select value={player} onValueChange={setPlayer}><SelectTrigger aria-label="Blue policy"><SelectValue /></SelectTrigger><SelectContent>{policies.map(p => <SelectItem key={p.key} value={p.key}>{p.name}</SelectItem>)}</SelectContent></Select></div>
          <div className="grid gap-2"><label className="text-sm">Red policy</label><Select value={opponent} onValueChange={setOpponent}><SelectTrigger aria-label="Red policy"><SelectValue /></SelectTrigger><SelectContent>{policies.map(p => <SelectItem key={p.key} value={p.key}>{p.name}</SelectItem>)}</SelectContent></Select></div></div>
        <div className="grid gap-2"><label htmlFor="crforge-battle-count" className="text-sm">Battles (1–50)</label><Input id="crforge-battle-count" type="number" min={1} max={50} value={battles} onChange={e => setBattles(e.target.value)} /></div>
        {live ? <Button variant="destructive" onClick={stop}>Stop battles</Button> : <Button disabled={!valid} onClick={() => start("watch", { engine: "crforge", deck: blue, opponent_deck: red, policy: player, opponent, battles: count, speed: 0, headless: true, observe: false }, "background battles")}>Start in background</Button>}
        <JobStatus job={job} />
        {(error || job?.error) && <p role="alert" className="text-sm text-destructive">{error?.message || job?.error}</p>}
      </Panel>
      <Panel className="gap-3"><div className="font-medium">Results</div>
        <div className="text-sm">{job?.score ? `Blue ${job.score.wins} · Red ${job.score.losses} · Draws ${job.score.draws}` : "No finished battle yet."}</div>
        <div className="text-xs text-muted-foreground">{job?.results.length ?? 0} completed battles · each replay is saved locally.</div>
        {job?.results.map((r, i) => <div key={i} className="break-all border-t pt-2 text-xs">Battle {i + 1}: winner {r.winner === null ? "draw" : r.winner === 0 ? "blue" : "red"} · {r.seconds?.toFixed(1) ?? "?"} s{r.replay ? ` · ${r.replay}` : ""}</div>)}
      </Panel>
    </div>
  </Section>
}

function PreflightPanel() {
  const { data, error, loading, reload } = useCall<Preflight>("crforge_preflight")
  return <Section title="Local simulator readiness" description="Read-only file inventory. Nothing is installed or started. Runtime validation is still required."
    actions={<Button variant="outline" size="sm" disabled={loading} onClick={reload}>{loading ? "Checking…" : "Refresh checks"}</Button>}>
    {error ? <ErrorState error={error} retry={reload} /> : !data ? <Loading rows={4} /> : <Panel className="gap-3">
      <div className="flex flex-wrap gap-2">
        <Pill tone={data.headless_files_ready ? "info" : "bad"}>Headless: {data.headless_files_ready ? "files found" : "missing prerequisites"}</Pill>
        <Pill tone={data.visualizer_files_ready ? "info" : "bad"}>Visualizer: {data.visualizer_files_ready ? "files found" : "missing prerequisites"}</Pill>
        <Pill tone={data.model_visualizer_files_ready ? "info" : "bad"}>Model visualizer: {data.model_visualizer_files_ready ? "files found" : "missing prerequisites"}</Pill>
        <Pill tone="idle">Runtime: not tested</Pill>
      </div>
      <p className="text-sm text-muted-foreground">Pinned data: {data.data_version ?? "not found"}</p>
      <ul className="divide-y">
        {data.checks.map(item => <li key={item.key} className="flex items-start gap-3 py-2">
          <div className="min-w-0 flex-1">
            <p className="text-sm font-medium">{item.label}</p>
            {item.path && <p className="break-all text-xs text-muted-foreground">{item.path}</p>}
            <p className="text-xs text-muted-foreground">{item.detail}</p>
          </div>
          <Pill tone={item.present ? "info" : "bad"}>{item.present ? "Found" : "Missing"}</Pill>
        </li>)}
      </ul>
    </Panel>}
  </Section>
}

function EngineTab() {
  const e = useCall<Engine>("crforge_engine")
  if (e.error) return <ErrorState error={e.error} retry={e.reload} />
  if (!e.data) return <Loading rows={4} />
  const d = e.data
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap gap-2">
        <Pill tone={d.python_ok ? "good" : "bad"} title={d.python}><Cpu className="size-3.5" />CRForge Python {d.python_ok ? "found" : "missing"}</Pill>
        <Pill tone={d.tables ? "good" : "bad"}>Tables {d.tables ?? "missing"}</Pill>
        <Pill>Arena {d.grid[0]} × {d.grid[1]} tiles</Pill>
        <Pill tone="info">Primary engine: {d.primary}</Pill>
      </div>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Troop rows" value={d.table_rows.spells_characters ?? null} />
        <Stat label="Building rows" value={d.table_rows.spells_buildings ?? null} />
        <Stat label="Spell rows" value={d.table_rows.spells_other ?? null} />
        <Stat label="Meta decks that play" value={d.evidence?.playable ?? null} hint={d.evidence?.ran ? `of ${d.evidence.ran}, ${d.evidence.faults ?? 0} faults` : undefined} tone="good" />
      </div>
      <Section title="Game systems" description="Each one is checked separately, inside the simulator (not against the real game). A card or system in the tables is not proof that the engine plays it right.">
        <Panel className="p-0">
          <ul className="divide-y">{SYSTEMS.map((s) => (
            <li key={s.name} className="flex items-start gap-3 px-4 py-2.5">
              <div className="min-w-0 flex-1"><div className="text-[13px] font-medium">{s.name}</div><div className="text-[12px] text-muted-foreground">{s.how}</div></div>
              <Pill tone={s.status === "Checked here" ? "good" : s.status === "In tables" ? "info" : "idle"}>{s.status}</Pill>
            </li>))}</ul>
        </Panel>
      </Section>
    </div>
  )
}

function StateTab() {
  const hub = useCall<Hub>("game_state")
  const runs = useCall<Run[]>("vision_runs")
  const [run, setRun] = useState("")
  const [vision, setVision] = useState<{ summary: VSum; states: UState[] } | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const readRun = async () => {
    setBusy(true); setErr(null)
    try { setVision(await call("vision_replay", run, 400)); hub.reload() } catch (e) { setErr((e as Error).message) } finally { setBusy(false) }
  }
  if (hub.error) return <ErrorState error={hub.error} retry={hub.reload} />
  if (!hub.data) return <Loading rows={4} />
  const last = vision?.states.at(-1)
  return (
    <div className="space-y-5">
      <Section title="Sources of the game state" description={`One shape for every source (${hub.data.schema}). Start a CRForge battle or read a recorded vision run to fill them.`}
        actions={<Button variant="outline" size="sm" onClick={hub.reload}><Activity /> Refresh</Button>}>
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
          {hub.data.sources.map((s) => (
            <Panel key={s.key} className="gap-2">
              <div className="flex items-center gap-2"><span className="text-[14px] font-semibold">{s.name}</span>
                <span className="ml-auto">{!s.supported ? <Pill tone="bad">Not supported</Pill> : s.states ? <Pill tone="good">{s.states} states</Pill> : <Pill>idle</Pill>}</span></div>
              <div className="text-[12px] text-muted-foreground">{s.where}{s.truth ? " · ground truth" : ""}{s.policy_input ? " · given to models" : ""}</div>
              {s.supported ? <>
                <div className="text-[12.5px]"><b>Knows:</b> {s.knows}</div>
                {s.estimates && <div className="text-[12.5px]"><b>Estimates:</b> {s.estimates}</div>}
                {s.unknown && <div className="text-[12.5px]"><b>Unknown:</b> {s.unknown}</div>}
              </> : <div className="text-[12.5px] text-muted-foreground">{s.why}</div>}
            </Panel>))}
        </div>
      </Section>
      <ObserverBattle reload={hub.reload} />
      <Section title="Seat view against the Game Observer" description="Measured in the last CRForge battle run with the observer on.">
        <Panel>{hub.data.fidelity ? <FidelityGrid f={hub.data.fidelity} /> : <p className="text-[12.5px] text-muted-foreground">No battle with the observer yet.</p>}</Panel>
      </Section>
      <Section title="Screen vision: recorded matches" description="A recorded run's frames go through the same state builder the live worker uses (YOLO detector + tracker + HUD readers).">
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
          <Panel className="gap-3">
            {runs.error ? <ErrorState error={runs.error} /> : !runs.data ? <Loading /> : !runs.data.length ? <Empty icon={<Eye />} title="No recorded runs">Recorded worker runs (frames.jsonl) appear here.</Empty> : <>
              <Select value={run} onValueChange={setRun}><SelectTrigger className="h-9 w-full" aria-label="Recorded run"><SelectValue placeholder="Choose a recorded run" /></SelectTrigger>
                <SelectContent>{runs.data.map((r) => <SelectItem key={r.path} value={r.path}>{r.name} · {r.size_kb} KB</SelectItem>)}</SelectContent></Select>
              <Button disabled={!run || busy} onClick={readRun}><Radar /> {busy ? "Reading…" : "Read through the unified state"}</Button>
              {err && <p className="text-[12px] text-destructive">{err}</p>}
              <DataTable columns={runCols} data={runs.data.slice(0, 8)} rowKey={(r) => r.path} onRow={(r) => setRun(r.path)} selected={(r) => r.path === run} />
            </>}
          </Panel>
          <Panel className="gap-2">
            {!vision ? <p className="text-[12.5px] text-muted-foreground">Choose a run: frames, how often each reading was observed, estimated or unknown, and the newest state appear here.</p> : <>
              <div className="grid grid-cols-3 gap-2 text-center">
                <div className="rounded-lg bg-muted/60 py-2"><div className="text-[16px] font-semibold tabular">{vision.summary.frames}</div><div className="text-[11px] text-muted-foreground">battle frames</div></div>
                <div className="rounded-lg bg-muted/60 py-2"><div className="text-[16px] font-semibold tabular">{vision.summary.units_mean ?? "–"}</div><div className="text-[11px] text-muted-foreground">units a frame</div></div>
                <div className="rounded-lg bg-muted/60 py-2"><div className="text-[16px] font-semibold tabular">{vision.summary.ms_mean ?? "–"} ms</div><div className="text-[11px] text-muted-foreground">state build</div></div>
              </div>
              <div className="text-[12.5px]">Own elixir: observed {vision.summary.own_elixir.observed ?? 0}, estimated {vision.summary.own_elixir.estimated ?? 0}, unknown {vision.summary.own_elixir.unknown ?? 0} · hand read {vision.summary.hand_read} · towers read {vision.summary.towers_read}</div>
              {last && <div className="text-[12.5px] text-muted-foreground">Newest: {last.t.toFixed(1)} s, {last.phase}; hand {last.hand.own.join(", ") || "–"}; enemy elixir {last.elixir.enemy.value?.toFixed(1) ?? "–"} ({last.elixir.enemy.kind}); {last.units.length} units</div>}
            </>}
          </Panel>
        </div>
      </Section>
    </div>
  )
}

// A CRForge battle without a window (the same engine and tables), only to compare what a seat is shown with the full
// state. Nothing is drawn: CRForge's own window is in the Visualizer tab.
function ObserverBattle({ reload }: { reload: () => void }) {
  const { job, live, start, stop } = useJob("crforge-observer")
  useEffect(() => { if (job && !live) reload() }, [job, live, reload])
  return (
    <Section title="Game Observer battle" description="Board model against random, Hog 2.6 both sides, at full speed with no window: every 10 ticks the observer's full state is compared with the seat view.">
      <div className="grid gap-4 lg:grid-cols-[320px_minmax(0,1fr)]">
        <Panel className="gap-3">
          {!live ? <Button disabled={!inApp()} onClick={() => start("watch", { engine: "crforge", policy: "board", opponent: "random", deck: "hog", opponent_deck: "hog", battles: 1, speed: 0, observe: true }, "observer battle")}><Radar /> Run observer battle</Button>
            : <Button variant="destructive" onClick={stop}>Stop</Button>}
          <JobStatus job={job} />
          {job?.error && <p className="break-words text-[12px] text-destructive">{job.error}</p>}
        </Panel>
        <StatePanel state={job?.state ?? null} />
      </div>
    </Section>
  )
}

type DeckRow = { id: string; cards: string[] | null; crforge: string; why: string; battles: number; faults: number; battle_s: number[] }
const deckCols: Col<DeckRow>[] = [
  { id: "cards", header: "Deck", accessorFn: (r) => (r.cards ?? []).join(", "), cell: (c) => <span className="line-clamp-1 max-w-[560px]" title={c.getValue() as string}>{c.getValue() as string}</span> },
  { accessorKey: "crforge", header: "CRForge", cell: (c) => <Pill tone={c.getValue() === "playable" ? "good" : "bad"} title={c.row.original.why || undefined}>{c.getValue() as string}</Pill> },
  { accessorKey: "faults", header: "Faults", cell: (c) => <span className="tabular">{c.getValue() as number}</span> },
]
function DecksTab() {
  const s = useCall<{ meta_rows: DeckRow[]; meta_eval: { what?: string } }>("simulation")
  if (s.error) return <ErrorState error={s.error} retry={s.reload} />
  if (!s.data) return <Loading rows={5} />
  if (!s.data.meta_rows.length) return <Empty icon={<Layers />} title="No deck run in CRForge yet" />
  return <Section title="Decks run in CRForge" description={s.data.meta_eval.what ?? "One battle per deck; playable means it ran with no engine fault."}><DataTable columns={deckCols} data={s.data.meta_rows} rowKey={(r) => r.id} maxHeight={560} /></Section>
}

type JobRow = { id: string; kind: string; title: string; status: string; started: number; ended: number | null; code: number | null; log: string; error: string | null }
const jobCols: Col<JobRow>[] = [
  { accessorKey: "id", header: "Job" }, { accessorKey: "title", header: "What" },
  { accessorKey: "status", header: "Status", cell: (c) => <Pill tone={c.getValue() === "running" ? "good" : c.getValue() === "failed" ? "bad" : "idle"}>{c.getValue() as string}</Pill> },
  { accessorKey: "code", header: "Exit" },
  { accessorKey: "log", header: "Log", cell: (c) => <span className="break-all text-[11.5px] text-muted-foreground">{c.getValue() as string}</span> },
]
function Diagnostics() {
  const j = useCall<JobRow[]>("job_list")
  const e = useCall<Engine>("crforge_engine")
  return (
    <div className="space-y-5">
      <Section title="Jobs this session" description="Our own CRForge processes, without windows; ended when Crownlab closes." actions={<Button variant="outline" size="sm" onClick={j.reload}>Refresh</Button>}>
        {j.error ? <ErrorState error={j.error} /> : !j.data ? <Loading /> : <DataTable columns={jobCols} data={j.data} rowKey={(r) => r.id} empty="No job yet." />}
      </Section>
      <Section title="Engine files">
        <Panel>{e.data ? <dl className="grid grid-cols-[160px_1fr] gap-y-1 text-[12.5px]">
          <dt className="text-muted-foreground">Python</dt><dd className="break-all">{e.data.python}</dd>
          <dt className="text-muted-foreground">Tables</dt><dd>{e.data.tables ?? "missing"}</dd>
          <dt className="text-muted-foreground">Card table</dt><dd>{e.data.cards.version} checked against {e.data.cards.checked_against}</dd>
        </dl> : <Loading />}</Panel>
      </Section>
    </div>
  )
}
