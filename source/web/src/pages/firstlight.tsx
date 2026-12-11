// FirstLight inside Crownlab: its released models (FirstLight V4, Everlight, RoyaleFish), battles and evaluation on
// CRForge, training (imitation-learned start + PPO self-play, frozen rival, league) with save / resume, checkpoints,
// comparisons and replays. FirstLight runs in the local simulator only; its visualizer opens separately.
import { useEffect, useState } from "react"
import { Brain, Dumbbell, FlaskConical, History, Swords } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { DataTable, type Col } from "@/components/cf/data-table"
import { Empty, ErrorState, Loading, PageHeader, Panel, Pill, Section, Seg } from "@/components/cf/kit"
import { ReadinessTable } from "@/components/cf/readiness"
import { JobStatus, type SimOptions } from "@/components/cf/sim-runner"
import { CRForgeWindow } from "@/components/cf/crforge-window"
import { useCall } from "@/lib/use-call"
import { call, inApp } from "@/lib/bridge"
import { useJob } from "@/lib/use-job"
import type { PageProps } from "@/lib/nav"

const FAMILIES = new Set(["FirstLight V4", "Everlight", "RoyaleFish"])
type Ck = { name: string; run: string; model: string; iteration: number; deck: string; engine: string; data_version: string; licence: string; created: string; evaluation: { games?: number; win_rate?: number; win_rate_95?: number[] } | null; path: string; goes_on: boolean; comparison: unknown }
let tabKept = "models"

const ckCols: Col<Ck>[] = [
  { accessorKey: "name", header: "Checkpoint", cell: (c) => <span className="font-medium">{c.getValue() as string}</span> },
  { accessorKey: "model", header: "From" },
  { accessorKey: "iteration", header: "Round", cell: (c) => <span className="tabular">{c.getValue() as number}</span> },
  { accessorKey: "deck", header: "Deck" },
  { id: "eval", header: "Evaluation", accessorFn: (r) => r.evaluation?.win_rate ?? null, cell: (c) => {
    const e = c.row.original.evaluation
    return e?.games ? <span className="tabular">{Math.round((e.win_rate ?? 0) * 100)}% of {e.games} <span className="text-muted-foreground">[{e.win_rate_95?.map((x) => Math.round(x * 100)).join("–")}%]</span></span> : <span className="text-muted-foreground">not evaluated</span>
  } },
  { accessorKey: "goes_on", header: "Resume", cell: (c) => <Pill tone={c.getValue() ? "good" : "idle"}>{c.getValue() ? "can resume" : "final"}</Pill> },
  { accessorKey: "created", header: "Made" },
]

export default function FirstLight(_: PageProps) {
  const [tab, setTab] = useState(tabKept)
  const pick = (t: string) => { tabKept = t; setTab(t) }
  return (
    <div className="space-y-5">
      <PageHeader title="Training Lab" description="FirstLight V4, Everlight and RoyaleFish: local simulator models, training, evaluation and checkpoints. No connection to the official game." />
      <Seg label="FirstLight sections" value={tab} set={pick} items={[
        { k: "models", n: "Models" }, { k: "battle", n: "Battles & evaluation" }, { k: "train", n: "Training" },
        { k: "results", n: "Checkpoints & results" }, { k: "replays", n: "Replays" }]} />
      {tab === "models" && <Models />}
      {tab === "battle" && <CRForgeWindow section="firstlight" defaults={{ seat0: "everlight", seat1: "general" }} />}
      {tab === "train" && <Training />}
      {tab === "results" && <Results />}
      {tab === "replays" && <Replays section="firstlight-replay" />}
    </div>
  )
}

