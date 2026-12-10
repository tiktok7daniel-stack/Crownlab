import { useState } from "react"
import { Button } from "@/components/ui/button"
import { Panel, Pill, ErrorState, Loading } from "@/components/cf/kit"
import { useCall } from "@/lib/use-call"
import type { Totals } from "@/lib/types"

/** Local aggregate statistics only. No account IDs, device names, network upload or live gameplay. */
export function LocalSummary({ overlay = false }: { overlay?: boolean }) {
  const { data, error, loading, reload } = useCall<{ totals: Totals }>("history")
  const [copied, setCopied] = useState(false)
  const totals = data?.totals
  const summary = totals ? ["Crownlab — local match summary", "Wins: " + totals.wins, "Losses: " + totals.losses, "Draws: " + totals.draws, "Win rate: " + (totals.win_rate == null ? "Not available" : ((totals.wins + totals.losses) ? (100 * totals.wins / (totals.wins + totals.losses)).toFixed(1) + "%" : "Not available"))].join("\n") : ""
  const copy = async () => {
    try { await navigator.clipboard.writeText(summary); setCopied(true) }
    catch { setCopied(false) }
  }
  return <Panel className="gap-3">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <p className="font-medium">{overlay ? "Stream summary preview" : "Your local results"}</p>
      <Pill>Local only</Pill>
    </div>
    {error ? <ErrorState error={error} retry={reload} /> : loading && !totals ? <Loading rows={2} /> : totals ? <>
      <div className="grid grid-cols-3 gap-3 text-center tabular">
        {([["Wins", totals.wins], ["Losses", totals.losses], ["Draws", totals.draws]] as const).map(([label, count]) => <div key={label} className="rounded-lg border p-3"><p className="text-xs text-muted-foreground">{label}</p><p className="text-lg font-semibold">{count}</p></div>)}
      </div>
      {overlay && <><textarea aria-label="Stream summary" readOnly value={summary} className="min-h-28 w-full rounded-md border bg-background p-3 font-mono text-xs" onFocus={e => e.currentTarget.select()} /><div className="flex flex-wrap gap-2"><Button variant="outline" size="sm" onClick={() => void copy()}>{copied ? "Copied" : "Copy summary"}</Button><Button variant="outline" size="sm" onClick={() => { setCopied(false); reload() }}>Refresh</Button></div><p className="text-xs text-muted-foreground">Copy or select the text for your own stream. This is a snapshot, not an automatic OBS connection.</p></>}
      {!overlay && <Button variant="outline" size="sm" onClick={reload}>Refresh local results</Button>}
    </> : <p className="text-sm text-muted-foreground">No local results available.</p>}
  </Panel>
}
