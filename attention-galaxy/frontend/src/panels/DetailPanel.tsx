import { useEffect, useRef, useState } from 'react'
import { useClusters, useFeed } from '../net/hooks'
import type { Selection } from '../App'
import { topicColor, topicKeywords, topicTitle } from '../galaxy/topicStyle'
import type { ItemDetail, Translation, WireCluster } from '../net/types'
import { replayUrl } from '../net/replay'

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

/** English translations for the shown samples, fetched once per id (a miss is cached as null). */
function useTranslations(items: ItemDetail[]): Map<string, Translation | null> {
  const feed = useFeed()
  const cache = useRef(new Map<string, Translation | null>())
  const [, bump] = useState(0)
  // English posts never need a request; untagged ones may be any language, so the backend decides.
  const want = items.filter((it) => !it.lang?.toLowerCase().startsWith('en')).map((it) => it.id)
  const key = want.join(',')

  useEffect(() => {
    const missing = want.filter((id) => !cache.current.has(id))
    if (missing.length === 0) return
    let cancelled = false
    feed
      .fetchTranslations(missing)
      .then((found) => {
        if (cancelled) return
        for (const id of missing) cache.current.set(id, found[id] ?? null)
        bump((n) => n + 1)
      })
      .catch(() => {
        // No translation is fine: the original text is already on screen.
      })
    return () => {
      cancelled = true
    }
    // `key` stands in for `want`.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [feed, key])

  return cache.current
}

const languageNames = (() => {
  try {
    return new Intl.DisplayNames(['en'], { type: 'language' })
  } catch {
    return null
  }
})()

function languageName(tag: string | null): string {
  if (!tag) return 'another language'
  try {
    return languageNames?.of(tag) ?? tag
  } catch {
    return tag
  }
}

function formatAge(seconds: number): string {
  if (seconds < 45) return 'just now'
  const min = Math.round(seconds / 60)
  if (min < 60) return `${min} min ago`
  const h = Math.floor(min / 60)
  const m = min % 60
  return m === 0 ? `${h} h ago` : `${h} h ${m} min ago`
}

export function DetailPanel({
  sel,
  onClose,
  onOpen,
}: {
  sel: Selection
  onClose: () => void
  onOpen: (s: Selection) => void
}) {
  const feed = useFeed()
  const snapshot = useClusters()
  // Match on id as well as slot: a reused slot is a different topic.
  const cluster = snapshot?.clusters.find((c) => c.c === sel.slot && c.id === sel.id)
  const lastSeen = useRef<WireCluster | null>(null)
  if (cluster) lastSeen.current = cluster
  const sampleIds = (cluster?.samples ?? []).slice(0, 3)
  const { items, loading } = useSampleItems(sampleIds)
  const translations = useTranslations(items)
  const closeRef = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    closeRef.current?.focus()
  }, [sel.id])

  if (!cluster) {
    // Visibility of system status [[nielsen-usability-heuristics]]: say what happened
    // instead of going blank, and offer the next step (open the survivor, or close).
    // Follow merge chains in case the target itself merged since.
    let targetId = sel.id
    for (let i = 0; i < 6; i++) {
      const fate = feed.fates.get(targetId)
      if (fate?.kind !== 'merged') break
      targetId = fate.intoId
    }
    const target =
      targetId !== sel.id ? snapshot?.clusters.find((c) => c.id === targetId) : undefined
    const was = lastSeen.current
    return (
      <aside className="detail" aria-label="Selected topic">
        <div className="detail-head">
          <h2 className="detail-ended-title">{was ? topicTitle(was) : 'Topic'}</h2>
          <button ref={closeRef} className="detail-close" onClick={onClose} aria-label="Close (Esc)">
            ×
          </button>
        </div>
        <div className="detail-ended" role="status">
          {target ? (
            <>
              <p>This topic merged into a larger one.</p>
              <button
                className="detail-open"
                onClick={() => onOpen({ slot: target.c, id: target.id })}
              >
                Merged into {topicTitle(target)}
                <span aria-hidden="true"> →</span>
              </button>
            </>
          ) : (
            <p>This topic has ended.</p>
          )}
          <button className="detail-dismiss" onClick={onClose}>
            Close
          </button>
        </div>
      </aside>
    )
  }
  // "t" is the feed's clock (wall time live, replayed time in replay), so age is right in both.
  const age = Math.max(0, (snapshot?.t ?? cluster.born) - cluster.born)
  const b = percent(cluster.mix.b)
  const w = 100 - b
  const title = topicTitle(cluster)
  const keywords = cluster.name ? topicKeywords(cluster) : ''

  return (
    <aside className="detail" aria-label="Selected topic">
      <div className="detail-head">
        <h2>
          <span className="topic-swatch" style={{ background: topicColor(cluster.c) }} aria-hidden="true" />
          {title}
        </h2>
        <button ref={closeRef} className="detail-close" onClick={onClose} aria-label="Close (Esc)">
          ×
        </button>
      </div>
      {keywords && <p className="detail-keywords">{keywords}</p>}
      <p className="detail-age">
        Formed {formatAge(age)}
        {cluster.state === 'fading' && ' · fading'}
      </p>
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
      {sampleIds.length === 0 && <p className="muted">{replayUrl() ? 'This recording doesn’t include Bluesky post text.' : 'No samples yet.'}</p>}
      <ul className="samples">
        {items.map((it) => {
          const href = safeUrl(it.url)
          return (
            <li key={it.id}>
              <span className="sample-src">{it.source === 'bluesky' ? '● Bluesky' : '◆ Wikipedia'}</span>
              <p lang={it.lang ?? undefined}>{it.text}</p>
              {(() => {
                // Original first, translation underneath: the text being read never jumps when it arrives.
                const tr = translations.get(it.id)
                return (
                  tr && (
                    <div className="sample-tr">
                      <span className="sample-tr-label">Translated from {languageName(tr.from)}</span>
                      <p lang="en">{tr.text}</p>
                    </div>
                  )
                )
              })()}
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
