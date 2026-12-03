import { useCallback, useEffect, useReducer, useRef, useState } from 'react'
import type { KeyboardEvent, PointerEvent } from 'react'
import { useFeed } from '../net/hooks'
import type { MarkKind, TimelineMark, TimelineSource } from '../net/timeline'
import { ReplayControls } from './ReplayControls'

const POLL_MS = 250
const LIVE_REDRAW_MS = 1000
const DRAG_SEEK_MS = 120
const DRAG_THRESHOLD_PX = 4
const SNAP_PX = 10
const LEAD_IN_MS = 3000
const CAPTION_MS = 4500
const MIN_SPAN_MS = 5000
const STEP_MS = 10_000
const BIG_STEP_MS = 60_000

const KIND_LABEL: Record<MarkKind, string> = {
  born: 'New topic',
  merged: 'Merge',
  surge: 'Surge',
  lead: 'New leader',
}

function clock(ms: number): string {
  const total = Math.max(0, Math.round(ms / 1000))
  const h = Math.floor(total / 3600)
  const m = Math.floor((total % 3600) / 60)
  const s = total % 60
  const ss = s < 10 ? `0${s}` : String(s)
  if (h > 0) return `${h}:${m < 10 ? `0${m}` : m}:${ss}`
  return `${m}:${ss}`
}

function timeText(tl: TimelineSource, ms: number): string {
  const { start, end } = tl.range()
  if (tl.kind === 'replay') return clock(ms - start)
  const behind = end - ms
  return behind < 1000 ? 'now' : `−${clock(behind)}`
}

function describe(tl: TimelineSource, m: TimelineMark): string {
  const name = tl.topicName(m.topic)
  if (m.kind === 'born') return `New topic: ${name}`
  if (m.kind === 'merged') return m.into === undefined ? `${name} merged away` : `${name} merged into ${tl.topicName(m.into)}`
  if (m.kind === 'surge') return `${name} surged`
  return `${name} became the busiest topic`
}

function nearestMark(marks: readonly TimelineMark[], ms: number, maxMs: number): TimelineMark | null {
  let best: TimelineMark | null = null
  let bestDist = maxMs
  for (const m of marks) {
    const d = Math.abs(m.t - ms)
    if (d <= bestDist) {
      best = m
      bestDist = d
    }
  }
  return best
}

interface Drag {
  pointer: number
  x: number
  moved: boolean
  lastSeek: number
}

