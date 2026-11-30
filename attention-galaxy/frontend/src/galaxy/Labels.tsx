import { useEffect, useMemo, useRef } from 'react'
import { useClusters } from '../net/hooks'
import { SLOT_GATE_B, SLOT_GATE_W, runtime } from './runtime'
import { topByRate } from './spike'

const LABEL_COUNT = 7

interface Entry {
  key: string
  slot: number
  text: string
  className: string
}

/**
 * Text overlay: the gate names and labels for only the top 7 clusters by rate.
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
          key: `c-${c.c}`,
          slot: c.c,
          text: c.label.join(' · '),
          className: 'cluster-label',
        })
      }
    }
    return list
  }, [snapshot])

  const entriesRef = useRef(entries)
  entriesRef.current = entries

  useEffect(() => {
    let raf = 0
    const loop = () => {
      for (const e of entriesRef.current) {
        const el = els.current.get(e.key)
        if (!el) continue
        const x = runtime.screen[e.slot * 3]
        const y = runtime.screen[e.slot * 3 + 1]
        const visible = runtime.screen[e.slot * 3 + 2] > 0
        el.style.opacity = visible ? '1' : '0'
        el.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) translate(-50%, 14px)`
      }
      raf = requestAnimationFrame(loop)
    }
    raf = requestAnimationFrame(loop)
    return () => cancelAnimationFrame(raf)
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
          {e.text}
        </div>
      ))}
    </div>
  )
}
