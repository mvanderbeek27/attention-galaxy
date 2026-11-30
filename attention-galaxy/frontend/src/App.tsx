import { useCallback, useEffect, useState } from 'react'
import { GalaxyScene } from './galaxy/GalaxyScene'
import { Labels } from './galaxy/Labels'
import { FeedContext, getFeed } from './net/hooks'
import { DetailPanel } from './panels/DetailPanel'
import { Legend } from './panels/Legend'
import { StatusChip } from './panels/StatusChip'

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
        <GalaxyScene selected={selected} onSelect={setSelected} />
        <Labels />
      </div>
      <StatusChip />
      <Legend />
      {selected >= 0 && <DetailPanel clusterId={selected} onClose={close} />}
    </FeedContext.Provider>
  )
}
