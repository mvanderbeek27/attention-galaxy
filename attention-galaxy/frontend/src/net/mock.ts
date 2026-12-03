import { Feed } from './feed'
import { K_MAX } from './types'
import type { ItemDetail, SourceCode, TopicEvent, Translation, WireCluster, WireItem } from './types'

// In-browser stand-in for the backend (enabled with ?mock=1). It emits
// schema-exact messages (docs/schemas.md, M2): ~50 Bluesky + ~10 Wikipedia
// items/s, about 30% of them unassigned (c = -1), a varying number of drifting
// topics in 64 slots that are born, merge and retire (with events), slots reused
// only after 30 s empty, and a 5 s warming phase first.

const BATCH_MS = 200
const SNAPSHOT_MS = 2000
const WARM_MS = 5000
const BSKY_RATE = 50
const WIKI_RATE = 10
const KEEP_TEXTS = 20_000
const UNASSIGNED_SHARE = 0.3
const INITIAL_TOPICS = 24
const MAX_TOPICS = 44
const MIN_TOPICS = 12
const SLOT_REUSE_S = 30
const NEW_FOR_S = 60
const FADING_S = 8

const VOCAB = [
  'earthquake', 'japan', 'tsunami', 'election', 'senate', 'budget', 'football', 'goal',
  'transfer', 'climate', 'storm', 'flood', 'python', 'rust', 'compiler', 'release',
  'album', 'tour', 'concert', 'film', 'trailer', 'oscars', 'vaccine', 'hospital',
  'inflation', 'bitcoin', 'market', 'ukraine', 'ceasefire', 'dragon', 'anime', 'manga',
  '地震', '選挙', '東京', 'サッカー', 'アニメ', 'Wahl', 'Bundesliga', 'Klimawandel',
  'Regierung', 'fútbol', 'gobierno', 'concierto', 'lluvia', 'élection', 'football',
  'séisme', 'cinéma', 'eleição', 'futebol', 'chuva', 'música', 'вибори', 'футбол',
  'погода', 'مباراة', 'انتخابات', 'cricket', 'wicket', 'satellite', 'launch', 'orbit',
  'recipe', 'coffee', 'tennis', 'wimbledon', 'museum', 'novel', 'poetry', 'volcano',
]
const NAMES = [
  'US airport weather reports', 'Plane-spotting alerts', 'Japan earthquake updates', 'Senate budget vote',
  'Champions League transfers', 'New album announcements', 'Bitcoin price chatter', 'Ukraine ceasefire talks',
  'Anime season premieres', 'Gaza donation appeals', 'Automated weather station posts', 'Rust compiler release',
  'Storm and flood warnings', 'Oscars trailer reactions', 'Coffee recipe sharing', 'Tennis match results',
]
const NAMED_SHARE = 0.75
const FILLER = ['just', 'now', 'wow', 'really', 'today', 'again', 'new', 'big', 'update', 'so']
const LANGS = ['en', 'en', 'en', 'ja', 'de', 'es', 'fr', 'pt', 'ru', 'ar']

interface Topic {
  slot: number
  id: number
  bornSec: number // mock clock (seconds since start)
  base: [number, number, number]
  phase: [number, number, number]
  weight: number
  /** Keywords the topic's items use; shown as the label once `labelAt` has passed. */
  words: string[]
  labelAt: number
  name: string | null
  nameAt: number
  recent: string[]
  size: number
  buckets: Uint16Array // items per second over the last 60 s
  mixB: number
  fadingUntil: number // 0 = not fading
}

function rand(a: number, b: number): number {
  return a + Math.random() * (b - a)
}

function pick<T>(arr: T[]): T {
  return arr[Math.floor(Math.random() * arr.length)]
}

function dist(a: Topic, b: Topic): number {
  return Math.hypot(a.base[0] - b.base[0], a.base[1] - b.base[1], a.base[2] - b.base[2])
}