type GeneralRun = { device: string; running: boolean; exit_code?: number | null; name?: string; checkpoint?: string; tail?: string }
type GeneralScore = { wins: number; games: number; update: number; decisions: number; opponent: string }
type SavedGeneralRun = { name: string; checkpoint: string; replay: string; updated_at: number; decks: string[]; opponent: string; eval_opponent: string; source: string; device: string; running: boolean; last_update: number; evaluations: Record<string, GeneralScore>; history: Record<string, GeneralScore[]> }
export function GeneralTraining() {
  const [runs, setRuns] = useState<Record<string, GeneralRun>>({})
  const [saved, setSaved] = useState<SavedGeneralRun[]>([])
  const [names, setNames] = useState<Record<string, string>>({ cuda: "", cpu: "" })
  const [minutes, setMinutes] = useState("60")
  const [updates, setUpdates] = useState("100")
  const [firstDeck, setFirstDeck] = useState("starter")
  const [secondDeck, setSecondDeck] = useState("hog")
  const [opponent, setOpponent] = useState("self")
  const [initFrom, setInitFrom] = useState("")
  const [message, setMessage] = useState("")
  const refresh = () => {
    void call<Record<string, GeneralRun>>("general_train_status").then(setRuns).catch(e => setMessage(String(e)))
    void call<SavedGeneralRun[]>("general_train_runs").then(setSaved).catch(e => setMessage(String(e)))
  }
  useEffect(() => { refresh(); const timer = window.setInterval(refresh, 3000); return () => window.clearInterval(timer) }, [])
  const action = async (device: string, command: "start" | "resume" | "stop") => {
    setMessage("")
    try {
      if (command === "stop") {
        const result = await call<{ note?: string }>("general_train_stop", device)
        setMessage(result.note || "Training stopped. The latest completed update is saved.")
      }
      else await call("general_train_start", device, names[device], command === "resume", Number(minutes), Number(updates),
        firstDeck === secondDeck ? firstDeck : `${firstDeck},${secondDeck}`, opponent, command === "start" ? initFrom : "")
      refresh()
    } catch (e) { setMessage(String(e)) }
  }
  const watch = async (run: SavedGeneralRun) => {
    setMessage("")
    try { await call("crforge_open", { mode: "replay", path: run.replay, external: true }) }
    catch (e) { setMessage(String(e)) }
  }
  const valid = Number.isInteger(Number(minutes)) && Number(minutes) >= 1 && Number(minutes) <= 1440 &&
    Number.isInteger(Number(updates)) && Number(updates) >= 1 && Number(updates) <= 1000000
  const selectedDecks = firstDeck === secondDeck ? [firstDeck] : [firstDeck, secondDeck]
  const choose = async (run: SavedGeneralRun) => {
    setMessage("")
    try {
      const old = run.opponent === "unknown" ? await call<{ device: string; training_decks: string; opponent: string; update: number }>("general_train_checkpoint", run.name) : null
      const decks = old?.training_decks?.split(",") || run.decks
      const device = (old?.device || run.device) === "cpu" ? "cpu" : "cuda"
      setNames(s => ({ ...s, [device]: run.name }))
      if (decks[0]) setFirstDeck(decks[0])
      setSecondDeck(decks[1] || decks[0] || "hog")
      setOpponent(old?.opponent || run.opponent)
      setInitFrom("")
      setUpdates(String(Math.max(run.last_update, old?.update || 0) + 100))
      setSaved(s => s.map(row => row.name === run.name ? { ...row, device, opponent: old?.opponent || row.opponent, decks, last_update: Math.max(row.last_update, old?.update || 0) } : row))
      setMessage(`Selected ${run.name}. Continue on the ${device.toUpperCase()} lane with the original settings.`)
    } catch (e) { setMessage(String(e)) }
  }
  return <Section title="Train a model in CRForge" description="Choose decks, let the model play automatically, inspect saved results, then continue the same checkpoint in later sessions. This trains in the background; the visualizer is for watching battles.">
    <Panel className="gap-2 text-sm">
      <div className="font-medium">What each page does</div>
      <p>AI models shows which weights are available. This Training tab creates and improves a local checkpoint. CRForge Simulator runs battles and shows replays. A saved checkpoint is a simulator model, not automatically a live Play model.</p>
    </Panel>
    <div className="grid gap-2 text-sm"><label htmlFor="general-opponent">Training opponent</label>
      <Select value={opponent} onValueChange={setOpponent}><SelectTrigger id="general-opponent" aria-label="Training opponent"><SelectValue /></SelectTrigger><SelectContent>
        <SelectItem value="self">Self-play — the model plays against itself</SelectItem>
        <SelectItem value="scripted">Scripted bot — harder benchmark</SelectItem>
        <SelectItem value="random">Random bot — basic practice</SelectItem>
      </SelectContent></Select>
      <p className="text-xs text-muted-foreground">New evaluations use a fixed random opponent. Older results retain their original opponent label. Self-play alone does not guarantee improvement; compare win rates against the same opponent.</p>
    </div>
    <div className="grid gap-2 text-sm"><label htmlFor="general-start-from">Start a new run from</label>
      <Select value={initFrom || "fresh"} onValueChange={v => setInitFrom(v === "fresh" ? "" : v)}><SelectTrigger id="general-start-from" aria-label="Start a new run from"><SelectValue /></SelectTrigger><SelectContent>
        <SelectItem value="fresh">Fresh model</SelectItem>
        {saved.map(run => <SelectItem key={run.name} value={run.name}>{run.name} · update {run.last_update}</SelectItem>)}
      </SelectContent></Select>
      <p className="text-xs text-muted-foreground">Choose a saved weight to start a separate run with a different opponent. The original file stays intact. Use a new run name.</p>
    </div>
    <div className="grid gap-3 md:grid-cols-2">
      <div className="grid gap-1 text-sm">Training deck<Select value={firstDeck} onValueChange={setFirstDeck}><SelectTrigger aria-label="Training deck"><SelectValue /></SelectTrigger><SelectContent>{Object.keys({ starter: 1, hog: 1, giant: 1, lava: 1 }).map(d => <SelectItem key={d} value={d}>{d}</SelectItem>)}</SelectContent></Select></div>
      <div className="grid gap-1 text-sm">Second deck (same for one deck)<Select value={secondDeck} onValueChange={setSecondDeck}><SelectTrigger aria-label="Second training deck"><SelectValue /></SelectTrigger><SelectContent>{Object.keys({ starter: 1, hog: 1, giant: 1, lava: 1 }).map(d => <SelectItem key={d} value={d}>{d}</SelectItem>)}</SelectContent></Select></div>
      <label className="grid gap-1 text-sm">Minutes this session<Input type="number" min={1} max={1440} value={minutes} onChange={e => setMinutes(e.target.value)} /></label>
      <label className="grid gap-1 text-sm">Stop at update number<Input type="number" min={1} max={1000000} value={updates} onChange={e => setUpdates(e.target.value)} /></label>
    </div>
    <p className="text-xs text-muted-foreground">A session ends at its time limit or update target. Stop finishes the current update and saves it. To train longer, select a saved run and set a higher target.</p>
    <div className="grid gap-3 md:grid-cols-2">{(["cuda", "cpu"] as const).map(device => {
      const run = runs[device]
      const selected = saved.find(s => s.name === names[device])
      const matches = !selected || (selected.opponent === "unknown" || selected.opponent === opponent) &&
        (selected.device === "unknown" || selected.device === device) && selected.decks.join(",") === selectedDecks.join(",")
      return <Panel key={device} className="gap-2">
        <div className="font-medium">{device === "cuda" ? "GPU training" : "CPU training"} · {run?.running ? "running" : run?.exit_code === 0 ? "finished" : run?.exit_code == null ? "idle" : "stopped or failed"}</div>
        <Input aria-label={`${device} run name`} placeholder="Unique run name" value={names[device]} onChange={e => setNames(s => ({ ...s, [device]: e.target.value }))} />
        <div className="flex flex-wrap gap-2">{run?.running ? <Button variant="destructive" onClick={() => void action(device, "stop")}>Stop and save</Button> : <>
          <Button disabled={!inApp() || !valid || Boolean(selected) || initFrom === names[device] || !/^[A-Za-z0-9_-]{1,48}$/.test(names[device])} onClick={() => void action(device, "start")}>Start new run</Button>
          <Button variant="outline" disabled={!inApp() || !valid || !selected || !matches || Number(updates) <= (selected?.last_update ?? 0)} onClick={() => void action(device, "resume")}>Continue saved run</Button>
        </>}</div>
        {selected && <p className="text-xs text-muted-foreground">Saved update {selected.last_update}. {matches ? "Set a higher target to continue." : "Use this run's original decks, opponent and device."}</p>}
        {run?.checkpoint && <p className="break-all text-xs text-muted-foreground">Checkpoint: {run.checkpoint}</p>}
        {run?.tail && <pre className="max-h-40 overflow-auto whitespace-pre-wrap text-xs">{run.tail}</pre>}
      </Panel>
    })}</div>
    <Panel className="gap-2"><div className="font-medium">Saved model files</div>
      {saved.length === 0 ? <p className="text-sm text-muted-foreground">No saved run yet. Start a new run above.</p> : saved.map(run => <div key={run.name} className="flex flex-wrap items-center gap-2 border-t pt-2 text-sm">
        <Button size="sm" variant="outline" onClick={() => choose(run)}>Select {run.name}</Button>
        {run.replay && <Button size="sm" variant="outline" onClick={() => void watch(run)}>Watch last training battle</Button>}
        <span>update {run.last_update} · {run.decks.join(" + ") || "unknown decks"} · {run.opponent}{run.source ? ` · from ${run.source}` : ""} · {run.running ? "training" : "saved"}</span>
        <span className="w-full break-all text-xs text-muted-foreground">{run.checkpoint}</span>
        {run.replay && <span className="w-full text-xs text-muted-foreground">The viewer opens the latest completed training battle as a replay. It does not show the current in-progress battle.</span>}
        <span className="w-full text-xs">{Object.entries(run.evaluations).map(([deck, e]) => `${deck}: ${e.wins}/${e.games} wins vs ${e.opponent}`).join(" · ") || "No completed evaluation yet"}</span>
        {Object.entries(run.history).map(([deck, scores]) => <span key={deck} className="w-full text-xs text-muted-foreground">{deck} progress: {scores.map(e => `u${e.update} ${e.wins}/${e.games} vs ${e.opponent}`).join(" → ")}</span>)}
      </div>)}
    </Panel>
    {message && <p role="alert" className="text-sm text-destructive">{message}</p>}
  </Section>
}

