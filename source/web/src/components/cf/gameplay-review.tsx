import { useRef, useState, type ChangeEvent, type DragEvent } from "react"
import { Button } from "@/components/ui/button"
import { Panel, Section } from "@/components/cf/kit"
import { addReaction, cancelCard, emptyLab, parseReview, placeCard, reactionShares, reactions, selectCard, type ReviewFrame } from "@/lib/gameplay-review"

const exampleHand = ["Knight", "Fireball", "Cannon", "Skeletons"]
const dragType = "application/x-crownlab-offline-card"
const pct = (p: number) => (p * 100).toFixed(1) + "%"

export function GameplayReview() {
  const [frames, setFrames] = useState<ReviewFrame[]>([])
  const [index, setIndex] = useState(0)
  const [filename, setFilename] = useState("")
  const [error, setError] = useState("")
  const [loading, setLoading] = useState(false)
  const [lab, setLab] = useState(emptyLab)
  const [weights, setWeights] = useState<number[]>(Array(8).fill(10))
  const request = useRef(0)
  const frame = frames[index]
  const hand = frame?.scores.length ? frame.scores.map(c=>c.name).slice(0,4) : exampleHand
  const shares = reactionShares(weights)
  async function load(e: ChangeEvent<HTMLInputElement>) {
    const file = e.currentTarget.files?.[0]
    e.currentTarget.value = ""
    if (!file) return
    const id = ++request.current
    setLoading(true); setError(""); setFrames([]); setFilename(""); setIndex(0); setLab(emptyLab())
    try {
      if (file.size > 5_000_000) throw new Error("Replay exceeds the 5 MB file limit")
      const parsed = parseReview(await file.text())
      if (id !== request.current) return
      setFrames(parsed); setFilename(file.name)
    } catch (e) {
      if (id === request.current) setError(e instanceof Error ? e.message : String(e))
    } finally { if (id === request.current) setLoading(false) }
  }
  function moveFrame(next: number) {
    if (next < 0 || next >= frames.length) return
    setIndex(next); setLab(emptyLab())
  }
  function drop(e: DragEvent<HTMLButtonElement>, tile: number) {
    e.preventDefault()
    const value = e.dataTransfer.getData(dragType)
    if (!/^[0-3]$/.test(value)) return
    const slot = Number(value)
    setLab(current => current.selected === slot ? placeCard(current,tile,hand) : current)
  }
  return <div className="space-y-4" aria-label="Offline gameplay review">
    <Panel className="gap-3">
      <h2 className="font-semibold">Offline review lab</h2>
      <p className="text-sm text-muted-foreground">Local practice and replay inspection only. No game inputs, emulator connection, or automated reactions. Imported files stay in this page.</p>
      <label className="text-sm font-medium" htmlFor="review-file">Open recorded decision JSONL</label>
      <input id="review-file" type="file" accept=".jsonl,.ndjson,.json,text/plain,application/json" onChange={e=>void load(e)} className="max-w-full text-sm" />
      {loading && <p role="status">Reading replay…</p>}
      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
      {frame ? <>
        <p className="break-all text-xs text-muted-foreground">{filename} · Record {index+1} of {frames.length} · Frame {frame.frame}</p>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="outline" disabled={index===0} onClick={()=>moveFrame(index-1)}>Previous</Button>
          <Button size="sm" variant="outline" disabled={index===frames.length-1} onClick={()=>moveFrame(index+1)}>Next</Button>
        </div>
        <p className="text-sm">Recorded outcome: <strong>{frame.outcome}</strong>{frame.card ? " · "+frame.card : ""}</p>
        {frame.playProbability !== null ? <>
          <p className="text-sm">Model play score: <strong>{pct(frame.playProbability)}</strong></p>
          <p className="text-xs text-muted-foreground">Farmer policy replay output. Conditional scores over the recorded hand; affordability and legal placement are not established. Not a win probability.</p>
          {frame.scores.map(c=><div key={c.name} className="space-y-1">
            <div className="flex justify-between gap-2 text-sm"><span className="break-all">{c.name}</span><span>{pct(c.probability)}</span></div>
            <div className="h-2 overflow-hidden rounded bg-muted" role="progressbar" aria-label={c.name+" recorded score"} aria-valuemin={0} aria-valuemax={100} aria-valuenow={c.probability*100}>
              <div className="h-full bg-primary" style={{width:pct(c.probability)}}/>
            </div>
          </div>)}
        </> : <p className="text-sm text-muted-foreground">No per-card scores were recorded in this event. Scores are not estimated or invented.</p>}
      </> : <p className="text-sm text-muted-foreground">No replay selected. The practice hand below is a synthetic example.</p>}
    </Panel>
    <Section title="Manual placement practice — simulated">
      <Panel className="gap-3">
        <p className="text-xs text-muted-foreground">{frame?.scores.length ? "Cards from the selected recorded hand. This is not a reconstruction of battle legality." : "Synthetic practice cards, not live game data."} Select or drag a card, then choose a tile. Cancel clears the selection without placing a card.</p>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {hand.map((card,slot)=><Button key={slot} draggable aria-pressed={lab.selected===slot} variant={lab.selected===slot?"default":"outline"} className="h-auto min-h-10 whitespace-normal break-all" onClick={()=>setLab(s=>selectCard(s,slot,hand))}
            onDragStart={e=>{e.dataTransfer.effectAllowed="move";e.dataTransfer.setData(dragType,String(slot));setLab(s=>selectCard(s,slot,hand))}}
            onDragEnd={()=>setLab(cancelCard)}>{card}</Button>)}
        </div>
        <div className="grid grid-cols-6 gap-1" aria-label="Practice arena">
          {Array.from({length:24},(_,tile)=>{
            const placed = [...lab.placements].reverse().find(p=>p.tile===tile)
            return <button key={tile} type="button" aria-label={"Tile "+(tile+1)+(placed?", "+placed.card:"")} className="min-h-12 min-w-0 overflow-hidden rounded border bg-muted/40 p-1 text-[10px] break-all hover:bg-muted focus-visible:outline focus-visible:outline-primary"
              onDragOver={e=>{if(e.dataTransfer.types.includes(dragType)){e.preventDefault();e.dataTransfer.dropEffect="move"}}}
              onDrop={e=>drop(e,tile)} onClick={()=>setLab(s=>placeCard(s,tile,hand))}>{placed?.card ?? "·"}</button>
          })}
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" size="sm" disabled={lab.selected===null} onClick={()=>setLab(cancelCard)}>Cancel selection</Button>
          <Button variant="outline" size="sm" onClick={()=>setLab(emptyLab())}>Reset practice</Button>
        </div>
        <p role="status" className="text-xs text-muted-foreground">{lab.selected!==null ? "Selected: "+hand[lab.selected] : "No card held"} · {lab.placements.length} simulated placements</p>
      </Panel>
    </Section>
    <Section title="Reaction review — simulated">
      <Panel className="gap-3">
        <p className="text-xs text-muted-foreground">Manual reactions are logged only in this lab. Slot weights display relative shares; no reactions are sent to a game.</p>
        <div className="flex flex-wrap gap-2">{reactions.map(r=><Button key={r} variant="outline" size="sm" onClick={()=>setLab(s=>addReaction(s,r))}>{r}</Button>)}</div>
        <p className="text-sm break-words" aria-live="polite">{lab.reactions.length ? lab.reactions.join(" · ") : "No simulated reactions"}</p>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">{weights.map((w,i)=><label key={i} className="min-w-0 text-xs">Slot {i+1} · {pct(shares[i])}
          <input type="number" min={0} max={100} step={1} value={w} aria-label={"Reaction slot "+(i+1)+" weight"} onChange={e=>{const n=e.currentTarget.valueAsNumber;if(Number.isInteger(n)&&n>=0&&n<=100)setWeights(old=>old.map((v,j)=>j===i?n:v))}} className="block w-full rounded border bg-background p-1 text-sm"/>
        </label>)}</div>
        {weights.every(w=>w===0) && <p className="text-xs text-muted-foreground">All slots disabled.</p>}
      </Panel>
    </Section>
  </div>
}
