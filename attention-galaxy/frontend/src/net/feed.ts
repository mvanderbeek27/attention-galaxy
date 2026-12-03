import type {
  ClustersMessage,
  ConnState,
  ItemDetail,
  ItemsMessage,
  ServerMessage,
  StatusMessage,
  Translation,
} from './types'
import { LiveHistory } from './history'
import type { TimelineSource } from './timeline'

/** What happened to a topic that left the list, learned from `clusters` events. */
export type Fate = { kind: 'merged'; intoId: number } | { kind: 'retired' }

const MAX_FATES = 500

type Listener<T> = (value: T) => void

/** Tiny typed pub/sub. */
export class Emitter<T> {
  private listeners = new Set<Listener<T>>()
  on(fn: Listener<T>): () => void {
    this.listeners.add(fn)
    return () => this.listeners.delete(fn)
  }
  emit(value: T): void {
    for (const fn of this.listeners) fn(value)
  }
}

/** What the UI needs from a data source: the real WebSocket client or the mock. */
export abstract class Feed {
  readonly items = new Emitter<ItemsMessage>()
  readonly clusters = new Emitter<ClustersMessage>()
  readonly status = new Emitter<StatusMessage>()
  readonly conn = new Emitter<ConnState>()
  readonly reset = new Emitter<void>()

  /** Latest values, so late subscribers (React effects) can read them at once. */
  lastClusters: ClustersMessage | null = null
  lastStatus: StatusMessage | null = null
  connState: ConnState = 'connecting'
  replayLabel: string | null = null
  /** Topic id -> how it ended, so the detail panel can say more than "gone". */
  readonly fates = new Map<number, Fate>()
  timeline: TimelineSource | null = null
  private history: LiveHistory | null = null

  abstract fetchItems(ids: string[]): Promise<ItemDetail[]>
  /** English translations for non-English items, on demand (the backend skips English ones). */
  abstract fetchTranslations(ids: string[]): Promise<Record<string, Translation>>
  abstract close(): void

  protected dispatch(msg: ServerMessage): void {
    if (this.history && !this.history.record(msg)) return
    this.deliver(msg)
  }

  protected keepHistory(): void {
    this.history = new LiveHistory(
      (msg) => this.deliver(msg),
      () => this.reset.emit(),
    )
    this.timeline = this.history
  }

  protected closeHistory(): void {
    this.history?.close()
  }

  private deliver(msg: ServerMessage): void {
    if (msg.type === 'items') this.items.emit(msg)
    else if (msg.type === 'clusters') {
      this.recordFates(msg)
      this.lastClusters = msg
      this.clusters.emit(msg)
    } else if (msg.type === 'status') {
      this.lastStatus = msg
      this.status.emit(msg)
    }
  }

  private recordFates(msg: ClustersMessage): void {
    for (const ev of msg.events ?? []) {
      if (ev.type === 'merged') {
        // `into` is a slot; the id of the topic living there is what stays valid.
        const target = msg.clusters.find((c) => c.c === ev.into)
        if (target) this.fates.set(ev.id, { kind: 'merged', intoId: target.id })
        else this.fates.set(ev.id, { kind: 'retired' })
      } else if (ev.type === 'retired') {
        this.fates.set(ev.id, { kind: 'retired' })
      }
    }
    while (this.fates.size > MAX_FATES) {
      const oldest = this.fates.keys().next().value
      if (oldest === undefined) break
      this.fates.delete(oldest)
    }
  }

  protected setConn(state: ConnState): void {
    if (state === this.connState) return
    this.connState = state
    this.conn.emit(state)
  }
}

/** GET /api/items?ids=... against the real backend. */
export async function fetchItemsFromApi(ids: string[]): Promise<ItemDetail[]> {
  if (ids.length === 0) return []
  const res = await fetch(`/api/items?ids=${ids.map(encodeURIComponent).join(',')}`)
  if (!res.ok) throw new Error(`items request failed: ${res.status}`)
  const body = (await res.json()) as { items?: ItemDetail[] }
  return Array.isArray(body.items) ? body.items : []
}

/** GET /api/translate?ids=... against the real backend. */
export async function fetchTranslationsFromApi(ids: string[]): Promise<Record<string, Translation>> {
  if (ids.length === 0) return {}
  const res = await fetch(`/api/translate?ids=${ids.map(encodeURIComponent).join(',')}`)
  if (!res.ok) throw new Error(`translate request failed: ${res.status}`)
  const body = (await res.json()) as { translations?: Record<string, Translation> }
  return body.translations && typeof body.translations === 'object' ? body.translations : {}
}
