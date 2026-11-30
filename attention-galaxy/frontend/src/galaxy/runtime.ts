import { Vector3 } from 'three'
import { CLUSTER_COUNT } from '../net/types'
import type { WireCluster } from '../net/types'

// Mutable per-frame state shared between the scene, the DOM labels and the
// picking code. Kept outside React on purpose: nothing here causes re-renders.

export const GATE_BLUESKY = new Vector3(-160, 0, 0)
export const GATE_WIKIPEDIA = new Vector3(160, 0, 0)

/** Screen-slot layout: clusters first, then the two gates. */
export const SLOT_GATE_B = CLUSTER_COUNT
export const SLOT_GATE_W = CLUSTER_COUNT + 1
const SLOTS = CLUSTER_COUNT + 2

const t0 = performance.now()
/** Seconds since page load. Drives both spawn times and the shader clock. */
export function nowSec(): number {
  return (performance.now() - t0) / 1000
}

export const runtime = {
  /** Eased cluster positions (what is drawn) and the latest snapshot positions. */
  curPos: new Float32Array(CLUSTER_COUNT * 3),
  targetPos: new Float32Array(CLUSTER_COUNT * 3),
  hasSnapshot: false,
  /** Latest snapshot. */
  clusters: [] as WireCluster[],
  /** Per slot: x px, y px (CSS pixels from canvas top-left), visible 0/1. */
  screen: new Float32Array(SLOTS * 3),
  /** On-screen glow diameter per cluster, CSS pixels. */
  glowPx: new Float32Array(CLUSTER_COUNT),
  /** Cluster index that currently pulses, or -1. */
  spiking: -1,
  reducedMotion: false,
}

/** World-space glow radius for a cluster of the given decayed size. */
export function glowRadius(size: number): number {
  return Math.min(34, 7 + 1.4 * Math.sqrt(Math.max(size, 0)))
}
