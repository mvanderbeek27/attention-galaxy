import { useEffect, useRef, useState } from 'react'
import { useClusters, useFeed } from '../net/hooks'
import type { ItemDetail } from '../net/types'

/** Only http(s) links are rendered as links; anything else is shown as no link. */
function safeUrl(url: string | null): string | null {
  if (!url) return null
  try {
    const u = new URL(url)
    return u.protocol === 'https:' || u.protocol === 'http:' ? u.href : null
  } catch {
    return null
  }
}

function percent(share: number): number {
  return Math.round(Math.min(1, Math.max(0, share)) * 100)
}

/** Sample texts for a cluster; fetched once per id and cached. Plain text only. */
function useSampleItems(ids: string[]): { items: ItemDetail[]; loading: boolean } {
  const feed = useFeed()
  const cache = useRef(new Map<string, ItemDetail>())
  const [, bump] = useState(0)
  const key = ids.join(',')

  useEffect(() => {
    const missing = ids.filter((id) => !cache.current.has(id))
    if (missing.length === 0) return
    let cancelled = false
    feed
      .fetchItems(missing)
      .then((found) => {
        if (cancelled) return
        for (const it of found) cache.current.set(it.id, it)
        bump((n) => n + 1)
      })
      .catch(() => {
        // Leave the placeholder; the next snapshot retries.
      })
    return () => {
      cancelled = true
    }
    // `key` stands in for `ids`.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [feed, key])

  const items = ids.flatMap((id) => cache.current.get(id) ?? [])
  return { items, loading: items.length < ids.length }
}

export function DetailPanel({ clusterId, onClose }: { clusterId: number; onClose: () => void }) {
  const snapshot = useClusters()
  const cluster = snapshot?.clusters.find((c) => c.c === clusterId)
  const sampleIds = (cluster?.samples ?? []).slice(0, 3)
  const { items, loading } = useSampleItems(sampleIds)
  const closeRef = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    closeRef.current?.focus()
  }, [clusterId])

  if (!cluster) return null
  const b = percent(cluster.mix.b)
  const w = 100 - b
  const title = cluster.label.length > 0 ? cluster.label.join(' · ') : `Topic ${cluster.c}`

  return (
    <aside className="detail" aria-label="Selected topic">
      <div className="detail-head">
        <h2>{title}</h2>
        <button ref={closeRef} className="detail-close" onClick={onClose} aria-label="Close (Esc)">
          ×
        </button>
      </div>
      <dl className="detail-stats">
        <div>
          <dt>Rate</dt>
          <dd>{Math.round(cluster.rate)} / min</dd>
        </div>
        <div>
          <dt>Size</dt>
          <dd>{Math.round(cluster.size).toLocaleString()}</dd>
        </div>
      </dl>
      <div className="mix">
        <div className="mix-bar" role="img" aria-label={`Bluesky ${b} percent, Wikipedia ${w} percent`}>
          <div className="mix-b" style={{ width: `${b}%` }} />
          <div className="mix-w" style={{ width: `${w}%` }} />
        </div>
        <div className="mix-text">
          <span>● Bluesky {b}%</span>
          <span>◆ Wikipedia {w}%</span>
        </div>
      </div>
      <h3>Recent items</h3>
      {sampleIds.length === 0 && <p className="muted">No samples yet.</p>}
      <ul className="samples">
        {items.map((it) => {
          const href = safeUrl(it.url)
          return (
            <li key={it.id}>
              <span className="sample-src">{it.source === 'bluesky' ? '● Bluesky' : '◆ Wikipedia'}</span>
              <p>{it.text}</p>
              {href && (
                <a href={href} target="_blank" rel="noopener noreferrer">
                  Open original
                </a>
              )}
            </li>
          )
        })}
      </ul>
      {sampleIds.length > 0 && loading && items.length === 0 && <p className="muted">Loading…</p>}
      {sampleIds.length > 0 && !loading && items.length === 0 && (
        <p className="muted">Samples are no longer available.</p>
      )}
    </aside>
  )
}
