// Replays & History: one sidebar entry for what was played and what was learned from it (matches, replay analysis,
// evidence, performance). Each tab is the page it replaces, unchanged.
import { lazy, Suspense, useState } from "react"
import { Seg, Loading } from "@/components/cf/kit"
import type { PageProps } from "@/lib/nav"

const History = lazy(() => import("@/pages/history"))
const Replays = lazy(() => import("@/pages/replays"))
const Knowledge = lazy(() => import("@/pages/knowledge"))
const Performance = lazy(() => import("@/pages/performance"))
let kept = "matches"

export default function Records(_: PageProps) {
  const [tab, setTab] = useState(kept)
  const pick = (t: string) => { kept = t; setTab(t) }
  return (
    <div className="min-w-0 space-y-4">
      <nav aria-label="Replay and history sections" className="flex flex-wrap gap-2">
      <Seg label="Replays and history" value={tab} set={pick} items={[
        { k: "matches", n: "Match history" }, { k: "replays", n: "Replay analysis" }, { k: "evidence", n: "Evidence" }, { k: "performance", n: "Performance" }]} />
      </nav>
      <Suspense fallback={<Loading rows={5} />}>
        {tab === "matches" && <History />}
        {tab === "replays" && <Replays />}
        {tab === "evidence" && <Knowledge />}
        {tab === "performance" && <Performance />}
      </Suspense>
    </div>
  )
}
