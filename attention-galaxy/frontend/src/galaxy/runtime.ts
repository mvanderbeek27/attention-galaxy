import { Vector3 } from 'three'
import { K_MAX } from '../net/types'
import type { ClustersMessage, WireCluster } from '../net/types'
import { pickSpiking } from './spike'

// Mutable per-frame state shared between the scene, the DOM labels and the
// picking code. Kept outside React on purpose: nothing here causes re-renders.

export const GATE_BLUESKY = new Vector3(-160, 0, 0)
export const GATE_WIKIPEDIA = new Vector3(160, 0, 0)

/** Screen-slot layout: topic slots first, then the two gates. */
export const SLOT_GATE_B = K_MAX
export const SLOT_GATE_W = K_MAX + 1
const SCREEN_SLOTS = K_MAX + 2

const t0 = performance.now()
/** Seconds since page load. Drives both spawn times and the shader clock. */
export function nowSec(): number {
  return (performance.now() - t0) / 1000
}

/** Dots that arrived up to this long before the snapshot naming their new topic still count as its own. */
const SINCE_GRACE_S = 2.5
/** After a merge the absorbed slot keeps its dots visible this long while they fly to the target. */
const MERGE_HOLD_S = 2
const SHOW_ALL_DOTS = -1e9

export const runtime = {
  /** Eased cluster positions (what is drawn) and the latest snapshot positions. */
  curPos: new Float32Array(K_MAX * 3),
  targetPos: new Float32Array(K_MAX * 3),
  hasSnapshot: false,
  /** Latest snapshot. */
  clusters: [] as WireCluster[],
  /** Per slot: x px, y px (CSS pixels from canvas top-left), visible 0/1. */
  screen: new Float32Array(SCREEN_SLOTS * 3),
  /** On-screen glow diameter per cluster, CSS pixels. */
  glowPx: new Float32Array(K_MAX),
  /** Cluster index that currently pulses, or -1. */
  spiking: -1,
  reducedMotion: false,

  // Per-slot lifecycle. A slot keeps its last id after the topic leaves the
  // list, so "same id came back" (fading topic recovering) and "different id
  // took the slot" can be told apart.
  slotId: new Int32Array(K_MAX).fill(-1),
  /** In the latest snapshot: 1 listed, 0 absent. */
  slotLive: new Uint8Array(K_MAX),
  slotFading: new Uint8Array(K_MAX),
  /** Eased alpha that multiplies every dot and the glow of the slot. */
  slotAlpha: new Float32Array(K_MAX),
  /** Dots spawned before this time (nowSec clock) belong to a previous topic and are hidden. */
  slotSince: new Float32Array(K_MAX).fill(SHOW_ALL_DOTS),
  /** nowSec() when the topic in this slot was first seen being born; drives the one-shot ring. */
  slotBirth: new Float32Array(K_MAX).fill(-1e9),
  /** Slot this one was merged into, or -1. */
  mergeInto: new Int16Array(K_MAX).fill(-1),
  holdUntil: new Float32Array(K_MAX),
}

/** World-space glow radius for a cluster of the given decayed size. */
export function glowRadius(size: number): number {
  return Math.min(34, 7 + 1.4 * Math.sqrt(Math.max(size, 0)))
}

export function resetSnapshots(): void {
  runtime.hasSnapshot = false
}

/** Copy a snapshot into the non-React runtime state the shaders and labels read. */
export function applyClusters(msg: ClustersMessage): void {
  const now = nowSec()
  const first = !runtime.hasSnapshot
  runtime.slotLive.fill(0)
  runtime.slotFading.fill(0)
  for (const c of msg.clusters) {
    const s = c.c
    if (!(s >= 0 && s < K_MAX)) continue
    const i = s * 3
    runtime.slotLive[s] = 1
    runtime.slotFading[s] = c.state === 'fading' ? 1 : 0
    runtime.mergeInto[s] = -1
    runtime.targetPos[i] = c.pos[0]
    runtime.targetPos[i + 1] = c.pos[1]
    runtime.targetPos[i + 2] = c.pos[2]
    if (runtime.slotId[s] !== c.id) {
      // A different topic now owns the slot: snap (never glide in from the old
      // topic's place), hide the old topic's leftover dots, fade the new one in.
      runtime.slotId[s] = c.id
      runtime.curPos[i] = c.pos[0]
      runtime.curPos[i + 1] = c.pos[1]
      runtime.curPos[i + 2] = c.pos[2]
      runtime.slotSince[s] = first ? SHOW_ALL_DOTS : now - SINCE_GRACE_S
      runtime.slotAlpha[s] = first ? 1 : 0
      runtime.slotBirth[s] = first ? -1e9 : now
    }
  }
  if (!first) {
    for (const ev of msg.events ?? []) {
      if (ev.type !== 'merged') continue
      const { c, into } = ev
      if (!(c >= 0 && c < K_MAX && into >= 0 && into < K_MAX) || c === into) continue
      if (runtime.slotLive[c] || runtime.slotId[c] !== ev.id) continue // slot still listed or already reused
      runtime.mergeInto[c] = into
      runtime.holdUntil[c] = now + MERGE_HOLD_S
    }
  }
  runtime.clusters = msg.clusters
  runtime.hasSnapshot = true
  runtime.spiking = pickSpiking(msg.clusters, runtime.spiking)
}

/** Advance per-slot alpha and merge targets by dt seconds. Called once per frame. */
export function stepSlots(now: number, dt: number): void {
  const tgt = runtime.targetPos
  const cur = runtime.curPos
  for (let s = 0; s < K_MAX; s++) {
    const into = runtime.mergeInto[s]
    const merging = into >= 0 && !runtime.slotLive[s]
    let goal = 0
    if (runtime.slotLive[s]) goal = runtime.slotFading[s] ? 0.5 : 1
    else if (merging && now < runtime.holdUntil[s]) goal = 1
    if (merging) {
      // The absorbed topic heads for wherever the survivor currently is.
      const i = s * 3
      const j = into * 3
      tgt[i] = tgt[j]
      tgt[i + 1] = tgt[j + 1]
      tgt[i + 2] = tgt[j + 2]
      if (runtime.reducedMotion) {
        cur[i] = tgt[i]
        cur[i + 1] = tgt[i + 1]
        cur[i + 2] = tgt[i + 2]
      }
    }
    const a = runtime.slotAlpha[s]
    // Fade in over ~1 s, out over ~3 s (~1.5 s for merged topics, whose dots already left).
    const up = dt / 1
    const down = dt / (merging ? 1.5 : 3)
    runtime.slotAlpha[s] = a < goal ? Math.min(goal, a + up) : Math.max(goal, a - down)
  }
}