function Models() {
  return (
    <div className="space-y-5">
      <Section title="Models and what they need" description="Weights are checked against the pinned SHA-256 of each release. RoyaleFish's licence allows the simulator only.">
        <ReadinessTable filter={(m) => FAMILIES.has(m.family)} title="FirstLight models" />
      </Section>
      <div className="grid gap-3 md:grid-cols-3">
        <Panel className="gap-1.5"><div className="flex items-center gap-2 text-[14px] font-semibold"><Brain className="size-4" />Decision engine</div>
          <p className="text-[12.5px] text-muted-foreground">FirstLight reads the seat view (hand, elixir, units, towers, enemy plays seen) through its own contracts and answers a card and a tile, or wait. The same model files, unchanged.</p></Panel>
        <Panel className="gap-1.5"><div className="flex items-center gap-2 text-[14px] font-semibold"><Swords className="size-4" />Engine</div>
          <p className="text-[12.5px] text-muted-foreground">CRForge is the simulator FirstLight plays on here (Battles tab). FirstLight's own Tkinter window is not used.</p></Panel>
        <Panel className="gap-1.5"><div className="flex items-center gap-2 text-[14px] font-semibold"><Dumbbell className="size-4" />Training</div>
          <p className="text-[12.5px] text-muted-foreground">PPO self-play from an imitation-learned start (IL, Active IL, General), against itself, a frozen copy, a mix or a league. Saved each round; resumable.</p></Panel>
      </div>
    </div>
  )
}

