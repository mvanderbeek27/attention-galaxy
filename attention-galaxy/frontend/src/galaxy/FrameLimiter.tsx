import { useEffect } from 'react'
import { useThree } from '@react-three/fiber'

/** Target frame rate. 60 fps doubled the laptop's CPU/GPU load for motion that reads the same at 30. */
export const TARGET_FPS = 30
const FRAME_MS = 1000 / TARGET_FPS

/** True when enough time has passed since `last` for the next capped frame (2 ms slack for rAF jitter). */
export function frameDue(now: number, last: number): boolean {
  return now - last >= FRAME_MS - 2
}

/**
 * Drives a Canvas created with frameloop="never" at TARGET_FPS.
 * requestAnimationFrame already stops in hidden tabs, so nothing renders in the background.
 */
export function FrameLimiter() {
  const advance = useThree((s) => s.advance)
  useEffect(() => {
    let raf = 0
    let last = 0
    const loop = (t: number) => {
      raf = requestAnimationFrame(loop)
      if (!frameDue(t, last)) return
      last = t
      advance(t)
    }
    raf = requestAnimationFrame(loop)
    return () => cancelAnimationFrame(raf)
  }, [advance])
  return null
}
