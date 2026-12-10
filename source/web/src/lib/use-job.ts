// One background job (royale/jobs.py) per section: started, followed (poll), commanded and stopped from the page.
// The job's id lives in this module, so leaving the page and coming back finds the same job running.
import { useCallback, useEffect, useSyncExternalStore } from "react"
import { JobPolling } from "./job-polling"
import { call } from "./bridge"
// what a simulator job sends: its newest frame and each decision (battles are watched in CRForge's own window)
export type SimFrame = {
  engine: string; tick: number; seconds: number; elixir: [number, number]
  hands: { card: string; cost: number; ready: boolean }[][]
  towers: [number[], number[]]
  units: { side: 0 | 1; card: string; x: number; y: number; life: number; flying: boolean; building: boolean; deploying: boolean }[]
  balance: number; done: boolean; winner: number | null
}
export type SimDecision = { tick: number; seat: number; card: string; x: number; y: number; confidence: number | null }

export type JobEvent = { seq: number; event: string; [k: string]: unknown }
export type UState = {
  schema: string; source: string; engine: string | null; truth: boolean; t: number; phase: string
  elixir: { own: { value: number | null; kind: string; confidence: number }; enemy: { value: number | null; kind: string; confidence: number } }
  hand: { own: string[]; enemy: string[] | null; enemy_known: string }
  towers: Record<string, number>; units: { id: string; card: string; side: string; x: number; y: number; life: number | null; known: string }[]
}
export type Fidelity = { frames: number; enemy_elixir_abs: number | null; own_elixir_abs: number | null; tower_abs: number | null; unit_recall: number | null; unit_precision: number | null; position_err_tiles: number | null }
export type JobView = {
  id: string; kind: string; title: string; status: "starting" | "running" | "stopping" | "finished" | "failed" | "stopped"
  error: string | null; code: number | null; started: number; ended: number | null; argv: string[]; log: string; seq: number
  battle: JobEvent | null; score: { wins: number; losses: number; draws: number } | null; result: JobEvent | null
  results: { winner: number | null; seconds: number; towers: number[][]; replay: string | null }[]
  events: JobEvent[]; frame: SimFrame | null; state: { truth: UState; seat: UState; fidelity: Fidelity; observe_ms: number } | null
  decisions: SimDecision[]
}

const sections = new Map<string, JobPolling<JobView>>()
function controllerFor(section: string) {
  let controller = sections.get(section)
  if (!controller) { controller = new JobPolling<JobView>(); sections.set(section, controller) }
  return controller
}
const requestPoll = (id: string, since: number) => call<JobView>("job_poll", id, since)

export function useJob(section: string) {
  const controller = controllerFor(section)
  const { job, error, log } = useSyncExternalStore(controller.subscribe, controller.getSnapshot)
  const live = !!job && ["running", "starting", "stopping"].includes(job.status)

  useEffect(() => {
    void controller.poll(requestPoll, true)
    const timer = window.setInterval(() => { void controller.poll(requestPoll) }, 250)
    return () => window.clearInterval(timer)
  }, [controller])

  const start = useCallback((kind: string, options: Record<string, unknown>, title = "") =>
    controller.start(() => call<JobView>("job_start", kind, options, title)), [controller])
  const stop = useCallback(async () => {
    const id = controller.getSnapshot().job?.id
    if (!id) return
    try {
      const result = await call<{ ok?: boolean; error?: string }>("job_stop", id)
      if (result?.ok !== true) throw new Error(result?.error || "Job stop was not confirmed.")
      if (controller.getSnapshot().job?.id === id) await controller.poll(requestPoll, true)
    } catch (e) { controller.reportError(id, e) }
  }, [controller])
  const command = useCallback(async (cmd: string, value?: number) => {
    const id = controller.getSnapshot().job?.id
    if (!id) return
    try {
      const result = await call<{ ok?: boolean; error?: string }>("job_command", id, cmd, value ?? null)
      if (result?.ok !== true) throw new Error(result?.error || "Job command was not confirmed.")
    } catch (e) { controller.reportError(id, e) }
  }, [controller])
  return { job, error, live, start, stop, command, log }
}
