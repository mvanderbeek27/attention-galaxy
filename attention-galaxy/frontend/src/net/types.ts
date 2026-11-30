// Message shapes from attention-galaxy/docs/schemas.md sections 3 and 4.

export type SourceCode = 'b' | 'w'

export interface WireItem {
  id: string
  src: SourceCode
  c: number
  ts: number
  lang: string | null
}

export interface ItemsMessage {
  type: 'items'
  t: number
  items: WireItem[]
}

export interface WireCluster {
  c: number
  pos: [number, number, number]
  size: number
  rate: number
  label: string[]
  samples: string[]
  mix: { b: number; w: number }
}

export interface ClustersMessage {
  type: 'clusters'
  t: number
  clusters: WireCluster[]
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
}

export type ServerMessage = ItemsMessage | ClustersMessage | StatusMessage

/** One entry of GET /api/items?ids= */
export interface ItemDetail {
  id: string
  source: 'bluesky' | 'wikipedia'
  text: string
  lang: string | null
  url: string | null
  ts_event: number
}

export type ConnState = 'connecting' | 'open' | 'closed'

export const CLUSTER_COUNT = 48