export function Timeline({ shifted }: { shifted: boolean }) {
  const feed = useFeed()
  const tl = feed.timeline
  const [, redraw] = useReducer((n: number) => n + 1, 0)
  const [caption, setCaption] = useState<{ text: string; frac: number } | null>(null)
  const [hover, setHover] = useState<{ text: string; frac: number } | null>(null)
  const trackRef = useRef<HTMLDivElement>(null)
  const fillRef = useRef<HTMLDivElement>(null)
  const thumbRef = useRef<HTMLDivElement>(null)
  const timeRef = useRef<HTMLSpanElement>(null)
  const drag = useRef<Drag | null>(null)
  const captionTimer = useRef<number | undefined>(undefined)

  useEffect(() => (tl ? tl.changed.on(redraw) : undefined), [tl])

  useEffect(() => {
    if (!tl || tl.kind !== 'live') return undefined
    const id = window.setInterval(redraw, LIVE_REDRAW_MS)
    return () => window.clearInterval(id)
  }, [tl])

  const paint = useCallback(
    (ms: number) => {
      if (!tl) return
      const { start, end } = tl.range()
      const span = Math.max(1, end - start)
      const frac = Math.min(1, Math.max(0, (ms - start) / span))
      if (fillRef.current) fillRef.current.style.transform = `scaleX(${frac})`
      if (thumbRef.current) thumbRef.current.style.left = `${frac * 100}%`
      const track = trackRef.current
      if (track) {
        track.setAttribute('aria-valuenow', String(Math.round((ms - start) / 1000)))
        track.setAttribute('aria-valuetext', timeText(tl, ms))
      }
      if (timeRef.current) {
        timeRef.current.textContent =
          tl.kind === 'replay' ? `${clock(ms - start)} / ${clock(span)}` : tl.following() ? '' : timeText(tl, ms)
      }
    },
    [tl],
  )

  useEffect(() => {
    if (!tl) return undefined
    const tick = () => {
      if (!drag.current?.moved) paint(tl.position())
    }
    tick()
    const id = window.setInterval(tick, POLL_MS)
    return () => window.clearInterval(id)
  }, [tl, paint])

  useEffect(() => () => window.clearTimeout(captionTimer.current), [])

  if (!tl) return null
  const { start, end } = tl.range()
  const span = end - start
  if (span < MIN_SPAN_MS) return null
  const marks = tl.marks()
  const following = tl.following()

  const msAt = (clientX: number): number => {
    const rect = trackRef.current?.getBoundingClientRect()
    if (!rect || rect.width <= 0) return start
    const frac = Math.min(1, Math.max(0, (clientX - rect.left) / rect.width))
    return start + frac * span
  }

  const snapWindowMs = (): number => {
    const width = trackRef.current?.getBoundingClientRect().width ?? 1
    return (SNAP_PX / Math.max(1, width)) * span
  }

  const showCaption = (text: string, ms: number) => {
    window.clearTimeout(captionTimer.current)
    setCaption({ text, frac: (ms - start) / span })
    captionTimer.current = window.setTimeout(() => setCaption(null), CAPTION_MS)
  }

  const jumpTo = (m: TimelineMark) => {
    const target = Math.max(start, m.t - LEAD_IN_MS)
    tl.seek(target)
    paint(target)
    showCaption(describe(tl, m), m.t)
  }

  const seekTo = (ms: number) => {
    tl.seek(ms)
    paint(ms)
  }

  const onPointerDown = (e: PointerEvent<HTMLDivElement>) => {
    if (e.button !== 0) return
    e.currentTarget.setPointerCapture(e.pointerId)
    drag.current = { pointer: e.pointerId, x: e.clientX, moved: false, lastSeek: 0 }
    setHover(null)
  }

  const onPointerMove = (e: PointerEvent<HTMLDivElement>) => {
    const d = drag.current
    const ms = msAt(e.clientX)
    if (!d || d.pointer !== e.pointerId) {
      if (e.pointerType !== 'mouse') return
      const m = nearestMark(marks, ms, snapWindowMs())
      const frac = ((m ? m.t : ms) - start) / span
      setHover({ text: m ? `${timeText(tl, m.t)} · ${describe(tl, m)}` : timeText(tl, ms), frac })
      return
    }
    if (!d.moved && Math.abs(e.clientX - d.x) < DRAG_THRESHOLD_PX) return
    d.moved = true
    paint(ms)
    if (e.timeStamp - d.lastSeek >= DRAG_SEEK_MS) {
      d.lastSeek = e.timeStamp
      tl.seek(ms)
    }
  }

  const onPointerUp = (e: PointerEvent<HTMLDivElement>) => {
    const d = drag.current
    if (!d || d.pointer !== e.pointerId) return
    drag.current = null
    const ms = msAt(e.clientX)
    if (d.moved) {
      seekTo(ms)
      return
    }
    const m = nearestMark(marks, ms, snapWindowMs())
    if (m) jumpTo(m)
    else seekTo(ms)
  }

  const onPointerCancel = () => {
    drag.current = null
  }

  const onKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    const pos = tl.position()
    const step = e.shiftKey ? BIG_STEP_MS : STEP_MS
    let next: number | null = null
    if (e.key === 'ArrowLeft' || e.key === 'ArrowDown') next = pos - step
    else if (e.key === 'ArrowRight' || e.key === 'ArrowUp') next = pos + step
    else if (e.key === 'PageDown') next = pos - BIG_STEP_MS
    else if (e.key === 'PageUp') next = pos + BIG_STEP_MS
    else if (e.key === 'Home') next = start
    else if (e.key === 'End') {
      e.preventDefault()
      if (tl.kind === 'live') tl.goLive()
      else seekTo(end - 1)
      return
    } else if (e.key === 'n' || e.key === 'p') {
      const forward = e.key === 'n'
      const m = forward
        ? marks.find((x) => x.t - LEAD_IN_MS > pos + 1000)
        : [...marks].reverse().find((x) => x.t - LEAD_IN_MS < pos - 1000)
      if (m) {
        e.preventDefault()
        jumpTo(m)
      }
      return
    }
    if (next === null) return
    e.preventDefault()
    seekTo(Math.min(end, Math.max(start, next)))
  }

  const tip = caption ?? hover

  return (
    <div className={shifted ? 'timeline timeline-shifted' : 'timeline'}>
      <span className="timeline-time" ref={timeRef} aria-hidden="true" />
      <div
        ref={trackRef}
        className="timeline-track"
        role="slider"
        tabIndex={0}
        aria-label={
          tl.kind === 'replay'
            ? 'Replay position. Drag or click to jump; N and P jump to the next or previous event.'
            : 'How far back to watch. Drag or click to rewind; N and P jump between events.'
        }
        aria-keyshortcuts="N P"
        aria-valuemin={0}
        aria-valuemax={Math.round(span / 1000)}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerCancel={onPointerCancel}
        onLostPointerCapture={onPointerCancel}
        onPointerLeave={() => setHover(null)}
        onKeyDown={onKeyDown}
      >
        <div className="timeline-rail">
          <div className="timeline-fill" ref={fillRef} />
        </div>
        {marks.map((m) =>
          m.t < start ? null : (
            <span
              key={`${m.kind}-${m.topic}-${m.t}`}
              className={`timeline-mark timeline-mark-${m.kind}`}
              style={{ left: `${((m.t - start) / span) * 100}%` }}
              aria-hidden="true"
            />
          ),
        )}
        <div className="timeline-thumb" ref={thumbRef} />
        {tip && (
          <div
            className="timeline-tip"
            style={{
              left: `${Math.min(1, Math.max(0, tip.frac)) * 100}%`,
              transform: `translateX(-${Math.min(1, Math.max(0, tip.frac)) * 100}%)`,
            }}
          >
            {tip.text}
          </div>
        )}
      </div>
      {tl.kind === 'replay' ? (
        <ReplayControls />
      ) : (
        <button
          className={following ? 'timeline-live timeline-live-on' : 'timeline-live'}
          aria-pressed={following}
          onClick={() => tl.goLive()}
          title={following ? 'Showing live data' : 'Jump back to live'}
        >
          <span className="timeline-live-dot" aria-hidden="true" />
          {following ? 'Live' : 'Go live'}
        </button>
      )}
      <ul className="sr-only" aria-label="Events on the timeline">
        {marks.filter((m) => m.t >= start).map((m) => (
          <li key={`${m.kind}-${m.topic}-${m.t}`}>
            {KIND_LABEL[m.kind]} at {timeText(tl, m.t)}: {describe(tl, m)}
          </li>
        ))}
      </ul>
    </div>
  )
}
