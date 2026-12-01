import { useEffect, useMemo, useRef } from 'react'
import { useClusters } from '../net/hooks'
import { frameDue } from './FrameLimiter'
import { SLOT_GATE_B, SLOT_GATE_W, runtime } from './runtime'
import { topByRate } from './spike'
import { topicColor } from './topicStyle'

const LABEL_COUNT = 7
const LABEL_PAD = 4

interface Rect {
  x0: number
  x1: number
  y0: number
  y1: number
}

function overlaps(a: Rect, b: Rect): boolean {
  return a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1
}

interface Entry {
  key: string
  slot: number
  text: string
  className: string
  /** Mark as newly formed. */
  isNew?: boolean
  /** Topic colour, shown as a swatch that ties the label to its galaxy. */
  color?: string
}

/**
 * Text overlay: the gate names and labels for only the top 7 live topics by rate (about the size of working memory, [[millers-law]]).
 * Positions come from the projection the scene writes each frame; the loop
 * here only moves existing DOM nodes, so React renders once per snapshot.
 */
export function Labels() {
  const snapshot = useClusters()
  const els = useRef(new Map<string, HTMLDivElement>())

  const entries = useMemo<Entry[]>(() => {
    const list: Entry[] = [
      { key: 'gate-b', slot: SLOT_GATE_B, text: 'Bluesky', className: 'gate-label' },
      { key: 'gate-w', slot: SLOT_GATE_W, text: 'Wikipedia', className: 'gate-label' },
    ]
    if (snapshot) {
      for (const c of topByRate(snapshot.clusters, LABEL_COUNT)) {
        list.push({
          // The id is in the key so a reused slot gets a fresh label element.
          key: `c-${c.c}-${c.id}`,
          slot: c.c,
          text: c.label.length > 0 ? c.label.join(' · ') : 'New topic',
          className: 'cluster-label',
          color: topicColor(c.c),
          // Von Restorff: one small tag marks the newcomer among otherwise identical
          // labels; it disappears by itself after 60 s (state flips to live). [[von-restorff-effect]]
          isNew: c.state === 'new' && c.label.length > 0,
        })
      }
    }
    return list
  }, [snapshot])

  const entriesRef = useRef(entries)
  entriesRef.current = entries

  useEffect(() => {
    let raf = 0
    // Rects of labels already placed this frame. Entries are in priority order
    // (gates, then clusters by rate), so a label that would overlap a
    // higher-priority one is hidden rather than drawn on top of it.
    const placed: Rect[] = []
    // Label sizes only change when their text does, so measure each element once and cache it.
    // Reading offsetWidth after writing styles forced a layout per label per frame.
    // The cache is dropped when the web font arrives and on resize, since both change label sizes.
    let sizes = new WeakMap<HTMLElement, { w: number; h: number; text: string }>()
    const resetSizes = () => {
      sizes = new WeakMap()
    }
    document.fonts?.ready.then(resetSizes)
    window.addEventListener('resize', resetSizes)
    const shownOpacity = new WeakMap<HTMLElement, string>()
    let last = 0
    const loop = (t: number) => {
      raf = requestAnimationFrame(loop)
      if (!frameDue(t, last)) return
      last = t
      placed.length = 0
      for (const e of entriesRef.current) {
        const el = els.current.get(e.key)
        if (!el) continue
        const x = runtime.screen[e.slot * 3]
        const y = runtime.screen[e.slot * 3 + 1]
        let visible = runtime.screen[e.slot * 3 + 2] > 0
        if (visible) {
          let sz = sizes.get(el)
          if (!sz || sz.text !== el.textContent) {
            sz = { w: el.offsetWidth, h: el.offsetHeight, text: el.textContent ?? '' }
            sizes.set(el, sz)
          }
          const rect = { x0: x - sz.w / 2 - LABEL_PAD, x1: x + sz.w / 2 + LABEL_PAD, y0: y + 14 - LABEL_PAD, y1: y + 14 + sz.h + LABEL_PAD }
          if (placed.some((r) => overlaps(r, rect))) visible = false
          else placed.push(rect)
        }
        // Cluster labels follow their slot's fade so a dying topic is not named at full strength.
        const fade = e.slot < SLOT_GATE_B ? runtime.slotAlpha[e.slot] : 1
        const opacity = visible ? fade.toFixed(2) : '0'
        if (shownOpacity.get(el) !== opacity) {
          el.style.opacity = opacity
          shownOpacity.set(el, opacity)
        }
        if (visible) el.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) translate(-50%, 14px)`
      }
    }
    raf = requestAnimationFrame(loop)
    return () => {
      cancelAnimationFrame(raf)
      window.removeEventListener('resize', resetSizes)
    }
  }, [])

  return (
    <div className="labels" aria-hidden="true">
      {entries.map((e) => (
        <div
          key={e.key}
          className={e.className}
          ref={(el) => {
            if (el) els.current.set(e.key, el)
            else els.current.delete(e.key)
          }}
        >
          {e.color && <span className="topic-swatch" style={{ background: e.color }} />}
          {e.text}
          {e.isNew && <span className="new-tag">new</span>}
        </div>
      ))}
    </div>
  )
}
