import { useEffect, useState } from 'react'
import { useFeed } from '../net/hooks'
import { REPLAY_SPEEDS, ReplayFeed } from '../net/replay'

export function ReplayControls() {
  const feed = useFeed()
  const [speed, setSpeed] = useState(feed instanceof ReplayFeed ? feed.speed : 1)
  useEffect(() => {
    if (!(feed instanceof ReplayFeed)) return undefined
    setSpeed(feed.speed)
    return feed.speedChange.on(setSpeed)
  }, [feed])
  if (!(feed instanceof ReplayFeed)) return null
  return (
    <div className="replay-speed" role="group" aria-label="Replay speed">
      {REPLAY_SPEEDS.map((s) => (
        <button
          key={s}
          className="replay-speed-btn"
          aria-pressed={speed === s}
          onClick={() => feed.setSpeed(s)}
        >
          {s}×
        </button>
      ))}
    </div>
  )
}
