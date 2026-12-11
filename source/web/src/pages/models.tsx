import { useRef, useState } from "react"
import { Bot, ExternalLink, RefreshCw, Cpu, HardDrive } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Panel, PageHeader, Pill, ErrorState, Loading, Empty, DeckStrip } from "@/components/cf/kit"
import { useApp } from "@/lib/app-state"
import { call } from "@/lib/bridge"
import { useCall } from "@/lib/use-call"
import type { DeckPicture, Model, ModelsAnswer } from "@/lib/types"
import type { PageKey } from "@/lib/nav"
import { ReadinessTable } from "@/components/cf/readiness"
import { Section } from "@/components/cf/kit"

const MODE: Record<string, string> = { crforge: "Plays in CRForge", simulator: "Simulator network", reviewed: "Reviewed checkpoint", inventory: "Listed only", replay: "Plays live" }

export default function Models({ go }: { go: (p: PageKey) => void }) {
  const { data, error, loading, reload } = useCall<ModelsAnswer>("models")
  const { app, state, refresh } = useApp()
  const [selecting, setSelecting] = useState("")
  const pending = useRef(false)
  const backend = state?.memory_backend
  const ready = data?.models.filter((m) => m.ready) ?? []
  const other = data?.models.filter((m) => !m.ready) ?? []
  return (
    <div className="space-y-6">
      <PageHeader title="AI Models" description="Model inventory and local prerequisites. An available file is not proof of runtime compatibility or model accuracy."
        actions={<>
          <Button variant="outline" disabled={loading} onClick={reload}><RefreshCw /> {loading ? "Loading…" : "Reload"}</Button>
          <Button variant="outline" disabled={!app} onClick={() => call("open_library").catch((e) => toast.error(e.message))}><ExternalLink /> Model library</Button>
        </>} />
      <Section title="Build and test your own model" description="This page lists model readiness. Your CRForge training runs and policy.pt files are managed in the simulator, and a trained file needs separate validation before live Play.">
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" onClick={() => go("crforge")}>Open CRForge training</Button>
          <Button variant="outline" onClick={() => go("firstlight")}>Training Lab</Button>
        </div>
      </Section>
      <Section title="RoyaleMind integration status" description="Inventory and reported session status only. No live memory or game compatibility is established by this page.">
        <Panel className="gap-3">
          {!backend ? <p className="text-sm text-muted-foreground">Status available in the running desktop app.</p> : <>
            <div className="flex flex-wrap gap-2">
              {backend.modules && <Pill>{Object.values(backend.modules).filter(Boolean).length}/{Object.keys(backend.modules).length} module files present</Pill>}
              <Pill tone={backend.larryzero.ready ? "info" : "idle"}>LarryZero: {backend.larryzero.ready ? "Weight check passed" : backend.larryzero.present ? "Present, not verified" : backend.larryzero.present === false ? "Missing weights" : "Not verified"}</Pill>
              {data?.reference_backend && <Pill tone={data.reference_backend.present ? "info" : "warn"}>Reference backend: {data.reference_backend.present ? "File present, not tested" : "Missing"}</Pill>}
              <Pill tone="idle">Remote access: {backend.access.enabled ? "Configured" : "Disabled"}</Pill>
            </div>
            <p className="text-sm text-muted-foreground">{backend.larryzero.reason || "Local weight verification passed."}</p>
            <p className="text-sm text-muted-foreground">{backend.access.reason}</p>
            {state?.session?.memory && <p className="text-sm text-muted-foreground">Observation: {state.session.memory.status} — {state.session.memory.reason}</p>}
          </>}
        </Panel>
      </Section>

      {data && <div className="flex flex-wrap gap-2 text-[12.5px] text-muted-foreground">
        <Pill tone="info">{data.ready} listed as available</Pill><Pill>{data.models.length - data.ready} unavailable or unverified</Pill>
        <Pill title="Inference provider of this window's Python"><Cpu className="size-3.5" />{data.provider}</Pill>
      </div>}
      {error ? <ErrorState error={error} retry={reload} /> : loading && !data ? <Loading rows={5} /> : data && (
        data.models.length === 0 ? <Empty icon={<Bot />} title="No model installed" /> : (
          <div className="space-y-8">
            <Group title="Available — runtime validation separate" models={ready} app={app && !state?.running && !state?.analyzing} current={state?.model} selecting={selecting} onSelect={async (m) => {
              const i = state?.models.find((x) => x.name === m.name)?.index
              if (i == null || pending.current) return
              pending.current = true; setSelecting(m.name)
              try { const result = await call<{ model?: string; error?: string }>("set_model", i); if (result?.error || result?.model !== m.name) throw new Error(result?.error || "Model selection was not confirmed."); refresh(); go("play") }
              catch (e) { toast.error(String(e)) } finally { pending.current = false; setSelecting("") }
            }} />
            {other.length > 0 && <Group title="Not ready" models={other} app={app} current={state?.model} />}
            <Section title="Engine, data and readiness" description="For every model: the engine it needs, the card data it was trained on, whether its weights match the pinned release, and where it may play.">
              <ReadinessTable />
            </Section>
          </div>
        )
      )}
    </div>
  )
}

function Group({ title, models, app, current, selecting, onSelect }: { title: string; models: Model[]; app: boolean; current?: string | null; selecting?: string; onSelect?: (m: Model) => void }) {
  return (
    <section className="space-y-3">
      <h2 className="text-[15px] font-semibold">{title} <span className="ml-1 tabular text-muted-foreground">{models.length}</span></h2>
      <div className="grid gap-4 lg:grid-cols-2">
        {models.map((m) => (
          <Panel key={m.key} className="gap-3">
            <div className="flex flex-wrap items-start gap-3">
              <div className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary"><Bot className="size-5" /></div>
              <div className="min-w-0 flex-1">
                <div className="truncate text-[14.5px] font-semibold" title={m.name}>{m.name}</div>
                <div className="truncate text-[12.5px] text-muted-foreground" title={m.architecture}>{m.architecture}</div>
              </div>
              {current === m.name ? <Pill tone="good">In use</Pill> : m.ready ? (
                onSelect && <Button size="sm" variant="outline" disabled={!app || Boolean(selecting)} onClick={() => onSelect(m)}>{selecting === m.name ? "Selecting…" : "Select"}</Button>
              ) : <Pill tone="warn">{m.problem}</Pill>}
            </div>
            <div className="flex flex-wrap gap-1.5">
              <Pill>{MODE[m.mode] ?? m.mode}</Pill>
              {m.trained && <Pill tone="info">Trained on this PC</Pill>}
              {m.size_mb != null && <Pill><HardDrive className="size-3.5" />{m.size_mb} MB</Pill>}
              {m.deck_name && <Pill>{m.deck_name}</Pill>}
            </div>
            {m.cards.length === 8 && <ModelDeck cards={m.cards} />}
            {m.checkpoint && <div className="truncate text-[11.5px] text-muted-foreground" title={m.checkpoint}>{m.checkpoint}</div>}
          </Panel>
        ))}
      </div>
    </section>
  )
}

function ModelDeck({ cards }: { cards: string[] }) {
  const { data } = useCall<{ pictures: DeckPicture[] }>("deck_pictures", cards)
  if (!data) return <div className="h-[58px]" />
  return <DeckStrip pictures={data.pictures} size={42} className="max-w-[400px]" />
}
