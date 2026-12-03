// Message shapes from attention-galaxy/docs/schemas.md sections 3 and 4.

export type SourceCode = 'b' | 'w'

export interface WireItem {
  id: string
  src: SourceCode
  /** Topic slot, or -1 = unassigned (drawn as dust). */
  c: number
  ts: number
  lang: string | null
}

export interface ItemsMessage {
  type: 'items'
  t: number
  items: WireItem[]
  age_s?: number
}

export type TopicState = 'new' | 'live' | 'fading'

export interface WireCluster {
  /** Slot 0..K_MAX-1. A slot can later hold a different topic (different `id`). */
  c: number
  /** Unique for the server's lifetime, never reused. */
  id: number
  /** Unix seconds when the topic formed. */
  born: number
  state: TopicState
  pos: [number, number, number]
  size: number
  rate: number
  label: string[]
  name?: string
  samples: string[]
  mix: { b: number; w: number }
}

export type TopicEvent =
  | { type: 'born'; c: number; id: number }
  | { type: 'merged'; c: number; id: number; into: number }
  | { type: 'retired'; c: number; id: number }

export interface ClustersMessage {
  type: 'clusters'
  t: number
  /** Live topics only; a slot missing from the list has no topic. */
  clusters: WireCluster[]
  /** What happened since the previous message (empty on connect). */
  events?: TopicEvent[]
}

export interface SourceStatus {
  connected: boolean
  rate: number
  last_ts: number | null
}

export interface StatusMessage {
  type: 'status'
  t: number
  mode: 'live' | 'replay'
  sources: { bluesky: SourceStatus; wikipedia: SourceStatus }
  lag_ms: number
  embed_queue: number
  /** Share of kept items that were embedded (not dropped) over the last 10 s; < 1 means sampling. */
  embed_share?: number
  /** Replay mode only: the recorded time of the item being replayed (Unix seconds). */
  replay_t?: number
  warming: boolean
  warm_progress: number
  /** Number of live topics. */
  topics?: number
  /** Share of embedded items over the last 60 s that joined no topic. */
  unassigned_share?: number
  /** Share of kept items over the last 60 s removed before embedding, by reason. */
  removed_share?: Partial<Record<'duplicate' | 'spam' | 'bot' | 'short' | 'nsfw', number>>
}

export type ServerMessage = ItemsMessage | ClustersMessage | StatusMessage

/** One entry of GET /api/items?ids= */
/** GET /api/translate result: English text per item id, only for items that were translated. */
export interface Translation {
  text: string
  /** Source language tag as the feed gave it, or null when the post had none. */
  from: string | null
}

export interface ItemDetail {
  id: string
  source: 'bluesky' | 'wikipedia'
  text: string
  lang: string | null
  url: string | null
  ts_event: number
}

export type ConnState = 'connecting' | 'open' | 'closed'

/** Number of topic slots (schemas.md: K_MAX). The shader's `#define K` must match. */
export const K_MAX = 64
