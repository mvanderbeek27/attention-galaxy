import type { WireCluster } from '../net/types'

const MIN_RATE = 4 // items/min below which nothing counts as a spike
const SIZE_SOFTENER = 20 // keeps tiny clusters from winning on noise
const HYSTERESIS = 1.3 // a challenger must beat the holder by this factor

function score(c: WireCluster): number {
  return c.rate / (c.size + SIZE_SOFTENER)
}

/**
 * The one cluster that is "spiking": highest rate relative to its own size.
 * Returns -1 when nothing qualifies. The current holder keeps the pulse unless
 * a challenger clearly beats it, so the highlight does not flicker between two.
 */
export function pickSpiking(clusters: WireCluster[], current: number): number {
  let best = -1
  let bestScore = 0
  for (const c of clusters) {
    if (c.rate < MIN_RATE) continue
    const s = score(c)
    if (s > bestScore) {
      best = c.c
      bestScore = s
    }
  }
  if (best < 0) return -1
  const holder = clusters.find((c) => c.c === current)
  if (holder && holder.rate >= MIN_RATE && bestScore < score(holder) * HYSTERESIS) {
    return current
  }
  return best
}

/**
 * The n most active topics worth a label: new or live (a fading topic is on its
 * way out, so it is not named). A brand-new topic may have no name or keywords yet
 * and still gets a label ("New topic") so its birth is visible.
 */
export function topByRate(clusters: WireCluster[], n: number): WireCluster[] {
  return clusters
    .filter((c) => c.state !== 'fading' && (c.label.length > 0 || !!c.name || c.state === 'new'))
    .sort((a, b) => b.rate - a.rate)
    .slice(0, n)
}
