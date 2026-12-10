import { Button } from "@/components/ui/button"
import { Panel, Pill, ErrorState, Loading } from "@/components/cf/kit"
import { useCall } from "@/lib/use-call"
import type { Totals } from "@/lib/types"

/** Local aggregate statistics only. No account IDs, device names, network upload or live gameplay. */
export function LocalSummary() {
  const { data, error, loading, reload } = useCall<{ totals: Totals }>("history")
  const totals = data?.totals
  return <Panel className="gap-3">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <p className="font-medium">Your local results</p>
      <Pill>Local only</Pill>
    </div>
    {error ? <ErrorState error={error} retry={reload} /> : loading && !totals ? <Loading rows={2} /> : totals ? <>
      <div className="grid grid-cols-3 gap-3 text-center tabular">
        {([["Wins", totals.wins], ["Losses", totals.losses], ["Draws", totals.draws]] as const).map(([label, count]) => <div key={label} className="rounded-lg border p-3"><p className="text-xs text-muted-foreground">{label}</p><p className="text-lg font-semibold">{count}</p></div>)}
      </div>
      <Button variant="outline" size="sm" onClick={reload}>Refresh local results</Button>
    </> : <p className="text-sm text-muted-foreground">No local results available.</p>}
  </Panel>
}
