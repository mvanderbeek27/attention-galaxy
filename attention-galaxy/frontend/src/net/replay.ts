import { Emitter, Feed } from './feed'
import { MarkDetector, insertMarks, prefillAt, unpackItems, type Entry, type ItemsEntry, type TimelineMark, type TimelineSource } from './timeline'
import type {
  ClustersMessage,
  ItemDetail,
  Translation,
  WireCluster,
} from './types'

const TICK_MS = 50
const LOOP_GAP_MS = 4000
const MAX_BACKLOG_MS = 3000
const RETRY_MS = 5000
const MAX_RETRIES = 5
const MAX_STEP_MS = 1000
const ID_STRIDE = 100_000
const PREFILL_MS = 10 * 60_000

class FormatError extends Error {}

export const REPLAY_SPEEDS = [1, 4] as const

interface Header {
  v: number
  hour: string
  start: number
  duration_ms: number
}

interface Sample {
  s: 'b' | 'w'
  x: string
  l: string | null
  u: string | null
  t: number
  tr?: Translation
}

export function replayUrl(): string | null {
  const raw = import.meta.env.VITE_REPLAY_URL as string | undefined
  if (!raw) return null
  if (/^(https?:)?\/\//.test(raw) || raw.startsWith('/')) return raw
  return `${import.meta.env.BASE_URL}${raw}`
}

async function readText(res: Response): Promise<string> {
  const bytes = new Uint8Array(await res.arrayBuffer())
  if (bytes[0] === 0x1f && bytes[1] === 0x8b) {
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))
    return new Response(stream).text()
  }
  return new TextDecoder().decode(bytes)
}

function formatLabel(hour: string): string {
  const [date, hh] = hour.split('T')
  const d = new Date(`${date}T00:00:00Z`)
  const day = d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })
  return `Recorded ${day}, ${hh}:00 UTC`
}

export class ReplayFeed extends Feed implements TimelineSource {
  readonly kind = 'replay'
  readonly changed = new Emitter<void>()
  readonly speedChange = new Emitter<number>()
  speed = 1
  private markList: TimelineMark[] = []
  private names = new Map<number, string>()
  private gap = false
  private samples = new Map<string, Sample>()
  private entries: Entry[] = []
  private durationMs = 0
  private cursor = 0
  private loop = 0
  private failures = 0
  private base = 0
  private pos = 0
  private lastWall = 0
  private timer: number | undefined
  private closed = false

  private readonly url: string

  constructor(url: string) {
    super()
    this.url = url
    this.timeline = this
    void this.load()
  }

  setSpeed(speed: number): void {
    if (!Number.isFinite(speed) || speed <= 0) return
    this.speed = speed
    this.speedChange.emit(speed)
  }

  fetchItems(ids: string[]): Promise<ItemDetail[]> {
    const out: ItemDetail[] = []
    for (const id of ids) {
      const s = this.samples.get(id)
      if (!s) continue
      out.push({
        id,
        source: s.s === 'b' ? 'bluesky' : 'wikipedia',
        text: s.x,
        lang: s.l,
        url: s.u,
        ts_event: s.t,
      })
    }
    return Promise.resolve(out)
  }

  fetchTranslations(ids: string[]): Promise<Record<string, Translation>> {
    const out: Record<string, Translation> = {}
    for (const id of ids) {
      const tr = this.samples.get(id)?.tr
      if (tr) out[id] = tr
    }
    return Promise.resolve(out)
  }

  close(): void {
    this.closed = true
    window.clearTimeout(this.timer)
  }

  marks(): readonly TimelineMark[] {
    return this.markList
  }

  topicName(id: number): string {
    return this.names.get(id) ?? 'A new topic'
  }

  range(): { start: number; end: number } {
    return { start: 0, end: this.durationMs }
  }

  position(): number {
    return this.gap ? this.durationMs : this.pos
  }

  following(): boolean {
    return false
  }

  seek(ms: number): void {
    if (this.closed || this.durationMs <= 0) return
    window.clearTimeout(this.timer)
    this.gap = false
    this.startAt(Math.min(Math.max(0, ms), this.durationMs - 1))
    this.changed.emit()
  }

  goLive(): void {}

  private scanMarks(): void {
    const detector = new MarkDetector()
    const marks: TimelineMark[] = []
    for (const e of this.entries) {
      if (e[1] === 'c') insertMarks(marks, detector.push(e[0], e[2]))
    }
    this.markList = marks
    this.names = detector.names
  }

