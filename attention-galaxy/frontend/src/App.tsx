import { useCallback, useEffect, useState } from 'react'
import { GalaxyScene } from './galaxy/GalaxyScene'
import { Labels } from './galaxy/Labels'
import { FeedContext, getFeed, useClusters } from './net/hooks'
import { DetailPanel } from './panels/DetailPanel'
import { Legend } from './panels/Legend'
import { StatusChip } from './panels/StatusChip'
import { Timeline } from './panels/Timeline'

function hasWebGL(): boolean {
  try {
    const canvas = document.createElement('canvas')
    return !!(canvas.getContext('webgl2') || canvas.getContext('webgl'))
  } catch {
    return false
  }
}

const WEBGL = hasWebGL()

/** The topic the user picked. The id matters: its slot may later be reused by another topic. */
export interface Selection {
  slot: number
  id: number
}

function Shell() {
  const feed = getFeed()
  const clusters = useClusters()
  const [sel, setSel] = useState<Selection | null>(null)

  const close = useCallback(() => setSel(null), [])
  const select = useCallback(
    (slot: number) => {
      const c = slot >= 0 ? feed.lastClusters?.clusters.find((x) => x.c === slot) : undefined
      setSel(c ? { slot: c.c, id: c.id } : null)
    },
    [feed],
  )
  // Highlight in the scene only while the slot still holds the selected topic.
  const liveSlot =
    sel && clusters?.clusters.some((c) => c.c === sel.slot && c.id === sel.id) ? sel.slot : -1

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') close()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [close])

  return (
    <>
      <div className="stage">
        {WEBGL ? (
          <>
            <GalaxyScene selected={liveSlot} onSelect={select} />
            <Labels />
          </>
        ) : (
          <p className="no-webgl">
            This browser has WebGL turned off, so the galaxy can't be drawn. The live status above still
            works. Try a browser with hardware acceleration enabled.
          </p>
        )}
      </div>
      <StatusChip />
      <Legend />
      {WEBGL && <Timeline shifted={sel !== null} />}
      {sel && <DetailPanel sel={sel} onClose={close} onOpen={setSel} />}
    </>
  )
}

export default function App() {
  const feed = getFeed()
  return (
    <FeedContext.Provider value={feed}>
      <Shell />
    </FeedContext.Provider>
  )
}
