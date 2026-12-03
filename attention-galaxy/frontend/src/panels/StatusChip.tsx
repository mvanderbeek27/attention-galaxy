import { useState } from 'react'
import { useConnState, useFeed, useFollowing, useStatus } from '../net/hooks'
import type { SourceStatus, StatusMessage } from '../net/types'

function pad(n: number): string {
  return n < 10 ? `0${n}` : String(n)
}

function replayClock(t: number): string {
  const d = new Date(t * 1000)
  return `${pad(d.getHours())}:${pad(d.getMinutes())}`
}

function rewoundClock(t: number): string {
  const d = new Date(t * 1000)
  return `${replayClock(t)}:${pad(d.getSeconds())}`
}

function sourceText(name: string, s: SourceStatus): string {
  return s.connected ? `${name} ${Math.round(s.rate)}/s` : `${name} offline`
}

function body(status: StatusMessage, replayLabel: string | null, rewound: boolean): string {
  const parts: string[] = []
  if (replayLabel) parts.push(replayLabel)
  else if (status.mode === 'replay') parts.push(`replaying ${replayClock(status.replay_t ?? status.t)}`)
  else if (rewound) parts.push(`rewound to ${rewoundClock(status.t)}`)
  else parts.push('live', `${(status.lag_ms / 1000).toFixed(1)} s behind`)
  if (status.topics !== undefined) parts.push(`${status.topics} ${status.topics === 1 ? 'topic' : 'topics'}`)
  parts.push(sourceText('Bluesky', status.sources.bluesky))
  // When the embedder can't keep up, the server drops the oldest Bluesky posts; say so.
  if (status.embed_share !== undefined && status.embed_share < 0.95) {
    parts.push(`showing ${Math.round(status.embed_share * 100)}% of posts`)
  }
  parts.push(sourceText('Wikipedia', status.sources.wikipedia))
  return parts.join(' · ')
}

const REMOVED_LABELS: [string, string][] = [
  ['duplicate', 'duplicates'],
  ['spam', 'spam'],
  ['bot', 'bot floods'],
  ['short', 'too short'],
  ['nsfw', 'adult content'],
]

/** Secondary numbers, kept out of the main line (progressive disclosure). */
function detailLines(status: StatusMessage): string[] {
  const lines: string[] = []
  if (status.unassigned_share !== undefined) {
    lines.push(`${Math.round(status.unassigned_share * 100)}% of items fit no topic yet (the faint haze near the gates)`)
  }
  const removed = status.removed_share
  if (removed) {
    const parts = REMOVED_LABELS.flatMap(([key, label]) => {
      const v = removed[key as keyof typeof removed]
      return v === undefined ? [] : [`${label} ${Math.round(v * 100)}%`]
    })
    if (parts.length > 0) lines.push(`Removed before placing: ${parts.join(', ')}`)
  }
  return lines
}

/** Top-left chip: connection, warm-up, live/replay state and per-source rates. */
export function StatusChip() {
  const conn = useConnState()
  const status = useStatus()
  const feed = useFeed()
  const following = useFollowing()
  const [open, setOpen] = useState(false)

  if (conn === 'closed') {
    return (
      <div className="chip-wrap">
        <div className="chip chip-bad" role="status">
          <span className="chip-dot" aria-hidden="true">○</span> disconnected — retrying
        </div>
      </div>
    )
  }
  if (conn === 'connecting' || !status) {
    return (
      <div className="chip-wrap">
        <div className="chip" role="status">
          <span className="chip-dot" aria-hidden="true">○</span> connecting…
        </div>
      </div>
    )
  }
  if (status.warming) {
    const pct = Math.round(Math.min(1, Math.max(0, status.warm_progress)) * 100)
    return (
      <div className="chip-wrap">
        <div className="chip" role="status">
          <span className="chip-dot" aria-hidden="true">◌</span> warming up… {pct}%
          <div
            className="chip-bar"
            role="progressbar"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={pct}
          >
            <div className="chip-bar-fill" style={{ width: `${pct}%` }} />
          </div>
        </div>
      </div>
    )
  }
  const rewound = status.mode === 'live' && !following && !feed.replayLabel
  const live = status.mode === 'live' && !rewound
  const lines = detailLines(status)
  return (
    <div className="chip-wrap">
      <div className={live ? 'chip chip-live' : 'chip'} role="status">
        <span className="chip-dot" aria-hidden="true">●</span> {body(status, feed.replayLabel, rewound)}
        {lines.length > 0 && (
          <button
            className="chip-more"
            aria-expanded={open}
            aria-label="Pipeline details"
            title="Pipeline details"
            onClick={() => setOpen((v) => !v)}
          >
            {open ? '−' : 'i'}
          </button>
        )}
      </div>
      {open && lines.length > 0 && (
        <ul className="chip-detail">
          {lines.map((l) => (
            <li key={l}>{l}</li>
          ))}
        </ul>
      )}
    </div>
  )
}