  private async load(): Promise<void> {
    this.setConn('connecting')
    try {
      const res = await fetch(this.url)
      if (!res.ok) throw new Error(`replay request failed: ${res.status}`)
      const lines = (await readText(res)).split('\n').filter((l) => l.length > 0)
      const header = JSON.parse(lines[0]) as Header
      const samples = JSON.parse(lines[1]) as Record<string, Sample>
      this.samples = new Map(Object.entries(samples))
      this.entries = lines.slice(2).map((l) => JSON.parse(l) as Entry)
      if (!Number.isFinite(header.duration_ms) || header.duration_ms <= 0) {
        throw new FormatError('replay header has no valid duration_ms')
      }
      this.durationMs = header.duration_ms
      this.replayLabel = formatLabel(header.hour)
      this.scanMarks()
    } catch (err) {
      if (this.closed) return
      this.setConn('closed')
      this.failures += 1
      if (err instanceof FormatError || err instanceof SyntaxError || this.failures >= MAX_RETRIES) {
        console.error('replay failed to load', err)
        return
      }
      this.timer = window.setTimeout(() => void this.load(), RETRY_MS * 2 ** (this.failures - 1))
      return
    }
    this.failures = 0
    if (this.closed) return
    this.setConn('open')
    this.changed.emit()
    this.startAt(Math.min(PREFILL_MS, this.durationMs / 2))
  }

  private startAt(pos: number): void {
    this.pos = pos
    this.base = Date.now() / 1000 - this.pos / 1000
    this.lastWall = performance.now()
    this.prefill()
    this.schedule()
  }

  private prefill(): void {
    this.reset.emit()
    const p = prefillAt(this.entries, this.pos, PREFILL_MS)
    this.cursor = p.cursor
    if (p.clusters) this.dispatch({ ...this.shiftClusters(p.clusters), events: [] })
    if (p.status) this.dispatch({ ...p.status, t: this.base + p.status.t })
    for (const e of p.items) this.emitItems(e, (this.pos - e[0]) / 1000)
  }

  private schedule(): void {
    this.timer = window.setTimeout(() => this.step(), TICK_MS)
  }

  private step(): void {
    if (this.closed) return
    const wall = performance.now()
    this.pos += Math.min(wall - this.lastWall, MAX_STEP_MS) * this.speed
    this.lastWall = wall
    const entries = this.entries
    const staleBefore = this.pos - MAX_BACKLOG_MS
    while (this.cursor < entries.length && entries[this.cursor][0] <= this.pos) {
      const e = entries[this.cursor++]
      if (e[1] === 'i' && e[0] < staleBefore) continue
      this.emitEntry(e)
    }
    if (this.cursor >= entries.length && this.pos >= this.durationMs) {
      this.endLoop()
      return
    }
    this.schedule()
  }

  private endLoop(): void {
    this.emitEmptyClusters()
    this.loop += 1
    this.gap = true
    this.timer = window.setTimeout(() => {
      if (this.closed) return
      this.gap = false
      this.startAt(0)
    }, LOOP_GAP_MS)
  }

  private emitEmptyClusters(): void {
    this.fates.clear()
    this.dispatch({ type: 'clusters', t: Date.now() / 1000, clusters: [], events: [] })
  }

  private emitItems(e: ItemsEntry, ageS = 0): void {
    this.dispatch({ type: 'items', t: this.base + e[0] / 1000, items: unpackItems(e[2], this.base), age_s: ageS })
  }

  private emitEntry(e: Entry): void {
    if (e[1] === 'i') {
      this.emitItems(e)
    } else if (e[1] === 'c') {
      this.dispatch(this.shiftClusters(e[2]))
    } else {
      this.dispatch({ ...e[2], t: this.base + e[2].t })
    }
  }

  private shiftClusters(msg: ClustersMessage): ClustersMessage {
    const off = this.loop * ID_STRIDE
    const clusters: WireCluster[] = msg.clusters.map((c) => ({
      ...c,
      id: c.id + off,
      born: this.base + c.born,
    }))
    const events = (msg.events ?? []).map((ev) => {
      const shifted = { ...ev, id: ev.id + off }
      const intoId = (ev as { into_id?: number }).into_id
      return intoId === undefined ? shifted : { ...shifted, into_id: intoId + off }
    })
    return { type: 'clusters', t: this.base + msg.t, clusters, events }
  }
}