function Training() {
  const opts = useCall<SimOptions>("sim_options")
  const { job, error, live, start, stop, log } = useJob("firstlight-train")
  const [o, setO] = useState({ run: "", policy: "everlight", mode: "mix", deck: "hog", opponent_deck: "hog", iterations: "1", minutes: "10", resume: false })
  if (opts.error) return <ErrorState error={opts.error} retry={opts.reload} />
  if (!opts.data) return <Loading rows={4} />
  const fl = opts.data.policies.filter((p) => p.firstlight || p.key === "board")
  const selected = fl.find(p => p.key === o.policy)
  const valid = inApp() && Boolean(selected && !selected.why) && opts.data.engines.includes("crforge") &&
    opts.data.decks.some(d => d.key === o.deck && d.cards.length === 8) &&
    /^[A-Za-z0-9_-]+$/.test(o.run.trim()) && /^\d+$/.test(o.iterations) && Number(o.iterations) >= 1 && Number(o.iterations) <= 100000 &&
    /^\d+$/.test(o.minutes) && Number(o.minutes) >= 1 && Number(o.minutes) <= 1440
  const set = (k: string) => (v: string | boolean) => setO((s) => ({ ...s, [k]: v }))
  const rounds = log.filter((e) => ["iteration", "progress", "status", "training", "comparison", "skipped", "memory"].includes(e.event)).slice(-10)
  return (
    <div className="grid gap-4 lg:grid-cols-[360px_minmax(0,1fr)]">
      <Panel className="gap-3">
        <div className="text-[14px] font-semibold">New training run</div>
        <p className="text-[12px] text-muted-foreground">Ready, not started: nothing trains until you press Start. Short runs by default (1 round, 10 minutes at most). Trained models are saved as new checkpoints; the released weights are never changed.</p>
        <div className="grid gap-1.5"><Label htmlFor="fl-run" className="text-[12px] text-muted-foreground">Run name</Label>
          <Input id="fl-run" className="h-9" placeholder="letters, digits, - and _" value={o.run} onChange={(e) => set("run")(e.target.value)} /></div>
        <div className="grid gap-1.5"><Label className="text-[12px] text-muted-foreground">Start from</Label>
          <Select value={o.policy} onValueChange={set("policy")}><SelectTrigger className="h-9 w-full" aria-label="Start from"><SelectValue /></SelectTrigger>
            <SelectContent>{fl.map((p) => <SelectItem key={p.key} value={p.key} disabled={Boolean(p.why)}>{p.name}</SelectItem>)}</SelectContent></Select></div>
        <div className="grid gap-1.5"><Label className="text-[12px] text-muted-foreground">Opponents</Label>
          <Seg label="Training mode" value={o.mode} set={set("mode")} items={[{ k: "self", n: "Self-play" }, { k: "frozen", n: "Frozen" }, { k: "mix", n: "Mix" }, { k: "league", n: "League" }]} /></div>
        <div className="grid gap-1.5"><Label className="text-[12px] text-muted-foreground">Deck</Label>
          <Select value={o.deck} onValueChange={set("deck")}><SelectTrigger className="h-9 w-full" aria-label="Deck"><SelectValue /></SelectTrigger>
            <SelectContent>{opts.data.decks.map((d) => <SelectItem key={d.key} value={d.key}>{d.name}</SelectItem>)}</SelectContent></Select></div>
        <div className="grid grid-cols-2 gap-2">
          <div className="grid gap-1.5"><Label htmlFor="fl-it" className="text-[12px] text-muted-foreground">Rounds</Label><Input id="fl-it" className="h-9" type="number" min={1} value={o.iterations} onChange={(e) => set("iterations")(e.target.value)} /></div>
          <div className="grid gap-1.5"><Label htmlFor="fl-min" className="text-[12px] text-muted-foreground">Minutes at most</Label><Input id="fl-min" className="h-9" type="number" min={1} value={o.minutes} onChange={(e) => set("minutes")(e.target.value)} /></div>
        </div>
        <label className="flex items-center gap-2 text-[13px]"><input type="checkbox" checked={o.resume} onChange={(e) => set("resume")(e.target.checked)} /> Resume this run</label>
        <div className="flex gap-2">
          {!live ? <Button disabled={!valid} onClick={() => start("train", { ...o, run: o.run.trim(), engine: "crforge", iterations: Number(o.iterations), minutes: Number(o.minutes), opponent_deck: o.deck, speed: 0 }, `train ${o.run.trim()}`)}>Start local training</Button>
            : <Button variant="destructive" onClick={stop}>Stop (keeps the last saved round)</Button>}
        </div>
        {!inApp() && <p className="text-sm text-muted-foreground">Training requires the desktop application.</p>}
        {selected?.why && <p role="status" className="text-sm text-muted-foreground">{selected.why}</p>}
        <JobStatus job={job} />
        {error && <p className="text-[12px] text-destructive">{error.message}</p>}
        {job?.error && <p className="break-words text-[12px] text-destructive">{job.error}</p>}
      </Panel>
      <Panel className="gap-3">
        <div className="text-[14px] font-semibold">Progress</div>
        {!job ? <Empty icon={<Dumbbell />} title="No training run">Settings are kept here; a run's rounds, evaluations and saved checkpoints appear as they happen.</Empty> : <>
          <div className="text-[12.5px] text-muted-foreground break-all">Log: {job.log}</div>
          {rounds.length ? <ul className="space-y-1 text-[12.5px]">{rounds.map((e) => <li key={e.seq} className="tabular">{e.event} · {JSON.stringify(Object.fromEntries(Object.entries(e).filter(([k]) => !["seq", "event"].includes(k)))).slice(0, 180)}</li>)}</ul>
            : <p className="text-[12.5px] text-muted-foreground">Waiting for the first round…</p>}
        </>}
      </Panel>
    </div>
  )
}