export class MockFeed extends Feed {
  private slots: (Topic | null)[] = new Array<Topic | null>(K_MAX).fill(null)
  /** Mock-clock time a slot became empty (-Infinity = never used). */
  private freeSince: number[] = new Array<number>(K_MAX).fill(-Infinity)
  private nextId = 100
  private pending: TopicEvent[] = []
  private nextBirth = 0
  private nextMerge = 0
  private nextRetire = 0
  private cumulative: number[] = []
  private cumulativeTopics: Topic[] = []
  private texts = new Map<string, ItemDetail>()
  private timers: number[] = []
  private counter = 0
  private t0 = performance.now()
  private spikeId = -1
  private spikeUntil = 0
  private nextSpike = 0
  private lastSec = 0

  constructor() {
    super()
    this.keepHistory()
    this.buildTopics()
    this.setConn('open')
    this.runWarming()
  }

  async fetchItems(ids: string[]): Promise<ItemDetail[]> {
    await new Promise((r) => setTimeout(r, 120))
    const out: ItemDetail[] = []
    for (const id of ids) {
      const item = this.texts.get(id)
      if (item) out.push(item)
    }
    return out
  }

  async fetchTranslations(): Promise<Record<string, Translation>> {
    return {}
  }

  close(): void {
    for (const t of this.timers) window.clearInterval(t)
    this.timers = []
    this.closeHistory()
  }

  private clock(): number {
    return (performance.now() - this.t0) / 1000
  }

  private makeTopic(slot: number, weight: number, ageSec: number): Topic {
    const dir = [rand(-1, 1), rand(-1, 1), rand(-1, 1)]
    const len = Math.hypot(dir[0], dir[1], dir[2]) || 1
    const rad = rand(35, 92)
    const bornSec = this.clock() - ageSec
    return {
      slot,
      id: this.nextId++,
      bornSec,
      base: [(dir[0] / len) * rad, (dir[1] / len) * rad, (dir[2] / len) * rad],
      phase: [rand(0, 6.28), rand(0, 6.28), rand(0, 6.28)],
      weight,
      words: [pick(VOCAB), pick(VOCAB), pick(VOCAB)],
      labelAt: ageSec > 10 ? 0 : bornSec + 3.5, // a brand-new topic has no keywords yet
      name: Math.random() < NAMED_SHARE ? pick(NAMES) : null,
      nameAt: ageSec > 10 ? 0 : bornSec + 6,
      recent: [],
      size: ageSec > 10 ? 500 * weight : 4,
      buckets: new Uint16Array(60),
      mixB: rand(0.3, 0.98),
      fadingUntil: 0,
    }
  }

