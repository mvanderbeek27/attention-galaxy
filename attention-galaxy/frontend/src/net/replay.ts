import { Emitter, Feed } from './feed'
import type {
  ClustersMessage,
  ItemDetail,
  ItemsMessage,
  StatusMessage,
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

type ItemsEntry = [number, 'i', number[]]
type Entry = ItemsEntry | [number, 'c', ClustersMessage] | [number, 's', StatusMessage]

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

export class ReplayFeed extends Feed {
  readonly speedChange = new Emitter<number>()
  speed = 1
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
    this.startLoop()
  }

  private startLoop(): void {
    this.cursor = 0
    this.pos = Math.min(PREFILL_MS, this.durationMs / 2)
    this.base = Date.now() / 1000 - this.pos / 1000
    this.lastWall = performance.now()
    this.prefill()
    this.schedule()
  }

  private prefill(): void {
    this.reset.emit()
    const entries = this.entries
    const items: ItemsEntry[] = []
    let clusters: ClustersMessage | null = null
    let status: Entry | null = null
    while (this.cursor < entries.length && entries[this.cursor][0] <= this.pos) {
      const e = entries[this.cursor++]
      if (e[1] === 'i') items.push(e)
      else if (e[1] === 'c') clusters = e[2]
      else status = e
    }
    if (clusters) this.dispatch({ ...this.shiftClusters(clusters), events: [] })
    if (status) this.emitEntry(status)
    for (const e of items) this.emitItems(e, (this.pos - e[0]) / 1000)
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
    this.timer = window.setTimeout(() => {
      if (this.closed) return
      this.startLoop()
    }, LOOP_GAP_MS)
  }

  private emitEmptyClusters(): void {
    this.fates.clear()
    this.dispatch({ type: 'clusters', t: Date.now() / 1000, clusters: [], events: [] })
  }

  private emitItems(e: ItemsEntry, ageS = 0): void {
    const flat = e[2]
    const items: ItemsMessage['items'] = []
    for (let i = 0; i + 1 < flat.length; i += 2) {
      items.push({ id: '', src: flat[i] === 0 ? 'b' : 'w', c: flat[i + 1], ts: this.base, lang: null })
    }
    this.dispatch({ type: 'items', t: this.base + e[0] / 1000, items, age_s: ageS })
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
