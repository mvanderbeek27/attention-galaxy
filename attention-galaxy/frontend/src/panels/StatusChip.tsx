import { useConnState, useStatus } from '../net/hooks'
import type { SourceStatus, StatusMessage } from '../net/types'

function pad(n: number): string {
  return n < 10 ? `0${n}` : String(n)
}

function replayClock(t: number): string {
  const d = new Date(t * 1000)
  return `${pad(d.getHours())}:${pad(d.getMinutes())}`
}

function sourceText(name: string, s: SourceStatus): string {
  return s.connected ? `${name} ${Math.round(s.rate)}/s` : `${name} offline`
}

function body(status: StatusMessage): string {
  const parts: string[] = []
  if (status.mode === 'replay') parts.push(`replaying ${replayClock(status.replay_t ?? status.t)}`)
  else parts.push('live', `${(status.lag_ms / 1000).toFixed(1)} s behind`)
  parts.push(sourceText('Bluesky', status.sources.bluesky))
  // When the embedder can't keep up, the server drops the oldest Bluesky posts; say so.
  if (status.embed_share !== undefined && status.embed_share < 0.95) {
    parts.push(`showing ${Math.round(status.embed_share * 100)}% of posts`)
  }
  parts.push(sourceText('Wikipedia', status.sources.wikipedia))
  return parts.join(' · ')
}

/** Top-left chip: connection, warm-up, live/replay state and per-source rates. */
export function StatusChip() {
  const conn = useConnState()
  const status = useStatus()

  if (conn === 'closed') {
    return (
      <div className="chip chip-bad" role="status">
        <span className="chip-dot" aria-hidden="true">○</span> disconnected — retrying
      </div>
    )
  }
  if (conn === 'connecting' || !status) {
    return (
      <div className="chip" role="status">
        <span className="chip-dot" aria-hidden="true">○</span> connecting…
      </div>
    )
  }
  if (status.warming) {
    const pct = Math.round(Math.min(1, Math.max(0, status.warm_progress)) * 100)
    return (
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
    )
  }
  const live = status.mode === 'live'
  return (
    <div className={live ? 'chip chip-live' : 'chip'} role="status">
      <span className="chip-dot" aria-hidden="true">●</span> {body(status)}
    </div>
  )
}
