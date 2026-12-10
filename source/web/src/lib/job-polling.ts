// Shared per section: a single outstanding poll even if a page remounts.
export type PollEvent = { seq: number }
export type PollView = { id: string; seq: number; status: string; events: PollEvent[] }
type Snapshot<T extends PollView> = { job: T | null; error: Error | null; log: T["events"] }
const live = (v: PollView | null) => !!v && ["starting", "running", "stopping"].includes(v.status)
const failure = (e: unknown) => e instanceof Error ? e : new Error(String(e))

export class JobPolling<T extends PollView> {
  private snapshot: Snapshot<T> = { job: null, error: null, log: [] as T["events"] }
  private generation = 0
  private inFlight = false
  private starting = false
  private listeners = new Set<() => void>()
  getSnapshot = (): Snapshot<T> => this.snapshot
  subscribe = (fn: () => void) => { this.listeners.add(fn); return () => { this.listeners.delete(fn) } }
  private publish(next: typeof this.snapshot) {
    this.snapshot = next
    this.listeners.forEach(fn => fn())
  }
  private valid(v: T) {
    return !!v && typeof v.id === "string" && v.id.length > 0 && Number.isSafeInteger(v.seq) && v.seq >= 0
      && ["starting", "running", "stopping", "finished", "failed", "stopped"].includes(v.status) && Array.isArray(v.events)
      && v.events.every(e => e && Number.isSafeInteger(e.seq) && e.seq >= 0 && e.seq <= v.seq)
  }
  private events(v: T, previous: T["events"], since: number): T["events"] {
    const bySeq = new Map<number, PollEvent>(previous.map(e => [e.seq, e]))
    for (const e of v.events) if (e.seq > since && !bySeq.has(e.seq)) bySeq.set(e.seq, e)
    return [...bySeq.values()].sort((a,b) => a.seq - b.seq).slice(-300) as T["events"]
  }
  async start(request: () => Promise<T>): Promise<T | null> {
    if (this.starting) return null
    this.starting = true
    ++this.generation // invalidate a poll of the previous job immediately
    this.publish({ ...this.snapshot, error: null })
    try {
      const v = await request()
      if (!this.valid(v)) throw new Error("Invalid job start response.")
      this.publish({ job: v, error: null, log: this.events(v, [] as T["events"], -1) })
      return v
    } catch (e) { this.publish({ ...this.snapshot, error: failure(e) }); return null }
    finally { this.starting = false }
  }
  async poll(request: (id: string, since: number) => Promise<T>, force = false): Promise<void> {
    const job = this.snapshot.job
    if (!job || this.starting || this.inFlight || (!force && !live(job))) return
    const generation = this.generation
    const id = job.id, since = job.seq
    this.inFlight = true
    try {
      const v = await request(id, since)
      if (generation !== this.generation || this.snapshot.job?.id !== id) return
      if (!this.valid(v) || v.id !== id) throw new Error("Invalid or mismatched job poll response.")
      if (v.seq < this.snapshot.job.seq || (!live(this.snapshot.job) && live(v))) return
      this.publish({ job: v, error: null, log: this.events(v, this.snapshot.log, since) })
    } catch (e) {
      if (generation === this.generation && this.snapshot.job?.id === id) this.publish({ ...this.snapshot, error: failure(e) })
    } finally { this.inFlight = false }
  }
  reportError(id: string, e: unknown) {
    if (this.snapshot.job?.id === id) this.publish({ ...this.snapshot, error: failure(e) })
  }
}
