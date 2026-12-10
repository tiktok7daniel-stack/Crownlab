import { useEffect, useState } from "react"
import { Button } from "@/components/ui/button"
import { Panel, Section } from "@/components/cf/kit"

// A manual on-device break clock. No game input, background automation or session changes.
const DURATIONS = [5,10,15,20,30]
function read(key: string): string | null {
  try { return localStorage.getItem(key) } catch { return null }
}
function write(key: string, value: string) {
  try { localStorage.setItem(key,value) } catch { /* preference is still usable in this view */ }
}
export function BreakOptions() {
  const [minutes,setMinutes] = useState(() => {const n=Number(read("cf-manual-break-minutes")); return DURATIONS.includes(n) ? n : 10})
  const [deadline,setDeadline] = useState(() => {const n=Number(read("cf-manual-break-deadline")); return Number.isSafeInteger(n) && n > 0 && n <= Date.now()+30*60000 ? n : 0})
  const [now,setNow] = useState(Date.now)
  useEffect(() => { if (!deadline) return; const t=window.setInterval(()=>setNow(Date.now()),1000); return ()=>window.clearInterval(t) },[deadline])
  const seconds=Math.max(0,Math.ceil((deadline-now)/1000))
  const active=deadline>0 && seconds>0
  const start=()=>{ const t=Date.now(); const end=t+minutes*60000; setNow(t); setDeadline(end); write("cf-manual-break-deadline",String(end)) }
  const clear=()=>{setDeadline(0);write("cf-manual-break-deadline","0")}
  return <Section title="AFK breaks" description="Manual break timer; does not control the game or run background gameplay.">
    <Panel className="gap-4">
      <label className="text-sm font-medium">Break duration
        <select className="ml-3 rounded border bg-background p-2" value={minutes} disabled={active}
          onChange={e=>{const n=Number(e.target.value);if(DURATIONS.includes(n)){setMinutes(n);write("cf-manual-break-minutes",String(n))}}}>
          {DURATIONS.map(n=><option key={n} value={n}>{n} minutes</option>)}
        </select>
      </label>
      <p role="status" className="tabular text-lg font-medium">{active ? Math.floor(seconds/60)+":"+String(seconds%60).padStart(2,"0") : deadline ? "Break finished" : "No active break"}</p>
      <div className="flex flex-wrap gap-2">
        <Button disabled={active} onClick={start}>Start manual break</Button>
        <Button variant="outline" disabled={!deadline} onClick={clear}>Clear break</Button>
      </div>
      <p className="text-sm text-muted-foreground">The deadline is kept on this device. Open this tab to check the remaining time. No automatic pause, resume or in-game actions are performed.</p>
    </Panel>
  </Section>
}
export function EmoteOptions() {
  return <Section title="Emotes" description="In-game emotes are controlled manually in the game.">
    <Panel className="gap-2">
      <p className="font-medium">Manual use only</p>
      <p className="text-sm text-muted-foreground">This build does not expose a verified emote integration. No automated emote controls or success messages are shown.</p>
    </Panel>
  </Section>
}
