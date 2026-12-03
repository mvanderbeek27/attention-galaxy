import { Emitter } from './feed'
import {
  MarkDetector,
  insertMarks,
  packItems,
  prefillAt,
  unpackItems,
  upperBound,
  type Entry,
  type TimelineMark,
  type TimelineSource,
} from './timeline'
import type { ClustersMessage, ServerMessage, WireCluster } from './types'

const HISTORY_MS = 30 * 60_000
const TRIM_BATCH = 256
const TICK_MS = 100
const MAX_STEP_MS = 1000
const MAX_BACKLOG_MS = 3000
const ITEM_WINDOW_MS = 5 * 60_000
const HEAD_SLACK_MS = 2000

function sameStrings(a: string[], b: string[]): boolean {
  if (a.length !== b.length) return false
  for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return false
  return true
}

export class LiveHistory implements TimelineSource {
  readonly kind = 'live'
  readonly changed = new Emitter<void>()
  private entries: Entry[] = []
  private markList: TimelineMark[] = []
  private detector = new MarkDetector()
  private previous = new Map<number, WireCluster>()
  private atHead = true
  private pos = 0
  private cursor = 0
  private lastWall = 0
  private timer: number | undefined

  private readonly deliver: (msg: ServerMessage) => void
  private readonly resetScene: () => void

  constructor(deliver: (msg: ServerMessage) => void, resetScene: () => void) {
    this.deliver = deliver
    this.resetScene = resetScene
  }

  record(msg: ServerMessage): boolean {
    const now = Date.now()
    if (msg.type === 'items') {
      this.entries.push([now, 'i', packItems(msg.items)])
    } else if (msg.type === 'clusters') {
      this.entries.push([now, 'c', this.compact(msg)])
      const added = this.detector.push(now, msg)
      if (added.length > 0) {
        insertMarks(this.markList, added)
        this.changed.emit()
      }
    } else {
      this.entries.push([now, 's', msg])
    }
    this.trim(now)
    return this.atHead
  }

  marks(): readonly TimelineMark[] {
    return this.markList
  }

  topicName(id: number): string {
    return this.detector.names.get(id) ?? 'A new topic'
  }

  range(): { start: number; end: number } {
    const end = Date.now()
    const first = this.entries.find((e) => e[1] === 'c')
    return { start: first ? first[0] : end, end }
  }

  position(): number {
    return this.atHead ? Date.now() : this.pos
  }

  following(): boolean {
    return this.atHead
  }

  seek(ms: number): void {
    const { start, end } = this.range()
    if (ms >= end - HEAD_SLACK_MS) {
      this.goLive()
      return
    }
    this.atHead = false
    this.pos = Math.max(start, ms)
    this.prefill()
    this.lastWall = performance.now()
    window.clearTimeout(this.timer)
    this.schedule()
    this.changed.emit()
  }

  goLive(): void {
    window.clearTimeout(this.timer)
    this.timer = undefined
    const wasBehind = !this.atHead
    this.atHead = true
    this.pos = Date.now()
    if (wasBehind) this.prefill()
    this.changed.emit()
  }

  close(): void {
    window.clearTimeout(this.timer)
  }

  private prefill(): void {
    const p = prefillAt(this.entries, this.pos, ITEM_WINDOW_MS)
    this.cursor = p.cursor
    this.resetScene()
    if (p.clusters) this.deliver({ ...p.clusters, events: [] })
    if (p.status) this.deliver(p.status)
    for (const e of p.items) {
      this.deliver({ type: 'items', t: e[0] / 1000, items: unpackItems(e[2], e[0] / 1000), age_s: (this.pos - e[0]) / 1000 })
    }
  }

  private schedule(): void {
    this.timer = window.setTimeout(() => this.step(), TICK_MS)
  }

  private step(): void {
    if (this.atHead) return
    const wall = performance.now()
    this.pos += Math.min(wall - this.lastWall, MAX_STEP_MS)
    this.lastWall = wall
    const entries = this.entries
    const staleBefore = this.pos - MAX_BACKLOG_MS
    while (this.cursor < entries.length && entries[this.cursor][0] <= this.pos) {
      const e = entries[this.cursor++]
      if (e[1] === 'i') {
        if (e[0] >= staleBefore) this.deliver({ type: 'items', t: e[0] / 1000, items: unpackItems(e[2], e[0] / 1000) })
      } else {
        this.deliver(e[2])
      }
    }
    if (this.cursor >= entries.length && this.pos >= Date.now() - HEAD_SLACK_MS) {
      this.atHead = true
      this.changed.emit()
      return
    }
    this.schedule()
  }

  private compact(msg: ClustersMessage): ClustersMessage {
    const next = new Map<number, WireCluster>()
    const clusters = msg.clusters.map((c) => {
      const prev = this.previous.get(c.id)
      const kept: WireCluster = {
        ...c,
        samples: prev && sameStrings(prev.samples, c.samples) ? prev.samples : c.samples,
        label: prev && sameStrings(prev.label, c.label) ? prev.label : c.label,
      }
      next.set(c.id, kept)
      return kept
    })
    this.previous = next
    return { ...msg, clusters }
  }

  private trim(now: number): void {
    const cut = upperBound(this.entries, now - HISTORY_MS)
    if (cut < TRIM_BATCH) return
    this.entries.splice(0, cut)
    this.cursor = Math.max(0, this.cursor - cut)
    const oldest = this.entries.length > 0 ? this.entries[0][0] : now
    if (!this.atHead && this.pos < oldest) this.pos = oldest
    const firstKept = this.markList.findIndex((m) => m.t >= oldest)
    if (firstKept !== 0) {
      this.markList.splice(0, firstKept < 0 ? this.markList.length : firstKept)
      this.pruneNames()
      this.changed.emit()
    }
  }

  private pruneNames(): void {
    const keep = new Set<number>(this.previous.keys())
    for (const m of this.markList) {
      keep.add(m.topic)
      if (m.into !== undefined) keep.add(m.into)
    }
    for (const id of this.detector.names.keys()) if (!keep.has(id)) this.detector.names.delete(id)
  }
}