  private buildTopics(): void {
    const order = Array.from({ length: K_MAX }, (_, i) => i)
    for (let i = order.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1))
      ;[order[i], order[j]] = [order[j], order[i]]
    }
    for (let r = 0; r < INITIAL_TOPICS; r++) {
      const slot = order[r]
      this.slots[slot] = this.makeTopic(slot, 1 / Math.pow(r + 1, 1.05), rand(120, 3000))
    }
    const sec = this.clock()
    this.nextBirth = sec + 4
    this.nextMerge = sec + 16
    this.nextRetire = sec + 10
  }

  private live(): Topic[] {
    return this.slots.filter((t): t is Topic => t !== null)
  }

  private freeSlot(slot: number, sec: number): void {
    this.slots[slot] = null
    this.freeSince[slot] = sec
  }

  /** Births, merges and retirements, paced so a minute of watching shows each. */
  private evolve(sec: number): void {
    // Finish topics whose fade-out is over.
    for (const t of this.live()) {
      if (t.fadingUntil > 0 && sec >= t.fadingUntil) {
        this.pending.push({ type: 'retired', c: t.slot, id: t.id })
        this.freeSlot(t.slot, sec)
      }
    }
    const topics = this.live()
    if (sec >= this.nextBirth) {
      this.nextBirth = sec + rand(8, 16)
      if (topics.length < MAX_TOPICS) this.birth(sec)
    }
    if (sec >= this.nextMerge) {
      this.nextMerge = sec + rand(25, 40)
      const old = topics.filter((t) => t.fadingUntil === 0 && sec - t.bornSec > 20)
      if (topics.length > MIN_TOPICS && old.length > 1) {
        const a = pick(old)
        let b: Topic | null = null
        for (const o of old) if (o !== a && (!b || dist(a, o) < dist(a, b))) b = o
        if (b) {
          // The survivor takes over the weight; slot a is empty from now on.
          b.weight += a.weight * 0.8
          b.size += a.size
          this.pending.push({ type: 'merged', c: a.slot, id: a.id, into: b.slot })
          this.freeSlot(a.slot, sec)
        }
      }
    }
    if (sec >= this.nextRetire) {
      this.nextRetire = sec + rand(18, 30)
      const candidates = topics.filter((t) => t.fadingUntil === 0 && sec - t.bornSec > 30)
      if (topics.length > MIN_TOPICS && candidates.length > 0) {
        candidates.sort((x, y) => x.weight - y.weight)
        candidates[Math.floor(Math.random() * Math.min(4, candidates.length))].fadingUntil =
          sec + FADING_S
      }
    }
  }

  private birth(sec: number): void {
    // Prefer a slot that has been empty long enough to be reused; else a never-used one.
    const eligible: number[] = []
    for (let i = 0; i < K_MAX; i++) {
      if (this.slots[i] === null && sec - this.freeSince[i] >= SLOT_REUSE_S) eligible.push(i)
    }
    const reused = eligible.filter((i) => Number.isFinite(this.freeSince[i]))
    const pool = reused.length > 0 ? reused : eligible
    if (pool.length === 0) return
    const slot = pick(pool)
    const topic = this.makeTopic(slot, rand(0.12, 0.35), 0)
    this.slots[slot] = topic
    this.pending.push({ type: 'born', c: slot, id: topic.id })
  }

  private now(): number {
    return Date.now() / 1000
  }

  private runWarming(): void {
    const start = performance.now()
    const tick = window.setInterval(() => {
      const p = Math.min(1, (performance.now() - start) / WARM_MS)
      if (p < 1) {
        this.dispatch(this.makeStatus(true, p))
        return
      }
      window.clearInterval(tick)
      this.start()
    }, 500)
    this.timers.push(tick)
    this.dispatch(this.makeStatus(true, 0))
  }

  private start(): void {
    this.dispatch(this.makeClusters(true))
    this.dispatch(this.makeStatus(false, 1))
    this.timers.push(window.setInterval(() => this.emitBatch(), BATCH_MS))
    this.timers.push(
      window.setInterval(() => {
        this.dispatch(this.makeClusters(false))
        this.dispatch(this.makeStatus(false, 1))
      }, SNAPSHOT_MS),
    )
  }

  private rebuildWeights(): number {
    const sec = this.clock()
    const topics = this.live()
    if (sec > this.nextSpike && topics.length > 4) {
      // A mid-ranked topic briefly surges so the spike highlight has work to do.
      this.spikeId = pick(topics).id
      this.spikeUntil = sec + 14
      this.nextSpike = sec + 30
    }
    this.cumulative = []
    this.cumulativeTopics = topics
    let acc = 0
    for (const t of topics) {
      const wobble = 1 + 0.35 * Math.sin(sec * 0.15 + t.phase[0])
      const spike = t.id === this.spikeId && sec < this.spikeUntil ? 8 : 1
      // A fading topic's traffic dies away over its fade-out.
      const fade = t.fadingUntil > 0 ? Math.max(0, (t.fadingUntil - sec) / FADING_S) * 0.5 : 1
      acc += t.weight * wobble * spike * fade
      this.cumulative.push(acc)
    }
    return acc
  }

  private emitBatch(): void {
    const total = this.rebuildWeights()
    const per = BATCH_MS / 1000
    const nB = Math.floor(BSKY_RATE * per + Math.random())
    const nW = Math.floor(WIKI_RATE * per + Math.random())
    const items: WireItem[] = []
    const ts = this.now()
    this.clearStaleBuckets(Math.floor(ts))
    for (let i = 0; i < nB + nW; i++) {
      items.push(this.makeItem(i < nB ? 'b' : 'w', ts, total))
    }
    this.dispatch({ type: 'items', t: ts, items })
  }

  /** Zero the per-second slots for seconds that have passed since the last batch. */
  private clearStaleBuckets(sec: number): void {
    const from = Math.max(this.lastSec + 1, sec - 59)
    const topics = this.live()
    for (let s = from; s <= sec; s++) {
      for (const t of topics) t.buckets[s % 60] = 0
    }
    this.lastSec = sec
  }

  private makeItem(src: SourceCode, ts: number, totalWeight: number): WireItem {
    let topic: Topic | null = null
    if (totalWeight > 0 && Math.random() >= UNASSIGNED_SHARE) {
      const x = Math.random() * totalWeight
      const idx = this.cumulative.findIndex((v) => v >= x)
      topic = this.cumulativeTopics[idx < 0 ? 0 : idx] ?? null
    }
    const id = src === 'b' ? `bsky:mock:${++this.counter}` : `wiki:enwiki:${++this.counter}`
    const lang = src === 'b' ? pick(LANGS) : 'en'
    const base = topic ? topic.words : [pick(VOCAB), pick(VOCAB)]
    const words = [...base, pick(FILLER), pick(FILLER), pick(VOCAB)]
    for (let i = words.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1))
      ;[words[i], words[j]] = [words[j], words[i]]
    }
    const text =
      src === 'b' ? words.join(' ') : `${base[0]} (${words.slice(1, 3).join(' ')}) — fix typo`
    this.texts.set(id, {
      id,
      source: src === 'b' ? 'bluesky' : 'wikipedia',
      text,
      lang,
      url: `https://example.com/mock/${encodeURIComponent(id)}`,
      ts_event: ts,
    })
    if (this.texts.size > KEEP_TEXTS) {
      const oldest = this.texts.keys().next().value
      if (oldest !== undefined) this.texts.delete(oldest)
    }
    if (!topic) return { id, src, c: -1, ts, lang }
    topic.recent.push(id)
    if (topic.recent.length > 3) topic.recent.shift()
    topic.size += 1
    topic.buckets[Math.floor(ts) % 60] += 1
    return { id, src, c: topic.slot, ts, lang }
  }

  private makeClusters(first: boolean) {
    const sec = this.clock()
    if (!first) this.evolve(sec)
    const decay = Math.pow(0.5, SNAPSHOT_MS / 1000 / 1800)
    const clusters: WireCluster[] = this.live().map((t) => {
      t.size *= decay
      let rate = 0
      for (const v of t.buckets) rate += v
      const drift = (k: number) => 9 * Math.sin(sec * 0.05 + t.phase[k] + k)
      const age = sec - t.bornSec
      return {
        c: t.slot,
        id: t.id,
        born: this.now() - age,
        state: t.fadingUntil > 0 ? 'fading' : age < NEW_FOR_S ? 'new' : 'live',
        pos: [t.base[0] + drift(0), t.base[1] + drift(1), t.base[2] + drift(2)],
        size: Math.round(t.size * 10) / 10,
        rate,
        label: sec >= t.labelAt ? t.words : [],
        ...(t.name && sec >= t.nameAt ? { name: t.name } : {}),
        samples: [...t.recent],
        mix: { b: t.mixB, w: 1 - t.mixB },
      }
    })
    // Events are empty on the first message (on connect), as the contract says.
    const events = first ? [] : this.pending
    this.pending = []
    return { type: 'clusters' as const, t: this.now(), clusters, events }
  }

  private makeStatus(warming: boolean, progress: number) {
    return {
      type: 'status' as const,
      t: this.now(),
      mode: 'live' as const,
      sources: {
        bluesky: {
          connected: true,
          rate: warming ? 0 : BSKY_RATE + rand(-4, 4),
          last_ts: this.now(),
        },
        wikipedia: {
          connected: true,
          rate: warming ? 0 : WIKI_RATE + rand(-2, 2),
          last_ts: this.now(),
        },
      },
      lag_ms: Math.round(rand(600, 1200)),
      embed_queue: Math.round(rand(0, 20)),
      warming,
      warm_progress: progress,
      topics: this.live().length,
      unassigned_share: warming ? 1 : UNASSIGNED_SHARE + rand(-0.04, 0.04),
      removed_share: { duplicate: 0.06, spam: 0.01, bot: 0.02, short: 0.09, nsfw: 0.01 },
    }
  }
}