function Results() {
  const r = useCall<Ck[]>("sim_checkpoints")
  if (r.error) return <ErrorState error={r.error} retry={r.reload} />
  if (!r.data) return <Loading rows={4} />
  if (!r.data.length) return <Empty icon={<FlaskConical />} title="No trained checkpoints yet">A training run saves one checkpoint per round, with its evaluation against the weights it started from.</Empty>
  return <DataTable columns={ckCols} data={r.data} rowKey={(c) => c.path} />
}

export function Replays({ section }: { section: string }) {
  const opts = useCall<SimOptions>("sim_options")
  const { job, live, start, stop } = useJob(section)
  const [file, setFile] = useState("")
  if (opts.error) return <ErrorState error={opts.error} retry={opts.reload} />
  if (!opts.data) return <Loading rows={4} />
  if (!opts.data.replays.length) return <Empty icon={<History />} title="No simulator replays yet">Every finished battle is saved and can be played again here, exactly.</Empty>
  return (
    <div className="grid gap-4 lg:grid-cols-[360px_minmax(0,1fr)]">
      <Panel className="gap-3">
        <div className="text-[14px] font-semibold">Play a battle again</div>
        <Select value={file} onValueChange={setFile}><SelectTrigger className="h-9 w-full" aria-label="Replay"><SelectValue placeholder="Choose a replay" /></SelectTrigger>
          <SelectContent>{opts.data.replays.map((r) => <SelectItem key={r.path} value={r.path}>{r.name}</SelectItem>)}</SelectContent></Select>
        <div className="flex gap-2">{!live ? <Button disabled={!inApp() || !file} onClick={() => start("replay", { file, speed: 2, observe: true }, "replay")}>Play replay</Button> : <Button variant="destructive" onClick={stop}>Stop</Button>}</div>
        <JobStatus job={job} />
        {job?.result && <p className="text-[12.5px]">Same result as recorded: <b>{String((job.result as { same_as_recorded?: boolean }).same_as_recorded ?? "–")}</b></p>}
      </Panel>
      <Panel className="gap-2">
        <div className="text-[14px] font-semibold">Result</div>
        {!job ? <p className="text-[12.5px] text-muted-foreground">The battle is played again in the engine it was recorded on; its result is checked against the recording. To watch a battle, use CRForge's own window (Battles tab).</p>
          : <p className="text-[12.5px]">{job.frame ? `${job.frame.seconds.toFixed(1)} s · tick ${job.frame.tick}` : "–"}{job.result ? ` · winner ${String((job.result as { winner?: number }).winner ?? "–")}` : ""}</p>}
      </Panel>
    </div>
  )
}
