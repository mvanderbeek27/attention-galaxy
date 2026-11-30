import { Feed } from './feed'
import { CLUSTER_COUNT } from './types'
import type { ItemDetail, SourceCode, WireCluster, WireItem } from './types'

// In-browser stand-in for the backend (enabled with ?mock=1). It emits
// schema-exact messages: ~50 Bluesky + ~10 Wikipedia items/s, 48 drifting
// clusters with Zipf-like rates, and a 5 s warming phase first.

const BATCH_MS = 200
const SNAPSHOT_MS = 2000
const WARM_MS = 5000
const BSKY_RATE = 50
const WIKI_RATE = 10
const KEEP_TEXTS = 20_000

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
const FILLER = ['just', 'now', 'wow', 'really', 'today', 'again', 'new', 'big', 'update', 'so']
const LANGS = ['en', 'en', 'en', 'ja', 'de', 'es', 'fr', 'pt', 'ru', 'ar']

interface MockCluster {
  base: [number, number, number]
  phase: [number, number, number]
  weight: number
  label: string[]
  recent: string[]
  size: number
  buckets: Uint16Array // items per second over the last 60 s
  mixB: number
}

function rand(a: number, b: number): number {
  return a + Math.random() * (b - a)
}

function pick<T>(arr: T[]): T {
  return arr[Math.floor(Math.random() * arr.length)]
}

export class MockFeed extends Feed {
  private model: MockCluster[] = []
  private cumulative: number[] = []
  private texts = new Map<string, ItemDetail>()
  private timers: number[] = []
  private counter = 0
  private t0 = performance.now()
  private spikeCluster = -1
  private spikeUntil = 0
  private nextSpike = 0
  private lastSec = 0

  constructor() {
    super()
    this.buildClusters()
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

  close(): void {
    for (const t of this.timers) window.clearInterval(t)
    this.timers = []
  }

  private buildClusters(): void {
    for (let i = 0; i < CLUSTER_COUNT; i++) {
      // Fibonacci sphere, with a random radius so the galaxy has depth.
      const y = 1 - (2 * (i + 0.5)) / CLUSTER_COUNT
      const r = Math.sqrt(1 - y * y)
      const th = i * 2.399963
      const rad = rand(35, 92)
      this.model.push({
        base: [Math.cos(th) * r * rad, y * rad, Math.sin(th) * r * rad],
        phase: [rand(0, 6.28), rand(0, 6.28), rand(0, 6.28)],
        weight: 1 / Math.pow(i + 1, 1.05),
        label: [pick(VOCAB), pick(VOCAB), pick(VOCAB)],
        recent: [],
        size: 500 / Math.pow(i + 1, 1.05),
        buckets: new Uint16Array(60),
        mixB: rand(0.3, 0.98),
      })
    }
    // Shuffle so rank does not correlate with position.
    for (let i = this.model.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1))
      ;[this.model[i], this.model[j]] = [this.model[j], this.model[i]]
    }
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
    this.dispatch(this.makeClusters())
    this.dispatch(this.makeStatus(false, 1))
    this.timers.push(window.setInterval(() => this.emitBatch(), BATCH_MS))
    this.timers.push(
      window.setInterval(() => {
        this.dispatch(this.makeClusters())
        this.dispatch(this.makeStatus(false, 1))
      }, SNAPSHOT_MS),
    )
  }

  private currentWeights(): number[] {
    const sec = (performance.now() - this.t0) / 1000
    if (sec > this.nextSpike) {
      // A mid-ranked cluster briefly surges so the spike highlight has work to do.
      this.spikeCluster = 3 + Math.floor(Math.random() * 30)
      this.spikeUntil = sec + 14
      this.nextSpike = sec + 30
    }
    return this.model.map((c, i) => {
      const wobble = 1 + 0.35 * Math.sin(sec * 0.15 + c.phase[0])
      const spike = i === this.spikeCluster && sec < this.spikeUntil ? 8 : 1
      return c.weight * wobble * spike
    })
  }

  private emitBatch(): void {
    const weights = this.currentWeights()
    this.cumulative = []
    let acc = 0
    for (const w of weights) {
      acc += w
      this.cumulative.push(acc)
    }
    const per = BATCH_MS / 1000
    const nB = Math.floor(BSKY_RATE * per + Math.random())
    const nW = Math.floor(WIKI_RATE * per + Math.random())
    const items: WireItem[] = []
    const ts = this.now()
    this.clearStaleBuckets(Math.floor(ts))
    for (let i = 0; i < nB + nW; i++) {
      items.push(this.makeItem(i < nB ? 'b' : 'w', ts, acc))
    }
    this.dispatch({ type: 'items', t: ts, items })
  }

  /** Zero the per-second slots for seconds that have passed since the last batch. */
  private clearStaleBuckets(sec: number): void {
    const from = Math.max(this.lastSec + 1, sec - 59)
    for (let s = from; s <= sec; s++) {
      for (const c of this.model) c.buckets[s % 60] = 0
    }
    this.lastSec = sec
  }

  private makeItem(src: SourceCode, ts: number, totalWeight: number): WireItem {
    const x = Math.random() * totalWeight
    let c = this.cumulative.findIndex((v) => v >= x)
    if (c < 0) c = 0
    const cl = this.model[c]
    const id = src === 'b' ? `bsky:mock:${++this.counter}` : `wiki:enwiki:${++this.counter}`
    const lang = src === 'b' ? pick(LANGS) : 'en'
    const words = [...cl.label, pick(FILLER), pick(FILLER), pick(VOCAB)]
    for (let i = words.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1))
      ;[words[i], words[j]] = [words[j], words[i]]
    }
    const text = src === 'b' ? words.join(' ') : `${cl.label[0]} (${words.slice(1, 3).join(' ')}) — fix typo`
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
    cl.recent.push(id)
    if (cl.recent.length > 3) cl.recent.shift()
    cl.size += 1
    cl.buckets[Math.floor(ts) % 60] += 1
    return { id, src, c, ts, lang }
  }

  private makeClusters() {
    const sec = (performance.now() - this.t0) / 1000
    const decay = Math.pow(0.5, SNAPSHOT_MS / 1000 / 1800)
    const clusters: WireCluster[] = this.model.map((c, i) => {
      c.size *= decay
      let rate = 0
      for (const v of c.buckets) rate += v
      const drift = (k: number) => 9 * Math.sin(sec * 0.05 + c.phase[k] + k)
      return {
        c: i,
        pos: [c.base[0] + drift(0), c.base[1] + drift(1), c.base[2] + drift(2)],
        size: Math.round(c.size * 10) / 10,
        rate,
        label: c.label,
        samples: [...c.recent],
        mix: { b: c.mixB, w: 1 - c.mixB },
      }
    })
    return { type: 'clusters' as const, t: this.now(), clusters }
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
    }
  }
}
