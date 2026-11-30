import { useCallback, useEffect, useState } from 'react'
import { GalaxyScene } from './galaxy/GalaxyScene'
import { Labels } from './galaxy/Labels'
import { FeedContext, getFeed } from './net/hooks'
import { DetailPanel } from './panels/DetailPanel'
import { Legend } from './panels/Legend'
import { StatusChip } from './panels/StatusChip'

function hasWebGL(): boolean {
  try {
    const canvas = document.createElement('canvas')
    return !!(canvas.getContext('webgl2') || canvas.getContext('webgl'))
  } catch {
    return false
  }
}

const WEBGL = hasWebGL()

export default function App() {
  const feed = getFeed()
  const [selected, setSelected] = useState(-1)

  const close = useCallback(() => setSelected(-1), [])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') close()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [close])

  return (
    <FeedContext.Provider value={feed}>
      <div className="stage">
        {WEBGL ? (
          <>
            <GalaxyScene selected={selected} onSelect={setSelected} />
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
      {selected >= 0 && <DetailPanel clusterId={selected} onClose={close} />}
    </FeedContext.Provider>
  )
}
