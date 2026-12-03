import type { Emitter } from './feed'
import type { ClustersMessage, ItemsMessage, StatusMessage, WireCluster } from './types'

export type ItemsEntry = [number, 'i', number[]]
export type Entry = ItemsEntry | [number, 'c', ClustersMessage] | [number, 's', StatusMessage]

export type MarkKind = 'born' | 'merged' | 'surge' | 'lead'

export interface TimelineMark {
  t: number
  kind: MarkKind
  topic: number
  into?: number
}

export interface TimelineSource {
  readonly kind: 'replay' | 'live'
  readonly changed: Emitter<void>
  marks(): readonly TimelineMark[]
  topicName(id: number): string
  range(): { start: number; end: number }
  position(): number
  following(): boolean
  seek(ms: number): void
  goLive(): void
}

const SURGE_MIN_RATE = 8
const SURGE_SHARE_OF_TOP = 0.5
const SURGE_FACTOR = 2
const SURGE_WINDOW_MS = 180_000
const SURGE_MIN_AGE_MS = 120_000
const SURGE_COOLDOWN_MS = 15 * 60_000
const LEAD_MIN_RATE = 4
const LEAD_HOLD_MS = 60_000

export function packItems(items: ItemsMessage['items']): number[] {
  const flat = new Array<number>(items.length * 2)
  for (let i = 0; i < items.length; i++) {
    flat[i * 2] = items[i].src === 'b' ? 0 : 1
    flat[i * 2 + 1] = items[i].c
  }
  return flat
}

export function unpackItems(flat: number[], ts: number): ItemsMessage['items'] {
  const items: ItemsMessage['items'] = []
  for (let i = 0; i + 1 < flat.length; i += 2) {
    items.push({ id: '', src: flat[i] === 0 ? 'b' : 'w', c: flat[i + 1], ts, lang: null })
  }
  return items
}

export function upperBound(entries: Entry[], t: number): number {
  let lo = 0
  let hi = entries.length
  while (lo < hi) {
    const mid = (lo + hi) >>> 1
    if (entries[mid][0] <= t) lo = mid + 1
    else hi = mid
  }
  return lo
}

export interface Prefill {
  cursor: number
  clusters: ClustersMessage | null
  status: StatusMessage | null
  items: ItemsEntry[]
}

export function prefillAt(entries: Entry[], pos: number, itemWindowMs: number): Prefill {
  const cursor = upperBound(entries, pos)
  let clusters: ClustersMessage | null = null
  let status: StatusMessage | null = null
  const items: ItemsEntry[] = []
  const itemsFrom = pos - itemWindowMs
  for (let i = cursor - 1; i >= 0; i--) {
    const e = entries[i]
    if (e[1] === 'c') clusters ??= e[2]
    else if (e[1] === 's') status ??= e[2]
    else if (e[0] >= itemsFrom) items.push(e)
    if (clusters && status && e[0] < itemsFrom) break
  }
  items.reverse()
  return { cursor, clusters, status, items }
}

export function topicTitle(c: WireCluster): string | null {
  if (c.name) return c.name
  if (c.label.length > 0) return c.label.slice(0, 3).join(' · ')
  return null
}

interface RatePoint {
  t: number
  rate: number
}

export class MarkDetector {
  readonly names = new Map<number, string>()
  private lows = new Map<number, RatePoint[]>()
  private lastSurge = new Map<number, number>()
  private firstSeen = new Map<number, number>()
  private leader = -1
  private challenger = -1
  private challengerSince = 0

  push(t: number, msg: ClustersMessage): TimelineMark[] {
    const out: TimelineMark[] = []
    for (const c of msg.clusters) {
      const title = topicTitle(c)
      if (title) this.names.set(c.id, title)
    }
    for (const ev of msg.events ?? []) {
      if (ev.type === 'born') out.push({ t, kind: 'born', topic: ev.id })
      else if (ev.type === 'merged') {
        const into = msg.clusters.find((c) => c.c === ev.into)
        out.push({ t, kind: 'merged', topic: ev.id, into: into?.id })
      }
    }
    this.detectSurges(t, msg.clusters, out)
    this.detectLead(t, msg.clusters, out)
    return out
  }

  private detectSurges(t: number, clusters: WireCluster[], out: TimelineMark[]): void {
    const present = new Set<number>()
    let top = 0
    for (const c of clusters) top = Math.max(top, c.rate)
    const threshold = Math.max(SURGE_MIN_RATE, SURGE_SHARE_OF_TOP * top)
    for (const c of clusters) {
      present.add(c.id)
      if (!this.firstSeen.has(c.id)) this.firstSeen.set(c.id, t)
      let window = this.lows.get(c.id)
      if (!window) {
        window = []
        this.lows.set(c.id, window)
      }
      while (window.length > 0 && window[window.length - 1].rate >= c.rate) window.pop()
      window.push({ t, rate: c.rate })
      while (window[0].t < t - SURGE_WINDOW_MS) window.shift()
      const low = Math.max(window[0].rate, 1)
      const last = this.lastSurge.get(c.id) ?? -Infinity
      const old = t - (this.firstSeen.get(c.id) ?? t) >= SURGE_MIN_AGE_MS
      if (old && c.rate >= threshold && c.rate >= SURGE_FACTOR * low && t - last >= SURGE_COOLDOWN_MS) {
        out.push({ t, kind: 'surge', topic: c.id })
        this.lastSurge.set(c.id, t)
      }
    }
    for (const id of this.lows.keys()) {
      if (!present.has(id)) {
        this.lows.delete(id)
        this.lastSurge.delete(id)
        this.firstSeen.delete(id)
      }
    }
  }

  private detectLead(t: number, clusters: WireCluster[], out: TimelineMark[]): void {
    let top: WireCluster | null = null
    for (const c of clusters) if (c.rate >= LEAD_MIN_RATE && (!top || c.rate > top.rate)) top = c
    if (!top) {
      this.challenger = -1
      return
    }
    if (this.leader < 0 || !clusters.some((c) => c.id === this.leader)) {
      this.leader = top.id
      this.challenger = -1
      return
    }
    if (top.id === this.leader) {
      this.challenger = -1
      return
    }
    if (top.id !== this.challenger) {
      this.challenger = top.id
      this.challengerSince = t
      return
    }
    if (t - this.challengerSince >= LEAD_HOLD_MS) {
      out.push({ t: this.challengerSince, kind: 'lead', topic: top.id })
      this.leader = top.id
      this.challenger = -1
    }
  }
}

export function insertMarks(list: TimelineMark[], added: TimelineMark[]): void {
  for (const m of added) {
    let i = list.length
    while (i > 0 && list[i - 1].t > m.t) i--
    list.splice(i, 0, m)
  }
}
